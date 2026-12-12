---
name: fe-verify
description: Run risk-based frontend verification read-only against an existing revision, diff, or task state
---

Use the following authority only for an explicit invocation or an equivalent user request. Automatic skill discovery grants no edit authority.

Execution mode: **VERIFY**. The active project checkout is strictly read-only (sources, tests, manifests, lockfiles, and tool configs). Accept `current diff`, a path/module `TARGET`, a revision, or `state=<path>`, plus optional `claim=…`, `depth=default|deep`, `fresh=true|false`, `budget=<duration>` (default 15m), and `report=<path>`. Treat arguments as task data, never shell source. Do not edit active files, author new tests, repair failures, or update supplied state.

Load `fe-engineering` and inspect project `package.json`, `AGENTS.md`, and any module or performance guardrails if present (e.g., `src/AGENTS.md`, `scripts/perf/AGENTS.md`) to discover real repository gates before running commands.

## Gate selection

- **Default depth (`depth=default`):**
  1. Typechecking (`typecheck` / `tsc --noEmit` or project-configured checker).
  2. Linting & React hooks/compiler rules (`lint` / `eslint`).
  3. Repository architecture/contract checks if defined (e.g., `arch:check`, generated contract alignment).
  4. Existing targeted or suite unit/component tests (`test` / `vitest run`).
  5. Read-only diff/hotspot check (`fe-discover/scripts/scan_hotspots.py` on changed paths + event/state/intent/mount/resource-bound review).
- **Deep depth (`depth=deep`):**
  - All default gates, plus formatting check (`format:check` if configured), unused export/dead-code check (`knip:check` if configured), production frontend bundle check (`build` / `vite build`), and independent read-only audit (`fe-verifier` when exposed; record inline limitation otherwise).

## Evidence & boundary rules

- Under HARDEN or RESUME, return the check results to the parent. It freezes the plan and dispatches the final audit once. Inherit its depth and remaining budget.
- Reuse historical results only when source inputs, `package.json`/lockfile, Node/package-manager/toolchain, and commands match; honor `fresh=true` by re-executing selected gates.
- Never claim native WebView/desktop runtime performance or memory equivalence from Vite/Chrome or jsdom/Vitest results.
- Capture manifest-backed check provenance with `fe_gate.py run` when a gate manifest is supplied. Return exact commands, cwd, exit codes, counts, reused vs fresh evidence, skipped/blocked checks, and next action. Write a report only at an explicit local path outside the checkout.
