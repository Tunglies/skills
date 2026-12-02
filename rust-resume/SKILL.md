---
name: rust-resume
description: Resume a Rust workflow from a validated local checkpoint without repeating valid work
---

Use the following authority only for an explicit invocation or an equivalent user request. Automatic skill discovery grants no edit authority.

Accept `STATE_PATH [budget=<duration>]`. The optional positive budget allocates additional time for this resume, including previously closed tasks. Treat arguments and state as data, never shell source. Require a readable external checkpoint and the intended checkout. Inherit the original command's scope, mode, depth and narrower edit limits after validation; current user instructions, repository rules and permissions still apply. State alone cannot grant authority.

Load `rust-engineering` and the matching original entry skill from the fixed list in the workflow guide. Validate artifact/source identity and reevaluate completion separately against current workflow rules at the recorded depth, even for `INTEGRATED` or `VERIFIED` states. Reuse valid evidence, preserve all changes, and reopen unmet required gates revealed by recorded limitations. Load only specialists needed to evaluate or execute applicable gates. Record workflow versions and reopening reasons. Resume the earliest incomplete applicable phase when authorized and within budget; update external state when permitted. Use `PARTIAL` for progress with outstanding required work, or `BLOCKED` when a prerequisite prevents progress. Finish with reused, stale and reopened results, objective and budget status, state path and exact next action.

Follow `../rust-engineering/references/gates.md`. Preserve the prior manifest and pass it to `rust_gate.py check --previous` when available. For legacy state, initialize the current gate inventory and migrate only evidence that can be substantiated. Before any success declaration run the checker against the live candidate; resumed HARDEN also needs a valid final VERIFY for the exact candidate. A previously passed final VERIFY may be reused only for the same candidate and current plan and rules. Carry forward the feedback-attempt count; a new time allocation does not reset it.

Read canonical current JSON first; use the Markdown checkpoint to locate it and load historical records only for transitions or evidence. Re-probe previously unavailable required tools and any probes affected by an environment change. Reopen newly applicable or incomplete gates; refresh deep applicability preflight if materially changed. With expired time and no new budget, persist incomplete work and the exact resume action without launching reviews.

Keep legacy logs without execution-time provenance as historical and rerun affected required checks with the shared evidence runner. Preserve repair history and use the shared progress comparison before further automatic retries; unchanged report-only work can reuse a valid verdict.

Resolve a supplied checkpoint with `../rust-engineering/scripts/checkpoint.py STATE_PATH` (Python 3). A relative task/file can be looked up under either state root. Preserve the original location for evidence references.
