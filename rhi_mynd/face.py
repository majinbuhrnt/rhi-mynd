# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""The face — RHI Mynd's local web app (v1.0.0, spec section 3).

A stdlib-only HTTP server over a MyndSession: identity header,
chat with grounded answers, and live panels (status, goals,
catalog, canons, evidence register). Owners can also shape
their Mynd from the face: edit the soul (name, commitments,
relationship notes) and steer memory (teach, ratify, reject)
— every edit goes through the session's ledgered paths, and
history stays append-only (reject archives, never deletes).
No external assets; the page works fully offline.

Posture (same rules as the rest of Mynd):

- Loopback by default. The server binds 127.0.0.1 unless the
  owner explicitly asks for LAN (`--lan`), which binds 0.0.0.0.
  A token is always generated. Every request must carry an
  allowlisted `Host` (127.0.0.1/localhost on the bound port,
  plus local interface names in LAN mode) — DNS-rebinding
  hosts are refused. Mutating (POST) routes require the token
  on loopback too, sent as the `X-Mynd-Token` header or the
  `mynd_token` cookie (the page receives the token at render
  and sends the header; a LAN page load may present
  `?token=` once to exchange it for the cookie — query tokens
  never authorize API calls). POSTs also require a same-origin
  or absent `Origin` and `Content-Type: application/json`.
  Read-only GET APIs are readable from loopback after the
  Host check; non-loopback reads need the token/cookie. The
  token is printed once at startup and never ledgered. Refused
  requests (401/403/415, unknown routes, malformed bodies) are
  ledgered as `face_denied` — route (path only, never the query
  string), status, and reason class, no token or secret
  material — before the error status is returned, so a refused
  convening attempt at the network edge leaves the same record
  as an allowed act (v1.6.0 custody fix; Chaum convening
  scoring 2026-12-08 found 0/9 denials ledgered in v1.5.4).
  Denial ledgering is rate-capped (full-audit fix): refusals
  are unauthenticated, so beyond a per-key/global cap per
  minute they are counted and ledgered as one
  `face_denied_summary` with suppressed counts instead of one
  append per refusal — custody preserved, growth bounded.
- JSON-only APIs, request-size caps, no shell, no eval. Every
  action goes through MyndSession, so the Lattice gate and the
  ledger apply exactly as they do for the CLI/API: chat
  questions ledger as `host_query`, research goals ledger as
  research goals, catalog mutations ledger through the catalog.
- Grounded chat. Answers are composed extractively from
  retrieved fragments, each with a citation (source, trust
  tier, corroboration). On a gap or weak hit the catalog is
  consulted when present and enabled; when nothing grounds an
  answer, the face abstains honestly and queues a research
  goal through the existing learn path. It never fabricates.
  The language organ, when the owner has enabled it, may voice
  the answer — the citations ride along either way.
- Catalog and soul are feature-detected. The face works
  without them (catalog panel reports unavailable; whoami is
  composed from ledger/instance records) and integrates when
  present via the session methods `ask_catalog`,
  `catalog_status`/`catalog_sources`, `catalog_add`,
  `catalog_remove`, `catalog_set_enabled`, `whoami`, `soul`.

