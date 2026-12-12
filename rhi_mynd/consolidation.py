# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Sleep-time consolidation: canon review, rule refinement, compression.

A consolidation pass is the brain's offline housekeeping, run on demand
(`mynd consolidate`, MyndSession.consolidate()) or periodically by the
daemon (--consolidate-every N pulses). It does three things, in order:

(a) Canon review — every canon known to the ledger (canon_ratified
    events) or to memory is re-verified against the archive/memory.
    Each review is ledgered ('canon_review' {canon_hash, present}).
    A missing canon (e.g. ratified after a savepoint that was later
    restored) is REPORTED in the result, never removed: canon removal
    is a human/framework decision, not housekeeping.

(b) Rule refinement — CLARION's extracted rules are judged by their
    firing history in the ledger ('production_matched' events with the
    gate allowed; a gate-denied match never fired). A rule with zero
    firings is retired ('rule_retired'): its production condition is
    replaced with never-match, so it stops firing but stays in the
    record (extracted list, productions list, ledger). Retirement is
    sticky — un-retiring is a human decision. A rule fired >= 3 times
    earns a confidence record ('rule_confidence' {rule, firings,
    confidence}), exposed in clarion metrics via status. Confidence is
    firings/(firings+1): monotone in evidence, bounded in (0, 1),
    3 firings -> 0.75. A confidence event is ledgered only when the
    computed value changes, so repeat passes over unchanged history
    stay quiet.

(c) Memory compression — fragments that are both weak and unused are
    archived: strength below the floor AND zero retrievals across the
    whole ledger history ('retrieval' + 'host_query' hits). Archiving
    moves a fragment out of the spiral (no OCT load, excluded from
    retrieval) into the archive, patterns retained in archive_counts
    ('fragment_archived' {hash}). Nothing is deleted; re-ingesting the
    same content revives the fragment, and savepoint history keeps the
    pre-archive state. Canons are never archived by consolidation.

(d) Staleness decay (v0.8 research) — web-derived canons carry
    fetched_at/source provenance. A canon older than staleness_days
    (config research.staleness_days, default 180) without
    re-corroboration is flagged stale ('canon_stale' {hash,
    fetched_at, age_days}) and down-weighted in retrieval
    (actr.py log-penalty). Re-corroboration (research.py
    canon_recorroborated) refreshes fetched_at and clears the flag;
    this pass also clears it when the recorded fetch is back inside
    the window ('staleness_cleared'). Stale is marked, never removed.

(e) Provisional-canon demotion (v0.8.2) — a provisional canon
    whose confirmation window elapsed without later-cycle use
    demotes back to an ordinary fragment ('canon_demoted'; see
    rebirth.py). Rebirth runs the same check each cycle;
    consolidation catches provisionals whose window elapsed
    while no rebirth was due. Confirmation is a rebirth-cycle
    event, so consolidation only demotes. A demoted hash leaves
    the canon-review set (deliberate transition, not a missing
    canon) until it re-ratifies.

(f) Sleep-time canon re-verification (v1.3) — canons age
    honestly instead of silently. A canon whose last
    verification (provenance verified_at, else fetched_at /
    learned_at; never-verified canons are due immediately) is
    older than canon_reverify_days (config, default 30) is
    re-checked against the card catalog during the sleep
    pass, at most canon_reverify_max (default 3) per pass in
    deterministic order (oldest verification first, then
    hash). The verification query is built from the canon's
    structured subject/predicate when present, else from its
    text via the shape layer. Outcomes, all ledgered:

    - corroborated ('canon_reverified'): shape-passing
      catalog claims agree on the attribute value and none
      contradict. verified_at refreshes, the agreeing
      sources append to provenance, stale/contested clear,
      and the re-corroboration counts as canon use.
    - contradicted ('canon_reverify_conflict' +
      'canon_contested', trigger sleep_reverification):
      corroborated catalog claims (or two independent
      domains) carry a different value for the same
      attribute. The canon is flagged contested + stale —
      the same demotion path as verify-and-learn — and
      leaves unqualified answers until re-corroborated or
      owner-ratified. It is never deleted.
    - unresolved ('canon_reverify_unresolved'): the catalog
      abstained, or only an uncorroborated single-domain
      claim disagrees. The canon stands; the attempt is
      recorded and backs off for
      canon_reverify_backoff_days (default 7) so it is not
      retried every sleep.

    Owner-taught canons are re-verified too, but a conflict
    only flags them contested: owner ratification wins on
    the next owner action (research.ratify reaffirms the
    canon, clearing contested/stale and refreshing
    verified_at). The pass runs only when a catalog consult
    is supplied (session/CLI/daemon wiring passes one when
    the catalog is enabled); without it the pass is skipped
    and reported, never faked. Re-verification fetches ride
    the catalog's normal budgets and gates.

