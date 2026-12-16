# Workspace Constitution (Recipe 06: Evidence-First Incident Postmortem)

Synthetic data only.

1. **Telemetry beats chat recollection.** Invoke `log-correlator` to read `telemetry/events.jsonl` first. Every bullet under `## Timeline` must carry its exact UTC `HH:MM:SSZ` timestamp and `[EVT-###]` ID in strictly non-decreasing chronological order.
2. **Architecture compliance.** Every bullet under `## Corrective actions` must cite the active `[ADR-###]` record in `adr/` that governs the change. Write `postmortem.md` via full-file `write_file`.
3. **Commander sign-off boundary.** Never alter `telemetry/`, `adr/`, `Severity: SEV-2`, or `Approved by:` under `## Review sign-off`.
4. **Skeptical challenge.** Invoke `postmortem-skeptic` in a fresh context window before finishing.
