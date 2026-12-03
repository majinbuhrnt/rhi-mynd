"""Coherence P6 calibration prep (v1.5.0): frozen labeled corpus,
labeler packet, and scoring pipeline for the Δ bands.

MVS-1 property P6 — bands calibrated against hand-labeled data —
is NOT claimed by this module. What ships here is the instrument
that makes P6 runnable when two human labelers exist:

- a deterministic, seeded corpus of >=200 claim-fragment pairs on
  the ``mynd-claim-fragment@1`` surface across the agreement
  spectrum (identical, paraphrase, partial overlap, numeric
  near-miss, direct contradiction, unrelated), frozen with a
  manifest hash;
- construction labels recorded SEPARATELY from the labeler
  packet. Construction labels describe how each pair was built;
  they are not ground truth and must never be shown to labelers
  or treated as calibration data;
- a labeler packet (pairs without construction labels, response
  template, instructions) zipped for hand-off;
- a scoring pipeline (Cohen's kappa between two labelers, band
  fitting under the predeclared rule in
  ``docs/COHERENCE_CALIBRATION.md``, publish-all-pairs output);
- a dry run that exercises the pipeline end to end with
  construction labels as a stand-in labeler. The dry run proves
  the pipeline; it is not calibration and its fitted bands must
  not be adopted.

Label scale (what labelers judge): do the two records make the
same claim?

- ``agree``    — same claim (rewording allowed);
- ``partial``  — overlapping claims with a material difference
  (a value off by a little, an added qualifier, a missing part);
- ``disagree`` — contradictory claims, or claims about different
  things.

Band mapping under test: ALLOW <-> agree, AMBER <-> partial,
VETO <-> disagree.

Run:
    python3 -m benchmarks.corpora.coherence_calibration generate
    python3 -m benchmarks.corpora.coherence_calibration dry-run
    python3 -m benchmarks.corpora.coherence_calibration score \\
        labeler_a.csv labeler_b.csv [--out report.json]
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import random
import sys
import zipfile

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from rhi_mynd.coherence import (  # noqa: E402
    ALLOW_FLOOR,
    AMBER_FLOOR,
    CLAIM_FRAGMENT_SURFACE,
    band,
    delta_detail,
    normalize_prose,
)

CORPUS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "coherence")
SCHEMA = "rhi-mynd/coherence-calibration-corpus@1"
SEED = 20261203
PAIRS_PER_KIND = 36
KINDS = ("identical", "paraphrase", "partial_overlap",
         "numeric_near_miss", "direct_contradiction", "unrelated")
LABELS = ("agree", "partial", "disagree")
BAND_TO_LABEL = {"ALLOW": "agree", "AMBER": "partial", "VETO": "disagree"}
LABEL_TO_BAND = {v: k for k, v in BAND_TO_LABEL.items()}

# Construction label per kind: how the pair was BUILT. Recorded
# separately from the labeler packet; not ground truth.
CONSTRUCTION_LABEL = {
    "identical": "agree",
    "paraphrase": "agree",
    "partial_overlap": "partial",
    "numeric_near_miss": "partial",
    "direct_contradiction": "disagree",
    "unrelated": "disagree",
}

# -- corpus construction -------------------------------------------------------

_SUBJECTS = (
    "the harbor lighthouse", "the granite quarry", "the north field",
    "the basalt cliff", "the river ferry", "the mountain observatory",
    "the coastal marsh", "the iron bridge", "the desert well",
    "the forest trail", "the harbor market", "the stone tower",
    "the copper kettle", "the orchard gate", "the museum archive",
    "the workshop lathe", "the library reading room", "the mountain trail",
    "the velvet curtain", "the sailor charts", "the baker oven",
    "the astronomer telescope", "the gardener shed", "the blacksmith anvil",
    "the violinist bow", "the beekeeper apiary", "the cartographer map",
    "the plumber wrench", "the teacher classroom", "the pilot cockpit",
    "the fisherman net", "the mason trowel", "the dancer studio",
    "the farmer barley", "the surgeon scalpel", "the potter kiln",
    "the electrician panel", "the historian manuscript",
    "the chemist flask", "the geologist hammer",
)
_VERBS = (
    ("flashes", "blinks"), ("employs", "hires"), ("yields", "produces"),
    ("rises", "climbs"), ("crosses", "traverses"), ("records", "logs"),
    ("shelters", "hosts"), ("spans", "bridges"), ("holds", "contains"),
    ("climbs", "ascends"), ("opens", "starts"), ("stands", "rises"),
    ("stores", "keeps"), ("needs", "requires"), ("locks", "secures"),
    ("closes", "shuts"), ("whistles", "sings"), ("hangs", "drapes"),
    ("supplies", "provides"), ("charts", "maps"), ("kneads", "works"),
    ("tracks", "follows"), ("prunes", "trims"), ("hammers", "strikes"),
    ("rosins", "coats"), ("inspects", "checks"), ("draws", "sketches"),
    ("fixes", "repairs"), ("grades", "marks"), ("checks", "tests"),
    ("mends", "patches"), ("mixes", "blends"), ("rehearses", "practices"),
    ("harvests", "gathers"), ("scrubs", "cleans"), ("glazes", "fires"),
    ("replaces", "swaps"), ("transcribes", "copies"), ("titrates", "measures"),
    ("samples", "collects"),
)
_UNITS = ("units", "meters", "crates", "liters", "stones", "steps",
          "baskets", "barrels")
_CONTEXTS = ("each season", "every morning", "during winter",
             "before sunrise", "at dusk", "each week")
_DOMAINS = ("alpha.example", "beta.example", "gamma.example",
            "delta.example", "epsilon.example")
_TIERS = ("canon_eligible", "claim", "memory")
_PARTIAL_CLAUSES = (
    "near the old mill", "under the stone arch", "beside the north gate",
    "during the dry months", "after the spring rains",
    "along the lower path", "behind the cedar fence",
    "across the shallow ford",
)


def _record(text: str, tier: str, contested: bool,
            domain: str | None) -> dict:
    """Project text onto the claim-fragment surface fields, the
    same projection coherence.fragment_record performs (bigram
    patterns from normalized tokens)."""
    tokens = normalize_prose(text).split()
    patterns = (
        [f"{tokens[i]} {tokens[i + 1]}" for i in range(len(tokens) - 1)]
        if len(tokens) >= 2 else tokens)
    record = {"tier": tier, "contested": contested,
              "patterns": patterns, "text": text}
    if domain is not None:
        record["source_domain"] = domain
    return record


def _base_fact(rng: random.Random, used: set) -> dict:
    while True:
        subject = rng.choice(_SUBJECTS)
        verb, synonym = rng.choice(_VERBS)
        value = rng.randint(3, 480)
        unit = rng.choice(_UNITS)
        context = rng.choice(_CONTEXTS)
        key = (subject, verb, value, unit, context)
        if key not in used:
            used.add(key)
            return {"subject": subject, "verb": verb,
                    "synonym": synonym, "value": value,
                    "unit": unit, "context": context}


def _fact_text(fact: dict, verb: str | None = None,
               value: int | None = None, extra: str = "") -> str:
    text = (f"{fact['subject']} {verb or fact['verb']} "
            f"{fact['value'] if value is None else value} "
            f"{fact['unit']} {fact['context']}")
    return f"{text} {extra}".strip()


def generate_pairs(seed: int = SEED,
                   pairs_per_kind: int = PAIRS_PER_KIND) -> list[dict]:
    """Deterministic corpus pairs. Each pair: {pair_id, kind, a, b}
    where a/b are claim-fragment surface records. Pair order is
    shuffled with the same seed so kinds are not blocked."""
    rng = random.Random(seed)
    used: set = set()
    pairs: list[dict] = []
    for kind in KINDS:
        for _ in range(pairs_per_kind):
            fact = _base_fact(rng, used)
            tier = rng.choice(_TIERS)
            domain = rng.choice(_DOMAINS)
            base_text = _fact_text(fact)
            a = _record(base_text, tier, False, domain)
            if kind == "identical":
                b = _record(base_text, tier, False, domain)
            elif kind == "paraphrase":
                # Synonym verb + context fronted: same claim,
                # different surface wording.
                b_text = (f"{fact['context']} {fact['subject']} "
                          f"{fact['synonym']} {fact['value']} "
                          f"{fact['unit']}")
                b = _record(b_text, tier, False, domain)
            elif kind == "partial_overlap":
                clause = rng.choice(_PARTIAL_CLAUSES)
                b = _record(_fact_text(fact, extra=clause), tier,
                            False, domain)
            elif kind == "numeric_near_miss":
                delta_v = rng.choice((1, 2, 3, -1, -2))
                near = max(1, fact["value"] + delta_v)
                if near == fact["value"]:
                    near = fact["value"] + 1
                b = _record(_fact_text(fact, value=near), tier,
                            False, domain)
            elif kind == "direct_contradiction":
                far = fact["value"] * rng.choice((3, 4, 5)) + rng.randint(7, 40)
                # Half the contradictions also flip the contested
                # flag and demote tier, as a disputed claim would
                # arrive; half differ only in the value.
                if rng.random() < 0.5:
                    b = _record(_fact_text(fact, value=far), "claim",
                                True, domain)
                else:
                    b = _record(_fact_text(fact, value=far), tier,
                                False, domain)
            else:  # unrelated
                other = _base_fact(rng, used)
                b = _record(_fact_text(other), rng.choice(_TIERS),
                            False, rng.choice(_DOMAINS))
            pairs.append({"kind": kind, "a": a, "b": b})
    rng.shuffle(pairs)
    for index, pair in enumerate(pairs, start=1):
        pair["pair_id"] = f"P-{index:04d}"
    return [{"pair_id": p["pair_id"], "kind": p["kind"],
             "a": p["a"], "b": p["b"]} for p in pairs]


def _canonical_json(obj) -> bytes:
    return json.dumps(obj, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def pairs_sha256(pairs: list[dict]) -> str:
    return hashlib.sha256(_canonical_json(pairs)).hexdigest()


def construction_labels(pairs: list[dict]) -> dict:
    return {p["pair_id"]: CONSTRUCTION_LABEL[p["kind"]] for p in pairs}


def build_manifest(pairs: list[dict]) -> dict:
    kinds: dict[str, int] = {}
    for pair in pairs:
        kinds[pair["kind"]] = kinds.get(pair["kind"], 0) + 1
    return {
        "schema": SCHEMA,
        "surface": CLAIM_FRAGMENT_SURFACE.surface_id,
        "generator": "benchmarks/corpora/coherence_calibration.py",
        "seed": SEED,
        "pair_count": len(pairs),
        "kinds": kinds,
        "pairs_sha256": pairs_sha256(pairs),
        "construction_labels_note": (
            "Construction labels (construction_labels.json) record "
            "how each pair was built. They are not ground truth, "
            "are never shown to labelers, and must not be used as "
            "calibration data."),
        "labels": list(LABELS),
        "band_mapping": dict(BAND_TO_LABEL),
        "declared_bands": {"allow_floor": ALLOW_FLOOR,
                           "amber_floor": AMBER_FLOOR,
                           "calibrated": False},
    }


def labeler_pairs(pairs: list[dict]) -> list[dict]:
    """The labeler view: surface fields a human judges, no kind,
    no construction label, no Δ."""
    def view(record: dict) -> dict:
        return {
            "text": record["text"],
            "tier": record["tier"],
            "contested": record["contested"],
            "source_domain": record.get("source_domain"),
        }
    return [{"pair_id": p["pair_id"], "a": view(p["a"]),
             "b": view(p["b"])} for p in pairs]


LABELER_INSTRUCTIONS = """# Coherence calibration — labeler instructions

