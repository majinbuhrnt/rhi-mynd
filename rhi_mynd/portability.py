# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Portability proof (2.0): export/import a whole Mynd home.

Anti-cage requirement: the owner can take the entire mind — ledger,
savepoint(s), config, inbox/outbox, cold storage, everything in the
home — out as one zip, verify it anywhere, and import it into a
fresh home that answers identically. No account, no service, no
format only this code can read: a plain zip plus a JSON manifest
with a sha256 and size for every file.

Format (version 1):
    MANIFEST.json   format/format_version, exported_at (UTC ISO),
                    mynd_version, ledger_head {seq, hash} (or null),
                    files {relpath: {sha256, size}}, directories,
                    excluded (transient paths left out, by name)
    <home files>    stored at their home-relative paths

Excluded from export (transient, never mind state): the root
`.lock` single-writer lock, `__pycache__` directories, and
`*.tmp` / `*.temp` atomic-write leftovers. Everything else is
carried, including empty directories. Symlinks and non-regular
files refuse the export rather than being followed or silently
dropped — an export is complete or it does not happen.

Export is read-only on the home: it deliberately does NOT append a
ledger event, because appending would change the very state being
exported (and the exported ledger head would no longer be the
head at export time). For a cross-file-consistent snapshot, close
the session first; exporting a live home captures each file's
bytes faithfully (hashes are computed over the bytes written) but
files may be captured at slightly different moments.

Import is fail-closed and all-or-nothing: every manifest hash is
verified against the zip before anything is written, path
traversal / absolute / duplicate / symlink / unlisted entries are
refused — including the Windows spellings of traversal (trailing
dot/space components Win32 strips, ``name:stream`` alternate data
streams, reserved device names, case-fold duplicates that would
collide on a case-insensitive filesystem) — extraction happens
in a staging directory beside the
destination, the staged home must pass Store.verify() (ledger
chain + savepoint head), and only then is it moved into place.
Any failure leaves the destination untouched. MANIFEST.json is
export metadata and is not extracted into the imported home.

Honest limit: manifest hashes detect corruption and tampering of
files *relative to the manifest*. The manifest is not signed, so
this is integrity checking, not authenticity — anyone who can
rewrite the whole zip can recompute the hashes. The ledger's own
hash chain + head anchor (checked by Store.verify on import) is
the tamper-evidence layer for the mind's history itself.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
import tempfile
import zipfile
from datetime import datetime, timezone

from .store import Store
from .version import __version__

FORMAT_NAME = "rhi-mynd-home-export"
FORMAT_VERSION = 1
MANIFEST_NAME = "MANIFEST.json"

_CHUNK = 1024 * 256
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_DRIVE_RE = re.compile(r"^[A-Za-z]:")


class PortabilityError(Exception):
    """Plain-language export/import failure (shown to the user as-is)."""


# -- path safety ---------------------------------------------------------------

_WINDOWS_RESERVED = frozenset(
    {"CON", "PRN", "AUX", "NUL"}
    | {f"COM{i}" for i in range(1, 10)}
    | {f"LPT{i}" for i in range(1, 10)})


def _validate_relpath(name: str, *, what: str = "entry") -> str:
    """Return `name` if it is a safe home-relative POSIX path.

    Refuses absolute paths, drive prefixes, backslashes (traversal
    on Windows), NUL, and empty / "." / ".." components — plus the
    Windows spellings that resolve differently than they read:
    components with trailing dots/spaces (Win32 strips them, so
    ".. " and "..." walk up / collapse), any colon (drive prefix
    or NTFS alternate data stream, e.g. "ledger.jsonl:ads"), and
    reserved device names (CON/PRN/AUX/NUL/COM1-9/LPT1-9, with or
    without an extension). An export must import identically on
    Windows, so these are refused on every platform.
    """
    if not isinstance(name, str) or not name:
        raise PortabilityError(f"unsafe {what} path: {name!r}")
    if "\x00" in name or "\\" in name or ":" in name:
        raise PortabilityError(f"unsafe {what} path: {name!r}")
    if name.startswith("/") or _DRIVE_RE.match(name):
        raise PortabilityError(
            f"refusing absolute {what} path in export: {name!r}")
    parts = name.split("/")
    for part in parts:
        if part in ("", ".", "..") or part.rstrip(". ") != part:
            raise PortabilityError(
                f"refusing path-traversal {what} in export: {name!r}")
        stem = part.split(".", 1)[0].rstrip(". ").upper()
        if stem in _WINDOWS_RESERVED:
            raise PortabilityError(
                f"refusing Windows reserved-name {what} in export: "
                f"{name!r}")
    return name


