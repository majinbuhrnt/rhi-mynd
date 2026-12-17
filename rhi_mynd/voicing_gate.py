# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Mechanical voicing gate (build plan 2026-12-15, step 2 prep).

Voicing is a derived organ in quarantine: a model may paraphrase a
frozen packet of retrieved hits, but the record stays the authority.
This module is the code-enforced gate between a candidate voicing
and anything downstream. It is pure stdlib, deterministic, and has
no model, network, or store dependency: synthetic candidates in,
verdict out. Nothing here ingests, ranks, or mutates memory.

Gate rules (plan section 1, items 1-7):
1. Code assigns packet IDs (H1, H2, ...). The model sees only the
   frozen packet; citations may name only packet IDs (citation
   lock). A citation to an unopened ID fails the whole candidate.
2. Every quoted span must be a verbatim substring of a cited hit
   (whitespace runs normalized, case-sensitive).
3. Entities, numbers, and negations in a claim must appear in the
   claim's cited hits. A negation present in every cited hit but
   dropped from the claim also fails (fail-closed: paraphrasing a
   negated source without a negation marker is exactly the flip
   this gate exists to catch; a legitimate paraphrase of a
   non-negated clause of a negated source will be rejected and
   must cite a narrower hit or abstain).
4. Abstention (`insufficient_evidence` / null) is always allowed
   and never a failure. Abstaining while also making claims is
   ambiguous and fails.
5. Derived fragments (kind "loop:*" loop emissions and
   "voicing:*" voicing artifacts) can never enter a packet:
   internal metabolism and prior paraphrases are not source
   record (v2.0.7 rule, extended to the voicing organ; a voicing
   of a voicing would launder derived text into evidence).
   Packets refuse them loudly
   rather than silently dropping them, so an upstream eligibility
   bug surfaces instead of being laundered.
6. An accepted candidate becomes a typed derived artifact
   (kind "voicing:paraphrase") that carries source hashes and
   explicitly does not authorize a factual claim alone. A rejected
   candidate produces no artifact.

Honest scope: this checks citation validity and atom containment,
not paraphrase fidelity or truth. A claim can pass this gate and
still misparaphrase; fidelity scoring stays external (human
raters / 15D), per the plan. Entity detection is a mechanical
capitalization heuristic, not NER.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field

ARTIFACT_KIND = "voicing:paraphrase"
ABSTAIN_STATUSES = frozenset({"insufficient_evidence", "null", "abstain"})

_NUMBER_RE = re.compile(r"\d[\d,]*(?:\.\d+)?%?")
_WORD_RE = re.compile(r"[A-Za-z][A-Za-z'\-]*")
_CITATION_MARK_RE = re.compile(r"\[(H\d+)\]")

_NUMBER_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4,
    "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
    "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
    "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30,
    "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
    "eighty": 80, "ninety": 90, "hundred": 100, "thousand": 1000,
    "million": 1000000, "billion": 1000000000,
}

_NEGATIONS = frozenset({
    "no", "not", "never", "none", "neither", "nor", "nothing",
    "nobody", "nowhere", "cannot", "can't", "couldn't", "didn't",
    "doesn't", "don't", "isn't", "aren't", "wasn't", "weren't",
    "won't", "wouldn't", "shouldn't", "without",
})


def _normalize_ws(text: str) -> str:
    return " ".join(str(text).split())


def _canonical_number(raw: str) -> str:
    cleaned = raw.replace(",", "").rstrip("%")
    try:
        value = float(cleaned)
    except ValueError:
        return cleaned
    if value == int(value):
        return str(int(value))
    return repr(value)


def number_atoms(text: str) -> set[str]:
    """Canonical numeric values in text, digits and number words."""
    atoms = {_canonical_number(m) for m in _NUMBER_RE.findall(text or "")}
    for word in _WORD_RE.findall((text or "").lower()):
        if word in _NUMBER_WORDS:
            atoms.add(str(_NUMBER_WORDS[word]))
    return atoms


def negation_markers(text: str) -> set[str]:
    return {w for w in _WORD_RE.findall((text or "").lower())
            if w in _NEGATIONS}


