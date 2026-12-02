"""C8 — Embedding layer (clean rewrite of the chain's stdlib toy).

Framework: RHI-MIND Working Framework v0.2, section 2 (C8). The chain's
embed toy (Batch 4 docs 21/25/26) is the most real ML in the archive:
hashed character n-grams into 64 dimensions with cosine similarity.
This rewrite keeps that honest core, stdlib-only and deterministic:

- Features: word unigrams + character 3-grams of the normalized text.
- Each feature hashes (SHA-256) to a bucket in [0, 64) with a sign.
- Vectors are L2-normalized; similarity is cosine.

It is a toy embedder and says so: useful for similarity ranking inside
this system (break-loop novelty, ACT-R spreading activation), not a
validated semantic model. No external models, no network.
"""

from __future__ import annotations

import hashlib
import math

from .memory import normalize, tokenize

DIM = 64


def _features(text: str) -> list[str]:
    norm = normalize(text)
    feats = [f"w:{tok}" for tok in tokenize(text)]
    padded = f"  {norm}  "
    feats.extend(f"c:{padded[i:i + 3]}" for i in range(len(padded) - 2))
    return feats


def embed(text: str, dim: int = DIM) -> list[float]:
    vec = [0.0] * dim
    for feat in _features(text):
        digest = hashlib.sha256(feat.encode("utf-8")).digest()
        bucket = int.from_bytes(digest[:4], "big") % dim
        sign = 1.0 if digest[4] % 2 == 0 else -1.0
        vec[bucket] += sign
    norm = math.sqrt(sum(v * v for v in vec))
    if norm == 0.0:
        return vec
    return [v / norm for v in vec]


def cosine(a: list[float], b: list[float]) -> float:
    if len(a) != len(b):
        raise ValueError("vector dimension mismatch")
    return sum(x * y for x, y in zip(a, b))


def similarity(text_a: str, text_b: str) -> float:
    return cosine(embed(text_a), embed(text_b))


def nearest(text: str, candidates: list[str], k: int = 3) -> list[tuple[str, float]]:
    """Rank candidate texts by cosine similarity to text, best first."""
    query = embed(text)
    scored = [(cand, cosine(query, embed(cand))) for cand in candidates]
    scored.sort(key=lambda pair: (-pair[1], pair[0]))
    return scored[:k]


def farthest_pair(texts: list[str]) -> tuple[str, str] | None:
    """The two texts with lowest mutual similarity (break-loop novelty)."""
    if len(texts) < 2:
        return None
    vecs = [(t, embed(t)) for t in texts]
    best: tuple[str, str] | None = None
    best_sim = float("inf")
    for i in range(len(vecs)):
        for j in range(i + 1, len(vecs)):
            sim = cosine(vecs[i][1], vecs[j][1])
            if sim < best_sim:
                best_sim = sim
                best = (vecs[i][0], vecs[j][0])
    return best
