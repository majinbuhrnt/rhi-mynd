# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Portability proof (2.0): whole-home export/import round-trip.

Claims-vs-enforcement: a taught home exports to one zip with a
sha256 manifest, imports into a fresh home that verifies
(ledger + savepoint) and answers identically; a tampered zip is
rejected with nothing written; traversal entries are rejected; a
non-empty destination is refused without force; the lock file and
other transients never travel.
"""
import hashlib
import json
import os
import tempfile
import unittest
import zipfile

from rhi_mynd.api import MyndSession
from rhi_mynd.portability import (
    MANIFEST_NAME, PortabilityError, export_home, import_home,
    verify_export)
from rhi_mynd.store import Store
from rhi_mynd.version import __version__

FACTS = [
    "The harbor lighthouse flashes amber at night.",
    "The depot gate is painted green.",
    "The archive vault code is 4026.",
    "The ferry leaves from the south dock.",
]
QUESTIONS = [
    "what does the harbor lighthouse flash at night",
    "what color is the depot gate",
    "what is the archive vault code",
    "which dock does the ferry leave from",
]


def answers(home):
    with MyndSession.open(home) as session:
        return [[(hit["hash"], hit["text"])
                 for hit in session.ask(q, k=5)] for q in QUESTIONS]


class PortabilityTestCase(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = self._td.name
        self.home = os.path.join(self.root, "home")
        os.makedirs(self.home)
        with open(os.path.join(self.home, "config.json"), "w",
                  encoding="utf-8") as fh:
            fh.write('{"canon_dedup_threshold": 2.0, '
                     '"threshold": 100000.0}')
        with MyndSession.open(self.home) as session:
            for fact in FACTS:
                session.teach(fact)
        self.zip_path = os.path.join(self.root, "export.zip")

    def tearDown(self):
        self._td.cleanup()

    def _rewrite_zip(self, out_name, transform):
        """Copy the export zip applying transform(name, bytes) ->
        bytes|None (None drops the entry); returns the new path."""
        out = os.path.join(self.root, out_name)
        with zipfile.ZipFile(self.zip_path) as src, \
                zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
            for info in src.infolist():
                data = transform(info.filename, src.read(info.filename))
                if data is not None:
                    dst.writestr(info.filename, data)
        return out


class TestRoundTrip(PortabilityTestCase):
    def test_round_trip_answers_identical_and_verifies(self):
        # Extra home contents travel too: inbox file, cold binary,
        # an empty directory.
        os.makedirs(os.path.join(self.home, "inbox"), exist_ok=True)
        with open(os.path.join(self.home, "inbox", "note.txt"), "wb") as fh:
            fh.write(b"owner note\n")
        os.makedirs(os.path.join(self.home, "cold"), exist_ok=True)
        with open(os.path.join(self.home, "cold", "blob.bin"), "wb") as fh:
            fh.write(bytes(range(256)))
        os.makedirs(os.path.join(self.home, "empty_dir"), exist_ok=True)

        manifest = export_home(self.home, self.zip_path)
        self.assertEqual(manifest["mynd_version"], __version__)
        checked = verify_export(self.zip_path)
        self.assertTrue(checked["ok"])
        self.assertEqual(checked["files_verified"],
                         len(manifest["files"]))

        dest = os.path.join(self.root, "imported")
        report = import_home(self.zip_path, dest)
        self.assertTrue(report["ok"], report)
        self.assertTrue(report["verify"]["ok"], report["verify"])
        self.assertTrue(Store(dest).verify()["ok"])
        # Manifest is export metadata, not home state.
        self.assertFalse(os.path.exists(os.path.join(dest, MANIFEST_NAME)))
        self.assertFalse(os.path.exists(os.path.join(dest, ".lock")))
        with open(os.path.join(dest, "cold", "blob.bin"), "rb") as fh:
            self.assertEqual(fh.read(), bytes(range(256)))
        with open(os.path.join(dest, "inbox", "note.txt"), "rb") as fh:
            self.assertEqual(fh.read(), b"owner note\n")
        self.assertTrue(os.path.isdir(os.path.join(dest, "empty_dir")))
        # Same starting state, same questions, identical answers.
        self.assertEqual(answers(self.home), answers(dest))
        top = answers(dest)
        for fact, hits in zip(FACTS, top):
            self.assertTrue(hits, fact)
            self.assertEqual(hits[0][1], fact)

    def test_import_into_existing_empty_dir(self):
        export_home(self.home, self.zip_path)
        dest = os.path.join(self.root, "empty_dest")
        os.makedirs(dest)
        report = import_home(self.zip_path, dest)
        self.assertTrue(report["ok"], report)

    def test_manifest_lists_hashes_and_ledger_head(self):
        manifest = export_home(self.home, self.zip_path)
        with zipfile.ZipFile(self.zip_path) as zf:
            stored = json.loads(zf.read(MANIFEST_NAME))
            names = set(zf.namelist())
            for rel, meta in stored["files"].items():
                data = zf.read(rel)
                self.assertEqual(meta["size"], len(data), rel)
                self.assertEqual(meta["sha256"],
                                 hashlib.sha256(data).hexdigest(), rel)
        self.assertEqual(stored, manifest)
        self.assertEqual(stored["format"], "rhi-mynd-home-export")
        self.assertEqual(stored["format_version"], 1)
        self.assertTrue(stored["exported_at"])
        # Every zip file entry is listed; nothing extra rides along.
        file_entries = {n for n in names
                        if not n.endswith("/") and n != MANIFEST_NAME}
        self.assertEqual(file_entries, set(stored["files"]))
        self.assertIn("ledger.jsonl", stored["files"])
        self.assertIn("ledger.jsonl.head", stored["files"])
        self.assertIn("savepoint.json", stored["files"])
        self.assertIn("config.json", stored["files"])
        with open(os.path.join(self.home, "ledger.jsonl"),
                  encoding="utf-8") as fh:
            tail = json.loads([ln for ln in fh if ln.strip()][-1])
        self.assertEqual(stored["ledger_head"],
                         {"seq": tail["seq"], "hash": tail["hash"]})


class TestRejection(PortabilityTestCase):
    def test_tampered_file_rejected_nothing_written(self):
        export_home(self.home, self.zip_path)
        tampered = self._rewrite_zip(
            "tampered.zip",
            lambda name, data: data + b" " if name == "savepoint.json"
            else data)
        with self.assertRaises(PortabilityError):
            verify_export(tampered)
        dest = os.path.join(self.root, "should_not_exist")
        with self.assertRaises(PortabilityError):
            import_home(tampered, dest)
        self.assertFalse(os.path.exists(dest))
        # No staging litter left beside the destination either.
        self.assertEqual(
            [n for n in os.listdir(self.root)
             if n.startswith(".mynd-")], [])

    def test_unlisted_extra_file_rejected(self):
        export_home(self.home, self.zip_path)
        extra = os.path.join(self.root, "extra.zip")
        with zipfile.ZipFile(self.zip_path) as src, \
                zipfile.ZipFile(extra, "w") as dst:
            for info in src.infolist():
                dst.writestr(info.filename, src.read(info.filename))
            dst.writestr("smuggled.txt", b"not in the manifest")
        dest = os.path.join(self.root, "nope")
        with self.assertRaises(PortabilityError):
            import_home(extra, dest)
        self.assertFalse(os.path.exists(dest))

    def test_traversal_entry_rejected(self):
        export_home(self.home, self.zip_path)
        for evil in ("../evil.txt", "/tmp/evil.txt", "..\\evil.txt"):
            with self.subTest(evil=evil):
                # Manifest lists the evil path with a correct hash:
                # path safety, not the hash check, must refuse it.
                payload = b"escape"
                manifest = {
                    "format": "rhi-mynd-home-export",
                    "format_version": 1,
                    "exported_at": "2026-12-12T00:00:00+00:00",
                    "mynd_version": __version__,
                    "ledger_head": None,
                    "files": {evil: {
                        "sha256": hashlib.sha256(payload).hexdigest(),
                        "size": len(payload)}},
                    "directories": [],
                    "excluded": [],
                }
                evil_zip = os.path.join(self.root, "evil.zip")
                with zipfile.ZipFile(evil_zip, "w") as zf:
                    zf.writestr(evil, payload)
                    zf.writestr(MANIFEST_NAME, json.dumps(manifest))
                dest = os.path.join(self.root, "victim")
                with self.assertRaises(PortabilityError):
                    import_home(evil_zip, dest)
                self.assertFalse(os.path.exists(dest))
                self.assertFalse(os.path.exists(
                    os.path.join(self.root, "evil.txt")))

    def test_nonempty_dest_refused_without_force(self):
        export_home(self.home, self.zip_path)
        dest = os.path.join(self.root, "occupied")
        os.makedirs(dest)
        sentinel = os.path.join(dest, "keep.txt")
        with open(sentinel, "w", encoding="utf-8") as fh:
            fh.write("mine")
        with self.assertRaises(PortabilityError):
            import_home(self.zip_path, dest)
        with open(sentinel, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "mine")
        # Force replaces wholesale: sentinel gone, home verifies.
        report = import_home(self.zip_path, dest, force=True)
        self.assertTrue(report["ok"], report)
        self.assertTrue(report["forced"])
        self.assertFalse(os.path.exists(sentinel))
        self.assertTrue(Store(dest).verify()["ok"])

    def test_export_into_home_refused(self):
        inside = os.path.join(self.home, "export.zip")
        with self.assertRaises(PortabilityError):
            export_home(self.home, inside)
        self.assertFalse(os.path.exists(inside))


class TestExclusions(PortabilityTestCase):
    def test_lock_and_transients_excluded(self):
        with open(os.path.join(self.home, ".lock"), "w",
                  encoding="utf-8") as fh:
            fh.write(str(os.getpid()))
        os.makedirs(os.path.join(self.home, "__pycache__"), exist_ok=True)
        with open(os.path.join(self.home, "__pycache__", "x.pyc"),
                  "wb") as fh:
            fh.write(b"\x00")
        with open(os.path.join(self.home, "savepoint.json.tmp"),
                  "w", encoding="utf-8") as fh:
            fh.write("partial")
        manifest = export_home(self.home, self.zip_path)
        with zipfile.ZipFile(self.zip_path) as zf:
            names = zf.namelist()
        self.assertNotIn(".lock", names)
        self.assertFalse(any("__pycache__" in n for n in names))
        self.assertFalse(any(n.endswith(".tmp") for n in names))
        self.assertIn(".lock", manifest["excluded"])
        dest = os.path.join(self.root, "imported")
        import_home(self.zip_path, dest)
        self.assertFalse(os.path.exists(os.path.join(dest, ".lock")))


class TestWindowsPathSafety(PortabilityTestCase):
    """Windows spellings of traversal/collision must refuse at
    import (and verify) even with correct manifest hashes: the
    path check, not the hash check, is what fires. Nothing is
    written to the destination."""

    def _evil_zip(self, names, directories=()):
        payload = b"escape"
        manifest = {
            "format": "rhi-mynd-home-export",
            "format_version": 1,
            "exported_at": "2026-12-12T00:00:00+00:00",
            "mynd_version": __version__,
            "ledger_head": None,
            "files": {name: {
                "sha256": hashlib.sha256(payload).hexdigest(),
                "size": len(payload)} for name in names},
            "directories": list(directories),
            "excluded": [],
        }
        path = os.path.join(self.root, "evil.zip")
        with zipfile.ZipFile(path, "w") as zf:
            for name in names:
                zf.writestr(name, payload)
            for name in directories:
                zf.writestr(name + "/", b"")
            zf.writestr(MANIFEST_NAME, json.dumps(manifest))
        return path

    def _assert_refused(self, names, directories=()):
        evil = self._evil_zip(names, directories)
        dest = os.path.join(self.root, "victim")
        with self.assertRaises(PortabilityError):
            import_home(evil, dest)
        self.assertFalse(os.path.exists(dest))

    def test_trailing_dot_space_components_refused(self):
        for evil in (".. /evil.txt", ".../evil.txt",
                     "cold/.. /evil.txt", "ledger.jsonl.",
                     "ledger.jsonl ", "dir./evil.txt",
                     "dir /evil.txt"):
            with self.subTest(evil=evil):
                self._assert_refused([evil])

    def test_colon_ads_refused(self):
        for evil in ("ledger.jsonl:ads", "cold/ledger.jsonl:hidden",
                     "C:evil.txt"):
            with self.subTest(evil=evil):
                self._assert_refused([evil])

    def test_reserved_device_names_refused(self):
        for evil in ("CON", "con.txt", "PRN", "aux.json", "NUL",
                     "COM1", "com9.txt", "LPT1", "lpt9.log",
                     "cold/CON.txt"):
            with self.subTest(evil=evil):
                self._assert_refused([evil])

    def test_casefold_duplicate_entries_refused(self):
        self._assert_refused(["ledger.jsonl", "Ledger.jsonl"])
        self._assert_refused(["cold/a.txt"], directories=["COLD/A.TXT"])
        self._assert_refused(["manifest.json"])
        self._assert_refused(["Cold", "cold/a.txt"])

    def test_similar_legit_names_allowed_by_validator(self):
        # Non-firing controls: near-miss names that are safe on
        # Windows must not be refused by the path check (verify
        # reaches the ledger-head/hash stage, not a path error).
        for ok in ("console.txt", "com10.txt", "auxiliary.json",
                   "ledger.jsonl.bak", "my file.txt",
                   "cold/ledger-000001.jsonl.gz"):
            with self.subTest(ok=ok):
                evil = self._evil_zip([ok])
                try:
                    verify_export(evil)
                except PortabilityError as exc:
                    self.assertNotIn("path", str(exc))
                    self.assertNotIn("reserved", str(exc))
                    self.assertNotIn("case-fold", str(exc))

    def test_export_refuses_windows_unsafe_home_name(self):
        with open(os.path.join(self.home, "CON.txt"), "w",
                  encoding="utf-8") as fh:
            fh.write("device name")
        with self.assertRaises(PortabilityError):
            export_home(self.home, self.zip_path)
        self.assertFalse(os.path.exists(self.zip_path))


if __name__ == "__main__":
    unittest.main()
