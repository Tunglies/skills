# Rust task state

- Workflow schema version: 1
- Last publishing client (diagnostics only; see report_metadata.execution_origin):
- Workflow rules version used for current decision / previous version on resume (unknown if absent):
- Original command / invocation / execution mode / depth / selected focus:
- Task / current phase / updated (UTC):
- Repository absolute path / worktree / baseline HEAD / current HEAD:
- Initial user changes (staged/unstaged diff identities, relevant untracked paths and digests):
- Current candidate identity (staged/unstaged diff identities and relevant untracked path digests):
- Scope (package, files, features, target) / out of scope:
- Authorized actions / internal maintainer invocation or other authority / applicable repository approvals:
- Objective and acceptance criteria / contract source:
- Total budget / elapsed / remaining time / resume allocation / phase reserve / remaining attempts:
- Budget status (time available or expired) / engineering objective disposition:
- Toolchain and tool versions / non-secret environment:
- Verification report path / scratch or artifact root:
- Canonical current gate manifest (sole source of current statuses) / archived transition manifest:
- Deep preflight assessment fingerprint, artifact / executable probes / re-probe decisions:
- Shared deadline (UTC) / verification and checkpoint reserves / runtime enforcement limits:
- Workspace identity snapshots / unexpected changes and resolution:
- Final VERIFY review mode / candidate and plan fingerprints / verdict evidence:
- Feedback iterations used (default maximum two) / reopened gate IDs / last checker result:
- Change classification and diff identity (production behavior, test-only infrastructure, conditional instrumentation, development dependencies):
- Ordinary candidate identity before final checks / Cargo target directories by build configuration / shared cache decision:
- Contamination incident (if any) / affected artifacts / recovery and rerun evidence:

## Resume revalidation

| Phase / old disposition | Evidence disposition (reused, stale, missing) and reason | Current depth gate / current disposition | Reopening reason / remaining risk / exact next action |
| --- | --- | --- | --- |
| | | | |

Check completion separately from evidence identity, including for previously closed checkpoints. Preserve valid prior evidence and record workflow version changes. Reopen required gates revealed by limitations even when no execution time remains.

## Capability audit

| Capability and risk | Existing facility and reuse decision | Coverage gap and justified integration | Cheaper equivalent / Miri or platform limits |
| --- | --- | --- | --- |
| | | | |

## Phases and specialist results

| Phase / workflow / skill / inherited depth | Required? / disposition | Milestones / gate evidence | Risk and contract | Infrastructure / action / integration (`scratch-only`, `existing`, `durable`) | Baseline/candidate inputs and bounds | Findings and artifact refs | Exact next action |
| --- | --- | --- | --- | --- | --- | --- | --- |
| | | | | | | | |

Use `VERIFIED`, `INTEGRATED`, `PARTIAL`, `BLOCKED`, `NOT_APPLICABLE`, or `DEFERRED` for the disposition. Record `TEST_STRENGTHENED`, `SPECIALIZED_INTEGRATED`, and `SPECIALIZED_VERIFIED` separately when earned. Record the selected depth's gate and evidence; reopen legacy or stale results that do not substantiate it and retain their original evidence. Track pending phases as incomplete.

## Fault-detection matrix (deep)

| High-priority invariant / risk ID | Contract source / inputs probed | Method / configuration / durable test or model | Normal result / evidence | Named fault / faulty result or reason not run / evidence | Bounds / remaining limitations |
| --- | --- | --- | --- | --- | --- |
| | | | | | |

Reference execution receipts, historical evidence needing reruns, and original mutation outcomes with timeout dispositions. Keep ordinary mutation results distinct from Loom and runtime replays. Record repair progress comparisons in canonical JSON.

## Residual-risk review (deep)

| Risk ID / significance | Candidate follow-up / expected gain / estimated cost | Decision / concrete reason | Remaining limitation / exact resumable next action |
| --- | --- | --- | --- |
| | | | |

- Remaining budget and final-check reserve at review:
- Stop rationale and unresolved required gates:
- Additional milestones: `FAULT_DETECTION_DEMONSTRATED` (cite matrix rows); `RESIDUAL_RISKS_ASSESSED` (cite review).

## Commands and observations

| Phase / check | Exact command, cwd and relevant environment | Actual exit / observed signal or test count | Revision/diff / log path |
| --- | --- | --- | --- |
| | | | |

## Findings and decisions

| ID | Classification (confirmed defect, actionable test gap, ambiguous contract, tooling limitation, unrelated) | Expected vs observed | Contract / evidence |
| --- | --- | --- | --- |
| | | | |

## Replay and handoff

- Minimal counterexample (literal values / operations / schedule):
- Seed, regression entry, fuzz input, model trace, mutant diff or raw measurement and local path:
- Baseline/red command, cwd, env, exit, and intended observed signal:
- Candidate/green command, cwd, env, exit, and observed signal:
- Attempts (revision or diff, reason, result):
- Last completed step / exact next unresolved action:
- Deferred or blocked work / concrete reason / condition for resuming:
- Exact resume invocation (`rust-resume STATE_PATH`, optionally with a new budget) and first action:
