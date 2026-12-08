# Data Copying & Subscription Fragmentation Audit

Use this checklist in `fe-discover` when investigating redundant cloning, heap churn, listener duplication, or state fan-out.

## 1. Subscription Fragmentation Checks

- **Event bus vs ad-hoc listeners:** Verify whether IPC/desktop `listen()`, WebSocket, or DOM global listeners are centralized in one bus/singleton or registered independently per component/hook mount.
- **Nested hook multiplication:** Trace every custom hook into its internal hooks. A component calling `useVisibility()` AND calling a domain data hook (which internally calls a monitor hook -> `useVisibility()`) registers **2x** window/DOM listeners and IPC probes for one visibility state.
- **Per-row / per-card subscriptions:** Inspect virtualized rows, list cards, table rows, and stream items. Flag per-item timers, WebSockets, or `listen()` calls. Accept shared singletons (e.g., one module clock via `useSyncExternalStore`).
- **Replace-semantics listener maps:** Watch for `map.set(key, listener)` without refcounting or a `Set`. A second subscriber silently overwrites the first, and the first unmount deletes the key.
- **Unstable listener dependencies:** Inline `onScroll`, `onMessage`, or `handleNotice` callbacks passed into `useEffect([cb])` detach/reattach listeners or tear down entire event buses on every render.

## 2. Repeated Data Copying & Hot-Path Allocations

- **Clones & serialization:** Flag `structuredClone`, `JSON.parse(JSON.stringify(...))`, `cloneDeep`, or full-document `.split(/\r?\n/)` before passing to a parser.
- **Hot-path array rebuilds:** Inspect 50ms–1000ms ticks (logs, traffic, connections, animations):
  - `[...arr]` + in-place `.sort()` per flush (`O(n log n)` + array allocation every tick).
  - `.map(...).sort(...).map(...)` building multiple intermediate arrays and formatted strings (`localeCompare` keys) on every tick.
  - Full-cap ring rebuilds (`base.slice(drop).concat(incoming)`) firing even when hidden.
- **High-frequency `localStorage` writes:** Flag `localStorage.setItem` / `JSON.stringify` inside `mousemove`, `touchmove`, `scroll`, or `useEffect` triggered by data-refresh identity changes.
- **Eager template string formatting:** Flag `debugLog(\`...\`)` where the debug flag is checked *inside* the function after callers already formatted strings inside tight loops/batches.

## 3. State & Cache Overlap vs Reference Sharing

- **Context selector fan-out:** React `useContext` / `use(Context)` compares the *context value*, not a selector slice. Every top-level state replacement re-renders all selector callers unless split or backed by `useSyncExternalStore`.
- **Anti-false-positive rule (MUST verify before reporting):**
  - Writing the **same object reference** to both a snapshot `Map` and an SWR/TanStack Query cache (`setCacheData(key, ref)`) is **reference sharing**, NOT duplicate data copying.
  - Structural sharing that preserves unchanged sub-objects and returns `previous` when equal is an optimization, NOT a copy defect.
  - Module-level `const EMPTY = []` / `FALLBACK_DATA` constants passed to hooks prevent identity churn; only inline `[]` / `{}` literals on every render cause churn.
