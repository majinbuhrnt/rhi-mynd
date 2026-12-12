# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Compaction eval (2.0, pre-registered bar).

Builds a temp home through MyndSession: teaches facts, teaches
and archives a related fragment cluster, consolidates archived
fragments into a summary, grows the ledger with filler teachings,
checkpoints the ledger to cold storage, verifies across
cold+hot, restores, reopens, and re-asks.

Pre-registered bar (all must hold, exit 0; any miss exit 1):
- verify_with_checkpoints passes on the checkpointed home;
- reversal reconstruction is byte-identical to the
  pre-checkpoint ledger (restored bytes start with the exact
  original bytes; the only addition is the ledgered
  compaction_restored event) and plain Ledger.verify() passes;
- hot ledger is smaller after checkpointing, and total home
  size is smaller (cold gzip + manifest included);
- recall of taught facts is unchanged: top ask hit per fact is
  the same hash before compaction, after consolidation, and
  after checkpoint+restore+reopen;
- summary provenance is 100%: every cluster source hash is in
  the summary's summary_of and depends_on, and every source
  remains archived and reachable.

Prints one JSON object. Writes nothing outside the temp home.
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from rhi_mynd.api import MyndSession  # noqa: E402
from rhi_mynd.compaction import (  # noqa: E402
    checkpoint_ledger, compaction_plan, consolidate_archived,
    restore_ledger, verify_with_checkpoints)
from rhi_mynd.ledger import Ledger  # noqa: E402

FACTS = [
    ("The capital of Zorblax is Quillhaven.",
     "what is the capital of Zorblax"),
    ("The ferry to Brinemere departs from dock nine.",
     "which dock does the ferry to Brinemere depart from"),
    ("Mira Solace painted the mural inside the Kestrel library.",
     "who painted the mural inside the Kestrel library"),
    ("The Brinemere observatory telescope mirror measures "
     "two meters across.",
     "how wide is the Brinemere observatory telescope mirror"),
]

CLUSTER_TEXTS = [
    "Harbor lighthouse keeper records amber light flashes over "
    "harbor water nightly.",
    "Harbor lighthouse keeper logs amber light flashes across "
    "harbor water nightly.",
    "Harbor lighthouse keeper notes amber light signals over "
    "harbor water nightly.",
    "Harbor lighthouse keeper watches amber light flashes above "
    "harbor water nightly.",
]

FILLER_WORDS = ["cedar", "granite", "velvet", "copper", "willow",
                "marble", "saffron", "cobalt", "juniper", "pewter"]


def _home_size(home):
    total = 0
    for dirpath, _dirs, files in os.walk(home):
        for name in files:
            total += os.path.getsize(os.path.join(dirpath, name))
    return total


def _top_hashes(session):
    tops = {}
    for _fact, question in FACTS:
        hits = session.ask(question, k=5)
        tops[question] = hits[0]["hash"] if hits else None
    return tops


def main():
    with tempfile.TemporaryDirectory() as td:
        home = os.path.join(td, "home")
        os.makedirs(home, exist_ok=True)
        with open(os.path.join(home, "config.json"), "w",
                  encoding="utf-8") as fh:
            json.dump({"canon_dedup_threshold": 2.0,
                       "threshold": 100000.0}, fh)

        with MyndSession.open(home) as s:
            fact_hashes = {}
            for fact, question in FACTS:
                taught = s.teach(fact)
                s.teach(fact)
                fact_hashes[question] = taught["hash"]
            cluster_hashes = []
            for text in CLUSTER_TEXTS:
                taught = s.teach(text)
                if s.mind.memory.archive_fragment(taught["hash"]):
                    s.mind.ledger.append("fragment_archived", {
                        "hash": taught["hash"],
                        "basis": "compaction_eval_setup",
                    })
                cluster_hashes.append(taught["hash"])
            s.store.save(s.mind)

            recall_before = _top_hashes(s)
            consolidation = consolidate_archived(
                s.mind.memory, ledger=s.mind.ledger, confirm=True)
            recall_after_consolidate = _top_hashes(s)
            plan = compaction_plan(s.mind.memory)

            summary = None
            provenance_complete = False
            sources_reachable = False
            if consolidation["clusters"]:
                cluster = consolidation["clusters"][0]
                summary = s.mind.memory.get(cluster["summary_hash"])
                if summary is not None:
                    prov = summary.provenance or {}
                    provenance_complete = (
                        sorted(prov.get("summary_of") or [])
                        == sorted(cluster_hashes)
                        and sorted(prov.get("depends_on") or [])
                        == sorted(cluster_hashes))
                sources_reachable = all(
                    s.mind.memory.get(h) is not None
                    and s.mind.memory.get(h).archived
                    for h in cluster_hashes)

            for i in range(25):
                s.teach(f"Ledger filler record {i} notes the "
                        f"{FILLER_WORDS[i % len(FILLER_WORDS)]} "
                        f"inventory count {i * 7 + 3}.")

        ledger_path = os.path.join(home, "ledger.jsonl")
        with open(ledger_path, "rb") as fh:
            original_ledger = fh.read()
        home_before = _home_size(home)
        hot_before = len(original_ledger)

        checkpoint = checkpoint_ledger(home, keep_tail=10, confirm=True)
        verify = verify_with_checkpoints(home)
        hot_after = os.path.getsize(ledger_path)
        home_after = _home_size(home)
        ledger_opens = Ledger(ledger_path).head()["seq"] == \
            verify["head"]["seq"]

        restore = restore_ledger(home)
        with open(ledger_path, "rb") as fh:
            restored_ledger = fh.read()
        reversal_identical = restored_ledger.startswith(original_ledger)
        plain_verify_ok = Ledger(ledger_path).verify() == (True, None)
        reversal_event = bool(
            Ledger(ledger_path).entries()
            and Ledger(ledger_path).entries()[-1]["event"]
            == "compaction_restored")

        with MyndSession.open(home) as s:
            recall_final = _top_hashes(s)

        recall_unchanged = (
            recall_before == fact_hashes
            and recall_after_consolidate == recall_before
            and recall_final == recall_before)
        criteria = {
            "verify_pass": bool(checkpoint.get("checkpointed")
                                and verify["ok"] and ledger_opens),
            "reversal_byte_identical": bool(
                restore.get("restored") and reversal_identical
                and plain_verify_ok and reversal_event),
            "hot_ledger_smaller": hot_after < hot_before,
            "home_smaller": home_after < home_before,
            "recall_unchanged": recall_unchanged,
            "provenance_complete": bool(provenance_complete
                                        and sources_reachable),
        }
        passed = all(criteria.values())
        print(json.dumps({
            "bar_pass": passed,
            "criteria": criteria,
            "metrics": {
                "ledger_entries": verify["entries"],
                "checkpoint_span": [checkpoint.get("span_from"),
                                    checkpoint.get("span_to")],
                "cold_file": checkpoint.get("cold_file"),
                "cold_bytes": checkpoint.get("cold_bytes"),
                "hot_bytes_before": hot_before,
                "hot_bytes_after": hot_after,
                "home_bytes_before": home_before,
                "home_bytes_after": home_after,
                "summaries_created":
                    consolidation["summaries_created"],
                "cluster_size": len(cluster_hashes),
                "plan_counts": plan["counts"],
                "recall_before": recall_before,
                "recall_final": recall_final,
            },
        }, indent=1))
        return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