Strength floor (config consolidate_strength_floor, default 1.5):
fragment strength starts at 1.0 and is multiplied by 1.5 for each
rebirth survived under selection pressure (rebirth.py). Strength is
therefore 1.5**survivals: 1.0 means "never survived selection",
1.5 means one survival, canons sit at >= 3.375. A floor of 1.5
(exclusive: strength < 1.5) selects exactly the never-proven tier.
Combined with zero retrievals, the compression rule reads plainly:
unproven and unused fragments sleep in the archive.

Determinism: every decision reads only the pre-pass ledger snapshot,
current memory, and the configured floor. Iteration is sorted by
hash/name; no wall clock, no RNG. Same ledger state -> same outcome.
The staleness pass is the one time-aware step: its "now" is the
latest ledger entry's timestamp (or an explicit `now` argument),
so it stays a pure function of the record. The whole pass is
ledgered ('consolidation_start' / 'consolidation_finish').
Retired/confidence state persists in savepoints (mynd.py
"consolidation" key); archived fragments persist in memory JSON.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone

from .memory import tokenize
from .research import shingle_overlap
from .shape import (attribution_persons, attribute_values,
                    claim_answers_shape,
                    classify as classify_shape, founding_years,
                    values_contradict)
from .soar import CONDITIONS

DEFAULT_STRENGTH_FLOOR = 1.5
DEFAULT_STALENESS_DAYS = 180
CONFIDENCE_MIN_FIRINGS = 3
# Sleep-time canon re-verification (v1.3). Re-verification
# cadence is its own config, distinct from the staleness
# window: staleness marks age, re-verification re-checks.
DEFAULT_CANON_REVERIFY_DAYS = 30.0
DEFAULT_CANON_REVERIFY_MAX = 3
DEFAULT_CANON_REVERIFY_BACKOFF_DAYS = 7.0


def default_state() -> dict:
    return {"retired_rules": [], "rule_confidence": {}, "passes": 0}


def retrieval_counts(entries: list[dict]) -> Counter:
    """Fragment hash -> times retrieved, from ledger history.

    Counts hits in pulse-cycle 'retrieval' events and host 'host_query'
    events (same {hits: [{hash, ...}]} shape)."""
    counts: Counter = Counter()
    for entry in entries:
        if entry["event"] in ("retrieval", "host_query"):
            for hit in entry["data"].get("hits", []):
                counts[hit["hash"]] += 1
    return counts


def rule_firing_counts(entries: list[dict]) -> Counter:
    """Rule name -> firings. A firing is a production match the Lattice
    gate allowed; a denied match was held, not fired."""
    counts: Counter = Counter()
    for entry in entries:
        if entry["event"] == "production_matched" and entry["data"].get("gate_allowed"):
            counts[entry["data"].get("production", "")] += 1
    return counts


def confidence_for(firings: int) -> float:
    return round(firings / (firings + 1), 4)


def apply_retirements(mind) -> None:
    """Make retired rules never match. The production stays registered
    (record + pattern coverage), its condition becomes never-true.
    Re-applied after savepoint load, which re-registers live
    conditions for extracted rules."""
    for rule in mind._consolidation_state.get("retired_rules", []):
        CONDITIONS[rule] = lambda wm: False


def _canon_present(mind, canon_hash: str, archive_patterns: dict) -> bool:
    frag = mind.memory.get(canon_hash)
    if frag is None:
        return False
    if frag.canon and not frag.archived:
        return True
    patterns = mind.memory.patterns_of(frag)
    return bool(patterns) and all(p in archive_patterns for p in patterns)


