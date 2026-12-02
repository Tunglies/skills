---
name: rust-property
description: Check Rust properties with targeted regressions or deep generated state-space verification
---

Use the following authority only for an explicit invocation or an equivalent user request. Automatic skill discovery grants no edit authority.

Use standalone HARDEN authority limited to in-scope test-only improvements; production behavior stays unchanged. Treat arguments as data, never shell source. Accept `PACKAGE_OR_PATH [property or concern] [depth=default|deep] [budget=<duration>] [state=<path>]`; derive candidate properties when omitted. Default depth keeps targeted checks.

Load `rust-engineering` and `rust-property-testing`. Audit existing tests/models and toolchain, establish a baseline, then follow the skill's selected depth. In deep mode, justify coverage of individual transitions and histories, run durable bounded exhaustive tests or Proptest, and record targeted negative replays for high-priority properties in the shared fault-detection matrix. Preserve minimized inputs and seeds. Report confirmed defects for remediation; leave unspecified behavior undecided. Stop each property at its bounds, replayable counterexample, or blocker. Finish with the shared structured handoff and evidence.
