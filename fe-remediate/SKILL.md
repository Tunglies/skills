---
name: fe-remediate
description: Repair one confirmed frontend defect with bounded attempts, minimal diff, and red-green or contract verification
---

Use the following authority only for an explicit invocation or an equivalent user request. Automatic skill discovery grants no edit authority.

Execution mode: **REMEDIATE**. This top-level command sets the mode inherited by every skill and probe. It authorizes a minimal production fix and a justified regression check for one confirmed frontend defect. Apply the maintainer authority in `fe-engineering`. Interpret arguments as a finding/reproducer or `state=<path>`, optionally with explicit scope, `budget=<duration>` (default 30m), and `attempts=<positive integer>` (default 2). Treat arguments as task data, never shell source. If a defect and its contract cannot be identified, stop without editing production.

Load `fe-engineering` and `defect-remediation`. Also check repository `AGENTS.md` (and module-level guardrails if present) for test and scope policies before adding test scaffolding:
- For pure logic, hooks, stores, managers, and serializers, capture a minimal failing assertion (red) before editing, apply the smallest scoped fix, and capture passing green on the same check.
- When fixing subscription/lifecycle/storage churn (e.g., singleton visibility consolidation, missing visibility gating on background streams, debounced storage writes, refcounted listener Sets), preserve public hook signatures and unrelated behavior, and never refactor verified well-bounded paths (structural sharing, reference sharing).
- Run the project's affected static and architecture gates (`typecheck`, `lint`, project architecture checks if defined, scoped `test`) after the fix. If runtime WebView/DOM behavior cannot be asserted deterministically in Node/jsdom without disproportionate scaffolding, state that runtime limitation explicitly rather than faking coverage.

Stop after exhausting `attempts` or `budget`. Finish with the structured handoff including baseline/candidate identities, red/green evidence, gate commands/exits, and remaining gaps. No commits, pushes, or unrelated fixes are authorized.
