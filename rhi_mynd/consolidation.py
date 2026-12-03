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

from .soar import CONDITIONS

DEFAULT_STRENGTH_FLOOR = 1.5
DEFAULT_STALENESS_DAYS = 180
CONFIDENCE_MIN_FIRINGS = 3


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


def run_consolidation(mind, strength_floor: float = DEFAULT_STRENGTH_FLOOR,
                      staleness_days: float = DEFAULT_STALENESS_DAYS,
                      now: datetime | None = None) -> dict:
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
        "strength_floor": strength_floor,
        "pass": state["passes"],
    }
