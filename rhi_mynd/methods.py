# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Active learning (v1.6.2): method records as procedural memory.

PRE-TRIAL. Implements the active-learning integration spec
(2026-12-08, source protocol shuo4476-ship-it/muse-active-learning,
MIT, on @HoneyBiu's proactive-learning protocol; B authorized
2026-12-08). The source protocol is discipline-by-instruction;
this module makes every element mechanical and ledger-auditable:

- A method is a first-class procedural-memory record keyed by
  problem key (impasse kind + question shape), with solution,
  usage steps, limits, and counters that move only on ledgered
  events. Candidate methods (found by search, not yet
  owner-validated) live in a separate candidate lane and are
  never applied: ``apply_method`` denies and ledgers the denial
  unless an owner-validation event (``method_validated``) is in
  the record's history.
- Impasse flow: a validated, still-applicable method applies
  directly (ledgered as a use). Otherwise a search flow opens
  (or resumes from prospective state): the outbound query is
  sanitized (no owner-private strings, no filesystem paths, no
  emails, no internal-looking tokens), candidates are proposed
  one at a time with rationale and limits, and the owner must
  confirm before first use. Declined candidates stay excluded
  on resume; sources already checked stay checked. Nothing
  qualifying ends in a receipted abstention naming the sources
  checked and the stuck point — the standard is never lowered
  silently.
- Promotion: at uses >= 5 and verified improvements >= 2 a
  method earns exactly one promotion proposal to a canon
  procedure (named, versioned, invocable by problem key). The
  proposal and the owner's answer are ledgered; refusal or
  deferral suppresses re-proposal until the owner raises a
  revisit. On promotion the method record is replaced by a
  one-line index pointing at the canon procedure (name +
  version + ledger seq). A canon procedure whose ledgered
  failure rate over the declared window crosses the bar is
  proposed for demotion back to method status, history intact.
- Completion check: a deliverable is checked against the last
  owner-confirmed scope before anything is reported complete;
  the check is ledgered and a gap returns the missing items
  (the caller fires the impasse flow), never a completion.

State is event-sourced: every mutation appends one ledger
event and applies it through the single ``_apply`` path, so
recomputing from the ledger reproduces the stored state
exactly. ``verify_counters`` recomputes and reports any
mismatch (a hand-edited count fails verification).

Honest limits: the 5/2 promotion bar is adopted from the
source protocol, not derived from Mynd data (stated in the
evidence register); it is owner-tunable and re-measurable once
real method traffic exists. Search quality rides the injected
``search_fn`` (catalog/web in a host); the deterministic core
owns lookup, sanitization, counting, gating, and receipts, and
never fetches on its own. Method promotion is internal
procedure canon, not a 15D/The Sitting label; the brain still never
scores itself. Stdlib only, deterministic given ledger + inputs.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

# Promotion bar: uses >= 5 and verified improvements >= 2.
# Adopted from the source protocol (shuo4476-ship-it/
# muse-active-learning, on @HoneyBiu's proactive-learning
# protocol), NOT derived from Mynd data. Owner-tunable;
# re-measure once real method traffic exists.
PROMOTION_USES = 5
PROMOTION_IMPROVEMENTS = 2

# Demotion bar (declared window): a canon procedure is proposed
# for demotion when failures / (uses + failures) >= 0.5 over
# its last 10 applications, with at least 4 applications in
# the window. Declared here, ledgered with every proposal.
DEMOTION_WINDOW = 10
DEMOTION_MIN_APPLICATIONS = 4
DEMOTION_FAILURE_RATE = 0.5

METHOD_STATUSES = ("candidate", "validated", "canon", "demoted")
PROPOSAL_STATES = ("none", "proposed", "refused", "deferred",
                   "approved")
# Statuses whose records may be applied when owner-validated.
# "demoted" is a formerly-canon method back in the method lane:
# still owner-validated, still applicable, history intact.
APPLICABLE_STATUSES = ("validated", "canon", "demoted")


def make_problem_key(impasse_kind: str, question_shape: str) -> str:
    """Problem key: impasse kind + question shape composite."""
    kind = re.sub(r"[^a-z0-9_]+", "_",
                  str(impasse_kind or "").strip().lower()).strip("_")
    shape = re.sub(r"[^a-z0-9_]+", "_",
                   str(question_shape or "").strip().lower()).strip("_")
    return f"{kind or 'impasse'}:{shape or 'none'}"


_EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")
# Unix paths (/a/b...), home-relative (~/...), Windows paths.
_PATH_RE = re.compile(
    r"(?:~|/[\w.\-]+)(?:/[\w.\-]+)+/?"
    r"|[A-Za-z]:\\(?:[\w.\-]+\\)*[\w.\-]*"
    r"|\\\\[\w.\-]+(?:\\[\w.\-]+)+")
_URL_RE = re.compile(r"\bhttps?://\S+", re.IGNORECASE)
# Internal-looking tokens: long hex digests, name_digits codes,
# key=value internal references, seq/hash/id pointers.
_HEX_RE = re.compile(r"\b[0-9a-f]{16,}\b", re.IGNORECASE)
_CODE_RE = re.compile(r"\b[A-Za-z][A-Za-z0-9]*_\d+\b")
_KV_RE = re.compile(
    r"\b(?:seq|hash|id|token|key|path|home|user|owner)"
    r"\s*[=:]\s*\S+", re.IGNORECASE)


