# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Portability proof eval (2.0, pre-registered bar).

Bar: a taught home exports to one zip; the manifest hashes verify;
import into a fresh home passes Store.verify() (ledger chain +
savepoint head); the imported home answers identically (same
ordered hash/text hits as the original home asked from the same
exported state, top hit = taught fact, top hits also matching the
pre-export baseline); and a tampered zip (one file altered,
manifest untouched) is rejected with nothing written. All
criteria must hold.

Note on method: ask() is not read-only — it ledgers a host_query
and grants retrieval protection — so baseline asks before export
change the exported state and widen later hit lists. The honest
identical-answers comparison is therefore original-vs-imported,
both asked from the identical exported state; the pre-export
baseline is kept as a top-hit cross-check.

Prints one JSON object to stdout. Exit 0 on bar pass, 1 on miss.
Writes no files outside its temp directory.
"""
import json
import os
import sys
import tempfile
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from rhi_mynd.api import MyndSession  # noqa: E402
from rhi_mynd.portability import (  # noqa: E402
    PortabilityError, export_home, import_home, verify_export)
from rhi_mynd.store import Store  # noqa: E402

FACTS = [
    "The harbor lighthouse flashes amber at night.",
    "The depot gate is painted green.",
    "The archive vault code is 4026.",
    "The ferry leaves from the south dock.",
    "The observatory dome is made of copper.",
    "The market bell rings at dawn.",
]
QUESTIONS = [
    "what does the harbor lighthouse flash at night",
    "what color is the depot gate",
    "what is the archive vault code",
    "which dock does the ferry leave from",
    "what is the observatory dome made of",
    "when does the market bell ring",
]


def ask_all(session):
    return [[{"hash": hit["hash"], "text": hit["text"]}
             for hit in session.ask(q, k=5)] for q in QUESTIONS]


def main():
    with tempfile.TemporaryDirectory() as td:
        home = os.path.join(td, "home")
        os.makedirs(home)
        with open(os.path.join(home, "config.json"), "w",
                  encoding="utf-8") as fh:
            json.dump({"canon_dedup_threshold": 2.0,
                       "threshold": 100000.0}, fh)
        with MyndSession.open(home) as session:
            for fact in FACTS:
                session.teach(fact)
            baseline = ask_all(session)

        zip_path = os.path.join(td, "mynd-home-export.zip")
        manifest = export_home(home, zip_path)
        checked = verify_export(zip_path)

        dest = os.path.join(td, "imported")
        report = import_home(zip_path, dest)
        dest_verify = Store(dest).verify()
        with MyndSession.open(dest) as session:
            imported = ask_all(session)
        # Original home, still in exactly the exported state:
        # the identical-answers comparison (see docstring).
        with MyndSession.open(home) as session:
            original = ask_all(session)

        # Tamper: alter one exported file, leave the manifest as-is.
        tampered = os.path.join(td, "tampered.zip")
        with zipfile.ZipFile(zip_path) as src, \
                zipfile.ZipFile(tampered, "w",
                                zipfile.ZIP_DEFLATED) as dst:
            for info in src.infolist():
                data = src.read(info.filename)
                if info.filename == "savepoint.json":
                    data = data + b" "
                dst.writestr(info.filename, data)
        tamper_dest = os.path.join(td, "tamper_dest")
        tampered_rejected = False
        try:
            import_home(tampered, tamper_dest)
        except PortabilityError:
            tampered_rejected = True
        tamper_wrote_nothing = not os.path.exists(tamper_dest)

        criteria = {
            "manifest_hashes_ok": bool(checked["ok"]) and
            checked["files_verified"] == len(manifest["files"]),
            "ledger_head_recorded": manifest.get("ledger_head")
            is not None,
            "import_verify_ok": bool(report["ok"])
            and bool(dest_verify.get("ok")),
            "answers_identical": imported == original,
            "baseline_top_hits_match": all(
                imp and base and imp[0] == base[0]
                for imp, base in zip(imported, baseline)),
            "top_hits_are_taught_facts": all(
                hits and hits[0]["text"] == fact
                for hits, fact in zip(imported, FACTS)),
            "tampered_zip_rejected": tampered_rejected
            and tamper_wrote_nothing,
        }
        passed = all(criteria.values())
        print(json.dumps({
            "eval": "portability",
            "bar": "round-trip answers identical, verify ok, "
                   "tampered zip rejected",
            "bar_pass": passed,
            "criteria": criteria,
            "files_exported": len(manifest["files"]),
            "total_bytes": manifest["total_bytes"],
            "ledger_head": manifest.get("ledger_head"),
            "questions": len(QUESTIONS),
        }, indent=1))
        return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
