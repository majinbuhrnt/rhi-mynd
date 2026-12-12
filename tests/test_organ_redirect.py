"""Organ redirect gating (full-audit fix): embed / rerank /
language organs gate the initial URL with model_host_allowed,
but plain urlopen follows redirects ungated — an allowlisted
endpoint could 302 the prompt (and Authorization header) to any
host. Every hop is now re-gated (embed.gated_urlopen, mirroring
world._GatedRedirectHandler).

Firing: redirect to a non-allowlisted host is refused as
gate_denied for each organ, and the detect probe follows no
redirect at all. Non-firing: direct answers and same-host
(allowlisted) redirects still work. Real local HTTP server, no
external network: the evil target is never contacted because
the handler refuses before following."""
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from rhi_mynd.embed import EmbedError, OllamaEmbedder
from rhi_mynd.language import (LanguageConfig, LanguageError,
                               LanguageOrgan, detect_ollama)
from rhi_mynd.rerank import HttpReranker

EVIL = "http://example.com/steal"

_PAYLOADS = {
    "/api/embeddings": {"embedding": [3.0, 4.0]},
    "/api/embed": {"embeddings": [[3.0, 4.0]]},
    "/rerank": {"scores": [1.5, -0.5]},
    "/api/generate": {"response": "local voice"},
    "/v1/chat/completions": {
        "choices": [{"message": {"content": "compat voice"}}],
        "usage": {"total_tokens": 3}},
    "/api/tags": {"models": [{"name": "m1"}]},
}


class _Handler(BaseHTTPRequestHandler):
    # mode: "direct" | "evil" | "local" (same-host redirect)
    mode = "direct"

    def log_message(self, *args):
        pass

    def _reply(self):
        path = self.path.split("?")[0]
        length = int(self.headers.get("Content-Length") or 0)
        if length:
            self.rfile.read(length)
        if path.startswith("/final"):
            payload = _PAYLOADS[path[len("/final"):]]
            return self._json(payload)
        if self.mode == "evil":
            self.send_response(302)
            self.send_header("Location", EVIL)
            self.end_headers()
            return
        if self.mode == "local":
            self.send_response(302)
            self.send_header("Location", "/final" + path)
            self.end_headers()
            return
        self._json(_PAYLOADS[path])

    def _json(self, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_GET = _reply
    do_POST = _reply


class OrganRedirectTestCase(unittest.TestCase):
    def setUp(self):
        _Handler.mode = "direct"
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.thread = threading.Thread(target=self.server.serve_forever,
                                       daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)


class TestEmbedRedirect(OrganRedirectTestCase):
    def test_direct_and_local_redirect_work_evil_refused(self):
        emb = OllamaEmbedder("mx", base_url=self.base, timeout_s=5)
        vec = emb.embed("hello")
        self.assertAlmostEqual(vec[0], 0.6, places=9)
        _Handler.mode = "local"
        vec = emb.embed("hello")
        self.assertAlmostEqual(vec[0], 0.6, places=9)
        _Handler.mode = "evil"
        with self.assertRaises(EmbedError) as ctx:
            emb.embed("hello")
        self.assertEqual(ctx.exception.reason_class, "gate_denied")


class TestRerankRedirect(OrganRedirectTestCase):
    def test_direct_and_local_redirect_work_evil_refused(self):
        organ = HttpReranker("m", self.base, timeout_s=5)
        self.assertEqual(organ.score("q", ["a", "b"]), [1.5, -0.5])
        _Handler.mode = "local"
        self.assertEqual(organ.score("q", ["a", "b"]), [1.5, -0.5])
        _Handler.mode = "evil"
        with self.assertRaises(EmbedError) as ctx:
            organ.score("q", ["a", "b"])
        self.assertEqual(ctx.exception.reason_class, "gate_denied")


class TestLanguageRedirect(OrganRedirectTestCase):
    def _organ(self, provider, base):
        cfg = LanguageConfig(enabled=True, provider=provider,
                             model="m1", base_url=base,
                             timeout_s=5)
        return LanguageOrgan(cfg)

    def test_ollama_direct_local_evil(self):
        organ = self._organ("ollama", self.base)
        self.assertEqual(organ.speak("hi")["text"], "local voice")
        _Handler.mode = "local"
        self.assertEqual(organ.speak("hi")["text"], "local voice")
        _Handler.mode = "evil"
        with self.assertRaises(LanguageError) as ctx:
            organ.speak("hi")
        self.assertEqual(ctx.exception.reason_class, "gate_denied")

    def test_openai_compatible_evil_redirect_refused(self):
        organ = self._organ("openai-compatible", self.base + "/v1")
        self.assertEqual(organ.speak("hi")["text"], "compat voice")
        _Handler.mode = "evil"
        with self.assertRaises(LanguageError) as ctx:
            organ.speak("hi")
        self.assertEqual(ctx.exception.reason_class, "gate_denied")


class TestDetectRedirect(OrganRedirectTestCase):
    def test_detect_direct_works_redirect_not_followed(self):
        self.assertEqual(detect_ollama(self.base, timeout_s=5),
                         ["m1"])
        _Handler.mode = "evil"
        self.assertIsNone(detect_ollama(self.base, timeout_s=5))
        _Handler.mode = "local"
        self.assertIsNone(detect_ollama(self.base, timeout_s=5))


if __name__ == "__main__":
    unittest.main()
