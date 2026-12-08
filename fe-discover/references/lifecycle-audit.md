# Frontend Lifecycle & Mount Economy Audit

Use this checklist in `fe-discover` when checking hidden-window work, mounted-and-idle resources, timers, and cleanup boundaries.

## 1. Visibility & Occlusion Gating

- Compare every continuous stream (`WebSocket`, `setInterval`, `requestAnimationFrame`, polling `refreshInterval`) against sibling streams in the same app.
- Verify both sides of gating: (a) does the streaming hook expose an `enabled` / `paused` option, and (b) do all page callers pass `enabled: pageVisible` (e.g., `useLogData()` lacking `enabled` altogether while `useConnectionData({ enabled: pageVisible })` gates it)?
- Verify whether hidden/minimized windows still receive, parse, slice, or render data.
- Verify Canvas / chart animations cancel `requestAnimationFrame` on unmount and pause or throttle when `document.hidden` or unfocused.

## 2. Mount Economy

- Inspect layouts, sidebars, and persistent bars for dialogs/viewers mounted while closed.
- Flag components that fire backend commands, `useQuery`/`useSWR`, `listen()`, or `onResized` on mount even when their UI is closed (`open === false`), instead of gating with `enabled: open` or conditional mounting (`{open && <Viewer />}`).
- Check heavy editors (e.g. Monaco) for lazy singleton loading, `keepCurrentModel={false}`, and `.dispose()` on unmount.

## 3. Cleanup & Resource Bounds

- **Async registration race (React StrictMode):** `listen()` / `appWindow.onFocusChanged()` return Promises. Verify cleanup uses a `disposed` flag so an unmount before Promise resolution invokes `unlisten()` immediately when it resolves.
- **Observers & global listeners:** Every `ResizeObserver`, `IntersectionObserver`, `MutationObserver`, and `window.addEventListener` must disconnect/remove in `useEffect` cleanup; one-shot observers (e.g. lazy card reveal) should disconnect after first trigger.
- **Unbounded caches & dangling timers:** Check module-level `Map` caches (icon cache, delay cache, row snapshot cache, time-label cache) for max-size bounds or TTL eviction rather than infinite growth. Check `Promise.race` timeouts for `clearTimeout` cleanup on fast settle.
- **Web Workers:** Verify worker clients use reference counting and call `worker.terminate()` when consumers drop to 0.
