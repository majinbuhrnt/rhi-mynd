# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Multi-instance lineage: identity, inheritance, capped spawning.

Every brain home is an instance with a durable identity:

    <home>/instance.json
        {instance_id: uuid4 hex (created once, on first open),
         created_at, parent: null | {instance_id, imported_at,
         canon_hashes: [...]}}
    <home>/lineage_children.json
        {schema, children: [{instance_id, home_name, spawned_at}]}

Inheritance travels as a lineage bundle (schema rhi-mynd/lineage@1):
the parent's canons (hash, text, survivals), its ledger head, and a
non-secret config summary, sealed by bundle_hash (SHA-256 over the
canonical bundle body). Import verifies the seal — a tampered bundle
is refused and the refusal ledgered — then ingests each canon through
the normal pulse machinery as kind='lineage' so patterns and OCT-1
see the inherited material exactly like any other input, marks it
canon (inherited governance, provenance in the 'lineage_import'
ledger event), and records the parent in instance.json. A home that
already has a parent refuses a second import unless forced.

Spawning is capped: config swarm_cap (default 1) is the maximum
number of children this instance may spawn. `spawn` creates the child
home, exports the parent's bundle into it, imports it there (parent
set, canons inherited), records the child in lineage_children.json,
and ledgers 'lineage_spawn' {child_instance_id, child_home_name} —
basename only, never a full path. At cap, spawning is refused and
ledgered 'lineage_spawn_denied'.

Identity creation is the one place randomness enters (uuid4, per
spec); it is not a decision input. All lineage decisions (verify,
cap, parent checks) are deterministic given the files and ledger.
Nothing here deletes anything; refusals are ledgered, not silent.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import uuid
from datetime import datetime, timezone

from .memory import content_hash

INSTANCE_FILE = "instance.json"
CHILDREN_FILE = "lineage_children.json"
BUNDLE_SCHEMA = "rhi-mynd/lineage@1"
DEFAULT_SWARM_CAP = 1
# Config keys safe to summarize in a bundle (no paths, no secrets).
CONFIG_SUMMARY_KEYS = (
    "threshold", "pattern_mode", "require_drag", "emissions_per_pulse",
    "idle_interval_s", "consolidate_strength_floor", "swarm_cap",
)


