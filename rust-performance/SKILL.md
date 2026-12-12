---
name: rust-performance
description: Measure and verify Rust performance using reproducible benchmarks and local profiling when a concrete performance objective exists.
---

# Rust performance engineering

## Activation

Use only for a measured bottleneck, a performance-sensitive change with a concrete objective, an explicit regression claim, or a requested benchmark baseline. Do not introduce performance infrastructure into every crate.

Inherit the top-level execution mode and available probe budget from `rust-engineering`. In VERIFY, run existing benchmarks or checks only. A performance focus does not grant production-edit authority; return evidence to the invoking workflow for action under its mode.

## Tool selection

- Reuse existing project benchmarks before introducing a framework. On Apple Silicon macOS, prefer native Criterion timing and Samply profiling when appropriate and already available. Use Gungraun only on supported setups.
- Criterion: native timing and throughput.
- Samply: local runtime sampling and hotspot identification.
- Gungraun: instruction-count comparisons on supported Linux setups.

## Workflow

For a baseline alone, repeat the same workload on the identified version. Record absolute results, variability, correctness and a replay command. Stop there. Use paired runs and relative metrics only for a requested comparison with a real candidate.

1. Define the objective, acceptance criterion, and representative workloads. Establish a reproducible baseline and compare with an identified candidate when available.
2. Use identical harnesses, inputs, semantics, toolchains, and build profiles. Separate setup, steady state, and contention.
3. For comparisons, alternate execution order across independent pairs. Preserve raw outputs, build identity, and environment locally. Compare absolute costs and relative changes; distinguish measurement uncertainty from repeatable regressions.
4. Verify functional correctness before recommending an optimization. A prepared Linux instruction-count recipe is not a run.

## Constraints, verification, and stopping

Do not claim equivalence without measurements. A run-to-run range is not a confidence interval. Instruction counts are not wall-clock results; sub-nanosecond batched throughput is not isolated call latency. Do not optimize insignificant changes without a relevant workload, compare unequal behavioral semantics, or weaken correctness. Keep profiles local; do not upload or add telemetry. End the affected measurement at the agreed sample/time budget, a resolved measurement objective, an invalid comparison, or unavailable tooling/platform. Report inconclusive measurements as such and distinguish prepared from executed checks.

## Report

Record hardware, OS, toolchain, profile, baseline/candidate and binary identities, workload definitions, absolute results and any relative changes, uncertainty and reproducibility, correctness checks, exact commands, local artifact paths, limitations, and recommendation.