def _check_casefold_unique(names, *, what: str,
                           file_names=()) -> None:
    """Refuse names that collide on a case-insensitive filesystem.

    Covers duplicates under case-folding ("Ledger.jsonl" vs
    "ledger.jsonl") across `names` (files + directories), and a
    file in `file_names` whose path is an ancestor of another
    entry under case-folding ("Cold" file vs "cold/x"), which
    cannot both exist on Windows/macOS default volumes."""
    seen: dict[str, str] = {}
    for name in names:
        folded = name.casefold()
        if folded in seen:
            raise PortabilityError(
                f"case-fold duplicate {what} in export: "
                f"{seen[folded]!r} and {name!r} collide on a "
                "case-insensitive filesystem")
        seen[folded] = name
    files_folded = {name.casefold(): name for name in file_names}
    for name in names:
        parts = name.split("/")
        for i in range(1, len(parts)):
            ancestor = "/".join(parts[:i]).casefold()
            if ancestor in files_folded:
                raise PortabilityError(
                    f"case-fold duplicate {what} in export: "
                    f"{files_folded[ancestor]!r} is both a file "
                    f"and a directory prefix of {name!r}")


def _is_excluded(relpath: str, name: str) -> bool:
    """Transient paths that are never mind state (see module docstring)."""
    if relpath == ".lock":
        return True
    lower = name.lower()
    return lower.endswith(".tmp") or lower.endswith(".temp")


