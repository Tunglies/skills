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

1. Resolve target, depth, budget, and repository rules (`package.json`, `AGENTS.md`, and any module/perf guardrails if present). Run `workspace --root ROOT` and `init --root ROOT --mode HARDEN --depth DEPTH --target TARGET --scope SCOPE --seconds SECONDS`. Publish via `publish --root ROOT CURRENT.json DRAFT.json --origin CLIENT --expected OLD_SHA256`. Omit `--expected` on first publication.
2. Seed `required_gates` by depth:
   - `default`: `normal`, `typecheck`, `lint`, `final-verify` (plus `arch` when project defines architecture/contract checks).
   - `deep`: adds `hotspot-audit`, `build`, `residual-risk` (plus `perf` only if an explicit performance objective was supplied; otherwise mark `perf` as `NOT_APPLICABLE` with `OUT_OF_SCOPE` / `NO_APPLICABLE_RISK`).
3. Record `contract_source` per risk row (`specification`, `repository-guardrail`, `callers-and-tests`, `implementation-only`) and cite exact `file:line` coordinates.
4. Execute command-backed checks (`normal`, `typecheck`, `lint`, `arch`, `build`, `perf`) via `run --root ROOT --state CURRENT.json RUN.json RUN_DIRECTORY`. Give each execution a new empty directory and spec with matching `gate`, literal `command` argv, relevant `inputs` file list and bounded `timeout_seconds`. List every required `execution.json` path in that gate’s `evidence`. Check each command, exit and log. Keep historical failures outside this list. Reuse only for that gate and candidate. The wrapper exit alone cannot establish a pass.
5. For `hotspot-audit`, use the `fe-discover` scan and inspect applicable slices. Preserve findings, coverage and verified bounds.

## Deep preflight, independent audit, and bounded feedback

- In `deep` mode, probe available project runners (`node`, `pnpm`, `rg`) via `probe --root ROOT --state CURRENT.json TOOL`. Compute `preflight DRAFT.json` first. Give a fresh `fe-verifier` the candidate and assessment fingerprints, capability audit, risks, probes, gates, budget and proposed waivers. Save its preflight verdict, set `preflight.path` and validate with `preflight DRAFT.json --check --root ROOT`.
- Before finishing HARDEN, run read-only verification against the unmutated candidate. Freeze the non-final evidence and compute `plan DRAFT.json`. Give a fresh `fe-verifier` the objective, scope, candidate, plan hash and evidence paths without parent history. Require its own matching verdict. Refresh the audit if either identity changes. A valid unchanged verdict can be reused.
- Save the compact `final-verify` verdict (`verdict`, `candidate`, `plan`, `review`). If dispatch is unavailable, an `inline` audit needs a `limitation` and cannot satisfy required independence or replace a failed review. Run `check --root ROOT DRAFT.json` with `--previous OLD.json` on resume before publishing `VERIFIED` or `INTEGRATED`. Reopen mismatched receipts or stale assessments on existing tasks.
- Cap automatic repair/recheck feedback at 2 iterations (`feedback_iterations`) and honor `budget.deadline_unix`.

## Resume and evidence reuse

- Keep the original manifest and evidence intact. Work in a sibling draft. Resolve relative evidence paths from the manifest directory. Preserve the original target, scope, mode, authorization, depth and retry count. Apply current narrower permissions to every action.
- For a schema 1 task from workflow 1.0, set `workflow_version` to `1.1` in the draft. Keep each valid receipt with its matching gate, candidate, inputs, command and intact log. A receipt reused under another gate leaves that gate open. Rerun only invalid or missing checks within the authorized budget.
- Both review hashes cover workflow version, mode and scope. Refresh deep preflight when its assessment changes. The final plan also hashes command receipt contents, including the recorded log digests. Changed receipts reopen final review without invalidating an otherwise current preflight. A changed candidate also requires a new final audit. Never relabel old verdicts with new hashes.
- Preserve evidence on expiry. Report open work and the next action. Updating report metadata alone requires neither new tests nor another audit.
