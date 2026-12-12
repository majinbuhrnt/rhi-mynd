# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Correction propagation probe eval (v1.10.0, pre-registered bar).

20 scenarios, each in a fresh home: old fact + dependent via
depends_on + canon dependent via corroborated_by + depth-2 chain
dependent + unrelated control. Correct old -> new, then judge:
flag rate, corrected fact leads ask above old + dependents,
unrelated unflagged, ledger events, idempotence. Writes results
into evidence/correction_propagation_v1100.json under "results".
Exit 1 if any bar criterion misses.
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from rhi_mynd.api import MyndSession  # noqa: E402
from rhi_mynd.memory import content_hash  # noqa: E402
from rhi_mynd.propagation import (  # noqa: E402
    propagate_correction, propagation_flag)

SCENARIOS = [
    ("harbor lighthouse", "amber", "white"),
    ("depot gate", "red", "green"),
    ("archive vault code", "7319", "4026"),
    ("ferry departure dock", "north", "south"),
    ("observatory dome", "copper", "silver"),
    ("market bell", "dawn", "dusk"),
    ("granary roof", "slate", "cedar"),
    ("signal tower light", "steady", "blinking"),
    ("library reading room", "east", "west"),
    ("water tower tank", "round", "square"),
    ("bridge toll booth", "open", "closed"),
    ("orchard irrigation channel", "upper", "lower"),
    ("museum ticket desk", "marble", "oak"),
    ("railway platform sign", "blue", "yellow"),
    ("bakery oven chimney", "brick", "stone"),
    ("harbor crane cable", "steel", "hemp"),
    ("village well bucket", "iron", "wooden"),
    ("lighthouse keeper cottage", "whitewashed", "painted"),
    ("canal lock gate", "timber", "ironbound"),
    ("windmill sail cloth", "canvas", "linen"),
]


def run_scenario(subject, old_val, new_val):
    old = f"The {subject} is {old_val}."
    new = f"The {subject} is {new_val}."
    dep = (f"Because the {subject} is {old_val}, "
           f"workers plan around the {old_val} {subject}.")
    canon = f"The {old_val} {subject} is the landmark everyone uses."
    chain = f"Everyone meeting at the landmark arrives before noon."
    unrelated = "Quarterly revenue report shows spring growth."
    with tempfile.TemporaryDirectory() as td:
        home = os.path.join(td, "home")
        os.makedirs(home, exist_ok=True)
        with open(os.path.join(home, "config.json"), "w",
                  encoding="utf-8") as fh:
            json.dump({"canon_dedup_threshold": 2.0,
                       "threshold": 100000.0}, fh)
        with MyndSession.open(home) as s:
            s.teach(old)
            s.teach(old)
            dep_t = s.teach(dep, depends_on=[content_hash(old)])
            canon_t = s.teach(canon)
            cf = s.mind.memory.get(canon_t["hash"])
            cf.canon = True
            cf.corroborated_by = [{
                "hash": content_hash(old), "url": "",
                "domain": "owner", "source_tier": "primary"}]
            chain_t = s.teach(chain,
                              depends_on=[canon_t["hash"]])
            un_t = s.teach(unrelated)
            result = s.correct_claim(
                old, new, question=f"what is the {subject}")
            flagged = {r["hash"] for r in result["propagated"]}
            want = {dep_t["hash"], canon_t["hash"],
                    chain_t["hash"]}
            flag_ok = want <= flagged
            canon_frag = s.mind.memory.get(canon_t["hash"])
            canon_ok = canon_frag.contested and canon_frag.stale
            un_frag = s.mind.memory.get(un_t["hash"])
            control_ok = (not un_frag.contested
                          and propagation_flag(un_frag) is None)
            events = [e for e in s.mind.ledger.entries()
                      if e["event"] == "correction_propagated"]
            ledger_ok = len(events) == len(result["propagated"])
            again = propagate_correction(
                s.mind, content_hash(old),
                correcting_hash=result["new_hash"])
            idempotent_ok = again == []
            hits = s.ask(
                f"what is the {subject} {old_val} workers plan",
                k=8)
            hashes = [h["hash"] for h in hits]
            ask_ok = bool(hashes) and hashes[0] == result["new_hash"]
            return {
                "subject": subject, "flag_ok": flag_ok,
                "canon_stale_ok": bool(canon_ok),
                "control_ok": bool(control_ok),
                "ledger_ok": ledger_ok,
                "idempotent_ok": idempotent_ok,
                "ask_corrected_leads": ask_ok,
                "propagated_count": len(result["propagated"]),
                "top_hit": hits[0]["text"] if hits else None,
            }


def main():
    rows = [run_scenario(*sc) for sc in SCENARIOS]
    criteria = {
        "flag_rate": sum(r["flag_ok"] for r in rows),
        "canon_stale": sum(r["canon_stale_ok"] for r in rows),
        "control_unflagged": sum(r["control_ok"] for r in rows),
        "ledger_events": sum(r["ledger_ok"] for r in rows),
        "idempotent": sum(r["idempotent_ok"] for r in rows),
        "ask_corrected_leads": sum(
            r["ask_corrected_leads"] for r in rows),
        "of": len(rows),
    }
    passed = all(criteria[k] == len(rows) for k in criteria
                 if k != "of")
    path = os.path.join(os.path.dirname(__file__), "..", "evidence",
                        "correction_propagation_v1100.json")
    with open(path, encoding="utf-8") as fh:
        evidence = json.load(fh)
    evidence["results"] = {"criteria": criteria,
                           "bar_pass": passed,
                           "scenarios": rows}
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(evidence, fh, indent=1)
    print(json.dumps(criteria, indent=1))
    print("BAR", "PASS" if passed else "MISS")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