def _parse_ts(value) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def ledger_now(entries: list[dict]) -> datetime:
    """The record's "now": latest ledger timestamp (deterministic
    given the ledger), falling back to wall time on an empty one."""
    for entry in reversed(entries):
        parsed = _parse_ts(entry.get("ts"))
        if parsed is not None:
            return parsed
    return datetime.now(timezone.utc)


def staleness_pass(mind, entries: list[dict],
                   staleness_days: float = DEFAULT_STALENESS_DAYS,
                   now: datetime | None = None) -> dict:
    """Flag/clear stale web-derived canons. Returns the report part.

    Age is measured from the canon's provenance fetched_at (last
    fetch or re-corroboration) to `now` (default: latest ledger
    timestamp). Transitions only are ledgered, so repeat passes
    over unchanged state stay quiet."""
    ledger = mind.ledger
    moment = now or ledger_now(entries)
    newly_stale: list[str] = []
    cleared: list[str] = []
    stale_now: list[str] = []
    web_canons = sorted(
        (f for f in mind.memory.fragments(include_archived=True)
         if f.canon and f.provenance and f.provenance.get("fetched_at")),
        key=lambda f: f.hash)
    for frag in web_canons:
        fetched = _parse_ts(frag.provenance.get("fetched_at"))
        if fetched is None:
            continue
        age_days = (moment - fetched).total_seconds() / 86400.0
        is_stale = age_days > float(staleness_days)
        if is_stale and not frag.stale:
            frag.stale = True
            newly_stale.append(frag.hash)
            ledger.append("canon_stale", {
                "hash": frag.hash,
                "fetched_at": frag.provenance.get("fetched_at"),
                "source": frag.provenance.get("url", ""),
                "age_days": round(age_days, 2),
                "staleness_days": float(staleness_days),
            })
        elif not is_stale and frag.stale:
            frag.stale = False
            cleared.append(frag.hash)
            ledger.append("staleness_cleared", {
                "hash": frag.hash,
                "fetched_at": frag.provenance.get("fetched_at"),
                "age_days": round(age_days, 2),
            })
        if frag.stale:
            stale_now.append(frag.hash)
    return {
        "stale_canons": stale_now,
        "newly_stale": newly_stale,
        "staleness_cleared": cleared,
        "staleness_days": float(staleness_days),
    }


# -- sleep-time canon re-verification (v1.3) -----------------------------------
#
# Knowledge ages honestly: canons are periodically re-checked
# against the card catalog during consolidation. The pass is
# a pure function of memory + ledger timestamps + config +
# the catalog's answers; the catalog consult is injected
# (`catalog_ask`) so the deterministic core never fetches on
# its own — session/CLI/daemon wiring supplies the organ's
# ask when the owner has enabled the catalog.

_PREDICATE_QUESTIONS = (
    (("capital",), "what is the capital of {subject}?"),
    (("population",), "what is the population of {subject}?"),
    (("author", "wrote", "writer"), "who wrote {subject}?"),
    (("inception", "founded", "formed", "established", "founding"),
     "when was {subject} formed?"),
    (("formula",), "chemical formula of {subject}"),
    (("version",), "{subject} package version"),
    (("inventor", "invented"), "who invented {subject}?"),
    (("discoverer", "discovered"), "who discovered {subject}?"),
    (("color", "colour"), "what color is {subject}?"),
)


