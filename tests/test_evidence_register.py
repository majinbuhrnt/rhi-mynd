"""Evidence-register checks.

The register uses a strict YAML subset so the test suite needs no
third-party YAML package:

- full-line comments and blank lines are ignored;
- top-level scalar keys appear before ``claims:``;
- each claim starts with ``  - id: ...``;
- claim fields are single-line ``    key: value`` pairs;
- values are ``null``, a bare token/date, or a JSON-style
  double-quoted string.

Artifact rule: repo-relative artifact paths must exist under the
repository root. External artifacts are exempt from the existence
check only when they start with ``doi:``, ``https://``, or
``http://``.
"""

import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REGISTER = ROOT / "EVIDENCE_REGISTER.yaml"

STATUSES = {"demonstrated", "planned", "open_defect", "not_claimed"}
VERIFIED_BY = {
    "test_suite",
    "conformance",
    "benchmark",
    "offline_replay",
    "live_retest",
}
REQUIRED_FIELDS = {
    "id",
    "claim",
    "status",
    "artifact",
    "verified",
    "verified_by",
    "boundary",
}
REQUIRED_IDS = {
    "ledger_hash_chain_tail_truncation",
    "determinism_event_sequence",
    "restart_continuity",
    "gate_discipline_adversarial",
    "oct_rebirth_invariant_public_ledgers",
    "retention_recall_8_of_20",
    "research_trust_tiers",
    "reasoning_gate_discipline",
    "provisional_canons_negative_result",
    "fifteen_d_scoring",
    "rcap_validation",
    "live_model_validation",
    "rater_independence",
    "canon_precision",
    "pypi_availability",
    "zenodo_availability",
}
EXTERNAL_PREFIXES = ("doi:", "https://", "http://")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TOP_LEVEL_RE = re.compile(r"^([a-z_]+): (.*)$")
CLAIM_START_RE = re.compile(r"^  - id: (.+)$")
FIELD_RE = re.compile(r"^    ([a-z_]+): (.*)$")


def parse_scalar(raw):
    raw = raw.strip()
    if raw == "null":
        return None
    if raw.startswith('"'):
        return json.loads(raw)
    return raw


def parse_register(text):
    if "\t" in text:
        raise AssertionError("evidence register must not contain tabs")

    top_level = {}
    claims = []
    in_claims = False
    current = None

    for lineno, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        if line == "claims:":
            in_claims = True
            continue

        if not in_claims:
            match = TOP_LEVEL_RE.match(line)
            if not match:
                raise AssertionError(f"line {lineno}: bad top-level line: {line!r}")
            top_level[match.group(1)] = parse_scalar(match.group(2))
            continue

        start = CLAIM_START_RE.match(line)
        if start:
            current = {"id": parse_scalar(start.group(1))}
            claims.append(current)
            continue

        field = FIELD_RE.match(line)
        if field and current is not None:
            key = field.group(1)
            if key in current:
                raise AssertionError(f"line {lineno}: duplicate field {key!r}")
            current[key] = parse_scalar(field.group(2))
            continue

        raise AssertionError(f"line {lineno}: line outside strict subset: {line!r}")

    if not in_claims:
        raise AssertionError("evidence register has no claims: section")
    return top_level, claims


class EvidenceRegisterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = REGISTER.read_text(encoding="utf-8")
        cls.top_level, cls.claims = parse_register(cls.text)

    def test_register_parses_with_expected_title(self):
        self.assertEqual(self.top_level.get("schema"), "rhi-mynd/evidence-register@1")
        self.assertEqual(self.top_level.get("title"), "RHI Mynd evidence register")
        self.assertRegex(str(self.top_level.get("last_reviewed")), DATE_RE)
        self.assertGreaterEqual(len(self.claims), len(REQUIRED_IDS))

    def test_required_claims_present_and_ids_unique(self):
        ids = [claim["id"] for claim in self.claims]
        self.assertEqual(len(ids), len(set(ids)), "claim ids must be unique")
        self.assertTrue(REQUIRED_IDS.issubset(set(ids)))

    def test_claim_fields_statuses_and_boundaries(self):
        seen_statuses = set()
        for claim in self.claims:
            with self.subTest(claim=claim.get("id")):
                self.assertTrue(REQUIRED_FIELDS.issubset(claim.keys()))
                self.assertIn(claim["status"], STATUSES)
                seen_statuses.add(claim["status"])
                self.assertIsInstance(claim["claim"], str)
                self.assertTrue(claim["claim"].strip())
                self.assertIsInstance(claim["boundary"], str)
                self.assertTrue(claim["boundary"].strip())
                if claim["verified_by"] is not None:
                    self.assertIn(claim["verified_by"], VERIFIED_BY)
                if claim["status"] == "demonstrated":
                    self.assertRegex(str(claim["verified"]), DATE_RE)
                    self.assertIn(claim["verified_by"], VERIFIED_BY)
        self.assertEqual(seen_statuses, STATUSES)

    def test_artifact_paths_exist_or_are_external(self):
        for claim in self.claims:
            artifact = claim["artifact"]
            with self.subTest(claim=claim["id"], artifact=artifact):
                self.assertIsNotNone(artifact)
                self.assertIsInstance(artifact, str)
                self.assertTrue(artifact.strip())
                if artifact.startswith(EXTERNAL_PREFIXES):
                    continue
                path = Path(artifact)
                self.assertFalse(path.is_absolute(), "artifact path must be repo-relative")
                self.assertNotIn("..", path.parts, "artifact path must stay in repo")
                self.assertTrue((ROOT / path).exists(), f"missing artifact: {artifact}")

    def test_negative_and_open_claims_name_next_step(self):
        for claim in self.claims:
            if claim["status"] in {"planned", "open_defect", "not_claimed"}:
                with self.subTest(claim=claim["id"]):
                    self.assertIsInstance(claim.get("next_step"), str)
                    self.assertTrue(claim["next_step"].strip())

    def test_package_register_copy_byte_identical(self):
        # The register ships inside the package (frozen app /
        # wheel) as rhi_mynd/EVIDENCE_REGISTER.yaml; the two
        # copies must never drift — a claim edited in one copy
        # only is a claim the shipped app does not make (or
        # vice versa).
        package_copy = (ROOT / "rhi_mynd" / "EVIDENCE_REGISTER.yaml")
        self.assertTrue(package_copy.exists(),
                        "package register copy missing")
        self.assertEqual(package_copy.read_bytes(),
                         REGISTER.read_bytes(),
                         "root and package EVIDENCE_REGISTER.yaml "
                         "differ; edit both copies identically")

    def test_readme_links_register_from_honest_limits(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        honest_limits = readme.split("## Honest limits", 1)[1].split(
            "## What would make this legit", 1
        )[0]
        self.assertIn("[EVIDENCE_REGISTER.yaml](EVIDENCE_REGISTER.yaml)", honest_limits)


if __name__ == "__main__":
    unittest.main()
