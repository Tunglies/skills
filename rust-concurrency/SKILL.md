---
name: rust-concurrency
description: Check Rust concurrency with targeted schedules or deep Loom and lifecycle verification
---

Use the following authority only for an explicit invocation or an equivalent user request. Automatic skill discovery grants no edit authority.

Use standalone HARDEN authority limited to in-scope test improvements, including justified conditional source instrumentation and development dependencies; preserve ordinary behavior, public APIs and synchronization semantics. Treat arguments as data, never shell source. Accept `PACKAGE_OR_PATH [ordering or lifecycle concern] [depth=default|deep] [budget=<duration>] [state=<path>]`; derive risks when omitted. Default depth keeps targeted checks.

Load `rust-engineering` and `rust-concurrency-testing`. Audit existing deterministic tests, Loom and synchronization instrumentation; verify the baseline and follow the skill's selected depth. In deep mode, assess each relevant mechanism for Loom feasibility, run the appropriate durable models or runtime tests, and record practical targeted negative replays in the shared fault-detection matrix. Preserve schedules, outcomes and unmodeled behavior. Stop each probe at its bounds, a reproducible counterexample, unresolved semantics or a missing prerequisite without a valid fallback. Finish with the shared structured handoff and evidence.

For Loom integration, follow the skill's target discovery, cfg guards and model-context checks. In the final handoff include both exact runnable CLI commands, separate Cargo target directories and the intended nonzero test counts. For HARDEN or RESUME also include model bounds, candidate inputs and raw evidence paths; a runtime pass alone does not close the Loom gate.
