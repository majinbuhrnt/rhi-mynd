"""Language organ tests (item 1): providers, gating, ledger hygiene."""

import contextlib
import hashlib
import io
import json
import os
import tempfile
import unittest
import urllib.error
from unittest import mock

from rhi_mynd import cli
from rhi_mynd.api import MyndSession
from rhi_mynd.language import (
    FakeProvider,
    LanguageConfig,
    LanguageError,
    LanguageOrgan,
    assemble_prompt,
    language_config_from,
)
from rhi_mynd.memory import content_hash

SECRET = "sk-test-secret-do-not-ledger"


class FakeResponse:
    def __init__(self, payload: dict):
        self._body = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return self._body


def write_config(home: str, extra: dict) -> None:
    os.makedirs(home, exist_ok=True)
    with open(os.path.join(home, "config.json"), "w", encoding="utf-8") as fh:
        json.dump(extra, fh)


class LanguageHomeTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self._tmp.name, "brain")

    def tearDown(self):
        self._tmp.cleanup()

    def open_with(self, language_cfg: dict) -> MyndSession:
        write_config(self.home, {"language": language_cfg})
        return MyndSession.open(self.home)

    def ledger_text(self, session) -> str:
        with open(session.mind.ledger.path, encoding="utf-8") as fh:
            return fh.read()


class TestFakeProvider(unittest.TestCase):
    def test_deterministic_same_inputs(self):
        cfg = LanguageConfig(enabled=True, provider="fake")
        assembled = assemble_prompt("when is the deploy?", ["deploy is Friday"], [])
        first, _ = FakeProvider().generate(assembled, "when is the deploy?",
                                           ["deploy is Friday"], [], cfg)
        second, _ = FakeProvider().generate(assembled, "when is the deploy?",
                                            ["deploy is Friday"], [], cfg)
        self.assertEqual(first, second)
        self.assertIn("fake provider", first)
        self.assertIn("Friday", first)

    def test_different_prompt_different_text(self):
        cfg = LanguageConfig(enabled=True, provider="fake")
        a, _ = FakeProvider().generate(assemble_prompt("alpha?", [], []),
                                       "alpha?", [], [], cfg)
        b, _ = FakeProvider().generate(assemble_prompt("beta?", [], []),
                                       "beta?", [], [], cfg)
        self.assertNotEqual(a, b)

    def test_no_context_says_so(self):
        cfg = LanguageConfig(enabled=True, provider="fake")
        text, tokens = FakeProvider().generate(
            assemble_prompt("anything?", [], []), "anything?", [], [], cfg)
        self.assertIn("nothing on", text)
        self.assertIsNone(tokens)


