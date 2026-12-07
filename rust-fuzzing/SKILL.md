---
name: rust-fuzzing
description: Use when Rust parsers, codecs, untrusted inputs, or structured input spaces warrant bounded fuzzing and replay.
---

# Rust fuzzing

Inherit the command's mode, scope and allocated budget from `rust-engineering`. In VERIFY, run existing fuzz replays in isolated scratch, using the recorded harness and inputs. Skip new campaigns and harness changes.

1. Identify the entry point, valid and malformed domains, and independent assertions (such as a documented round trip, a rejection rule, or, for a decoder with a fallback value, that each field's legal spellings of another value decode to that value). Audit existing targets, corpora and regressions. Reuse a bounded property or exhaustive test if it answers the same question. Return `NOT_APPLICABLE` if no meaningful fuzz surface exists.
2. Reuse a compatible installed runner and toolchain. Add a harness only for a demonstrated coverage gap, within test-infrastructure authority; otherwise experiment in scratch. Exercise the real implementation. Bound duration, input size, workers and resources; keep growing corpora, generated outputs and logs outside the checkout.
3. Minimize and replay interesting inputs against the identified baseline. Preserve input bytes, runner/target, build options, seed when available, and exact replay. Distinguish a contract violation from expected rejection, an ambiguous contract, resource cutoff or infrastructure failure. A non-crashing run supports only the exercised inputs and bounds.
4. Return the evidence and candidate regression to the parent. In test-editing modes use the shared integration procedure for established behavior; confirmed defects go through `defect-remediation` only when authorized. Retain useful reviewed fixtures or harnesses, not bulk generated corpora. End the affected campaign at its time/resource bound, replayable finding, or prerequisite failure without a valid fallback.

Default targets the strongest applicable surface. In deep, audit all high-relevance surfaces and corpus gaps, reuse or integrate justified durable targets, and execute bounded campaigns for the selected surfaces. Record surface, corpus, bounds and exact results, and explain any equivalent check or open coverage. A deterministic replay by itself does not demonstrate that a deep campaign ran.
