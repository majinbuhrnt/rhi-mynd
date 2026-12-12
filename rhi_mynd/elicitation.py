# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Elicitation (2.0): ask one resolving question, only when unsure.

Pure logic, stdlib only, no I/O. This is the uncertainty-triggered
sibling of presence.build_elicitation (which frames an *open
unknown* — a question Mynd could not answer at all). Here the record
holds candidate answers but they do not settle the question, so Mynd
asks the owner to resolve it instead of guessing or silently
presenting a coin flip as an answer. Non-firing is the norm: a
confident, clear answer returns ``None``.

Accepted ``ask_result`` shapes (grounded in api.py):

- ``MyndSession.ask_verified`` result dict: ``{hits, shape,
  crosscheck, catalog, ...}`` where each hit is the ``ask`` hit dict
  ``{text, hash, activation, canon, tier, contested, stale,
  correction, subject, predicate, value, learned_from, ...}``,
  possibly flagged ``low_confidence`` / ``exception`` /
  ``contradicted``. ``crosscheck.outcome`` may be ``"contradicted"``
  and ``catalog.claims`` carries the catalog's competing claims.
- ``MyndSession.ask`` result: the bare hit list above.
- Either, plus optional ``question``/``query``, ``trace`` (the
  retrieval trace dict ledgered as ``retrieval_trace``: candidates
  with ``gate_score``/``final_score``/``match_quality`` and a
  ``low_confidence`` flag), and ``near_misses``/``candidates`` lists
  of hit-shaped dicts for the no-hit case.

Triggers (tight; first match wins, in this order):

1. ``contradicted_leader`` — crosscheck says the catalog contradicted
   the leading memory claim, or the leader is flagged contradicted.
2. ``contested_leader`` — the leading hit is contested, stale canon,
   or correction-flagged, and no settled uncontested hit stands
   behind it to answer from.
3. ``low_margin`` — the top two hits carry comparable scores
   (``gate_score``/``final_score``/``answer_score``/``score``) within
   ``margin_threshold`` (default 0.08, the rerank margin in
   retrieval.py), genuinely compete (different claims, not the same
   value restated), and the leader is not settled standing over an
   unsettled runner-up. ACT-R ``activation`` is not a confidence and
   is never used as one.
4. ``low_confidence`` — the leader is flagged ``low_confidence``
   (hit or trace), or its score is under ``confidence_floor``
   (default 0.35, the hybrid low-confidence gate floor), and no
   settled hit answers.
5. ``no_hit_near_miss`` — no hits, but near-miss candidates exist
   at or above ``near_miss_floor``. No hits and no near misses
   returns ``None``: that is presence.build_elicitation's open
   unknown, not a second question here.

A conversational result, or a result already carrying an
``elicitation``, never fires.