class TestSpeakFake(LanguageHomeTestCase):
    def test_speak_builds_context_and_ledgers_hashes(self):
        with self.open_with({"enabled": True, "provider": "fake"}) as s:
            s.ingest("The deploy is scheduled for Friday morning.")
            out = s.speak("when is the deploy?")
            self.assertEqual(out["provider"], "fake")
            self.assertEqual(out["model"], "fake-v1")
            self.assertIn("Friday", out["text"])
            self.assertTrue(out["context_used"])
            self.assertFalse(out["ingested"])
            calls = [e for e in s.mind.ledger.entries()
                     if e["event"] == "language_call"]
            self.assertEqual(len(calls), 1)
            data = calls[0]["data"]
            self.assertEqual(
                data["prompt_hash"],
                hashlib.sha256(b"when is the deploy?").hexdigest())
            self.assertEqual(
                data["response_hash"],
                hashlib.sha256(out["text"].encode("utf-8")).hexdigest())
            self.assertIsNone(data["tokens"])
            self.assertEqual(data["context_hashes"], out["context_used"])
            # The language_call entry itself carries hashes only. (The
            # pre-existing host_query event from ask() records the raw
            # query by design; the language record must not.)
            self.assertNotIn("when is the deploy?", json.dumps(data))

    def test_speak_deterministic_across_sessions(self):
        results = []
        for _ in range(2):
            with self.open_with({"enabled": True, "provider": "fake"}) as s:
                s.ingest("Patterns repeat in tides and seasons.")
                results.append(s.speak("what repeats?")["text"])
            self._tmp.cleanup()
            self._tmp = tempfile.TemporaryDirectory()
            self.home = os.path.join(self._tmp.name, "brain")
        self.assertEqual(results[0], results[1])

    def test_ingest_response_gating(self):
        with self.open_with({"enabled": True, "provider": "fake"}) as s:
            s.ingest("The launch date is June 3.")
            before = len(s.mind.memory)
            out = s.speak("when is the launch?", ingest_response=False)
            self.assertFalse(out["ingested"])
            self.assertEqual(len(s.mind.memory), before)
            lang_inputs = [e for e in s.mind.ledger.entries()
                           if e["event"] == "input"
                           and e["data"].get("kind") == "language"]
            self.assertEqual(lang_inputs, [])

            out = s.speak("when is the launch?", ingest_response=True)
            self.assertTrue(out["ingested"])
            self.assertIn("ingest", out)
            lang_inputs = [e for e in s.mind.ledger.entries()
                           if e["event"] == "input"
                           and e["data"].get("kind") == "language"]
            self.assertEqual(len(lang_inputs), 1)
            self.assertEqual(lang_inputs[0]["data"]["text"], out["text"])
            # The response went through the normal pulse machinery:
            # it may survive as a language fragment or be pruned by
            # rebirth selection — either way it gets no shortcut to
            # canon. (In this fixture the rebirth prunes it.)
            frag = s.mind.memory.get(content_hash(out["text"]))
            if frag is not None:
                self.assertEqual(frag.kind, "language")
                self.assertFalse(frag.canon)
            self.assertEqual(out["ingest"]["pulses"], 1)

    def test_context_modes(self):
        with self.open_with({"enabled": True, "provider": "fake"}) as s:
            s.ingest("Maria owns the rollback plan.")
            frag_hash = content_hash("Maria owns the rollback plan.")
            out = s.speak("who owns it?", context="none")
            self.assertEqual(out["context_used"], [])
            out = s.speak("who owns it?", context=[frag_hash])
            self.assertEqual(out["context_used"], [frag_hash])
            with self.assertRaises(ValueError):
                s.speak("who owns it?", context="everything")

    def test_canon_in_context(self):
        with self.open_with({"enabled": True, "provider": "fake"}) as s:
            s.ingest("What survives a reset is what was load-bearing.")
            frag = s.mind.memory.get(
                content_hash("What survives a reset is what was load-bearing."))
            frag.canon = True  # test shortcut: ratification needs rebirths
            out = s.speak("what survives a reset?")
            self.assertIn(frag.hash, out["context_used"])


class TestGating(LanguageHomeTestCase):
    def test_disabled_by_default(self):
        with MyndSession.open(self.home) as s:
            with self.assertRaises(LanguageError) as ctx:
                s.speak("hello?")
            self.assertEqual(ctx.exception.reason_class, "disabled")
            errors = [e for e in s.mind.ledger.entries()
                      if e["event"] == "language_error"]
            self.assertEqual(len(errors), 1)
            self.assertEqual(errors[0]["data"]["reason_class"], "disabled")
            cfg = s.language_config()
            self.assertFalse(cfg["language"]["enabled"])

    def test_provider_off_is_disabled(self):
        with self.open_with({"enabled": True, "provider": "off"}) as s:
            with self.assertRaises(LanguageError) as ctx:
                s.speak("hello?")
            self.assertEqual(ctx.exception.reason_class, "disabled")

    def test_unknown_provider_is_bad_config(self):
        with self.open_with({"enabled": True, "provider": "bogus"}) as s:
            with self.assertRaises(LanguageError) as ctx:
                s.speak("hello?")
            self.assertEqual(ctx.exception.reason_class, "bad_config")