def build_sanitized_query(text: str,
                          private_strings=()) -> str:
    """Build an outbound search query with no owner data.

    Strips, in order: every owner-private string (exact and
    case-insensitive, including as a substring of a larger
    token), email addresses, URLs, filesystem paths (Unix,
    home-relative, Windows, UNC), long hex digests, internal
    name_digits codes, and internal key=value references.
    What remains is the public problem description. The
    sanitization test seeds private strings and asserts none
    survive into the query handed to the search function.
    """
    query = str(text or "")
    for private in private_strings or ():
        needle = str(private or "").strip()
        if not needle:
            continue
        # Remove any whitespace-delimited token containing the
        # private string, then any remaining bare occurrence.
        pattern = re.compile(
            r"\S*" + re.escape(needle) + r"\S*", re.IGNORECASE)
        query = pattern.sub(" ", query)
        query = re.sub(re.escape(needle), " ", query,
                       flags=re.IGNORECASE)
    query = _EMAIL_RE.sub(" ", query)
    query = _URL_RE.sub(" ", query)
    query = _PATH_RE.sub(" ", query)
    query = _KV_RE.sub(" ", query)
    query = _HEX_RE.sub(" ", query)
    query = _CODE_RE.sub(" ", query)
    query = re.sub(r"\s+", " ", query).strip(" ,;:")
    return query


def _slug(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_",
                  str(text or "").strip().lower()).strip("_")
    return slug or "method"


@dataclass
class MethodRecord:
    """One procedural-memory record (method or candidate)."""

    method_id: str
    problem_key: str
    problem: str = ""
    solution: str = ""
    usage: list = field(default_factory=list)
    limits: dict = field(default_factory=dict)
    status: str = "candidate"
    uses: int = 0
    improvements: int = 0
    failures: int = 0
    validated_by: int | None = None
    last_used_seq: int | None = None
    last_improved_seq: int | None = None
    proposal_state: str = "none"
    revisit_seq: int | None = None
    # Proposal / canon bookkeeping.
    rationale: str = ""
    source: str = ""
    created_seq: int | None = None
    promotion_seq: int | None = None
    canon_name: str = ""
    canon_version: int = 0
    canon_seq: int | None = None
    index_line: str = ""
    demotion_state: str = "none"
    demotions: int = 0
    outcomes: list = field(default_factory=list)

    @property
    def applicable(self) -> bool:
        """Owner-validated and in an applicable lane."""
        return (self.validated_by is not None
                and self.status in APPLICABLE_STATUSES)

    def failure_rate(self, window: int = DEMOTION_WINDOW) -> float:
        recent = self.outcomes[-window:] if window else self.outcomes
        if not recent:
            return 0.0
        return sum(1 for ok in recent if not ok) / len(recent)

    def to_json(self) -> dict:
        return {
            "method_id": self.method_id,
            "problem_key": self.problem_key,
            "problem": self.problem,
            "solution": self.solution,
            "usage": list(self.usage),
            "limits": dict(self.limits),
            "status": self.status,
            "uses": self.uses,
            "improvements": self.improvements,
            "failures": self.failures,
            "validated_by": self.validated_by,
            "last_used_seq": self.last_used_seq,
            "last_improved_seq": self.last_improved_seq,
            "proposal_state": self.proposal_state,
            "revisit_seq": self.revisit_seq,
            "rationale": self.rationale,
            "source": self.source,
            "created_seq": self.created_seq,
            "promotion_seq": self.promotion_seq,
            "canon_name": self.canon_name,
            "canon_version": self.canon_version,
            "canon_seq": self.canon_seq,
            "index_line": self.index_line,
            "demotion_state": self.demotion_state,
            "demotions": self.demotions,
            "outcomes": list(self.outcomes),
        }

    @classmethod
    def from_json(cls, data: dict) -> "MethodRecord":
        return cls(
            method_id=str(data.get("method_id", "")),
            problem_key=str(data.get("problem_key", "")),
            problem=str(data.get("problem", "")),
            solution=str(data.get("solution", "")),
            usage=list(data.get("usage") or []),
            limits=dict(data.get("limits") or {}),
            status=str(data.get("status", "candidate")),
            uses=int(data.get("uses", 0)),
            improvements=int(data.get("improvements", 0)),
            failures=int(data.get("failures", 0)),
            validated_by=data.get("validated_by"),
            last_used_seq=data.get("last_used_seq"),
            last_improved_seq=data.get("last_improved_seq"),
            proposal_state=str(data.get("proposal_state", "none")),
            revisit_seq=data.get("revisit_seq"),
            rationale=str(data.get("rationale", "")),
            source=str(data.get("source", "")),
            created_seq=data.get("created_seq"),
            promotion_seq=data.get("promotion_seq"),
            canon_name=str(data.get("canon_name", "")),
            canon_version=int(data.get("canon_version", 0)),
            canon_seq=data.get("canon_seq"),
            index_line=str(data.get("index_line", "")),
            demotion_state=str(data.get("demotion_state", "none")),
            demotions=int(data.get("demotions", 0)),
            outcomes=[bool(x) for x in (data.get("outcomes") or [])],
        )


class MethodError(ValueError):
    """A method operation refused by the store's own gates."""


