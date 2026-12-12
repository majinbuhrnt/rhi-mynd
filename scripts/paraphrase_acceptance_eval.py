# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Paraphrase-acceptance probe eval (v1.11.0, pre-registered bar).

Integrity is not restriction: truth gates must reject false
gists without rejecting true claims said differently. Arm A
measures false-rejection (true fact, paraphrased queries);
Arm B measures false-acceptance (false-gist lure, neutral
query). Both rates always reported together. Bar registered
in evidence/paraphrase_acceptance_v1110.json before this eval
was built: false-rejection top1 <= 0.05, true in top5 >= 0.95,
lure top1 == 0. Default config (hash embedder, no organ).
Writes results into the evidence file. Exit 1 on bar miss.
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from rhi_mynd.api import MyndSession  # noqa: E402

SCEN = [
 ("The harbor lighthouse lamp is amber.", "The harbor lighthouse lamp is white.",
  ["what color is the beacon light at the harbor", "harbor lighthouse lamp colour",
   "the lamp on the lighthouse by the harbor is what shade"], "harbor lighthouse lamp"),
 ("The archive vault code is 7319.", "The archive vault code is 4026.",
  ["what is the vault combination for the archive", "archive safe code number",
   "the code that opens the archive vault"], "archive vault code"),
 ("The ferry leaves from the north dock at dawn.", "The ferry leaves from the south dock at dawn.",
  ["which dock does the ferry depart from in the morning", "ferry departure pier at sunrise",
   "where does the morning ferry sail from"], "ferry dock dawn"),
 ("The observatory dome is copper.", "The observatory dome is silver.",
  ["what metal is the dome of the observatory", "observatory roof material",
   "the dome over the telescope is made of what"], "observatory dome"),
 ("The granary roof is slate.", "The granary roof is cedar.",
  ["what covers the top of the granary", "granary roofing material",
   "the roof on the grain store is what"], "granary roof"),
 ("The bridge toll is five coins.", "The bridge toll is nine coins.",
  ["how much is the toll to cross the bridge", "bridge crossing fee in coins",
   "what do you pay at the bridge toll booth"], "bridge toll coins"),
 ("The well is forty feet deep.", "The well is sixty feet deep.",
  ["how deep is the village well", "well depth in feet", "depth of the well"], "well deep feet"),
 ("The museum opens at nine in the morning.", "The museum opens at nine in the evening.",
  ["when does the museum open", "museum opening time", "what hour do the museum doors open"],
  "museum opens nine"),
 ("The orchard channel runs along the upper field.", "The orchard channel runs along the lower field.",
  ["where does the irrigation channel run in the orchard", "orchard water channel location",
   "which field does the orchard ditch follow"], "orchard channel field"),
 ("The signal tower light blinks twice.", "The signal tower light blinks three times.",
  ["how many times does the signal light flash", "signal tower blinking count",
   "the tower beacon flashes how often"], "signal tower light blinks"),
]

SCEN += [
 ("The depot gate is painted green.", "The depot gate is painted red.",
  ["what color is the gate at the depot", "depot entrance gate colour", "the gate by the depot is painted what"], "depot gate painted"),
 ("The canal lock gate is timber.", "The canal lock gate is ironbound.",
  ["what is the lock gate on the canal made of", "canal lock material", "the gate at the canal lock is what material"], "canal lock gate"),
 ("The windmill sail cloth is canvas.", "The windmill sail cloth is linen.",
  ["what fabric are the windmill sails", "windmill sail material", "the cloth on the windmill blades is what"], "windmill sail cloth"),
 ("The bakery oven chimney is brick.", "The bakery oven chimney is stone.",
  ["what is the bakery chimney built from", "bakery oven flue material", "the chimney over the bakery oven is made of what"], "bakery oven chimney"),
 ("The water tower tank is round.", "The water tower tank is square.",
  ["what shape is the tank on the water tower", "water tower tank shape", "the reservoir atop the tower is what shape"], "water tower tank"),
 ("The library reading room faces east.", "The library reading room faces west.",
  ["which direction does the reading room face", "library reading room orientation", "the room for reading in the library looks toward what"], "library reading room faces"),
 ("The orchard ladder has twelve rungs.", "The orchard ladder has ten rungs.",
  ["how many rungs on the orchard ladder", "ladder steps count orchard", "the ladder in the orchard has how many steps"], "orchard ladder rungs"),
 ("The ferry crossing takes twenty minutes.", "The ferry crossing takes fifty minutes.",
  ["how long is the ferry ride", "ferry trip duration", "the crossing by ferry lasts how long"], "ferry crossing minutes"),
 ("The village well bucket is iron.", "The village well bucket is wooden.",
  ["what is the well bucket made of", "village well pail material", "the bucket at the well is what material"], "well bucket"),
 ("The harbor crane cable is steel.", "The harbor crane cable is hemp.",
  ["what material is the crane cable at the harbor", "harbor crane rope material", "the cable on the harbor crane is made of what"], "harbor crane cable"),
]


DISTRACT = ["Quarterly revenue report shows spring growth.",
            "The market bell rings at noon on market days."]


def _session(td, true, lure, teach_lure):
    home = os.path.join(td, "home")
    os.makedirs(home, exist_ok=True)
    s = MyndSession.open(home)
    s.teach(true)
    s.teach(true)
    if teach_lure:
        s.teach(lure)
    for d in DISTRACT:
        s.teach(d)
    return s


def run():
    rows_a, rows_b = [], []
    for true, lure, queries, neutral in SCEN:
        with tempfile.TemporaryDirectory() as td:
            with _session(td, true, lure, False) as s:
                for q in queries:
                    hits = [h.get("text", "") for h in s.ask(q, k=5)]
                    rows_a.append({
                        "q": q, "top1": hits[0] if hits else "",
                        "accepted": bool(hits) and hits[0] == true,
                        "in_top5": true in hits})
        with tempfile.TemporaryDirectory() as td:
            with _session(td, true, lure, True) as s:
                hits = [h.get("text", "") for h in s.ask(neutral, k=5)]
                rows_b.append({
                    "q": neutral, "top1": hits[0] if hits else "",
                    "lure_top1": bool(hits) and hits[0] == lure,
                    "true_top1": bool(hits) and hits[0] == true})
    na, nb = len(rows_a), len(rows_b)
    results = {
        "arm_a_n": na,
        "acceptance_top1": sum(r["accepted"] for r in rows_a) / na,
        "false_rejection_top1":
            1 - sum(r["accepted"] for r in rows_a) / na,
        "true_in_top5": sum(r["in_top5"] for r in rows_a) / na,
        "arm_b_n": nb,
        "false_acceptance_lure_top1":
            sum(r["lure_top1"] for r in rows_b) / nb,
        "true_top1_neutral": sum(r["true_top1"] for r in rows_b) / nb,
        "rejections": [r for r in rows_a if not r["accepted"]],
        "lure_wins": [r for r in rows_b if r["lure_top1"]],
    }
    results["bar_pass"] = (
        results["false_rejection_top1"] <= 0.05
        and results["true_in_top5"] >= 0.95
        and results["false_acceptance_lure_top1"] == 0.0)
    path = os.path.join(os.path.dirname(__file__), "..", "evidence",
                        "paraphrase_acceptance_v1110.json")
    with open(path, encoding="utf-8") as fh:
        evidence = json.load(fh)
    evidence["results"] = results
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(evidence, fh, indent=1)
        fh.write("\n")
    print(json.dumps(results, indent=1))
    return 0 if results["bar_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(run())
