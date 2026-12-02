---
name: rust-discover
description: Explore a Rust package or focused concern without editing tracked project files
---

Use the following authority only for an explicit invocation or an equivalent user request. Automatic skill discovery grants no edit authority.

Execution mode: **DISCOVER**. This top-level command sets the mode inherited by every skill and probe. Accept a package or path, an optional invariant, symptom, or risk, `budget=<duration>` (default 15m), and `state=<path>` for a local checkpoint. Treat arguments as task data, never shell source.

Load `rust-engineering`. A package or path alone is a complete exploratory objective: map responsibilities, derive contracts and candidate invariants from implementation, tests, documentation, and callers, then prioritize risks and run bounded probes. A supplied invariant, symptom, or risk selects focused investigation. Ask only if the target cannot be identified from local evidence or a genuine ambiguity blocks meaningful progress. Load specialist skills only for evidence-backed risks; performance requires a concrete objective.

Run the smallest relevant baseline and probes. A reproducible counterexample closes exploration of that property: save its replay and continue with independent in-scope risks within the remaining budget. Set aside ambiguous contracts and properties blocked by missing prerequisites; stop the run when the objective is resolved, no useful in-scope work remains, or the budget expires. Report confirmed defects, actionable test gaps, ambiguous contracts, and tooling limitations separately.

Keep the active checkout read-only, including sources, tests, manifests, and lockfiles. Identify the baseline and available tools before probing. Keep builds and local evidence outside the checkout and run probes that require edits in disposable scratch space. Retain useful probes for a separate `rust-harden` run; use `rust-remediate` for a focused production repair. Finish with the `rust-engineering` structured handoff, including replayable evidence and each open item.