class MethodStore:
    """Event-sourced store of method records + search flows.

    Constructed over a Ledger; state is rebuilt from the
    ledger on construction. Every mutation appends exactly
    one ledger event per state change and applies it through
    ``_apply``, so live state and ledger recomputation cannot
    drift apart by construction — ``verify_counters`` proves
    it and catches hand-edited stored counts.
    """

    def __init__(self, ledger):
        self.ledger = ledger
        self.records: dict[str, MethodRecord] = {}
        self.flows: dict[str, dict] = {}
        self.canon_procedures: dict[str, dict] = {}
        self._candidate_counter = 0
        self.recompute_from_ledger(
            ledger.all_entries()
            if hasattr(ledger, "all_entries")
            else ledger.entries())

    # -- event sourcing -----------------------------------------------------

    def _append(self, event: str, data: dict) -> dict:
        entry = self.ledger.append(event, data)
        self._apply(entry)
        return entry

    def recompute_from_ledger(self, entries) -> None:
        """Rebuild all records, flows, and counters from entries."""
        self.records = {}
        self.flows = {}
        self.canon_procedures = {}
        self._candidate_counter = 0
        for entry in sorted(entries, key=lambda e: int(e["seq"])):
            self._apply(entry)

    @classmethod
    def _derive(cls, entries):
        """(records, flows, canon_procedures) from entries only."""
        probe = cls.__new__(cls)
        probe.ledger = None
        probe.records = {}
        probe.flows = {}
        probe.canon_procedures = {}
        probe._candidate_counter = 0
        for entry in sorted(entries, key=lambda e: int(e["seq"])):
            probe._apply(entry)
        return probe.records, probe.flows, probe.canon_procedures

    def _apply(self, entry: dict) -> None:
        event = entry.get("event")
        data = entry.get("data") or {}
        seq = int(entry.get("seq", -1))
        handler = getattr(self, f"_apply_{event}", None)
        if handler is not None:
            handler(data, seq)

    def _record(self, data: dict) -> MethodRecord | None:
        return self.records.get(str(data.get("method_id", "")))

    def _apply_method_candidate(self, data, seq):
        record = MethodRecord.from_json(data.get("record") or {})
        record.created_seq = seq
        self.records[record.method_id] = record
        self._candidate_counter += 1

    def _apply_method_validated(self, data, seq):
        record = self._record(data)
        if record is None:
            return
        record.validated_by = seq
        if record.status == "candidate":
            record.status = "validated"
        flow = self.flows.get(record.problem_key)
        if flow is not None and flow.get("current_candidate_id") \
                == record.method_id:
            flow["step"] = "confirmed"
            flow["last_seq"] = seq

    def _apply_method_use(self, data, seq):
        record = self._record(data)
        if record is None:
            return
        success = bool(data.get("success", True))
        record.outcomes.append(success)
        if success:
            record.uses += 1
            record.last_used_seq = seq
        else:
            record.failures += 1
        flow = self.flows.get(record.problem_key)
        if flow is not None and flow.get("current_candidate_id") \
                == record.method_id and flow.get("step") == "confirmed":
            flow["step"] = "resolved"
            flow["status"] = "resolved"
            flow["last_seq"] = seq

    def _apply_method_improvement(self, data, seq):
        record = self._record(data)
        if record is None:
            return
        record.improvements += 1
        record.last_improved_seq = seq

    def _apply_method_proposal(self, data, seq):
        record = self._record(data)
        kind = str(data.get("kind", ""))
        if kind == "promotion" and record is not None:
            record.proposal_state = "proposed"
            record.promotion_seq = seq
        elif kind == "demotion" and record is not None:
            record.demotion_state = "proposed"
        elif kind == "candidate_use" and record is not None:
            flow = self.flows.get(record.problem_key)
            if flow is not None:
                flow["current_candidate_id"] = record.method_id
                flow["step"] = "proposed"
                flow["status"] = "open"
                flow["last_seq"] = seq

    def _apply_method_proposal_answer(self, data, seq):
        record = self._record(data)
        if record is None:
            return
        kind = str(data.get("kind", ""))
        answer = str(data.get("answer", ""))
        if kind == "promotion":
            record.proposal_state = answer
        elif kind == "demotion":
            record.demotion_state = answer

    def _apply_method_promoted(self, data, seq):
        record = self._record(data)
        if record is None:
            return
        name = str(data.get("canon_name", ""))
        version = int(data.get("canon_version", 1))
        record.status = "canon"
        record.proposal_state = "approved"
        record.canon_name = name
        record.canon_version = version
        record.canon_seq = seq
        # The index line is derived from the promotion event
        # itself (name + version + ledger seq), so live state
        # and ledger recomputation agree byte-for-byte.
        record.index_line = (
            f"{name} v{version} (ledger seq {seq}) "
            f"-> {record.method_id}")
        self.canon_procedures[name] = {
            "name": name,
            "version": version,
            "method_id": record.method_id,
            "problem_key": record.problem_key,
            "solution": record.solution,
            "usage": list(record.usage),
            "limits": dict(record.limits),
            "promoted_seq": seq,
            "active": True,
            "demoted_seq": None,
            "index_line": record.index_line,
        }

    def _apply_method_demoted(self, data, seq):
        record = self._record(data)
        if record is None:
            return
        record.status = "demoted"
        record.demotions += 1
        record.demotion_state = "none"
        # Re-promotion after demotion waits for an owner-raised
        # revisit; thresholds alone do not re-propose.
        record.proposal_state = "deferred"
        procedure = self.canon_procedures.get(record.canon_name)
        if procedure is not None:
            procedure["active"] = False
            procedure["demoted_seq"] = seq

    def _apply_method_revisit_raised(self, data, seq):
        record = self._record(data)
        if record is None:
            return
        record.revisit_seq = seq
        if record.proposal_state in ("refused", "deferred"):
            record.proposal_state = "none"
        if record.demotion_state in ("refused", "deferred"):
            record.demotion_state = "none"

    def _apply_method_candidate_declined(self, data, seq):
        record = self._record(data)
        if record is None:
            return
        flow = self.flows.get(record.problem_key)
        if flow is not None:
            excluded = flow.setdefault("excluded_ids", [])
            if record.method_id not in excluded:
                excluded.append(record.method_id)
            if flow.get("current_candidate_id") == record.method_id:
                flow["current_candidate_id"] = None
            flow["step"] = "declined"
            flow["last_seq"] = seq

    def _apply_method_search_opened(self, data, seq):
        key = str(data.get("problem_key", ""))
        self.flows[key] = {
            "problem_key": key,
            "problem": str(data.get("problem", "")),
            "sanitized_query": str(data.get("sanitized_query", "")),
            "sources_checked": list(data.get("sources_checked") or []),
            "excluded_ids": list(data.get("excluded_ids") or []),
            "candidate_ids": list(data.get("candidate_ids") or []),
            "qualified": {},
            "current_candidate_id": data.get("current_candidate_id"),
            "step": str(data.get("step", "opened")),
            "status": str(data.get("status", "open")),
            "opened_seq": seq,
            "last_seq": seq,
        }

    def _apply_method_search_step(self, data, seq):
        key = str(data.get("problem_key", ""))
        flow = self.flows.get(key)
        if flow is None:
            return
        for source in data.get("sources_checked") or []:
            if source not in flow["sources_checked"]:
                flow["sources_checked"].append(source)
        for cid in data.get("candidate_ids") or []:
            if cid not in flow["candidate_ids"]:
                flow["candidate_ids"].append(cid)
        if data.get("sanitized_query"):
            flow["sanitized_query"] = str(data["sanitized_query"])
        if "current_candidate_id" in data:
            flow["current_candidate_id"] = data.get(
                "current_candidate_id")
        if data.get("step"):
            flow["step"] = str(data["step"])
        if data.get("status"):
            flow["status"] = str(data["status"])
        if data.get("qualified"):
            merged = dict(flow.get("qualified") or {})
            merged.update({str(k): bool(v)
                           for k, v in data["qualified"].items()})
            flow["qualified"] = merged
        flow["last_seq"] = seq

    def _apply_method_search_abstained(self, data, seq):
        key = str(data.get("problem_key", ""))
        flow = self.flows.get(key)
        if flow is not None:
            for source in data.get("sources_checked") or []:
                if source not in flow["sources_checked"]:
                    flow["sources_checked"].append(source)
            flow["step"] = "abstained"
            flow["status"] = "abstained"
            flow["current_candidate_id"] = None
            flow["last_seq"] = seq

    # -- verification ---------------------------------------------------------

    def verify_counters(self) -> list[dict]:
        """Stored counters vs ledger recomputation.

        Returns a list of mismatches (empty when clean). A
        hand-edited stored count fails here: recomputation
        trusts only the ledger.
        """
        derived_records, _, _ = self._derive(self.ledger.entries())
        mismatches: list[dict] = []
        fields = ("uses", "improvements", "failures", "validated_by",
                  "last_used_seq", "last_improved_seq", "status",
                  "proposal_state", "demotions")
        for method_id, stored in sorted(self.records.items()):
            derived = derived_records.get(method_id)
            if derived is None:
                mismatches.append({
                    "method_id": method_id, "field": "record",
                    "stored": "present", "recomputed": "missing"})
                continue
            for name in fields:
                if getattr(stored, name) != getattr(derived, name):
                    mismatches.append({
                        "method_id": method_id, "field": name,
                        "stored": getattr(stored, name),
                        "recomputed": getattr(derived, name)})
            if list(stored.outcomes) != list(derived.outcomes):
                mismatches.append({
                    "method_id": method_id, "field": "outcomes",
                    "stored": list(stored.outcomes),
                    "recomputed": list(derived.outcomes)})
        for method_id in sorted(derived_records):
            if method_id not in self.records:
                mismatches.append({
                    "method_id": method_id, "field": "record",
                    "stored": "missing", "recomputed": "present"})
        return mismatches

    def snapshot(self) -> dict:
        """Savepoint cache of method state (ledger stays truth)."""
        return {
            "records": [self.records[mid].to_json()
                        for mid in sorted(self.records)],
            "flows": {key: dict(flow)
                      for key, flow in sorted(self.flows.items())},
            "canon_procedures": {
                name: dict(proc)
                for name, proc in sorted(self.canon_procedures.items())},
        }

    def verify_snapshot(self, snapshot: dict) -> list[dict]:
        """Compare a savepoint cache against ledger truth."""
        mismatches: list[dict] = []
        cached = {}
        for raw in (snapshot or {}).get("records") or []:
            record = MethodRecord.from_json(raw)
            cached[record.method_id] = record
        for method_id, record in sorted(cached.items()):
            truth = self.records.get(method_id)
            if truth is None:
                mismatches.append({
                    "method_id": method_id, "field": "record",
                    "stored": "present in snapshot",
                    "recomputed": "missing from ledger"})
                continue
            for name in ("uses", "improvements", "failures",
                         "validated_by", "status", "proposal_state"):
                if getattr(record, name) != getattr(truth, name):
                    mismatches.append({
                        "method_id": method_id, "field": name,
                        "stored": getattr(record, name),
                        "recomputed": getattr(truth, name)})
        for method_id in sorted(self.records):
            if method_id not in cached:
                mismatches.append({
                    "method_id": method_id, "field": "record",
                    "stored": "missing from snapshot",
                    "recomputed": "present in ledger"})
        return mismatches

    def summary(self) -> dict:
        """Status summary: counts by status, open searches,
        pending proposals (promotion, demotion, candidate)."""
        counts = {status: 0 for status in METHOD_STATUSES}
        for record in self.records.values():
            if record.status in counts:
                counts[record.status] += 1
        pending = []
        for record in self.records.values():
            if record.proposal_state == "proposed":
                pending.append({"method_id": record.method_id,
                                "kind": "promotion"})
            if record.demotion_state == "proposed":
                pending.append({"method_id": record.method_id,
                                "kind": "demotion"})
        for flow in self.flows.values():
            if flow.get("step") == "proposed" \
                    and flow.get("current_candidate_id"):
                pending.append({
                    "method_id": flow["current_candidate_id"],
                    "kind": "candidate_use",
                    "problem_key": flow["problem_key"]})
        open_searches = [
            {"problem_key": flow["problem_key"],
             "step": flow.get("step"),
             "sources_checked": list(flow.get("sources_checked") or []),
             "excluded_ids": list(flow.get("excluded_ids") or []),
             "current_candidate_id": flow.get("current_candidate_id")}
            for flow in self.flows.values()
            if flow.get("status") == "open"
        ]
        return {
            "counts": counts,
            "total": len(self.records),
            "canon_procedures": sorted(
                name for name, proc in self.canon_procedures.items()
                if proc.get("active")),
            "open_searches": open_searches,
            "pending_proposals": pending,
        }

    # -- lookups --------------------------------------------------------------

    def get(self, method_id: str) -> MethodRecord | None:
        return self.records.get(str(method_id))

    def list_records(self, status: str | None = None) -> list[MethodRecord]:
        records = [self.records[mid] for mid in sorted(self.records)]
        if status is not None:
            records = [r for r in records if r.status == status]
        return records

    def find_applicable(self, problem_key: str) -> MethodRecord | None:
        """A validated, still-applicable method for the key.

        Canon procedures win over plain methods (invocable by
        key); ties break by most uses, then method_id, so the
        choice is deterministic.
        """
        candidates = [r for r in self.records.values()
                      if r.problem_key == problem_key and r.applicable]
        if not candidates:
            return None
        candidates.sort(key=lambda r: (
            0 if r.status == "canon" else 1, -r.uses, r.method_id))
        return candidates[0]

    # -- candidate lane ---------------------------------------------------------

    def add_candidate(self, problem_key: str, problem: str,
                      solution: str, usage=None, limits=None,
                      rationale: str = "", source: str = "") -> MethodRecord:
        """Ledger a candidate method (never applicable as-is).

        ``usage`` accepts a list of steps or a single step as a
        plain string; ``limits`` accepts a mapping or a plain
        string (kept as ``{"note": ...}``). Other shapes raise
        MethodError — a malformed candidate must never crash the
        impasse flow or silently char-split a usage string.
        """
        solution = str(solution or "").strip()
        if not solution:
            raise MethodError("candidate requires a solution")
        if usage is None:
            usage_steps: list[str] = []
        elif isinstance(usage, str):
            usage_steps = [usage] if usage.strip() else []
        elif isinstance(usage, (list, tuple)):
            usage_steps = [str(step) for step in usage]
        else:
            raise MethodError(
                "candidate usage must be a step string or a "
                "list of step strings")
        if limits is None:
            limits_map: dict = {}
        elif isinstance(limits, str):
            limits_map = {"note": limits} if limits.strip() else {}
        elif isinstance(limits, dict):
            limits_map = {str(k): v for k, v in limits.items()}
        else:
            raise MethodError(
                "candidate limits must be a mapping or a "
                "plain string")
        for record in self.records.values():
            if record.problem_key == problem_key \
                    and record.solution == solution \
                    and record.status == "candidate":
                return record
        number = self._candidate_counter + 1
        digest = hashlib.sha256(
            f"{problem_key}|{solution}|{number}".encode("utf-8")
        ).hexdigest()[:8]
        method_id = f"method-{number:04d}-{digest}"
        record = MethodRecord(
            method_id=method_id,
            problem_key=str(problem_key),
            problem=str(problem or ""),
            solution=solution,
            usage=usage_steps,
            limits=limits_map,
            status="candidate",
            rationale=str(rationale or ""),
            source=str(source or ""),
        )
        self._append("method_candidate", {"record": record.to_json()})
        return self.records[method_id]

    def confirm_candidate(self, method_id: str,
                          owner: str = "owner") -> dict:
        """Owner confirmation: candidate becomes a method.

        Ledgers ``method_validated``; the event's seq becomes
        the record's ``validated_by``. Confirmation alone does
        not apply the method — ``apply_method`` does, and only
        now may it succeed.
        """
        record = self.get(method_id)
        if record is None:
            raise MethodError(f"unknown method: {method_id}")
        if record.validated_by is not None:
            return {"ok": True, "method_id": method_id,
                    "already_validated": True,
                    "validated_by": record.validated_by}
        entry = self._append("method_validated", {
            "method_id": method_id, "owner": str(owner),
            "problem_key": record.problem_key})
        return {"ok": True, "method_id": method_id,
                "validated_by": int(entry["seq"]),
                "status": self.records[method_id].status}

    def decline_candidate(self, method_id: str,
                          reason: str = "") -> dict:
        """Owner declines a proposed candidate.

        The candidate stays excluded for this problem key
        (including across restarts). The next qualified
        candidate from the open search is proposed, or the
        search abstains with receipts when none remain.
        """
        record = self.get(method_id)
        if record is None:
            raise MethodError(f"unknown method: {method_id}")
        entry = self._append("method_candidate_declined", {
            "method_id": method_id, "reason": str(reason or ""),
            "problem_key": record.problem_key})
        flow = self.flows.get(record.problem_key)
        if flow is None or flow.get("status") != "open":
            return {"ok": True, "kind": "declined",
                    "method_id": method_id,
                    "seq": int(entry["seq"]), "next": None}
        return self._propose_next(record.problem_key,
                                  declined_seq=int(entry["seq"]))

    # -- application ------------------------------------------------------------

    def apply_method(self, method_id: str, success: bool = True) -> dict:
        """Apply a method. Candidates are denied and ledgered.

        A successful application ledgers ``method_use`` and
        increments uses; a failed one increments failures.
        Either way the promotion/demotion bars are re-checked
        afterwards (live path only; recomputation replays the
        proposal events already in the ledger).
        """
        record = self.get(method_id)
        if record is None:
            entry = self._append("method_apply_denied", {
                "method_id": str(method_id),
                "reason": "unknown_method"})
            return {"ok": False, "method_id": str(method_id),
                    "reason": "unknown_method",
                    "seq": int(entry["seq"])}
        if not record.applicable:
            entry = self._append("method_apply_denied", {
                "method_id": method_id,
                "reason": "candidate_lane_no_owner_validation",
                "status": record.status,
                "validated_by": record.validated_by})
            return {"ok": False, "method_id": method_id,
                    "reason": "candidate_lane_no_owner_validation",
                    "seq": int(entry["seq"])}
        entry = self._append("method_use", {
            "method_id": method_id, "success": bool(success),
            "problem_key": record.problem_key,
            "via": ("canon_procedure" if record.status == "canon"
                    else "method")})
        updated = self.records[method_id]
        result = {"ok": True, "method_id": method_id,
                  "success": bool(success),
                  "uses": updated.uses, "failures": updated.failures,
                  "seq": int(entry["seq"])}
        if updated.status == "canon":
            proposal = self._maybe_propose_demotion(updated)
            if proposal is not None:
                result["demotion_proposal"] = proposal
        else:
            proposal = self._maybe_propose_promotion(updated)
            if proposal is not None:
                result["promotion_proposal"] = proposal
        return result

    def record_improvement(self, method_id: str, before_ref: str,
                           after_ref: str, note: str = "") -> dict:
        """Ledger a verified improvement (before/after required).

        Improvements increment only on a ledgered before/after
        pair naming distinct references; an unverified claim of
        improvement is refused, never counted.
        """
        record = self.get(method_id)
        if record is None:
            raise MethodError(f"unknown method: {method_id}")
        before = str(before_ref or "").strip()
        after = str(after_ref or "").strip()
        if not before or not after or before == after:
            raise MethodError(
                "improvement requires distinct before/after refs")
        entry = self._append("method_improvement", {
            "method_id": method_id, "before_ref": before,
            "after_ref": after, "note": str(note or "")})
        updated = self.records[method_id]
        result = {"ok": True, "method_id": method_id,
                  "improvements": updated.improvements,
                  "seq": int(entry["seq"])}
        if updated.status != "canon":
            proposal = self._maybe_propose_promotion(updated)
            if proposal is not None:
                result["promotion_proposal"] = proposal
        return result

    # -- promotion / demotion ---------------------------------------------------

    def _maybe_propose_promotion(self, record: MethodRecord) -> dict | None:
        if record.status not in ("validated", "demoted"):
            return None
        if record.proposal_state != "none":
            return None
        if record.uses < PROMOTION_USES \
                or record.improvements < PROMOTION_IMPROVEMENTS:
            return None
        entry = self._append("method_proposal", {
            "method_id": record.method_id, "kind": "promotion",
            "uses": record.uses, "improvements": record.improvements,
            "threshold_uses": PROMOTION_USES,
            "threshold_improvements": PROMOTION_IMPROVEMENTS,
            "threshold_basis": "adopted_not_derived"})
        return {"method_id": record.method_id, "kind": "promotion",
                "seq": int(entry["seq"])}

    def answer_promotion(self, method_id: str, answer: str,
                         canon_name: str | None = None) -> dict:
        """Owner answer to a promotion proposal.

        Approved: the method becomes a canon procedure (named,
        versioned) and its record is replaced by a one-line
        index pointing at the procedure. Refused/deferred: no
        re-proposal until ``raise_revisit``.
        """
        record = self.get(method_id)
        if record is None:
            raise MethodError(f"unknown method: {method_id}")
        answer = str(answer or "").strip().lower()
        if answer not in ("approved", "refused", "deferred"):
            raise MethodError(
                "promotion answer must be approved|refused|deferred")
        if record.proposal_state != "proposed":
            raise MethodError(
                f"no pending promotion proposal for {method_id} "
                f"(proposal_state={record.proposal_state})")
        entry = self._append("method_proposal_answer", {
            "method_id": method_id, "kind": "promotion",
            "answer": answer})
        result = {"ok": True, "method_id": method_id,
                  "answer": answer, "seq": int(entry["seq"])}
        if answer != "approved":
            return result
        name = _slug(canon_name) if canon_name else (
            f"{_slug(record.problem_key)}_{_slug(method_id)}")
        existing = self.canon_procedures.get(name)
        version = int(existing["version"]) + 1 if existing else 1
        promoted = self._append("method_promoted", {
            "method_id": method_id, "canon_name": name,
            "canon_version": version,
            "problem_key": record.problem_key})
        seq = int(promoted["seq"])
        updated = self.records[method_id]
        result.update({"canon_name": name, "canon_version": version,
                       "promoted_seq": seq,
                       "index_line": updated.index_line})
        return result

    def _maybe_propose_demotion(self, record: MethodRecord) -> dict | None:
        if record.status != "canon":
            return None
        if record.demotion_state != "none":
            return None
        window = record.outcomes[-DEMOTION_WINDOW:]
        if len(window) < DEMOTION_MIN_APPLICATIONS:
            return None
        rate = record.failure_rate()
        if rate < DEMOTION_FAILURE_RATE:
            return None
        entry = self._append("method_proposal", {
            "method_id": record.method_id, "kind": "demotion",
            "failure_rate": round(rate, 4),
            "window": len(window),
            "window_size": DEMOTION_WINDOW,
            "min_applications": DEMOTION_MIN_APPLICATIONS,
            "threshold_rate": DEMOTION_FAILURE_RATE,
            "canon_name": record.canon_name})
        return {"method_id": record.method_id, "kind": "demotion",
                "failure_rate": round(rate, 4),
                "seq": int(entry["seq"])}

    def answer_demotion(self, method_id: str, answer: str) -> dict:
        """Owner answer to a demotion proposal.

        Approved: the canon procedure returns to the method
        lane (status demoted, still owner-validated) with its
        full history intact; re-promotion waits for a revisit.
        """
        record = self.get(method_id)
        if record is None:
            raise MethodError(f"unknown method: {method_id}")
        answer = str(answer or "").strip().lower()
        if answer not in ("approved", "refused", "deferred"):
            raise MethodError(
                "demotion answer must be approved|refused|deferred")
        if record.demotion_state != "proposed":
            raise MethodError(
                f"no pending demotion proposal for {method_id} "
                f"(demotion_state={record.demotion_state})")
        entry = self._append("method_proposal_answer", {
            "method_id": method_id, "kind": "demotion",
            "answer": answer})
        result = {"ok": True, "method_id": method_id,
                  "answer": answer, "seq": int(entry["seq"])}
        if answer == "approved":
            demoted = self._append("method_demoted", {
                "method_id": method_id,
                "canon_name": record.canon_name,
                "failure_rate": round(record.failure_rate(), 4),
                "uses": record.uses, "failures": record.failures,
                "improvements": record.improvements})
            result["demoted_seq"] = int(demoted["seq"])
            result["status"] = self.records[method_id].status
        return result

    def raise_revisit(self, method_id: str, note: str = "") -> dict:
        """Owner raises a refused/deferred proposal again.

        Clears the suppression (ledgered) and re-checks the
        bars: a method still over the promotion bar earns a
        fresh proposal; a canon procedure still over the
        demotion bar earns a fresh demotion proposal.
        """
        record = self.get(method_id)
        if record is None:
            raise MethodError(f"unknown method: {method_id}")
        entry = self._append("method_revisit_raised", {
            "method_id": method_id, "note": str(note or "")})
        result = {"ok": True, "method_id": method_id,
                  "revisit_seq": int(entry["seq"])}
        updated = self.records[method_id]
        if updated.status == "canon":
            proposal = self._maybe_propose_demotion(updated)
            if proposal is not None:
                result["demotion_proposal"] = proposal
        else:
            proposal = self._maybe_propose_promotion(updated)
            if proposal is not None:
                result["promotion_proposal"] = proposal
        return result

    # -- impasse flow -------------------------------------------------------------

    def handle_impasse(self, problem_key: str, problem_text: str,
                       search_fn=None, private_strings=()) -> dict:
        """Run the stuck-point protocol for one impasse.

        1. A validated applicable method applies directly
           (ledgered use).
        2. An open search flow resumes at its current step:
           a pending proposal is re-presented without
           re-searching; sources checked stay checked and
           excluded candidates stay excluded.
        3. Otherwise a search opens: sanitized query ->
           ``search_fn`` -> first qualified candidate proposed
           with rationale and limits (owner confirmation is
           required before first use, via ``confirm_candidate``).
        4. Nothing qualifying: receipted abstention naming the
           sources checked and the stuck point.

        ``search_fn(sanitized_query)`` returns a list of
        candidate dicts {solution, usage, limits, rationale,
        source, qualified?} or a dict {candidates,
        sources_checked}. The core never fetches on its own;
        without a search_fn the only source checked is method
        memory itself, and the abstention says so.
        """
        problem_key = str(problem_key)
        applicable = self.find_applicable(problem_key)
        if applicable is not None:
            applied = self.apply_method(applicable.method_id,
                                        success=True)
            return {"kind": "applied", "problem_key": problem_key,
                    "method_id": applicable.method_id,
                    "status": applicable.status,
                    "uses": applied.get("uses"),
                    "seq": applied.get("seq"),
                    "resumed": False}
        flow = self.flows.get(problem_key)
        if flow is not None and flow.get("status") == "open" \
                and flow.get("current_candidate_id"):
            record = self.get(flow["current_candidate_id"])
            if record is not None and record.status == "candidate":
                entry = self._append("method_search_step", {
                    "problem_key": problem_key, "step": "resumed",
                    "current_candidate_id": record.method_id})
                return self._proposal_result(
                    record, flow, resumed=True,
                    seq=int(entry["seq"]))
        if flow is not None and flow.get("status") == "abstained":
            return {"kind": "abstention", "problem_key": problem_key,
                    "sources_checked": list(
                        flow.get("sources_checked") or []),
                    "stuck_point": problem_key,
                    "excluded_ids": list(flow.get("excluded_ids") or []),
                    "resumed": True,
                    "seq": flow.get("last_seq")}
        return self._open_search(problem_key, problem_text,
                                 search_fn, private_strings,
                                 resumed=flow is not None)

    def _open_search(self, problem_key, problem_text, search_fn,
                     private_strings, resumed=False) -> dict:
        sanitized = build_sanitized_query(problem_text,
                                          private_strings)
        candidates: list[dict] = []
        sources: list[str] = ["method_memory"]
        if search_fn is not None:
            found = search_fn(sanitized)
            if isinstance(found, dict):
                candidates = list(found.get("candidates") or [])
                for source in found.get("sources_checked") or []:
                    if source not in sources:
                        sources.append(str(source))
            else:
                candidates = list(found or [])
            for cand in candidates:
                source = str(cand.get("source") or "search")
                if source not in sources:
                    sources.append(source)
        flow = self.flows.get(problem_key)
        if flow is None:
            self._append("method_search_opened", {
                "problem_key": problem_key,
                "problem": str(problem_text or ""),
                "sanitized_query": sanitized,
                "sources_checked": sources,
                "step": "opened", "status": "open"})
            flow = self.flows[problem_key]
        candidate_ids: list[str] = []
        qualified: dict[str, bool] = {}
        for cand in candidates:
            if not isinstance(cand, dict):
                continue
            solution = str(cand.get("solution") or "").strip()
            if not solution:
                continue
            record = self.add_candidate(
                problem_key, problem_text, solution,
                usage=cand.get("usage") or [],
                limits=cand.get("limits") or {},
                rationale=str(cand.get("rationale") or ""),
                source=str(cand.get("source") or "search"))
            if record.method_id not in candidate_ids:
                candidate_ids.append(record.method_id)
            qualified[record.method_id] = bool(
                cand.get("qualified", True)) and bool(
                cand.get("usage")) and record.method_id not in (
                flow.get("excluded_ids") or [])
        self._append("method_search_step", {
            "problem_key": problem_key, "step": "searched",
            "sanitized_query": sanitized,
            "sources_checked": sources,
            "candidate_ids": candidate_ids,
            "qualified": qualified})
        return self._propose_next(problem_key, resumed=resumed)

    def _propose_next(self, problem_key: str, resumed=False,
                      declined_seq=None) -> dict:
        flow = self.flows.get(problem_key)
        if flow is None:
            raise MethodError(f"no open search for {problem_key}")
        excluded = set(flow.get("excluded_ids") or [])
        qualified = flow.get("qualified") or {}
        for method_id in flow.get("candidate_ids") or []:
            if method_id in excluded:
                continue
            record = self.get(method_id)
            if record is None or record.status != "candidate":
                continue
            # On resume after restart the in-memory qualified
            # map is gone; a stored candidate with usage steps
            # counts as qualified (it was recorded from a
            # search result that carried usage).
            is_qualified = qualified.get(
                method_id, bool(record.usage))
            if not is_qualified:
                continue
            entry = self._append("method_proposal", {
                "method_id": method_id, "kind": "candidate_use",
                "problem_key": problem_key,
                "rationale": record.rationale,
                "limits": dict(record.limits),
                "source": record.source})
            return self._proposal_result(
                self.records[method_id], self.flows[problem_key],
                resumed=resumed, seq=int(entry["seq"]))
        entry = self._append("method_search_abstained", {
            "problem_key": problem_key,
            "sources_checked": list(flow.get("sources_checked") or []),
            "stuck_point": problem_key,
            "excluded_ids": sorted(excluded),
            "reason": "no_qualified_candidate"})
        return {"kind": "abstention", "problem_key": problem_key,
                "sources_checked": list(
                    self.flows[problem_key].get("sources_checked") or []),
                "stuck_point": problem_key,
                "excluded_ids": sorted(excluded),
                "resumed": resumed, "seq": int(entry["seq"])}

    def _proposal_result(self, record, flow, resumed, seq) -> dict:
        return {
            "kind": "proposal",
            "problem_key": record.problem_key,
            "method_id": record.method_id,
            "solution": record.solution,
            "usage": list(record.usage),
            "limits": dict(record.limits),
            "rationale": record.rationale,
            "source": record.source,
            "sanitized_query": flow.get("sanitized_query", ""),
            "sources_checked": list(flow.get("sources_checked") or []),
            "excluded_ids": list(flow.get("excluded_ids") or []),
            "resumed": bool(resumed),
            "seq": seq,
            "next_step": "owner confirmation required before "
                         "first use (confirm_candidate)",
        }

    def reopen_search(self, problem_key: str, problem_text: str,
                      search_fn=None, private_strings=()) -> dict:
        """Reopen an abstained search, keeping exclusions.

        Sources already checked and excluded candidates carry
        over; the new search only adds.
        """
        flow = self.flows.get(str(problem_key))
        if flow is not None and flow.get("status") == "abstained":
            self._append("method_search_step", {
                "problem_key": str(problem_key), "step": "reopened",
                "status": "open", "current_candidate_id": None})
        return self._open_search(str(problem_key), problem_text,
                                 search_fn, private_strings,
                                 resumed=True)

    # -- completion check -----------------------------------------------------------

    def check_completion(self, scope_items, deliverable_items,
                         scope_id: str = "") -> dict:
        """Check a deliverable against the confirmed scope.

        Ledgered as ``completion_check`` with matched/missing.
        A gap returns complete=False with the missing items —
        the caller fires the impasse flow, not a completion
        report. This check never reports complete with gaps.
        """
        scope = [str(item) for item in (scope_items or [])]
        deliverable = [str(item) for item in (deliverable_items or [])]
        deliverable_set = set(deliverable)
        scope_set = set(scope)
        matched = [item for item in scope if item in deliverable_set]
        missing = [item for item in scope if item not in deliverable_set]
        extra = [item for item in deliverable if item not in scope_set]
        complete = not missing
        entry = self._append("completion_check", {
            "scope_id": str(scope_id or ""),
            "scope_items": scope,
            "deliverable_items": deliverable,
            "matched": matched, "missing": missing,
            "extra": extra, "complete": complete})
        return {"complete": complete, "matched": matched,
                "missing": missing, "extra": extra,
                "scope_id": str(scope_id or ""),
                "seq": int(entry["seq"]),
                "next_step": ("complete" if complete else
                              "gap: fire the impasse flow for "
                              "the missing items")}
