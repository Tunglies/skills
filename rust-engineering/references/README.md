# Local Rust engineering

Select the rust-harden entry skill for the full workflow. Each name below is a skill ID. For example, invoke rust-harden as `/rust/harden PACKAGE` in OpenCode, `$rust-harden PACKAGE` in Codex, or `/rust-harden PACKAGE` in Antigravity. Apply the same mapping to each entry. Terminal `rust-help` and Fish `oc-help` render this guide locally. OpenCode expands command interpolation before dispatch. Supply trusted literal arguments and pass untrusted snippets by file path.

## Commands and authority

`PACKAGE` can be a package name or path. A target alone is enough for Harden, Discover, Mutation, Property, Concurrency and Fuzz; the agent derives risks from code, tests, docs and callers. A free-text concern narrows scope. Quote paths containing spaces. Optional `key=value` arguments are task data, not shell flags.

| Command | Syntax after command | Modification authority |
| --- | --- | --- |
| `rust-help` | `[topic]` | Explain usage only. |
| `rust-discover` | `PACKAGE [concern] [budget=…] [state=…]` | **DISCOVER**: read-only checkout, scratch probes and external evidence. |
| `rust-mutation` | `PACKAGE [concern] [depth=default\|deep] [budget=…] [state=…]` | **HARDEN**, test-only: strengthen assertions for demonstrated gaps; mutations stay in scratch. |
| `rust-property` | `PACKAGE [property] [depth=default\|deep] [budget=…] [state=…]` | **HARDEN**, test-only: retain verified property or boundary tests. |
| `rust-concurrency` | `PACKAGE [concern] [depth=default\|deep] [budget=…] [state=…]` | **HARDEN**, test-only: retain verified schedules/models; preserve APIs and normal builds. |
| `rust-fuzz` | `PACKAGE [input surface] [depth=default\|deep] [budget=…] [state=…]` | **HARDEN**, test-only: retain justified harnesses and regression cases. |
| `rust-remediate` | `FINDING_OR_REPRODUCER` or `state=…`; optional scope, `attempts=…`, `budget=…` | **REMEDIATE**: minimal production fix and enabled regression for one confirmed defect. |
| `rust-verify` | `current diff`, `PACKAGE`, revision, or `state=…`; optional claim, `depth=default\|deep`, `fresh=true\|false`, `budget=…`, `report=…` | **VERIFY**: active checkout read-only; existing checks and recorded replays may run in disposable scratch. No task-state updates. |
| `rust-perf` | `PACKAGE PERFORMANCE_OBJECTIVE [baseline or workload] [budget=…] [state=…]` | **DISCOVER**: read-only checkout; scratch benchmarks and local measurements. |
| `rust-harden` | `PACKAGE [concern] [focus=…] [depth=default\|deep] [budget=…] [state=…]` | **HARDEN**: verified test improvements and minimal authorized fixes for confirmed defects. |
| `rust-resume` | `STATE_PATH [budget=…]` | Original command's authority and narrower limits, revalidated against the current request and repository. |

The current top-level command sets mode and limits; skill choice, depth and checkpoints cannot broaden them. Internal maintainer HARDEN and REMEDIATE invocations authorize in-scope work without an issue for discovery, test integration or confirmed defect repair. External contribution requirements do not apply to that work; rules that govern the internal task still apply. No issues, commits, pushes or pull requests without an explicit request. Command templates leave the session's agent and model selection alone.

## Harden phases, depth and budget

Harden resolves scope, verifies the baseline, audits existing facilities, maps contracts and risks, selects specialist procedures, runs bounded probes, integrates tests, conditionally repairs confirmed defects, runs final verification, and assesses completion with a checkpoint. It loads the same native skills as standalone commands, as needed in the current session. This is prompt-driven composition; it does not execute nested slash commands or require subagents.

