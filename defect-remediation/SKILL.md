---
name: defect-remediation
description: Use when a reproducible defect is ready for an authorized, bounded production repair.
---

# Defect remediation

## Purpose and applicability

Repair one confirmed behavior violation and leave a regression that distinguishes the original implementation from the corrected one. Use only with production-edit authority and approvals that apply to the work. For internal HARDEN or REMEDIATE, apply the maintainer authority in `rust-engineering`; do not impose external contribution requirements on internal repairs.

In Rust workflows, inherit the top-level execution mode: use this repair procedure in REMEDIATE or for an authorized confirmed defect in HARDEN. Ending a repair ends work on that defect; in HARDEN, return to the parent workflow for independent test gaps or other findings within its budget.

## Workflow

1. Check repository rules, allowed files, and worktree status. Read the finding and record the authoritative contract, minimal input or schedule, baseline identity and exact reproducer. If the behavior is unspecified or evidence conflicts, report an ambiguous contract and stop.
2. Run the minimal reproducible regression against unfixed code. Capture the intended failed assertion (red); compile errors, missing tools, unrelated failures, and a filter matching zero tests do not count. Keep the reproducer, smallest input and persisted seed or schedule. If comparing with an already-edited tree, reconstruct the baseline in scratch without discarding anyone's work.
3. Make the smallest scoped repair, preserving public APIs and unrelated behavior. Retain the counterexample as an enabled regression in the intended test configuration. Replay it with matching inputs, features and environment; require it to pass (green), then run the checks selected for the affected boundary. Inspect the final diff and return the shared handoff when invoked by a Rust workflow.
4. Allow at most two repair attempts per defect by default. An explicitly supplied lower attempt limit applies. A higher limit needs explicit user authorization, and is still bounded. Record each attempt and result; stop rather than widening the patch when the budget is exhausted.

## Constraints, verification, and stopping

Preserve prior work. Do not rewrite the expected test result to fit the patch, mix unrelated repairs, or mark an interrupted/precondition-failed run green. Stop for a missing contract/red, conflicting edits, failed prerequisites, exhausted budget, or a justified green result. Report any ungated verification as skipped or blocked. The limiter pattern is a literal boundary regression for overflow, or an instrumented stale-clock schedule for ordering; select the one that proves the reported behavior.

## Report

Name the defect and authority, baseline/candidate identities, red/green commands and observed results, attempted edits, selected verification, remaining risks, and artifact paths.