def _query_from_text(text: str) -> str | None:
    """Build a shape-bearing verification question from a
    canon's own text (owner-taught canons carry no structured
    provenance). Recognizes the common assertion forms and
    asks about the entity, so the shape layer's entity
    binding stays clean — asking the raw assertion would put
    the asserted value itself into the entity tokens."""
    import re
    flat = " ".join(str(text).split())
    m = re.search(r"capital of (.+?) is [A-Z]", flat, re.IGNORECASE)
    if m:
        return f"what is the capital of {m.group(1).strip()}?"
    m = re.search(r"is the capital of (.+?)[.?]", flat, re.IGNORECASE)
    if m:
        return f"what is the capital of {m.group(1).strip()}?"
    m = re.search(r"population of (.+?) is [\d,]", flat, re.IGNORECASE)
    if m:
        return f"what is the population of {m.group(1).strip()}?"
    m = re.search(r"(.+?) (?:was|were) (?:formed|founded|established) "
                  r"in \d{4}", flat, re.IGNORECASE)
    if m:
        subject = re.sub(r"^(the|a|an)\s+", "", m.group(1).strip(),
                         flags=re.IGNORECASE)
        return f"when was {subject} formed?"
    m = re.search(r"(.+?) (?:was|were) written by ", flat, re.IGNORECASE)
    if m:
        return f"who wrote {m.group(1).strip()}?"
    m = re.search(r"formula (?:of|for) (.+?) is ", flat, re.IGNORECASE)
    if m:
        return f"chemical formula of {m.group(1).strip()}"
    return None


def canon_verification_query(frag) -> str:
    """The catalog question that re-checks this canon.

    Structured provenance (catalog subject/predicate) builds
    a shape-bearing question for the known predicate
    families; owner-taught text builds one from its
    assertion form; anything else asks the canon's own text.
    Bounded length: catalog questions are capped downstream
    anyway."""
    prov = frag.provenance or {}
    subject = str(prov.get("catalog_subject") or "").strip()
    predicate = str(prov.get("catalog_predicate") or "").strip().lower()
    if subject and predicate:
        for keys, template in _PREDICATE_QUESTIONS:
            if any(k in predicate for k in keys):
                return template.format(subject=subject)
        return f"{subject} {predicate}"
    derived = _query_from_text(frag.text)
    if derived:
        return derived
    return " ".join(str(frag.text).split())[:200]


def _norm_value(value) -> str:
    """Value normalization shared with the catalog/research
    structured comparison (case, diacritics, numeric form,
    short-value name order)."""
    import unicodedata
    text = " ".join(str(value).lower().split()).strip(" .,;:")
    text = "".join(ch for ch in unicodedata.normalize("NFKD", text)
                   if not unicodedata.combining(ch))
    try:
        number = float(text.replace(",", ""))
        return str(int(number)) if number == int(number) else repr(number)
    except ValueError:
        pass
    tokens = tokenize(text)
    if 1 < len(tokens) <= 4:
        return " ".join(sorted(tokens))
    return text


def _subject_key(subject) -> str:
    return " ".join(sorted(set(tokenize(str(subject or "")))))


def _canon_values_for(shape_info: dict, frag, predicate: str) -> set:
    """The canon's asserted values for a structured claim's
    predicate family, extracted from the canon text. Covers
    the single-token cases the shape layer's span-based
    place values miss (a one-word capital is still a
    value)."""
    import re
    shape = shape_info.get("shape", "none")
    text = frag.text or ""
    pred = predicate.strip().lower()
    if shape == "place" or "capital" in pred:
        values = set()
        for pattern in (r"capital of .+? is ([A-Z][\w'’.-]*"
                        r"(?: [A-Z][\w'’.-]*)*)",
                        r"([A-Z][\w'’.-]*(?: [A-Z][\w'’.-]*)*)"
                        r" is the capital",
                        r"capital[:\s]+([A-Z][\w'’.-]*"
                        r"(?: [A-Z][\w'’.-]*)*)"):
            for m in re.finditer(pattern, text):
                values.add(_norm_value(m.group(1)))
        if values:
            return values
        entity = set(shape_info.get("entity_tokens") or [])
        return {_norm_value(tok)
                for tok in re.findall(r"\b[A-Z][a-z]{2,}\b", text)
                if tok.lower() not in entity
                and tok.lower() not in ("the", "this", "that")}
    if shape == "date":
        return {str(y) for y in founding_years(text)}
    if shape == "person":
        return {r["surname"]
                for r in attribution_persons(shape_info, text)}
    return attribute_values(shape_info, text)


