"""Canon precision labeling prep (v1.5.0): frozen canon corpus,
labeler packet, and scoring pipeline.

Canon precision — the fraction of canons that are correct — is
NOT claimed by this module. What ships here is the instrument
that makes the measurement runnable when two human labelers
exist:

- a frozen corpus of canonized fragments exported from three
  benchmark regimes (long-horizon, retention, research loop),
  each with provenance (source, corroboration, used-survivals)
  and the evidence texts a labeler judges against, sealed with
  a manifest hash;
- a labeling protocol (``docs/CANON_PRECISION.md``): labelers
  judge each canon ``correct`` / ``incorrect`` /
  ``unverifiable`` against its cited sources; precision =
  correct / (correct + incorrect), unverifiable reported
  separately; two independent labelers, Cohen's kappa,
  disagreements adjudicated by source re-fetch;
- a labeler packet (canons + evidence, response template,
  instructions) zipped for hand-off;
- a scoring pipeline (kappa, per-labeler and consensus
  precision, adjudication list);
- a dry run with a scripted stand-in labeler (source-text
  containment) proving the pipeline end to end. The dry run is
  not a precision measurement.

The regimes are the benchmark regimes, so the corpus measures
canon quality on synthetic benchmark knowledge. A precision
number from human labels on this corpus would still be a
synthetic-regime number; the protocol says so.

Run:
    python3 -m benchmarks.corpora.canon_precision generate
    python3 -m benchmarks.corpora.canon_precision dry-run
    python3 -m benchmarks.corpora.canon_precision score \\
        labeler_a.csv labeler_b.csv [--out report.json]
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import sys
import tempfile
import zipfile

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from rhi_mynd.api import MyndSession  # noqa: E402
from rhi_mynd.coherence import normalize_prose  # noqa: E402
from rhi_mynd.memory import tokenize  # noqa: E402

CORPUS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "canon_precision")
SCHEMA = "rhi-mynd/canon-precision-corpus@1"
LABELS = ("correct", "incorrect", "unverifiable")
REGIMES = ("long_horizon", "retention", "research_loop",
           "catalog_fixture")


# -- regimes -------------------------------------------------------------------

def _canon_entry(frag, regime: str, evidence: list[dict]) -> dict:
    provenance = dict(frag.provenance or {})
    # Volatile provenance fields (wall-clock fetch stamps) are
    # excluded so the frozen corpus is reproducible byte-for-byte.
    for volatile in ("fetched_at", "fetched_seq", "learned_at"):
        provenance.pop(volatile, None)
    return {
        "regime": regime,
        "hash": frag.hash,
        "text": frag.text,
        "tier": frag.tier,
        "canon_provisional": bool(frag.canon_provisional),
        "stale": bool(frag.stale),
        "contested": bool(frag.contested),
        "used_survivals": int(frag.used_survivals),
        "rebirths_survived": int(frag.rebirths_survived),
        "provenance": provenance,
        "corroborated_by": [
            {"domain": c.get("domain", ""), "url": c.get("url", ""),
             "source_tier": c.get("source_tier", "")}
            for c in frag.corroborated_by],
        "evidence": evidence,
    }


def _evidence_for(frag, regime: str, corpus_by_url: dict) -> list[dict]:
    """Evidence texts a labeler judges the canon against: the
    source texts behind its provenance and corroborators. For
    memory-tier canons (benchmark ingest), the evidence is the
    ingested fact text itself, named as such."""
    evidence: list[dict] = []
    provenance = frag.provenance or {}
    urls = []
    if provenance.get("url"):
        urls.append(str(provenance["url"]))
    for corr in frag.corroborated_by:
        if corr.get("url"):
            urls.append(str(corr["url"]))
    for url in sorted(set(urls)):
        text = corpus_by_url.get(url)
        if text:
            evidence.append({"source": url, "text": text})
    if not evidence:
        evidence.append({
            "source": f"benchmark ingest ({regime} regime)",
            "text": frag.text,
        })
    return evidence


def _regime_long_horizon() -> list[dict]:
    """The v1.0 long-horizon regime at the shipped window (20):
    50 facts, durable targets touched through 1,150 ingest
    pulses, ephemeral facts dropped after block 80."""
    from benchmarks.provisional_long_horizon import (
        BLOCKS, EPHEMERAL, EPHEMERAL_BLOCKS, TARGETS, _configured_home,
        _filler)
    from benchmarks.tasks import FACTS, QUERIES

    entries: list[dict] = []
    with tempfile.TemporaryDirectory() as td:
        home = _configured_home(td, {"canon_provisional_window": 20})
        with MyndSession.open(home) as session:
            for text, _kw in FACTS:
                session.ingest(text, source="long-horizon")
            for b in range(BLOCKS):
                for k in (0, 1):
                    session.ingest(TARGETS[(2 * b + k) % 20][0],
                                   source="long-horizon")
                session.ingest(_filler(b), source="long-horizon")
                if b < EPHEMERAL_BLOCKS:
                    session.ingest(EPHEMERAL[b % len(EPHEMERAL)][0],
                                   source="long-horizon")
                else:
                    session.ingest(_filler(1000 + b),
                                   source="long-horizon")
                for k in (0, 1):
                    session.ask(QUERIES[(2 * b + 10 + k) % 20][0])
            for frag in session.mind.memory.fragments():
                if frag.canon:
                    entries.append(_canon_entry(
                        frag, "long_horizon",
                        _evidence_for(frag, "long_horizon", {})))
    return entries


def _regime_retention() -> list[dict]:
    """The retention benchmark regime: ingest the 50 facts, ask
    the 20 recall queries."""
    from benchmarks.tasks import FACTS, QUERIES

    entries: list[dict] = []
    with tempfile.TemporaryDirectory() as td:
        with MyndSession.open(os.path.join(td, "home")) as session:
            for text, _kw in FACTS:
                session.ingest(text, source="benchmark")
            for query, _idx in QUERIES:
                session.ask(query, k=5)
            for frag in session.mind.memory.fragments():
                if frag.canon:
                    entries.append(_canon_entry(
                        frag, "retention",
                        _evidence_for(frag, "retention", {})))
    return entries


def _regime_research_loop() -> list[dict]:
    """The research-loop regime: fake web corpus through the real
    ResearchOrgan; canons include web-derived, corroborated
    knowledge with source URLs."""
    from benchmarks.run import _configured_home
    from benchmarks.tasks import (
        COLLAPSE_TEXT, RESEARCH_ALLOWLIST, RESEARCH_CORPUS,
        RESEARCH_SEED_CANON)
    from rhi_mynd.oct1 import compute as oct_compute
    from rhi_mynd.rebirth import execute_rebirth

    overrides = {
        "world": {"http_enabled": True,
                  "http_allowlist": RESEARCH_ALLOWLIST,
                  "allow_http": False},
        "research": {"enabled": True, "search_provider": "fake",
                     "fake_corpus": RESEARCH_CORPUS,
                     "max_fetches_per_pulse": 6,
                     "max_fetches_per_day": 50},
    }
    corpus_by_url = dict(RESEARCH_CORPUS)

    def drive_rebirth(session) -> None:
        state = oct_compute(session.mind.memory.pattern_counts(),
                            session.mind.threshold,
                            session.mind.require_drag)
        if state.collapsed:
            execute_rebirth(
                session.mind.memory, session.mind.ledger, state,
                session.mind.threshold, session.mind.require_drag,
                protection_threshold=(
                    session.mind.retention_protection_threshold),
                protection_lambda=session.mind.retention_protection_lambda,
                relief_max_passes=session.mind.relief_max_passes,
                relief_protected_exponent=(
                    session.mind.relief_protected_exponent))

    entries: list[dict] = []
    with tempfile.TemporaryDirectory() as td:
        home = _configured_home(td, overrides)
        with MyndSession.open(home) as session:
            session.ingest(RESEARCH_SEED_CANON, source="benchmark")
            session.ask("winter wheat north field")
            fillers = [
                "quartz lantern flickers beside the frozen harbor",
                "velvet compass points toward unmapped orchards",
                "silent abacus counts falling maple seeds",
                "copper kettle hums beneath winter windows",
                "paper crane drifts over midnight reservoirs",
                "amber telescope gathers distant comet light",
                "willow basket carries river polished stones",
                "iron key unlocks the garden archive door",
                "marble staircase winds toward quiet observatories",
                "cedar violin echoes through empty cathedrals",
            ]
            for _round in range(6):
                for text in fillers:
                    session.mind.memory.add(text)
                for _ in range(8):
                    session.mind.memory.add(COLLAPSE_TEXT)
                session.ask("winter wheat north field")
                drive_rebirth(session)
                if any(c["text"] == RESEARCH_SEED_CANON
                       for c in session.status()["canons"]):
                    break
            # Unanswered asks become research gaps (the benchmark
            # regime asks its research questions before learning).
            from benchmarks.tasks import RESEARCH_QUESTIONS
            for question, _kw, _exp in RESEARCH_QUESTIONS:
                session.ask(question, k=5)
            session.learn("basalt volcanic cliff")
            session.learn("north field wheat country")
            for _ in range(6):
                session.research_pulse()
                goals = session.research_status()["goals"]
                if goals and all(g["status"] != "open" for g in goals):
                    break
            # Asks grant retrieval protection + used marks, which
            # the canon ladder requires; the benchmark regime
            # asks its research questions here too.
            for question in ("harbor lighthouse flashes night",
                             "granite quarry stone bridge",
                             "basalt volcanic cliff layers"):
                session.ask(question, k=5)
            # Canonization drive: promoted claims ratify through
            # selection cycles; contested/claim-tier must not.
            for _round in range(8):
                for _ in range(8):
                    session.mind.memory.add(COLLAPSE_TEXT)
                session.ask("harbor lighthouse flashes night")
                session.ask("granite quarry stone bridge")
                drive_rebirth(session)
            for frag in session.mind.memory.fragments():
                if frag.canon:
                    entries.append(_canon_entry(
                        frag, "research_loop",
                        _evidence_for(frag, "research_loop",
                                      corpus_by_url)))
    return entries


def _regime_catalog_fixture() -> list[dict]:
    """Catalog fixture regime: the 30 benchmark questions through
    the real CatalogOrgan with recorded-style fixture responses;
    promoted claims are driven through the rebirth ladder so
    web-derived canons with structured provenance enter the
    corpus."""
    from benchmarks.catalog_qa import (
        ALL_HOSTS, QUESTIONS, _fixture_fetcher)
    from benchmarks.tasks import COLLAPSE_TEXT
    from rhi_mynd.catalog import CatalogOrgan
    from rhi_mynd.lattice import WorldPolicy
    from rhi_mynd.oct1 import compute as oct_compute
    from rhi_mynd.rebirth import execute_rebirth
    from rhi_mynd.research import ResearchOrgan
    from rhi_mynd.store import Store
    from rhi_mynd.world import WorldInterface

    entries: list[dict] = []
    for spec in QUESTIONS:
        with tempfile.TemporaryDirectory() as td:
            home = os.path.join(td, "brain")
            store = Store(home)
            mind = store.open()
            try:
                policy = WorldPolicy(
                    inbox_roots=[os.path.join(home, "inbox")],
                    outbox_dir=os.path.join(home, "outbox"),
                    http_enabled=True, http_allowlist=list(ALL_HOSTS))
                world = WorldInterface(home, policy, mind.gate,
                                       mind.ledger)
                world.ensure_dirs()
                research = ResearchOrgan(
                    mind, world, config={"max_fetches_per_day": 1000})
                organ = CatalogOrgan(
                    mind, world, research, home,
                    config={"enabled": True, "top_k": 5,
                            "max_fetches_per_ask": 10},
                    fetcher=_fixture_fetcher(spec["fixtures"]),
                    now_fn=lambda: 1000.0)
                organ.ask_catalog(spec["q"])

                def drive() -> None:
                    state = oct_compute(mind.memory.pattern_counts(),
                                        mind.threshold,
                                        mind.require_drag)
                    if state.collapsed:
                        execute_rebirth(
                            mind.memory, mind.ledger, state,
                            mind.threshold, mind.require_drag,
                            protection_threshold=(
                                mind.retention_protection_threshold),
                            protection_lambda=(
                                mind.retention_protection_lambda),
                            relief_max_passes=mind.relief_max_passes,
                            relief_protected_exponent=(
                                mind.relief_protected_exponent))

                for _round in range(8):
                    for _ in range(8):
                        mind.memory.add(COLLAPSE_TEXT)
                    organ.ask_catalog(spec["q"])
                    drive()
                for frag in mind.memory.fragments():
                    if frag.canon and frag.provenance:
                        evidence = []
                        urls = []
                        if frag.provenance.get("url"):
                            urls.append(str(frag.provenance["url"]))
                        for corr in frag.corroborated_by:
                            if corr.get("url"):
                                urls.append(str(corr["url"]))
                        for url in sorted(set(urls)):
                            text = next(
                                (t for h, t in spec["fixtures"].items()
                                 if h in url), None)
                            if text:
                                evidence.append({"source": url,
                                                 "text": text})
                        if not evidence:
                            evidence = _evidence_for(
                                frag, "catalog_fixture", {})
                        entries.append(_canon_entry(
                            frag, "catalog_fixture", evidence))
            finally:
                store.release_lock()
    return entries


# -- corpus assembly -------------------------------------------------------------

def build_corpus() -> list[dict]:
    """Run the three regimes and merge canons, deduped by content
    hash (first regime wins; all regimes recorded). Deterministic
    given the shipped code and config."""
    by_hash: dict[str, dict] = {}
    for regime, runner in (("long_horizon", _regime_long_horizon),
                           ("retention", _regime_retention),
                           ("research_loop", _regime_research_loop),
                           ("catalog_fixture", _regime_catalog_fixture)):
        for entry in runner():
            existing = by_hash.get(entry["hash"])
            if existing is None:
                entry = dict(entry)
                entry["regimes"] = [regime]
                by_hash[entry["hash"]] = entry
            else:
                existing["regimes"].append(regime)
                # Prefer the entry carrying source evidence over a
                # bare benchmark-ingest evidence stub.
                if (len(entry["evidence"]) > len(existing["evidence"])
                        or (entry["provenance"]
                            and not existing["provenance"])):
                    regimes = existing["regimes"]
                    entry = dict(entry)
                    entry["regimes"] = regimes
                    by_hash[entry["hash"]] = entry
    canons = [by_hash[h] for h in sorted(by_hash)]
    for index, canon in enumerate(canons, start=1):
        canon["canon_id"] = f"C-{index:04d}"
        canon["regime"] = canon["regimes"][0]
    return canons


def _canonical_json(obj) -> bytes:
    return json.dumps(obj, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def corpus_sha256(canons: list[dict]) -> str:
    return hashlib.sha256(_canonical_json(canons)).hexdigest()


def build_manifest(canons: list[dict]) -> dict:
    regimes: dict[str, int] = {}
    for canon in canons:
        for regime in canon["regimes"]:
            regimes[regime] = regimes.get(regime, 0) + 1
    return {
        "schema": SCHEMA,
        "generator": "benchmarks/corpora/canon_precision.py",
        "canon_count": len(canons),
        "regimes": regimes,
        "corpus_sha256": corpus_sha256(canons),
        "labels": list(LABELS),
        "precision_definition": (
            "precision = correct / (correct + incorrect); "
            "unverifiable reported separately, never folded "
            "into either side"),
        "honest_limits": [
            "Benchmark regimes are synthetic; human labels on "
            "this corpus measure canon quality on benchmark "
            "knowledge, not on real-world input.",
            "Memory-tier canons cite the benchmark ingest text "
            "as evidence; judging them verifies retention "
            "fidelity, not world truth. Web-derived canons "
            "(research_loop regime) cite source texts.",
        ],
    }


LABELER_INSTRUCTIONS = """# Canon precision — labeler instructions

