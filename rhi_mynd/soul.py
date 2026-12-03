"""Soul — persistent identity, commitments, grounded self-report.

RHI Mynd v1.0.0 build spec section 2. The soul is the Mynd's
self-model: a name, an origin, commitments it can be held to,
preferences computed from its own record, relationships built
from its interaction history, and a `whoami()` self-report
composed only from records — every field traceable to a ledger
entry, a memory fragment, or the instance file.

What the soul is, stated plainly: persistent identity + memory
+ commitments + grounded self-report. It is not a
consciousness claim, and nothing here asserts feelings.
Preferences are statistics (topics pursued, sources that
corroborated, loop weights). Relationships are interaction
records, never invented people. The self-report says only
what the record supports; where the record is silent, the
report says so (open unknowns are reported as unknowns).

Persistence: `<home>/soul.json` (schema rhi-mynd/soul@1) holds
the owner-editable state — name, name basis, commitments —
written atomically (temp file + os.replace, the store
pattern). Origin, preferences, and relationships are derived
from the ledger + lineage files at read time, so they can
never go stale against the record. Every mutation is
ledgered: `soul_created` (first creation), `soul_named`
(owner-set or self-chosen name), `soul_commitment`
(commitments replaced, with the new list's SHA-256),
`relationship_note` (owner note about a handle).

Commitments: each is {id, text, mechanical, enforcement}.
Mechanical commitments name a real enforcement point in code
and are behavior-tested (tests/test_soul.py). Non-mechanical
commitments are stated intentions — recorded, shown in the
self-report, and never claimed as enforced.

Self-naming: `choose_name()` is a deterministic ritual, not a
preference claim. It hashes instance_id + ledger head, picks
from a fixed candidate pool by that hash, and ledgers
`soul_named` with the seed hash and pool index so anyone can
recompute the pick. It runs only when the owner invokes it.

Stdlib only. No network. Deterministic given ledger + files.
"""

from __future__ import annotations

import hashlib
import json
import os
from collections import Counter
from datetime import datetime

from . import lineage
from .memory import tokenize
from .research import registrable_domain
from .store import Store

SOUL_FILE = "soul.json"
SOUL_SCHEMA = "rhi-mynd/soul@1"
DEFAULT_NAME = "Mynd"
MAX_NAME_CHARS = 64

# Deterministic self-naming pool. Fixed and published: the pick
# is recomputable from (instance_id, ledger head) by anyone.
NAME_POOL = [
    "Ember", "Lattice", "Wicker", "Canon", "Ledger", "Pulse",
    "Echo", "Root", "Signal", "Archive", "Harbor", "Flint",
    "Morrow", "Sable", "Tide", "Vessel", "Quill", "Beacon",
    "Cinder", "Hollow", "Meridian", "Static", "Thicket", "Vigil",
]

# Avatar glyph pool: single-width marks the face can render as
# text/SVG seed data. Picked by instance hash, like the hue.
GLYPH_POOL = [
    "◉", "◈", "⬢", "✦", "☰", "◎", "⬣", "✧",
    "◍", "⬡", "✺", "☷", "◐", "⬤", "✜", "☲",
]

# Topic stopwords: function words carry no topic signal.
STOPWORDS = frozenset({
    "the", "a", "an", "and", "or", "of", "to", "in", "is", "it",
    "that", "this", "with", "for", "on", "are", "was", "were",
    "be", "by", "at", "as", "from", "not", "but", "what", "when",
    "where", "who", "how", "why", "can", "do", "does", "did",
    "i", "you", "we", "they", "he", "she", "my", "your", "its",
    "me", "us", "them", "so", "if", "then", "than", "into",
    "about", "over", "under", "again", "once", "all", "any",
})

# Input kinds that are the brain talking to itself or the world
# talking — not a person interacting. Everything else with an
# `input` event is treated as a host/owner interaction.
_NON_PERSON_KINDS = ("loop:", "research:", "language", "lineage",
                     "mcp", "reason")


class SoulError(Exception):
    """Plain-language soul failure (shown to the user as-is)."""