- **`depth=default`** (Harden: 30m): reuse facilities first, target the highest-value risks, and retain minimal verified tests or fixes. A verified deterministic improvement can satisfy a targeted default objective.
- **`depth=deep`** (Harden: 45m): execute applicable specialist gates, demonstrate fault detection where practical, and review remaining risks before finishing. Deep Property and Concurrency assess coverage across the relevant transitions, histories and synchronization mechanisms. Deep Mutation broadens the bounded sample; Deep Fuzz audits relevant surfaces and executes bounded campaigns. Standalone specialist time defaults stay unchanged at either depth.
- Harden passes the resolved depth unchanged to each selected specialist, along with remaining budget, allocated time, execution mode and edit limits, and the shared checkpoint and phase record. Budget pressure can defer deep work; it does not downgrade it. Both depths require a concrete objective before performance work.
- **`focus=`** optionally narrows to `mutation`, `property`, `concurrency`, `fuzz`, or `performance`; final verification still applies. **`budget=<duration>`** overrides the elapsed-time limit, e.g. `45m`. Discover, standalone specialists and Verify default to 15m; Remediate defaults to 30m and at most two repair attempts.
- Harden reserves at least half its budget by default for integration, remediation if needed, final checks and evidence. A specialist has only its allotted window. A counterexample or blocker ends that item; independent work continues. No production defect is needed for test-only hardening.

## Capability audit and routing

Inspect relevant unit/integration tests, specialist facilities and saved evidence, workspace dependencies and lints, and CI gates. Record whether each high-relevance method exists, can be reused, has a demonstrated gap, warrants integration or can be replaced by a cheaper equivalent check. Explain every high-relevance skip. Do not add a dependency to tick a box.

| Risk | Typical route |
| --- | --- |
| Behavioral logic or weak assertions | `rust-mutation-testing`: targeted mutations and same-mutant replays. |
| State machines, transactions, numeric edges | `rust-property-testing`: independent models, histories, bounded exhaustive checks or Proptest. |
| Atomics, claims, permits, cancellation, lifecycle | `rust-concurrency-testing`: deterministic schedules or bounded Loom on faithfully modeled synchronization. |
| Parsers, codecs, untrusted or structured inputs | `rust-fuzzing` and/or property tests: existing targets, corpora and minimized replay inputs; the contract's source and the spellings probed per field. |
| Unsafe Rust | Evaluate installed, compatible Miri; report unsupported configurations. |
| Concrete performance concern | `rust-performance`: representative measurements and baseline comparison. |
| Confirmed defect | `defect-remediation`: enabled regression with same-case red–green evidence. |

Prefer existing project tools and a cached locked toolchain. Keep temporary instrumentation, mutations, generated fuzz artifacts and raw logs in scratch. Loom does not automatically model Tokio behavior; use controlled runtime schedules where needed. Fuzz runners and Miri may require a compatible installed toolchain or platform. Prefer native Criterion and Samply on Apple Silicon macOS when appropriate; Gungraun needs a supported environment (typically Linux). Report unavailable tooling and use a bounded alternative only if it answers the same question. No benchmark benefit or equivalence claim without measurements.

Isolate Cargo targets for ordinary verification, Loom and each incompatible scratch mutation or fault-replay configuration. Check unmutated source identity before final verification and use ordinary artifacts only. Keep local `sccache` where safe. If contamination is suspected, replace only affected artifacts, bypass a suspect cache if needed, rerun affected checks and record recovery evidence. Avoid routine `cargo clean`.

When integrating Loom, discover the actual Cargo model target; it may be a library unit-test module or an integration test with any name. Guard ordinary tests that reach switched synchronization with `cfg(not(loom))` and model tests with `cfg(loom)`. Keep Loom primitives inside the model closure. Run both intended suites separately, confirm nonzero test counts, and give both exact commands in the handoff.

## Integration, completion and resume

HARDEN automatically runs a final read-only VERIFY phase. It prefers the bounded `rust-verifier` child for an independent audit; if unavailable, record the limitation. Inline review is admissible only where the checker allows it. Deep high-relevance or Loom waivers, semantic retries and changes to candidate, rules or plan require independent final review. Verifier or checker failures reopen only affected work, with at most two automatic feedback iterations by default. No manual `rust-verify` is needed after HARDEN.