You are judging canonized statements from an AI memory system.
For each canon, decide whether the statement is supported by
its cited evidence.

Labels:

- `correct` — the evidence supports the canon as stated.
- `incorrect` — the evidence contradicts the canon, or the
  canon states something the evidence does not support (a
  wrong value, a wrong attribution, an unsupported addition).
- `unverifiable` — the evidence neither supports nor
  contradicts the canon (missing source, ambiguous text).

Rules:

- Judge against the cited evidence only, not your own world
  knowledge. If the evidence is a benchmark ingest text, judge
  whether the canon faithfully carries that text.
- Work independently. Do not discuss canons with the other
  labeler.
- Label every canon. Use the notes column for anything a
  re-fetch should check.
- Record labels in `response_template.csv` (one row per canon:
  canon_id, label, notes).

Full protocol: `docs/CANON_PRECISION.md` in the RHI Mynd
repository.
"""


def _response_template(canons: list[dict]) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["canon_id", "label", "notes"])
    for canon in canons:
        writer.writerow([canon["canon_id"], "", ""])
    return out.getvalue()


def _labeler_view(canons: list[dict]) -> list[dict]:
    return [{
        "canon_id": c["canon_id"],
        "text": c["text"],
        "evidence": c["evidence"],
        "provenance": {
            "url": c["provenance"].get("url", ""),
            "domain": c["provenance"].get("domain", ""),
            "source_tier": c["provenance"].get("source_tier", ""),
        },
        "corroborated_by": c["corroborated_by"],
    } for c in canons]


def _write_zip(path: str, members: dict[str, str]) -> None:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in sorted(members):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, members[name])


def write_corpus(out_dir: str = CORPUS_DIR) -> dict:
    canons = build_corpus()
    manifest = build_manifest(canons)
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "canons.json"), "w",
              encoding="utf-8") as fh:
        json.dump(canons, fh, indent=1, sort_keys=True)
        fh.write("\n")
    with open(os.path.join(out_dir, "manifest.json"), "w",
              encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=1, sort_keys=True)
        fh.write("\n")
    packet_dir = os.path.join(out_dir, "labeler_packet")
    os.makedirs(packet_dir, exist_ok=True)
    packet_json = json.dumps(_labeler_view(canons), indent=1,
                             sort_keys=True) + "\n"
    template = _response_template(canons)
    with open(os.path.join(packet_dir, "canons_for_labelers.json"), "w",
              encoding="utf-8") as fh:
        fh.write(packet_json)
    with open(os.path.join(packet_dir, "response_template.csv"), "w",
              encoding="utf-8") as fh:
        fh.write(template)
    with open(os.path.join(packet_dir, "LABELER_INSTRUCTIONS.md"), "w",
              encoding="utf-8") as fh:
        fh.write(LABELER_INSTRUCTIONS)
    _write_zip(os.path.join(out_dir, "labeler_packet.zip"), {
        "canons_for_labelers.json": packet_json,
        "response_template.csv": template,
        "LABELER_INSTRUCTIONS.md": LABELER_INSTRUCTIONS,
    })
    return manifest


def load_canons(out_dir: str = CORPUS_DIR) -> list[dict]:
    with open(os.path.join(out_dir, "canons.json"),
              encoding="utf-8") as fh:
        return json.load(fh)


# -- scoring ---------------------------------------------------------------------

def cohens_kappa(labels_a: dict, labels_b: dict,
                 categories: tuple = LABELS) -> dict:
    ids = sorted(set(labels_a) & set(labels_b))
    if not ids:
        raise ValueError("no canon ids labeled by both labelers")
    confusion = {a: {b: 0 for b in categories} for a in categories}
    for cid in ids:
        la, lb = labels_a[cid], labels_b[cid]
        if la not in categories or lb not in categories:
            raise ValueError(
                f"canon {cid}: label outside {categories}: "
                f"{la!r}/{lb!r}")
        confusion[la][lb] += 1
    n = len(ids)
    observed = sum(confusion[c][c] for c in categories) / n
    expected = 0.0
    for c in categories:
        pa = sum(confusion[c][b] for b in categories) / n
        pb = sum(confusion[a][c] for a in categories) / n
        expected += pa * pb
    kappa = ((observed - expected) / (1.0 - expected)
             if expected < 1.0 else 1.0)
    return {"kappa": round(kappa, 4),
            "observed_agreement": round(observed, 4),
            "expected_agreement": round(expected, 4),
            "n": n, "confusion": confusion}


def _precision(labels: dict) -> dict:
    correct = sum(1 for v in labels.values() if v == "correct")
    incorrect = sum(1 for v in labels.values() if v == "incorrect")
    unverifiable = sum(1 for v in labels.values()
                       if v == "unverifiable")
    denom = correct + incorrect
    return {
        "correct": correct, "incorrect": incorrect,
        "unverifiable": unverifiable,
        "precision": round(correct / denom, 4) if denom else None,
    }


def score_labels(canons: list[dict], labels_a: dict,
                 labels_b: dict) -> dict:
    """Kappa, per-labeler and consensus precision, and the
    adjudication list (canons the labelers split on — protocol
    adjudicates these by source re-fetch)."""
    kappa = cohens_kappa(labels_a, labels_b)
    consensus = {cid: labels_a[cid] for cid in labels_a
                 if labels_b.get(cid) == labels_a[cid]}
    by_id = {c["canon_id"]: c for c in canons}
    adjudication = []
    rows = []
    for canon in canons:
        cid = canon["canon_id"]
        row = {"canon_id": cid, "hash": canon["hash"],
               "regimes": canon["regimes"],
               "label_a": labels_a.get(cid),
               "label_b": labels_b.get(cid),
               "consensus_label": consensus.get(cid)}
        rows.append(row)
        if (labels_a.get(cid) and labels_b.get(cid)
                and labels_a[cid] != labels_b[cid]):
            adjudication.append({
                "canon_id": cid, "text": canon["text"],
                "label_a": labels_a[cid], "label_b": labels_b[cid],
                "evidence_sources": [e["source"]
                                     for e in canon["evidence"]],
                "adjudication": "source re-fetch (protocol)",
            })
    return {
        "schema": "rhi-mynd/canon-precision-score@1",
        "kappa": kappa,
        "precision_labeler_a": _precision(labels_a),
        "precision_labeler_b": _precision(labels_b),
        "precision_consensus": _precision(consensus),
        "consensus_canons": len(consensus),
        "adjudication_list": adjudication,
        "canons": rows,
        "publish_all_canons": True,
    }


def read_labels_csv(path: str) -> dict:
    labels: dict[str, str] = {}
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            label = (row.get("label") or "").strip()
            if label:
                labels[row["canon_id"].strip()] = label
    return labels


# -- dry run (pipeline proof only) -------------------------------------------------

def _numbers(text: str) -> set:
    return {tok for tok in tokenize(text)
            if any(ch.isdigit() for ch in tok)}


def standin_labeler(canon: dict, strict: bool = False) -> str:
    """Scripted stand-in: source-text containment. Correct when
    the canon text is contained in an evidence text; incorrect
    when the canon carries a number no evidence text carries;
    unverifiable otherwise. The strict variant additionally
    accepts token-subset containment (every canon token present
    in an evidence text), which disagrees with substring
    containment on canons backed by structured source dumps —
    exercising the kappa and adjudication paths in the dry
    run."""
    canon_norm = normalize_prose(canon["text"])
    evidence_norms = [normalize_prose(e["text"])
                      for e in canon["evidence"]]
    contained = any(canon_norm and canon_norm in ev
                    for ev in evidence_norms)
    if strict and not contained:
        canon_tokens = set(canon_norm.split())
        contained = bool(canon_tokens) and any(
            canon_tokens <= set(ev.split())
            for ev in evidence_norms)
    if contained:
        return "correct"
    canon_numbers = _numbers(canon["text"])
    evidence_numbers: set = set()
    for ev in canon["evidence"]:
        evidence_numbers |= _numbers(ev["text"])
    if canon_numbers and not canon_numbers <= evidence_numbers:
        return "incorrect"
    return "unverifiable"


def dry_run(canons: list[dict] | None = None) -> dict:
    canons = canons if canons is not None else load_canons()
    labels_a = {c["canon_id"]: standin_labeler(c) for c in canons}
    labels_b = {c["canon_id"]: standin_labeler(c, strict=True)
                for c in canons}
    report = score_labels(canons, labels_a, labels_b)
    report["dry_run"] = {
        "labeler_a": "scripted containment stand-in",
        "labeler_b": "scripted token-subset stand-in",
        "honest_limits": [
            "Pipeline proof only: scripted containment labels "
            "are not human judgments and the precision figures "
            "here are not a canon precision measurement.",
            "Memory-tier canons carry their own ingest text as "
            "evidence, so containment is near-tautological for "
            "them; human labeling is the measurement.",
        ],
    }
    return report


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    command = argv[0] if argv else "dry-run"
    if command == "generate":
        manifest = write_corpus()
        print(json.dumps(manifest, indent=1, sort_keys=True))
        return 0
    if command == "dry-run":
        report = dry_run()
        out = os.path.join(CORPUS_DIR, "dry_run_results.json")
        with open(out, "w", encoding="utf-8") as fh:
            json.dump(report, fh, indent=1, sort_keys=True)
            fh.write("\n")
        print(f"kappa={report['kappa']['kappa']} "
              f"consensus_precision="
              f"{report['precision_consensus']['precision']} "
              f"adjudication={len(report['adjudication_list'])}")
        print(f"wrote {out}")
        return 0
    if command == "score":
        if len(argv) < 3:
            print("usage: score <labeler_a.csv> <labeler_b.csv> "
                  "[--out report.json]", file=sys.stderr)
            return 2
        report = score_labels(load_canons(), read_labels_csv(argv[1]),
                              read_labels_csv(argv[2]))
        out = None
        if "--out" in argv:
            out = argv[argv.index("--out") + 1]
        text = json.dumps(report, indent=1, sort_keys=True)
        if out:
            with open(out, "w", encoding="utf-8") as fh:
                fh.write(text + "\n")
            print(f"wrote {out}")
        else:
            print(text)
        return 0
    print(f"unknown command {command!r}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
