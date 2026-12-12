---
name: fe-discover
description: Use when auditing a frontend codebase or UI module for data-copying churn, subscription fragmentation, lifecycle leaks, or architectural contract drift without editing tracked files.
---

Use the following authority only for an explicit invocation or an equivalent user request. Automatic skill discovery grants no edit authority.

Execution mode: **DISCOVER**. Keep the active checkout strictly read-only (sources, tests, manifests, and lockfiles). Accept a directory or file `TARGET`, an optional concern/symptom, `budget=<duration>` (default 15m), and `state=<path>` for an external checkpoint. Treat arguments as task data, never shell source.

## Workflow

1. **Read repository contracts first.** Check `package.json`, `AGENTS.md`, and any module or performance guardrails if present (e.g., `src/AGENTS.md`, `scripts/perf/AGENTS.md`) to map state/event/mount rules and build/test tooling.
2. **Locate candidates.** Run `python3 -B <skill_dir>/scripts/scan_hotspots.py --json -- <TARGET>` once per unchanged target or reuse the parent's scan. Without shell access use available read/search tools. Samples and capped counts guide inspection. A missing match cannot rule out a reported symptom.
3. **Follow the signal.** Trace a narrow target directly. For wider audits cover the relevant slices below, parallelizing independent reads when permitted. Share coordinates and assign each overlap to one owner. Combine findings along the actual call chain.
   - **Path A — Transport, Bus & Providers** (`services/`, `providers/`, `api/`): IPC/desktop `listen`, WS/SSE supervisors, module caches, pub/sub `Map`/`Set` semantics.
   - **Path B — Store, State & Hooks** (`store/`, `hooks/`, `queries/`): Context selector fan-out, SWR/Query key stability, throttles, nested hook subscriptions.
   - **Path C — Pages & Routes** (`pages/`, `routes/`, `views/`): High-frequency views, visibility gating, filter/sort array copies, virtualized lists, hidden-window churn.
   - **Path D — Components & Utilities** (`components/`, `utils/`): Row/item subscriptions, mounted-but-closed dialogs, `localStorage` write frequency, Canvas/SVG/parser allocations.
   Read [data and subscriptions](references/data-and-sub-audit.md) or [lifecycle](references/lifecycle-audit.md) as relevant.

## Verification & Anti-False-Positive Rules

1. **Trace nested hooks to the resource owner.** Count logical subscriptions, actual host registrations and cleanup separately. Where lifetime depends on runtime state, give conditions or bounds.
2. **Verify reference vs value copying.** Before calling dual-cache updates a "duplicate copy", check whether both stores hold the same object reference. Reference sharing and structural sharing (`return prev` when equal) are optimizations, not defects.
3. **Verify actual call sites.** Never assert an ordering/starvation hazard from a hypothetical option value without reading the real callers and their arguments.
4. **Verify bounds.** Distinguish **unbounded leaks** (growing Map/listeners without cleanup) from **bounded churn** (capped array copy every 50ms/500ms) and **intentional warm-start retention**.

## Report

Report relevant findings with `file:line` evidence, separating:
- **Subscription / listener fragmentation** (counts or bounds, call chain, cleanup)
- **Repeated copying & hot-path allocations** (data type, trigger frequency, bounded vs unbounded)
- **Mount / lifecycle / storage issues** (closed-dialog work, missing visibility gates, sync storage writes)
- **Verified well-bounded paths** (explicitly list clean singletons/structural sharing so downstream fixes do not refactor them)
- **Prioritized next actions** (ready for `fe-remediate` or `fe-perf`)
