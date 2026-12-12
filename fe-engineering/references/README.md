# Local Frontend Engineering

Select `fe-harden` for the full verification-and-remediation workflow, or `fe-discover` for read-only multi-path diagnosis. Each name below is a skill ID. For example, invoke `fe-discover` as `/fe/discover TARGET` in OpenCode, `$fe-discover TARGET` in Codex, or `/fe-discover TARGET` in Antigravity. Terminal `fe-help` renders this guide locally. Supply trusted literal arguments and pass untrusted snippets by file path.

## Commands and authority

`TARGET` can be a directory (e.g. `src`), module path, or `current diff`. A target alone is enough for `fe-discover`, `fe-verify`, and `fe-harden`; a free-text concern narrows scope. Optional `key=value` arguments are task data, not shell flags.

| Command | Syntax after command | Modification authority |
| --- | --- | --- |
| `fe-help` | `[topic]` | Explain usage only. |
| `fe-discover` | `TARGET [concern] [budget=…] [state=…]` | **DISCOVER**: read-only checkout; hotspot scan, multi-path audit, and external evidence. |
| `fe-perf` | `TARGET PERFORMANCE_OBJECTIVE [baseline or workload] [budget=…] [state=…]` | **DISCOVER**: read-only checkout; scratch benchmarks and local measurements. |
| `fe-verify` | `current diff \| TARGET \| revision \| state=… [claim=…] [depth=default\|deep] [fresh=true\|false] [budget=…] [report=…]` | **VERIFY**: active checkout read-only; run existing typecheck/lint/arch/test/build gates. |
| `fe-remediate` | `FINDING_OR_REPRODUCER \| state=… [scope=…] [attempts=…] [budget=…]` | **REMEDIATE**: minimal production fix and justified regression for one confirmed defect. |
| `fe-harden` | `TARGET [concern] [focus=…] [depth=default\|deep] [budget=…] [state=…]` | **HARDEN**: verified justified tests and minimal authorized fixes for confirmed defects. |
| `fe-resume` | `STATE_PATH [budget=…]` | Original command's authority intersected with current repository rules. |

The top-level command sets execution mode and limits; nested skill loads, depth, and checkpoints cannot broaden them. No issues, commits, pushes, or pull requests without an explicit request.

## Discovery partitioning and anti-false-positive rules

`fe-discover` uses `scan_hotspots.py --json` to locate candidates. Follow a focused call chain directly. For broad audits, cover these four areas where applicable and parallelize independent reads when permitted.
1. **Transport, Bus & Providers** (`services/`, `providers/`, `api/`)
2. **Store, State & Hooks** (`store/`, `hooks/`, `queries/`)
3. **Pages & Routes** (`pages/`, `routes/`, `views/`)
4. **Components & Utilities** (`components/`, `utils/`)

Every finding must trace nested hooks to the bottom (catching listener multiplication such as nested `useVisibility`), verify whether dual-cache writes are reference sharing vs deep clones, check actual caller arguments, and distinguish unbounded leaks from bounded churn and intentional structural sharing.

For `fe-verify`, the default `fresh=false` allows reuse only with matching source inputs, manifest, lockfile, toolchain, commands and evidence. `fresh=true` reruns the selected gates at the requested depth. It does not expand scope or authorize repairs.

## Harden phases, depth and budget

`fe-harden` resolves scope and repository contracts (`package.json`, `AGENTS.md`, and module/perf guardrails if present), runs baseline gates (`typecheck`, `lint`, project `arch` checks if defined, `test`), runs `fe-discover` multi-path audit, integrates only justified regressions or fixes, runs final read-only `fe-verify` + `fe-verifier` audit, and saves state under `${XDG_STATE_HOME:-$HOME/.local/state}/fe-engineering/`.

- **`depth=default`** (Harden: 30m): targeted hotspot audit, minimal fixes/regressions, default gates (`typecheck`, `lint`, `arch`, `normal`, `final-verify`).
- **`depth=deep`** (Harden: 45m): adds `fe-verifier` applicability preflight, `hotspot-audit`, `build`/dead-code checks where configured, `residual-risk` review, and independent `fe-verifier` final audit. Performance work still requires an explicit concrete objective.
- **`focus=`** optionally narrows to `subscriptions`, `cloning`, `lifecycle`, `contracts`, or `performance`. **`budget=<duration>`** overrides the elapsed-time limit.

## Gate dispositions

| Status | Meaning |
| --- | --- |
| `VERIFIED` | Applicable checks completed on the identified candidate; no new durable changes. |
| `INTEGRATED` | Durable changes integrated and verified. |
| `PARTIAL` | Useful work completed; important applicable work remains. |
| `BLOCKED` | A prerequisite prevents meaningful completion. |
| `NOT_APPLICABLE` | Method does not fit the risk or objective. |
| `DEFERRED` | Applicable item outside the available budget, with a reason and exact next action. |

## Examples

```text
fe-discover src
fe-discover src "repeated data copying and subscription fragmentation"
fe-verify current diff
fe-verify current diff depth=deep fresh=true
fe-remediate state=/tmp/fe-example/task-state.md attempts=2
fe-perf src/pages/data-table.tsx "reduce per-tick sort allocations at 500 rows"
fe-harden src depth=deep budget=45m
fe-resume /path/to/gate-manifest.json budget=20m
fe-help harden
```
