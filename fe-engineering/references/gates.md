# Frontend gate protocol

HARDEN and RESUME use an external task directory containing the Markdown checkpoint, canonical `gate-manifest.json`, and local execution receipts/logs. JSON is the sole authority for gate statuses and workflow outcome; Markdown captures narrative context and links to receipts. Invoke `fe_gate.py` with `python3 -B "$GATE"` where `GATE` is the absolute path to `../scripts/fe_gate.py`.

## Subcommand signatures

Invoke `fe_gate.py` as `python3 -B "$GATE" <action>`:

- `workspace --root ROOT`
- `init --root ROOT --mode HARDEN|VERIFY|REMEDIATE|DISCOVER --depth default|deep --target T --scope S --seconds N`
- `fingerprint --root ROOT INPUTS`
- `probe --root ROOT --state STATE.json [--timeout 10.0] TOOL`
- `run --root ROOT --state CURRENT.json SPEC RUN_DIR`
- `plan MANIFEST`
- `preflight FILE [--check --root ROOT]`
- `publish --root ROOT CURRENT.json DRAFT.json --origin CLIENT [--expected OLD_SHA256]` (`--origin` is required)
- `check --root ROOT [--previous OLD.json] MANIFEST`
- `progress BEFORE AFTER`
- `budget MANIFEST [--reserve N]`

Every subcommand listing `--root` requires it; omitting it exits 2.

## Initialize and capture evidence

1. Resolve target, depth, budget, and repository rules (`package.json`, `AGENTS.md`, and any module/perf guardrails if present). Run `workspace --root ROOT` and `init --root ROOT --mode HARDEN --depth DEPTH --target TARGET --scope SCOPE --seconds SECONDS`. Publish via `publish --root ROOT CURRENT.json DRAFT.json --origin CLIENT --expected OLD_SHA256`.
2. Seed `required_gates` by depth:
   - `default`: `normal`, `typecheck`, `lint`, `final-verify` (plus `arch` when project defines architecture/contract checks).
   - `deep`: adds `hotspot-audit`, `build`, `residual-risk` (plus `perf` only if an explicit performance objective was supplied; otherwise mark `perf` as `NOT_APPLICABLE` with `OUT_OF_SCOPE` / `NO_APPLICABLE_RISK`).
3. Record `contract_source` per risk row (`specification`, `repository-guardrail`, `callers-and-tests`, `implementation-only`) and cite exact `file:line` coordinates.
4. Execute command-backed checks (`normal`, `typecheck`, `lint`, `arch`, `build`, `perf`) via `run --root ROOT --state CURRENT.json RUN.json RUN_DIRECTORY`. The runner hashes candidate files before/after execution, captures argv, cwd, exit status, and logs, and atomically writes `execution.json`.
5. Run `hotspot-audit` using `fe-discover/scripts/scan_hotspots.py` + 4-way inspection, preserving findings and verified-bounded exclusions.

## Deep preflight, independent audit, and bounded feedback

- In `deep` mode, probe available project runners (`node`, `pnpm`, `rg`) via `probe --root ROOT --state CURRENT.json TOOL`. Send initial capability audit, risks, and proposed waivers to `fe-verifier` in **preflight** mode; save its JSON verdict and validate with `preflight CURRENT.json --check --root ROOT`.
- Before finishing HARDEN, execute read-only `final-verify` against the unmutated candidate and dispatch `fe-verifier` (or record explicit `inline` limitation if subagent dispatch is unavailable).
- Compute `plan CURRENT.json`, save the compact `final-verify` verdict (`verdict`, `candidate`, `plan`, `review`), and run `check --root ROOT DRAFT.json` before publishing `VERIFIED` or `INTEGRATED`.
- Cap automatic repair/recheck feedback at 2 iterations (`feedback_iterations`) and honor `budget.deadline_unix`.