def entity_spans(text: str) -> list[str]:
    """Capitalized spans that are not merely sentence-initial.

    Mechanical heuristic: a capitalized word mid-sentence, an
    all-caps acronym anywhere, or a run of capitalized words
    (including at sentence start, where a run of 2+ is unlikely
    to be capitalization alone). Single sentence-initial words
    are skipped -- they carry no entity signal.
    """
    spans: list[str] = []
    for sentence in re.split(r"(?<=[.!?])\s+", text or ""):
        words = _WORD_RE.findall(sentence)
        run: list[str] = []
        run_start = 0

        def flush(end_index: int) -> None:
            if not run:
                return
            if len(run) >= 2 or run_start > 0 or run[0].isupper():
                spans.append(" ".join(run))

        for i, word in enumerate(words):
            capitalized = word[:1].isupper() and (
                not word.isupper() or len(word) >= 2)
            if capitalized and (word[1:2].islower() or word.isupper()):
                if not run:
                    run_start = i
                run.append(word)
            else:
                flush(i)
                run = []
        flush(len(words))
    return spans


@dataclass(frozen=True)
class PacketHit:
    hit_id: str
    hash: str
    text: str
    kind: str


@dataclass(frozen=True)
class Packet:
    """Frozen set of opened hits with code-assigned IDs."""
    hits: tuple[PacketHit, ...]

    def by_id(self, hit_id: str) -> PacketHit | None:
        for hit in self.hits:
            if hit.hit_id == hit_id:
                return hit
        return None

    @property
    def ids(self) -> tuple[str, ...]:
        return tuple(h.hit_id for h in self.hits)

    def digest(self) -> str:
        payload = [{"id": h.hit_id, "hash": h.hash, "kind": h.kind}
                   for h in self.hits]
        canonical = json.dumps(payload, sort_keys=True,
                               separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def build_packet(hits) -> Packet:
    """Assign H1..Hn to retrieved hits, in the order given.

    `hits` items may be dicts with hash/text/kind (the api.ask hit
    shape) or objects with those attributes. Duplicate hashes keep
    their first ID. Derived kinds ("loop:*", "voicing:*") raise
    ValueError: they are never answering hits, so their presence
    means an upstream eligibility bug, and the gate refuses to
    launder it.
    """
    packet_hits: list[PacketHit] = []
    seen: set[str] = set()
    for item in hits or []:
        if isinstance(item, dict):
            hash_ = str(item.get("hash") or "")
            text = str(item.get("text") or "")
            kind = str(item.get("kind") or "")
        else:
            hash_ = str(getattr(item, "hash", "") or "")
            text = str(getattr(item, "text", "") or "")
            kind = str(getattr(item, "kind", "") or "")
        if kind.startswith(("loop:", "voicing:")):
            raise ValueError(
                f"derived fragment {hash_!r} (kind {kind!r}) "
                "cannot enter a voicing packet: derived echoes and "
                "paraphrases are not source record")
        if not hash_ or not text.strip():
            raise ValueError("packet hits need a hash and text")
        if hash_ in seen:
            continue
        seen.add(hash_)
        packet_hits.append(PacketHit(
            hit_id=f"H{len(packet_hits) + 1}",
            hash=hash_, text=text, kind=kind))
    return Packet(hits=tuple(packet_hits))


@dataclass(frozen=True)
class GateResult:
    ok: bool
    abstained: bool
    failures: tuple[str, ...] = ()
    cited_ids: tuple[str, ...] = ()
    claim_count: int = 0


def _is_abstention(candidate) -> bool:
    if candidate is None:
        return True
    if isinstance(candidate, dict):
        status = candidate.get("status")
        if status is None:
            return candidate.get("claims") in (None, [])
        return str(status).lower() in ABSTAIN_STATUSES
    return False


def verify(packet: Packet, candidate) -> GateResult:
    """Check a candidate voicing against its frozen packet.

    Candidate shape: {"status": "voiced", "claims": [{"text": str,
    "citations": ["H1", ...], "quotes": [str, ...]}, ...]} or an
    abstention (None, {}, {"status": "insufficient_evidence"}).
    Fail-closed: any failure rejects the whole candidate; failures
    name the rule and the offending atom, never a score.
    """
    if _is_abstention(candidate):
        claims = candidate.get("claims") if isinstance(
            candidate, dict) else None
        if claims:
            return GateResult(
                ok=False, abstained=False,
                failures=("abstain_with_claims: abstention must not "
                          "carry claims",),
                claim_count=len(claims))
        return GateResult(ok=True, abstained=True)
    if not isinstance(candidate, dict):
        return GateResult(ok=False, abstained=False, failures=(
            "candidate_shape: expected a dict or an abstention",))
    claims = candidate.get("claims")
    if not isinstance(claims, list) or not claims:
        return GateResult(ok=False, abstained=False, failures=(
            "candidate_shape: voiced candidate needs >= 1 claim",))

    failures: list[str] = []
    cited: list[str] = []
    for index, claim in enumerate(claims):
        label = f"claim[{index}]"
        if not isinstance(claim, dict):
            failures.append(f"{label}: not a dict")
            continue
        text = str(claim.get("text") or "").strip()
        if not text:
            failures.append(f"{label}: empty text")
            continue
        citations = claim.get("citations")
        if not isinstance(citations, list) or not citations:
            failures.append(
                f"{label}: uncited claim (every claim cites >= 1 "
                "opened hit)")
            continue
        cited_hits: list[PacketHit] = []
        for citation in citations:
            hit = packet.by_id(str(citation))
            if hit is None:
                failures.append(
                    f"{label}: citation_lock: {citation!r} is not "
                    f"an opened packet ID {packet.ids}")
            else:
                cited_hits.append(hit)
                if hit.hit_id not in cited:
                    cited.append(hit.hit_id)
        for mark in _CITATION_MARK_RE.findall(text):
            if mark not in [str(c) for c in citations]:
                failures.append(
                    f"{label}: citation_lock: inline mark [{mark}] "
                    "is not among the claim's citations")
        if not cited_hits:
            continue
        source_text = "\n".join(h.text for h in cited_hits)
        source_low = source_text.lower()

        for quote in claim.get("quotes") or []:
            quote = str(quote)
            if not quote.strip():
                failures.append(f"{label}: empty quote")
            elif _normalize_ws(quote) not in _normalize_ws(source_text):
                failures.append(
                    f"{label}: quote_not_verbatim: {quote!r} is not "
                    "a substring of the cited hits")

        for entity in entity_spans(text):
            if entity.lower() not in source_low:
                failures.append(
                    f"{label}: entity_not_in_source: {entity!r}")

        new_numbers = number_atoms(text) - number_atoms(source_text)
        if new_numbers:
            failures.append(
                f"{label}: number_not_in_source: "
                f"{sorted(new_numbers)}")

        claim_negations = negation_markers(text)
        source_negations = negation_markers(source_text)
        introduced = claim_negations - source_negations
        if introduced:
            failures.append(
                f"{label}: negation_introduced: {sorted(introduced)} "
                "not in cited hits")
        if source_negations and not claim_negations:
            failures.append(
                f"{label}: negation_dropped: cited hits negate "
                f"({sorted(source_negations)}) but the claim does not")

    return GateResult(
        ok=not failures,
        abstained=False,
        failures=tuple(failures),
        cited_ids=tuple(cited),
        claim_count=len(claims),
    )


def make_artifact(packet: Packet, candidate, result: GateResult,
                  model_id: str | None = None,
                  prompt_hash: str | None = None,
                  grammar_hash: str | None = None,
                  runtime_hash: str | None = None) -> dict:
    """Typed derived artifact for an accepted candidate.

    Raises ValueError for a rejected candidate: rejected voicings
    are record of a failure (ledger the rejection upstream), never
    stored derived evidence. The artifact is a different type from
    source evidence and says so: it can never authorize a factual
    claim alone; its source hashes are the authority.
    """
    if not result.ok:
        raise ValueError(
            "rejected voicing produces no artifact: "
            + "; ".join(result.failures))
    canonical = json.dumps(candidate, sort_keys=True,
                           separators=(",", ":"), default=str)
    source_hashes = sorted(
        packet.by_id(hit_id).hash for hit_id in result.cited_ids)
    return {
        "kind": ARTIFACT_KIND,
        "type": "derived:paraphrase" if not result.abstained
                else "derived:abstention",
        "authorizes_factual_claim": False,
        "abstained": result.abstained,
        "packet_digest": packet.digest(),
        "cited_ids": list(result.cited_ids),
        "source_hashes": source_hashes,
        "candidate_hash": hashlib.sha256(
            canonical.encode("utf-8")).hexdigest(),
        "model_id": model_id,
        "prompt_hash": prompt_hash,
        "grammar_hash": grammar_hash,
        "runtime_hash": runtime_hash,
    }