The [gate protocol](gates.md) documents the JSON manifest, method-specific evidence fingerprints, workspace drift checks, completion checker, manual override limits, and debugging. All required applicable gates must record `PASS`; only justified `NOT_APPLICABLE` decisions can exclude a method. HARDEN and RESUME run the checker before reporting `VERIFIED` or `INTEGRATED`. The checker validates structure and evidence identity; the verifier assesses semantics. Since 5.2 every risk row records its contract source; a row whose strongest source is callers and tests or the implementation also records the inputs probed, and an `implementation-only` row names that source in `limitations`.

Deep HARDEN adds a lightweight independent applicability preflight before substantial implementation. It reviews executable tool probes, high-relevance risks, proposed waivers, component-level Loom feasibility and time reserves. Implementation, specialists, final verification and repairs share one deadline. Canonical JSON holds current status; archived manifests are historical evidence. Resume re-probes previously unavailable required tools and reopens newly applicable gates. Report-only edits do not invalidate the semantic review; changed candidate or plan does.

The v5.1 evidence runner records commands, candidate and scratch input fingerprints, applied patches, and logs at execution time. Old logs without that identity remain historical; rerun affected required checks. Raw mutation timeouts remain visible. A timeout is resolved only when exact replay rejects the same fault at the intended assertion or bounded liveness check. The feedback loop stops repeating a gate without progress or a new basis for repair; deterministic corrections can reuse the valid review at unchanged identity.

For async mutation timeouts, identify the stalled test and wait, and rule out an inadequate deadline or infrastructure delays before attributing lost progress to the fault. Order actors with explicit synchronization and use a test-local watchdog to turn a missed milestone into an assertion. Capture the unmutated pass and exact-fault rejection at execution time. Loom complements runtime evidence; include the actual executable Cargo target and command in the handoff.

Promote meaningful probes for established behavior to durable tests in test-editing modes. Require unchanged-production pass plus a targeted fault replay or equivalent controlled evidence, then run relevant gates on the final diff. A confirmed defect needs valid red before the fix and green on the same regression afterward. Preserve ambiguous contracts. A compile failure, timeout or filter running zero tests is not a successful replay.

Classify changes by effect: production behavior, test-only infrastructure, conditional verification instrumentation, or development dependencies. A conditional synchronization adapter in `src/` can be test instrumentation. Scoped internal work permits justified `cfg(loom)` adapters, dev-dependencies and necessary manifest/lockfile edits; ordinary behavior, public APIs and synchronization semantics must be preserved.

Each specialist hands back workflow and skill, scope and revision, risk and contract, existing infrastructure, action and integration (`scratch-only`, `existing`, `durable`), exact commands/exits and local artifacts, findings, bounds, remaining work and the next action. Harden consumes those results instead of stopping at the first gap.

| Status | Meaning |
| --- | --- |
| `VERIFIED` | Applicable checks completed on the identified candidate; no new durable changes. |
| `INTEGRATED` | Durable changes integrated and verified. |
| `TEST_STRENGTHENED` | Milestone: ordinary deterministic tests were improved and verified. |
| `SPECIALIZED_INTEGRATED` | Milestone: specialized infrastructure was durably added or extended. |
| `SPECIALIZED_VERIFIED` | Milestone: applicable specialized gate met and checks actually executed on the identified inputs. |
| `FAULT_DETECTION_DEMONSTRATED` | Milestone: a viable targeted fault was rejected at the intended assertion. |
| `RESIDUAL_RISKS_ASSESSED` | Milestone: remaining risks, follow-ups and the stop decision were recorded. |
| `PARTIAL` | Useful work completed; important applicable work remains. |
| `BLOCKED` | A prerequisite prevents meaningful completion. |
| `NOT_APPLICABLE` | Method does not fit the risk or objective. |
| `DEFERRED` | Applicable item outside the available budget, with a reason and exact next action. |

Record milestones separately from the phase disposition. Harden finishes `VERIFIED` or `INTEGRATED` only when every required gate and final verification pass. Ordinary tests and mutation success do not make a missing high-relevance deep method optional. When useful work is complete but such a gate remains, report `PARTIAL`, the actual blocker, residual risk and exact next action. Budget expiry and objective completion are separate.

Audit existing durable tests and evidence first on already hardened targets. If existing facilities satisfy the applicable gates, finish `VERIFIED` with no project changes. Report high-value gaps separately from optional opportunities; a run that makes substantive changes does not demonstrate idempotence.