def _ledger_head(home: str) -> dict | None:
    """{seq, hash} of the last ledger entry, or None.

    Best-effort: a missing/empty/malformed ledger yields None
    rather than blocking the export — the file bytes are still
    carried and hashed, and Store.verify() on import is the
    authority on ledger integrity.
    """
    path = os.path.join(home, "ledger.jsonl")
    if not os.path.isfile(path):
        return None
    last = None
    try:
        with open(path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    last = line
        if last is None:
            return None
        entry = json.loads(last)
        return {"seq": int(entry["seq"]), "hash": str(entry["hash"])}
    except (OSError, ValueError, KeyError, TypeError):
        return None


# -- export --------------------------------------------------------------------

def _collect_home(home: str) -> tuple[list[str], list[str], list[str]]:
    """(files, directories, excluded) as sorted home-relative paths."""
    files: list[str] = []
    directories: list[str] = []
    excluded: list[str] = []
    for dirpath, dirnames, filenames in os.walk(home):
        dirnames.sort()
        rel_dir = os.path.relpath(dirpath, home)
        keep = []
        for name in dirnames:
            rel = name if rel_dir == "." else f"{rel_dir}/{name}"
            rel = rel.replace(os.sep, "/")
            full = os.path.join(dirpath, name)
            if name == "__pycache__":
                excluded.append(rel + "/")
                continue
            if os.path.islink(full):
                raise PortabilityError(
                    f"refusing to export symlinked directory {rel!r}; "
                    "replace it with a real directory or remove it")
            directories.append(rel)
            keep.append(name)
        dirnames[:] = keep
        for name in sorted(filenames):
            rel = name if rel_dir == "." else f"{rel_dir}/{name}"
            rel = rel.replace(os.sep, "/")
            if _is_excluded(rel, name):
                excluded.append(rel)
                continue
            full = os.path.join(dirpath, name)
            if os.path.islink(full):
                raise PortabilityError(
                    f"refusing to export symlink {rel!r}; export "
                    "carries real files only, never follows links")
            if not os.path.isfile(full):
                raise PortabilityError(
                    f"refusing to export non-regular file {rel!r}")
            files.append(rel)
    return sorted(files), sorted(directories), sorted(excluded)


def export_home(home: str, out_path: str) -> dict:
    """Export the Mynd home at `home` to a zip at `out_path`.

    Returns the manifest dict (also stored as MANIFEST.json inside
    the zip). Read-only on the home — no ledger event is appended
    (see module docstring). Refuses to write the zip inside the
    home itself. The zip is written to a temp file beside
    `out_path` and atomically moved into place, so a failed export
    never leaves a partial zip or clobbers a previous one.
    """
    home_abs = os.path.realpath(os.path.expanduser(str(home)))
    if not os.path.isdir(home_abs):
        raise PortabilityError(f"Mynd home not found: {home}")
    out_abs = os.path.realpath(os.path.expanduser(str(out_path)))
    if out_abs == home_abs or out_abs.startswith(home_abs + os.sep):
        raise PortabilityError(
            "refusing to export into the home itself "
            f"({out_path} is inside {home}); pick a path outside it")
    if os.path.isdir(out_abs):
        raise PortabilityError(
            f"export destination is a directory: {out_path}")
    if os.path.exists(os.path.join(home_abs, MANIFEST_NAME)):
        raise PortabilityError(
            f"home contains a {MANIFEST_NAME} file, which would "
            "collide with the export manifest; rename it first")

    files, directories, excluded = _collect_home(home_abs)
    # Fail at export, not at import on another machine: a home
    # carrying Windows-unsafe or case-fold-colliding names cannot
    # round-trip, so name the offending path now.
    for rel in files:
        _validate_relpath(rel, what="home file")
    for rel in directories:
        _validate_relpath(rel, what="home directory")
    _check_casefold_unique(files + directories + [MANIFEST_NAME],
                           what="home entry", file_names=files)
    manifest: dict = {
        "format": FORMAT_NAME,
        "format_version": FORMAT_VERSION,
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "mynd_version": __version__,
        "ledger_head": _ledger_head(home_abs),
        "files": {},
        "directories": directories,
        "excluded": excluded,
    }

    out_dir = os.path.dirname(out_abs) or "."
    os.makedirs(out_dir, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=out_dir, suffix=".tmp",
                               prefix=".mynd-export-")
    os.close(fd)
    try:
        total = 0
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zf:
            for rel in directories:
                info = zipfile.ZipInfo(rel + "/")
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = (0o755 | stat.S_IFDIR) << 16
                zf.writestr(info, b"")
            for rel in files:
                full = os.path.join(home_abs, *rel.split("/"))
                st = os.stat(full)
                info = zipfile.ZipInfo(
                    rel,
                    date_time=datetime.fromtimestamp(
                        max(st.st_mtime, 315532800)  # zip epoch floor
                    ).timetuple()[:6])
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = (
                    (stat.S_IMODE(st.st_mode) | stat.S_IFREG) << 16)
                # Single pass: hash exactly the bytes written, so the
                # manifest can never disagree with the zip contents.
                digest = hashlib.sha256()
                size = 0
                with open(full, "rb") as src, zf.open(info, "w") as dst:
                    while True:
                        chunk = src.read(_CHUNK)
                        if not chunk:
                            break
                        digest.update(chunk)
                        size += len(chunk)
                        dst.write(chunk)
                manifest["files"][rel] = {
                    "sha256": digest.hexdigest(), "size": size}
                total += size
            manifest["file_count"] = len(files)
            manifest["total_bytes"] = total
            zf.writestr(
                MANIFEST_NAME,
                json.dumps(manifest, indent=2, sort_keys=True) + "\n")
        os.replace(tmp, out_abs)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    return manifest


# -- verify --------------------------------------------------------------------

def _read_manifest(zf: zipfile.ZipFile) -> dict:
    names = zf.namelist()
    if names.count(MANIFEST_NAME) != 1:
        raise PortabilityError(
            f"export zip must contain exactly one {MANIFEST_NAME} "
            f"(found {names.count(MANIFEST_NAME)})")
    try:
        manifest = json.loads(zf.read(MANIFEST_NAME).decode("utf-8"))
    except (ValueError, UnicodeDecodeError, zipfile.BadZipFile) as exc:
        raise PortabilityError(f"unreadable {MANIFEST_NAME}: {exc}")
    if not isinstance(manifest, dict):
        raise PortabilityError(f"{MANIFEST_NAME} is not a JSON object")
    if manifest.get("format") != FORMAT_NAME:
        raise PortabilityError(
            f"not a Mynd home export (format={manifest.get('format')!r})")
    if manifest.get("format_version") != FORMAT_VERSION:
        raise PortabilityError(
            "unsupported export format_version "
            f"{manifest.get('format_version')!r} "
            f"(this Mynd reads version {FORMAT_VERSION})")
    files = manifest.get("files")
    if not isinstance(files, dict):
        raise PortabilityError(f"{MANIFEST_NAME} has no files map")
    for rel, meta in files.items():
        _validate_relpath(rel, what="manifest file")
        if rel == MANIFEST_NAME:
            raise PortabilityError(
                f"{MANIFEST_NAME} must not list itself as a home file")
        if not isinstance(meta, dict) \
                or not _SHA256_RE.match(str(meta.get("sha256", ""))) \
                or not isinstance(meta.get("size"), int) \
                or isinstance(meta.get("size"), bool) \
                or meta["size"] < 0:
            raise PortabilityError(
                f"manifest entry for {rel!r} lacks a valid sha256/size")
    directories = manifest.get("directories", [])
    if not isinstance(directories, list):
        raise PortabilityError(f"{MANIFEST_NAME} directories is not a list")
    for rel in directories:
        _validate_relpath(rel, what="manifest directory")
    _check_casefold_unique(
        list(files) + list(directories) + [MANIFEST_NAME],
        what="manifest entry", file_names=list(files))
    head = manifest.get("ledger_head")
    if head is not None and not (
            isinstance(head, dict)
            and isinstance(head.get("seq"), int)
            and not isinstance(head.get("seq"), bool)
            and _SHA256_RE.match(str(head.get("hash", "")))):
        raise PortabilityError("manifest ledger_head is malformed")
    return manifest


def _check_entries(zf: zipfile.ZipFile, manifest: dict) -> None:
    """Zip entries must be exactly the manifest's files + directories."""
    seen: set[str] = set()
    entry_names: list[str] = []
    entry_files: list[str] = []
    manifest_files = set(manifest["files"])
    manifest_dirs = set(manifest.get("directories", []))
    for info in zf.infolist():
        name = info.filename
        if name in seen:
            raise PortabilityError(f"duplicate entry in export zip: {name!r}")
        seen.add(name)
        entry_names.append(name[:-1] if name.endswith("/") else name)
        if name == MANIFEST_NAME:
            continue
        mode = info.external_attr >> 16
        if stat.S_ISLNK(mode):
            raise PortabilityError(
                f"refusing symlink entry in export zip: {name!r}")
        if name.endswith("/"):
            rel = _validate_relpath(name[:-1], what="directory entry")
            if rel not in manifest_dirs:
                raise PortabilityError(
                    f"unlisted directory entry in export zip: {name!r}")
        else:
            _validate_relpath(name, what="file entry")
            entry_files.append(name)
            if name not in manifest_files:
                raise PortabilityError(
                    f"unlisted file entry in export zip: {name!r} "
                    "(not in MANIFEST.json; refusing the whole export)")
    _check_casefold_unique(entry_names, what="zip entry",
                           file_names=entry_files)
    missing = manifest_files - seen
    if missing:
        raise PortabilityError(
            "export zip is missing manifest files: "
            + ", ".join(sorted(missing)))


def _hash_zip_entry(zf: zipfile.ZipFile, name: str) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    try:
        with zf.open(name, "r") as fh:
            while True:
                chunk = fh.read(_CHUNK)
                if not chunk:
                    break
                digest.update(chunk)
                size += len(chunk)
    except (zipfile.BadZipFile, RuntimeError, OSError) as exc:
        raise PortabilityError(f"unreadable entry {name!r} in export: {exc}")
    return digest.hexdigest(), size


def _check_ledger_head(zf: zipfile.ZipFile, manifest: dict) -> None:
    """Manifest ledger_head must agree with the exported ledger tail."""
    head = manifest.get("ledger_head")
    if "ledger.jsonl" not in manifest["files"]:
        if head is not None:
            raise PortabilityError(
                "manifest claims a ledger head but the export "
                "contains no ledger.jsonl")
        return
    last = None
    try:
        with zf.open("ledger.jsonl", "r") as fh:
            for raw in fh:
                line = raw.decode("utf-8").strip()
                if line:
                    last = line
    except (UnicodeDecodeError, zipfile.BadZipFile, OSError):
        return  # malformed ledger: Store.verify() judges it on import
    if last is None:
        if head is not None:
            raise PortabilityError(
                "manifest claims a ledger head but ledger.jsonl is empty")
        return
    try:
        entry = json.loads(last)
        actual = {"seq": int(entry["seq"]), "hash": str(entry["hash"])}
    except (ValueError, KeyError, TypeError):
        return  # as above; hashes already pin the bytes
    if head != actual:
        raise PortabilityError(
            f"manifest ledger_head {head} disagrees with exported "
            f"ledger tail {actual}")


def verify_export(zip_path: str) -> dict:
    """Verify an export zip's manifest and every file hash.

    Writes nothing. Raises PortabilityError on any problem:
    unreadable zip, missing/foreign manifest, unsupported format
    version, traversal/absolute/duplicate/symlink/unlisted/missing
    entries, or a sha256/size mismatch. Returns a report dict
    with the manifest and verification counts.
    """
    path = os.path.expanduser(str(zip_path))
    if not os.path.isfile(path):
        raise PortabilityError(f"export zip not found: {zip_path}")
    try:
        zf = zipfile.ZipFile(path, "r")
    except (zipfile.BadZipFile, OSError) as exc:
        raise PortabilityError(f"unreadable export zip {zip_path}: {exc}")
    with zf:
        manifest = _read_manifest(zf)
        _check_entries(zf, manifest)
        total = 0
        for rel, meta in sorted(manifest["files"].items()):
            sha256, size = _hash_zip_entry(zf, rel)
            if size != meta["size"] or sha256 != meta["sha256"]:
                raise PortabilityError(
                    f"hash mismatch for {rel!r}: manifest says "
                    f"sha256={meta['sha256']} size={meta['size']}, "
                    f"zip contains sha256={sha256} size={size}; "
                    "refusing the whole export")
            total += size
        _check_ledger_head(zf, manifest)
    return {
        "ok": True,
        "zip_path": path,
        "manifest": manifest,
        "format_version": manifest["format_version"],
        "mynd_version": manifest.get("mynd_version"),
        "exported_at": manifest.get("exported_at"),
        "ledger_head": manifest.get("ledger_head"),
        "files_verified": len(manifest["files"]),
        "total_bytes": total,
    }


# -- import --------------------------------------------------------------------

def _live_lock_pid(home: str) -> int | None:
    """Pid of a live process holding home/.lock, else None."""
    lock = os.path.join(home, ".lock")
    try:
        with open(lock, "r", encoding="utf-8") as fh:
            pid = int(fh.read().strip())
    except (OSError, ValueError):
        return None
    if pid == os.getpid():
        return None
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return None
    except PermissionError:
        return pid
    except OSError:
        return None
    return pid


def _extract_to_staging(zip_path: str, manifest: dict, staging: str) -> None:
    """Extract manifest files into `staging`, re-hashing written bytes."""
    with zipfile.ZipFile(zip_path, "r") as zf:
        infos = {info.filename: info for info in zf.infolist()}
        for rel in manifest.get("directories", []):
            os.makedirs(os.path.join(staging, *rel.split("/")),
                        exist_ok=True)
        for rel, meta in sorted(manifest["files"].items()):
            dest = os.path.join(staging, *rel.split("/"))
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            digest = hashlib.sha256()
            size = 0
            with zf.open(rel, "r") as src, open(dest, "wb") as out:
                while True:
                    chunk = src.read(_CHUNK)
                    if not chunk:
                        break
                    digest.update(chunk)
                    size += len(chunk)
                    out.write(chunk)
            if size != meta["size"] or digest.hexdigest() != meta["sha256"]:
                raise PortabilityError(
                    f"hash mismatch while extracting {rel!r}; "
                    "nothing was imported")
            mode = infos[rel].external_attr >> 16
            if mode:
                os.chmod(dest, stat.S_IMODE(mode) & 0o777)


def import_home(zip_path: str, dest_home: str,
                force: bool = False) -> dict:
    """Import an export zip into `dest_home`. Returns a report dict.

    All manifest hashes are verified before anything is written.
    Refuses a non-empty destination unless `force=True`, in which
    case the destination's contents are replaced wholesale (the old
    home is moved aside and deleted only after the new one is in
    place). Refuses to replace a home a live Mynd process holds,
    even with force. Extraction is staged beside the destination
    and must pass Store.verify() before the move, so any failure —
    tampered zip, traversal entry, broken ledger — writes nothing
    to the destination.
    """
    # 1. Verify everything before writing anything.
    report = verify_export(zip_path)
    manifest = report["manifest"]
    zip_abs = os.path.realpath(os.path.expanduser(str(zip_path)))
    dest_abs = os.path.realpath(os.path.expanduser(str(dest_home)))
    if dest_abs == os.path.sep:
        raise PortabilityError("refusing to import over the filesystem root")
    if zip_abs == dest_abs or zip_abs.startswith(dest_abs + os.sep):
        raise PortabilityError(
            "export zip is inside the destination home; "
            "move the zip elsewhere first")
    if os.path.exists(dest_abs) and not os.path.isdir(dest_abs):
        raise PortabilityError(
            f"destination exists and is not a directory: {dest_home}")
    dest_nonempty = os.path.isdir(dest_abs) and bool(os.listdir(dest_abs))
    if dest_nonempty and not force:
        raise PortabilityError(
            f"destination home {dest_home} is not empty; refusing "
            "to overwrite it (pass force=True / --force to replace "
            "its contents wholesale)")
    live_pid = _live_lock_pid(dest_abs) if dest_nonempty else None
    if live_pid is not None:
        raise PortabilityError(
            f"a live RHI Mynd process (pid {live_pid}) is using "
            f"{dest_home}; stop it before importing over that home")

    # 2. Stage beside the destination (same filesystem: atomic rename).
    parent = os.path.dirname(dest_abs) or "."
    os.makedirs(parent, exist_ok=True)
    staging = tempfile.mkdtemp(dir=parent, prefix=".mynd-import-")
    backup = None
    try:
        _extract_to_staging(zip_abs, manifest, staging)
        staged_verify = Store(staging).verify()
        if not staged_verify.get("ok"):
            raise PortabilityError(
                "imported home failed verification (ledger/savepoint): "
                f"{staged_verify}; nothing was imported")
        # 3. Move into place.
        if dest_nonempty:
            backup = tempfile.mkdtemp(dir=parent,
                                      prefix=".mynd-replaced-")
            os.rmdir(backup)
            os.rename(dest_abs, backup)
            try:
                os.rename(staging, dest_abs)
            except BaseException:
                os.rename(backup, dest_abs)  # restore the old home
                backup = None
                raise
            staging = None
            try:
                shutil.rmtree(backup)
                backup = None
            except OSError:
                pass  # surfaced as replaced_home_left_at below
        else:
            if os.path.isdir(dest_abs):
                os.rmdir(dest_abs)
            os.rename(staging, dest_abs)
            staging = None
    finally:
        if staging is not None and os.path.isdir(staging):
            shutil.rmtree(staging, ignore_errors=True)
        # `backup` is only non-None here if deleting the replaced
        # home failed after a successful import; leave it on disk
        # rather than risk the new home, and surface it below.

    verify = Store(dest_abs).verify()
    result = {
        "ok": bool(verify.get("ok")),
        "zip_path": zip_abs,
        "dest_home": dest_abs,
        "forced": bool(force and dest_nonempty),
        "files_imported": len(manifest["files"]),
        "total_bytes": report["total_bytes"],
        "format_version": manifest["format_version"],
        "mynd_version": manifest.get("mynd_version"),
        "exported_at": manifest.get("exported_at"),
        "ledger_head": manifest.get("ledger_head"),
        "manifest": manifest,
        "verify": verify,
    }
    if backup is not None:
        result["replaced_home_left_at"] = backup
    return result
