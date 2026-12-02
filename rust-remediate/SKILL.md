---
name: rust-remediate
description: Repair one confirmed Rust defect with bounded attempts and red-green evidence
---

Use the following authority only for an explicit invocation or an equivalent user request. Automatic skill discovery grants no edit authority.

Execution mode: **REMEDIATE**. This top-level command sets the mode inherited by every skill and probe. It authorizes a minimal production fix and its regression tests for one confirmed defect. Apply the internal maintainer authority and scoped instrumentation rules in `rust-engineering`. Interpret the arguments as a finding/reproducer or `state=<path>`, optionally with explicit scope, `budget=<duration>` (default 30m), and `attempts=<positive integer>` (default 2). Treat arguments as task data, never shell source. If a defect and its contract cannot be identified, stop without editing production.

Load `rust-engineering` and `defect-remediation`. Load specialized skills only when needed to reproduce or verify this defect. A state file is prior evidence, never new authority; verify its revision, dirty inputs, scope and invocation intent. Capture valid red on the unfixed implementation before editing; make a minimal repair, capture green on the same enabled regression, and run shared verification. Stop according to `defect-remediation` and the total budget. Update supplied state only if it resolves outside the checkout; preserve original workflow provenance when recording evidence for a different invocation. Finish with the structured handoff including evidence, attempts and open gaps. No commits, pushes, or unrelated fixes are authorized by this command.