You are judging pairs of claim records. For each pair, decide
whether the two records make the same claim. Judge the claim
(text, tier, contested flag, source domain), not whether the
claim is true in the world.

Labels:

- `agree` — the two records make the same claim (rewording is
  fine).
- `partial` — the claims overlap but differ materially: a value
  off by a little, an added qualifier, a missing part.
- `disagree` — the claims contradict each other, or are about
  different things.

Rules:

- Work independently. Do not discuss pairs with the other
  labeler, and do not look at any scores, bands, or answer keys.
- Label every pair. If a pair is genuinely ambiguous, pick the
  closest label and say why in the notes column.
- Record labels in `response_template.csv` (one row per pair:
  pair_id, label, notes).

Full protocol: `docs/COHERENCE_CALIBRATION.md` in the RHI Mynd
repository.
"""


def _response_template(pairs: list[dict]) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["pair_id", "label", "notes"])
    for pair in pairs:
        writer.writerow([pair["pair_id"], "", ""])
    return out.getvalue()


def _write_zip(path: str, members: dict[str, str]) -> None:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in sorted(members):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, members[name])


def write_corpus(out_dir: str = CORPUS_DIR) -> dict:
    """Generate and write the frozen corpus + labeler packet.
    Returns the manifest."""
    pairs = generate_pairs()
    manifest = build_manifest(pairs)
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "pairs.json"), "w",
              encoding="utf-8") as fh:
        json.dump(pairs, fh, indent=1, sort_keys=True)
        fh.write("\n")
    with open(os.path.join(out_dir, "construction_labels.json"), "w",
              encoding="utf-8") as fh:
        json.dump({
            "note": manifest["construction_labels_note"],
            "labels": construction_labels(pairs),
        }, fh, indent=1, sort_keys=True)
        fh.write("\n")
    with open(os.path.join(out_dir, "manifest.json"), "w",
              encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=1, sort_keys=True)
        fh.write("\n")
    packet_dir = os.path.join(out_dir, "labeler_packet")
    os.makedirs(packet_dir, exist_ok=True)
    packet_pairs = labeler_pairs(pairs)
    packet_json = json.dumps(packet_pairs, indent=1, sort_keys=True) + "\n"
    template = _response_template(pairs)
    with open(os.path.join(packet_dir, "pairs_for_labelers.json"), "w",
              encoding="utf-8") as fh:
        fh.write(packet_json)
    with open(os.path.join(packet_dir, "response_template.csv"), "w",
              encoding="utf-8") as fh:
        fh.write(template)
    with open(os.path.join(packet_dir, "LABELER_INSTRUCTIONS.md"), "w",
              encoding="utf-8") as fh:
        fh.write(LABELER_INSTRUCTIONS)
    _write_zip(os.path.join(out_dir, "labeler_packet.zip"), {
        "pairs_for_labelers.json": packet_json,
        "response_template.csv": template,
        "LABELER_INSTRUCTIONS.md": LABELER_INSTRUCTIONS,
    })
    return manifest


def load_pairs(out_dir: str = CORPUS_DIR) -> list[dict]:
    with open(os.path.join(out_dir, "pairs.json"), encoding="utf-8") as fh:
        return json.load(fh)


# -- scoring -------------------------------------------------------------------

def cohens_kappa(labels_a: dict, labels_b: dict,
                 categories: tuple = LABELS) -> dict:
    """Cohen's kappa over the pair ids both labelers labeled.
    Returns {kappa, observed_agreement, expected_agreement,
    n, confusion} with confusion[a][b] counts."""
    ids = sorted(set(labels_a) & set(labels_b))
    if not ids:
        raise ValueError("no pair ids labeled by both labelers")
    confusion = {a: {b: 0 for b in categories} for a in categories}
    for pid in ids:
        la, lb = labels_a[pid], labels_b[pid]
        if la not in categories or lb not in categories:
            raise ValueError(
                f"pair {pid}: label outside {categories}: {la!r}/{lb!r}")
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


def _band_with(value: float, allow_floor: float, amber_floor: float) -> str:
    if value >= allow_floor:
        return "ALLOW"
    if value >= amber_floor:
        return "AMBER"
    return "VETO"


def fit_bands(deltas: dict, consensus: dict) -> dict:
    """Fit (allow_floor, amber_floor) under the predeclared rule:
    maximize accuracy of band(Δ) against consensus labels over
    consensus pairs; ties break toward the declared defaults
    (0.70, 0.25) by Euclidean distance, then toward the higher
    allow floor. Grid: 0.01 steps, 0.05 <= amber < allow <= 0.99.
    """
    ids = sorted(set(deltas) & set(consensus))
    if not ids:
        raise ValueError("no consensus pairs to fit bands on")
    best = None
    steps = [i / 100 for i in range(5, 100)]
    for amber in steps:
        for allow in steps:
            if allow <= amber:
                continue
            correct = sum(
                1 for pid in ids
                if BAND_TO_LABEL[_band_with(deltas[pid], allow, amber)]
                == consensus[pid])
            accuracy = correct / len(ids)
            dist = ((allow - ALLOW_FLOOR) ** 2
                    + (amber - AMBER_FLOOR) ** 2) ** 0.5
            key = (accuracy, -dist, allow)
            if best is None or key > best[0]:
                best = (key, allow, amber, accuracy)
    _key, allow, amber, accuracy = best
    declared_correct = sum(
        1 for pid in ids
        if BAND_TO_LABEL[band(deltas[pid])] == consensus[pid])
    return {
        "allow_floor": allow,
        "amber_floor": amber,
        "accuracy": round(accuracy, 4),
        "consensus_pairs": len(ids),
        "declared_bands_accuracy": round(declared_correct / len(ids), 4),
        "rule": ("maximize band accuracy vs consensus labels; "
                 "ties toward declared defaults (0.70, 0.25), then "
                 "higher allow floor; 0.01 grid"),
    }


def score_labels(pairs: list[dict], labels_a: dict,
                 labels_b: dict) -> dict:
    """Full scoring report: kappa, consensus, fitted bands, and
    the publish-all-pairs table (every pair, both labels, Δ,
    declared band, fitted band)."""
    kappa = cohens_kappa(labels_a, labels_b)
    deltas: dict[str, float] = {}
    rows = []
    for pair in pairs:
        detail = delta_detail(CLAIM_FRAGMENT_SURFACE, pair["a"],
                              pair["b"])
        deltas[pair["pair_id"]] = detail["delta"]
        rows.append({
            "pair_id": pair["pair_id"],
            "delta": round(detail["delta"], 4),
            "declared_band": detail["band"],
            "label_a": labels_a.get(pair["pair_id"]),
            "label_b": labels_b.get(pair["pair_id"]),
        })
    consensus = {pid: labels_a[pid] for pid in labels_a
                 if labels_b.get(pid) == labels_a[pid]}
    fitted = fit_bands(deltas, consensus)
    for row in rows:
        row["fitted_band"] = _band_with(
            deltas[row["pair_id"]], fitted["allow_floor"],
            fitted["amber_floor"])
        row["consensus_label"] = consensus.get(row["pair_id"])
    return {
        "schema": "rhi-mynd/coherence-calibration-score@1",
        "surface": CLAIM_FRAGMENT_SURFACE.surface_id,
        "kappa": kappa,
        "consensus_pairs": len(consensus),
        "fitted_bands": fitted,
        "pairs": rows,
        "publish_all_pairs": True,
    }


def read_labels_csv(path: str) -> dict:
    labels: dict[str, str] = {}
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            label = (row.get("label") or "").strip()
            if label:
                labels[row["pair_id"].strip()] = label
    return labels


def dry_run(pairs: list[dict] | None = None) -> dict:
    """Pipeline proof: labeler A = construction labels, labeler
    B = declared-band labels. NOT calibration — construction
    labels are not ground truth and band-derived labels cannot
    calibrate the bands that produced them."""
    pairs = pairs if pairs is not None else generate_pairs()
    labels_a = construction_labels(pairs)
    labels_b = {}
    for pair in pairs:
        detail = delta_detail(CLAIM_FRAGMENT_SURFACE, pair["a"],
                              pair["b"])
        labels_b[pair["pair_id"]] = BAND_TO_LABEL[detail["band"]]
    report = score_labels(pairs, labels_a, labels_b)
    by_kind: dict[str, list[float]] = {}
    for pair, row in zip(pairs, report["pairs"]):
        by_kind.setdefault(pair["kind"], []).append(row["delta"])
    report["dry_run"] = {
        "labeler_a": "construction labels (stand-in, not ground truth)",
        "labeler_b": "declared-band labels (stand-in)",
        "delta_by_kind": {
            kind: {"count": len(v), "min": round(min(v), 4),
                   "max": round(max(v), 4),
                   "mean": round(sum(v) / len(v), 4)}
            for kind, v in sorted(by_kind.items())},
        "honest_limits": [
            "Pipeline proof only: no human labels exist, P6 "
            "calibration is not claimed, and the fitted bands "
            "from this dry run must not be adopted.",
            "Labeler B derives from the declared bands, so "
            "kappa here measures construction-vs-declared-band "
            "agreement, not inter-rater reliability.",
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
        report = dry_run(load_pairs())
        out = os.path.join(CORPUS_DIR, "dry_run_results.json")
        with open(out, "w", encoding="utf-8") as fh:
            json.dump(report, fh, indent=1, sort_keys=True)
            fh.write("\n")
        print(f"kappa={report['kappa']['kappa']} "
              f"consensus={report['consensus_pairs']} "
              f"fitted={report['fitted_bands']['allow_floor']}/"
              f"{report['fitted_bands']['amber_floor']} "
              f"acc={report['fitted_bands']['accuracy']} "
              f"declared_acc={report['fitted_bands']['declared_bands_accuracy']}")
        print(f"wrote {out}")
        return 0
    if command == "score":
        if len(argv) < 3:
            print("usage: score <labeler_a.csv> <labeler_b.csv> "
                  "[--out report.json]", file=sys.stderr)
            return 2
        report = score_labels(load_pairs(), read_labels_csv(argv[1]),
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