Rate limiting lives in a caller-owned ``state`` dict (see
``new_state``): at most ``max_per_session`` questions (default 3),
the same dedupe ``key`` never twice, dismissed and answered keys
suppressed. ``decide_elicitation`` records a fired question into the
state it was given; with ``state=None`` it is stateless and applies
no limits. ``record_answer`` / ``dismiss`` are pure: they describe
the learning action for the caller to apply (teach the answer as an
owner-stated claim, ledger ``elicitation_answered``) and update the
state dict. Nothing here writes, ledgers, or teaches.
"""

from __future__ import annotations

import hashlib
import re

__all__ = [
    "DEFAULT_CONFIG", "new_state", "decide_elicitation",
    "record_answer", "dismiss",
]

DEFAULT_CONFIG = {
    "max_per_session": 3,
    # retrieval.py rerank margin: top1-top2 gate_score gap that
    # already counts as "too close to call" in this codebase.
    "margin_threshold": 0.08,
    # retrieval.py hybrid low_confidence: gate_score floor under
    # which the leader is not trusted on its own.
    "confidence_floor": 0.35,
    "near_miss_floor": 0.2,
}

_SCORE_FIELDS = ("gate_score", "final_score", "answer_score", "score")


def new_state() -> dict:
    """Fresh per-session elicitation state (JSON-serializable)."""
    return {"asked_keys": [], "dismissed_keys": [],
            "answered_keys": [], "count": 0}


def _config(config) -> dict:
    merged = dict(DEFAULT_CONFIG)
    if isinstance(config, dict):
        for key in merged:
            if key in config and config[key] is not None:
                merged[key] = config[key]
    return merged


def _state_lists(state: dict) -> dict:
    """Normalize state in place to list-valued keys (tolerates sets
    or missing keys from a caller-built dict)."""
    for key in ("asked_keys", "dismissed_keys", "answered_keys"):
        value = state.get(key) or []
        state[key] = sorted({str(v) for v in value})
    if not isinstance(state.get("count"), int):
        state["count"] = len(state["asked_keys"])
    return state


def _score(hit: dict):
    for field in _SCORE_FIELDS:
        value = hit.get(field)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return float(value)
    return None


def _settled(hit: dict) -> bool:
    """Settled standing, mirroring api._hit_settled as far as the
    hit dict allows: fresh uncontested canon, or a corroborated
    canon-eligible claim (learned_from is its visible trace)."""
    if hit.get("contested") or hit.get("contradicted"):
        return False
    if hit.get("canon") and not hit.get("stale"):
        return True
    return (hit.get("tier") == "canon_eligible"
            and bool(hit.get("learned_from")))


def _flagged(hit: dict) -> bool:
    return bool(hit.get("contested") or hit.get("contradicted")
                or hit.get("correction")
                or (hit.get("canon") and hit.get("stale")))


def _norm(text) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(text or "").lower()).strip()


def _competing(first: dict, second: dict) -> bool:
    """Two hits genuinely compete when they are different claims and
    do not simply restate the same structured value."""
    if first.get("hash") and first.get("hash") == second.get("hash"):
        return False
    if _norm(first.get("text")) == _norm(second.get("text")):
        return False
    same_slot = (
        _norm(first.get("subject")) and
        _norm(first.get("subject")) == _norm(second.get("subject")) and
        _norm(first.get("predicate")) ==
        _norm(second.get("predicate")))
    if same_slot and _norm(first.get("value")) and \
            _norm(first.get("value")) == _norm(second.get("value")):
        return False
    return True


def _candidate(hit: dict) -> dict:
    return {"hash": str(hit.get("hash") or "") or None,
            "text": str(hit.get("text") or ""),
            "score": _score(hit)}


def _snippet(text, limit: int = 140) -> str:
    text = " ".join(str(text or "").split())
    if len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    return text


def _key(reason: str, candidates: list[dict], question: str) -> str:
    parts = [reason]
    identities = sorted(
        c["hash"] or _norm(c["text"]) for c in candidates)
    parts.extend(identities)
    if reason in ("no_hit_near_miss", "low_confidence"):
        # A weak/no answer is about this question; the same weak
        # claim may legitimately be asked about for another one.
        parts.append(_norm(question))
    digest = hashlib.sha256("\x00".join(parts).encode("utf-8"))
    return "elicit-" + digest.hexdigest()[:16]


def _normalize(ask_result) -> dict | None:
    if isinstance(ask_result, list):
        return {"hits": [h for h in ask_result if isinstance(h, dict)],
                "question": "", "crosscheck": {}, "catalog": {},
                "trace": {}, "near_misses": []}
    if not isinstance(ask_result, dict):
        return None
    if ask_result.get("conversation") or ask_result.get("elicitation"):
        return None
    trace = ask_result.get("trace")
    trace = trace if isinstance(trace, dict) else {}
    near = ask_result.get("near_misses") or ask_result.get("candidates")
    if not near and isinstance(trace.get("candidates"), list):
        # Trace candidates carry hashes/scores but no text; they can
        # still ground a near-miss question about the asked topic.
        near = [c for c in trace["candidates"] if isinstance(c, dict)]
    catalog = ask_result.get("catalog")
    return {
        "hits": [h for h in (ask_result.get("hits") or [])
                 if isinstance(h, dict)],
        "question": str(ask_result.get("question")
                        or ask_result.get("query") or ""),
        "crosscheck": ask_result.get("crosscheck")
        if isinstance(ask_result.get("crosscheck"), dict) else {},
        "catalog": catalog if isinstance(catalog, dict) else {},
        "trace": trace,
        "near_misses": [c for c in (near or []) if isinstance(c, dict)],
    }


def decide_elicitation(ask_result, state=None, config=None):
    """One resolving question when genuinely unsure, else None.

    Returns ``{question, reason, candidates, key}``; candidates are
    ``{hash, text, score}`` dicts naming the competing claims.
    Firing records the key/count into ``state`` (when given), which
    is also where the session cap, dedupe, and dismissal suppression
    are enforced.
    """
    cfg = _config(config)
    norm = _normalize(ask_result)
    if norm is None:
        return None
    hits = norm["hits"]
    question = norm["question"]
    settled_any = any(_settled(h) and not _flagged(h) for h in hits)

    reason = None
    candidates: list[dict] = []
    text = ""

    contradicted = (
        norm["crosscheck"].get("outcome") == "contradicted"
        or (hits and hits[0].get("contradicted")))
    if hits and contradicted:
        reason = "contradicted_leader"
        candidates = [_candidate(hits[0])]
        claims = [c for c in (norm["catalog"].get("claims") or [])
                  if isinstance(c, dict) and c.get("text")]
        if claims:
            candidates.append(_candidate(claims[0]))
            text = (
                f'I have two claims that disagree: '
                f'"{_snippet(candidates[0]["text"])}" and '
                f'"{_snippet(candidates[1]["text"])}". '
                f"Which one is right?")
        else:
            text = (
                f'My leading claim was contradicted by a cross-check: '
                f'"{_snippet(candidates[0]["text"])}". '
                f"Is it still right, or should it be replaced?")
    elif hits and _flagged(hits[0]) and not settled_any:
        reason = "contested_leader"
        candidates = [_candidate(hits[0])]
        if len(hits) > 1 and _competing(hits[0], hits[1]):
            candidates.append(_candidate(hits[1]))
            text = (
                f'My leading claim is marked contested: '
                f'"{_snippet(candidates[0]["text"])}", and the next '
                f'claim is "{_snippet(candidates[1]["text"])}". '
                f"Which should I trust?")
        else:
            text = (
                f'My leading claim is marked contested: '
                f'"{_snippet(candidates[0]["text"])}". '
                f"Is it still right, or should it be replaced?")
    elif len(hits) >= 2:
        top, second = hits[0], hits[1]
        top_score, second_score = _score(top), _score(second)
        close = (top_score is not None and second_score is not None
                 and abs(top_score - second_score)
                 < float(cfg["margin_threshold"]))
        # A settled leader over an unsettled runner-up is a clear
        # answer however close the scores sit; two settled claims
        # in a near-tie are a genuine conflict.
        clear_standing = _settled(top) and not _settled(second)
        if close and not clear_standing and _competing(top, second):
            reason = "low_margin"
            candidates = [_candidate(top), _candidate(second)]
            text = (
                f'I have two close claims and I am not sure which '
                f'to trust: "{_snippet(candidates[0]["text"])}" or '
                f'"{_snippet(candidates[1]["text"])}". '
                f"Which is right?")
    if reason is None and hits and not settled_any:
        top = hits[0]
        top_score = _score(top)
        weak = bool(top.get("low_confidence")
                    or norm["trace"].get("low_confidence")
                    or (top_score is not None
                        and top_score < float(cfg["confidence_floor"])))
        if weak:
            reason = "low_confidence"
            candidates = [_candidate(top)]
            text = (
                f'The closest claim I have is '
                f'"{_snippet(candidates[0]["text"])}", but it '
                f"matches weakly and I am not sure it answers you. "
                f"Is that right, or is there a better answer?")
    if reason is None and not hits:
        near = []
        for cand in norm["near_misses"]:
            score = _score(cand)
            if score is None and isinstance(
                    cand.get("match_quality"), (int, float)):
                score = float(cand["match_quality"])
            if score is not None and score >= float(
                    cfg["near_miss_floor"]):
                entry = _candidate(cand)
                entry["score"] = score
                near.append(entry)
        near.sort(key=lambda c: (-(c["score"] or 0.0),
                                 c["hash"] or "", c["text"]))
        if near:
            reason = "no_hit_near_miss"
            candidates = near[:2]
            named = [c for c in candidates if c["text"]]
            if len(named) >= 2 and _competing(
                    {"text": named[0]["text"], "hash": named[0]["hash"]},
                    {"text": named[1]["text"], "hash": named[1]["hash"]}):
                text = (
                    f'I do not have a settled answer, only close '
                    f'claims: "{_snippet(named[0]["text"])}" or '
                    f'"{_snippet(named[1]["text"])}". '
                    f"Which is right?")
            elif named:
                text = (
                    f'I do not have a settled answer; the closest '
                    f'claim is "{_snippet(named[0]["text"])}". '
                    f"Is that right, or is there a better answer?")
            elif question:
                text = (
                    f'I have nothing settled on "{_snippet(question)}", '
                    f"only weak near-misses in the record. "
                    f"What is the right answer?")
            else:
                return None
    if reason is None:
        return None

    key = _key(reason, candidates, question)
    if state is not None:
        _state_lists(state)
        if key in state["asked_keys"] \
                or key in state["dismissed_keys"] \
                or key in state["answered_keys"]:
            return None
        if state["count"] >= int(cfg["max_per_session"]):
            return None
        state["asked_keys"] = sorted(state["asked_keys"] + [key])
        state["count"] += 1
    return {"question": text, "reason": reason,
            "candidates": candidates, "key": key}


def record_answer(state, elicitation, answer_text) -> dict:
    """Describe the learning action for an elicitation answer.

    Pure: the caller applies it — teach ``teach_text`` as an
    owner-stated claim (api.teach) and ledger ``ledger_event`` with
    ``data``. The key is marked answered in ``state`` so the same
    question is never asked again. An empty answer teaches nothing
    and says so instead of raising into the caller's turn.
    """
    elicitation = elicitation if isinstance(elicitation, dict) else {}
    key = str(elicitation.get("key") or "")
    answer = str(answer_text or "").strip()
    if not answer:
        return {"teach_text": None, "resolves_key": key or None,
                "ledger_event": None,
                "data": {"key": key or None},
                "error": "empty_answer"}
    if state is not None and key:
        _state_lists(state)
        if key not in state["answered_keys"]:
            state["answered_keys"] = sorted(
                state["answered_keys"] + [key])
    candidates = elicitation.get("candidates") or []
    return {
        "teach_text": answer,
        "resolves_key": key or None,
        "ledger_event": "elicitation_answered",
        "data": {
            "key": key or None,
            "reason": elicitation.get("reason"),
            "question": elicitation.get("question"),
            "answer": answer,
            "candidate_hashes": [
                c.get("hash") for c in candidates
                if isinstance(c, dict) and c.get("hash")],
        },
    }


def dismiss(state, elicitation) -> dict:
    """Suppress an elicitation key for the session. Pure; no ledger
    event is proposed for a dismissal — it is session state, not a
    change to what Mynd knows."""
    if isinstance(elicitation, dict):
        key = str(elicitation.get("key") or "")
    else:
        key = str(elicitation or "")
    if state is not None and key:
        _state_lists(state)
        if key not in state["dismissed_keys"]:
            state["dismissed_keys"] = sorted(
                state["dismissed_keys"] + [key])
    return {"dismissed_key": key or None, "suppressed": bool(key)}
