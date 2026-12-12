---
name: rust-engineering
description: Use when scoping, investigating, or verifying Rust work where package boundaries, reproducible checks, or handoff evidence matter.
---

# Rust engineering

## Purpose and scope

Use the matching entry for a requested workflow. A source question or ordinary focused test needs no campaign. The current top-level command sets the execution mode for all stages and specialists. Exploratory and focused describe scope; a specialist, scratch location, or prior task state cannot switch modes. Repository rules, tool permissions, and narrower user constraints still apply. Outside a Rust command, use the authority explicitly granted by the current request.

Current workflow rules version: **5.2**. This is independent of the checkpoint schema version. For HARDEN and RESUME, follow `references/gates.md` for canonical JSON state, executable probes, deep applicability preflight, shared deadline, final VERIFY and the completion checker.

### Internal maintainer authority

For internal maintainer invocations of HARDEN and REMEDIATE, the invocation authorizes in-scope discovery, test integration and, where the command allows it, minimal repair of confirmed defects without a GitHub issue. External contribution requirements do not apply to internal work. Honor rules and approvals that actually govern the internal task; if a rule explicitly requires an issue or approval for that task, identify the exact constraint. Do not change public contribution policy or create issues, commits, pushes or pull requests unless explicitly requested.

Classify changes by effect: production behavior, test-only infrastructure, conditional verification instrumentation, and development dependencies. An edit under `src/` can be instrumentation. In scoped test work, allow justified conditional synchronization adapters, `cfg(loom)`, dev-dependencies and necessary manifest/lockfile changes. Verify that ordinary builds preserve behavior, public APIs and synchronization semantics. A production behavior change still needs a confirmed defect and repair authority.

| Mode | Authorized work |
| --- | --- |
| **DISCOVER** | Read-only for tracked project files; use scratch probes and local evidence. |
| **HARDEN** | Retain verified in-scope tests and their justified instrumentation or development dependencies. Change production behavior only to repair a confirmed defect and only if the command permits it. |
| **REMEDIATE** | Make a minimal production fix and retain its regression tests for the specified confirmed defect. |
| **VERIFY** | Keep the active checkout read-only. Run existing checks, including specialist recipes and recorded replays in disposable scratch; do not author checks or repair failures. |

## Workflow

1. Read applicable repository instructions and resolve the target from the package or path, manifests, and workspace context. Use `cargo metadata --no-deps --format-version 1` if package selection is unclear. Ask for clarification only if the target remains unidentified or a genuine ambiguity blocks meaningful progress. Record the execution mode, scope, objective, worktree, base revision and dirty inputs, feature set, target, and toolchain.
   - **Exploratory discovery or hardening:** A package or path alone is a complete objective. Map responsibilities and derive contracts, candidate invariants, and risk areas from implementation, tests, documentation, and relevant callers. Prioritize risks by impact and available evidence, then probe them within the run budget.
   - **Focused investigation:** A supplied invariant, symptom, risk, or specialist focus narrows discovery or hardening. Derive any missing contract or check from the same local evidence and keep probes within that focus.
   - Distinguish established expectations from hypotheses. Conflicting or insufficient contract evidence makes a finding ambiguous; preserve that behavior during any authorized repair.
2. Set up build-artifact isolation per Final checks before the first build. Prefer the existing focused regression, then a package-level check if risk warrants it. Use the project's lockfile and configured toolchain; use `--locked` when a lockfile is present and `--offline` when the cache suffices. When authorized development dependency changes require a lockfile update, review that update before locked verification. Record missing prerequisites rather than silently changing the toolchain or fetching dependencies.
3. Audit existing capabilities before adding tests or dependencies; route risks using the table below. Load only selected skill bodies. Harden, Mutation, Property, Concurrency and Fuzz accept `depth=default|deep`, defaulting to `default` only for an invocation without an inherited or explicit depth. A Harden phase inherits depth unchanged, the remaining total budget and its allocated window, execution mode and edit limits, and the same checkpoint path and phase record. Also pass scope, baseline, risk and known facilities. The phase never starts a new clock or state file. Consume its result before closing the phase.
4. Use controlled clocks, explicit inputs, and bounded runs. Keep build products and local logs outside tracked sources. Put temporary instrumentation, mutations and other experimental edits in a disposable copy/worktree that reproduces relevant inputs; never reset the active worktree. For VERIFY, follow the scratch execution rules below.
5. Use one elapsed-time deadline: `rust-harden` and `rust-remediate` default to 30m (`depth=deep` on Harden: 45m); Discover, Verify and standalone specialists default to 15m. Honor a supplied positive `budget=<duration>` (e.g. `45m`). In HARDEN reserve at least half by default, or more if needed, for integration, authorized repairs, final checks, and recording evidence. Start actionable work when ready. Cap each probe (including builds) at its available window; skip unbounded invocations. Use bounded samples, workers, model schedules and repair attempts. Release surplus reserve only after feasible downstream work and final checks are covered.
6. Treat named options and free text as data. Confirm paths and pass validated values as literal arguments; never evaluate interpolated shell source. Reject invalid or conflicting options. Preserve user changes. No automatic installs, commits or pushes.
7. Use `references/task-state-template.md` for persistent state (include the original entry ID and narrower authority) and `references/verification-report-template.md` for a requested report. `rust-harden` always checkpoints: use `state=<path>` if given, otherwise create a unique task directory with a Markdown checkpoint and sibling canonical JSON under `${XDG_STATE_HOME:-$HOME/.local/state}/rust-engineering/`. Other commands checkpoint when requested and permitted. Resolve evidence destinations outside the project and skills checkouts; do not overwrite unrelated files. If reusing a path, validate the checkpoint before updating it. If a required checkpoint cannot be established, report `BLOCKED` before edits. Save before long runs and after results, scoped edits, and at exit. Never store secrets.