def _claim_verdict(shape_info: dict, frag, claim: dict) -> str:
    """agree | contradict | neither for one catalog claim
    against the canon. Structured subject+predicate+value
    comparison wins when both sides carry it; a structured
    claim against a text-only canon compares its value to
    the canon's extracted values; otherwise the shape
    layer's attribute values decide; shape-none falls back
    to near-duplicate text."""
    prov = frag.provenance or {}
    c_subject = str(claim.get("subject") or "")
    c_predicate = str(claim.get("predicate") or "")
    c_value = str(claim.get("value") or "")
    _prose_predicates = {"statement", "headline", "search result",
                         "model answer", "full text", "summary", ""}
    if prov.get("catalog_subject") and prov.get("catalog_predicate") \
            and prov.get("catalog_value") and c_subject and c_predicate \
            and c_value \
            and c_predicate.strip().lower() not in _prose_predicates:
        if _subject_key(prov["catalog_subject"]) == _subject_key(c_subject) \
                and str(prov["catalog_predicate"]).strip().lower() \
                == c_predicate.strip().lower():
            return ("agree" if _norm_value(prov["catalog_value"])
                    == _norm_value(c_value) else "contradict")
    shape = shape_info.get("shape", "none")
    # Prose predicates carry sentences as values; comparing
    # a sentence to an extracted value would manufacture
    # contradictions. They verdict through the shape layer.
    if c_value and c_predicate.strip().lower() not in _prose_predicates \
            and shape != "none" \
            and claim_answers_shape(shape_info, claim.get("text", ""),
                                    subject=c_subject,
                                    predicate=c_predicate,
                                    value=c_value):
        # Structured claim vs text canon: the claim's value
        # against the values the canon text asserts. The
        # shape gate runs first: a structured claim about a
        # different attribute never verdicts the canon.
        if shape == "person":
            claim_values = {tokenize(c_value)[-1]} if tokenize(c_value) \
                else set()
        else:
            claim_values = {_norm_value(c_value)}
        canon_values = _canon_values_for(shape_info, frag, c_predicate)
        if claim_values and canon_values:
            return ("agree" if claim_values & canon_values
                    else "contradict")
    if shape != "none":
        if not claim_answers_shape(
                shape_info, claim.get("text", ""), subject=c_subject,
                predicate=c_predicate, value=c_value):
            return "neither"
        if values_contradict(shape_info, frag.text, claim.get("text", "")):
            return "contradict"
        canon_values = attribute_values(shape_info, frag.text)
        claim_values = attribute_values(shape_info, claim.get("text", ""))
        if canon_values and claim_values and canon_values & claim_values:
            return "agree"
        return "neither"
    if claim.get("hash") == frag.hash:
        return "agree"
    if shingle_overlap(frag.tokens,
                       tokenize(claim.get("text", ""))) >= 0.5:
        return "agree"
    return "neither"


def _canon_baseline(frag):
    """Last verification time: verified_at, else the fetch /
    learn time that grounded the canon. None = never
    verified (due immediately)."""
    prov = frag.provenance or {}
    for key in ("verified_at", "fetched_at", "learned_at"):
        parsed = _parse_ts(prov.get(key))
        if parsed is not None:
            return parsed
    return None


def _owner_taught(frag) -> bool:
    prov = frag.provenance or {}
    return frag.kind == "user" or prov.get("verified_by") \
        == "owner_ratification"