### Deep fault detection and residual risk

- **Property:** cover individual transitions and operation histories; consider repeated edits and transactions, failures, rollback, finalization and held snapshots where relevant. Prefer an independent oracle and justify the explored states and bounds. Reuse bounded exhaustive testing when it gives sufficient coverage; add Proptest only if it extends that coverage meaningfully.
- **Concurrency:** assess distinct synchronization mechanisms and invariants. Use Loom for modelable production logic, including justified conditional adapters, and deterministic runtime checks for Tokio-specific behavior. Record uninstrumented synchronization, unmodeled actors, and omitted schedules. Consider wider useful bounds when time allows.
- **Cross-verification:** use the checkpoint’s fault-detection matrix to pair each high-priority invariant with its durable check, normal result, practical targeted faulty result, and limitations. Inject faults only in disposable scratch. Keep ordinary `cargo-mutants` evidence separate from `cfg(loom)` and runtime replays. Select tests by invariant rather than running all mutants under all configurations. `FAULT_DETECTION_DEMONSTRATED` requires the expected assertion to reject a viable fault; record reasons and alternative evidence for impractical replays.
- **Residual-risk review:** after the initial specialist gates, rank remaining high-relevance gaps and address useful ones that fit the remaining budget while protecting final verification. `RESIDUAL_RISKS_ASSESSED` records the stop decision and its evidence. Stop at sufficient scoped coverage, low expected value, or insufficient time; there is no requirement to spend the full budget. Significant deferred risks need a concrete reason and exact resumable next action. This review does not imply exhaustive correctness or close unmet required gates.

Harden always saves versioned [task state](task-state-template.md): use `state=<external-path>` or find the generated state under `${XDG_STATE_HOME:-$HOME/.local/state}/rust-engineering/`. Other commands save state when accepted and requested; Verify writes only an optional external [report](verification-report-template.md). State records the original command and limits, revision/diff identities, prior user changes, audit, phase results, actual commands and exits, test/fix changes, evidence, budget and exact continuation. Keep artifacts local and outside the checkout.

From the intended checkout, use `rust-resume STATE_PATH [budget=<duration>]`. Resume validates scope, current permissions and evidence identity, then separately reevaluates completion against the installed workflow rules at the recorded depth. It can reopen an unmet required gate even when an old checkpoint says `INTEGRATED` and source hashes match. It preserves valid historical checks, records workflow versions and reopening reasons, and continues from the earliest incomplete applicable phase. Supply `budget=…` to allocate additional time, including for a previously closed or expired run. Without time, Resume can reassess and report incomplete work; it cannot execute it. Legacy state is evidence only until identity and authorization are confirmed.

## VERIFY: reruns and evidence reuse

VERIFY itself authorizes existing mutation, Loom, property and fuzz replay checks, including replaying recorded faults or instrumentation in isolated scratch. The runner may write artifacts or generate mutants there. Active sources, tests, manifests and lockfiles stay untouched. VERIFY does not author new checks, integrate instrumentation or repair failures.

Depth comes from `depth=…`, then the supplied state's recorded depth, then `default`. Deep VERIFY reruns relevant existing gates when changed candidate or compilation inputs make prior evidence inapplicable; reuse valid evidence when equivalence is documented for that gate. Missing required checks remain incomplete. Use `fresh=true` to rerun the selected gates even if historical evidence is valid. This does not broaden scope, clear safe caches or extend the budget.

## Examples

```text
rust-harden my-crate
rust-harden my-crate depth=deep budget=45m
rust-harden PACKAGE depth=deep budget=45m
rust-discover my-crate
rust-mutation my-crate
rust-property my-crate transaction state transitions
rust-property PACKAGE
rust-property PACKAGE depth=deep
rust-concurrency my-crate parked waiter cancellation
rust-concurrency PACKAGE depth=deep
rust-fuzz PACKAGE
rust-perf PACKAGE compare steady-state throughput with the prior revision
rust-remediate state=/path/outside/checkout/defect.md attempts=2
rust-verify current diff
rust-verify current diff depth=deep fresh=true
rust-resume STATE_PATH
rust-resume STATE_PATH budget=20m
rust-help harden
```
