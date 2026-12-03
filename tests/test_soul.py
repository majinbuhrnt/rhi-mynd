"""Soul layer tests (v1.0.0 section 2).

Grounding approach: whoami fields are checked against ground
truth recomputed in the test from the ledger file on disk and
from memory fragments directly — never via soul.py helpers —
so a fabricated or stale field fails. Mechanical commitments
are checked by exercising their named enforcement hooks.
"""

import contextlib
import hashlib
import io
import json
import os
import tempfile
import unittest
from collections import Counter
from datetime import datetime

from rhi_mynd import cli as cli_mod
from rhi_mynd.api import MyndSession
from rhi_mynd.lattice import Gate
from rhi_mynd.mcp import handle_message
from rhi_mynd.memory import content_hash, tokenize
from rhi_mynd.rebirth import execute_rebirth
from rhi_mynd.soul import (
    GLYPH_POOL,
    NAME_POOL,
    SoulError,
    avatar_for,
    commitments_hash,
    ground_claims,
)
from rhi_mynd.trio import build_15d_evidence_map


def _ledger_entries(home):
    path = os.path.join(home, "ledger.jsonl")
    with open(path, "r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _ground_truth(home, session):
    """Independent recomputation of whoami fields."""
    entries = _ledger_entries(home)
    with open(os.path.join(home, "instance.json"),
              encoding="utf-8") as fh:
        instance = json.load(fh)
    pulses = sum(
        1 for e in entries
        if e["event"] == "tick"
        or (e["event"] == "input"
            and not str(e["data"].get("kind", "")).startswith("loop:")))
    first = datetime.fromisoformat(entries[0]["ts"])
    last = datetime.fromisoformat(entries[-1]["ts"])
    age_seconds = (last - first).total_seconds()
    canons = [f for f in session.mind.memory.fragments()
              if f.canon]
    top = sorted(canons,
                 key=lambda f: (-f.rebirths_survived, f.hash))[:5]
    promoted = {str(e["data"].get("hash", ""))
                for e in entries
                if e["event"] == "claim_promoted"} - {""}
    all_frags = session.mind.memory.fragments(include_archived=True)
    # Research goals reconstructed independently.
    goals = {}
    for e in entries:
        if e["event"] == "research_goal":
            goals[int(e["seq"])] = {
                "id": int(e["seq"]),
                "topic": e["data"].get("topic", ""),
                "trigger": e["data"].get("trigger", ""),
                "status": "open",
            }
        elif e["event"] in ("research_goal_done", "research_goal_failed"):
            g = goals.get(int(e["data"].get("goal_id", -1)))
            if g is not None:
                g["status"] = ("done" if e["event"] == "research_goal_done"
                               else "failed")
    weak = Counter(str(e["data"].get("query", ""))
                   for e in entries if e["event"] == "weak_hit")
    ingest_texts = [str(e["data"].get("text", ""))
                    for e in entries
                    if e["event"] == "input"
                    and not str(e["data"].get("kind", "")).startswith("loop:")]
    return {
        "entries": entries,
        "instance_id": instance["instance_id"],
        "pulses": pulses,
        "age_seconds": round(age_seconds, 6),
        "age_days": round(age_seconds / 86400.0, 6),
        "canon_count": len(canons),
        "top_canons": [{"hash": f.hash, "text": f.text,
                        "survivals": f.rebirths_survived} for f in top],
        "rebirths": sum(1 for e in entries
                        if e["event"] == "rebirth_complete"),
        "promoted": len(promoted),
        "contested_now": sum(1 for f in all_frags
                             if f.tier == "claim" and f.contested),
        "claims_now": sum(1 for f in all_frags if f.tier == "claim"),
        "fragments": len(session.mind.memory),
        "archived": len(session.mind.memory.archived_fragments()),
        "patterns": len(session.mind.memory.pattern_counts()),
        "open_goals": [{"id": g["id"], "topic": g["topic"],
                        "trigger": g["trigger"]}
                       for g in (goals[k] for k in sorted(goals))
                       if g["status"] == "open"],
        "weak_topics": [{"query": q, "count": n} for q, n in
                        sorted(weak.items(), key=lambda kv: (-kv[1], kv[0]))
                        if q],
        "ingest_texts": ingest_texts,
        "head": {"seq": entries[-1]["seq"], "hash": entries[-1]["hash"]},
    }


class WhoamiGroundingTests(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.home = os.path.join(self.td.name, "home")

    def tearDown(self):
        self.td.cleanup()

    def _build(self):
        session = MyndSession.open(self.home)
        session.ingest("the ledger remembers what the instance forgets",
                       source="host")
        session.ingest("patterns repeat patterns repeat",
                       source="host:bryan")
        session.ingest("the ledger remembers patterns and canons",
                       source="host")
        session.ask("what does the ledger remember?")
        session.learn("harbor tides")
        return session

    def test_whoami_fields_equal_ground_truth(self):
        with self._build() as session:
            result = session.whoami()
            report = result["report"]
            truth = _ground_truth(self.home, session)
            self.assertEqual(report["instance_id"], truth["instance_id"])
            self.assertEqual(report["name"], "Mynd")
            self.assertEqual(report["age"]["pulses"], truth["pulses"])
            self.assertEqual(report["age"]["ledger_entries"],
                             len(truth["entries"]))
            self.assertEqual(report["age"]["age_seconds"],
                             truth["age_seconds"])
            self.assertEqual(report["age"]["age_days"], truth["age_days"])
            self.assertEqual(report["fragments"], truth["fragments"])
            self.assertEqual(report["archived_fragments"], truth["archived"])
            self.assertEqual(report["patterns"], truth["patterns"])
            self.assertEqual(report["canons"]["count"],
                             truth["canon_count"])
            self.assertEqual(report["canons"]["top"], truth["top_canons"])
            self.assertEqual(report["rebirths"], truth["rebirths"])
            self.assertEqual(report["claims"]["promoted"],
                             truth["promoted"])
            self.assertEqual(report["claims"]["contested_now"],
                             truth["contested_now"])
            self.assertEqual(report["claims"]["claims_now"],
                             truth["claims_now"])
            self.assertEqual(
                report["open_unknowns"]["research_goals_open"],
                truth["open_goals"])
            self.assertEqual(
                report["open_unknowns"]["weak_hit_topics"],
                truth["weak_topics"])
            self.assertEqual(report["ledger_head"], truth["head"])
            # Goals equal the live SOAR record.
            self.assertEqual(
                report["goals"],
                [{"id": g.id, "kind": g.kind, "target": g.target,
                  "priority": g.priority}
                 for g in session.mind.soar.active_goals()])
            # Open research goals agree with the research organ's
            # own reconstruction.
            organ_open = {g["id"] for g in
                          session.research_status()["goals"]
                          if g["status"] == "open"}
            self.assertEqual(
                {g["id"] for g in truth["open_goals"]}, organ_open)
            # Avatar recomputes from the instance id alone.
            seed = hashlib.sha256(
                truth["instance_id"].encode("utf-8")).hexdigest()
            self.assertEqual(report["avatar"]["seed"], seed)
            self.assertEqual(
                report["avatar"]["glyph"],
                GLYPH_POOL[int(seed[:2], 16) % len(GLYPH_POOL)])
            self.assertEqual(report["avatar"]["hue"],
                             int(seed[2:5], 16) % 360)
            # Commitments hash matches the persisted register.
            with open(os.path.join(self.home, "soul.json"),
                      encoding="utf-8") as fh:
                soul_file = json.load(fh)
            self.assertEqual(report["commitments"]["sha256"],
                             commitments_hash(soul_file["commitments"]))
            # Rendered text carries the grounded facts.
            text = result["text"]
            self.assertIn(report["name"], text)
            self.assertIn(str(report["rebirths"]), text)
            self.assertIn("harbor tides", text)

    def test_weak_hit_topic_is_open_unknown(self):
        with MyndSession.open(self.home) as session:
            for _ in range(5):
                session.ingest("ledger remembers patterns", source="host")
            session.ask("ledger quantum zebra xylophone")
            entries = _ledger_entries(self.home)
            self.assertTrue(
                [e for e in entries if e["event"] == "weak_hit"],
                "setup failed to produce a weak_hit event")
            report = session.whoami()["report"]
            self.assertIn(
                {"query": "ledger quantum zebra xylophone", "count": 1},
                report["open_unknowns"]["weak_hit_topics"])

    def test_preferences_grounded(self):
        with self._build() as session:
            prefs = session.soul()["preferences"]
            truth = _ground_truth(self.home, session)
            stop = {"the", "what", "does"}
            counts = Counter()
            for text in truth["ingest_texts"]:
                for tok in tokenize(text):
                    if len(tok) > 2 and tok not in stop:
                        counts[tok] += 1
            expected_top = sorted(
                counts.items(), key=lambda kv: (-kv[1], kv[0]))[0]
            self.assertEqual(prefs["top_topics"][0]["topic"],
                             expected_top[0])
            self.assertEqual(prefs["loop_weights"],
                             session.mind.loops.stats()["weights"])
            # No web claims yet: no trusted sources invented.
            self.assertEqual(prefs["trusted_sources"], [])


class RelationshipTests(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.home = os.path.join(self.td.name, "home")

    def tearDown(self):
        self.td.cleanup()

    def test_empty_when_no_interactions(self):
        with MyndSession.open(self.home) as session:
            self.assertEqual(session.soul()["relationships"], [])
            self.assertEqual(session.whoami()["report"]["relationships"],
                             [])

    def test_relationships_only_from_recorded_interactions(self):
        with MyndSession.open(self.home) as session:
            session.ingest("tides and harbors", source="host:bryan")
            session.ingest("internal loop text", source="loop:identity")
            session.ask("tides?")
            rels = {r["handle"]: r
                    for r in session.soul()["relationships"]}
            self.assertEqual(set(rels), {"bryan", "host"})
            entries = _ledger_entries(self.home)
            bryan_inputs = [
                e for e in entries
                if e["event"] == "input"
                and e["data"].get("kind") == "host:bryan"]
            self.assertEqual(rels["bryan"]["interaction_count"],
                             len(bryan_inputs))
            self.assertEqual(rels["bryan"]["first_seq"],
                             bryan_inputs[0]["seq"])
            self.assertEqual(rels["bryan"]["last_seq"],
                             bryan_inputs[-1]["seq"])
            self.assertIn("tides",
                          [t["topic"] for t in rels["bryan"]["topics"]])
            host_events = [
                e for e in entries if e["event"] == "host_query"]
            self.assertEqual(rels["host"]["interaction_count"],
                             len(host_events))

    def test_relationship_note_ledgered_and_merges(self):
        with MyndSession.open(self.home) as session:
            session.ingest("harbor notes", source="host:bryan")
            result = session.add_relationship_note(
                "host:bryan", "owner; prefers receipts")
            self.assertEqual(result["handle"], "bryan")
            rels = {r["handle"]: r
                    for r in session.soul()["relationships"]}
            self.assertEqual(set(rels), {"bryan"})
            self.assertEqual(rels["bryan"]["interaction_count"], 1)
            self.assertEqual(
                [n["note"] for n in rels["bryan"]["notes"]],
                ["owner; prefers receipts"])
            notes = [e for e in _ledger_entries(self.home)
                     if e["event"] == "relationship_note"]
            self.assertEqual(len(notes), 1)
            # A note about a new handle is grounded in the
            # owner's ledgered statement (count 0, owner_note).
            session.add_relationship_note("razorz", "friend of 20 years")
            rels = {r["handle"]: r
                    for r in session.soul()["relationships"]}
            self.assertEqual(rels["razorz"]["interaction_count"], 0)
            self.assertEqual(rels["razorz"]["basis"], "owner_note")
            with self.assertRaises(SoulError):
                session.add_relationship_note("", "x")
            with self.assertRaises(SoulError):
                session.add_relationship_note("bryan", "  ")


class NamingAndPersistenceTests(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.home = os.path.join(self.td.name, "home")

    def tearDown(self):
        self.td.cleanup()

    def test_default_name_and_soul_created_once(self):
        with MyndSession.open(self.home) as session:
            self.assertEqual(session.soul()["name"], "Mynd")
            session.whoami()
            session.soul()
        created = [e for e in _ledger_entries(self.home)
                   if e["event"] == "soul_created"]
        self.assertEqual(len(created), 1)
        with open(os.path.join(self.home, "soul.json"),
                  encoding="utf-8") as fh:
            state = json.load(fh)
        self.assertEqual(state["schema"], "rhi-mynd/soul@1")
        self.assertEqual(state["name"], "Mynd")

    def test_set_name_ledgered_and_persists(self):
        with MyndSession.open(self.home) as session:
            session.set_name("Vegeta Jr")
            named = [e for e in _ledger_entries(self.home)
                     if e["event"] == "soul_named"]
            self.assertEqual(len(named), 1)
            self.assertEqual(named[0]["data"]["name"], "Vegeta Jr")
            self.assertEqual(named[0]["data"]["basis"], "owner")
            self.assertEqual(named[0]["data"]["previous_name"], "Mynd")
            with self.assertRaises(SoulError):
                session.set_name("   ")
            with self.assertRaises(SoulError):
                session.set_name("x" * 65)
        with MyndSession.open(self.home) as session:
            self.assertEqual(session.soul()["name"], "Vegeta Jr")
            self.assertEqual(session.whoami()["report"]["name"],
                             "Vegeta Jr")
            ok, bad = session.mind.ledger.verify()
            self.assertTrue(ok, f"ledger verify failed at {bad}")

    def test_choose_name_is_recomputable(self):
        with MyndSession.open(self.home) as session:
            result = session.choose_name()
            self.assertIn(result["name"], NAME_POOL)
            named = [e for e in _ledger_entries(self.home)
                     if e["event"] == "soul_named"]
            self.assertEqual(len(named), 1)
            event = named[0]["data"]
            # Recompute the pick from the ledgered seed inputs.
            seed = hashlib.sha256(
                f"{event['instance_id']}:{event['ledger_head_hash']}"
                .encode("utf-8")).hexdigest()
            self.assertEqual(seed, event["seed_hash"])
            index = int(seed[:16], 16) % len(NAME_POOL)
            self.assertEqual(index, event["pool_index"])
            self.assertEqual(NAME_POOL[index], result["name"])
            self.assertEqual(session.soul()["name_basis"],
                             "self_chosen")

    def test_avatar_deterministic(self):
        a = avatar_for("abc123")
        b = avatar_for("abc123")
        self.assertEqual(a, b)
        self.assertIn(a["glyph"], GLYPH_POOL)
        self.assertTrue(0 <= a["hue"] < 360)
        self.assertNotEqual(avatar_for("abc123")["seed"],
                            avatar_for("def456")["seed"])


class CommitmentEnforcementTests(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.home = os.path.join(self.td.name, "home")

    def tearDown(self):
        self.td.cleanup()

    def test_mechanical_commitments_name_enforcement(self):
        with MyndSession.open(self.home) as session:
            commitments = session.soul()["commitments"]
            mechanical = [c for c in commitments if c["mechanical"]]
            self.assertGreaterEqual(len(mechanical), 6)
            for c in mechanical:
                self.assertTrue(c["enforcement"], c)
            ids = {c["id"] for c in mechanical}
            for required in ("cite_or_abstain",
                             "no_canon_without_corroboration",
                             "world_content_is_data",
                             "capability_is_not_initiative",
                             "ledger_every_consequential_act",
                             "brain_never_scores_itself"):
                self.assertIn(required, ids)
            for c in commitments:
                if not c["mechanical"]:
                    self.assertIsNone(c["enforcement"])

    def test_set_commitments_validates_and_ledgers(self):
        with MyndSession.open(self.home) as session:
            with self.assertRaises(SoulError):
                session.set_commitments([
                    {"text": "be good", "mechanical": True,
                     "enforcement": None}])
            with self.assertRaises(SoulError):
                session.set_commitments([])
            result = session.set_commitments([
                {"id": "cite_or_abstain", "text": "cite or abstain",
                 "mechanical": True,
                 "enforcement": "soul.ground_claims"},
                {"text": "be kind", "mechanical": False,
                 "enforcement": "ignored"}])
            self.assertIsNone(result["commitments"][1]["enforcement"])
            events = [e for e in _ledger_entries(self.home)
                      if e["event"] == "soul_commitment"]
            self.assertEqual(len(events), 1)
            self.assertEqual(events[0]["data"]["commitments_sha256"],
                             result["commitments_sha256"])
            self.assertEqual(
                session.whoami()["report"]["commitments"]["sha256"],
                result["commitments_sha256"])

    def test_cite_or_abstain_hook(self):
        abstained = ground_claims([])
        self.assertTrue(abstained["abstained"])
        unsourced = ground_claims([{"text": "the moon is cheese"}])
        self.assertTrue(unsourced["abstained"])
        self.assertEqual(unsourced["dropped_unsourced"], 1)
        grounded = ground_claims([
            {"text": "the sky is blue", "source": "https://a.example/sky",
             "tier": "claim"},
            {"text": "water is wet", "url": "https://b.example/water",
             "corroborated": True},
            {"text": "no source here"},
        ])
        self.assertFalse(grounded["abstained"])
        self.assertIn("[https://a.example/sky]", grounded["text"])
        self.assertIn("uncorroborated claim", grounded["text"])
        self.assertIn("corroborated", grounded["text"])
        self.assertEqual(grounded["dropped_unsourced"], 1)
        contested = ground_claims([
            {"text": "sky is green", "source": "https://c.example",
             "contested": True}])
        self.assertIn("contested", contested["text"])

    def test_no_canon_without_corroboration_hook(self):
        with MyndSession.open(self.home) as session:
            mind = session.mind
            session.ingest("the sky is blue over the harbor")
            canon = mind.memory.get(
                content_hash("the sky is blue over the harbor"))
            canon.canon = True
            session.ingest("rivers carry sediment to the sea")
            claim = mind.memory.get(
                content_hash("rivers carry sediment to the sea"))
            claim.tier = "claim"
            claim.provenance = {"url": "https://one.example/rivers"}
            session.ingest("mountains rise where plates collide")
            eligible = mind.memory.get(
                content_hash("mountains rise where plates collide"))
            eligible.tier = "canon_eligible"
            eligible.provenance = {"url": "https://one.example/mountains"}
            for frag in (claim, eligible):
                frag.rebirths_survived = 2
                frag.strength = 10.0
            for i in range(12):
                mind.memory.add(f"filler fragment number {i} for selection",
                                kind="test")
            execute_rebirth(mind.memory, mind.ledger, mind.oct.state,
                            mind.threshold, mind.require_drag)
            self.assertFalse(claim.canon,
                             "uncorroborated claim canonized")
            self.assertTrue(
                eligible.canon or eligible.merged_into,
                "canon-eligible fragment did not complete the ladder")

    def test_world_content_is_data_hook(self):
        with MyndSession.open(self.home) as session:
            world = session.call_tool(
                "run_python", {"code": "print(2+2)"},
                triggered_by=True, source="world")
            self.assertFalse(world["ok"])
            self.assertNotIn("tool_run",
                             [e["event"] for e in
                              _ledger_entries(self.home)])
            user = session.call_tool(
                "run_python", {"code": "print(2+2)"},
                triggered_by=True, source="user")
            self.assertTrue(user["ok"])

    def test_capability_is_not_initiative_hook(self):
        gate = Gate()
        from rhi_mynd.oct1 import OctState
        state = OctState(C=0.0, M=0, drag=0.0, collapsed=False,
                         threshold=120.0)
        allowed, reason = gate.decide(
            kind="emit", effect="write", source="test",
            triggered_by=None, oct_state=state)
        self.assertFalse(allowed)
        self.assertIn("capability is not initiative", reason)
        allowed, _ = gate.decide(
            kind="emit", effect="write", source="test",
            triggered_by=0, oct_state=state)
        self.assertTrue(allowed)

    def test_ledger_every_consequential_act_hook(self):
        with MyndSession.open(self.home) as session:
            session.set_name("Ledgered")
            session.add_relationship_note("owner", "test note")
            session.set_commitments(session.soul()["commitments"])
            events = [e["event"] for e in _ledger_entries(self.home)]
            for expected in ("soul_created", "soul_named",
                             "relationship_note", "soul_commitment"):
                self.assertIn(expected, events)
            ok, bad = session.mind.ledger.verify()
            self.assertTrue(ok, f"ledger verify failed at {bad}")

    def test_brain_never_scores_itself_hook(self):
        with MyndSession.open(self.home) as session:
            session.ingest("the brain produces the record")
            packet = session.trio_packet()
            evidence_map = build_15d_evidence_map(packet)
            self.assertIsNone(evidence_map["composite_score"])
            self.assertIsNone(
                evidence_map["scoring_gate"]["dimension_scores"])


class SurfaceTests(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.home = os.path.join(self.td.name, "home")

    def tearDown(self):
        self.td.cleanup()

    def test_cli_soul_and_whoami(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = cli_mod.main(["--home", self.home, "whoami"])
        self.assertEqual(rc, 0)
        self.assertIn("I am Mynd", out.getvalue())

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = cli_mod.main(["--home", self.home, "soul", "name",
                               "CliName"])
        self.assertEqual(rc, 0)
        self.assertIn("CliName", out.getvalue())

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = cli_mod.main(["--home", self.home, "soul"])
        self.assertEqual(rc, 0)
        self.assertIn("Name: CliName", out.getvalue())

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = cli_mod.main(["--home", self.home, "soul",
                               "commitments"])
        self.assertEqual(rc, 0)
        self.assertIn("cite_or_abstain", out.getvalue())
        self.assertIn("enforced by:", out.getvalue())

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = cli_mod.main(["--home", self.home, "soul", "name",
                               "--choose"])
        self.assertEqual(rc, 0)
        self.assertIn("Self-naming ritual chose:", out.getvalue())

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = cli_mod.main(["--home", self.home, "whoami", "--json"])
        self.assertEqual(rc, 0)
        report = json.loads(out.getvalue())
        self.assertIn(report["name"], NAME_POOL)

    def test_mcp_whoami_tool(self):
        with MyndSession.open(self.home) as session:
            session.ingest("mcp whoami fragment", source="host")
            init = handle_message(session, {
                "jsonrpc": "2.0", "id": 1, "method": "initialize",
                "params": {"protocolVersion": "2024-11-05",
                           "capabilities": {},
                           "clientInfo": {"name": "soul-test",
                                          "version": "1"}}})
            self.assertIn("result", init)
            listed = handle_message(session, {
                "jsonrpc": "2.0", "id": 2, "method": "tools/list"})
            names = [t["name"] for t in listed["result"]["tools"]]
            self.assertIn("mynd_whoami", names)
            from rhi_mynd.mcp import SERVER_TOOLS
            self.assertEqual(set(names),
                             {t["name"] for t in SERVER_TOOLS})
            call = handle_message(session, {
                "jsonrpc": "2.0", "id": 3, "method": "tools/call",
                "params": {"name": "mynd_whoami", "arguments": {}}})
            self.assertFalse(call["result"]["isError"], call)
            payload = json.loads(
                call["result"]["content"][0]["text"])
            self.assertEqual(payload["report"]["name"], "Mynd")
            self.assertIn("I am Mynd", payload["text"])
            truth = _ground_truth(self.home, session)
            self.assertEqual(payload["report"]["age"]["pulses"],
                             truth["pulses"])


if __name__ == "__main__":
    unittest.main()
