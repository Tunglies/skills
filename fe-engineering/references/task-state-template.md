# Frontend task state

- Workflow schema version: 1
- Last publishing client (`report_metadata.execution_origin`):
- Workflow rules version / previous version on resume:
- Command / execution mode / depth / focus:
- Task / current phase / updated (UTC):
- Repository root / worktree / baseline HEAD / current HEAD:
- Candidate diff identity:
- Scope / out of scope:
- Repository guardrails (`AGENTS.md` and module/perf guardrails if present):
- Objective and acceptance criteria:
- Total budget / remaining / deadline (UTC) / remaining repair attempts:
- Canonical gate manifest (`gate-manifest.json`):
- Tool versions (`node`, package manager, `rg`, test runner, linter, typechecker):
- Final VERIFY mode (`independent` | `inline`) / candidate & plan fingerprints / verdict:

## Capability & risk audit

| Risk / contract | Contract source | Gate / method | Disposition | Evidence / limitation |
| --- | --- | --- | --- | --- |
| | | | | |

## Hotspot & multi-path findings (`fe-discover`)

- **Subscription / listener fragmentation:**
- **Repeated copying & hot-path allocations:**
- **Mount / visibility / storage lifecycle:**
- **Verified well-bounded paths (do not refactor):**

## Commands and execution receipts

| Gate / check | Exact command, cwd | Exit / count | Receipt / log path |
| --- | --- | --- | --- |
| | | | |

## Next action / resume invocation

- Disposition (`VERIFIED` | `INTEGRATED` | `PARTIAL` | `BLOCKED`):
- Exact resume command (`fe-resume STATE_PATH`, optionally with `budget=…`):
