---
name: rust-mutation
description: Find Rust assertion gaps with targeted or deep mutation testing
---

Use the following authority only for an explicit invocation or an equivalent user request. Automatic skill discovery grants no edit authority.

Use standalone HARDEN authority limited to in-scope test-only improvements; production behavior stays unchanged. Treat arguments as data, never shell source. Accept `PACKAGE_OR_PATH [concern] [depth=default|deep] [budget=<duration>] [state=<path>]`; derive mutation candidates when only the target is given. Follow the skill's depth-specific sample and evidence requirements.

Load `rust-engineering` and `rust-mutation-testing`. Resolve scope, audit existing tests, runner/configuration and evidence, verify or reuse a matching unmutated baseline, then follow the mutation procedure. A bounded scratch replay can substitute for an unavailable runner. Integrate demonstrated gaps and verify the intended assertion on the same viable mutant plus the unmutated candidate. Stop the affected item at its bound, an invalid baseline with no fallback, or an ambiguous contract; continue independent candidates within budget. Finish with the shared structured handoff and evidence.

In deep mode, contribute configuration-specific normal and faulty results to the shared fault-detection matrix. Keep the ordinary mutation sample separate from targeted Loom or runtime replays.

For handoff to HARDEN or RESUME, include the sample or replay parameters, method input fingerprint and evidence paths. Check relevant conditional sources, manifests and lockfile again before reusing a result.

For manifest-backed runs preserve the automated runner's raw outcomes and original diffs with the shared evidence runner. Separate exact-replay-resolved timeouts from unresolved timeouts; only the intended assertion or bounded liveness rejection in the equivalent configuration resolves one.
