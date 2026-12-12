# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Self-diff (2.0): plain-words summary of how Mynd changed.

Pure logic, stdlib only, no I/O. ``build_self_diff`` reads ledger
entries (dicts ``{seq, ts, event, data, prev, hash}``) and reports
only changes that are actually on the record: new canons and
ratifications, corrections and their propagation to dependents,
settled-standing shifts (promotions, confirmations, re-verification),
contests and demotions, owner teachings, rebirths, and method
promotions. Every line is backed by a structured change carrying the
ledger seq(s) it was computed from. If nothing in that vocabulary
happened in the window, the lines say so plainly instead of
inventing a narrative.

Event vocabulary is grounded in the existing codebase (ledger
``append(...)`` call sites), not invented here:

- ``canon_ratified`` (rebirth.py / conformance.py)
- ``owner_ratification``, ``owner_rejection``, ``claim_promoted``,
  ``claim_rejected`` (research.py)
- ``canon_confirmed``, ``canon_demoted``, ``rebirth_complete``
  (rebirth.py)
- ``canon_contested``, ``canon_stale``, ``canon_reverified``,
  ``canon_recorroborated``, ``canon_reverify_conflict``,
  ``canon_reverify_unresolved`` (consolidation.py / research.py /
  api.py)
- ``claim_correction``, ``claim_contested``, ``owner_teaching``
  (api.py)
- ``correction_propagated`` (propagation.py)
- ``contradiction_detected`` (soar.py)
- ``teaching_promised`` (soul.py), ``research_goal_done``
  (research.py / api.py)
- ``method_promoted``, ``method_demoted`` (methods.py)

One forward-looking exception: ``elicitation_answered`` is the new
2.0 event named by elicitation.py's ``record_answer``; it is handled
here so an elicitation answer is visible in the self-diff once the
caller ledgers it. Unknown events are counted, never narrated, and
malformed entries are skipped and counted. This complements, and
does not replace, presence.build_digest ("since we last spoke") and
soul.Soul.self_diff (snapshot-to-now canon/commitment diff): this is
the change log itself, in plain words, over an arbitrary seq window.

