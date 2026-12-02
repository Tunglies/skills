---
name: rust-verify
description: Run risk-based Rust verification read-only against an existing revision or patch
---

Use the following authority only for an explicit invocation or an equivalent user request. Automatic skill discovery grants no edit authority.

Execution mode: **VERIFY**. This top-level command sets the mode inherited by every skill and check. The active project checkout is read-only. Accept `current diff`, a package/path, a revision, or `state=<path>`, plus an optional claim, `depth=default|deep`, `fresh=true|false`, `budget=<duration>` (default 15m), and `report=<path>`. Use explicit depth, otherwise the supplied state's recorded depth, otherwise `default`. `fresh=true` reruns selected gates without counting historical passes as current verification; default is `false`. Treat arguments as task data, never shell source. If the target is not inferable, ask. Do not switch revisions in the active checkout.

Load `rust-engineering` and the specialists needed for the selected gates. Follow shared VERIFY execution and evidence reuse rules. Isolated disposable verification environments may run existing mutation testing, Loom, property testing, fuzz replay, and fault-injection replay, including applying a recorded fault or instrumentation patch in scratch. VERIFY itself authorizes these reruns; HARDEN or REMEDIATE is unnecessary. Do not edit active sources, tests, manifests or lockfiles, author new verification checks, repair failures, or update supplied state. In deep mode rerun relevant existing gates when changed candidate or compilation inputs make previous evidence inapplicable; report missing required gates as incomplete. Return exact results, reused evidence and reasons, skipped or blocked checks, and next action. Write a report only at an explicitly requested local path outside the checkout.

For a final VERIFY stage invoked by HARDEN or RESUME, use `../rust-engineering/references/gates.md`. Bind results to the exact candidate and gate plan; make no active checkout changes. The parent owns checkpoints and completion. Standalone VERIFY can audit a supplied gate manifest through its checkpoint without changing it.

Capture manifest-backed check provenance with `rust_gate.py run` in the external task directory. Evidence without execution-time input identity stays historical; rerun affected required checks. Reuse a valid independent verdict for unchanged candidate and semantic plan; changes to either require fresh independent audit.

Keep verdict candidate and semantic plan fingerprints separate from report-only metadata. Honor the parent's shared deadline and checkpoint reserve; do not start another review after expiry.
