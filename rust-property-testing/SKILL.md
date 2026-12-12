---
name: rust-property-testing
description: Use when a Rust input space, boundary arithmetic, or state sequence is too broad for a few examples, or a proptest case needs replay.
---

# Rust property testing

## Purpose and applicability

Test an independently supported invariant against generated inputs or operation sequences, and turn failures into small, replayable examples.

Inherit the top-level execution mode and available probe budget from `rust-engineering`. In VERIFY, run existing property tests or recorded replays in isolated scratch, including normal runner output and failure persistence there. Skip new generators, oracles, and integration.

## Workflow

1. Derive the property from a public contract, callers, or an independent small model. Separate undefined cases before constraining the generator. For stateful modules, generate short operation histories and compare observable results and state after each step against an independent reference model. Include meaningful boundary values. For a decoder, probe spellings of a non-fallback value. Assert the decoded result only for spellings supported by the field's contract. With implementation-only evidence, use common lexical forms as scratch probes, record the input and actual fallback, and leave acceptance open. Ask which interpretation to enforce if a durable test or repair depends on it. Continue independently specified cases.
2. Reuse the project's property tests or bounded exhaustive model first; add Proptest only when generation or shrinking meaningfully extends coverage and integration is authorized. Run saved regressions first, then a bounded campaign with recorded case count, RNG/seed when supported, shrink budget and tool version. Confirm the intended test ran and exercises the actual implementation. Redirect scratch failure persistence to the evidence area.
3. Let the case shrink, then replay the smallest input on the baseline. Preserve the failure-persistence entry and literal minimized values: the latter remain useful when generator shape or proptest versions change. For example, the limiter preserved a near-`u64::MAX` timestamp alongside the saved seed, and added a named overflow-boundary test.
4. If a probe covers a missing case of an established property and production passes, treat it as a test gap. In Discover, save the probe and replay externally. In authorized Harden, prefer a named literal boundary or short operation history when sufficient; retain a bounded property test when input variety matters. Check that an independently specified oracle rejects a plausible fault in scratch, then run the retained test against unchanged production.

## Deep completion gate

Default depth can finish with targeted deterministic coverage. In deep, audit existing suites, generators, oracles and persistence. For meaningful stateful logic, cover individual transitions and multi-operation histories against the real implementation, preferably using an independent reference model. Consider repeated edits and transactions, failed operations, rollback, finalization and held snapshots where relevant; record omissions. Reuse suitable bounded exhaustive tests or Proptest. Add Proptest only if it gives meaningful coverage beyond bounded exhaustive testing and integration is authorized.

Justify the selected input classes, reachable states, transitions and history bounds; for bounded exhaustive checks explain why the enumerated space or equivalence classes suffice. A deterministic table or a single successful test invocation does not establish this. Execute the durable suite and record cases, domains, bounds, seeds and minimized counterexamples when applicable. For high-priority properties, replay plausible faults in isolated scratch against the durable tests, checking that the intended oracle fails. Report results and limitations in the shared fault-detection matrix. If required coverage, execution or practical negative validation remains open, record the missing work and return an incomplete disposition.

## Constraints, verification, and stopping

Do not copy the production algorithm as the oracle, filter away difficult valid inputs, or convert an ambiguous expectation into an assertion. If a case fails, verify the minimized input still fails for the intended reason. End the affected probe at the case/time/shrink budget, a reproducible minimum, or an unsettled contract. Return findings and any candidate tests to the invoking workflow for action under its mode. Lack of a failure supports only the exercised generator and budget.

## Report

Record property and source, generator domain and omissions, case count and seed setup, original and minimized inputs, persistence path, replay command and result.