def reverify_pass(mind, entries: list[dict], catalog_ask,
                  reverify_days: float = DEFAULT_CANON_REVERIFY_DAYS,
                  reverify_max: int = DEFAULT_CANON_REVERIFY_MAX,
                  backoff_days: float
                  = DEFAULT_CANON_REVERIFY_BACKOFF_DAYS,
                  now: datetime | None = None) -> dict:
    """Re-check due canons against the catalog. Returns the
    report part; every attempt and outcome is ledgered.

    `catalog_ask(question) -> dict` is the catalog organ's
    ask (claims carry corroboration status). Deterministic
    order: oldest baseline verification first, then hash.
    At most `reverify_max` consults per pass."""
    ledger = mind.ledger
    report = {"reverify_attempted": 0, "reverified": [],
              "reverify_conflicts": [], "reverify_unresolved": [],
              "reverify_skipped": None,
              "canon_reverify_days": float(reverify_days),
              "canon_reverify_max": int(reverify_max)}
    if float(reverify_days) <= 0 or int(reverify_max) <= 0:
        report["reverify_skipped"] = "disabled"
        return report
    if catalog_ask is None:
        report["reverify_skipped"] = "catalog_unavailable"
        return report
    moment = now or ledger_now(entries)
    moment_iso = moment.isoformat()
    today_iso = moment.date().isoformat()

    due = []
    for frag in mind.memory.fragments(include_archived=True):
        if not frag.canon or frag.archived:
            continue
        baseline = _canon_baseline(frag)
        age_days = None if baseline is None else (
            (moment - baseline).total_seconds() / 86400.0)
        if age_days is not None and age_days <= float(reverify_days):
            continue
        prov = frag.provenance or {}
        last_attempt = _parse_ts(prov.get("reverify_last_attempt_at"))
        if last_attempt is not None:
            since_attempt = (moment - last_attempt).total_seconds() / 86400.0
            if since_attempt < float(backoff_days):
                continue
        due.append((baseline.timestamp() if baseline else float("-inf"),
                    frag.hash, frag, age_days))
    due.sort(key=lambda row: (row[0], row[1]))

    for _epoch, _hash, frag, age_days in due[:int(reverify_max)]:
        query = canon_verification_query(frag)
        shape_info = classify_shape(query, today=today_iso)
        try:
            result = catalog_ask(query)
        except Exception as exc:  # catalog failure is data
            result = {"abstained": True, "claims": [],
                      "error": repr(exc)}
        report["reverify_attempted"] += 1
        if frag.provenance is None:
            frag.provenance = {}
        prov = frag.provenance
        prov["reverify_last_attempt_at"] = moment_iso
        prov["reverify_attempts"] = int(prov.get("reverify_attempts", 0)) + 1
        claims = list(result.get("claims") or []) \
            if isinstance(result, dict) else []
        agreeing, contradicting = [], []
        for claim in claims:
            verdict = _claim_verdict(shape_info, frag, claim)
            if verdict == "agree":
                agreeing.append(claim)
            elif verdict == "contradict":
                contradicting.append(claim)
        corroborated_contradiction = any(
            c.get("corroboration") == "corroborated"
            for c in contradicting)
        contradicting_domains = {
            str(c.get("source") or "") for c in contradicting}
        owner_taught = _owner_taught(frag)
        base = {"hash": frag.hash, "query": query,
                "shape": shape_info.get("shape", "none"),
                "age_days": (round(age_days, 2)
                             if age_days is not None else None),
                "owner_taught": owner_taught,
                "attempts": prov["reverify_attempts"]}
        if contradicting and (corroborated_contradiction
                              or len(contradicting_domains) >= 2):
            # Corroborated contradiction: same demotion path
            # as verify-and-learn. Never deleted; owner
            # ratification reaffirms (research.ratify).
            frag.contested = True
            frag.stale = True
            sources = sorted({str(c.get("url") or "")
                              for c in contradicting} - {""})
            ledger.append("canon_reverify_conflict", {
                **base, "sources": sources,
                "claim_hashes": sorted(
                    str(c.get("hash") or "") for c in contradicting),
                "corroborated": corroborated_contradiction,
            })
            ledger.append("canon_contested", {
                "canon_hash": frag.hash,
                "trigger": "sleep_reverification",
                "query": query, "owner_taught": owner_taught,
            })
            report["reverify_conflicts"].append(frag.hash)
        elif agreeing and not contradicting:
            was_contested = bool(frag.contested)
            was_stale = bool(frag.stale)
            frag.contested = False
            frag.stale = False
            from .propagation import clear_propagation_flag
            clear_propagation_flag(frag)
            sources = sorted({str(c.get("url") or "")
                              for c in agreeing} - {""})
            prov["verified_at"] = moment_iso
            prov["verified_by"] = "sleep_reverification"
            merged = list(prov.get("reverify_sources") or [])
            for url in sources:
                if url not in merged:
                    merged.append(url)
            prov["reverify_sources"] = merged
            # Re-corroboration is a use event (provisional
            # confirmation semantics, v0.8.2).
            mind.memory.mark_used([frag.hash], basis="corroboration")
            ledger.append("canon_reverified", {
                **base, "sources": sources,
                "claim_hashes": sorted(
                    str(c.get("hash") or "") for c in agreeing),
                "cleared_contested": was_contested,
                "cleared_stale": was_stale,
            })
            report["reverified"].append(frag.hash)
        else:
            reason = ("unconfirmed_contradiction" if contradicting
                      else "catalog_abstained"
                      if result.get("abstained") else "no_agreement")
            ledger.append("canon_reverify_unresolved", {
                **base, "reason": reason,
                "backoff_days": float(backoff_days),
            })
            report["reverify_unresolved"].append(frag.hash)
    return report


