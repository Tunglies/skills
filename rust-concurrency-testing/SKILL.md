---
name: rust-concurrency-testing
description: Use when Rust atomics, locks, async ordering, cancellation, or intermittent concurrent failures make schedule coverage material.
---

# Rust concurrency testing

## Purpose and applicability

Expose ordering failures with a deterministic scenario or bounded schedule exploration. Use for shared-state invariants and interleavings that ordinary stress runs cannot reliably replay.

Inherit the top-level execution mode and available probe budget from `rust-engineering`. In VERIFY, rerun existing Loom checks, schedules or recorded replays in isolated scratch. Recorded instrumentation and negative replays may be reproduced there; do not author new instrumentation or integrate it.

## Workflow

1. Identify the state owner, actors, operations, invariant, and suspected ordering. Use the real API with controlled clocks, barriers or channels first; use paused runtime time for timer logic where already supported. Avoid sleeps as ordering assertions.
2. Reuse the project's Loom harness when alternate schedules matter. Consider integrating a new small model only when the production logic and relevant synchronization can be exercised faithfully under test configuration without changing public APIs or normal builds. Keep Tokio-dependent cancellation/lifecycle behavior in deterministic runtime tests when Loom cannot represent it. Follow the target, cfg and execution checks below.
3. Start with the smallest actor/operation count. Bound preemptions, branches, or time with controls supported by the installed harness. Save the shortest failing operation order or replay trace, exact assertion and configuration.
4. A replayable schedule for established behavior can close a test gap even when production passes. In authorized Harden, retain a deterministic test using existing test controls and real APIs, such as a channel-gated cancellation handoff or an observable resource-release assertion. Verify that the test detects a plausible ordering or cleanup fault in scratch. If Loom is unavailable, use a bounded deterministic replay where it answers the question and report the schedules it cannot cover.

## Loom integration checks

1. Discover the model's Cargo target from the package manifest, model source and existing CI or runner recipe. Use `cargo metadata --no-deps --format-version 1` to confirm target kind, name and source path when needed. Select the actual target: for example, `--lib` with the model module filter for library unit tests, or `--test <actual-name>` for an integration target. Do not assume `--test loom`. Record the package, target, filter, cfg and features in the executable command.
2. Guard ordinary test functions, modules or integration test crates that construct or otherwise access cfg-switched synchronization with `#[cfg(not(loom))]` (combine with `test` where appropriate). Guard Loom-specific tests with `#[cfg(loom)]`. In a Loom test, construct, use and drop instrumented values inside the `loom::model` or `loom::model::Builder::check` closure, including through setup and teardown helpers. Check transitive access through the crate API as well as direct use of Loom types.
3. Run the ordinary suite without `cfg(loom)` and the exact model target with the repository's Loom cfg/feature recipe. For an integration target, confirm the library it links is instrumented: a library adapter guarded only by `cfg(test)` is not active there. Use distinct external Cargo target directories for ordinary, unmutated Loom and scratch fault replays. Inspect each run's executed test names and counts: both intended suites must run a nonzero number of tests. Verify ordinary-test exclusion from the source guards; if execution evidence is needed, list tests under Loom cfg in the affected targets without the model filter. A filtered run can hide unguarded tests, and a listing does not count as test execution.

## Bounded async liveness checks

Establish ordering with explicit handshakes, barriers, channels, or a controlled poll. Do not use arbitrary sleeps to order actors. When a plausible fault can prevent progress, bound the affected callback-entry wait, notification wait, worker completion/join, or asynchronous operation with a test-local watchdog that names the missed milestone. Use a bound justified by the harness and baseline, not as the ordering mechanism. A watchdog driven by the stalled executor cannot bound a blocking join or non-yielding operation; use an independently observable completion signal or an independently driven bound as appropriate. Keep failure teardown bounded so the assertion is observable.

For a wakeup contract, establish that the waiter is already blocked (for example, confirm registration or observe the relevant pending poll) before releasing the permit, then observe that same waiter's progress. An “about to wait” signal does not establish blocking. Fresh permit reacquisition checks availability only. Use applicable Loom models as complementary evidence for atomic and synchronization mechanisms; keep runtime-specific wakeup and cancellation claims tied to deterministic runtime checks. Reuse sufficient existing checks and add bounds only where they address a meaningful liveness gap.

## Deep completion gate

For manifest-backed HARDEN or RESUME, record distinct `concurrency` and `loom` dispositions. One deterministic runtime check cannot pass the `loom` gate. Record mechanism-specific models, bounds and artifact fingerprints, or justify non-applicability per the gate protocol.

Whole-stack instrumentability is not the test for applicability. Inspect actual atomics/CAS, claim/release, transaction coordination, resource acquisition and cleanup; evaluate component models of real production coordination and conditional verification adapters. State whether each model exercises production synchronization or production orchestration with instrumented test implementations, and what remains unmodeled. For Tokio-specific behavior use deterministic schedules. Permit reacquisition after release does not prove that an already-blocked waiter was woken; establish that it was blocked and observe its progress when wakeup is the contract.

Default depth can finish with a targeted deterministic schedule. In deep, inventory distinct synchronization mechanisms and invariants: atomics, claims, permits, lifecycle, cancellation and optimistic updates where relevant. Audit deterministic tests, Loom integration and cfg/features. For each mechanism decide whether Loom can exercise the real logic and synchronization faithfully. Reuse or integrate durable models for justified modelable logic; authorized conditional test synchronization must preserve APIs and normal builds. Do not duplicate the production algorithm.

Run durable models and ordinary tests. Record bounds, counts, uninstrumented synchronization, unmodeled actors and omitted schedules; consider widening useful bounds when affordable. Use deterministic Tokio tests for runtime-specific behavior. The need for a conditional source adapter or justified development dependency is not a reason to skip applicable Loom integration. In HARDEN, integrate the smallest faithful adapter allowed by scope; preserve ordinary APIs, behavior and synchronization semantics. If a required model is deferred or blocked, name the actual prerequisite, residual scheduling risk and exact next action; keep the gate open unless equivalent evidence covers the same risk. Demonstrate effectiveness of important models with targeted negative Loom replays in isolated scratch where appropriate; route faults to Tokio or other checks when they provide better evidence. Record configuration-specific results in the shared fault-detection matrix. One passing model or schedule does not close unrelated mechanisms.

## Constraints, verification, and stopping

Keep authorized temporary instrumentation in scratch. A copied model can motivate investigation but does not confirm what the production implementation does by itself. Record intended tests actually run, model bounds, and unmodeled primitives. End the affected probe at the declared bounds, a stable counterexample, missing instrumentation with no valid fallback, or unknown ordering semantics. Return findings and any candidate tests to the invoking workflow for action under its mode. A bounded green run does not prove race freedom.

## Report

Give the invariant, actors, minimum schedule, settings, failing/passing assertion, test counts, raw trace path, and model omissions. Whenever Loom is used, give the exact executable CLI command with the discovered Cargo target, cwd, filter, flags/features, environment and Cargo target directory. For integration include exact reproducible CLI commands for both ordinary and Loom configurations with separate target directories, and report the observed result and intended test count for each.