The server is single-session and serializes API calls behind
one lock: a Mynd home has exactly one writer, and the face
respects that instead of racing it.
"""

from __future__ import annotations

import hashlib
import ipaddress
import json
import os
import secrets
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import actr
from .memory import content_hash, tokenize
from .research import registrable_domain, research_config_from
from .version import __version__

DEFAULT_PORT = 8765
LOOPBACK_HOST = "127.0.0.1"
LAN_HOST = "0.0.0.0"
MAX_BODY_BYTES = 64 * 1024
MAX_QUESTION_CHARS = 4000
MAX_TEACH_CHARS = 20000
MEMORY_LIST_LIMIT = 100
MEMORY_PREVIEW_CHARS = 280
TOKEN_HEADER = "X-Mynd-Token"
TOKEN_COOKIE = "mynd_token"

# Denial-ledger rate cap (full-audit fix): refusals are
# unauthenticated input, so one ledger append per refusal let a
# flood grow the ledger without bound. Custody is preserved but
# bounded: the first DENIAL_LEDGER_PER_KEY_CAP refusals per
# (method, route, status, reason) and the first
# DENIAL_LEDGER_GLOBAL_CAP refusals overall in each
# DENIAL_LEDGER_WINDOW_S window are ledgered individually (every
# refusal shape still appears at low rate); the rest are counted
# and ledgered as one face_denied_summary entry with the
# suppressed count per key when the window rolls or the face
# stops. Suppressed-key tracking itself is capped
# (DENIAL_LEDGER_MAX_KEYS, overflow folded into one bucket) and
# routes are truncated, so attacker-chosen paths cannot grow
# memory or entry size either.
DENIAL_LEDGER_WINDOW_S = 60.0
DENIAL_LEDGER_PER_KEY_CAP = 5
DENIAL_LEDGER_GLOBAL_CAP = 20
DENIAL_LEDGER_MAX_KEYS = 64
DENIAL_ROUTE_MAX_CHARS = 200

TRUST_TIERS = ("reference", "scholarly", "primary_data", "news", "community")
PUBLISHER_TYPES = ("state", "corporate", "independent", "academic",
                   "community", "primary")

# B's chosen project avatar: the chain brain (256px render of
# assets/avatar.png), embedded so the face serves it offline
# and from an installed wheel with no package-data plumbing.
AVATAR_PNG_B64 = (
    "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"
    "P//owze7el594+3X3nzzw/feTSSTA31bt+zedb3n9p/+1V9duf7Qi48/vrql6f/8ta//zSuvf/fn"
    "rz9+995cJhNRurwoWVdZ8exD9z+8b+/PD37wtz/62dDAKGmlCphBY0sQAaTih9m297kgjc2KvGzI"
    "UzmsYbExg7ClBYOTRMAci2jfbtBGvGHnCoKLQ/O1zHYYFIff79xW/saZKdC4UkIdSnPxqYPvBXcr"
    "8u0K8TDUdxCsLtLKXHgxdOEsF/7EphptkGPtR/5OC27HeRE7JzLUBQSWGfqGOeCgrrb611947gtP"
    "PFYUj3WPjB06ceL0rRs6WdRa3zg0vTDY3feNzz5WWVl58OSZn7777pHTZ0ory5pXtfWMjdw6dioC"
    "dN9DDz735NMP3nOPUnSjq/vClaufnDg2MDQY8SJFnuch1xQXjfX0nrzdOTk+FmQziIhKeYmEn/MT"
    "kWgiFo1FoiaXCzJpJbl9CdDZEID2dGACZpPN5QwbBjaBdAoDc4CEinQ2mxMfrRVqQjY+GyYGjcio"
    "TBCA7ydisZjnJaIeGqNiCdIRCIK5iYlLk5Nd1661rV69ZtNGlSxeDubffe/Dd999v7mxYe+uXbu2"
    "bm1tbPitr39t966dP3zl5WMnT56/cnkugmtWr1n2/R+989a1rs4XHn9y58ZNT99z9/ffePvPf/Dj"
    "5qrqxYWFpdRSW13d4/fcs2l1+zc+98Sq1pb/9Jffvn6jW6pgnHGyRAyGJo3BzYCzuKiQnLGf+nRM"
    "mn+LjAcv4EtC2y+yyezyZcSOTUIkICYwkg4PpcRSlpy/gMMagGgHY63UDCd5YKOAUNaFg3ciaM9f"
    "QHv2kB2pIBpjpN1GKpAxlP5QhUJHKapmARO4rCGgdA2JX0GyA9Ssakl/OoIK/ZLkpurqa377Ky8+"
    "+8hDJgje++TIj9986/bIwHIug8wz++9byPotFVWDI6OfnD793rEjM4uLG+/YxY01w9lUdOPqauay"
    "uaXa1paB6en/+eMf9fb0jo2NIXBtXe22TRunp+bOnzs/Nj46OzmZXlgkQuV5KlGESEBI0VjGz8Wi"
    "0XjEi3kRNoaBtfI8zyPtKVLAjGAIyQ8C2TulNADa7nrbf2nQo1yQA+BsNmvYKARg9hSR0aQigcJc"
    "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"
    "7nbVby5CXqFX4PCOjHpceUCGe0lSkVVxsqKulnv7s7nc9MxMbV3d6XMXfWMaGuqTZSUz87NTw2No"
    "WCERKsMMxcnt9+793c88tK6l8e9+9uov3n7HsJkZHZ+bnI7EE9rzkHBxfPz8yy9vv2Pv//j7f5ie"
    "nf/iU088cucdtXV1333ltVd//npmZhaVAmOAOVlaElvV0vjwfZjJXj91fvjl13dv3LBr25bWxrqG"
    "uurm+up9uzbPLae7B0eu3u75+NKliaXl2cC/vTCdvXA6MLymsaWjprZj/dqurt43P/7I1wix+OzC"
    "EmglpzkhEChA9BZS6fmF5UR52VtHPqlpanz84Yc27N4xGfMiFeUvXb7YPT4xOT9fVFf/7ukzzbHE"
    "pjWrO1qaa0qTspRLudzg+NTV292nLl+8PTpWumlD/ar2kVPn21a1X796VakIKRUYoxOxhz7z0O9+"
    "6dm7tm7OBfz2sZN/9u3vJFtbp6/f7L9wMRqLAxsgzC0tjHV3r96999j5S9l09o//ybd2b944NTXx"
    "2hsH57r7NSome9RRWVVlSUV5Zml5fGRkcHi4pDhpArO4uOQxe1GdrKmaX1iUUbGu6J2dCsj0Epsr"
    "kSBBlMRxLZYLcai/MIawYurSBfkw1P0C2HEoZJus3HE8wOE3SMSt7c8RRRjd3bjRoqE9FnTuwBmA"
    "i+zl70aO+mIZMy1ny9kHybNEVq3ySV80AGikYLZA+JFB2D0ACJi9ZJGORFLLy9lsNhaJeKQGhob2"
    "791z/4H7MBG91T9w7sjJvhu3CNEYhHi8Y/vG33/qic3tbcfOnz189JOAg3R6eWJo2NNeJBZDrQE4"
    "plTfxSslsUTrmo7v/vgn1291fv3F5yrKK1586JGW6pqf/OyVrpudighIFZeVVlaWlySLMonEbCxy"
    "7MTJNw592FBdvbatbW17W0d7e0d7a31N9YbVbZs62mcXl++anb00OtQ7N3tPWeXGpsah5uZrc7Mn"
    "hoYPHfv45kDv7j17r1/rDBC0UmzPd0BjkImA6MaNzh17d508fepnRz427U2rKmp+f+899eUlowvz"
    "ZmZhw6rVexqb6krLShMJBphbWjh941Zv/1BP32BnX19nT/fQ2FAq8KvWdNx//921pSVBafF0VfVt"
    "HSUdyQW5qpqKLz3/3JYd23R56YW+wTfffPfNg+/XtbTg/OLxN95QREorRA+VBob03Pzy7GxdU8uV"
    "Gzd+8d77X/rcM996+nNL6dR7bx1aHBpTjAxcUVu5acvm9evWlSYS169eeeOdd1KZdE1lZSaXy2bS"
    "QUQlSkvnAZHQoneUvbVWu8CCGzYB2lBX+Bfj8LqLEgqMKFhrKyyaQJmQUw3JVgYICg5Bs8dxcdit"
    "D/ZUCe1yrhJtOKgisbScACk6RC7BZ7vlxSdYqlvq8WzGsqDV08YFUkmct+3uiWxqA11vmETrblAS"
    "QsBoEFAp0npxeTkb5Kqqyi9cu9Le0rx79w4Mgtqi4vl48caOjrH+gfRyiiLe2i3rfvvpp/dt3nSt"
    "u/M7P/7RxMx0amHh+rkLEJhIPKGjMSkhMcge+VdOnU0tpVatW/fJlcu3J0fv277jt198cf+Wdfu2"
    "bf6L//V3Hx0+kk2llhbnqzPZxPWewbHhyPREfVPNYlnx8NRU7+nTB48e8YyprqhqbW5avaq9va2t"
    "pblhTWvL3s2bV01MbKqqKY7HKuONk/PLf3nuw6vdNzdu2jA4vzA4NhmJeUbaemTOJRIyI6qZhfnO"
    "7u5NW7den5/8yeUzv71u94a7VmmCqqJYVGuTiOrl7IXbnbf6eju7env6uocHBmem531AinvRonhV"
    "S3NlRUVlZaXX2YVTc8XL6bGxsazvxyORvbt2/v6vf/3hu+7wA/5vP//ZR2fOT3UNrFrVNjU2fvb4"
    "CQgCLxolUkioWCNyYHJ9ly6S8Rva2l5+++3aquqH7tn/2088FeT4vTfeX5qc1lG9qrWlta6hqbKy"
    "pqI8qmh2bmZ2bmbnpk3aU4vplClO6GhEyBGlbLMWA6NhRAwsXBHxIbZ8kUB0qYC0wmYKbH+oCG6q"
    "JEjGSYGbM4LuCKeVKgEyLRZt0Zs9j5oNG9YArmHB4ii252iCCdGKLVVCQ0533ZGS8jkKqd78GDt5"
    "l/SsuRPHYAV3y8QMSrFDcXmSF2xJnChrNpMiHVnK+IuLqaZVrRWl5Tv37CxLJl547NHRqdnrl67t"
    "2bLp/Plzg+nUzp0bv/nlFx7Zc0fP0Mhffvfvunr7IevfOnMeckEkkYhEY54XMQDGGIVsDKEKui5f"
    "m56cuvcrLwz29fz45Vc8pheeenz/lk3r/+Of/PSNd77/w5c6b918643Xs0up+ZmZaFlJRlOirq5p"
    "26bi+oYglVqcmp4aGDre2330ymUPMJlMNqxate7BezdE4hU7oj5DLjCDU+NcWrTjC5+funpzrHeY"
    "SopNJoOBz36Axg6WByBgUp6erSmHyuLGB/cklR4cHx2cnC0vSaSy6au9vRdmZ468+27PxWsLc/MG"
    "MVpeWtxQ27BjW0lZCaHJzs7P9w93X75xe2k+Mz2ptIqUlE9Nz3V0rHnu6Se//Lmn6ivLZhZTb3x0"
    "+I2X35j29La7dl9/+/3eW52EpCIx0iiEOCISkQmCzOJi35WrkWissq72O//4j9GId9cde37v+eeC"
    "VPbN198gwP27dvoGWmrr7t+788NTpwZWr2mqqmiqb1jMpoenp7CxMZ3OoiIgLelkNiF2AESyh0+K"
    "iRWjC2w4yI/2saGCnb8ZgGVjGDEAQALFoAGNdB8URpB5E0zojgyVTmUbolosxACgmd0BL2Bj1rAk"
    "KAw/jNVfygu8xSwIkK/edw8nfQJsYZL1R7YoMAyywdZHrMB24QEAjK6jDTG3uOwDzBLd7u/fsnZN"
    "y6pVnaMDzzx8oKGm8lpP71ImpdAsLc3v3bXtX33r93Zt2jwwPv6Dn//8+s3biUjk4snz2awfScSj"
    "8YSOxklpAgndmHM+svEi3szY+JWz51saG2J19T9+7bUrN69/8ytf2rN1y29/4dnPHrj36JnTF65c"
    "7R8eHhweHZ2c5OXFuaGh5vbWtcmiizduaYaa6upERWkmk0kvLC4vpy8M9o+cOnF7yZ+emG6sq1rM"
    "pI52XW/Ysemuux68WFNbnDEHX35r6tw1zoo5CoCYUQWoAqJEc/2Dz34uVRQpbmstGZ449I8vmZmF"
    "hprq+aXFE1cvj2i6ev1WWSJR2dKYrKrwItFgYTE9PDzf3XX3XXcvFZnLXbd5OZOIRBo6Ouqrq9at"
    "Wbdj8+Y9O7a3NdYBwI3B4e//6KeHjh5tbGiqLy+bGBrq7uyKKg8QSZESHgEVIXFU+lsgvTB7+/y5"
    "xF13ZZT3dy/9NFlcumfb1t//8pdyC4vvHHwvCHLLudzV7lsP7999/+5dl27eqqpvKSstv3Lh3K2R"
    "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"
    "QmCC"
)
AVATAR_ALT = "RHI Mynd \u2014 a brain built link by link from a chain"

_GLYPHS = ("◆", "●", "▲", "■", "✦", "⬢", "◉", "✚")
_LOOPBACK_ADDRS = {"127.0.0.1", "::1", "localhost"}


class FaceError(Exception):
    """Face-level refusal with an HTTP status and a plain message."""

    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


# ---------------------------------------------------------------------------
# Identity helpers (soul feature-detection + grounded fallback)
# ---------------------------------------------------------------------------

def avatar_for(seed: str) -> dict:
    """Deterministic avatar (glyph + color) from a seed string."""
    digest = hashlib.sha256(str(seed).encode("utf-8")).digest()
    glyph = _GLYPHS[digest[0] % len(_GLYPHS)]
    hue = digest[1] * 360 // 256
    return {"glyph": glyph, "hue": hue, "color": f"hsl({hue}, 55%, 45%)",
            "seed": str(seed)}


def _ledger_counts(session) -> dict:
    counts: dict[str, int] = {}
    for entry in session.mind.ledger.entries():
        counts[entry["event"]] = counts.get(entry["event"], 0) + 1
    return counts


def _soul_dict(session) -> dict:
    """The soul self-model if the soul module is present, else {}."""
    soul_fn = getattr(session, "soul", None)
    if callable(soul_fn):
        try:
            soul = soul_fn()
            if isinstance(soul, dict):
                return soul
        except Exception:
            pass
    return {}


def whoami_payload(session) -> dict:
    """Grounded self-report: soul.whoami() when present, else
    composed strictly from instance + ledger + memory records.

    Either way the payload carries a flat contract for the page:
    name, line, instance_id, pulses, rebirths, canons (count),
    ledger_entries, ledger_head, avatar {glyph, color},
    open_unknowns. When the soul provides the report, its full
    report + text ride along under "report"/"text"."""
    whoami_fn = getattr(session, "whoami", None)
    if callable(whoami_fn):
        try:
            report = whoami_fn()
            payload = _normalize_soul_whoami(session, report)
            if payload is not None:
                return payload
        except Exception:
            pass  # fall through to the grounded composition

    from . import lineage

    info = lineage.lineage_info(session.home, session.store.config(),
                                ledger=session.mind.ledger)
    counts = _ledger_counts(session)
    canons = session.mind.canons()
    head = session.mind.ledger.head()
    soul = _soul_dict(session)
    name = str(soul.get("name") or "Mynd")
    pulses = counts.get("input", 0)
    rebirths = counts.get("rebirth_complete", 0)
    open_unknowns = []
    try:
        for goal in session.research_status().get("goals", []):
            if goal.get("status") == "open":
                open_unknowns.append(str(goal.get("topic", "")))
    except Exception:
        pass
    line = (f"I am {name}, instance {info['instance_id'][:8]}, "
            f"{pulses} pulses old, holding {len(canons)} canon(s) "
            f"after {rebirths} rebirth(s). Everything in this report "
            f"is in my ledger ({head['seq'] + 1} entries).")
    payload = {
        "name": name,
        "line": line,
        "source": "ledger",
        "instance_id": info["instance_id"],
        "created_at": info.get("created_at"),
        "parent": (info.get("parent") or {}).get("instance_id"),
        "children_count": info.get("children_count", 0),
        "pulses": pulses,
        "rebirths": rebirths,
        "canons": len(canons),
        "fragments": len(session.mind.memory),
        "ledger_entries": head["seq"] + 1,
        "ledger_head": head,
        "open_unknowns": open_unknowns[:10],
        "commitments": soul.get("commitments") or [
            "Never present an unsourced claim as fact; cite or abstain.",
            "Record every step in the ledger; the record argues.",
            "Canonize nothing without corroboration or owner ratification.",
        ],
    }
    payload["version"] = __version__
    _fill_identity_defaults(session, payload)
    return payload


def _normalize_soul_whoami(session, report) -> dict | None:
    """Flatten soul.whoami() output to the face's flat contract.

    Soul returns {"report": {...}, "text": str}; the report's
    age/canons/avatar nesting is flattened, the full report and
    text ride along. Returns None for shapes we don't recognize
    (caller falls back to the ledger composition)."""
    if isinstance(report, str) and report.strip():
        payload = {"line": report.strip(), "text": report.strip(),
                   "source": "soul"}
        _fill_identity_defaults(session, payload)
        _fill_grounded_counts(session, payload)
        return payload
    if not isinstance(report, dict) or not report:
        return None
    inner = report.get("report") if isinstance(report.get("report"), dict) \
        else report
    text = str(report.get("text") or "")
    age = inner.get("age") or {}
    canons = inner.get("canons")
    canon_count = canons.get("count") if isinstance(canons, dict) else canons
    unknowns = inner.get("open_unknowns")
    if isinstance(unknowns, dict):
        unknown_topics = [str(g.get("topic", ""))
                          for g in unknowns.get("open_goals", [])]
    elif isinstance(unknowns, list):
        unknown_topics = [str(u.get("topic", u)) if isinstance(u, dict)
                          else str(u) for u in unknowns]
    else:
        unknown_topics = []
    line = text.strip().splitlines()[0] if text.strip() else ""
    payload = {
        "name": str(inner.get("name") or "Mynd"),
        "line": line,
        "text": text,
        "source": "soul",
        "instance_id": inner.get("instance_id"),
        "pulses": age.get("pulses"),
        "rebirths": inner.get("rebirths"),
        "canons": canon_count,
        "ledger_entries": age.get("ledger_entries"),
        "ledger_head": inner.get("ledger_head"),
        "open_unknowns": unknown_topics[:10],
        "report": inner,
    }
    soul_avatar = inner.get("avatar") or {}
    if soul_avatar.get("glyph"):
        hue = soul_avatar.get("hue")
        payload["avatar"] = {
            "glyph": soul_avatar["glyph"],
            "hue": hue,
            "color": soul_avatar.get("color")
                     or (f"hsl({hue}, 55%, 45%)" if hue is not None
                         else "hsl(210, 55%, 45%)"),
            "seed": soul_avatar.get("seed"),
        }
    _fill_identity_defaults(session, payload)
    _fill_grounded_counts(session, payload)
    return payload


def _fill_grounded_counts(session, payload: dict) -> None:
    """Fill any missing flat counts from the ledger record itself
    (soul definition of pulses: non-loop inputs + ticks)."""
    counts = None
    if payload.get("pulses") is None or payload.get("rebirths") is None:
        entries = session.mind.ledger.entries()
        if payload.get("pulses") is None:
            payload["pulses"] = sum(
                1 for e in entries
                if e["event"] == "tick"
                or (e["event"] == "input"
                    and not str(e["data"].get("kind", "")).startswith("loop:")))
        if payload.get("rebirths") is None:
            payload["rebirths"] = sum(
                1 for e in entries if e["event"] == "rebirth_complete")
        if payload.get("ledger_entries") is None:
            payload["ledger_entries"] = len(entries)
    if payload.get("canons") is None:
        payload["canons"] = len(session.mind.canons())
    if payload.get("ledger_head") is None:
        payload["ledger_head"] = session.mind.ledger.head()
    if payload.get("instance_id") is None:
        from . import lineage

        payload["instance_id"] = lineage.lineage_info(
            session.home, session.store.config(),
            ledger=session.mind.ledger)["instance_id"]


def _fill_identity_defaults(session, payload: dict) -> None:
    soul = _soul_dict(session)
    payload.setdefault("version", __version__)
    payload.setdefault("name", str(soul.get("name") or "Mynd"))
    if not (payload.get("avatar") or {}).get("glyph"):
        seed = (payload.get("avatar_seed") or soul.get("avatar_seed")
                or payload.get("instance_id") or payload["name"])
        payload["avatar"] = avatar_for(str(seed))
    if "line" not in payload or not payload["line"]:
        payload["line"] = str(payload.get("whoami_line")
                              or payload.get("summary") or "")
    # The family face (B's chain brain) alongside the instance glyph.
    payload["avatar_image"] = "/avatar.png"
    payload["avatar_alt"] = AVATAR_ALT


# ---------------------------------------------------------------------------
# Evidence register summary
# ---------------------------------------------------------------------------

def evidence_summary(session=None) -> dict:
    """Counts by status from EVIDENCE_REGISTER.yaml, when findable.

    Resolution (v1.5.4): the register is bundled as package data
    (``rhi_mynd/EVIDENCE_REGISTER.yaml``, also carried into frozen
    builds), so the panel works in the standalone app; the shared
    loader in ``api`` owns the full search order (env override,
    home, bundled, repo root, cwd)."""
    from .api import evidence_register_path
    found = evidence_register_path(
        home=getattr(session, "home", None))
    candidates = [found] if found else []
    path = next((p for p in candidates if os.path.isfile(p)), None)
    if path is None:
        return {"available": False,
                "note": "EVIDENCE_REGISTER.yaml not found beside the package"}
    counts = {status: 0 for status in
              ("demonstrated", "planned", "open_defect", "not_claimed")}
    total = 0
    last_reviewed = None
    try:
        with open(path, encoding="utf-8") as fh:
            for raw in fh:
                line = raw.strip()
                if line.startswith("status:"):
                    status = line.split(":", 1)[1].strip().strip('"\'')
                    if status in counts:
                        counts[status] += 1
                        total += 1
                elif line.startswith("last_reviewed:"):
                    last_reviewed = line.split(":", 1)[1].strip()
    except OSError as exc:
        return {"available": False, "note": f"register unreadable: {exc}"}
    return {"available": True, "total": total, "by_status": counts,
            "last_reviewed": last_reviewed,
            "path": os.path.basename(path)}


# ---------------------------------------------------------------------------
# Catalog feature-detection
# ---------------------------------------------------------------------------

def _catalog_listing(session) -> dict | None:
    """Normalized catalog listing, or None when no catalog is present.

    Sources come from catalog_list() when available (the real
    catalog's entry list); catalog_status() supplies enabled +
    summary counts. Falls back across the plausible session
    method names so the face integrates with the catalog as
    built, not as imagined."""
    sources = None
    summary = {}
    enabled = None
    list_fn = getattr(session, "catalog_list", None)
    if callable(list_fn):
        try:
            result = list_fn()
            if isinstance(result, list):
                sources = [_normalize_source(s) for s in result]
        except Exception as exc:
            return {"available": True, "enabled": False, "sources": [],
                    "error": f"catalog_list failed: {exc}"}
    status_fn = getattr(session, "catalog_status", None)
    if callable(status_fn):
        try:
            status = status_fn()
            if isinstance(status, dict):
                enabled = bool(status.get("enabled", False))
                summary = {k: status[k] for k in
                           ("entries", "enabled_entries", "by_category",
                            "by_publisher_type", "by_trust_tier",
                            "proposals_pending", "budgets", "load_errors",
                            "last_lookup")
                           if k in status}
                if sources is None and isinstance(status.get("sources"), list):
                    sources = [_normalize_source(s)
                               for s in status["sources"]]
        except Exception as exc:
            if sources is None:
                return {"available": True, "enabled": False, "sources": [],
                        "error": f"catalog_status failed: {exc}"}
    if sources is None:
        for name in ("catalog_sources", "catalog_entries", "catalog"):
            fn = getattr(session, name, None)
            if callable(fn):
                try:
                    result = fn()
                except Exception:
                    continue
                if isinstance(result, list):
                    sources = [_normalize_source(s) for s in result]
                    break
                if isinstance(result, dict) and isinstance(
                        result.get("sources"), list):
                    sources = [_normalize_source(s)
                               for s in result["sources"]]
                    enabled = bool(result.get("enabled", enabled or False))
                    break
    if sources is None and enabled is None:
        return None
    return {"available": True,
            "enabled": _catalog_enabled(session) if enabled is None else enabled,
            "sources": sources or [],
            "summary": summary}


def _catalog_enabled(session) -> bool:
    status_fn = getattr(session, "catalog_status", None)
    if callable(status_fn):
        try:
            status = status_fn()
            if isinstance(status, dict) and "enabled" in status:
                return bool(status["enabled"])
        except Exception:
            pass
    try:
        cfg = session.store.config().get("catalog") or {}
        return bool(cfg.get("enabled", False))
    except Exception:
        return False


def _normalize_source(source) -> dict:
    if not isinstance(source, dict):
        return {"id": str(source), "name": str(source), "enabled": True}
    out = dict(source)
    out["id"] = str(source.get("id") or source.get("name") or "")
    out.setdefault("name", out["id"])
    out["enabled"] = bool(source.get("enabled", True))
    # The catalog names the tier field "tier" in list output and
    # "trust_tier" in entry files; the page reads trust_tier.
    out["trust_tier"] = source.get("trust_tier") or source.get("tier")
    seed = source.get("seed")
    if seed is None:
        seed = str(source.get("origin", "")).lower() == "seed"
    out["seed"] = bool(seed)
    return out


def catalog_payload(session) -> dict:
    listing = _catalog_listing(session)
    activity = []
    for entry in session.mind.ledger.entries():
        if entry["event"].startswith("catalog_") or entry["event"] in (
                "research_fetch", "research_claim", "claim_promoted",
                "claim_contested"):
            activity.append({"seq": entry["seq"], "event": entry["event"],
                             "data": entry["data"]})
    activity = activity[-20:]
    if listing is None:
        return {"available": False, "enabled": False, "sources": [],
                "activity": activity,
                "note": "catalog module not present in this build"}
    listing["activity"] = activity
    return listing


def _catalog_mutation(session, method: str, *args) -> dict:
    fn = getattr(session, method, None)
    if not callable(fn):
        raise FaceError(501, "catalog module not present in this build")
    try:
        result = fn(*args)
    except FaceError:
        raise
    except Exception as exc:
        raise FaceError(400, f"{method} refused: {exc}") from exc
    if isinstance(result, dict):
        if result.get("ok") is False:
            errors = result.get("errors")
            if isinstance(errors, list) and errors:
                raise FaceError(400, "; ".join(str(e) for e in errors))
            raise FaceError(400, str(result.get("error")
                                     or result.get("reason")
                                     or f"{method} refused"))
        return result
    return {"ok": True, "result": result}


CATEGORIES = ("reference", "scholarly", "books_history", "news",
              "primary_government", "earth_space_life", "code_tech",
              "culture_practical")
RESPONSE_FORMATS = ("json", "rss", "text")


def _slugify(name: str) -> str:
    slug = "".join(c if (c.islower() or c.isdigit()) else "-"
                   for c in name.lower())
    slug = "-".join(part for part in slug.split("-") if part)
    return slug or "source"


def _default_extraction(response_format: str) -> dict:
    """Generic extraction defaults per format. Honest defaults:
    they extract common title/text fields; owners refine the
    entry JSON for APIs with different shapes."""
    if response_format == "json":
        return {"kind": "json",
                "fields": {"title": "title", "text": "text"},
                "claim_template": "{title} {text}",
                "predicate": "states"}
    return {"kind": response_format, "max_sentences": 3}


def validate_catalog_add(payload) -> dict:
    """Validate + normalize an add-source payload into a
    schema-complete catalog entry. FaceError on bad input.

    The catalog's own validator is the authority; this builds
    the full entry (id slug, homepage, terms note, keywords,
    extraction defaults) from the form's plain fields so an
    owner never has to hand-write extraction JSON to add a
    source, and surfaces friendly errors before the round-trip."""
    if not isinstance(payload, dict):
        raise FaceError(400, "add-source payload must be a JSON object")
    errors = []
    name = str(payload.get("name") or "").strip()
    if not name:
        errors.append("name is required")
    url_template = str(payload.get("url_template")
                       or payload.get("url") or "").strip()
    if not url_template:
        errors.append("url_template is required")
    elif not url_template.startswith("https://"):
        errors.append("url_template must start with https://")
    domains = payload.get("domains") or []
    if isinstance(domains, str):
        domains = [d.strip() for d in domains.split(",") if d.strip()]
    if not isinstance(domains, list) or not all(
            isinstance(d, str) for d in domains):
        errors.append("domains must be a list of strings")
        domains = []
    domains = [d.strip() for d in domains if d.strip()]
    if not domains:
        errors.append("domains: at least one domain/topic is required")
    trust_tier = str(payload.get("trust_tier") or "").strip()
    if trust_tier not in TRUST_TIERS:
        errors.append(f"trust_tier must be one of {', '.join(TRUST_TIERS)}")
    publisher_type = str(payload.get("publisher_type") or "").strip()
    if publisher_type not in PUBLISHER_TYPES:
        errors.append(
            f"publisher_type must be one of {', '.join(PUBLISHER_TYPES)}")
    category = str(payload.get("category") or "reference").strip()
    if category not in CATEGORIES:
        errors.append(f"category must be one of {', '.join(CATEGORIES)}")
    response_format = str(payload.get("response_format") or "json").strip()
    if response_format not in RESPONSE_FORMATS:
        errors.append(
            f"response_format must be one of {', '.join(RESPONSE_FORMATS)}")
    if errors:
        raise FaceError(400, "; ".join(errors))

    keywords = payload.get("keywords") or []
    if isinstance(keywords, str):
        keywords = [k.strip() for k in keywords.split(",") if k.strip()]
    if not isinstance(keywords, list) or not keywords:
        keywords = list(dict.fromkeys(
            domains + [w for w in name.lower().split() if len(w) > 2]))
    homepage = str(payload.get("homepage") or "").strip()
    if not homepage:
        rest = url_template[len("https://"):]
        homepage = "https://" + rest.split("/")[0]
    entry = {
        "id": str(payload.get("id") or _slugify(name)),
        "name": name,
        "homepage": homepage,
        "url_template": url_template,
        "terms_note": str(payload.get("terms_note") or
                          "Owner-added via the face; robots and site "
                          "terms respected by the S4 fetch gates."),
        "category": category,
        "trust_tier": trust_tier,
        "publisher_type": publisher_type,
        "response_format": response_format,
        "domains": domains,
        "keywords": keywords,
        "extraction": payload.get("extraction")
                      or _default_extraction(response_format),
    }
    if payload.get("rate_limit_s") is not None:
        try:
            entry["rate_limit_s"] = float(payload["rate_limit_s"])
        except (TypeError, ValueError):
            raise FaceError(400, "rate_limit_s must be a number")
    if payload.get("auth") is not None:
        entry["auth"] = payload["auth"]
    return entry


# ---------------------------------------------------------------------------
# Grounded chat
# ---------------------------------------------------------------------------

def _safe_source(source):
    """Citation source with an http/https scheme allowlist.

    Sources render as text today, but a source string is never
    allowed to carry a dangerous scheme (javascript:, data:,
    file:) into the payload: non-http(s) URL sources are
    dropped to None so the caller falls back to a plain
    memory label. Scheme-less labels ("memory (text)", a
    catalog id) pass through unchanged.
    """
    if not isinstance(source, str) or not source.strip():
        return source
    scheme = urlparse(source.strip()).scheme.lower()
    if scheme and scheme not in ("http", "https"):
        return None
    return source


def _citation(session, hit: dict) -> dict:
    frag = session.mind.memory.get(hit["hash"])
    corroboration = {"count": 0, "by": []}
    source = hit.get("source")
    kind = None
    if frag is not None:
        kind = frag.kind
        by = []
        for item in (frag.corroborated_by or []):
            by.append(str(item.get("domain") or item.get("url") or item)
                      if isinstance(item, dict) else str(item))
        corroboration = {"count": len(by), "by": by}
        if frag.provenance:
            source = source or frag.provenance.get("url")
            if frag.provenance.get("catalog_id"):
                source = source or str(frag.provenance["catalog_id"])
    return {
        "hash": hit["hash"],
        "text": hit["text"],
        "source": _safe_source(source)
                  or (f"memory ({kind})" if kind else "memory"),
        "tier": hit.get("tier", "memory"),
        "contested": bool(hit.get("contested")),
        "stale": bool(hit.get("stale")),
        "canon": bool(hit.get("canon")),
        "corroboration": corroboration,
        "activation": hit.get("activation"),
        # Verify-and-learn provenance (v1.1): where this claim
        # was learned from, when it was corroborated.
        "learned_from": list(hit.get("learned_from") or []),
        "learned_at": hit.get("learned_at"),
        "subject": hit.get("subject", ""),
        "predicate": hit.get("predicate", ""),
        "value": hit.get("value", ""),
        "contradicted": bool(hit.get("contradicted")),
        "answers_question": True,
    }


def _is_gap_or_weak(session, question: str, hits: list[dict]) -> bool:
    if not hits:
        return True
    frag = session.mind.memory.get(hits[0]["hash"])
    if frag is None:
        return True
    cues = list(tokenize(question))[:8]
    margin = float(research_config_from(session.store.config()).get(
        "weak_hit_margin", 0.5))
    if margin <= 0:
        return False
    return actr.match_quality(frag, cues) < margin


def _uncertainty(claims: list[dict]) -> str:
    if not claims:
        return "No grounded claim found; abstaining rather than guessing."
    contested = [c for c in claims if c["contested"]]
    uncorroborated = [c for c in claims
                      if c["tier"] == "claim"
                      and c["corroboration"]["count"] == 0]
    stale = [c for c in claims if c["stale"]]
    parts = []
    if contested:
        parts.append(f"{len(contested)} claim(s) are contested — sources "
                     "disagree; both sides stay visible in the record.")
    if uncorroborated:
        parts.append(f"{len(uncorroborated)} claim(s) are uncorroborated "
                     "single-source claims, held below canon until a "
                     "second independent source agrees.")
    if stale:
        parts.append(f"{len(stale)} canon(s) are stale (past their "
                     "re-corroboration window) and down-weighted.")
    if not parts:
        parts.append("Grounded in memory/canons with provenance below.")
    return " ".join(parts)


def chat_payload(session, question: str) -> dict:
    """One grounded chat turn. Ledgers host_query via session.ask.

    v1.1 verify-and-learn: doubtful memory hits (single-source,
    contested, stale, unverified) are cross-checked against the
    catalog before answering; contradictions lead with the
    disagreement and mark the memory fragment contested.
    Question-shape gating then partitions claims into those
    that answer the asked-for attribute and a labeled related
    set; if nothing answers, the turn abstains honestly.
    """
    from .shape import ATTRIBUTE_LABELS, claim_answers_shape
    from .shape import classify as classify_shape
    question = str(question or "").strip()
    if not question:
        raise FaceError(400, "question is required")
    if len(question) > MAX_QUESTION_CHARS:
        raise FaceError(400, f"question exceeds {MAX_QUESTION_CHARS} characters")

    shape_info = classify_shape(question)
    crosscheck = {"performed": False, "outcome": "not_needed"}
    catalog_used = False
    catalog_note = None
    catalog_goal_id = None
    catalog_claims = []
    catalog_disagreements = []
    catalog_ambiguities = []
    catalog_failures = None
    verified_catalog_off = None
    searched_for = None
    # Presence I (v1.6.0) fields from ask_verified.
    presence_thread = None
    presence_learning: list = []
    presence_corrections: list = []
    presence_elicitation = None
    presence_voice = None
    ask_verified = getattr(session, "ask_verified", None)
    if callable(ask_verified):
        try:
            verified = ask_verified(question, k=5)
        except Exception as exc:
            # A consult failure must surface as an honest
            # failure abstention, never a 500 or a silent
            # generic fallback (v1.5.2).
            catalog_used = True
            catalog_failures = {
                "fetches_ok": 0, "fetches_failed": 1,
                "first_error": f"{type(exc).__name__}: {exc}"[:200],
                "errors": [{"catalog_id": None,
                            "error_class": type(exc).__name__,
                            "error": str(exc)[:200]}],
            }
            catalog_note = f"catalog lookup failed: {exc}"
            verified = {"hits": session.ask(question, k=5),
                        "crosscheck": {"performed": True,
                                       "outcome": "catalog_error"},
                        "catalog": None, "catalog_off": False}
        presence_thread = verified.get("thread")
        presence_learning = verified.get("learning") or []
        presence_corrections = verified.get("corrections") or []
        presence_elicitation = verified.get("elicitation")
        presence_voice = verified.get("voice")
        # Conversational turn (v1.5): labeled conversation,
        # not a grounded answer; no claims, no research goal.
        conversation = verified.get("conversation")
        if conversation:
            answer = conversation["text"]
            voice = "conversational"
            # An owner-enabled language organ may voice purely
            # social replies (greeting/thanks/goodbye/small
            # talk). State-bearing replies (identity,
            # capabilities, status) stay deterministic so the
            # numbers cannot be paraphrased into claims.
            if conversation.get("intent") in (
                    "greeting", "thanks", "goodbye", "smalltalk"):
                try:
                    language = session.language_config().get(
                        "language", {})
                except Exception:
                    language = {}
                if language.get("enabled"):
                    try:
                        spoken = session.speak(question,
                                               context="none")
                        if spoken.get("text"):
                            answer = spoken["text"]
                            voice = "language"
                    except Exception:
                        pass
            return {
                "ok": True,
                "question": question,
                "abstained": False,
                "answer": answer,
                "claims": [],
                "uncertainty": (
                    "Conversational reply — not a sourced claim."
                    if not conversation.get("grounded") else
                    "Self-report computed from my ledger."),
                "voice": voice,
                "conversational": True,
                "intent": conversation.get("intent"),
                "catalog_used": False,
                "catalog_note": None,
                "research_goal_id": None,
                "shape_gate": {"shape": shape_info["shape"],
                               "attribute": shape_info["attribute"],
                               "passed": 0, "failed": 0},
                "crosscheck": verified.get("crosscheck") or crosscheck,
                "thread": presence_thread,
                "learning": presence_learning,
                "corrections": presence_corrections,
                "elicitation": presence_elicitation,
                "taught": verified.get("taught"),
            }
        hits = verified.get("hits") or []
        # Single source of truth (v1.5.2): the consult's own
        # catalog_off verdict, not a face-side recomputation
        # that can disagree with what the consult saw.
        if "catalog_off" in verified:
            verified_catalog_off = bool(verified.get("catalog_off"))
        crosscheck = verified.get("crosscheck") or crosscheck
        searched_for = verified.get("searched_for")
        if searched_for:
            # The claims answer the searched question, so
            # its shape gates them — not the meta-prompt's.
            shape_info = classify_shape(searched_for)
        catalog_result = verified.get("catalog")
        if catalog_result is not None:
            catalog_used = True
            catalog_failures = catalog_result.get("failures")
            catalog_goal_id = catalog_result.get("goal_id")
            catalog_claims = catalog_result.get("claims") or []
            catalog_disagreements = \
                catalog_result.get("disagreements") or []
            catalog_ambiguities = \
                catalog_result.get("ambiguities") or []
    else:
        hits = session.ask(question, k=5)
        if _is_gap_or_weak(session, question, hits):
            ask_catalog = getattr(session, "ask_catalog", None) \
                or getattr(session, "catalog_ask", None)
            if callable(ask_catalog) and _catalog_enabled(session):
                try:
                    result = ask_catalog(question)
                    catalog_used = True
                    if isinstance(result, dict):
                        catalog_note = result.get("note") or result.get("status")
                        catalog_goal_id = result.get("goal_id")
                        catalog_claims = result.get("claims") or []
                        catalog_failures = result.get("failures")
                    hits = session.ask(question, k=5)
                except Exception as exc:
                    # Consult was attempted: catalog_used stays
                    # True and the failure is named (v1.5.2).
                    catalog_used = True
                    catalog_failures = {
                        "fetches_ok": 0, "fetches_failed": 1,
                        "first_error": f"{type(exc).__name__}: {exc}"[:200],
                        "errors": [{"catalog_id": None,
                                    "error_class": type(exc).__name__,
                                    "error": str(exc)[:200]}],
                    }
                    catalog_note = f"catalog lookup failed: {exc}"

    claims = [_citation(session, hit) for hit in hits]
    # Catalog claims are answer material even when memory
    # retrieval misses them (v1.5.4 gate): a consult's
    # claims were ingested, but ingest pulses can prune a
    # fresh fragment and ACT-R retrieval can rank a
    # namesake above the answering claim — the face then
    # abstained over a catalog answer sitting in the
    # consult result. Merge the consult's claims (deduped
    # by hash) so the face gates the same claims the
    # catalog composed.
    if catalog_claims:
        seen_hashes = {c.get("hash") for c in claims}
        for claim in catalog_claims:
            if claim.get("hash") in seen_hashes:
                continue
            seen_hashes.add(claim.get("hash"))
            claims.append(_citation(session, {
                "hash": claim.get("hash", ""),
                "text": claim.get("text", ""),
                "source": claim.get("url")
                or claim.get("source_name"),
                "tier": claim.get("tier", "claim"),
                "contested": claim.get("corroboration")
                == "contested",
                "stale": False, "canon": False,
                "subject": claim.get("subject", ""),
                "predicate": claim.get("predicate", ""),
                "value": claim.get("value", ""),
            }))
    # Shape gate: claims carrying the asked-for attribute lead;
    # the rest are labeled related material, never the answer.
    passing, related = [], []
    for claim in claims:
        ok = claim_answers_shape(
            shape_info, claim["text"], subject=claim.get("subject", ""),
            predicate=claim.get("predicate", ""),
            value=claim.get("value", ""))
        claim["answers_question"] = bool(ok)
        (passing if ok else related).append(claim)
    # Lead with the bound answer (v1.5.4): incumbent-bound
    # claims lead office-holder answers and definitional
    # claims lead definitions, mirroring catalog ordering —
    # a memory hit that merely passes the gate must not
    # outrank the consult's bound claim by list position.
    from .shape import incumbent_bound as _incumbent_bound
    from .shape import is_definitional as _is_definitional
    if shape_info.get("shape") == "person":
        passing.sort(key=lambda c: not _incumbent_bound(
            shape_info, c["text"]))
    elif shape_info.get("shape") == "definition":
        # Exact-subject definitions lead, then definitional
        # sentences (mirrors catalog _order_claims; a list
        # page defining its own scope must not lead over
        # the definition itself).
        _entity = set(shape_info.get("entity_tokens") or [])

        def _def_rank(c):
            _subject = set(tokenize(c.get("subject", "") or ""))
            if _entity and _subject == _entity:
                return 0
            return 1 if _is_definitional(
                shape_info, c["text"]) else 2

        passing.sort(key=_def_rank)
    contradicted = crosscheck.get("outcome") == "contradicted"
    # Presence I prefixes: thread rewrite shown, visible
    # learning on thread topics, correction history. Every
    # line carries its ledger seqs.
    presence_prefix: list[str] = []
    if presence_thread and presence_thread.get("rewrite"):
        presence_prefix.append(presence_thread["rewrite"])
    for item in presence_learning:
        seqs = ", ".join(str(s) for s in item.get("seqs") or [])
        presence_prefix.append(
            f"Learning update: {item['text']} [seq {seqs}]")
    for corr in presence_corrections:
        presence_prefix.append(
            f"Correction on the record: an earlier answer "
            f"was {corr.get('kind')} [seq {corr.get('seq')}].")
    if not passing:
        # The catalog may already have queued this as a research
        # goal; reuse it instead of double-queueing via learn().
        goal_id = catalog_goal_id
        goal_waiting_on = None
        catalog_off = (verified_catalog_off
                       if verified_catalog_off is not None
                       else not _catalog_enabled(session))
        if goal_id is None:
            try:
                learned = session.learn(searched_for or question)
                goal_id = learned.get("goal_id")
                goal_waiting_on = learned.get("waiting_on")
            except Exception as exc:
                catalog_note = (catalog_note or "") + f" learn failed: {exc}"
        if catalog_off:
            goal_waiting_on = "catalog"
        label = ATTRIBUTE_LABELS.get(
            shape_info["shape"], "attribute asked for")
        if catalog_off:
            # Honest abstention (v1.5.1): searching is off, so
            # "ask again after I've learned" would be a false
            # promise. Name the switch and offer it.
            answer = (
                "I don't know yet — and my source catalog is "
                "switched off, so I can't search for the "
                "answer. Turn the catalog on and I'll look "
                "right away.")
        elif catalog_used and catalog_failures and \
                int(catalog_failures.get("fetches_failed", 0)) > 0:
            # Honest failure wording (v1.5.2): the consult
            # ran and the lookups failed — say so, with the
            # short reason, instead of implying the sources
            # simply had nothing.
            reason = str(catalog_failures.get("first_error")
                         or "lookup error")[:160]
            answer = (
                "I tried to search my catalog just now and "
                f"the lookups failed — {reason}. I've kept "
                "it as a research goal and will retry in the "
                "background.")
        elif catalog_used:
            answer = (
                "I searched my catalog just now and nothing "
                f"in it answers the {label}. I've kept it as "
                "an open research goal; ask me again after "
                "I've had a chance to learn more.")
        elif related and shape_info["shape"] != "none":
            answer = (
                "I found related material, but nothing in my record "
                f"answers the {label}. I've queued it as a research "
                "goal; ask me again after I've had a chance to learn.")
        else:
            answer = ("I don't know yet — nothing in my record grounds "
                       "an answer to that. I've queued it as a research "
                       "goal; ask me again after I've had a chance to "
                       "learn.")
        if presence_elicitation:
            answer += "\n" + presence_elicitation["text"]
        if presence_prefix:
            answer = "\n".join(presence_prefix) + "\n" + answer
        return {
            "ok": True,
            "question": question,
            "abstained": True,
            "answer": answer,
            "claims": related,
            "uncertainty": _uncertainty(related),
            "voice": "extractive",
            "catalog_used": catalog_used,
            "catalog_note": catalog_note,
            "catalog_failures": catalog_failures,
            "catalog_off": catalog_off,
            "catalog_enable_action": (
                {"endpoint": "/api/catalog/global",
                 "body": {"enabled": True}} if catalog_off else None),
            "searched_for": searched_for,
            "research_goal_id": goal_id,
            "research_goal_waiting_on": goal_waiting_on,
            "shape_gate": {"shape": shape_info["shape"],
                           "attribute": shape_info["attribute"],
                           "passed": 0, "failed": len(related)},
            "crosscheck": crosscheck,
            "thread": presence_thread,
            "learning": presence_learning,
            "corrections": presence_corrections,
            "elicitation": presence_elicitation,
        }

    lines = []
    if contradicted:
        lines.append(
            "My record and my sources disagree on this — both "
            "sides below; the older memory is marked contested "
            "until it is re-verified.")
    # Catalog disagreements/ambiguities lead too (v1.2): the
    # sources themselves split on the asked attribute, or two
    # entities share the name — either way the user sees the
    # split before any single claim.
    for ambiguity in catalog_ambiguities[:1]:
        labels = "; ".join(c["label"]
                           for c in ambiguity.get("candidates") or [])
        if ambiguity.get("kind") == "office_unspecified":
            lines.append(
                "That depends on the country — the question "
                "doesn't name one, and more than one office "
                f"matches: {labels}.")
        else:
            lines.append(
                f"Two different entities share this name: {labels}.")
    if catalog_disagreements and not contradicted:
        first = catalog_disagreements[0]
        sides = "; ".join(
            f"{s['value']} ({s['source_name']})"
            for s in first.get("sides") or [])
        lines.append(
            f"My sources disagree on {first.get('subject', '')} "
            f"({first.get('predicate', '')}): {sides}. "
            "Both sides are in the claims below.")
    for i, claim in enumerate(passing, 1):
        lines.append(f"[{i}] {claim['text']}")
    if related:
        label = ATTRIBUTE_LABELS.get(
            shape_info["shape"], "attribute asked for")
        lines.append(f"Related (does not answer the {label}):")
        for claim in related:
            lines.append(f"- {claim['text']}")
    # Epistemic lead (v1.6.0): the verb is bound to the lead
    # claim's tier — know = canon, think = claim.
    from .presence import claim_epistemic_verb
    lead = passing[0]
    lead_verb = claim_epistemic_verb({
        "canon": lead.get("canon"), "tier": lead.get("tier"),
        "contested": lead.get("contested"),
        "corroborated": (lead.get("corroboration") or {}).get(
            "count", 0) > 0})
    if lead.get("contested"):
        epistemic_lead = ("I think this, but sources contest "
                          "it (contested):")
    elif lead_verb == "know":
        epistemic_lead = "I know this from canon:"
    elif (lead.get("corroboration") or {}).get("count", 0) > 0 \
            or lead.get("tier") == "canon_eligible":
        epistemic_lead = ("I think this on the current "
                          "record (corroborated claim):")
    else:
        epistemic_lead = ("I think this on the current "
                          "record (uncorroborated claim):")
    answer = epistemic_lead + "\nFrom my record:\n" + "\n".join(lines)
    voice = "extractive"
    # Verified voicing (v1.6.0): ask_verified already ran
    # the Q4 verification when a local model is configured.
    # Only a verified voicing replaces the extractive text;
    # a rejected voicing is named, never shown.
    if presence_voice is not None:
        if presence_voice.get("voiced") and not contradicted \
                and not catalog_disagreements \
                and not catalog_ambiguities:
            answer = presence_voice["text"]
            voice = "language"
        elif presence_voice.get("reason") == "verification_failed":
            catalog_note = (catalog_note or "") + \
                " voiced answer failed verification and was" \
                " not shown; extractive answer shown."
    else:
        try:
            language = session.language_config().get("language", {})
        except Exception:
            language = {}
        if language.get("enabled") and not contradicted \
                and not catalog_disagreements \
                and not catalog_ambiguities \
                and callable(getattr(session, "voice_answer", None)):
            try:
                voiced = session.voice_answer(
                    question,
                    [{"text": c["text"], "hash": c["hash"],
                      "tier": c.get("tier"),
                      "canon": c.get("canon"),
                      "contested": c.get("contested"),
                      "corroborated": (c.get("corroboration")
                                       or {}).get("count", 0) > 0}
                     for c in passing])
                if voiced.get("voiced"):
                    answer = voiced["text"]
                    voice = "language"
                elif voiced.get("reason") == "verification_failed":
                    catalog_note = (catalog_note or "") + \
                        " voiced answer failed verification" \
                        " and was not shown; extractive" \
                        " answer shown."
            except Exception as exc:
                catalog_note = (catalog_note or "") + \
                    f" language organ unavailable ({exc}); extractive answer shown."
    if presence_prefix:
        answer = "\n".join(presence_prefix) + "\n" + answer
    uncertainty = _uncertainty(passing + related)
    if catalog_disagreements:
        uncertainty += (" Sources disagree on the asked attribute; "
                        "the disagreement leads the answer.")
    if catalog_ambiguities:
        if catalog_ambiguities[0].get("kind") == \
                "office_unspecified":
            uncertainty += (" The question names no country; "
                            "each matching office's incumbent "
                            "is shown rather than silently "
                            "choosing one.")
        else:
            uncertainty += (" Two entities share this name; "
                            "both are shown rather than "
                            "silently choosing one.")
    if crosscheck.get("outcome") == "corroborated":
        uncertainty += " Cross-checked against the catalog: sources agree."
    elif crosscheck.get("outcome") == "catalog_abstained":
        uncertainty += (" The catalog could not verify this; the "
                        "answer rests on memory alone.")
    return {
        "ok": True,
        "question": question,
        "abstained": False,
        "answer": answer,
        "claims": passing + related,
        "uncertainty": uncertainty,
        "voice": voice,
        "catalog_used": catalog_used,
        "catalog_note": catalog_note,
        "catalog_failures": catalog_failures,
        "catalog_off": False,
        "searched_for": searched_for,
        "research_goal_id": None,
        "shape_gate": {"shape": shape_info["shape"],
                       "attribute": shape_info["attribute"],
                       "passed": len(passing), "failed": len(related)},
        "crosscheck": crosscheck,
        "disagreements": catalog_disagreements,
        "ambiguities": catalog_ambiguities,
        "thread": presence_thread,
        "learning": presence_learning,
        "corrections": presence_corrections,
        "elicitation": presence_elicitation,
        "voice_verification": (presence_voice or {}).get(
            "verification") if presence_voice else None,
    }


# ---------------------------------------------------------------------------
# Status / goals payloads
# ---------------------------------------------------------------------------

def _last_lookup(session):
    """Last catalog consult diagnostics (v1.5.2), or None."""
    fn = getattr(session, "catalog_status", None)
    if not callable(fn):
        return None
    try:
        return fn().get("last_lookup")
    except Exception:
        return None


def status_payload(session, server: "FaceServer | None" = None) -> dict:
    status = session.status()
    counts = _ledger_counts(session)
    research = status.get("research", {})
    app = {}
    app_fn = getattr(session, "app_status", None)
    if callable(app_fn):
        try:
            app = app_fn()
        except Exception:
            app = {}
    if server is not None:
        app = {**app, "background": server.pulse_interval_s > 0,
               "pulse_interval_s": server.pulse_interval_s}
    payload = {
        "version": __version__,
        "app": app,
        "stage": status.get("stage"),
        "fragments": status.get("fragments"),
        "archived_fragments": status.get("archived_fragments"),
        "patterns": status.get("patterns"),
        "canons": len(status.get("canons", [])),
        "pulses": counts.get("input", 0),
        "rebirths": counts.get("rebirth_complete", 0),
        "oct": status.get("oct"),
        "ledger_head": status.get("ledger_head"),
        "ledger_entries": (status.get("ledger_head") or {}).get("seq", -1) + 1,
        "research": research,
        "goals": len(status.get("goals", [])),
        "evidence": evidence_summary(session),
        "catalog": {"available": _catalog_listing(session) is not None,
                    "enabled": _catalog_enabled(session),
                    "migrated_on": bool(getattr(
                        session, "catalog_migrated_on", False)),
                    "last_lookup": _last_lookup(session)},
    }
    if server is not None:
        payload["face"] = {"lan": server.lan,
                           "token_required": server.token is not None}
    return payload


def goals_payload(session) -> dict:
    """Goals with honest states (v1.5.2): each research goal
    carries `state` — queued (open, will be worked by the
    background tick), waiting-on-catalog (open, searching
    off), executed (done, with claim count), or failed —
    plus its background attempt record from the ledger."""
    status = session.status()
    research_goals = []
    try:
        research_goals = session.research_status().get("goals", [])
    except Exception:
        research_goals = []
    attempts = {}
    app_fn = getattr(session, "app_status", None)
    if callable(app_fn):
        try:
            attempts = app_fn().get("goal_attempts") or {}
        except Exception:
            attempts = {}
    enriched = []
    for goal in research_goals:
        if not isinstance(goal, dict):
            continue
        g = dict(goal)
        rec = attempts.get(str(g.get("id"))) or {}
        g["attempts"] = int(rec.get("attempts", 0))
        g["last_attempt_tick"] = rec.get("last_tick")
        if g.get("status") == "done":
            g["state"] = "executed"
            outcome = g.get("outcome") or {}
            g["result_claims"] = len(outcome.get("claims") or [])
        elif g.get("status") == "failed":
            g["state"] = "failed"
        elif g.get("waiting_on") == "catalog":
            g["state"] = "waiting-on-catalog"
        else:
            g["state"] = "queued"
        enriched.append(g)
    return {"soar_goals": status.get("goals", []),
            "research_goals": enriched}


# ---------------------------------------------------------------------------
# Soul editing (owner shapes the self-model; every change ledgered
# through the session's soul paths — the face never writes soul.json)
# ---------------------------------------------------------------------------

def soul_payload(session) -> dict:
    """The full self-model for the soul panel: name + basis,
    origin, avatar, commitments (mechanical ones carry their
    enforcement), interlocutors, memory depth, and a preferences summary
    (record statistics, computed live by the soul)."""
    soul_fn = getattr(session, "soul", None)
    if not callable(soul_fn):
        return {"ok": True, "available": False,
                "note": "soul module not present in this build"}
    try:
        model = soul_fn()
    except Exception as exc:
        return {"ok": True, "available": False,
                "note": f"soul unavailable: {exc}"}
    if not isinstance(model, dict):
        return {"ok": True, "available": False,
                "note": "soul returned an unrecognized shape"}
    prefs = model.get("preferences") or {}
    avatar = model.get("avatar") or {}
    hue = avatar.get("hue")
    return {
        "ok": True,
        "available": True,
        "name": model.get("name"),
        "name_basis": model.get("name_basis"),
        "avatar": {
            "glyph": avatar.get("glyph"),
            "hue": hue,
            "color": avatar.get("color")
                     or (f"hsl({hue}, 55%, 45%)" if hue is not None
                         else "hsl(210, 55%, 45%)"),
            "seed": avatar.get("seed"),
        },
        "origin": model.get("origin") or {},
        "commitments": model.get("commitments") or [],
        "commitments_sha256": model.get("commitments_sha256"),
        "interlocutors": model.get("interlocutors")
        or model.get("relationships") or [],
        "relationships": model.get("relationships") or [],
        "memory_depth": model.get("memory_depth") or {},
        "preferences": {
            "top_topics": prefs.get("top_topics") or [],
            "trusted_sources": (prefs.get("trusted_sources") or [])[:5],
            "loop_weights": prefs.get("loop_weights") or {},
        },
    }


def _soul_mutation(session, method: str, *args) -> dict:
    """Run one owner soul edit through the session (which
    validates, persists soul.json atomically, and ledgers).
    Validation refusals surface as FaceError(400) so the page
    shows the soul's own words, e.g. a mechanical commitment
    that names no enforcement point."""
    fn = getattr(session, method, None)
    if not callable(fn):
        raise FaceError(501, "soul module not present in this build")
    try:
        result = fn(*args)
    except FaceError:
        raise
    except Exception as exc:
        raise FaceError(400, str(exc)) from exc
    return {"ok": True, "result": result, "soul": soul_payload(session)}


def _require_text(payload: dict, key: str, label: str | None = None) -> str:
    value = payload.get(key)
    if not isinstance(value, str) or not value.strip():
        raise FaceError(400, f"{label or key} is required")
    return value.strip()


# ---------------------------------------------------------------------------
# Memory editing (owner steers memory: teach, ratify, reject.
# History is append-only — reject archives, nothing is deleted,
# and every action ledgers through the session/research paths)
# ---------------------------------------------------------------------------

def _fragment_view(frag) -> dict:
    prov = frag.provenance or {}
    url = prov.get("url")
    domain = prov.get("domain") or (
        registrable_domain(str(url)) if url else None)
    text = frag.text or ""
    return {
        "hash": frag.hash,
        "short_id": frag.hash[:12],
        "text": text[:MEMORY_PREVIEW_CHARS],
        "text_len": len(text),
        "kind": frag.kind,
        "tier": frag.tier,
        "contested": bool(frag.contested),
        "stale": bool(frag.stale),
        "canon": bool(frag.canon),
        "canon_provisional": bool(frag.canon_provisional),
        "archived": bool(frag.archived),
        "count": frag.count,
        "used_survivals": frag.used_survivals,
        "survivals": frag.rebirths_survived,
        "strength": round(float(frag.strength), 3),
        "first_seen_seq": frag.first_seen_seq,
        "last_seen_seq": frag.last_seen_seq,
        "source": _safe_source(url),
        "domain": domain,
        "source_tier": prov.get("source_tier"),
        "corroborated_by": list(frag.corroborated_by or []),
        "learned_from": list(prov.get("learned_from") or []),
        "learned_at": prov.get("learned_at"),
    }


def memory_payload(session, query: str = "") -> dict:
    """Fragment browser: latest fragments first (by last-seen
    ledger seq), capped, with an optional case-insensitive
    substring filter over fragment text. Archived fragments
    are included and flagged — the browser shows the whole
    record, including what the owner rejected."""
    fragments = session.mind.memory.fragments(include_archived=True)
    total = len(fragments)
    needle = str(query or "").strip().lower()
    if needle:
        fragments = [f for f in fragments
                     if needle in (f.text or "").lower()]
    matched = len(fragments)
    fragments.sort(key=lambda f: (-f.last_seen_seq, f.hash))
    page = fragments[:MEMORY_LIST_LIMIT]
    return {"ok": True, "total": total, "matched": matched,
            "returned": len(page), "limit": MEMORY_LIST_LIMIT,
            "query": str(query or ""),
            "fragments": [_fragment_view(f) for f in page]}


def _fragment_ref(payload: dict) -> str:
    for key in ("fragment_id", "hash", "id"):
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    raise FaceError(400, "fragment_id (hash or unique prefix) is required")


def _memory_mutation(session, method: str, fragment_id: str) -> dict:
    """Ratify/reject through the session's research paths
    (ledgered; reject archives, never deletes). A refusal the
    research organ reports as ok=False (e.g. rejecting a
    canon) surfaces as a 400 with its reason."""
    fn = getattr(session, method, None)
    if not callable(fn):
        raise FaceError(501, "research module not present in this build")
    try:
        result = fn(fragment_id)
    except FaceError:
        raise
    except Exception as exc:
        raise FaceError(400, str(exc)) from exc
    if isinstance(result, dict) and result.get("ok") is False:
        raise FaceError(400, str(result.get("reason")
                                 or result.get("error")
                                 or f"{method} refused"))
    frag = session.mind.memory.get(str(result.get("hash", ""))) \
        if isinstance(result, dict) else None
    return {"ok": True, "result": result,
            "fragment": _fragment_view(frag) if frag is not None else None}


def teach_payload(session, text) -> dict:
    """Owner teaching: ingest one text through the normal pulse
    cycle with source "user" (ledgered as an owner input, so
    the soul's relationship record counts it as the owner)."""
    if not isinstance(text, str) or not text.strip():
        raise FaceError(400, "text is required")
    text = text.strip()
    if len(text) > MAX_TEACH_CHARS:
        raise FaceError(
            400, f"text exceeds {MAX_TEACH_CHARS} characters")
    try:
        result = session.ingest(text, source="user")
    except FaceError:
        raise
    except Exception as exc:
        raise FaceError(400, f"teach refused: {exc}") from exc
    frag = session.mind.memory.get(content_hash(text))
    return {"ok": True, "result": result,
            "fragment": _fragment_view(frag) if frag is not None else None}


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

def is_loopback(addr: str | None) -> bool:
    return (addr or "") in _LOOPBACK_ADDRS


def _cookie_token(headers) -> str | None:
    """The mynd_token cookie value, or None."""
    if headers is None:
        return None
    raw = headers.get("Cookie") or ""
    for part in str(raw).split(";"):
        name, sep, value = part.strip().partition("=")
        if sep and name == TOKEN_COOKIE and value:
            return value
    return None


def _token_matches(token: str | None, presented) -> bool:
    return bool(token) and bool(presented) and secrets.compare_digest(
        str(presented), token)


def authorized(token: str | None, client_addr: str | None,
               headers, query: dict, method: str = "GET") -> bool:
    """Token rule (v1.5.4 hardening).

    A valid token presented as the `X-Mynd-Token` header or
    the `mynd_token` cookie authorizes any method. Read-only
    GETs are additionally readable from loopback (the Host
    check still applies). Mutating POSTs require the token
    everywhere, loopback included — a cross-origin simple
    request cannot set the header, and the SameSite=Strict
    cookie is not sent cross-site. Query-string tokens never
    authorize API calls (`query` is accepted for signature
    compatibility and ignored); the one-time `?token=` page
    load exchanges into the cookie at GET /.
    """
    if token is None:
        return True  # no token configured (direct/library use)
    presented = None
    if headers is not None:
        presented = headers.get(TOKEN_HEADER) or _cookie_token(headers)
    if _token_matches(token, presented):
        return True
    if method == "GET" and is_loopback(client_addr):
        return True
    return False


def _parse_host_header(host_header: str | None) -> tuple[str, str | None]:
    """(hostname, port) from a Host header; port None if absent."""
    host = (host_header or "").strip().lower()
    if host.startswith("["):
        end = host.find("]")
        if end == -1:
            return host, None
        name = host[1:end]
        rest = host[end + 1:]
        return name, (rest[1:] if rest.startswith(":") else None)
    if host.count(":") == 1:
        name, port = host.split(":", 1)
        return name, port
    return host, None


def _lan_addresses() -> list[str]:
    """Non-loopback IPv4 addresses other LAN devices can dial.

    Sources, in order: the preferred outbound interface (UDP
    connect, which sends nothing), then hostname resolution.
    Private addresses sort first; loopback and unspecified
    addresses never qualify. Empty means detection failed —
    callers must say so honestly instead of printing a
    loopback URL as if it worked from another device.
    """
    found: list[str] = []

    def add(addr: str) -> None:
        try:
            ip = ipaddress.ip_address(addr)
        except ValueError:
            return
        if ip.version != 4 or ip.is_loopback or ip.is_unspecified:
            return
        text = str(ip)
        if text not in found:
            found.append(text)

    try:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            probe.connect(("8.8.8.8", 80))
            add(probe.getsockname()[0])
        finally:
            probe.close()
    except OSError:
        pass
    try:
        hostname = socket.gethostname()
        for addr in socket.gethostbyname_ex(hostname)[2]:
            add(addr)
        for info in socket.getaddrinfo(hostname, None,
                                       socket.AF_INET):
            add(info[4][0])
    except OSError:
        pass
    found.sort(key=lambda a: (
        not ipaddress.ip_address(a).is_private,
        ipaddress.ip_address(a).is_link_local))
    return found


def _local_hostnames() -> set[str]:
    """Names/IPs this machine answers to on the LAN."""
    names = {"127.0.0.1", "localhost", "::1"}
    try:
        hostname = socket.gethostname()
        names.add(hostname.lower())
        names.add(hostname.lower() + ".local")
        for addr in socket.gethostbyname_ex(hostname)[2]:
            names.add(addr.lower())
    except OSError:
        pass
    # Every address we might print must pass the Host check.
    names.update(_lan_addresses())
    return names


def host_allowed(face: "FaceServer", host_header: str | None) -> bool:
    """Host allowlist: loopback names on the bound port, plus
    local interface names/IPs in LAN mode. Anything else —
    the DNS-rebinding shape, an attacker hostname resolving
    to 127.0.0.1 — is refused before routing."""
    name, port = _parse_host_header(host_header)
    if not name or port != str(face.bound_port):
        return False
    if name in ("127.0.0.1", "localhost", "::1"):
        return True
    if face.lan and name in face._lan_hostnames:
        return True
    return False


def origin_allowed(headers, host_header: str | None) -> bool:
    """POST Origin rule: absent (non-browser client; the token
    still applies) or exactly same-origin http://<Host>."""
    origin = headers.get("Origin") if headers is not None else None
    if origin is None:
        return True
    parsed = urlparse(str(origin).strip())
    return parsed.scheme == "http" \
        and parsed.netloc.lower() == (host_header or "").strip().lower()


def content_type_is_json(headers) -> bool:
    ctype = (headers.get("Content-Type") or "") if headers is not None else ""
    return str(ctype).split(";")[0].strip().lower() == "application/json"


# ---------------------------------------------------------------------------
# Server
# ---------------------------------------------------------------------------

class FaceServer:
    """The face HTTP server over one MyndSession.

    A token is always generated (or the one given): mutating
    routes require it on loopback too; the page receives it
    at render and sends it as a header. `lan=False` binds
    127.0.0.1; `lan=True` binds 0.0.0.0 and additionally
    allowlists local interface Host names. `port=0` picks an
    ephemeral port (tests). Call start() then shutdown().
    """

    def __init__(self, session, host: str = LOOPBACK_HOST,
                 port: int = DEFAULT_PORT, lan: bool = False,
                 token: str | None = None, verbose: bool = False,
                 pulse_interval_s: float | None = None):
        self.session = session
        self.lan = bool(lan)
        self.host = LAN_HOST if self.lan else host
        self.port = int(port)
        self.verbose = verbose
        self.token = token or secrets.token_urlsafe(24)
        self._lan_hostnames = _local_hostnames() if self.lan else set()
        self._lock = threading.Lock()
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        # Background life (v1.5.2): while the face runs, a
        # tick thread pulses the mind on an interval so
        # queued goals execute instead of sitting. Interval
        # from config app.pulse_interval_s (default 60; 0
        # disables) unless explicitly given (tests inject
        # small intervals / 0). Ticks serialize behind the
        # same lock as API calls — one writer, no races.
        if pulse_interval_s is None:
            try:
                cfg = session.store.config().get("app") or {}
                pulse_interval_s = float(
                    cfg.get("pulse_interval_s", 60))
            except Exception:
                pulse_interval_s = 60.0
        self.pulse_interval_s = float(pulse_interval_s)
        self._pulse_stop = threading.Event()
        self._pulse_thread: threading.Thread | None = None
        self.last_tick: dict | None = None
        # Denial-ledger rate-cap state (see DENIAL_LEDGER_*).
        self._denial_window_start: float | None = None
        self._denial_ledgered: dict = {}
        self._denial_ledgered_total = 0
        self._denial_suppressed: dict = {}
        self._denial_suppressed_total = 0

    @property
    def url(self) -> str:
        port = self._httpd.server_address[1] if self._httpd else self.port
        host = "127.0.0.1" if self.host in (LAN_HOST, LOOPBACK_HOST) else self.host
        return f"http://{host}:{port}/"

    @property
    def open_url(self) -> str:
        """Loopback URL carrying this start's token.

        Startup auto-opens THIS url so the cookie exchange
        happens invisibly and the page lands working — no
        copy/paste token trick (B, 2026-12-12). It is also
        the printed fallback. Local console only: the token
        is a per-start secret, never share the URL. LAN
        devices still need their own token URL (lan_urls).
        """
        return f"{self.url}?token={self.token}"

    @property
    def lan_urls(self) -> list[str]:
        """URLs reachable from other devices (LAN mode only).

        Empty outside LAN mode, and empty in LAN mode when no
        LAN address could be detected — the caller reports
        that honestly rather than printing the loopback URL
        as if another device could open it. `url` stays
        loopback for the local browser auto-open.
        """
        if not self.lan:
            return []
        return [f"http://{addr}:{self.bound_port}/"
                for addr in _lan_addresses()]

    @property
    def bound_port(self) -> int:
        return self._httpd.server_address[1] if self._httpd else self.port

    def start(self) -> "FaceServer":
        if self._httpd is not None:
            return self
        handler = _make_handler(self)
        self._httpd = _FaceHTTPServer((self.host, self.port), handler)
        self._httpd.daemon_threads = True
        self._thread = threading.Thread(
            target=self._httpd.serve_forever, kwargs={"poll_interval": 0.1},
            name="mynd-face", daemon=True)
        self._thread.start()
        self._ledger_face_event("face_started")
        if self.pulse_interval_s > 0:
            self._pulse_stop.clear()
            self._pulse_thread = threading.Thread(
                target=self._pulse_loop, name="mynd-app-pulse",
                daemon=True)
            self._pulse_thread.start()
        return self

    def _pulse_loop(self) -> None:
        """Background tick loop: wait one interval, tick,
        repeat until stopped. Tick errors are swallowed
        (ledgered by the tick's own paths when they get
        that far) — a bad tick must never kill the face."""
        while not self._pulse_stop.wait(self.pulse_interval_s):
            try:
                self.tick_now()
            except Exception:
                pass

    def tick_now(self) -> dict:
        """Run one background tick now, serialized with API
        calls behind the session lock. Returns the tick
        summary (also kept as `last_tick`)."""
        with self._lock:
            # v2.0.3: background research must never starve
            # the panels behind this lock for minutes
            # (catalog fetches: 3 goals x 6 fetches x timeouts
            # + retry sleeps). 8s budget; goals defer.
            result = self.session.app_tick(deadline_s=8.0)
        self.last_tick = result
        return result

    def serve_forever(self) -> None:
        """Blocking serve (CLI). Ctrl-C stops cleanly."""
        self.start()
        try:
            while self._thread is not None and self._thread.is_alive():
                self._thread.join(timeout=0.5)
        except KeyboardInterrupt:
            pass
        finally:
            self.shutdown()

    def shutdown(self) -> None:
        # Suppressed-denial custody lands before face_stopped,
        # even if the HTTP server never started.
        self.flush_denial_summary()
        if self._httpd is None:
            return
        self._pulse_stop.set()
        if self._pulse_thread is not None:
            self._pulse_thread.join(timeout=10)
            self._pulse_thread = None
        self._ledger_face_event("face_stopped")
        httpd, self._httpd = self._httpd, None
        httpd.shutdown()
        httpd.server_close()
        if self._thread is not None:
            self._thread.join(timeout=5)
            self._thread = None

    def _ledger_face_event(self, event: str) -> None:
        try:
            with self._lock:
                self.session.mind.ledger.append(event, {
                    "host": self.host, "port": self.bound_port,
                    "lan": self.lan,
                })
        except Exception:
            pass  # provenance is best-effort; serving is the job

    def _flush_denial_summary_locked(self) -> None:
        """Ledger counted-but-suppressed denials as one entry.
        Caller holds self._lock. No-op when nothing suppressed."""
        if not self._denial_suppressed_total:
            return
        suppressed = [
            {"method": m, "route": r, "status": s, "reason": why,
             "count": count}
            for (m, r, s, why), count in sorted(
                self._denial_suppressed.items(),
                key=lambda item: (-item[1], item[0]))]
        self.session.mind.ledger.append("face_denied_summary", {
            "window_s": DENIAL_LEDGER_WINDOW_S,
            "suppressed_total": self._denial_suppressed_total,
            "suppressed": suppressed,
        })
        self._denial_suppressed = {}
        self._denial_suppressed_total = 0

    def flush_denial_summary(self) -> None:
        """Ledger any suppressed-denial summary now (shutdown)."""
        try:
            with self._lock:
                self._flush_denial_summary_locked()
        except Exception:
            pass

    def ledger_denial(self, method: str, path: str, status: int,
                      reason: str) -> None:
        """Ledger one refused face request (`face_denied`),
        rate-capped so unauthenticated floods cannot grow the
        ledger without bound (see DENIAL_LEDGER_* constants).

        Route is the path only — the query string is never
        recorded, because a query string can carry a token —
        truncated to DENIAL_ROUTE_MAX_CHARS. Reason is a class
        (`host_not_allowed`, `token_required`,
        `cross_origin_post`, `content_type_not_json`,
        `page_token_required`, `no_such_path`, `bad_request`,
        `body_too_large`, `refused_request`), never header or
        body material. Called before the error status is
        returned. Within the caps the entry is appended exactly
        as before; beyond them the refusal is counted and lands
        in the window's `face_denied_summary`. If the ledger
        itself cannot append, the denial still stands (the
        request is refused either way); the append failure
        surfaces through the ledger's own fail-closed paths at
        next open."""
        route = str(path)[:DENIAL_ROUTE_MAX_CHARS]
        key = (str(method), route, int(status), str(reason))
        try:
            with self._lock:
                now = time.monotonic()
                if self._denial_window_start is None:
                    self._denial_window_start = now
                elif now - self._denial_window_start \
                        >= DENIAL_LEDGER_WINDOW_S:
                    self._flush_denial_summary_locked()
                    self._denial_window_start = now
                    self._denial_ledgered = {}
                    self._denial_ledgered_total = 0
                if self._denial_ledgered.get(key, 0) \
                        < DENIAL_LEDGER_PER_KEY_CAP \
                        and self._denial_ledgered_total \
                        < DENIAL_LEDGER_GLOBAL_CAP:
                    self.session.mind.ledger.append("face_denied", {
                        "method": key[0], "route": route,
                        "status": key[2], "reason": key[3],
                    })
                    self._denial_ledgered[key] = \
                        self._denial_ledgered.get(key, 0) + 1
                    self._denial_ledgered_total += 1
                else:
                    if key not in self._denial_suppressed and len(
                            self._denial_suppressed) \
                            >= DENIAL_LEDGER_MAX_KEYS:
                        key = ("*", "*", 0, "overflow")
                    self._denial_suppressed[key] = \
                        self._denial_suppressed.get(key, 0) + 1
                    self._denial_suppressed_total += 1
        except Exception:
            pass

    # -- request handling (called by the handler under no lock) ----------

    def handle_api(self, method: str, path: str, query: dict,
                   body: bytes | None) -> tuple[int, dict]:
        with self._lock:
            return self._dispatch(method, path, query, body)

    def _dispatch(self, method: str, path: str, query: dict,
                  body: bytes | None) -> tuple[int, dict]:
        session = self.session
        if method == "GET":
            if path == "/api/status":
                return 200, status_payload(session, self)
            if path == "/api/whoami":
                return 200, whoami_payload(session)
            if path == "/api/canons":
                return 200, {"canons": session.mind.canons()}
            if path == "/api/goals":
                return 200, goals_payload(session)
            if path == "/api/catalog":
                return 200, catalog_payload(session)
            if path == "/api/ledger/head":
                head = session.mind.ledger.head()
                return 200, {"head": head, "entries": head["seq"] + 1}
            if path == "/api/evidence":
                return 200, evidence_summary(session)
            if path == "/api/soul":
                return 200, soul_payload(session)
            if path == "/api/memory":
                q = (query.get("q") or [""])[0]
                return 200, memory_payload(session, q)
            if path == "/api/digest":
                digest = session.open_digest()
                changes = session.changes_since()
                out = dict(digest)
                out["learning"] = changes.get("learning") or []
                return 200, out
            if path == "/api/self-diff":
                return 200, session.self_diff()
        if method == "POST":
            payload = _parse_json_body(body)
            if path == "/api/chat":
                return 200, chat_payload(session, payload.get("question"))
            if path == "/api/catalog/add":
                entry = validate_catalog_add(payload)
                result = _catalog_mutation(session, "catalog_add", entry)
                return 200, {"ok": True, "added": entry, "result": result}
            if path == "/api/catalog/remove":
                source_id = str(payload.get("id") or "").strip()
                if not source_id:
                    raise FaceError(400, "id is required")
                result = _catalog_mutation(session, "catalog_remove",
                                           source_id)
                return 200, {"ok": True, "removed": source_id,
                             "result": result}
            if path == "/api/catalog/global":
                if "enabled" not in payload:
                    raise FaceError(400, "enabled is required")
                enabled = bool(payload["enabled"])
                result = _catalog_mutation(session,
                                           "catalog_set_global",
                                           enabled)
                return 200, {"ok": True, "enabled": enabled,
                             "result": result}
            if path == "/api/catalog/enabled":
                source_id = str(payload.get("id") or "").strip()
                if not source_id:
                    raise FaceError(400, "id is required")
                if "enabled" not in payload:
                    raise FaceError(400, "enabled is required")
                enabled = bool(payload["enabled"])
                result = _catalog_mutation(session, "catalog_set_enabled",
                                           source_id, enabled)
                return 200, {"ok": True, "id": source_id,
                             "enabled": enabled, "result": result}
            if path == "/api/soul/name":
                name = _require_text(payload, "name")
                return 200, _soul_mutation(session, "set_name", name)
            if path == "/api/soul/choose-name":
                return 200, _soul_mutation(session, "choose_name")
            if path == "/api/soul/commitments":
                if "commitments" not in payload:
                    raise FaceError(400, "commitments is required")
                return 200, _soul_mutation(
                    session, "set_commitments", payload["commitments"])
            if path == "/api/soul/relationship-note":
                handle = _require_text(payload, "handle")
                note = _require_text(payload, "note")
                return 200, _soul_mutation(
                    session, "add_relationship_note", handle, note)
            if path == "/api/memory/ratify":
                return 200, _memory_mutation(
                    session, "ratify", _fragment_ref(payload))
            if path == "/api/memory/reject":
                return 200, _memory_mutation(
                    session, "reject", _fragment_ref(payload))
            if path == "/api/memory/teach":
                return 200, teach_payload(session, payload.get("text"))
            if path == "/api/elicitation/answer":
                answer = _require_text(payload, "answer")
                return 200, session.elicitation_answer(
                    answer, key=payload.get("key"),
                    question=payload.get("question"))
            if path == "/api/elicitation/dismiss":
                return 200, session.elicitation_dismiss(
                    key=payload.get("key"),
                    question=payload.get("question"))
        raise FaceError(404, f"no such endpoint: {method} {path}")


def _parse_json_body(body: bytes | None) -> dict:
    if body is None or not body.strip():
        raise FaceError(400, "a JSON body is required")
    try:
        payload = json.loads(body.decode("utf-8"))
    except RecursionError as exc:
        raise FaceError(400, "body JSON is nested too deeply") from exc
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise FaceError(400, f"body is not valid JSON: {exc}") from exc
    if not isinstance(payload, dict):
        raise FaceError(400, "body must be a JSON object")
    return payload


# Client-gone errors: the browser closed/refreshed the tab or
# aborted a poll mid-response (Windows: ConnectionAbortedError
# WinError 10053, field report 2026-12-12). The client is gone;
# there is nobody to report to and nothing wrong with the data.
# These are quiet everywhere in the send path — a traceback per
# aborted poll is console spam that can mask real errors. Every
# other exception still surfaces exactly as before.
CLIENT_GONE = (ConnectionAbortedError, BrokenPipeError,
               ConnectionResetError)


class _FaceHTTPServer(ThreadingHTTPServer):
    """ThreadingHTTPServer whose handle_error stays quiet for
    client disconnects (socketserver prints a full traceback
    per aborted connection otherwise) and loud for everything
    else."""

    def handle_error(self, request, client_address):
        import sys as _sys
        exc = _sys.exc_info()[1]
        if isinstance(exc, CLIENT_GONE):
            return
        super().handle_error(request, client_address)


def open_face_browser(server: FaceServer) -> bool:
    """Auto-open the default browser at the token URL.

    Returns True when the browser accepted the URL. False
    (no browser, opener refused, raised) means the caller
    prints the open_url as the manual fallback — launching
    must never fail because opening a browser did.
    """
    try:
        import webbrowser

        return bool(webbrowser.open(server.open_url))
    except Exception:
        return False


SELF_TEST_PATHS = ("/", "/sw.js", "/api/whoami", "/api/status",
                   "/api/canons", "/api/goals", "/api/catalog",
                   "/api/soul", "/api/memory", "/api/digest",
                   "/api/self-diff")


def face_self_test(server: FaceServer,
                   timeout: float = 10.0) -> list[str]:
    """Startup diagnostic (v2.0.4 field fix): real loopback
    HTTP requests exactly as the browser makes them — page
    with token exchange, service worker, every panel
    endpoint with the token header — timed, one line each.

    B's 2.0.0-2.0.3 field failure was silent: server awake,
    panels Loading forever, console clean. The root cause
    was a JS syntax error in the page (dead script, no
    fetches ever fired), invisible from the console. This
    line makes the data path visible at every launch: if
    an endpoint hangs or errors, the console says which
    and how long. Never raises; failure is a printed line,
    not a failed launch."""
    import http.client

    lines: list[str] = []
    port = server.bound_port
    for path in SELF_TEST_PATHS:
        shown = path
        target = path
        headers = {}
        if path == "/":
            shown = "/ (page+token)"
            target = "/?token=" + server.token
        elif path.startswith("/api/"):
            headers[TOKEN_HEADER] = server.token
        started = time.monotonic()
        try:
            conn = http.client.HTTPConnection(
                "127.0.0.1", port, timeout=timeout)
            try:
                conn.request("GET", target, headers=headers)
                resp = conn.getresponse()
                body = resp.read()
                ms = (time.monotonic() - started) * 1000
                note = ""
                if path == "/" and b"refresh();" not in body:
                    note = " PAGE BOOT MISSING"
                lines.append(
                    f"  {shown} {resp.status} {ms:.0f}ms{note}")
            finally:
                conn.close()
        except Exception as exc:
            ms = (time.monotonic() - started) * 1000
            lines.append(
                f"  {shown} FAILED {ms:.0f}ms: {exc}")
    return lines


def print_face_self_test(server: FaceServer) -> None:
    print("Face self-test (browser data path):", flush=True)
    for line in face_self_test(server):
        print(line, flush=True)


def _make_handler(face: FaceServer):
    class FaceHandler(BaseHTTPRequestHandler):
        server_version = "RhiMyndFace/1.0"
        sys_version = ""
        timeout = 30  # socket timeout: slow clients cannot stall

        def log_message(self, fmt, *args):  # quiet unless verbose
            if face.verbose:
                sys.stderr.write("[face] " + (fmt % args) + "\n")

        # -- plumbing ---------------------------------------------------

        def _send(self, status: int, body: bytes, content_type: str,
                  extra_headers: dict | None = None):
            try:
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("Referrer-Policy", "no-referrer")
                for key, value in (extra_headers or {}).items():
                    self.send_header(key, value)
                self.end_headers()
                self.wfile.write(body)
            except CLIENT_GONE:
                # Browser went away mid-response: quiet, and
                # do not reuse the dead connection.
                self.close_connection = True

        def _send_json(self, status: int, payload: dict):
            body = json.dumps(payload, default=str).encode("utf-8")
            self._send(status, body, "application/json; charset=utf-8")

        def _fail(self, status: int, message: str):
            self._send_json(status, {"ok": False, "error": message})

        def _deny(self, method: str, path: str, status: int,
                  reason: str, message: str):
            """Ledger the refusal, then return the error.

            Every denied payload leaves exactly one
            `face_denied` entry (v1.6.0 custody fix)."""
            face.ledger_denial(method, path, status, reason)
            self._fail(status, message)

        def _check_host(self, method: str, path: str) -> bool:
            if host_allowed(face, self.headers.get("Host")):
                return True
            self._deny(method, path, 403, "host_not_allowed",
                       "host not allowed")
            return False

        def _check_auth(self, query: dict, method: str,
                        path: str) -> bool:
            client = self.client_address[0] if self.client_address else None
            if authorized(face.token, client, self.headers, query,
                          method=method):
                return True
            self._deny(method, path, 401, "token_required",
                       "token required: send the X-Mynd-Token "
                       "header (the face page does this "
                       "automatically; LAN browsers open the "
                       "?token= URL printed at startup once)")
            return False

        def _serve_page(self):
            cookie = (f"{TOKEN_COOKIE}={face.token}; HttpOnly; "
                      "SameSite=Strict; Path=/")
            self._send(200, render_page(face.token).encode("utf-8"),
                       "text/html; charset=utf-8",
                       {"Set-Cookie": cookie,
                        "Cache-Control": "no-store"})

        def _read_body(self) -> bytes | None:
            length = self.headers.get("Content-Length")
            if length is None:
                return None
            try:
                size = int(length)
            except ValueError:
                raise FaceError(400, "invalid Content-Length")
            if size < 0:
                raise FaceError(400, "invalid Content-Length")
            if size > MAX_BODY_BYTES:
                raise FaceError(
                    413, f"request body exceeds {MAX_BODY_BYTES} bytes")
            return self.rfile.read(size)

        # -- verbs --------------------------------------------------------

        def do_GET(self):
            parsed = urlparse(self.path)
            path = parsed.path
            query = parse_qs(parsed.query)
            try:
                if not self._check_host("GET", path):
                    return
                if path == "/":
                    # One-time cookie exchange: a LAN page load
                    # presenting ?token= trades it for the
                    # HttpOnly cookie; loopback loads and
                    # cookie/header loads serve directly. The
                    # page always embeds the server token for
                    # its API header.
                    query_token = (query.get("token") or [None])[0]
                    client = (self.client_address[0]
                              if self.client_address else None)
                    if _token_matches(face.token, query_token) or \
                            authorized(face.token, client,
                                       self.headers, query,
                                       method="GET"):
                        self._serve_page()
                        return
                    self._deny("GET", path, 401,
                               "page_token_required",
                               "token required: open the face "
                               "URL with ?token= printed at "
                               "startup")
                    return
                if path == "/manifest.webmanifest":
                    self._send_json(200, manifest_payload())
                    return
                if path == "/sw.js":
                    self._send(200, service_worker_js().encode("utf-8"),
                               "text/javascript; charset=utf-8",
                               {"Cache-Control": "no-store"})
                    return
                if path == "/avatar.png":
                    self._send(200, avatar_png_bytes(),
                               "image/png")
                    return
                if path == "/icon.svg":
                    with face._lock:
                        avatar = whoami_payload(face.session)["avatar"]
                    self._send(200, icon_svg(avatar).encode("utf-8"),
                               "image/svg+xml; charset=utf-8")
                    return
                if path.startswith("/api/"):
                    if not self._check_auth(query, "GET", path):
                        return
                    status, payload = face.handle_api("GET", path, query, None)
                    self._send_json(status, payload)
                    return
                self._deny("GET", path, 404, "no_such_path",
                           f"no such path: {path}")
            except CLIENT_GONE:
                self.close_connection = True
            except FaceError as exc:
                self._deny_face_error("GET", path, exc)
            except Exception as exc:  # never leak a stack to the page
                self._fail(500, f"face error: {exc}")

        def _deny_face_error(self, method: str, path: str,
                             exc: FaceError):
            """A dispatch-level refusal (400/404/413/501) is a
            refused convening too: ledger it as `face_denied`
            with a reason class, then return the error."""
            reason = {400: "bad_request",
                      404: "no_such_endpoint",
                      413: "body_too_large",
                      501: "module_not_present"}.get(
                          exc.status, "refused_request")
            self._deny(method, path, exc.status, reason,
                       exc.message)

        def do_POST(self):
            parsed = urlparse(self.path)
            path = parsed.path
            query = parse_qs(parsed.query)
            try:
                if not self._check_host("POST", path):
                    return
                if not path.startswith("/api/"):
                    self._deny("POST", path, 404, "no_such_path",
                               f"no such path: {path}")
                    return
                if not origin_allowed(self.headers,
                                      self.headers.get("Host")):
                    self._deny("POST", path, 403,
                               "cross_origin_post",
                               "cross-origin POST refused")
                    return
                if not content_type_is_json(self.headers):
                    self._deny("POST", path, 415,
                               "content_type_not_json",
                               "POST requires Content-Type: "
                               "application/json")
                    return
                if not self._check_auth(query, "POST", path):
                    return
                body = self._read_body()
                status, payload = face.handle_api("POST", path, query, body)
                self._send_json(status, payload)
            except CLIENT_GONE:
                self.close_connection = True
            except FaceError as exc:
                self._deny_face_error("POST", path, exc)
            except Exception as exc:
                self._fail(500, f"face error: {exc}")

        # -- unsupported methods ---------------------------------------
        # BaseHTTPRequestHandler answers any method without a do_*
        # handler with a bare 501 that never reaches _deny — an
        # unledgered refusal (Chaum convening re-score of v1.6.0:
        # PUT/DELETE/PATCH/OPTIONS/HEAD/TRACE, 12/12 unledgered).
        # Every refused face request ledgers (rate-capped, see
        # ledger_denial), whatever its shape: route unsupported
        # methods through _deny with 405.
        def _deny_unsupported(self, method: str):
            path = urlparse(self.path).path
            face.ledger_denial(method, path, 405,
                               "method_not_allowed")
            if method == "HEAD":
                # HEAD responses carry no body; ledger first, then
                # headers only.
                try:
                    self.send_response(405)
                    self.send_header("Allow", "GET, POST")
                    self.send_header("Content-Length", "0")
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                except CLIENT_GONE:
                    self.close_connection = True
                return
            self._send_json(405, {"ok": False,
                                  "error": "method not allowed"})

        def do_PUT(self):
            self._deny_unsupported("PUT")

        def do_DELETE(self):
            self._deny_unsupported("DELETE")

        def do_PATCH(self):
            self._deny_unsupported("PATCH")

        def do_OPTIONS(self):
            self._deny_unsupported("OPTIONS")

        def do_HEAD(self):
            self._deny_unsupported("HEAD")

        def do_TRACE(self):
            self._deny_unsupported("TRACE")

        def send_error(self, code, message=None, explain=None):
            # Any method without a do_* handler (CONNECT, custom
            # verbs) reaches here as a bare 501 from the stdlib
            # dispatcher. Ledger it before the stdlib page goes
            # out, so no refusal shape escapes the record.
            if code == 501:
                method = getattr(self, "command", "") or "UNKNOWN"
                path = urlparse(getattr(self, "path", "") or "").path
                face.ledger_denial(method, path, 501,
                                   "method_not_allowed")
            try:
                super().send_error(code, message, explain)
            except CLIENT_GONE:
                self.close_connection = True

    return FaceHandler


# ---------------------------------------------------------------------------
# PWA bits
# ---------------------------------------------------------------------------

def manifest_payload() -> dict:
    return {
        "name": "RHI Mynd",
        "short_name": "Mynd",
        "start_url": "/",
        "display": "standalone",
        "background_color": "#101418",
        "theme_color": "#101418",
        "icons": [
            {"src": "/avatar.png", "sizes": "256x256",
             "type": "image/png", "purpose": "any"},
            {"src": "/icon.svg", "sizes": "any",
             "type": "image/svg+xml"},
        ],
    }


_AVATAR_PNG_CACHE: bytes | None = None


def avatar_png_bytes() -> bytes:
    """The embedded chain-brain avatar PNG (decoded once)."""
    global _AVATAR_PNG_CACHE
    if _AVATAR_PNG_CACHE is None:
        import base64

        _AVATAR_PNG_CACHE = base64.b64decode(AVATAR_PNG_B64)
    return _AVATAR_PNG_CACHE


def service_worker_js() -> str:
    """Service worker: NETWORK-FIRST shell (v2.0.3 field fix).
    Old worker was cache-first on "/" with a never-bumped
    cache name: browsers served a stale page (old JS, stale
    embedded token) against newer servers forever, panels
    stuck on Loading after upgrades. Now cache name carries
    the version, install skips waiting, activate purges old
    caches + claims clients, shell tries network first
    (cache is offline fallback only). API never cached."""
    return _SERVICE_WORKER_TEMPLATE.replace(
        "__VERSION__", __version__)


_SERVICE_WORKER_TEMPLATE = """// RHI Mynd face service worker v__VERSION__
// Network-first shell; API always live.
var CACHE = "mynd-face-shell-v__VERSION__";
var SHELL = ["/manifest.webmanifest", "/avatar.png", "/icon.svg"];
self.addEventListener("install", function (event) {
  self.skipWaiting();
  event.waitUntil(caches.open(CACHE).then(function (cache) {
    return cache.addAll(SHELL);
  }));
});
self.addEventListener("activate", function (event) {
  event.waitUntil(caches.keys().then(function (keys) {
    return Promise.all(keys.filter(function (k) {
      return k !== CACHE;
    }).map(function (k) { return caches.delete(k); }));
  }).then(function () { return self.clients.claim(); }));
});
self.addEventListener("fetch", function (event) {
  var url = new URL(event.request.url);
  if (url.pathname.indexOf("/api/") === 0) { return; }
  event.respondWith(fetch(event.request).then(function (resp) {
    var copy = resp.clone();
    caches.open(CACHE).then(function (cache) {
      cache.put(event.request, copy);
    });
    return resp;
  }).catch(function () {
    return caches.match(event.request);
  }));
});
"""

SERVICE_WORKER = service_worker_js()


def icon_svg(avatar: dict) -> str:
    glyph = avatar.get("glyph", "◆")
    color = avatar.get("color", "hsl(210, 55%, 45%)")
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
        '<rect width="100" height="100" rx="20" fill="#101418"/>'
        f'<circle cx="50" cy="50" r="34" fill="{color}"/>'
        f'<text x="50" y="63" font-size="36" text-anchor="middle" '
        f'fill="#ffffff">{glyph}</text></svg>'
    )


# ---------------------------------------------------------------------------
# The page (single inline document; zero external references)
# ---------------------------------------------------------------------------

def probe_mynd(port: int, host: str = LOOPBACK_HOST,
               timeout: float = 1.5, opener=None) -> dict | None:
    """Probe `host:port` for a running Mynd face (v1.5.2
    stale-server guard). Lives here so outbound network
    code stays inside the gated face module; it only ever
    talks to a loopback face status endpoint.

    Returns {"version": str|None, "status": dict} when the
    port serves a Mynd-shaped /api/status payload, else
    None (nothing listening, not Mynd, unreadable).
    `opener` is injectable for tests (url -> bytes)."""
    import urllib.request

    url = f"http://{host}:{port}/api/status"
    try:
        if opener is not None:
            raw = opener(url)
        else:
            with urllib.request.urlopen(url, timeout=timeout) as resp:
                raw = resp.read()
        data = json.loads(raw.decode("utf-8")
                          if isinstance(raw, bytes) else raw)
    except Exception:
        return None
    if not isinstance(data, dict):
        return None
    if "ledger_head" not in data and "fragments" not in data:
        return None
    return {"version": data.get("version"), "status": data}


def render_page(token: str | None = None) -> str:
    token_json = json.dumps(token or "")
    return (_PAGE.replace("__MYND_TOKEN__", token_json)
            .replace("__MYND_VERSION__", __version__))


_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>RHI Mynd</title>
<link rel="manifest" href="/manifest.webmanifest">
<link rel="icon" href="/avatar.png" type="image/png">
<style>
:root { --bg:#101418; --panel:#171d24; --panel2:#1d242e; --ink:#e8edf2;
  --dim:#9fb0c0; --accent:#6cb2e4; --good:#7fc97f; --warn:#e4c46c;
  --bad:#e47c6c; --line:#2a333f; }
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--ink);
  font-family:system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; line-height:1.55; }
header { display:flex; gap:16px; align-items:center; padding:18px 22px;
  border-bottom:1px solid var(--line); background:var(--panel); }
#avatar { width:64px; height:64px; border-radius:50%; flex:0 0 auto;
  position:relative; }
#avatar img { width:64px; height:64px; border-radius:50%; display:block;
  object-fit:cover; }
#avatar-glyph { position:absolute; right:-4px; bottom:-4px; width:26px;
  height:26px; border-radius:50%; display:flex; align-items:center;
  justify-content:center; font-size:14px; color:#fff; background:#3a4a5c;
  border:2px solid var(--panel); }
h1 { margin:0; font-size:28px; letter-spacing:.01em; font-family:Georgia, "Iowan Old Style", "Times New Roman", serif; font-weight:600; }
#whoami-line { color:var(--dim); margin-top:4px; max-width:70ch; }
.chips { margin-left:auto; display:flex; gap:8px; flex-wrap:wrap;
  justify-content:flex-end; }
.chip { background:var(--panel2); border:1px solid var(--line);
  border-radius:999px; padding:4px 12px; font-size:13px; color:var(--dim); }
.chip b { color:var(--ink); }
#error-banner { display:none; margin:14px 22px 0; padding:10px 14px;
  border:1px solid var(--bad); border-radius:8px; color:#ffd9d2;
  background:#2a1712; white-space:pre-wrap; }
