---
name: runtime-triage
description: Diagnose a live symptom that depends on a device, build, timing, or manual state change. Use for intermittent behavior, conflicting observations, or guided reproduction across runs. Skip ordinary code review, deterministic unit failures, and routine benchmark runs.
---

# Runtime triage

Find the first observable difference that explains the symptom or narrows the
next test. Use the project's existing diagnostics and reuse relevant samples.
Stay within the requested scope for observation, changes, and delivery.

## Establish a comparison

- Define the user-visible action and expected result. Anchor each observation
  to the actual running build or process, environment, time window, and state
  **as observed**. Label unknowns. A setting request can fail to take effect.
- Align the action with the matching log interval or event ID. Follow the
  shortest relevant path from input to visible result. Find the last confirmed
  step and the first missing or divergent one. Missing logs can mean missing
  coverage. Compare like stages across runs.
- Pick the cheapest observation that distinguishes the leading explanations.
  State what each result would mean. Hold other inputs steady and change one
  factor where possible. If several changed, retain the comparison as a clue
  and isolate the confounder before claiming cause.
  For intermittent failures, one clean run shows only that the symptom did
  not recur in that sample.

## When the user controls the environment

Do what can be observed locally first. Ask only for the missing action or
observation. Give one short sequence with an expected signal, a bounded capture
window, when to stop, and how to restore the prior state. If contact may break,
give the whole sequence in advance with an offline way to keep a minimal local
result. When safe and useful, compare A → B → A to check reversibility.

Use existing read-only signals first. Scope any authorized capture to the
relevant event and fields. Keep raw logs, identifiers, and private payloads
local. Request only redacted observations. Stop owned collectors on completion,
interruption, or timeout and account for temporary changes. Verify restoration
or flag it as pending. Continue independent work while awaiting a manual step.

## Interpret and close

Keep only the useful deltas in context. For example, if a preview is blank
only after wake, distinguish an absent render event from a completed render
that never became visible. A fresh launch changing both process and display
state cannot isolate those explanations.

Report the matched observations, confidence, unresolved boundary, and the
next discriminating action if needed. If a fix is authorized, replay the
original failing action and a previously working control on the changed build.
Separate observed recovery, verified fix, and any pending human or target-device
acceptance. Honor the requested acceptance boundary before wider rollout.
