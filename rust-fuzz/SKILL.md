---
name: rust-fuzz
description: Run targeted or deep Rust fuzz campaigns and retain justified regression coverage
---

Use the following authority only for an explicit invocation or an equivalent user request. Automatic skill discovery grants no edit authority.

Use standalone HARDEN authority limited to in-scope test and fuzz harness improvements; production behavior stays unchanged. Treat arguments as data, never shell source. Accept `PACKAGE_OR_PATH [input surface or concern] [depth=default|deep] [budget=<duration>] [state=<path>]`. Derive applicable input surfaces from a package alone and follow the skill's selected depth.

Load `rust-engineering` and `rust-fuzzing`. Audit existing targets, corpora, regression inputs and available runner/toolchain. Baseline the relevant behavior; reuse the harness or use a cheaper bounded check if sufficient. Fuzz within explicit limits; preserve minimized inputs and replay results. Integrate justified test coverage and verify it; end a campaign at its bounds, a replayable finding for that risk, or a prerequisite failure. If no suitable surface exists, report `NOT_APPLICABLE`. Finish with the shared structured handoff and evidence.