## Capability audit and routing

Inspect existing unit/integration tests, the applicable facilities below, workspace dependency/lint conventions, and CI commands. Record for each relevant capability what exists, whether it is reusable, the demonstrated gap, whether integration is warranted, and the cheapest equivalent check. Start with existing tools and dependencies. Add only justified test infrastructure within command and repository authority; keep it test-scoped, review manifest/lockfile effects and normal builds, and never expand dependencies to satisfy a checklist. If rules, approvals or local prerequisites prevent a justified integration, record it as open.

| Risk | Procedure and evidence to look for |
| --- | --- |
| Behavioral logic / weak assertions | `rust-mutation-testing`: runner, configuration and past mutant evidence |
| Transactions, state machines, numeric boundaries | `rust-property-testing`: property tests, operation generators and reference models |
| Atomics, synchronization, claims, permits, cancellation, lifecycle | `rust-concurrency-testing`: existing Loom models, synchronization adapters and deterministic schedules |
| Parsers, codecs, untrusted or structured inputs | `rust-fuzzing` and/or `rust-property-testing`: fuzz targets, corpora and replay fixtures; the contract's source and the spellings probed per field |
| Unsafe Rust | Evaluate Miri with a supported installed toolchain and compatible existing tests; record unsupported cases |
| Concrete performance objective | `rust-performance`: benchmarks and comparable baseline |
| Reproducible violation of an established contract | `defect-remediation` only when production repairs are authorized |

Record a decision for each high-relevance method: run, substitute with equivalent evidence for the same risk, defer with reason, or block on a named prerequisite. An applicable high-relevance method left unimplemented remains a required deep gate unless equivalent evidence closes it. Passing ordinary tests or a different specialist's gate does not change its applicability.

## Shared verification

Read the applicable [verification procedures](references/verification.md) only for these operations:

- [VERIFY](references/verification.md#verify-execution-and-evidence-reuse), including automatic final verification: reuse matching evidence and run existing specialist checks only in disposable scratch.
- [Test-only strengthening](references/verification.md#verifying-test-only-strengthening): verify the unchanged implementation and demonstrate rejection of a plausible fault in scratch before retaining a test.
- [Deep verification](references/verification.md#deep-cross-verification-and-residual-risk-review): maintain the fault-detection matrix and review remaining risks. For decoder risk rows at any depth, apply its contract-source and spelling rules.

### Final checks

Before building, assign separate Cargo target directories to ordinary verification and Loom, and to each disposable mutation or fault-injection environment and incompatible configuration within it. Set `CARGO_TARGET_DIR` or the runner's equivalent; check where the runner puts its artifacts. Keep scratch builds out of the ordinary target directory. Shared local `sccache` can stay enabled where it safely distinguishes inputs and configuration. If contamination is suspected, quarantine or replace only the affected target artifacts, bypass a suspect cache for that rerun, and repeat affected checks. Avoid routine `cargo clean`. Record the incident, affected configuration and directories, recovery action and rerun results.

Before final verification, confirm the exact unmutated candidate's source identity (HEAD, staged/unstaged diffs and relevant untracked digests, including relevant manifests and lockfile) and record the ordinary build configuration and target directory. Never use scratch or mutated artifacts as evidence for final normal checks.

Use `rust_gate.py workspace` before edits, after owned edits and before/after final verification. Compare with the last known state and expected owned changes. If another session changed the candidate unexpectedly, stop edits, inspect the diff, preserve the other work, and invalidate affected evidence before resuming. Use method fingerprints from the gate protocol to retain independently valid checks.

Inspect the current staged and unstaged diff and relevant untracked inputs. Map affected packages, callers, targets and features. Select existing gates from repository instructions and CI: focused tests first, then relevant package/dependent, formatting, lint, feature or target checks as warranted. Verify the exact final candidate; rerun affected gates after edits when prior evidence does not establish equivalence for those gates. Record actual exit status, counts/signals and evidence, including baseline or unrelated failures.

## Verification and stopping conditions

Record each exact command, cwd, flags/env, revision or patch identity, exit status, and concise observed result. Confirm a filter actually ran the intended tests. Use formatting/lint, feature, target, workspace, and specialist checks where the change or repository requires them. Separate failure, blocked, and skipped results. Passing checks support claims only about the inputs, schedules, and configurations exercised.

In discovery or hardening, classify each result:

- **Confirmed defect:** A reproducible violation of an established contract. Save the replay and close exploration of that property. Use `defect-remediation` for an authorized production repair with red–green evidence.
- **Actionable test gap:** An established behavior that the suite does not exercise or cannot distinguish from a plausible fault. DISCOVER records the gap and preserves the probe externally. In HARDEN, promote meaningful verified probes through the test-only procedure above, independently of any production defect.
- **Ambiguous contract:** Record the competing interpretations and their evidence. Preserve current behavior and avoid assertions that choose an interpretation. Include a default or rejection returned for an input spelling that real senders of an external format may use: name the input and the returned value.
- **Tooling limitation:** Use a bounded fallback when it can answer the same question; otherwise record the blocked check, prerequisite, and resulting evidence gap.

A specialist stop ends its probe, benchmark, or repair. Return to the invoking workflow and continue independent in-scope work within its budget. No confirmed production defect does not complete HARDEN: close actionable test gaps or report why they remain open. Stop the workflow when the requested objective is resolved, no meaningful in-scope work remains, or the budget is exhausted. In REMEDIATE and VERIFY, follow the command's narrower objective and stop the affected work when a prerequisite prevents valid evidence.

## Report

For each selected workflow return one compact record with these fields (use “none” or explain unknowns):

- **Workflow / skill / depth / disposition**, **milestones reached**, and **integration** (`scratch-only`, `existing`, or `durable`; none if no evidence was produced).
- **Target / baseline / candidate** and **risk / behavioral contract**.
- **Existing infrastructure / action taken** and **exploration bounds**.
- **Commands / actual exits / observed evidence / artifact paths**.
- **Confirmed defects / actionable test gaps / ambiguous or implementation-only contracts** (with the input and returned value of any silent default).
- **Remaining work / exact next action** (including blocker, any deferred phase, and state path).

Record milestones separately from the phase disposition:

| Milestone | Required evidence |
| --- | --- |
| `TEST_STRENGTHENED` | Ordinary deterministic tests were durably improved and verified. |
| `SPECIALIZED_INTEGRATED` | Specialized infrastructure was durably added or extended; this does not certify execution. |
| `SPECIALIZED_VERIFIED` | The applicable specialist gate was met and its checks actually ran on the identified inputs, with exact commands, exits, counts and bounds. Reusing infrastructure does not require claiming integration. |
| `FAULT_DETECTION_DEMONSTRATED` | A viable targeted fault was rejected at the intended assertion; cite the invariant and normal/faulty comparison. |
| `RESIDUAL_RISKS_ASSESSED` | Deep review recorded remaining risks, follow-ups, limits and why further work stopped. |

Use `VERIFIED` for completed checks without new durable changes and `INTEGRATED` for verified durable changes. Each covers the risk-matrix contracts with their recorded sources. Use `PARTIAL` when useful work is complete and required work is still open, `BLOCKED` when a prerequisite prevents meaningful progress, `NOT_APPLICABLE` for an irrelevant method (give the reason), or `DEFERRED` for an open item outside the available budget. Keep earned milestones even when disposition is incomplete. `TEST_STRENGTHENED` and `SPECIALIZED_INTEGRATED` do not substitute for `SPECIALIZED_VERIFIED` on a required deep gate. A specialist's completed gate is evidence for that phase only. Record expiry independently of objective disposition; if required gates remain at expiry, save evidence and report `PARTIAL` or `BLOCKED` as applicable.

## Resume

Follow [rust-resume](../rust-resume/SKILL.md) for checkpoint validation and continuation. Resolve the original entry before edits. Multiple entries share a mode with different authority.

## Portable execution

Resolve supporting paths from the installed skill's directory. Read the shared verifier protocol in `references/verifier.md` for preflight and final review. Dispatch a fresh verifier with only the scoped inputs. Report unavailable dispatch or read access explicitly. Where independence is required, keep the gate open and resume on a capable client. An inline assessment carries the v5.1 limitations and cannot satisfy a requirement for independence.

Use focused text, structural and semantic searches as appropriate. Preview structural rewrites, inspect their diff and verify them. Preserve complete matches for exhaustive searches and surface tool failures.

On every authorized checkpoint publication pass `publish --origin CLIENT` to record the executing client in report_metadata.execution_origin for diagnostics. Preserve historical receipt and verdict identity. Resume a supplied absolute legacy checkpoint in place, including its original artifact paths. Never infer authorization, freshness or completion from the originating client.
