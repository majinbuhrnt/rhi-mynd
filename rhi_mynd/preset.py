# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Local-mind pairing preset — Ollama detection + config preset.

v0.8.0 spec section 5. ``mynd start`` may probe a loopback Ollama
server (only interactively or with ``--detect``); if one answers,
the owner is offered the "local mind" preset: language organ ->
Ollama (owner-picked model), embeddings -> Ollama, research organ
enabled with budgets. The preset is *config values only* — no
hidden behavior, no code paths that exist only under the preset.
Declining leaves the v0.7.0 defaults untouched.

Detection is a single GET to ``{base_url}/api/tags`` with a short
timeout, loopback by default. The probe itself lives in
``language.py`` (``detect_ollama``) — one of the gated network
modules — so this module stays network-free. It runs only when
the owner asks (start interactively / ``--detect``); nothing
here probes the network on its own. Tests use a fake loopback
server.

Stdlib only.
"""

from __future__ import annotations

from .language import DEFAULT_OLLAMA_BASE_URL, detect_ollama

__all__ = ["DEFAULT_OLLAMA_BASE_URL", "PRESET_NAME", "detect_ollama",
           "local_mind_preset", "apply_preset", "preset_summary"]

PRESET_NAME = "local_mind"


def local_mind_preset(model: str, base_url: str = DEFAULT_OLLAMA_BASE_URL,
                      models: list[str] | None = None) -> dict:
    """The local-mind config patch for an owner-picked model.

    Embeddings prefer an embed-named model from the server's list
    when one exists; otherwise they point at the picked model and
    the embedding service's hash fallback covers servers that
    cannot embed with it (fallback is ledgered, never silent).
    """
    embed_model = model
    for candidate in models or []:
        if "embed" in candidate.lower():
            embed_model = candidate
            break
    return {
        "preset": PRESET_NAME,
        "language": {
            "enabled": True,
            "provider": "ollama",
            "model": model,
            "base_url": base_url,
            "allowed_hosts": ["localhost", "127.0.0.1"],
        },
        "embedder": "ollama",
        "embed_model": embed_model,
        "research": {
            "enabled": True,
            "max_fetches_per_pulse": 3,
            "max_fetches_per_day": 20,
        },
    }


def _merge(base: dict, patch: dict) -> dict:
    merged = dict(base)
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def apply_preset(store, preset: dict) -> dict:
    """Merge a preset into the store's config file. Returns the config.

    Writes through the store's atomic writer; the config is plain
    JSON the owner can read and edit. Callers ledger the
    application (``preset_applied``) so the record shows when the
    wiring changed.
    """
    config = _merge(store.config(), preset)
    store._write_config(config)
    return config


def preset_summary(preset: dict) -> list[str]:
    """Plain-language lines describing what the preset changes."""
    lang = preset.get("language", {})
    research = preset.get("research", {})
    return [
        f"Language organ: Ollama model '{lang.get('model')}' "
        f"at {lang.get('base_url')} (your machine only).",
        f"Embeddings: Ollama model '{preset.get('embed_model')}' "
        "(falls back to the built-in hash embedder if unavailable).",
        f"Research learning: on, up to {research.get('max_fetches_per_pulse')} "
        f"fetches per pulse and {research.get('max_fetches_per_day')} per day, "
        "allowlisted hosts only.",
        "Grounded answers may be voiced by this model only after "
        "verification against the claims (v1.6.0); a voicing that "
        "fails is rejected, ledgered, and never shown.",
        "Everything stays local and ledgered; edit config.json any "
        "time to change or undo this.",
    ]
