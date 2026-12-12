---
name: fe-performance
description: Measure and verify frontend performance, memory retention, or render/IPC cost with reproducible local benchmarks when a concrete performance objective exists
---

# Frontend performance engineering

## Activation

Use only for a measured bottleneck, a performance-sensitive change with a concrete objective, an explicit regression claim, or a requested benchmark baseline. Do not introduce performance scaffolding across unrelated modules.

Inherit the top-level execution mode and available probe budget from `fe-engineering`. In DISCOVER or VERIFY, keep tracked files read-only and place temporary harnesses and raw measurements in scratch. A performance focus grants no production-edit authority.

## Measurement layer separation

Label and isolate the measurement layer explicitly; never substitute one layer's evidence for another:
- **Pure JS / algorithm microbenchmarks** (`vitest bench`, Node timing): pure functions, sorters, parsers, samplers, structural-sharing reducers.
- **Browser / Vite runtime profiles** (Playwright/Chromium DevTools traces, heap snapshots, React Profiler): render commits, layout/paint cost, JS heap allocation rate.
- **Native WebView / desktop runtime adapters** (e.g., repository perf harnesses, native WebContent RSS, desktop IPC latency, OS visibility/occlusion behavior): native WebView memory, FPS, and IPC paths. Follow any repository performance-harness rules if present — never substitute Vite/Chrome for native WebView evidence, and never mutate daily user config/runtime services.

## Workflow

For a baseline alone, repeat the same workload on the identified version. Record absolute results, variability, correctness and a replay command. Stop there. Use paired runs and relative metrics only for a requested comparison with a real candidate.

1. Define the objective, acceptance metric, representative workload (e.g., connection count, log rate, proxy group size), and target layer.
2. Match harnesses, build profiles (never compare dev-mode React StrictMode against production bundles), datasets, visibility state, and OS/WebView runtime across baseline and candidate.
3. For comparisons, balance run order across pairs (A/B, B/A). Capture raw outputs, build/revision identity, hardware/OS, and environment locally outside the checkout.
4. Verify behavioral equivalence before recommending any optimization. Report inconclusive or noisy runs honestly; distinguish prepared-only harnesses from executed runs.

## Constraints and report

Do not claim equivalence or speedup without executed paired measurements. Do not upload telemetry or alter functional semantics to game metrics. Record hardware, OS, Node/WebView/browser versions, build mode, workload, measured version identities, applicable run metrics, uncertainty, correctness checks, exact commands, local artifact paths, and limitations.