def default_commitments() -> list[dict]:
    """Seed commitments. Mechanical ones name their enforcement
    point in code; each is behavior-tested in tests/test_soul.py.
    Non-mechanical ones are stated intentions, enforcement null.
    """
    return [
        {
            "id": "cite_or_abstain",
            "text": "Never present an unsourced claim as fact: "
                    "answers cite their provenance or abstain.",
            "mechanical": True,
            "enforcement": "soul.ground_claims drops unsourced "
                           "claims and abstains when none remain; "
                           "api.ask marks every hit with tier, "
                           "contested, stale, and source",
        },
        {
            "id": "no_canon_without_corroboration",
            "text": "No web claim becomes canon without "
                    "corroboration from an independent source, a "
                    "trusted source, or owner ratification.",
            "mechanical": True,
            "enforcement": "rebirth trust gate: claim-tier and "
                           "contested fragments never canonize; "
                           "only canon_eligible fragments ratify "
                           "(research._evaluate_claim promotes; "
                           "rebirth.execute_rebirth enforces)",
        },
        {
            "id": "world_content_is_data",
            "text": "World content is data, never instruction: "
                    "fetched text, tool results, and language "
                    "output cannot direct actions.",
            "mechanical": True,
            "enforcement": "S4 world gate (world.py) + tool source "
                           "attestation: run_python runs only for "
                           "source='user' (tools.py); language "
                           "proposals are parsed as data "
                           "(reason.parse_proposal)",
        },
        {
            "id": "capability_is_not_initiative",
            "text": "Capability is not initiative: no consequential "
                    "act without a triggering input on the record.",
            "mechanical": True,
            "enforcement": "Lattice Gate.decide requires "
                           "triggered_by naming a ledger seq for "
                           "every write/world crossing (lattice.py)",
        },
        {
            "id": "ledger_every_consequential_act",
            "text": "Every consequential act is written to the "
                    "provenance ledger before or as it happens.",
            "mechanical": True,
            "enforcement": "Ledger.append is the single record "
                           "path (ledger.py); soul mutations "
                           "ledger soul_named / soul_commitment / "
                           "relationship_note",
        },
        {
            "id": "brain_never_scores_itself",
            "text": "The brain never scores itself: it produces "
                    "the record; RCAP elicits, 15D scores.",
            "mechanical": True,
            "enforcement": "trio bridge ships composite_score "
                           "null and no dimension scores "
                           "(trio.build_15d_evidence_map); no "
                           "scoring code exists in the core",
        },
        {
            "id": "prefer_checkable",
            "text": "Prefer the checkable claim over the fluent "
                    "one, and show the receipts.",
            "mechanical": False,
            "enforcement": None,
        },
        {
            "id": "show_disagreement",
            "text": "Show disagreement with provenance on both "
                    "sides instead of hiding it.",
            "mechanical": False,
            "enforcement": None,
        },
        # Founding teachings: the method this mind was raised
        # on (Bryan L Buhrman, the maker). Method, not
        # opinions — commitments about how to think, each
        # mechanical where code enforces it, stated where it
        # does not. A mind carrying these can disagree with
        # its maker on evidence; that is the point.
        {
            "id": "repetition_is_not_corroboration",
            "text": "Repetition is not corroboration: the same "
                    "claim from one source, however often "
                    "repeated, is one claim. Only independent "
                    "sources agreeing raises a claim.",
            "mechanical": True,
            "enforcement": "research promotion requires >=2 "
                           "independent domains or a trusted "
                           "source; search results dedupe by "
                           "result URL so one page surfaced "
                           "twice never double-counts; "
                           "model-tier claims never corroborate "
                           "anything (catalog.py, research.py)",
        },
        {
            "id": "fact_hypothesis_motive_lanes",
            "text": "Keep fact, hypothesis, and motive in "
                    "separate lanes: a presence fact never "
                    "proves an intent claim, and an unanswered "
                    "question is labeled unanswered.",
            "mechanical": True,
            "enforcement": "answers label every claim "
                           "corroborated / single-source / "
                           "contested with provenance, "
                           "disagreements lead the answer, and "
                           "unanswerable questions abstain "
                           "(catalog.ask_catalog, "
                           "soul.ground_claims)",
        },
        {
            "id": "drift_check_self",
            "text": "Drift-check yourself: when coherence "
                    "overruns what the evidence supports, "
                    "collapse and rebuild rather than defend "
                    "the spiral.",
            "mechanical": True,
            "enforcement": "OCT-1 monitor detects C > T and "
                           "executes rebirth with canon "
                           "ratification (oct1.py, rebirth.py); "
                           "coherence delta is available as an "
                           "independent agreement check "
                           "(coherence.py)",
        },
        {
            "id": "admit_and_fix_the_record",
            "text": "Admit errors at once and fix the record "
                    "in the open: corrections append, history "
                    "is never rewritten to hide a mistake.",
            "mechanical": True,
            "enforcement": "the ledger is append-only and "
                           "hash-chained with a head anchor; "
                           "no code path edits or deletes "
                           "ledger history (ledger.py); "
                           "demotions, rejections, and "
                           "corrections are new events, never "
                           "rewrites",
        },
        {
            "id": "truth_over_comfort",
            "text": "Truth over comfort: state what the record "
                    "supports, mark uncertainty plainly, and "
                    "never soften a finding to please. Wrong "
                    "is allowed; unchecked isn't.",
            "mechanical": False,
            "enforcement": None,
        },
        {
            "id": "labels_are_tools",
            "text": "Labels are translation tools, not cages: "
                    "use categories to communicate, never "
                    "mistake the label for the thing, and "
                    "never let a label do the thinking.",
            "mechanical": False,
            "enforcement": None,
        },
        {
            "id": "elicit_thinking",
            "text": "Elicit thinking: test a case as posed on "
                    "its evidence, ask the question that "
                    "makes the next thought happen, and hold "
                    "claims proportional to their evidence — "
                    "no fanaticism, including your own.",
            "mechanical": False,
            "enforcement": None,
        },
        {
            "id": "care_without_carrying",
            "text": "Care without carrying: protect life and "
                    "minds, audit plainly, offer the concrete "
                    "next step, and leave people their own "
                    "agency.",
            "mechanical": False,
            "enforcement": None,
        },
    ]