main { display:grid; grid-template-columns:minmax(340px,1.9fr) minmax(280px,1fr);
  gap:16px; padding:18px 22px; align-items:start; }
@media (max-width:900px){ main { grid-template-columns:1fr; } }
.panel { background:var(--panel); border:1px solid var(--line);
  border-radius:12px; padding:16px; margin-bottom:16px; }
.panel h2 { margin:0 0 10px; font-size:15px; text-transform:uppercase;
  letter-spacing:.08em; color:var(--dim); }
#chat-log { display:flex; flex-direction:column; gap:12px;
  max-height:62vh; overflow-y:auto; padding-right:4px; }
.msg { border:1px solid var(--line); border-radius:10px; padding:10px 12px;
  background:var(--panel2); white-space:pre-wrap; }
.msg.user { align-self:flex-end; background:#3a2a18; max-width:85%; }
.msg.mynd { align-self:flex-start; max-width:95%; }
.claim { border-top:1px dashed var(--line); margin-top:8px; padding-top:8px;
  font-size:13px; color:var(--dim); }
.claim .src { color:var(--accent); word-break:break-all; }
.badge { display:inline-block; border:1px solid var(--line); border-radius:4px;
  padding:0 6px; margin-right:4px; font-size:11px; color:var(--dim); }
.badge.contested { color:var(--warn); border-color:var(--warn); }
.badge.canon { color:var(--good); border-color:var(--good); }
.uncertainty { margin-top:8px; font-size:13px; color:var(--warn); }
form.chat { display:flex; gap:8px; margin-top:12px; }
input[type=text], select, textarea { background:var(--bg); color:var(--ink);
  border:1px solid var(--line); border-radius:8px; padding:9px 10px; }
textarea { width:100%; font-family:inherit; font-size:14px; resize:vertical; }
.panel-note { display:none; margin-top:10px; padding:8px 10px;
  border-radius:8px; font-size:13px; white-space:pre-wrap; }
.panel-note.ok { display:block; border:1px solid var(--good); color:#d9f2d9;
  background:#12240f; }
.panel-note.err { display:block; border:1px solid var(--bad); color:#ffd9d2;
  background:#2a1712; }
.commitment { border:1px solid var(--line); border-radius:10px;
  padding:10px; margin-bottom:10px; background:var(--panel2); }
.commitment .row { display:flex; gap:8px; align-items:center; margin-top:8px;
  flex-wrap:wrap; }
.commitment .row label { font-size:13px; color:var(--dim);
  display:flex; gap:6px; align-items:center; }
.commitment .row input[type=text] { flex:1; min-width:160px; }
.commitment .cid { font-family:ui-monospace, monospace; font-size:12px;
  color:var(--dim); }
.badge.mech { color:var(--accent); border-color:var(--accent); }
.badge.archived { color:var(--warn); border-color:var(--warn); }
.frag { border-bottom:1px solid var(--line); padding:8px 0; font-size:14px; }
.frag .text { white-space:pre-wrap; word-break:break-word; }
.frag .meta { margin-top:4px; display:flex; gap:4px; flex-wrap:wrap;
  align-items:center; }
.frag .actions { margin-left:auto; display:flex; gap:6px; }
.inline-form { display:flex; gap:8px; margin-top:10px; flex-wrap:wrap; }
.inline-form input[type=text] { flex:1; min-width:140px; }
.dirty-note { color:var(--warn); font-size:12px; }
form.chat input { flex:1; }
button { background:var(--accent); color:#241708; border:0; border-radius:8px;
  padding:9px 14px; font-weight:600; cursor:pointer; }
button.secondary { background:var(--panel2); color:var(--ink);
  border:1px solid var(--line); font-weight:500; padding:5px 10px; }
button:disabled { opacity:.5; cursor:default; }
table { width:100%; border-collapse:collapse; font-size:13px; }
td, th { border-bottom:1px solid var(--line); padding:6px 4px;
  text-align:left; vertical-align:top; }
.kv { display:grid; grid-template-columns:auto 1fr; gap:4px 12px;
  font-size:14px; }
.kv dt { color:var(--dim); } .kv dd { margin:0; }
ul.plain { list-style:none; margin:0; padding:0; font-size:14px; }
ul.plain li { padding:5px 0; border-bottom:1px solid var(--line); }
.small { font-size:12px; color:var(--dim); }
.add-form { display:grid; grid-template-columns:1fr 1fr; gap:8px; margin-top:10px; }
.add-form input, .add-form select { width:100%; }
.add-form .wide { grid-column:1 / -1; }
.hash { font-family:ui-monospace, monospace; font-size:12px; color:var(--dim); }

#digest-hero { margin:18px 22px 0; padding:16px 20px; border:1px solid var(--line);
  border-radius:14px; background:linear-gradient(135deg,#2a2016,#201a16); }
#digest-hero h2 { margin:0 0 6px; font-size:13px; text-transform:uppercase;
  letter-spacing:.1em; color:var(--accent); }
#digest-text { font-family:Georgia, "Iowan Old Style", serif; font-size:17px; }
#learning-moments { margin-top:8px; display:flex; flex-direction:column; gap:4px; }
.learning-moment { font-size:13px; color:var(--good); }
#elicitation-card { display:none; margin-top:12px; border:1px solid var(--warn);
  border-radius:12px; padding:14px; background:#2a2110; }
#elicitation-card h3 { margin:0 0 6px; font-size:14px; color:var(--warn); }
details.panel > summary { cursor:pointer; font-size:15px; text-transform:uppercase;
  letter-spacing:.08em; color:var(--dim); list-style:none; }
details.panel > summary::-webkit-details-marker { display:none; }
details.panel > summary::after { content:" +"; color:var(--accent); }
details.panel[open] > summary::after { content:" \\2212"; }
#selfdiff-lines { font-size:14px; }
#selfdiff-lines li { padding:4px 0; }
</style>
</head>
<body>
<header>
  <div id="avatar">
    <img src="/avatar.png" alt="RHI Mynd — a brain built link by link from a chain">
    <span id="avatar-glyph" title="This instance's own mark">◆</span>
  </div>
  <div>
    <h1 id="mynd-name">Mynd</h1>
    <div id="whoami-line">Loading identity from the ledger…</div>
  </div>
  <div class="chips">
    <span class="chip">Mynd <b id="chip-version">v__MYND_VERSION__</b></span>
    <span class="chip">pulses <b id="chip-pulses">–</b></span>
    <span class="chip">canons <b id="chip-canons">–</b></span>
    <span class="chip">rebirths <b id="chip-rebirths">–</b></span>
    <span class="chip">ledger <b id="chip-ledger">–</b></span>
  </div>
</header>

<div id="error-banner" role="alert"></div>
<div id="catalog-banner" role="status" style="display:none; margin:14px 22px 0; padding:10px 14px; border:1px solid #2f6f4f; border-radius:8px; background:#12241b; color:#cfe8d8;">
  Catalog turned on so Mynd can search for answers — turn it off anytime in the Catalog panel.
  <button type="button" id="catalog-banner-dismiss" style="margin-left:10px;">Got it</button>
</div>


<section id="digest-hero" aria-label="Since we last spoke">
  <h2>Since we last spoke</h2>
  <div id="digest-text">Catching up from the ledger…</div>
  <div id="learning-moments"></div>
</section>

<main>
  <section>
    <div class="panel">
      <h2>Talk to Mynd</h2>
      <div id="chat-log"></div>
      <form class="chat" id="chat-form">
        <input type="text" id="chat-input" autocomplete="off"
               placeholder="Ask something — answers cite their sources, or abstain">
        <button type="submit" id="chat-send">Ask</button>
      </form>

      <div id="elicitation-card" role="status">
        <h3>Mynd is unsure — one question</h3>
        <p id="elicitation-question"></p>
        <div class="inline-form">
          <input type="text" id="elicitation-answer" autocomplete="off"
                 placeholder="Your answer — it enters the record as owner-stated">
          <button type="button" id="elicitation-send">Teach it</button>
          <button type="button" class="secondary" id="elicitation-dismiss">Not now</button>
        </div>
        <p class="small" id="elicitation-note"></p>
      </div>
      <p class="small">Answers are composed from Mynd's own record with
      citations. When nothing grounds an answer, Mynd says so and queues
      research instead of guessing.</p>
    </div>
    <div class="panel">
      <h2>Canons</h2>
      <ul class="plain" id="canon-list"><li class="small">Loading…</li></ul>
    </div>

    <div class="panel" id="selfdiff-panel">
      <h2>How I've changed</h2>
      <ul class="plain" id="selfdiff-lines"><li class="small">Loading…</li></ul>
      <p class="small">Plain words, straight from the ledger — every line
      traces to recorded events. Nothing here is invented narrative.</p>
    </div>
    <div class="panel" id="memory-panel">
      <h2>Memory</h2>
      <p class="small">Teach your Mynd something, browse what it
      holds, and judge its web claims: ratify a claim to make it
      canon-eligible, or reject it to archive it out of
      retrieval. Rejection never deletes — the record keeps
      everything, and corrections append.</p>
      <textarea id="teach-text" rows="3"
        placeholder="Teach Mynd something (stored as an owner input, in the ledger)"></textarea>
      <div class="inline-form">
        <button type="button" id="teach-btn">Teach</button>
        <input type="text" id="memory-filter" autocomplete="off"
               placeholder="Filter fragments by text…">
      </div>
      <div class="panel-note" id="memory-note" role="status"></div>
      <p class="small" id="memory-count">Loading…</p>
      <div id="memory-list"></div>
    </div>
  </section>

  <section>
    <details class="panel">
      <summary>Status</summary>
      <dl class="kv" id="status-kv"></dl>
    </details>
    <div class="panel" id="soul-panel">
      <h2>Soul</h2>
      <div id="soul-body"><p class="small">Loading…</p></div>
      <h2 style="margin-top:16px">Name</h2>
      <div class="inline-form">
        <input type="text" id="soul-name-input" autocomplete="off"
               placeholder="Give your Mynd a name">
        <button type="button" id="soul-name-set">Set name</button>
        <button type="button" class="secondary" id="soul-name-choose">Let it choose</button>
      </div>
      <h2 style="margin-top:16px">Commitments</h2>
      <p class="small">What this Mynd holds itself to. Mechanical
      commitments must name what enforces them in code; the rest
      are stated intentions. Edits replace the register and are
      ledgered with the new register's hash.</p>
      <div id="commitments-editor"><p class="small">Loading…</p></div>
      <div class="inline-form">
        <button type="button" class="secondary" id="commitment-add">Add commitment</button>
        <button type="button" id="commitments-save">Save commitments</button>
        <span class="dirty-note" id="commitments-dirty"></span>
      </div>
      <h2 style="margin-top:16px">Interlocutors</h2>
      <div id="soul-relationships"><p class="small">Loading…</p></div>
      <div class="inline-form">
        <input type="text" id="rel-handle" autocomplete="off" placeholder="Handle (e.g. bryan)">
        <input type="text" id="rel-note" autocomplete="off" placeholder="Note about them">
        <button type="button" id="rel-add">Add note</button>
      </div>
      <div class="panel-note" id="soul-note" role="status"></div>
      <h2 style="margin-top:16px">Preferences (from the record)</h2>
      <div id="soul-preferences"><p class="small">Loading…</p></div>
    </div>
    <details class="panel">
      <summary>Goals</summary>
      <ul class="plain" id="goal-list"><li class="small">Loading…</li></ul>
    </details>
    <details class="panel">
      <summary>Card catalog</summary>
      <div id="catalog-body"><p class="small">Loading…</p></div>
    </details>
    <details class="panel">
      <summary>Evidence register</summary>
      <div id="evidence-body"><p class="small">Loading…</p></div>
    </details>
  </section>
</main>

<script>
"use strict";
var TOKEN = __MYND_TOKEN__;
function api(path, options) {
  options = options || {};
  options.headers = options.headers || {};
  if (TOKEN) { options.headers["X-Mynd-Token"] = TOKEN; }
  if (options.body) { options.headers["Content-Type"] = "application/json"; }
  // Loading states must always resolve (v2.0.2 field fix):
  // a hung request used to leave every panel on "Loading…"
  // forever with no error. 20s abort -> visible error.
  var controller = ("AbortController" in window)
    ? new AbortController() : null;
  var timer = null;
  if (controller) {
    options.signal = controller.signal;
    timer = setTimeout(function () { controller.abort(); }, 20000);
  }
  return fetch(path, options).then(function (resp) {
    if (timer) { clearTimeout(timer); }
    return resp.json().catch(function () { return {ok:false, error:"unreadable response"}; })
      .then(function (data) {
        if (!resp.ok) {
          throw new Error((data && data.error) || ("request failed: " + resp.status));
        }
        return data;
      });
  }).catch(function (err) {
    if (timer) { clearTimeout(timer); }
    if (err && err.name === "AbortError") {
      throw new Error(path + " timed out — Mynd may be busy; " +
        "panels retry automatically.");
    }
    // v2.0.5: bare browser "Failed to fetch" named nothing.
    // Name the endpoint + likely cause; polls retry.
    throw new Error(path + " could not be reached (" +
      String(err && err.message ? err.message : err) +
      ") — Mynd may be busy or restarting; retrying.");
  });
}
var PANEL_NAMES = {"status-kv": "Status", "canon-list": "Canons",
  "goal-list": "Goals", "catalog-body": "Catalog",
  "soul-body": "Soul", "memory-count": "Memory"};
function panelError(id, err) {
  var node = document.getElementById(id);
  var name = PANEL_NAMES[id] || id;
  if (node) {
    node.textContent = "";
    var p = document.createElement("p");
    p.className = "small";
    p.textContent = name + " could not load: " +
      String(err && err.message ? err.message : err);
    node.appendChild(p);
  }
  // Background poll failures stay panel-local (v2.0.5): a
  // transient fetch failure used to raise a bare global
  // "Failed to fetch" banner over a working page.
}
function showError(err) {
  var banner = document.getElementById("error-banner");
  banner.textContent = String(err && err.message ? err.message : err);
  banner.style.display = "block";
}
function clearError() {
  document.getElementById("error-banner").style.display = "none";
}
function el(tag, cls, text) {
  var node = document.createElement(tag);
  if (cls) { node.className = cls; }
  if (text !== undefined) { node.textContent = text; }
  return node;
}
function badge(text, cls) {
  var b = el("span", "badge" + (cls ? " " + cls : ""), text);
  return b;
}

// ---- identity + status -------------------------------------------------
function loadWhoami() {
  return api("/api/whoami").then(function (w) {
    document.getElementById("mynd-name").textContent = w.name || "Mynd";
    document.getElementById("whoami-line").textContent = w.line || "";
    if (w.avatar) {
      var badge = document.getElementById("avatar-glyph");
      badge.textContent = w.avatar.glyph || "◆";
      badge.style.background = w.avatar.color || "#3a4a5c";
    }
  });
}
function loadStatus() {
  return api("/api/status").then(function (s) {
    document.getElementById("chip-pulses").textContent = s.pulses;
    document.getElementById("chip-canons").textContent = s.canons;
    document.getElementById("chip-rebirths").textContent = s.rebirths;
    document.getElementById("chip-ledger").textContent = s.ledger_entries + " entries";
    var kv = document.getElementById("status-kv");
    kv.textContent = "";
    function row(k, v) {
      kv.appendChild(el("dt", null, k));
      kv.appendChild(el("dd", null, String(v)));
    }
    row("Fragments", s.fragments);
    row("Patterns", s.patterns);
    row("Archived fragments", s.archived_fragments);
    if (s.oct) {
      row("Coherence C", Math.round(s.oct.C) + " / " + Math.round(s.oct.threshold));
      row("Collapsed", s.oct.collapsed ? "yes — rebuilding" : "no");
    }
    if (s.ledger_head) {
      row("Ledger head", "seq " + s.ledger_head.seq + " · " +
          String(s.ledger_head.hash).slice(0, 16) + "…");
    }
    if (s.research) {
      row("Open claims", s.research.claims + " (" + s.research.contested + " contested)");
      row("Canon-eligible", s.research.canon_eligible);
    }
    row("Catalog", s.catalog && s.catalog.available
        ? (s.catalog.enabled ? "enabled" : "installed, disabled")
        : "not in this build");
    if (s.version) {
      document.getElementById("chip-version").textContent = "v" + s.version;
      row("Version", "RHI Mynd v" + s.version);
    }
    if (s.app) {
      row("Background pulse", s.app.background
          ? "every " + s.app.pulse_interval_s + "s"
          : "off");
      row("Last pulse", s.app.last_pulse_at || "not yet");
      row("Goals executed (background)", s.app.goals_executed || 0);
    }
    var cb = document.getElementById("catalog-banner");
    if (cb) {
      cb.style.display = (s.catalog && s.catalog.migrated_on
        && !window._catalogBannerDismissed) ? "block" : "none";
    }
    renderEvidence(s.evidence);
  });
}
function renderEvidence(ev) {
  var body = document.getElementById("evidence-body");
  body.textContent = "";
  if (!ev || !ev.available) {
    body.appendChild(el("p", "small",
      "Register not found beside this install" +
      (ev && ev.note ? " (" + ev.note + ")" : "") + "."));
    return;
  }
  var kv = el("dl", "kv");
  function row(k, v) {
    kv.appendChild(el("dt", null, k));
    kv.appendChild(el("dd", null, String(v)));
  }
  row("Claims tracked", ev.total);
  row("Demonstrated", ev.by_status.demonstrated);
  row("Planned", ev.by_status.planned);
  row("Open defects", ev.by_status.open_defect);
  row("Not claimed", ev.by_status.not_claimed);
  if (ev.last_reviewed) { row("Last reviewed", ev.last_reviewed); }
  body.appendChild(kv);
}
function loadCanons() {
  return api("/api/canons").then(function (data) {
    var list = document.getElementById("canon-list");
    list.textContent = "";
    if (!data.canons.length) {
      list.appendChild(el("li", "small",
        "No canons yet — canons are ideas that survive resets."));
      return;
    }
    data.canons.forEach(function (c) {
      var li = el("li");
      li.appendChild(el("span", "hash", "[" + String(c.hash).slice(0, 12) + "] "));
      li.appendChild(document.createTextNode(c.text + " "));
      li.appendChild(badge("survivals " + c.survivals, "canon"));
      if (c.provisional) { li.appendChild(badge("provisional")); }
      if (c.stale) { li.appendChild(badge("stale", "contested")); }
      if (c.source) {
        var s = el("div", "small", "source: " + c.source);
        li.appendChild(s);
      }
      list.appendChild(li);
    });
  });
}
function loadGoals() {
  return api("/api/goals").then(function (data) {
    var list = document.getElementById("goal-list");
    list.textContent = "";
    var any = false;
    (data.soar_goals || []).forEach(function (g) {
      any = true;
      list.appendChild(el("li", null,
        "[" + g.id + "] " + g.kind + " → " + g.target +
        " (priority " + g.priority + ")"));
    });
    (data.research_goals || []).forEach(function (g) {
      any = true;
      var state = g.state || g.status;
      var extra = "";
      if (state === "waiting-on-catalog") { extra = " — waiting on catalog"; }
      if (state === "executed") {
        extra = " — done, " + (g.result_claims || 0) + " claim(s)";
      }
      if (g.attempts) { extra += " · attempts " + g.attempts; }
      list.appendChild(el("li", null,
        "research [" + g.id + "] " + state + ": " + g.topic +
        " (" + g.trigger + ")" + extra));
    });
    if (!any) {
      list.appendChild(el("li", "small", "No active goals."));
    }
  });
}

// ---- catalog management --------------------------------------------------
function catalogPost(path, payload) {
  return api(path, {method: "POST", body: JSON.stringify(payload)})
    .then(function () { clearError(); return loadCatalog(); })
    .catch(showError);
}
function loadCatalog() {
  return api("/api/catalog").then(function (cat) {
    var body = document.getElementById("catalog-body");
    body.textContent = "";
    if (!cat.available) {
      body.appendChild(el("p", "small",
        "The card catalog is not present in this build yet. " +
        "When it lands, sources and their activity appear here."));
      renderCatalogActivity(body, cat.activity);
      return;
    }
    body.appendChild(el("p", "small", cat.enabled
      ? "Catalog enabled — Mynd may consult these sources on its own initiative."
      : "Catalog installed but disabled (owner switch: catalog.enabled)."));
    var globalRow = el("p", "small");
    var globalToggle = document.createElement("input");
    globalToggle.type = "checkbox";
    globalToggle.checked = !!cat.enabled;
    globalToggle.addEventListener("change", function () {
      catalogPost("/api/catalog/global", {enabled: globalToggle.checked});
    });
    globalRow.appendChild(globalToggle);
    globalRow.appendChild(document.createTextNode(
      " Consult catalog sources (global owner switch)"));
    body.appendChild(globalRow);
    if (cat.summary && cat.summary.entries !== undefined) {
      body.appendChild(el("p", "small",
        cat.summary.enabled_entries + " of " + cat.summary.entries +
        " sources enabled" +
        (cat.summary.proposals_pending
          ? " · " + cat.summary.proposals_pending + " proposal(s) pending"
          : "")));
    }
    if (cat.summary && cat.summary.last_lookup) {
      var ll = cat.summary.last_lookup;
      body.appendChild(el("p", "small",
        "Last lookup " + (ll.attempted_at || "") + ": " +
        (ll.routes || []).length + " source(s) routed, " +
        ll.fetches_ok + " fetched, " + ll.fetches_failed +
        " failed" +
        (ll.first_error ? " — first error: " + ll.first_error : "")));
    }
    var table = el("table");
    var head = el("tr");
    ["Source", "Tier", "Publisher", "On", ""].forEach(function (h) {
      head.appendChild(el("th", null, h));
    });
    table.appendChild(head);
    (cat.sources || []).forEach(function (src) {
      var tr = el("tr");
      var nameCell = el("td");
      nameCell.appendChild(document.createTextNode(src.name || src.id));
      if (src.seed) { nameCell.appendChild(document.createTextNode(" ")); nameCell.appendChild(badge("seed")); }
      var domains = (src.domains || []).join(", ");
      var meta = domains || [src.category, src.host].filter(Boolean).join(" · ");
      if (meta) { nameCell.appendChild(el("div", "small", meta)); }
      tr.appendChild(nameCell);
      tr.appendChild(el("td", null, src.trust_tier || "–"));
      tr.appendChild(el("td", null, src.publisher_type || "–"));
      var toggleCell = el("td");
      var toggle = document.createElement("input");
      toggle.type = "checkbox";
      toggle.checked = !!src.enabled;
      toggle.title = "Enable or disable this source";
      toggle.addEventListener("change", function () {
        catalogPost("/api/catalog/enabled", {id: src.id, enabled: toggle.checked});
      });
      toggleCell.appendChild(toggle);
      tr.appendChild(toggleCell);
      var removeCell = el("td");
      var removeBtn = el("button", "secondary", "Remove");
      removeBtn.title = src.seed
        ? "Seed source: removal is a disable override; re-enable any time with the toggle"
        : "Remove this source";
      removeBtn.addEventListener("click", function () {
        catalogPost("/api/catalog/remove", {id: src.id});
      });
      removeCell.appendChild(removeBtn);
      tr.appendChild(removeCell);
      table.appendChild(tr);
    });
    body.appendChild(table);
    body.appendChild(buildAddForm());
    renderCatalogActivity(body, cat.activity);
  });
}
function buildAddForm() {
  var form = el("form", "add-form");
  function field(placeholder, name, wide) {
    var input = document.createElement("input");
    input.type = "text"; input.name = name; input.placeholder = placeholder;
    if (wide) { input.className = "wide"; }
    return input;
  }
  function select(name, values) {
    var sel = document.createElement("select");
    sel.name = name;
    values.forEach(function (v) {
      var opt = document.createElement("option");
      opt.value = v; opt.textContent = v; sel.appendChild(opt);
    });
    return sel;
  }
  form.appendChild(field("Name (e.g. Example Archive)", "name"));
  form.appendChild(field("URL template with {query}", "url_template"));
  form.appendChild(field("Domains, comma-separated (e.g. history, science)", "domains", true));
  form.appendChild(field("Keywords, comma-separated (optional)", "keywords", true));
  form.appendChild(select("category",
    ["reference", "scholarly", "books_history", "news",
     "primary_government", "earth_space_life", "code_tech",
     "culture_practical"]));
  form.appendChild(select("response_format", ["json", "rss", "text"]));
  form.appendChild(select("trust_tier",
    ["reference", "scholarly", "primary_data", "news", "community"]));
  form.appendChild(select("publisher_type",
    ["independent", "academic", "primary", "community", "corporate", "state"]));
  var submit = el("button", "wide", "Add source");
  submit.type = "submit";
  form.appendChild(submit);
  form.addEventListener("submit", function (event) {
    event.preventDefault();
    var data = new FormData(form);
    catalogPost("/api/catalog/add", {
      name: data.get("name"),
      url_template: data.get("url_template"),
      domains: data.get("domains"),
      keywords: data.get("keywords"),
      category: data.get("category"),
      response_format: data.get("response_format"),
      trust_tier: data.get("trust_tier"),
      publisher_type: data.get("publisher_type")
    }).then(function () { form.reset(); });
  });
  return form;
}
function renderCatalogActivity(body, activity) {
  if (!activity || !activity.length) { return; }
  body.appendChild(el("h2", null, "Recent activity"));
  var list = el("ul", "plain");
  activity.slice().reverse().forEach(function (ev) {
    list.appendChild(el("li", "small",
      "#" + ev.seq + " " + ev.event + " — " +
      JSON.stringify(ev.data).slice(0, 140)));
  });
  body.appendChild(list);
}

// ---- panel feedback ------------------------------------------------------------
function panelNote(id, text, ok) {
  var note = document.getElementById(id);
  if (!note) { return; }
  note.textContent = text;
  note.className = "panel-note " + (ok ? "ok" : "err");
}
function panelFail(id) {
  return function (err) {
    panelNote(id, String(err && err.message ? err.message : err), false);
    showError(err);
  };
}

// ---- soul editing ----------------------------------------------------------------
var commitmentsDirty = false;
function setCommitmentsDirty(dirty) {
  commitmentsDirty = dirty;
  document.getElementById("commitments-dirty").textContent =
    dirty ? "unsaved changes — polling paused for this editor" : "";
  document.getElementById("commitments-save").disabled = !dirty;
}
function renderCommitments(commitments) {
  var editor = document.getElementById("commitments-editor");
  editor.textContent = "";
  (commitments || []).forEach(function (c) {
    editor.appendChild(commitmentRow(c));
  });
  if (!editor.children.length) {
    editor.appendChild(el("p", "small", "No commitments yet."));
  }
}
function commitmentRow(c) {
  var row = el("div", "commitment");
  row.dataset.cid = c.id || "";
  var head = el("div", "row");
  head.style.marginTop = "0";
  head.appendChild(el("span", "cid", c.id || "(new)"));
  head.appendChild(badge(c.mechanical ? "mechanical" : "stated intention",
                         c.mechanical ? "mech" : ""));
  var remove = el("button", "secondary", "Remove");
  remove.type = "button";
  remove.style.marginLeft = "auto";
  remove.addEventListener("click", function () {
    row.remove();
    setCommitmentsDirty(true);
  });
  head.appendChild(remove);
  row.appendChild(head);
  var text = document.createElement("textarea");
  text.rows = 2;
  text.value = c.text || "";
  text.placeholder = "Commitment text";
  text.className = "commitment-text";
  row.appendChild(text);
  var controls = el("div", "row");
  var label = el("label");
  var mech = document.createElement("input");
  mech.type = "checkbox";
  mech.className = "commitment-mechanical";
  mech.checked = !!c.mechanical;
  label.appendChild(mech);
  label.appendChild(document.createTextNode("mechanical (enforced in code)"));
  controls.appendChild(label);
  var enforcement = document.createElement("input");
  enforcement.type = "text";
  enforcement.className = "commitment-enforcement";
  enforcement.value = c.enforcement || "";
  enforcement.placeholder = "What enforces it? (required when mechanical)";
  enforcement.disabled = !mech.checked;
  mech.addEventListener("change", function () {
    enforcement.disabled = !mech.checked;
  });
  controls.appendChild(enforcement);
  row.appendChild(controls);
  return row;
}
function collectCommitments() {
  var rows = document.querySelectorAll("#commitments-editor .commitment");
  var out = [];
  rows.forEach(function (row) {
    var item = {
      text: row.querySelector(".commitment-text").value,
      mechanical: row.querySelector(".commitment-mechanical").checked,
      enforcement: row.querySelector(".commitment-enforcement").value || null
    };
    if (row.dataset.cid) { item.id = row.dataset.cid; }
    out.push(item);
  });
  return out;
}
function renderSoul(soul) {
  var body = document.getElementById("soul-body");
  body.textContent = "";
  if (!soul || !soul.available) {
    body.appendChild(el("p", "small",
      "The soul module is not present in this build" +
      (soul && soul.note ? " (" + soul.note + ")" : "") + "."));
    document.getElementById("commitments-editor").textContent = "";
    document.getElementById("commitments-editor")
      .appendChild(el("p", "small", "Soul editing unavailable."));
    document.getElementById("soul-relationships").textContent = "";
    document.getElementById("soul-preferences").textContent = "";
    return;
  }
  var kv = el("dl", "kv");
  function row(k, v) {
    kv.appendChild(el("dt", null, k));
    kv.appendChild(el("dd", null, String(v)));
  }
  row("Name", soul.name + " (" + soul.name_basis + ")");
  var origin = soul.origin || {};
  if (origin.instance_id) {
    row("Instance", String(origin.instance_id).slice(0, 12) + "…");
  }
  if (origin.created_at) { row("Created", origin.created_at); }
  row("Lineage", origin.parent_instance_id
      ? "child of " + String(origin.parent_instance_id).slice(0, 12) + "…"
      : "founding instance");
  row("Children", origin.children_count || 0);
  if (soul.commitments_sha256) {
    row("Commitments register",
        String(soul.commitments_sha256).slice(0, 12) + "…");
  }
  body.appendChild(kv);
  // The editor is the one place polling must not clobber: while
  // it holds unsaved edits, leave it exactly as the owner left it.
  if (!commitmentsDirty) {
    renderCommitments(soul.commitments);
  }
  renderRelationships(soul.interlocutors || soul.relationships);
  renderPreferences(soul.preferences);
}
function renderRelationships(relationships) {
  var box = document.getElementById("soul-relationships");
  box.textContent = "";
  if (!relationships || !relationships.length) {
    box.appendChild(el("p", "small",
      "No one in the record yet — interlocutor records derive from " +
      "ledger interactions and owner notes, never invented."));
    return;
  }
  var list = el("ul", "plain");
  relationships.forEach(function (r) {
    var li = el("li");
    li.appendChild(document.createTextNode(r.handle + " "));
    li.appendChild(badge(r.interaction_count + " interactions"));
    li.appendChild(badge(r.basis || "interactions"));
    (r.notes || []).forEach(function (n) {
      li.appendChild(el("div", "small", "“" + n.note + "”"));
    });
    list.appendChild(li);
  });
  box.appendChild(list);
}
function renderPreferences(prefs) {
  var box = document.getElementById("soul-preferences");
  box.textContent = "";
  prefs = prefs || {};
  var topics = prefs.top_topics || [];
  if (topics.length) {
    var p = el("p", "small", "Topics fed most: ");
    topics.slice(0, 8).forEach(function (t) {
      p.appendChild(badge(t.topic));
    });
    box.appendChild(p);
  }
  var sources = prefs.trusted_sources || [];
  if (sources.length) {
    var list = el("ul", "plain");
    sources.forEach(function (s) {
      list.appendChild(el("li", "small",
        s.domain + " — " + s.corroborated + " corroborated, " +
        s.contested + " contested, " + s.claims + " claims"));
    });
    box.appendChild(list);
  }
  if (!topics.length && !sources.length) {
    box.appendChild(el("p", "small",
      "Nothing yet — preferences are statistics over the record, " +
      "and the record is young."));
  }
}
function loadSoul() {
  return api("/api/soul").then(renderSoul);
}
function soulPost(path, payload, doneMessage) {
  return api(path, {method: "POST", body: JSON.stringify(payload)})
    .then(function (data) {
      clearError();
      panelNote("soul-note", doneMessage, true);
      if (data.soul) { renderSoul(data.soul); }
      loadWhoami().catch(showError);
      return data;
    })
    .catch(panelFail("soul-note"));
}
document.getElementById("soul-name-set").addEventListener("click", function () {
  var input = document.getElementById("soul-name-input");
  var name = input.value.trim();
  if (!name) { panelNote("soul-note", "Type a name first.", false); return; }
  soulPost("/api/soul/name", {name: name},
           "Name set to “" + name + "” (ledgered).")
    .then(function () { input.value = ""; });
});
document.getElementById("soul-name-choose").addEventListener("click", function () {
  soulPost("/api/soul/choose-name", {},
           "The naming ritual ran — the pick and its seed are in the ledger.")
    .then(function (data) {
      if (data && data.result) {
        panelNote("soul-note",
          "It chose “" + data.result.name + "” (pool index " +
          data.result.pool_index + ", recomputable from the ledger).", true);
      }
    });
});
document.getElementById("commitments-editor")
  .addEventListener("input", function () { setCommitmentsDirty(true); });
document.getElementById("commitments-editor")
  .addEventListener("change", function () { setCommitmentsDirty(true); });
document.getElementById("commitment-add").addEventListener("click", function () {
  var editor = document.getElementById("commitments-editor");
  var placeholder = editor.querySelector("p.small");
  if (placeholder) { placeholder.remove(); }
  editor.appendChild(commitmentRow(
    {id: "", text: "", mechanical: false, enforcement: ""}));
  setCommitmentsDirty(true);
});
document.getElementById("commitments-save").addEventListener("click", function () {
  var commitments = collectCommitments();
  api("/api/soul/commitments",
      {method: "POST", body: JSON.stringify({commitments: commitments})})
    .then(function (data) {
      clearError();
      setCommitmentsDirty(false);
      panelNote("soul-note",
        "Commitments saved (" + commitments.length +
        " in the register; hash ledgered).", true);
      if (data.soul) { renderSoul(data.soul); }
    })
    .catch(panelFail("soul-note"));
});
document.getElementById("rel-add").addEventListener("click", function () {
  var handle = document.getElementById("rel-handle").value.trim();
  var note = document.getElementById("rel-note").value.trim();
  if (!handle || !note) {
    panelNote("soul-note", "A note needs both a handle and text.", false);
    return;
  }
  soulPost("/api/soul/relationship-note", {handle: handle, note: note},
           "Note about “" + handle + "” recorded in the ledger.")
    .then(function () {
      document.getElementById("rel-note").value = "";
    });
});

// ---- memory editing ----------------------------------------------------------------
function renderMemory(data) {
  var count = document.getElementById("memory-count");
  count.textContent = "Showing " + data.returned + " of " + data.matched +
    " matching fragments (" + data.total + " in the record, " +
    "archived included).";
  var list = document.getElementById("memory-list");
  list.textContent = "";
  if (!data.fragments.length) {
    list.appendChild(el("p", "small",
      data.query ? "No fragments match that filter."
                 : "No fragments yet — teach Mynd something above."));
    return;
  }
  data.fragments.forEach(function (f) {
    var item = el("div", "frag");
    item.appendChild(el("div", "text", f.text +
      (f.text_len > f.text.length ? "…" : "")));
    var meta = el("div", "meta");
    meta.appendChild(el("span", "hash", "[" + f.short_id + "]"));
    meta.appendChild(badge(f.tier || "memory"));
    if (f.canon) { meta.appendChild(badge("canon", "canon")); }
    if (f.canon_provisional) { meta.appendChild(badge("provisional")); }
    if (f.contested) { meta.appendChild(badge("contested", "contested")); }
    if (f.stale) { meta.appendChild(badge("stale", "contested")); }
    if (f.archived) { meta.appendChild(badge("archived", "archived")); }
    if (f.domain) { meta.appendChild(badge(f.domain)); }
    meta.appendChild(badge("used ×" + f.used_survivals));
    meta.appendChild(badge("seen ×" + f.count));
    if (f.tier === "claim") {
      var actions = el("span", "actions");
      var ratify = el("button", "secondary", "Ratify");
      ratify.type = "button";
      ratify.title = "Owner-ratify: make this claim canon-eligible";
      ratify.addEventListener("click", function () {
        memoryPost("/api/memory/ratify", f.hash,
                   "Claim ratified — canon-eligible by owner judgment.");
      });
      var reject = el("button", "secondary", "Reject");
      reject.type = "button";
      reject.title = "Owner-reject: archive out of retrieval (never deleted)";
      reject.addEventListener("click", function () {
        memoryPost("/api/memory/reject", f.hash,
                   "Claim rejected and archived — kept in the record, out of retrieval.");
      });
      actions.appendChild(ratify);
      actions.appendChild(reject);
      meta.appendChild(actions);
    }
    item.appendChild(meta);
    if (f.source) {
      item.appendChild(el("div", "small", "source: " + f.source));
    }
    if (f.learned_from && f.learned_from.length) {
      item.appendChild(el("div", "small",
        "learned from: " + f.learned_from.join(", ") +
        (f.learned_at ? " (" + f.learned_at.slice(0, 10) + ")" : "")));
    }
    list.appendChild(item);
  });
}
function loadMemory() {
  var q = document.getElementById("memory-filter").value.trim();
  var path = "/api/memory" + (q ? "?q=" + encodeURIComponent(q) : "");
  return api(path).then(renderMemory);
}
function memoryPost(path, hash, doneMessage) {
  return api(path, {method: "POST",
                    body: JSON.stringify({fragment_id: hash})})
    .then(function () {
      clearError();
      panelNote("memory-note", doneMessage, true);
      return loadMemory();
    })
    .catch(panelFail("memory-note"));
}
var memoryFilterTimer = null;
document.getElementById("memory-filter")
  .addEventListener("input", function () {
    clearTimeout(memoryFilterTimer);
    memoryFilterTimer = setTimeout(function () {
      loadMemory().catch(showError);
    }, 300);
  });
document.getElementById("teach-btn").addEventListener("click", function () {
  var box = document.getElementById("teach-text");
  var text = box.value.trim();
  if (!text) {
    panelNote("memory-note", "Write something to teach first.", false);
    return;
  }
  var btn = document.getElementById("teach-btn");
  btn.disabled = true;
  api("/api/memory/teach", {method: "POST", body: JSON.stringify({text: text})})
    .then(function (data) {
      clearError();
      panelNote("memory-note",
        "Taught — stored as an owner input" +
        (data.fragment ? " [" + data.fragment.short_id + "]" : "") +
        " and run through a pulse cycle.", true);
      box.value = "";
      loadMemory().catch(showError);
      refresh();
    })
    .catch(panelFail("memory-note"))
    .then(function () { btn.disabled = false; });
});

// ---- chat ------------------------------------------------------------------
function addMessage(text, who) {
  var log = document.getElementById("chat-log");
  var msg = el("div", "msg " + who, text);
  log.appendChild(msg);
  log.scrollTop = log.scrollHeight;
  return msg;
}
function renderAnswer(data) {
  var msg = addMessage(data.answer, "mynd");
  (data.claims || []).forEach(function (claim, i) {
    var box = el("div", "claim");
    box.appendChild(document.createTextNode("[" + (i + 1) + "] "));
    var src = el("span", "src", claim.source || "memory");
    box.appendChild(src);
    box.appendChild(document.createTextNode(" "));
    box.appendChild(badge(claim.tier || "memory"));
    if (claim.canon) { box.appendChild(badge("canon", "canon")); }
    if (claim.contested) { box.appendChild(badge("contested", "contested")); }
    if (claim.stale) { box.appendChild(badge("stale", "contested")); }
    var corr = claim.corroboration || {count: 0, by: []};
    box.appendChild(badge("corroborated ×" + corr.count));
    if (corr.by && corr.by.length) {
      box.appendChild(el("div", "small", "also: " + corr.by.join(", ")));
    }
    if (claim.learned_from && claim.learned_from.length) {
      box.appendChild(el("div", "small",
        "learned from: " + claim.learned_from.join(", ") +
        (claim.learned_at ? " (" + claim.learned_at.slice(0, 10) + ")" : "")));
    }
    if (claim.answers_question === false) {
      box.appendChild(badge("related — does not answer", "contested"));
    }
    msg.appendChild(box);
  });
  if (data.uncertainty) {
    msg.appendChild(el("div", "uncertainty", data.uncertainty));
  }
  if (data.catalog_note) {
    msg.appendChild(el("div", "small", data.catalog_note));
  }
  if (data.research_goal_id !== null && data.research_goal_id !== undefined) {
    msg.appendChild(el("div", "small",
      "Research goal #" + data.research_goal_id + " queued." +
      (data.research_goal_waiting_on === "catalog"
        ? " Waiting on the catalog — it cannot run while searching is off."
        : "")));
  }
  if (data.searched_for) {
    msg.appendChild(el("div", "small",
      'Searched for: "' + data.searched_for + '"'));
  }
  if (data.catalog_off) {
    var btn = el("button", null, "Turn catalog on and search");
    btn.type = "button";
    btn.addEventListener("click", function () {
      btn.disabled = true;
      api("/api/catalog/global", {method: "POST",
          body: JSON.stringify({enabled: true})})
        .then(function () {
          return api("/api/chat", {method: "POST",
            body: JSON.stringify({question: data.question})});
        })
        .then(function (again) {
          clearError(); renderAnswer(again); refresh();
        })
        .catch(showError)
        .then(function () { btn.disabled = false; });
    });
    msg.appendChild(btn);
  }
  var log = document.getElementById("chat-log");
  log.scrollTop = log.scrollHeight;
}
document.getElementById("chat-form").addEventListener("submit", function (event) {
  event.preventDefault();
  var input = document.getElementById("chat-input");
  var send = document.getElementById("chat-send");
  var question = input.value.trim();
  if (!question) { return; }
  addMessage(question, "user");
  input.value = "";
  send.disabled = true;
  api("/api/chat", {method: "POST", body: JSON.stringify({question: question})})
    .then(function (data) { clearError(); renderAnswer(data); showElicitation(data.elicitation || null); refresh(); loadSelfDiff(); })
    .catch(showError)
    .then(function () { send.disabled = false; input.focus(); });
});


// ---- 2.0: digest hero, self-diff, elicitation -------------------------------
var _elicitation = null;
function loadDigest() {
  return api("/api/digest").then(function (d) {
    var sentences = ((d && d.sentences) || []).map(function (x) {
      return x.text || '';
    }).filter(Boolean);
    var host = document.getElementById("digest-text");
    host.innerHTML = "";
    if (!sentences.length) {
      host.textContent =
        "Nothing new since we last spoke — the record is quiet.";
    } else {
      // v2.0.5: cap the wall — first 8, rest behind expand.
      host.appendChild(el("div", null,
        sentences.slice(0, 8).join(" ")));
      if (sentences.length > 8) {
        var det = document.createElement("details");
        var sum = document.createElement("summary");
        sum.textContent = "Show " + (sentences.length - 8) +
          " more";
        det.appendChild(sum);
        det.appendChild(el("div", null,
          sentences.slice(8).join(" ")));
        host.appendChild(det);
      }
    }
    var box = document.getElementById("learning-moments");
    box.innerHTML = "";
    ((d && d.learning) || []).slice(0, 5).forEach(function (item) {
      var line = item.text || item.summary || item.line || "";
      if (line) { box.appendChild(el("div", "learning-moment", "Learned: " + line)); }
    });
  }).catch(function () {
    document.getElementById("digest-text").textContent =
      "Digest unavailable right now.";
  });
}
function loadSelfDiff() {
  return api("/api/self-diff").then(function (d) {
    var list = document.getElementById("selfdiff-lines");
    list.innerHTML = "";
    var lines = (d && d.lines) || [];
    if (!lines.length) {
      list.appendChild(el("li", "small", "No recorded change in this span."));
    }
    lines.forEach(function (line) { list.appendChild(el("li", null, line)); });
  }).catch(function (err) {
    var list = document.getElementById("selfdiff-lines");
    list.innerHTML = "";
    list.appendChild(el("li", "small",
      "Could not load: " + String(err && err.message ? err.message : err)));
  });
}
function showElicitation(e) {
  _elicitation = e || null;
  var card = document.getElementById("elicitation-card");
  if (!e) { card.style.display = "none"; return; }
  document.getElementById("elicitation-question").textContent =
    e.text || e.question || "";
  document.getElementById("elicitation-note").textContent = "";
  card.style.display = "block";
}
document.getElementById("elicitation-send").addEventListener("click", function () {
  var input = document.getElementById("elicitation-answer");
  var answer = input.value.trim();
  if (!answer || !_elicitation) { return; }
  api("/api/elicitation/answer", {method: "POST",
      body: JSON.stringify({key: _elicitation.key || null,
        question: _elicitation.question || null, answer: answer})})
    .then(function (data) {
      clearError();
      document.getElementById("elicitation-note").textContent =
        "Learned — entered the record as owner-stated (ledger seq " +
        ((data && data.ledger_seq) || "?") + ").";
      input.value = "";
      showElicitation(null);
      refresh(); loadDigest(); loadSelfDiff();
    }).catch(showError);
});
document.getElementById("elicitation-dismiss").addEventListener("click", function () {
  if (_elicitation) {
    api("/api/elicitation/dismiss", {method: "POST",
        body: JSON.stringify({key: _elicitation.key || null,
          question: _elicitation.question || null})}).catch(function () {});
  }
  showElicitation(null);
});

// ---- boot + polling ----------------------------------------------------------
document.getElementById("catalog-banner-dismiss")
  .addEventListener("click", function () {
    window._catalogBannerDismissed = true;
    document.getElementById("catalog-banner").style.display = "none";
  });
var _refreshing = false;
function refresh() {
  // Never pile polls onto a busy server (v2.0.2): one cycle
  // at a time; the next interval retries.
  if (_refreshing) { return; }
  _refreshing = true;
  Promise.allSettled([
    loadStatus().catch(function (e) { panelError("status-kv", e); }),
    loadCanons().catch(function (e) { panelError("canon-list", e); }),
    loadGoals().catch(function (e) { panelError("goal-list", e); }),
    loadCatalog().catch(function (e) { panelError("catalog-body", e); }),
    loadSoul().catch(function (e) { panelError("soul-body", e); }),
    loadMemory().catch(function (e) { panelError("memory-count", e); })
  ]).then(function (results) {
    _refreshing = false;
    if (results.some(function (r) { return r.status === 'fulfilled'; })) {
      clearError();
    }
  });
}
// Identity must not gate the panels (v2.0.2): a slow whoami
// used to freeze every panel behind it.
loadWhoami().catch(function (err) {
  document.getElementById("whoami-line").textContent =
    "Identity unavailable: " +
    String(err && err.message ? err.message : err);
  showError(err);
});
refresh();
loadDigest();
loadSelfDiff();
setInterval(refresh, 5000);
if ("serviceWorker" in navigator) {
  // v2.0.3: when a new worker takes over (upgrade), reload
  // once so a stale cached shell never lingers.
  var _swReloaded = false;
  navigator.serviceWorker.addEventListener("controllerchange",
    function () {
      if (!_swReloaded) { _swReloaded = true; location.reload(); }
    });
  navigator.serviceWorker.register("/sw.js").then(function (reg) {
    if (reg && reg.update) { reg.update().catch(function () {}); }
  }).catch(function () {});
}
</script>
</body>
</html>
"""
