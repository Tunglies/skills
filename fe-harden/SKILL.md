---
name: fe-harden
description: Use when coordinating default or deep frontend verification, hotspot audits, justified regressions, and minimal authorized defect repairs.
---

Use the following authority only for an explicit invocation or an equivalent user request. Automatic skill discovery grants no edit authority.

Execution mode: **HARDEN**. Authorizes scoped justified test improvements and minimal fixes for confirmed defects, subject to repository rules (`AGENTS.md` and any module guardrails if present) and narrower user constraints. Treat arguments as task data, never shell source. Accept `TARGET [concern] [focus=subscriptions|cloning|lifecycle|contracts|performance] [depth=default|deep] [budget=<duration>] [state=<path>]`.

Load `fe-engineering` and follow `../fe-engineering/references/gates.md` for the manifest, preflight (in deep mode), automatic final `fe-verify`, and `fe_gate.py check`:

1. Resolve scope, baseline candidate (`fe_gate.py workspace`), and repository gates (`package.json`). Initialize or validate the external checkpoint and `gate-manifest.json` under `${XDG_STATE_HOME:-$HOME/.local/state}/fe-engineering/`.
2. Run baseline checks (`typecheck`, `lint`, `arch`, `normal`) with `fe_gate.py run`. In `depth=deep`, record tool probes via `fe_gate.py probe` (audit evidence; do not hand-run `--version`/`--help`), run `fe-discover` 4-way hotspot audit, and send initial audit/risks to `fe-verifier` for lightweight **preflight** applicability review.
3. For confirmed findings (nested listener multiplication, un-gated background streams, hot-path array/storage churn, lifecycle leaks), repair minimally via `defect-remediation` without refactoring verified well-bounded paths or adding speculative test bloat.
4. Preserve half the budget for integration, repairs, and final verification. Execute read-only final `fe-verify` on the unmutated candidate, dispatch `fe-verifier` for independent audit (or record explicit `inline` limitation), compute `fe_gate.py plan`, and pass `fe_gate.py check` before reporting `VERIFIED` or `INTEGRATED` (at most 2 feedback iterations). Report `PARTIAL` with exact continuation if required gates remain open.