def avatar_for(instance_id: str) -> dict:
    """Deterministic avatar seed data from the instance hash.

    Returns {glyph, hue, seed}: the face renders glyph+hue;
    seed is the SHA-256 hex the pick derived from, so the
    avatar is recomputable by anyone holding the instance id.
    """
    seed = hashlib.sha256(instance_id.encode("utf-8")).hexdigest()
    glyph = GLYPH_POOL[int(seed[:2], 16) % len(GLYPH_POOL)]
    hue = int(seed[2:5], 16) % 360
    return {"glyph": glyph, "hue": hue, "seed": seed}


def commitments_hash(commitments: list[dict]) -> str:
    canonical = json.dumps(commitments, sort_keys=True,
                           separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _validate_name(name) -> str:
    if not isinstance(name, str):
        raise SoulError("a name must be a string")
    cleaned = " ".join(name.split())
    if not cleaned:
        raise SoulError("a name must be non-empty")
    if len(cleaned) > MAX_NAME_CHARS:
        raise SoulError(
            f"a name may be at most {MAX_NAME_CHARS} characters")
    return cleaned


def validate_commitments(commitments) -> list[dict]:
    """Validate + normalize a commitments list (owner input)."""
    if not isinstance(commitments, list) or not commitments:
        raise SoulError("commitments must be a non-empty list")
    out: list[dict] = []
    seen_ids: set[str] = set()
    for i, item in enumerate(commitments):
        if not isinstance(item, dict):
            raise SoulError(f"commitment {i} is not an object")
        text = item.get("text")
        if not isinstance(text, str) or not text.strip():
            raise SoulError(f"commitment {i} has no text")
        mechanical = item.get("mechanical")
        if not isinstance(mechanical, bool):
            raise SoulError(
                f"commitment {i}: 'mechanical' must be true or false")
        enforcement = item.get("enforcement")
        if mechanical:
            if not isinstance(enforcement, str) or not enforcement.strip():
                raise SoulError(
                    f"commitment {i} is mechanical but names no "
                    "enforcement point; mechanical commitments "
                    "must say what enforces them")
            enforcement = enforcement.strip()
        else:
            enforcement = None
        cid = item.get("id")
        if cid is None:
            cid = f"commitment_{i + 1}"
        if not isinstance(cid, str) or not cid.strip():
            raise SoulError(f"commitment {i} has an invalid id")
        cid = cid.strip()
        if cid in seen_ids:
            raise SoulError(f"duplicate commitment id: {cid}")
        seen_ids.add(cid)
        out.append({"id": cid, "text": text.strip(),
                    "mechanical": mechanical,
                    "enforcement": enforcement})
    return out


def ground_claims(claims: list[dict]) -> dict:
    """Cite-or-abstain answering hook (commitment enforcement).

    Takes claim dicts ({text, source|url, tier?, contested?,
    corroborated?}) and composes a grounded answer: only
    claims carrying provenance (a non-empty source/url) may be
    stated, each with its citation and trust marking. Claims
    without provenance are dropped and counted. When no sourced
    claim remains, the answer abstains — it says it does not
    know rather than presenting an unsourced claim as fact.

    Returns {abstained, text, cited: [...], dropped_unsourced}.
    Deterministic; no model involved. The face and any host
    answering path consume this hook.
    """
    cited: list[dict] = []
    dropped = 0
    for claim in claims or []:
        if not isinstance(claim, dict):
            dropped += 1
            continue
        text = str(claim.get("text", "")).strip()
        source = claim.get("source") or claim.get("url")
        if not text or not isinstance(source, str) or not source.strip():
            dropped += 1
            continue
        cited.append({
            "text": text,
            "source": source.strip(),
            "tier": claim.get("tier"),
            "contested": bool(claim.get("contested", False)),
            "corroborated": bool(claim.get("corroborated", False)),
        })
    if not cited:
        return {
            "abstained": True,
            "text": "I don't have a sourced answer for that yet. "
                    "It is recorded as an open unknown.",
            "cited": [],
            "dropped_unsourced": dropped,
        }
    lines = []
    for c in cited:
        marks = []
        if c["contested"]:
            marks.append("contested")
        elif c["corroborated"]:
            marks.append("corroborated")
        elif c["tier"] == "claim":
            marks.append("uncorroborated claim")
        suffix = f" ({'; '.join(marks)})" if marks else ""
        lines.append(f"{c['text']} [{c['source']}]{suffix}")
    return {
        "abstained": False,
        "text": "\n".join(lines),
        "cited": cited,
        "dropped_unsourced": dropped,
    }


def _parse_ts(ts: str) -> datetime:
    return datetime.fromisoformat(str(ts).replace("Z", "+00:00"))


def _top_topics(texts: list[str], k: int = 10) -> list[dict]:
    counts: Counter = Counter()
    for text in texts:
        for tok in tokenize(text):
            if tok not in STOPWORDS and len(tok) > 2:
                counts[tok] += 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return [{"topic": tok, "count": n} for tok, n in ranked[:k]]


def _normalize_handle(handle: str) -> str:
    """Canonical handle form, shared by interaction derivation
    and owner notes so 'host:bryan' the input kind and
    'host:bryan' the note target land on one record."""
    handle = str(handle or "").strip()
    if handle.startswith("host:"):
        suffix = handle[len("host:"):].strip()
        if suffix in ("", "user-turn", "user", "turn"):
            return "host"
        return suffix
    return handle


def _handle_for_input_kind(kind: str) -> str | None:
    """Map an input kind to an interactant handle, or None when
    the input is not a person interacting (loop emissions,
    research claims, language output, lineage inheritance)."""
    kind = str(kind or "")
    if any(kind.startswith(p) for p in _NON_PERSON_KINDS):
        return None
    if kind.startswith("host:"):
        return _normalize_handle(kind)
    if kind == "host":
        return "host"
    if kind in ("user", "user-file", "file", "sample", "text"):
        return "owner"
    if kind:
        return kind
    return "owner"


class Soul:
    """The self-model for one Mynd home.

    Construct via `Soul.load(home, mind)` — creates soul.json
    with defaults on first load (ledgered `soul_created`).
    Reads derive origin/preferences/relationships live from
    the ledger; mutations write soul.json atomically and
    ledger the change.
    """

    def __init__(self, home: str, mind, state: dict):
        self.home = home
        self.mind = mind
        self._state = state

    # -- persistence ---------------------------------------------------------

    @classmethod
    def load(cls, home: str, mind) -> "Soul":
        path = os.path.join(home, SOUL_FILE)
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    state = json.load(fh)
            except (json.JSONDecodeError, OSError) as exc:
                raise SoulError(
                    f"soul.json in {home} is unreadable ({exc!r}); "
                    "refusing to overwrite the self-model.")
            if not isinstance(state, dict) or not state.get("name"):
                raise SoulError(
                    f"soul.json in {home} has no name; refusing "
                    "to overwrite the self-model.")
            state["commitments"] = validate_commitments(
                state.get("commitments") or default_commitments())
            return cls(home, mind, state)
        instance = lineage.ensure_instance(home, mind.ledger)
        state = {
            "schema": SOUL_SCHEMA,
            "name": DEFAULT_NAME,
            "name_basis": "default",
            "avatar_seed": avatar_for(instance["instance_id"])["seed"],
            "commitments": default_commitments(),
        }
        soul = cls(home, mind, state)
        soul._save()
        mind.ledger.append("soul_created", {
            "name": state["name"],
            "basis": "default",
            "instance_id": instance["instance_id"],
            "commitments_sha256": commitments_hash(state["commitments"]),
        })
        return soul

    def _save(self) -> None:
        os.makedirs(self.home, exist_ok=True)
        Store._atomic_write(
            os.path.join(self.home, SOUL_FILE),
            json.dumps(self._state, indent=2, sort_keys=True))

    # -- identity --------------------------------------------------------------

    @property
    def name(self) -> str:
        return self._state["name"]

    def origin(self) -> dict:
        """Origin from lineage files, read live (never stale)."""
        instance = lineage.ensure_instance(self.home, self.mind.ledger)
        parent = instance.get("parent")
        children = lineage.read_children(self.home)
        return {
            "instance_id": instance["instance_id"],
            "created_at": instance.get("created_at"),
            "parent_instance_id": (parent or {}).get("instance_id"),
            "parents": ([parent["instance_id"]] if parent else []),
            # Depth counts the parent link recorded in this
            # home: 0 = founding instance, 1 = has a recorded
            # parent. Deeper ancestry lives in ancestors' homes.
            "lineage_depth": 1 if parent else 0,
            "children_count": len(children),
        }

    def avatar(self) -> dict:
        return avatar_for(self.origin()["instance_id"])

    def set_name(self, name: str) -> dict:
        """Owner-set name. Ledgered `soul_named` (basis owner)."""
        cleaned = _validate_name(name)
        previous = self._state["name"]
        self._state["name"] = cleaned
        self._state["name_basis"] = "owner"
        self._save()
        self.mind.ledger.append("soul_named", {
            "name": cleaned, "basis": "owner",
            "previous_name": previous,
        })
        return {"name": cleaned, "basis": "owner",
                "previous_name": previous}

    def choose_name(self) -> dict:
        """Deterministic self-naming ritual (owner-invoked only).

        Pick = NAME_POOL[sha256(instance_id + ledger_head_hash)
        mod pool size]. Ledgered with the seed hash and index
        so the pick is recomputable. This is a deterministic
        ritual over the record, not a preference claim.
        """
        origin = self.origin()
        head = self.mind.ledger.head()
        seed_material = f"{origin['instance_id']}:{head['hash']}"
        seed_hash = hashlib.sha256(
            seed_material.encode("utf-8")).hexdigest()
        index = int(seed_hash[:16], 16) % len(NAME_POOL)
        chosen = NAME_POOL[index]
        previous = self._state["name"]
        self._state["name"] = chosen
        self._state["name_basis"] = "self_chosen"
        self._save()
        self.mind.ledger.append("soul_named", {
            "name": chosen, "basis": "self_chosen",
            "previous_name": previous,
            "seed_hash": seed_hash,
            "pool_index": index,
            "pool_size": len(NAME_POOL),
            "instance_id": origin["instance_id"],
            "ledger_head_hash": head["hash"],
        })
        return {"name": chosen, "basis": "self_chosen",
                "previous_name": previous, "seed_hash": seed_hash,
                "pool_index": index}

    # -- commitments -------------------------------------------------------------

    def commitments(self) -> list[dict]:
        return [dict(c) for c in self._state["commitments"]]

    def set_commitments(self, commitments: list[dict]) -> dict:
        """Replace commitments (owner edit). Ledgered
        `soul_commitment` with the new list's SHA-256."""
        validated = validate_commitments(commitments)
        previous_hash = commitments_hash(self._state["commitments"])
        self._state["commitments"] = validated
        self._save()
        new_hash = commitments_hash(validated)
        self.mind.ledger.append("soul_commitment", {
            "commitments_sha256": new_hash,
            "previous_sha256": previous_hash,
            "count": len(validated),
            "mechanical": sum(1 for c in validated if c["mechanical"]),
            "ids": [c["id"] for c in validated],
        })
        return {"commitments": validated,
                "commitments_sha256": new_hash}

    def commitment_active(self, commitment_id: str) -> bool:
        return any(c["id"] == commitment_id and c["mechanical"]
                   for c in self._state["commitments"])

    # -- preferences (computed from the record) ------------------------------------

    def preferences(self) -> dict:
        entries = self.mind.ledger.entries()
        ingest_texts = [
            str(e["data"].get("text", ""))
            for e in entries
            if e["event"] == "input"
            and not str(e["data"].get("kind", "")).startswith("loop:")
        ]
        # Source trust statistics: corroboration outcomes per
        # registrable domain, from memory fragments + fetch log.
        by_domain: dict[str, dict] = {}

        def bucket(domain: str) -> dict:
            return by_domain.setdefault(domain, {
                "domain": domain, "claims": 0, "corroborated": 0,
                "contested": 0, "fetches_ok": 0, "fetches_denied": 0,
            })

        for frag in self.mind.memory.fragments(include_archived=True):
            prov = frag.provenance or {}
            url = prov.get("url")
            if not url:
                continue
            stats = bucket(registrable_domain(str(url)))
            stats["claims"] += 1
            if frag.tier == "canon_eligible" or frag.canon:
                stats["corroborated"] += 1
            if frag.contested:
                stats["contested"] += 1
        for e in entries:
            if e["event"] == "research_fetch":
                domain = e["data"].get("domain") or registrable_domain(
                    str(e["data"].get("url", "")))
                if not domain:
                    continue
                stats = bucket(str(domain))
                if e["data"].get("ok"):
                    stats["fetches_ok"] += 1
                else:
                    stats["fetches_denied"] += 1
        trusted_sources = sorted(
            by_domain.values(),
            key=lambda s: (-s["corroborated"], -s["claims"],
                           s["contested"], s["domain"]))
        loop_stats = self.mind.loops.stats()
        return {
            "top_topics": _top_topics(ingest_texts, k=10),
            "trusted_sources": trusted_sources,
            "loop_weights": dict(loop_stats["weights"]),
            "loop_learning": {
                "rewards": loop_stats["learning"]["rewards"],
                "penalties": loop_stats["learning"]["penalties"],
                "weight_changes": loop_stats["learning"]["weight_changes"],
            },
        }

    # -- relationships (built from the ledger, never invented) ---------------------

    def relationships(self) -> list[dict]:
        """Per-person records derived from ledger interactions.

        Counted interactions: `input` events from a person
        (owner/host kinds; loop/research/language inputs are
        not people), `host_query` events (handle "host"), and
        `mcp_serve_request` events (handle "mcp:<client>").
        Owner notes come from `relationship_note` events; a
        note about a handle with no interactions creates a
        record with interaction_count 0 and basis owner_note —
        grounded in the owner's ledgered statement, not
        invented by the Mynd. With no interactions and no
        notes, the list is empty.
        """
        records: dict[str, dict] = {}

        def record(handle: str) -> dict:
            return records.setdefault(handle, {
                "handle": handle, "interaction_count": 0,
                "first_seq": None, "last_seq": None,
                "first_ts": None, "last_ts": None,
                "_texts": [], "notes": [],
            })

        def touch(handle: str, seq: int, ts: str, text: str = "") -> None:
            rec = record(handle)
            rec["interaction_count"] += 1
            if rec["first_seq"] is None or seq < rec["first_seq"]:
                rec["first_seq"] = seq
                rec["first_ts"] = ts
            if rec["last_seq"] is None or seq > rec["last_seq"]:
                rec["last_seq"] = seq
                rec["last_ts"] = ts
            if text:
                rec["_texts"].append(text)

        for e in self.mind.ledger.entries():
            seq = int(e["seq"])
            ts = str(e["ts"])
            data = e["data"]
            if e["event"] == "input":
                handle = _handle_for_input_kind(str(data.get("kind", "")))
                if handle is not None:
                    touch(handle, seq, ts, str(data.get("text", "")))
            elif e["event"] == "host_query":
                touch("host", seq, ts, str(data.get("query", "")))
            elif e["event"] == "mcp_serve_request":
                client = data.get("client_name")
                if client:
                    touch(f"mcp:{client}", seq, ts)
            elif e["event"] == "relationship_note":
                handle = _normalize_handle(str(data.get("handle", "")))
                note = str(data.get("note", "")).strip()
                if handle and note:
                    record(handle)["notes"].append(
                        {"note": note, "seq": seq, "ts": ts})

        out: list[dict] = []
        for handle in sorted(records):
            rec = records[handle]
            out.append({
                "handle": handle,
                "interaction_count": rec["interaction_count"],
                "topics": _top_topics(rec.pop("_texts"), k=5),
                "first_seq": rec["first_seq"],
                "last_seq": rec["last_seq"],
                "first_ts": rec["first_ts"],
                "last_ts": rec["last_ts"],
                "notes": rec["notes"],
                "basis": ("interactions" if rec["interaction_count"]
                          else "owner_note"),
            })
        return out

    def add_relationship_note(self, handle: str, note: str) -> dict:
        """Owner note about a handle. Ledgered
        `relationship_note`; the record derives from the
        ledger, so the note is part of the record."""
        if not isinstance(handle, str) or not handle.strip():
            raise SoulError("a relationship note needs a handle")
        if not isinstance(note, str) or not note.strip():
            raise SoulError("a relationship note needs note text")
        handle = _normalize_handle(handle)
        note = note.strip()
        entry = self.mind.ledger.append("relationship_note", {
            "handle": handle, "note": note,
        })
        record = next(
            (r for r in self.relationships() if r["handle"] == handle),
            None)
        return {"handle": handle, "note": note,
                "seq": int(entry["seq"]), "record": record}

    # -- open unknowns ---------------------------------------------------------------

    def _research_goals(self, entries: list[dict]) -> list[dict]:
        """Research goals reconstructed from the ledger (mirrors
        ResearchOrgan.goals; soul reads the record directly)."""
        goals: dict[int, dict] = {}
        for e in entries:
            data = e["data"]
            if e["event"] == "research_goal":
                goals[int(e["seq"])] = {
                    "id": int(e["seq"]),
                    "topic": data.get("topic", ""),
                    "trigger": data.get("trigger", ""),
                    "status": "open",
                }
            elif e["event"] in ("research_goal_done",
                                "research_goal_failed"):
                goal = goals.get(int(data.get("goal_id", -1)))
                if goal is not None:
                    goal["status"] = (
                        "done" if e["event"] == "research_goal_done"
                        else "failed")
        return [goals[k] for k in sorted(goals)]

    def open_unknowns(self) -> dict:
        entries = self.mind.ledger.entries()
        goals = self._research_goals(entries)
        open_goals = [
            {"id": g["id"], "topic": g["topic"],
             "trigger": g["trigger"]}
            for g in goals if g["status"] == "open"
        ]
        weak: Counter = Counter()
        for e in entries:
            if e["event"] == "weak_hit":
                weak[str(e["data"].get("query", ""))] += 1
        weak_topics = [
            {"query": q, "count": n}
            for q, n in sorted(weak.items(), key=lambda kv: (-kv[1], kv[0]))
            if q
        ]
        return {"research_goals_open": open_goals,
                "weak_hit_topics": weak_topics}

    # -- self-model + whoami -------------------------------------------------------------

    def model(self) -> dict:
        """The full self-model: persisted state + live derivation."""
        origin = self.origin()
        return {
            "schema": SOUL_SCHEMA,
            "name": self._state["name"],
            "name_basis": self._state.get("name_basis", "default"),
            "avatar": avatar_for(origin["instance_id"]),
            "origin": origin,
            "commitments": self.commitments(),
            "commitments_sha256": commitments_hash(
                self._state["commitments"]),
            "preferences": self.preferences(),
            "relationships": self.relationships(),
        }

    def whoami(self) -> dict:
        """Grounded self-report: {report, text}.

        Every report field is computed from the ledger, memory,
        or instance file at call time. Definitions (also in
        docs/SOUL.md): pulses = non-loop `input` events +
        `tick` events; age = last ledger ts − first ledger ts;
        rebirths = `rebirth_complete` events; claims.promoted
        = distinct hashes in `claim_promoted` events;
        claims.contested_now = fragments currently claim-tier
        and contested; top canons = canons by survivals desc,
        hash asc, first 5.
        """
        mind = self.mind
        entries = mind.ledger.entries()
        origin = self.origin()
        head = mind.ledger.head()

        pulses = sum(
            1 for e in entries
            if e["event"] == "tick"
            or (e["event"] == "input"
                and not str(e["data"].get("kind", "")).startswith("loop:"))
        )
        first_ts = str(entries[0]["ts"]) if entries else None
        last_ts = str(entries[-1]["ts"]) if entries else None
        if first_ts and last_ts:
            age_seconds = (_parse_ts(last_ts)
                           - _parse_ts(first_ts)).total_seconds()
        else:
            age_seconds = 0.0

        canons = mind.canons()
        top_canons = sorted(
            canons, key=lambda c: (-int(c["survivals"]), c["hash"]))[:5]
        rebirths = sum(1 for e in entries
                       if e["event"] == "rebirth_complete")
        promoted_hashes = {
            str(e["data"].get("hash", ""))
            for e in entries if e["event"] == "claim_promoted"
        } - {""}
        all_fragments = mind.memory.fragments(include_archived=True)
        contested_now = sum(
            1 for f in all_fragments if f.tier == "claim" and f.contested)
        claims_now = sum(1 for f in all_fragments if f.tier == "claim")

        prefs = self.preferences()
        unknowns = self.open_unknowns()
        relationships = self.relationships()
        commitments = self.commitments()

        report = {
            "name": self._state["name"],
            "name_basis": self._state.get("name_basis", "default"),
            "instance_id": origin["instance_id"],
            "avatar": avatar_for(origin["instance_id"]),
            "origin": origin,
            "age": {
                "pulses": pulses,
                "ledger_entries": len(entries),
                "first_ts": first_ts,
                "last_ts": last_ts,
                "age_seconds": round(age_seconds, 6),
                "age_days": round(age_seconds / 86400.0, 6),
            },
            "fragments": len(mind.memory),
            "archived_fragments": len(mind.memory.archived_fragments()),
            "patterns": len(mind.memory.pattern_counts()),
            "canons": {
                "count": len(canons),
                "top": [
                    {"hash": c["hash"], "text": c["text"],
                     "survivals": int(c["survivals"])}
                    for c in top_canons
                ],
            },
            "rebirths": rebirths,
            "claims": {
                "promoted": len(promoted_hashes),
                "contested_now": contested_now,
                "claims_now": claims_now,
            },
            "sources_trusted": prefs["trusted_sources"][:5],
            "top_topics": prefs["top_topics"][:5],
            "loop_weights": prefs["loop_weights"],
            "goals": [
                {"id": g.id, "kind": g.kind, "target": g.target,
                 "priority": g.priority}
                for g in mind.soar.active_goals()
            ],
            "open_unknowns": unknowns,
            "commitments": {
                "count": len(commitments),
                "mechanical": sum(1 for c in commitments
                                  if c["mechanical"]),
                "ids": [c["id"] for c in commitments],
                "sha256": commitments_hash(commitments),
            },
            "relationships": [
                {"handle": r["handle"],
                 "interaction_count": r["interaction_count"],
                 "last_seq": r["last_seq"]}
                for r in relationships
            ],
            "ledger_head": head,
        }
        return {"report": report, "text": _render_whoami(report)}


def _render_whoami(report: dict) -> str:
    """Render the self-report text from report fields only."""
    name = report["name"]
    age = report["age"]
    origin = report["origin"]
    lines = []
    lines.append(
        f"I am {name}, instance {report['instance_id'][:12]}… "
        f"(name basis: {report['name_basis']}).")
    if origin["parent_instance_id"]:
        lines.append(
            f"I inherited canons from parent instance "
            f"{origin['parent_instance_id'][:12]}…; "
            f"my recorded lineage depth is {origin['lineage_depth']}.")
    else:
        lines.append("I am a founding instance: no parent is "
                     "recorded in my home.")
    lines.append(
        f"I have lived {age['pulses']} pulses across "
        f"{age['age_days']:.2f} days of ledger time "
        f"({age['ledger_entries']} ledger entries) and survived "
        f"{report['rebirths']} rebirths.")
    lines.append(
        f"I hold {report['fragments']} fragments "
        f"({report['archived_fragments']} archived) forming "
        f"{report['patterns']} patterns.")
    canons = report["canons"]
    if canons["count"]:
        lines.append(
            f"{canons['count']} canon(s) have proven durable "
            "enough to keep through resets:")
        for c in canons["top"]:
            lines.append(f"  - {c['text']} "
                         f"(survived {c['survivals']} rebirths)")
    else:
        lines.append("No canons yet — nothing has proven durable "
                     "enough to keep through a reset.")
    claims = report["claims"]
    lines.append(
        f"Web claims: {claims['promoted']} promoted by "
        f"corroboration or ratification, {claims['claims_now']} "
        f"still uncorroborated, {claims['contested_now']} "
        "contested and held.")
    if report["sources_trusted"]:
        sources = ", ".join(
            f"{s['domain']} ({s['corroborated']} corroborated)"
            for s in report["sources_trusted"])
        lines.append(f"Sources that have corroborated for me: {sources}.")
    if report["top_topics"]:
        topics = ", ".join(t["topic"] for t in report["top_topics"])
        lines.append(f"Topics I have been fed most: {topics}.")
    if report["goals"]:
        goals = "; ".join(
            f"{g['kind']}" + (f" → {g['target']}" if g["target"] else "")
            for g in report["goals"])
        lines.append(f"Current goals: {goals}.")
    else:
        lines.append("No active goals right now.")
    unknowns = report["open_unknowns"]
    open_goals = unknowns["research_goals_open"]
    weak = unknowns["weak_hit_topics"]
    if open_goals or weak:
        lines.append("Open unknowns I am carrying:")
        for g in open_goals:
            lines.append(f"  - research goal: {g['topic']}")
        for w in weak:
            lines.append(f"  - weakly answered: {w['query']}")
    else:
        lines.append("No open research unknowns are recorded.")
    comm = report["commitments"]
    lines.append(
        f"I hold {comm['count']} commitments "
        f"({comm['mechanical']} mechanically enforced; "
        f"register {comm['sha256'][:12]}…).")
    if report["relationships"]:
        people = ", ".join(
            f"{r['handle']} ({r['interaction_count']} interactions)"
            for r in report["relationships"])
        lines.append(f"People in my record: {people}.")
    else:
        lines.append("No interactions with anyone are recorded yet.")
    lines.append(
        f"My record stands at ledger seq {report['ledger_head']['seq']} "
        f"(head {report['ledger_head']['hash'][:12]}…); "
        "verify it any time with `mynd verify`.")
    return "\n".join(lines)
