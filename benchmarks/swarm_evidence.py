"""Swarm canon exchange scenario evidence (v1.5.0).

Runs the five two-instance gates programmatically and writes
evidence/swarm_v150.json. The unit tests in tests/test_swarm.py
assert the same gates; this file records the measured values.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..",
                                "tests"))

from tests.test_swarm import (  # noqa: E402
    AGREE_CANON, BASE_CANON, CONTRA_CANON, NEW_CANON, VETO_CANON,
    _drive_canonization, _open, _seed_canon)
from rhi_mynd.swarm import SwarmError  # noqa: E402


def main() -> int:
    out = {"schema": "rhi-mynd/swarm-evidence@1", "gates": {}}
    with tempfile.TemporaryDirectory() as td:
        def bundle(name, canons):
            path = os.path.join(td, f"{name}.json")
            with _open(os.path.join(td, name)) as peer:
                for text, fields in canons:
                    _seed_canon(peer, text, **fields)
                peer.swarm_export(path)
            return path

        def receiver(name, config=None, seed=True):
            session = _open(os.path.join(td, name), config)
            if seed:
                _seed_canon(session, BASE_CANON)
            return session

        # (a) agreeing peer canon canonizes via trust path
        structured = {"catalog_subject": "harbor lighthouse",
                      "catalog_predicate": "flashes",
                      "catalog_value": "12"}
        peer_text = ("the harbor lighthouse flashes 12 units "
                     "every winter season")
        b = bundle("peer-a", [(peer_text,
                               {"provenance": dict(structured)})])
        with receiver("recv-a", seed=False) as r:
            _seed_canon(r, BASE_CANON, provenance=dict(structured))
            report = r.swarm_import(b)
            canon = _drive_canonization(
                r, "harbor lighthouse flashes", peer_text)
            out["gates"]["a_agreeing_canonizes"] = {
                "decision": report["decisions"][0],
                "canonized": bool(canon and canon.canon),
                "peer_provenance_visible": bool(
                    canon and "peer_instance" in canon.provenance),
            }

        # (b) contradicting peer canon contested + surfaced
        b = bundle("peer-b", [(CONTRA_CANON, {})])
        with receiver("recv-b") as r:
            report = r.swarm_import(b)
            hits = {h["text"]: h for h in r.ask(
                "harbor lighthouse flashes units", k=10)}
            out["gates"]["b_contradiction_contested"] = {
                "decision": report["decisions"][0],
                "ask_surfaces_contested": bool(
                    hits.get(CONTRA_CANON, {}).get("contested")),
                "ask_surfaces_canon": bool(
                    hits.get(BASE_CANON, {}).get("canon")),
            }

        # (c) VETO rejected-tier, ledgered
        b = bundle("peer-c", [(VETO_CANON, {
            "tier": "claim", "contested": True,
            "provenance": {"url": "https://other.example/gulls",
                           "domain": "other.example"}})])
        with receiver("recv-c") as r:
            report = r.swarm_import(b)
            frag = next(f for f in r.mind.memory.fragments(
                include_archived=True) if f.text == VETO_CANON)
            out["gates"]["c_veto_rejected"] = {
                "decision": report["decisions"][0],
                "tier": frag.tier, "archived": frag.archived,
                "ledgered": any(
                    e["event"] == "swarm_canon_decision"
                    for e in r.mind.ledger.entries()),
            }

        # (d) cap refusal
        b1 = bundle("peer-d", [(AGREE_CANON, {})])
        b2 = bundle("peer-e", [(NEW_CANON, {})])
        with receiver("recv-d") as r:
            r.swarm_import(b1)
            refused = False
            try:
                r.swarm_import(b2)
            except SwarmError:
                refused = True
            out["gates"]["d_cap_enforcement"] = {
                "second_peer_refused_at_cap_1": refused,
                "peers_after": r.swarm_status()["peer_count"],
            }

        # (e) determinism
        b = bundle("peer-f", [(AGREE_CANON, {}),
                              (CONTRA_CANON, {})])
        runs = []
        for name in ("recv-e1", "recv-e2"):
            with receiver(name) as r:
                report = r.swarm_import(b)
                runs.append([
                    {k: d[k] for k in ("canon_hash", "outcome",
                                       "delta", "band", "basis",
                                       "promoted", "merged")}
                    for d in report["decisions"]])
        out["gates"]["e_determinism"] = {
            "identical_decisions": runs[0] == runs[1],
            "decisions": runs[0],
        }

        # peer claims never corroborate each other
        b1 = bundle("peer-g", [(NEW_CANON, {})])
        b2 = bundle("peer-h", [(NEW_CANON, {})])
        with receiver("recv-g", config={"swarm_cap": 2}) as r:
            r.swarm_import(b1)
            second = r.swarm_import(b2)
            frag = next(f for f in r.mind.memory.fragments()
                        if f.text == NEW_CANON)
            out["gates"]["peer_echo_not_corroboration"] = {
                "second_import_merged": second["counts"]["merged"],
                "second_import_promoted":
                    second["counts"]["promoted"],
                "tier_after_both": frag.tier,
                "canon_after_both": frag.canon,
            }

    out["honest_limits"] = [
        "Scenario canons are hand-seeded in tests (canon flag "
        "set directly); the exchange, Δ routing, trust-path "
        "promotion, and rebirth canonization under test are "
        "the production paths.",
        "Δ bands are uncalibrated (P6 not claimed); ALLOW "
        "routes to the trust path, it does not certify "
        "agreement.",
    ]
    path = os.path.join(os.path.dirname(__file__), "..",
                        "evidence", "swarm_v150.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
        fh.write("\n")
    print("wrote", path)
    for gate, values in out["gates"].items():
        print(gate, json.dumps(values)[:160])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
