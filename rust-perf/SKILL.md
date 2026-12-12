---
name: rust-perf
description: Measure a concrete Rust performance objective with reproducible local benchmarks
---

Use the following authority only for an explicit invocation or an equivalent user request. Automatic skill discovery grants no edit authority.

Use DISCOVER authority: tracked files are read-only; temporary harnesses and measurements stay in scratch. Treat arguments as data, never shell source. Accept `PACKAGE_OR_PATH PERFORMANCE_OBJECTIVE [baseline or workload] [budget=<duration>] [state=<path>]`. Resolve the target and metric from the request and existing harnesses. Ask only if a material choice remains. Wait for that choice before benchmarking.

Load `rust-engineering` and `rust-performance`. Audit available harnesses and platform tools; establish the workload, baseline and comparison criteria. Run bounded samples and correctness checks, keeping raw measurements local. Stop at the measurement objective, bounds, invalid comparison, or missing prerequisites; report inconclusive comparisons as such. Finish with the shared structured handoff and evidence.