class LineageError(Exception):
    """Plain-language lineage refusal (shown to the user as-is)."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _atomic_write(path: str, text: str) -> None:
    directory = os.path.dirname(path) or "."
    fd, tmp = tempfile.mkstemp(dir=directory, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


# -- instance identity ---------------------------------------------------------


def read_instance(home: str) -> dict | None:
    path = os.path.join(home, INSTANCE_FILE)
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (json.JSONDecodeError, OSError) as exc:
        raise LineageError(f"instance.json in {home} is unreadable ({exc!r}); refusing to overwrite identity.")
    if not isinstance(data, dict) or not data.get("instance_id"):
        raise LineageError(f"instance.json in {home} has no instance_id; refusing to overwrite identity.")
    return data


def write_instance(home: str, instance: dict) -> None:
    os.makedirs(home, exist_ok=True)
    _atomic_write(
        os.path.join(home, INSTANCE_FILE),
        json.dumps(instance, indent=2, sort_keys=True),
    )


def ensure_instance(home: str, ledger=None) -> dict:
    """Return this home's identity, creating it on first open.

    Creation is ledgered ('instance_created') exactly once; later
    opens return the stored identity unchanged (stable id)."""
    existing = read_instance(home)
    if existing is not None:
        return existing
    instance = {
        "instance_id": uuid.uuid4().hex,
        "created_at": _utc_now(),
        "parent": None,
    }
    write_instance(home, instance)
    if ledger is not None:
        ledger.append("instance_created", {"instance_id": instance["instance_id"]})
    return instance


# -- children registry -----------------------------------------------------------


def read_children(home: str) -> list[dict]:
    path = os.path.join(home, CHILDREN_FILE)
    if not os.path.exists(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        children = data.get("children", [])
        return list(children) if isinstance(children, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def _record_child(home: str, child_instance_id: str, child_home: str) -> None:
    children = read_children(home)
    children.append({
        "instance_id": child_instance_id,
        "home_name": os.path.basename(os.path.abspath(child_home)),
        "spawned_at": _utc_now(),
    })
    _atomic_write(
        os.path.join(home, CHILDREN_FILE),
        json.dumps(
            {"schema": "rhi-mynd/lineage-children@1", "children": children},
            indent=2, sort_keys=True,
        ),
    )


def lineage_info(home: str, config: dict | None = None, ledger=None) -> dict:
    instance = ensure_instance(home, ledger)
    children = read_children(home)
    return {
        "instance_id": instance["instance_id"],
        "created_at": instance.get("created_at"),
        "parent": instance.get("parent"),
        "children": children,
        "children_count": len(children),
        "swarm_cap": int((config or {}).get("swarm_cap", DEFAULT_SWARM_CAP)),
    }


# -- bundles -----------------------------------------------------------------------


def _bundle_hash(bundle: dict) -> str:
    body = {k: v for k, v in bundle.items() if k != "bundle_hash"}
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def build_bundle(mind, home: str, config: dict | None = None, ledger=None) -> dict:
    instance = ensure_instance(home, ledger if ledger is not None else mind.ledger)
    cfg = config or {}
    bundle = {
        "schema": BUNDLE_SCHEMA,
        "instance_id": instance["instance_id"],
        "exported_at": _utc_now(),
        "ledger_head": mind.ledger.head(),
        "config_summary": {k: cfg[k] for k in CONFIG_SUMMARY_KEYS if k in cfg},
        "canons": sorted(mind.canons(), key=lambda c: c["hash"]),
    }
    bundle["bundle_hash"] = _bundle_hash(bundle)
    return bundle


def export_bundle(mind, home: str, path: str, config: dict | None = None) -> dict:
    """Write a sealed lineage bundle for this instance. Returns it."""
    bundle = build_bundle(mind, home, config)
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    _atomic_write(path, json.dumps(bundle, indent=2, sort_keys=True))
    mind.ledger.append("lineage_export", {
        "bundle_hash": bundle["bundle_hash"],
        "canon_count": len(bundle["canons"]),
        "ledger_head": bundle["ledger_head"],
    })
    return bundle


def _load_bundle(path: str) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            bundle = json.load(fh)
    except (json.JSONDecodeError, OSError) as exc:
        raise LineageError(f"lineage bundle is unreadable: {exc!r}")
    if not isinstance(bundle, dict) or bundle.get("schema") != BUNDLE_SCHEMA:
        raise LineageError(f"not a {BUNDLE_SCHEMA} bundle")
    claimed = bundle.get("bundle_hash")
    if not claimed or claimed != _bundle_hash(bundle):
        raise LineageError("bundle_hash mismatch (tampered or corrupt bundle)")
    if not bundle.get("instance_id"):
        raise LineageError("bundle has no instance_id")
    for canon in bundle.get("canons", []):
        if content_hash(canon.get("text", "")) != canon.get("hash"):
            raise LineageError("bundle canon hash does not match its text")
    return bundle


def import_bundle(mind, home: str, path: str, force: bool = False) -> dict:
    """Import a parent's canons into this home. Refusals are ledgered
    ('lineage_import_rejected') and raised as LineageError."""
    instance = ensure_instance(home, mind.ledger)
    try:
        bundle = _load_bundle(path)
    except LineageError as exc:
        mind.ledger.append("lineage_import_rejected", {"reason": str(exc)})
        raise
    parent_id = bundle["instance_id"]
    if parent_id == instance["instance_id"]:
        reason = "an instance cannot be its own parent"
        mind.ledger.append("lineage_import_rejected", {
            "reason": reason, "bundle_hash": bundle["bundle_hash"],
        })
        raise LineageError(f"Lineage import refused: {reason}.")
    if instance.get("parent") is not None and not force:
        reason = "this home already has a parent; use --force to replace it"
        mind.ledger.append("lineage_import_rejected", {
            "reason": reason,
            "parent_instance_id": parent_id,
            "bundle_hash": bundle["bundle_hash"],
        })
        raise LineageError(f"Lineage import refused: {reason}.")

    canon_hashes = sorted(c["hash"] for c in bundle.get("canons", []))
    mind.ledger.append("lineage_import", {
        "parent_instance_id": parent_id,
        "canon_hashes": canon_hashes,
        "bundle_hash": bundle["bundle_hash"],
        "forced": bool(force),
    })
    # Inherit through the normal pulse machinery (patterns/OCT see the
    # material), then mark canon: inherited governance, provenance in
    # the lineage_import event above.
    survivals = {c["hash"]: int(c.get("survivals", 0)) for c in bundle.get("canons", [])}
    for canon in sorted(bundle.get("canons", []), key=lambda c: c["hash"]):
        mind.ingest(canon["text"], kind="lineage")
        frag = mind.memory.get(canon["hash"])
        if frag is not None:
            frag.canon = True
            frag.rebirths_survived = max(frag.rebirths_survived, survivals[canon["hash"]])
    if canon_hashes:
        state = mind.oct.update(mind.memory)
        mind.ledger.append("oct_update", state.to_json())

    instance["parent"] = {
        "instance_id": parent_id,
        "imported_at": _utc_now(),
        "canon_hashes": canon_hashes,
    }
    write_instance(home, instance)
    return {
        "parent_instance_id": parent_id,
        "imported_canons": canon_hashes,
        "bundle_hash": bundle["bundle_hash"],
    }


# -- spawning ------------------------------------------------------------------------


def spawn_child(parent_mind, parent_home: str, child_home: str,
                config: dict | None = None) -> dict:
    """Create a child instance inheriting this instance's canons.

    Refuses (ledgered 'lineage_spawn_denied') at the swarm cap or when
    the child home is already an instance."""
    from .store import Store

    cfg = config or {}
    swarm_cap = int(cfg.get("swarm_cap", DEFAULT_SWARM_CAP))
    child_home_name = os.path.basename(os.path.abspath(child_home))
    children = read_children(parent_home)
    if len(children) >= swarm_cap:
        parent_mind.ledger.append("lineage_spawn_denied", {
            "child_home_name": child_home_name,
            "reason": "swarm_cap reached",
            "swarm_cap": swarm_cap,
            "children": len(children),
        })
        raise LineageError(
            f"Spawn refused: this instance already has {len(children)} "
            f"child(ren), at its swarm_cap of {swarm_cap}."
        )
    if os.path.exists(os.path.join(child_home, INSTANCE_FILE)) or os.path.exists(
        os.path.join(child_home, "ledger.jsonl")
    ):
        parent_mind.ledger.append("lineage_spawn_denied", {
            "child_home_name": child_home_name,
            "reason": "child home already exists",
            "swarm_cap": swarm_cap,
            "children": len(children),
        })
        raise LineageError(f"Spawn refused: {child_home} is already a Mynd home.")

    parent_instance = ensure_instance(parent_home, parent_mind.ledger)
    child_store = Store(child_home)
    child_mind = child_store.open()
    try:
        child_instance = ensure_instance(child_home, child_mind.ledger)
        bundle_path = os.path.join(child_home, "lineage_bundle.json")
        export_bundle(parent_mind, parent_home, bundle_path, cfg)
        result = import_bundle(child_mind, child_home, bundle_path)
        child_store.save(child_mind)
    finally:
        child_store.release_lock()

    _record_child(parent_home, child_instance["instance_id"], child_home)
    parent_mind.ledger.append("lineage_spawn", {
        "child_instance_id": child_instance["instance_id"],
        "child_home_name": child_home_name,
    })
    return {
        "child_instance_id": child_instance["instance_id"],
        "child_home": child_home,
        "parent_instance_id": parent_instance["instance_id"],
        "canons_inherited": len(result["imported_canons"]),
    }