def run_consolidation(mind, strength_floor: float = DEFAULT_STRENGTH_FLOOR,
                      staleness_days: float = DEFAULT_STALENESS_DAYS,
                      now: datetime | None = None,
                      catalog_ask=None,
                      reverify_days: float = DEFAULT_CANON_REVERIFY_DAYS,
                      reverify_max: int = DEFAULT_CANON_REVERIFY_MAX,
                      reverify_backoff_days: float
                      = DEFAULT_CANON_REVERIFY_BACKOFF_DAYS) -> dict:
    """Run one consolidation pass over `mind`. Returns the result dict;
    every step is ledgered. Decisions use the pre-pass ledger snapshot."""
    ledger = mind.ledger
    memory = mind.memory
    state = mind._consolidation_state
    retired = set(state.get("retired_rules", []))
    confidences = dict(state.get("rule_confidence", {}))

    entries = ledger.entries()
    retrievals = retrieval_counts(entries)
    firings = rule_firing_counts(entries)
    # Canon review set: hashes whose latest canon transition is
    # a ratification. A demoted provisional canon (v0.8.2) is a
    # deliberate, ledgered transition back to fragment status —
    # not a missing canon — so demotions remove the hash from
    # the review set until/unless it re-ratifies.
    canon_status: dict[str, bool] = {}
    for e in entries:
        if e["event"] == "canon_ratified" and e["data"].get("hash"):
            canon_status[e["data"]["hash"]] = True
        elif e["event"] == "canon_demoted" and e["data"].get("hash"):
            canon_status[e["data"]["hash"]] = False
    ratified = {h for h, ok in canon_status.items() if ok}

    ledger.append("consolidation_start", {
        "ledger_head": ledger.head(),
        "strength_floor": strength_floor,
        "pass": int(state.get("passes", 0)) + 1,
    })

    # (a) Canon review: report missing canons, never remove them.
    canon_hashes = sorted(
        {f.hash for f in memory.fragments(include_archived=True) if f.canon} | ratified
    )
    archive_patterns = memory.archive_counts()
    missing: list[str] = []
    for canon_hash in canon_hashes:
        present = _canon_present(mind, canon_hash, archive_patterns)
        ledger.append("canon_review", {"canon_hash": canon_hash, "present": present})
        if not present:
            missing.append(canon_hash)

    # (a2) Staleness decay: web-derived canons past their window
    # without re-corroboration are flagged and down-weighted.
    staleness = staleness_pass(mind, entries, staleness_days, now=now)

    # (a2b) Sleep-time re-verification (v1.3): due canons are
    # re-checked against the catalog (injected consult; the
    # core never fetches on its own). Runs after staleness so
    # a re-verified canon's refreshed clock is what later
    # passes judge; a conflicted canon goes stale here even
    # inside its staleness window — contradiction, not age.
    reverify = reverify_pass(
        mind, entries, catalog_ask, reverify_days=reverify_days,
        reverify_max=reverify_max,
        backoff_days=reverify_backoff_days, now=now)

    # (a3) Provisional-canon demotion (v0.8.2): provisionals
    # whose window elapsed without later-cycle use demote back
    # to ordinary fragments. Rebirth runs the same check each
    # cycle; consolidation catches provisionals whose window
    # elapsed while no rebirth was due. Confirmation is a
    # rebirth-cycle event (use flags are consumed there), so
    # consolidation only demotes — it never confirms.
    from .rebirth import demote_expired_provisionals
    demoted = demote_expired_provisionals(
        memory, ledger,
        cycle=int(getattr(mind, "_rebirth_cycle", 0)),
        window=int(getattr(mind, "canon_provisional_window", 0)),
    )
    demoted_hashes = [r["hash"] for r in demoted]
    if demoted:
        # Demoted fragments rejoin the spiral; record new OCT state.
        oct_state = mind.oct.update(memory)
        ledger.append("oct_update", oct_state.to_json())

    # (b) Rule refinement: retire never-fired, boost proven.
    newly_retired: list[str] = []
    boosted: list[dict] = []
    for rule in sorted(mind.clarion.extracted):
        if rule in retired:
            continue
        n_firings = int(firings.get(rule, 0))
        if n_firings == 0:
            retired.add(rule)
            newly_retired.append(rule)
            CONDITIONS[rule] = lambda wm: False
            ledger.append("rule_retired", {
                "rule": rule, "rule_id": rule, "firings": 0,
            })
        elif n_firings >= CONFIDENCE_MIN_FIRINGS:
            confidence = confidence_for(n_firings)
            if confidences.get(rule) != confidence:
                confidences[rule] = confidence
                boosted.append({
                    "rule": rule, "firings": n_firings, "confidence": confidence,
                })
                ledger.append("rule_confidence", {
                    "rule": rule, "firings": n_firings, "confidence": confidence,
                })

    # (c) Memory compression: archive weak + unused fragments.
    candidates = sorted(
        (
            f for f in memory.fragments()
            if not f.canon
            and f.strength < strength_floor
            and retrievals.get(f.hash, 0) == 0
        ),
        key=lambda f: f.hash,
    )
    archived: list[str] = []
    for frag in candidates:
        if memory.archive_fragment(frag.hash):
            archived.append(frag.hash)
            ledger.append("fragment_archived", {
                "hash": frag.hash,
                "strength": frag.strength,
                "retrievals": 0,
                "strength_floor": strength_floor,
            })
    if archived:
        # The spiral just got lighter; record the new OCT state.
        oct_state = mind.oct.update(memory)
        ledger.append("oct_update", oct_state.to_json())

    state["retired_rules"] = sorted(retired)
    state["rule_confidence"] = confidences
    state["passes"] = int(state.get("passes", 0)) + 1

    ledger.append("consolidation_finish", {
        "canons_reviewed": len(canon_hashes),
        "canons_missing": len(missing),
        "missing_canon_hashes": missing,
        "rules_retired": len(newly_retired),
        "rules_boosted": len(boosted),
        "fragments_archived": len(archived),
        "stale_canons": len(staleness["stale_canons"]),
        "newly_stale": staleness["newly_stale"],
        "staleness_cleared": staleness["staleness_cleared"],
        "canons_demoted": demoted_hashes,
        "reverify_attempted": reverify["reverify_attempted"],
        "reverified": reverify["reverified"],
        "reverify_conflicts": reverify["reverify_conflicts"],
        "reverify_unresolved": reverify["reverify_unresolved"],
        "reverify_skipped": reverify["reverify_skipped"],
    })
    return {
        "canons_reviewed": len(canon_hashes),
        "canons_present": len(canon_hashes) - len(missing),
        "canons_missing": missing,
        "canons_demoted": demoted_hashes,
        "rules_retired": newly_retired,
        "rules_boosted": boosted,
        "fragments_archived": archived,
        "stale_canons": staleness["stale_canons"],
        "newly_stale": staleness["newly_stale"],
        "staleness_cleared": staleness["staleness_cleared"],
        "staleness_days": staleness["staleness_days"],
        "reverify_attempted": reverify["reverify_attempted"],
        "reverified": reverify["reverified"],
        "reverify_conflicts": reverify["reverify_conflicts"],
        "reverify_unresolved": reverify["reverify_unresolved"],
        "reverify_skipped": reverify["reverify_skipped"],
        "canon_reverify_days": reverify["canon_reverify_days"],
        "canon_reverify_max": reverify["canon_reverify_max"],
        "strength_floor": strength_floor,
        "pass": state["passes"],
    }
