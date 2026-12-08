---
name: rust-mutation-testing
description: Use when Rust tests pass but their ability to detect a named behavioral change is uncertain or cargo-mutants reports survivors.
---

# Rust mutation testing

## Purpose and applicability

Measure whether existing tests detect plausible faults in an identified package or invariant. A surviving mutant is evidence about a test or contract, not proof of a production defect.

Inherit the top-level execution mode and available probe budget from `rust-engineering`. In VERIFY, rerun an existing mutation recipe or recorded sample relevant to the claim in isolated scratch. The runner may generate its usual mutants, and a recorded mutant diff may be manually reapplied there for exact replay. Do not design an ad hoc sweep, author custom faults, or integrate tests in VERIFY.

## Workflow

1. Record the target package, files, tests, features and locked baseline. Reuse prior results only when revision, dirty inputs, configuration, tests and sample match. Otherwise verify an unmutated baseline with the same relevant tests first.
2. In scratch space, use the existing project runner or `cargo mutants`. For `cargo mutants` 27.x, pass Cargo arguments one flag per `-C=` (for example `-C=--locked -C=--offline`; bare `--locked` fails). Scope and filter with `-p <PKG> -f <GLOB> -e <GLOB> -F <REGEX> -E <REGEX> -D <DIFF> --workspace --iterate` (not `--diff`). Run with `--list --list-files --check -j N -t S --baseline run|skip --test-tool cargo|nextest --shard 1/4 --shuffle/--no-shuffle`; copy and features with `--in-place --copy-target --gitignore --copy-vcs --features --no-default-features --all-features`; pass cargo test arguments after `--`. Do not re-run `--help`: flag errors mean this note or the host cheat-sheet is stale. Start with a single file or mutation family, cap the sample and time, and store output locally. Verify each scratch mutation environment and incompatible replay configuration uses isolated Cargo targets, separate from ordinary and unmutated Loom artifacts. Never use in-place mutation in the active checkout or reuse mutated artifacts for final normal checks.
3. Review exact diffs and outcomes. Separate caught, missed (viable non-equivalent survivors), equivalent (justify equivalence), unviable and timed-out mutants; leave uncertain contracts unclassified. For missed mutants distinguish weak assertions from unexercised behavior. Confirm unexpected results with a single-mutant replay or document why replay is blocked.
4. For a viable survivor that violates an established contract, authorized Harden can close the test gap with a focused test-only change. Replay the same mutant with the original and strengthened tests: it should survive the former and fail the latter at the intended assertion. Also verify the strengthened tests pass unmutated. Keep the mutant in scratch and retain only the test changes. If the runner is missing, a bounded hand-applied mutation in scratch may answer the same question; report the narrower evidence.

## Depth

For manifest-backed runs, include conditional source, Cargo manifests and lockfile, test harness, runner versions, flags and the mutation sample in method evidence. An ordinary build succeeding after instrumentation or a dependency edit does not validate the old mutation sample.

Use the shared runner to capture raw outcomes and original timeout diffs at execution. A timeout is resolved only when an exact scratch replay in the same relevant configuration fails at the intended assertion or explicit bounded liveness check. Preserve the original ID, raw outcome, replay patch and observed rejection; report raw, resolved and unresolved counts separately. An unresolved timeout keeps the required mutation gate open. See `../rust-engineering/references/gates.md`.

### Async and concurrent timeouts

Use per-mutant logs and an exact-test scratch replay to identify the Cargo target, full test name and stalled synchronization point. If a broad run does not name the test, use the changed code path to shortlist tests and replay one at a time. Record the last observed event, the expected next event, and the actor responsible for it. Run the same selected test unmutated with matching configuration, schedule and watchdog under comparable conditions. Distinguish a fault that prevents required progress from a deadline that also fails on correct code or delays in compilation, runner startup or host scheduling. If the evidence cannot distinguish them, keep the timeout unresolved.

Follow `rust-concurrency-testing` for deterministic synchronization and bounded watchdog assertions. Prefer strengthening the existing test when authorized and justified by a demonstrated gap. Do not merely increase cargo-mutants' external timeout or change production to make a mutant terminate. Preserve the original fault and relevant build/runtime settings; use the same narrowed test selector and any permitted watchdog or diagnostic changes in both comparison runs. Require an unmutated pass and a faulted run that fails at the named assertion before the outer runner kills it. Capture execution-time receipts for both runs, inventory any test-only changes, and retain the original mutation receipt and diff. Loom can complement this evidence for applicable synchronization mechanisms; it does not substitute for the exact rejecting replay.

For Deep, probe `cargo mutants --version` using the shared tool probe; record command, resolved paths, version/exit and environment identity. This is gate audit evidence, not an availability pre-check; do not hand-run `cargo mutants --version` or `--help`. Re-probe unavailable tools on resume and affected probes when the environment changes. If `cargo-mutants` becomes available, reopen manual-only coverage and run an applicable automated sample (or equivalent existing project runner); keep targeted negative replays. A failed or timed-out command does not by itself establish absence.

Default uses a targeted sample. In deep, inventory relevant mutation families and behaviors, broaden the bounded sample across high-relevance risks, and explicitly account for unsampled families. Run the selected sample and necessary same-mutant replays. A test improvement validated against a single fault is not evidence that the deep sample ran. Report required work outside the window as deferred.

For the shared fault-detection matrix, record ordinary `cargo-mutants` coverage separately from `cfg(loom)`-specific evidence. Route high-priority concurrency faults to targeted scratch replays with the relevant Loom model or deterministic runtime test. Select replays by invariant; avoid a cross-product of mutants and configurations. Record viable normal/faulty results and limitations.

## Constraints, verification, and stopping

Preserve the mutant diff, baseline status, replay command, and observable difference. A compile error or timeout does not demonstrate assertion sensitivity. For example, a limiter's changed period-boundary comparison is useful only if the configured test exercises that boundary. End the affected probe at the declared sample or deadline, a failed baseline, an unavailable runner with no viable bounded fallback, or an unresolved contract. Keep production fixes and dependency changes out of the mutation sweep itself. Return findings and any candidate tests to the invoking workflow for action under its mode.

## Report

Record eligible scope, actual sample, the outcome counts, important survivors and classifications, output path, skipped scope, and the next proposed assertion or contract question. Include async timeout diagnoses, assertions and receipt paths when applicable. Avoid a whole-crate quality claim from sampled mutants.
