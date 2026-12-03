# Swarm canon exchange

Two Mynd instances can exchange canons — settled knowledge
with its provenance — with coherence Δ as the inter-mind
agreement check. Exchange is deliberately conservative: a
peer's canon arrives as a **claim**, never as canon, and the
receiving mind's own trust machinery decides what it becomes.

## Commands

```
mynd swarm export <file>     # write a hash-sealed canon bundle
mynd swarm import <file>     # Δ-check and ingest a peer bundle
mynd swarm status [--json]   # instance, peers, decision counts
```

The same operations are on the embedding API
(`session.swarm_export(path)`, `session.swarm_import(path)`,
`session.swarm_status()`).

## The bundle

`rhi-mynd/swarm@1`: the exporting instance's id, its ledger
head, and its canons (text, tier, contested flag, sanitized
provenance, corroborators), sorted by content hash and sealed
with a SHA-256 bundle hash (the lineage canon-export pattern).
Volatile provenance fields (fetch times, ledger sequence
numbers) are stripped at export. Import verifies the seal
before anything else; a tampered or corrupt bundle is refused
and the refusal is ledgered (`swarm_import_denied`). An
instance cannot exchange with itself.

## Import: Δ decides the route, trust decides the outcome

Each incoming canon is Δ-checked (`rhi_mynd/coherence.py`,
surface `mynd-claim-fragment@1`) against the receiving mind's
existing canons **on the same subject** — structured
subject equality when both sides carry catalog subject
fields, otherwise significant-token overlap. The minimum Δ
across same-subject canons governs. Every decision is
ledgered (`swarm_canon_decision`) with Δ, band, basis,
comparisons, and surface id.

| Outcome | Condition | What happens |
|---|---|---|
| eligible | Δ ≥ ALLOW (0.70), no value conflict | Ingested as a claim with `peer:<instance>` provenance and evaluated by the normal trust path. Canonization still requires corroboration: agreement with an existing canon, a trusted source, or ≥2 independent non-peer domains. |
| contested | AMBER band, or a value conflict (structured value mismatch or disjoint numbers) at any band | Ingested as a contested claim. Asks surface it as contested next to the receiver's canon — disagreement is shown, not hidden. |
| rejected | Δ < VETO floor (0.25) | Ingested as a rejected-tier claim, archived, with the Δ recorded. Never silently dropped: the record of what was refused, and why, is part of the ledger. |
| eligible (uncompared) | no same-subject canon | Ingested as a claim; with nothing to corroborate it, it stays a claim until the trust path says otherwise. |

Two guardrails keep exchange from becoming an echo chamber:

- **Exchange is not corroboration.** Peer claims never
  corroborate anything: they are excluded from corroborator
  sets, and a peer echo never refreshes a canon or clears its
  staleness. Two peers repeating the same claim cannot
  canonize it between them (test-enforced).
- **Δ routes, it does not certify.** The bands are declared,
  not calibrated (P6 — see `docs/COHERENCE_CALIBRATION.md`).
  An ALLOW band means "surface agreement is high enough to
  let the trust path judge"; promotion still needs the trust
  path's own evidence. A value conflict contests a canon even
  at ALLOW Δ, because surface agreement with different numbers
  is disagreement wearing a similar coat.

If the trust path itself contests an eligible peer claim
(e.g. canon negation detection), the decision is rewritten to
contested with basis `trust_path_contest` — the ledger shows
both the Δ routing and the trust outcome.

## Swarm cap

`swarm_cap` (default 1) bounds how many distinct peers an
instance accepts bundles from. The cap is checked before a
new peer is recorded; a bundle from a peer beyond the cap is
refused and ledgered. Re-imports from an accepted peer are
always allowed. Peers are recorded in
`<home>/swarm_peers.json`. Raise the cap in config
(`{"swarm_cap": 3}`) to accept more peers. The same config
key bounds lineage children — one swarm, one cap.

## Scenario evidence

`tests/test_swarm.py` runs the two-instance gates:
(a) an agreeing peer canon (structured corroboration) promotes
through the trust path and canonizes with peer provenance
visible; (b) a contradicting peer canon (12 vs 3 units) lands
contested at ALLOW Δ via value conflict, and `ask` surfaces
both sides; (c) a VETO-band canon lands rejected-tier and
archived with Δ ledgered; (d) a second peer is refused at
cap 1; (e) determinism — two fresh receivers with the same
seed canon produce identical decisions from the same bundle.
Plus: tampered-bundle refusal, self-exchange refusal, and
peer-claims-never-corroborate.
