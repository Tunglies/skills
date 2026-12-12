---
name: fe-engineering
description: Use when scoping, auditing, verifying, or hardening frontend TypeScript/React/WebView work where module boundaries, subscription hygiene, reproducible checks, or handoff evidence matter.
---

# Frontend engineering

## Purpose and scope

Make frontend engineering decisions from local, revision-bound evidence. The active top-level command sets the execution mode (`DISCOVER`, `HARDEN`, `REMEDIATE`, `VERIFY`) for all phases and specialists. Repository rules (`AGENTS.md` and any module or performance guardrails if present), tool permissions, and narrower user constraints always apply.

### Internal maintainer authority

For internal maintainer invocations of `fe-harden` and `fe-remediate`, the invocation authorizes in-scope discovery, justified test integration, and minimal repair of confirmed defects without external issue churn, unless a governing repository rule explicitly requires one. Never create issues, commits, pushes, or pull requests unless explicitly requested. Respect repository test-economy rules: do not add speculative defensive code or bulk test files.

| Mode | Authorized work |
| --- | --- |
| **DISCOVER** | Read-only for tracked project files; hotspot scans, multi-path exploration, and scratch probes. |
| **HARDEN** | Retain justified tests and minimal fixes for confirmed defects; never refactor well-bounded paths. |
| **REMEDIATE** | Minimal production fix and justified regression for one confirmed defect (`attempts=2` default). |
| **VERIFY** | Active checkout strictly read-only; execute existing gates and audit evidence. |

## Workflow and routing

1. Read repository instructions (`package.json`, `AGENTS.md`, and any module/perf guardrails if present) and resolve `TARGET`, mode, depth (`default` or `deep`), and budget (`fe-harden`/`fe-remediate`: 30m, deep Harden: 45m; `fe-discover`/`fe-verify`/`fe-perf`: 15m).
2. Route risks to the matching capability without duplicating work:
   - **Subscription fragmentation, data copying, lifecycle/mount churn** → `fe-discover` (reuse the scan and trace relevant owners).
   - **Static, contract, and existing test gates** → `fe-verify` (`typecheck`, `lint`, project `arch` checks if defined, `test`, `build`).
   - **Concrete render, memory, or WebView performance objective** → `fe-performance` (keep JS/Vite probes strictly separate from native WebView evidence).
   - **Confirmed defect repair** → `defect-remediation` (via `fe-remediate` or `fe-harden`).
3. For `HARDEN` and `RESUME`, manage canonical state under `${XDG_STATE_HOME:-$HOME/.local/state}/fe-engineering/` via `scripts/fe_gate.py` and `references/gates.md`. Keep all logs, receipts, and scratch artifacts outside both the active project and skills checkouts.
4. For final verification, prefer independent read-only review via `fe-verifier` (`references/verifier.md`). If unavailable, record the limitation. Where independence is required the gate stays open. Cap automatic repair/reverify iterations at 2.

## Verification & stopping rules

- Distinguish **confirmed defects**, **bounded recurring allocations**, **verified well-bounded paths** (reference sharing, structural sharing, refcounted singletons), **ambiguous contracts**, and **tooling limitations**.
- Never infer native WebView/desktop performance or memory parity from Vite/Chrome or jsdom runs.
- Use `references/task-state-template.md` for persistent checkpoints and `references/verification-report-template.md` for reports.