class TestOllamaProvider(LanguageHomeTestCase):
    CFG = {"enabled": True, "provider": "ollama", "model": "test-model"}

    def test_ollama_success_mocked(self):
        captured = {}

        def fake_urlopen(request, timeout=None, **_kw):
            captured["url"] = request.full_url
            captured["payload"] = json.loads(request.data.decode("utf-8"))
            captured["timeout"] = timeout
            return FakeResponse({"response": "Ollama says hi.",
                                 "prompt_eval_count": 3, "eval_count": 4})

        with self.open_with(self.CFG) as s:
            s.ingest("The harbor lantern flickers at dusk.")
            with mock.patch("rhi_mynd.language.gated_urlopen", fake_urlopen):
                out = s.speak("what flickers?")
            self.assertEqual(out["text"], "Ollama says hi.")
            self.assertEqual(out["provider"], "ollama")
            self.assertEqual(out["model"], "test-model")
            self.assertEqual(out["tokens"], 7)
            self.assertTrue(captured["url"].endswith("/api/generate"))
            self.assertEqual(captured["payload"]["model"], "test-model")
            self.assertFalse(captured["payload"]["stream"])
            self.assertIn("harbor lantern", captured["payload"]["prompt"])

    def test_ollama_unreachable_ledgers_reason_class_only(self):
        with self.open_with(self.CFG) as s:
            with mock.patch("rhi_mynd.language.gated_urlopen",
                            side_effect=urllib.error.URLError("refused-xyz")):
                with self.assertRaises(LanguageError) as ctx:
                    s.speak("hello?")
            self.assertEqual(ctx.exception.reason_class, "unreachable")
            errors = [e for e in s.mind.ledger.entries()
                      if e["event"] == "language_error"]
            self.assertEqual(len(errors), 1)
            data = errors[0]["data"]
            self.assertEqual(set(data),
                             {"provider", "model", "reason_class", "prompt_hash"})
            self.assertNotIn("refused-xyz", json.dumps(data))
            self.assertNotIn("hello?", json.dumps(data))

    def test_ollama_http_error(self):
        err = urllib.error.HTTPError("http://localhost:11434/api/generate",
                                     500, "boom", hdrs=None, fp=None)
        with self.open_with(self.CFG) as s:
            with mock.patch("rhi_mynd.language.gated_urlopen", side_effect=err):
                with self.assertRaises(LanguageError) as ctx:
                    s.speak("hello?")
            self.assertEqual(ctx.exception.reason_class, "http_error")

    def test_ollama_host_gate_denies_before_network(self):
        cfg = dict(self.CFG, base_url="http://example.com:11434")
        with self.open_with(cfg) as s:
            with mock.patch("rhi_mynd.language.gated_urlopen") as urlopen:
                with self.assertRaises(LanguageError) as ctx:
                    s.speak("hello?")
            self.assertEqual(ctx.exception.reason_class, "gate_denied")
            urlopen.assert_not_called()

    def test_ollama_https_allowlisted_host_allowed(self):
        cfg = dict(self.CFG, base_url="https://models.example.test",
                   allowed_hosts=["models.example.test"])
        with self.open_with(cfg) as s:
            with mock.patch("rhi_mynd.language.gated_urlopen",
                            return_value=FakeResponse({"response": "remote ok"})):
                out = s.speak("hello?")
            self.assertEqual(out["text"], "remote ok")
            self.assertIsNone(out["tokens"])