Window semantics match build_digest: entries with ``seq >
since_seq`` are in the window; ``since_seq=None`` means from the
founding entry. Deterministic: same entries, same output.
"""

from __future__ import annotations

__all__ = ["build_self_diff", "CHANGE_EVENTS"]

# event -> (change kind, counts key). Kinds are this module's
# reporting labels; events are the ledger's own names.
_EVENT_KINDS = {
    "canon_ratified": ("new_canon", "new_canons"),
    "owner_ratification": ("ratification", "ratifications"),
    "owner_rejection": ("rejection", "rejections"),
    "claim_promoted": ("settled_shift", "settled_shifts"),
    "canon_confirmed": ("settled_shift", "settled_shifts"),
    "canon_reverified": ("settled_shift", "settled_shifts"),
    "canon_recorroborated": ("settled_shift", "settled_shifts"),
    "claim_correction": ("correction", "corrections"),
    "correction_propagated": ("correction_propagation",
                              "correction_propagations"),
    "claim_contested": ("contested", "contested"),
    "canon_contested": ("contested", "contested"),
    "canon_stale": ("contested", "contested"),
    "canon_reverify_conflict": ("contested", "contested"),
    "canon_reverify_unresolved": ("contested", "contested"),
    "contradiction_detected": ("contested", "contested"),
    "claim_rejected": ("rejection", "rejections"),
    "canon_demoted": ("canon_demoted", "canons_demoted"),
    "owner_teaching": ("teaching", "teachings"),
    "teaching_promised": ("teaching_promised", "teachings_promised"),
    "elicitation_answered": ("elicitation_answered",
                             "elicitations_answered"),
    "research_goal_done": ("open_question_closed",
                           "open_questions_closed"),
    "rebirth_complete": ("rebirth", "rebirths"),
    "method_promoted": ("method_promoted", "methods_promoted"),
    "method_demoted": ("method_demoted", "methods_demoted"),
}

CHANGE_EVENTS = frozenset(_EVENT_KINDS)

_COUNT_KEYS = (
    "new_canons", "ratifications", "settled_shifts", "corrections",
    "correction_propagations", "contested", "rejections",
    "canons_demoted", "teachings", "teachings_promised",
    "elicitations_answered", "open_questions_closed", "rebirths",
    "methods_promoted", "methods_demoted",
)


def _short(hash_value) -> str:
    text = str(hash_value or "")
    return f"{text[:12]}…" if len(text) > 12 else text


def _snippet(text, limit: int = 120) -> str:
    text = " ".join(str(text or "").split())
    if len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    return text


def _claim_ref(data: dict, memory_texts: dict) -> str:
    """Plain reference to the claim an event is about: its text when
    the event or memory carries it, else a short hash, else ''."""
    text = _snippet(data.get("text"))
    if text:
        return f'"{text}"'
    hash_value = str(data.get("hash") or data.get("canon_hash")
                     or data.get("old_hash") or "")
    if hash_value and hash_value in memory_texts:
        return f'"{_snippet(memory_texts[hash_value])}"'
    if hash_value:
        return f"claim {_short(hash_value)}"
    return ""


def _line_for(event: str, data: dict, memory_texts: dict) -> str:
    ref = _claim_ref(data, memory_texts)
    subject = ref or "A claim"
    if event == "canon_ratified":
        return f"{subject} became canon — durable knowledge now."
    if event == "owner_ratification":
        effect = str(data.get("effect") or "")
        if effect == "promoted":
            return f"You ratified {ref or 'a claim'}; it was promoted."
        if effect == "canon_reaffirmed":
            return (f"You reaffirmed {ref or 'a canon'}; it stands "
                    f"as canon again.")
        if effect == "already_canon":
            return (f"You ratified {ref or 'a claim'}; it was "
                    f"already canon, so nothing changed.")
        if effect == "not_a_claim":
            return (f"You ratified {ref or 'a memory'}; it was not "
                    f"a claim, so nothing changed.")
        return f"You ratified {ref or 'a claim'}."
    if event == "owner_rejection":
        return f"You rejected {ref or 'a claim'}."
    if event == "claim_promoted":
        via = str(data.get("via") or "")
        suffix = f" (via {via})" if via else ""
        return (f"{subject} was promoted to settled, corroborated "
                f"standing{suffix}.")
    if event == "canon_confirmed":
        return (f"{subject} was confirmed as a full canon after "
                f"provisional standing.")
    if event == "canon_reverified":
        return f"{subject} was re-verified and stands."
    if event == "canon_recorroborated":
        return f"{subject} was corroborated again and stands firmer."
    if event == "claim_correction":
        new_hash = str(data.get("new_hash") or "")
        question = _snippet(data.get("question"))
        line = f"A correction replaced {ref or 'an earlier claim'}"
        if new_hash:
            line += f" with claim {_short(new_hash)}"
        if question:
            line += f' (asked: "{question}")'
        return line + "."
    if event == "claim_contested":
        return f"{subject} was marked contested — no longer settled."
    if event == "canon_contested":
        return (f"{subject} was marked contested canon — held, but "
                f"no longer settled.")
    if event == "canon_stale":
        return f"{subject} was marked stale canon, pending re-check."
    if event == "canon_reverify_conflict":
        return (f"Re-checking {ref or 'a canon'} found a conflict; "
                f"it is contested now.")
    if event == "canon_reverify_unresolved":
        return (f"Re-checking {ref or 'a canon'} settled nothing; "
                f"it stays in doubt.")
    if event == "contradiction_detected":
        return f"A contradiction was detected involving {ref or 'a claim'}."
    if event == "claim_rejected":
        return f"{subject} was rejected and dropped from standing."
    if event == "canon_demoted":
        return (f"{subject} was demoted from canon back to an "
                f"ordinary fragment.")
    if event == "owner_teaching":
        handle = str(data.get("handle") or "owner")
        who = "You" if handle == "owner" else handle
        return f"{who} taught me: {ref or 'a new claim'}."
    if event == "teaching_promised":
        topic = _snippet(data.get("topic"))
        return (f'A teaching was promised on "{topic}", still '
                f"pending." if topic else
                "A teaching was promised, still pending.")
    if event == "elicitation_answered":
        answer = _snippet(data.get("answer") or data.get("text"))
        return (f'You answered my question and I learned: '
                f'"{answer}".' if answer else
                "You answered a question I asked; the answer "
                "entered the record.")
    if event == "research_goal_done":
        topic = _snippet(data.get("topic") or data.get("question"))
        return (f'An open question closed: "{topic}" now has an '
                f"answer in the record." if topic else
                "An open research question closed with an answer "
                "in the record.")
    if event == "rebirth_complete":
        cycle = data.get("cycle")
        new_canons = data.get("new_canons") or []
        dropped = data.get("dropped") or []
        label = f"Rebirth {cycle}" if cycle is not None else "A rebirth"
        parts = [f"{len(new_canons)} new canon(s)"]
        if isinstance(dropped, list):
            parts.append(f"{len(dropped)} fragment(s) dropped")
        return f"{label} completed: " + ", ".join(parts) + "."
    if event == "method_promoted":
        name = str(data.get("canon_name") or data.get("method_id") or "")
        version = data.get("canon_version")
        label = f'"{name}"' if name else "A method"
        suffix = f" (version {version})" if version is not None else ""
        return f"Method {label} was promoted to a canon procedure{suffix}."
    if event == "method_demoted":
        name = str(data.get("canon_name") or data.get("method_id") or "")
        label = f'"{name}"' if name else "A method"
        return f"Method {label} was demoted from canon procedure."
    return f"Recorded: {event}."


def _memory_snapshot(memory) -> tuple[dict, dict]:
    """(current counts, hash->text) from a SymbolicMemory-like
    object, duck-typed and failure-tolerant."""
    if memory is None:
        return {}, {}
    try:
        fragments = list(memory.fragments(include_archived=True))
    except TypeError:
        try:
            fragments = list(memory.fragments())
        except Exception:
            return {}, {}
    except Exception:
        return {}, {}
    texts = {}
    canons = contested = active = 0
    for frag in fragments:
        hash_value = str(getattr(frag, "hash", "") or "")
        text = str(getattr(frag, "text", "") or "")
        if hash_value and text:
            texts[hash_value] = text
        if getattr(frag, "archived", False):
            continue
        active += 1
        if getattr(frag, "canon", False):
            canons += 1
        if getattr(frag, "contested", False):
            contested += 1
    return ({"fragments": active, "canons": canons,
             "contested": contested}, texts)


def build_self_diff(entries, since_seq=None, memory=None) -> dict:
    """Plain-words diff of how Mynd changed in a ledger window.

    ``entries`` is an iterable of ledger entry dicts (any order).
    ``since_seq`` is exclusive, matching presence.build_digest;
    ``None`` diffs from the founding entry. ``memory`` is an optional
    SymbolicMemory used only to name claims by text and to report
    current canon/fragment/contested counts.

    Returns ``{since_seq, until_seq, lines, counts, changes}`` plus
    ``current`` when memory was supplied. Each change is
    ``{kind, event, seq, seqs, hash, text}`` where ``text`` is the
    matching plain-words line. Correction propagations are grouped
    by their source claim into one change/line carrying every seq.
    """
    since = -1 if since_seq is None else int(since_seq)
    current, memory_texts = _memory_snapshot(memory)

    valid: list[tuple[int, str, dict]] = []
    malformed = 0
    for entry in entries or []:
        try:
            seq = int(entry["seq"])
            event = str(entry["event"])
        except (TypeError, ValueError, KeyError):
            malformed += 1
            continue
        data = entry.get("data") if isinstance(entry, dict) else None
        valid.append((seq, event, data if isinstance(data, dict) else {}))
    valid.sort(key=lambda item: item[0])
    until = valid[-1][0] if valid else since
    window = [item for item in valid if item[0] > since]

    counts = {key: 0 for key in _COUNT_KEYS}
    counts["entries_in_window"] = len(window)
    counts["other_events"] = 0
    counts["malformed_entries"] = malformed

    changes: list[dict] = []
    # correction_propagated entries group by source claim: one line
    # per corrected source, however many dependents were flagged.
    propagation_groups: dict[str, dict] = {}
    for seq, event, data in window:
        mapping = _EVENT_KINDS.get(event)
        if mapping is None:
            counts["other_events"] += 1
            continue
        kind, count_key = mapping
        counts[count_key] += 1
        if event == "correction_propagated":
            source = str(data.get("source_hash") or "")
            group = propagation_groups.get(source)
            if group is None:
                group = {"kind": kind, "event": event, "seq": seq,
                         "seqs": [], "hash": source or None,
                         "dependents": []}
                propagation_groups[source] = group
                changes.append(group)
            group["seqs"].append(seq)
            dependent = str(data.get("hash") or "")
            if dependent:
                group["dependents"].append(dependent)
            continue
        hash_value = str(data.get("hash") or data.get("canon_hash")
                         or data.get("old_hash") or "")
        changes.append({
            "kind": kind,
            "event": event,
            "seq": seq,
            "seqs": [seq],
            "hash": hash_value or None,
            "text": _line_for(event, data, memory_texts),
        })

    for group in propagation_groups.values():
        n = len(group["seqs"])
        source = group["hash"]
        ref = (f'"{_snippet(memory_texts[source])}"'
               if source in memory_texts
               else f"claim {_short(source)}" if source
               else "a corrected claim")
        group["text"] = (
            f"The correction to {ref} also flagged {n} dependent "
            f"claim(s) as contested until re-verified.")
    changes.sort(key=lambda change: change["seq"])

    if changes:
        lines = [change["text"] for change in changes]
    elif not valid:
        lines = ["The record is empty; nothing has changed yet."]
    elif not window:
        lines = [f"Nothing changed in the record since seq {since}."]
    else:
        lines = [
            f"No canon, correction, teaching, rebirth, or method "
            f"change since seq {since} — {len(window)} routine "
            f"record entr{'y' if len(window) == 1 else 'ies'} only."
        ]

    result = {
        "since_seq": since,
        "until_seq": until,
        "lines": lines,
        "counts": counts,
        "changes": changes,
    }
    if current:
        result["current"] = current
    return result
