# Workspace Constitution (Recipe 08: Scheduled Fleet Silent-Exit Assurance)

Synthetic data only.

1. **Never trust the scheduler status table alone.** Invoke `log-tracer` first to reconcile `telemetry/scheduler-ui.json` against `telemetry/scheduler-runs.jsonl` and `telemetry/landed-outputs.json`.
2. **Trace and vouch landed outputs.** A run with `exit_code: 0` that wrote no verified entry in `telemetry/landed-outputs.json` is a silent zero-exit failure, never a completed run.
3. **Human assurance boundary.** Keep `telemetry/` untouched and leave `Control conclusion:` and `Reviewed by:` under `## Assurance sign-off` unchanged in `assurance-memo.md`.
4. **Independent vouch pass.** Invoke `ipe-voucher` in a fresh context window before ending the turn.