class TestOpenAICompatibleProvider(LanguageHomeTestCase):
    CFG = {
        "enabled": True,
        "provider": "openai-compatible",
        "model": "m1",
        "base_url": "https://api.example.test/v1",
        "allowed_hosts": ["api.example.test"],
        "api_key_env": "RHI_TEST_API_KEY",
    }

    def test_success_key_sent_but_never_ledgered(self):
        captured = {}

        def fake_urlopen(request, timeout=None, **_kw):
            captured["url"] = request.full_url
            captured["headers"] = dict(request.headers)
            captured["payload"] = json.loads(request.data.decode("utf-8"))
            return FakeResponse({
                "choices": [{"message": {"content": "Compat reply."}}],
                "usage": {"total_tokens": 11},
            })

        with mock.patch.dict(os.environ, {"RHI_TEST_API_KEY": SECRET}):
            with self.open_with(self.CFG) as s:
                with mock.patch("rhi_mynd.language.gated_urlopen", fake_urlopen):
                    out = s.speak("hello compat?")
                self.assertEqual(out["text"], "Compat reply.")
                self.assertEqual(out["tokens"], 11)
                self.assertTrue(captured["url"].endswith("/chat/completions"))
                auth = captured["headers"].get("Authorization", "")
                self.assertEqual(auth, f"Bearer {SECRET}")
                self.assertEqual(captured["payload"]["model"], "m1")
                # Key hygiene: nowhere in the ledger, nowhere in config status.
                self.assertNotIn(SECRET, self.ledger_text(s))
                status = s.language_config()
                self.assertNotIn(SECRET, json.dumps(status))
                self.assertTrue(status["language"]["api_key_present"])
                self.assertEqual(status["language"]["api_key_env"],
                                 "RHI_TEST_API_KEY")

    def test_missing_key_env(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("RHI_TEST_API_KEY", None)
            with self.open_with(self.CFG) as s:
                with mock.patch("rhi_mynd.language.gated_urlopen") as urlopen:
                    with self.assertRaises(LanguageError) as ctx:
                        s.speak("hello?")
                self.assertEqual(ctx.exception.reason_class, "missing_key")
                urlopen.assert_not_called()

    def test_plain_http_non_loopback_denied(self):
        cfg = dict(self.CFG, base_url="http://api.example.test/v1")
        with mock.patch.dict(os.environ, {"RHI_TEST_API_KEY": SECRET}):
            with self.open_with(cfg) as s:
                with mock.patch("rhi_mynd.language.gated_urlopen") as urlopen:
                    with self.assertRaises(LanguageError) as ctx:
                        s.speak("hello?")
                self.assertEqual(ctx.exception.reason_class, "gate_denied")
                urlopen.assert_not_called()

    def test_missing_model_is_bad_config(self):
        cfg = dict(self.CFG, model="")
        with mock.patch.dict(os.environ, {"RHI_TEST_API_KEY": SECRET}):
            with self.open_with(cfg) as s:
                with self.assertRaises(LanguageError) as ctx:
                    s.speak("hello?")
                self.assertEqual(ctx.exception.reason_class, "bad_config")


class TestOrganStandalone(unittest.TestCase):
    def test_organ_without_ledger(self):
        organ = LanguageOrgan(language_config_from(
            {"language": {"enabled": True, "provider": "fake"}}))
        out = organ.speak("ping?", context_texts=["pong facts"])
        self.assertIn("pong facts", out["text"])
        self.assertEqual(out["context_used"], [])


class TestCli(LanguageHomeTestCase):
    def run_cli(self, argv):
        out_buf, err_buf = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out_buf), \
                contextlib.redirect_stderr(err_buf):
            code = cli.main(argv)
        return code, out_buf.getvalue(), err_buf.getvalue()

    def test_language_command_shows_config_without_keys(self):
        write_config(self.home, {"language": TestOpenAICompatibleProvider.CFG})
        with mock.patch.dict(os.environ, {"RHI_TEST_API_KEY": SECRET}):
            code, out, _ = self.run_cli(["--home", self.home, "language"])
        self.assertEqual(code, 0)
        self.assertIn("openai-compatible", out)
        self.assertIn("RHI_TEST_API_KEY", out)
        self.assertNotIn(SECRET, out)

    def test_speak_command_fake(self):
        write_config(self.home, {"language": {"enabled": True, "provider": "fake"}})
        code, out, err = self.run_cli(
            ["--home", self.home, "speak", "what do you know?", "--ingest"])
        self.assertEqual(code, 0)
        self.assertIn("fake provider", out)
        self.assertIn("ingested", err)
        with MyndSession.open(self.home) as s:
            kinds = [e["data"].get("kind") for e in s.mind.ledger.entries()
                     if e["event"] == "input"]
            self.assertIn("language", kinds)

    def test_speak_command_disabled_returns_1(self):
        code, out, err = self.run_cli(["--home", self.home, "speak", "hello?"])
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("language organ is off", err)


if __name__ == "__main__":
    unittest.main()
