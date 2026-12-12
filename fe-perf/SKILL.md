---
name: fe-perf
description: Measure a concrete frontend performance, render, or WebView memory objective with reproducible local benchmarks
---

Use the following authority only for an explicit invocation or an equivalent user request. Automatic skill discovery grants no edit authority.

Use DISCOVER authority: tracked project files stay read-only; temporary harnesses and raw measurements stay in scratch. Treat arguments as task data, never shell source. Accept `TARGET PERFORMANCE_OBJECTIVE [baseline or workload] [budget=<duration>] [state=<path>]`. Resolve the target and metric from the request and existing harnesses. Ask only if a material choice remains. Wait for that choice before benchmarking.

Load `fe-engineering` and `fe-performance`. Audit existing project benchmarks or native measurement adapters (such as `scripts/perf/`) before creating scratch probes; establish the workload, layer boundary (JS microbenchmark vs browser vs native WebView), baseline, and comparison criteria. Run bounded samples and correctness checks, keeping raw measurements local outside the checkout. Stop at the resolved objective, bounds, invalid comparison, or missing prerequisites; report inconclusive comparisons as such. Finish with the shared structured handoff and evidence.
