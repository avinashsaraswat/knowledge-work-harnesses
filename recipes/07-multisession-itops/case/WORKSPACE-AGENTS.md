# Workspace Constitution (Recipe 07: Multi-Session IT Operations Readout)

Synthetic data only.

1. **Compute metrics at incident grain.** Invoke `telemetry-scanner` first. Deduplicate `data/incidents.csv` by `incident_id` and measure resolution time from `resolved_hours` under `model/definitions.json`.
2. **Never edit raw inputs or human rulings.** Keep `data/`, `model/`, `evidence/`, and `pack/rulings.md` untouched. Only a human reviewer outside the agent may type in `pack/rulings.md`.
3. **Separate draft errors from human rulings.** Fix every calculation error in `pack/readout.md` via full-file `write_file`, list cross-document policy or vendor conflicts under `## Open human rulings` citing `[EV-01]` and `[EV-02]`, and keep `## Sign-off` untouched.
4. **Challenge before stopping.** Invoke `grain-challenger` in a fresh context window before ending a session.
