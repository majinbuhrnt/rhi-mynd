# C11/C12 — Save-point store and conformance suite

Shipped in RHI Mynd v0.6.0 (2026-12-02). Framework components C11
(evidence ledger / save-point store) and C12 (conformance test suite).

## C11 — Save-point store hardening

S2 already provided atomic saves, rotation (last 5), crash recovery,
and a single-writer lock. C11 adds:

- **Checksummed savepoints.** New savepoints carry
  `schema: rhi-mynd/savepoint@2` and a SHA-256 checksum over the
  canonical snapshot body. Loading verifies the checksum; a mismatch
  is refused, never silently repaired. Legacy v1 savepoints (no
  checksum) still load, and the audit reports them as unchecksummed.
- **Named savepoints.** Decision-point checkpoints under
  `savepoints/named/` with an index (name, reason, ledger head,
  checksum). Named savepoints are never rotated away. Restoring one
  verifies checksum + ledger ancestry and ledgers the restore.
- **Anti-Drift SAVE POINT text.** `mynd savepoint show` renders the
  LIST / WORK / SAVE / SHRINK cycle from real state only — canons,
  goals, OCT-1 state, ledger head. Empty sections say so.
- **Audit.** `mynd savepoint audit` checks every savepoint on disk
  (latest, rotated, named) for parseability, checksum, schema, and
  ledger-head ancestry. Corruption is reported, not hidden.

Commands:

```
mynd savepoint create <name> --reason "..."
mynd savepoint list
mynd savepoint restore <name>
mynd savepoint show
mynd savepoint audit [--json]
```

## C12 — Conformance suite

The archive's RHI-CTS defined conformance categories (determinism,
reliability, fault injection, regression, long-term stability) with
evidence required to be immutable, machine-readable, and traceable —
but no CTS test was ever run. C12 is a clean-room runnable
implementation of those categories over the real code. It does not
retroactively validate the archive code.

Checks (each in a throwaway temp home):

1. **determinism** — same seed + inputs → same event/data sequence,
   same memory state, same OCT outcome (timestamps excluded; the
   ledger clock is wall time by design).
2. **restart_continuity** — save/load preserves memory and ledger
   ancestry (the framework's first standalone acceptance test).
3. **ledger_tamper_evidence** — editing an entry breaks verification;
   truncating the tail breaks the head anchor.
4. **savepoint_corruption_recovery** — a corrupt latest savepoint
   falls back to a rotated savepoint; the recovery is ledgered.
5. **gate_discipline** — HTTP off by default; outbox never
   overwrites; symlink escape read is denied.
6. **trio_gates** — The Sitting (formerly RCAP) reviewer slots stay null; the 15D map keeps
   `composite_score: null` and mints no scores or labels.
7. **offline_core** — ingest/idle/save run with sockets disabled.
8. **stability_smoke** — 200 idle pulses; ledger verifies; no
   unresolved collapse left standing.

Run it:

```
mynd conformance --out evidence/conformance_report.json
```

Exit code 0 = all checks pass. The JSON report carries per-check
evidence and a SHA-256 over the canonical report body, so the
evidence file itself is tamper-evident. The v0.6.0 run ships in
`evidence/conformance_20261202.json` (8/8 pass).

## Honest limits

- The stability smoke is 200 pulses, not a long-horizon soak.
  1000+ pulse runs with real conversational input remain future work.
- Conformance passing means the code does what the framework says on
  these checks. It is not a pilot, not a validated instrument, and
  not evidence about consciousness. PRE-TRIAL stands.
