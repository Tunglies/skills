# Shared Agent Skills

The Rust engineering harness uses workflow **5.2** and checkpoint schema **1**. The original execution-time evidence runner, gate validator and fixture suite live together in [rust-engineering/scripts](rust-engineering/scripts). The [Rust workflow guide](rust-engineering/references/README.md) covers depth, budgets, completion and examples.

The unified Frontend engineering harness (`fe-*`) mirrors the same **Mode + Gate + Independent Verifier** architecture using workflow **1.1** and checkpoint schema **1**, with deterministic hotspot scanning in [fe-discover/scripts](fe-discover/scripts), gate evidence in [fe-engineering/scripts](fe-engineering/scripts), and usage details in the [Frontend workflow guide](fe-engineering/references/README.md). The other top-level skills retain their existing installer.

## Install and update

Use Python 3.9+, Git and Bash on Unix. Run from this repository:

```sh
./install-local.sh --client opencode --client codex --client antigravity --migrate-opencode --dry-run
./install-local.sh --client opencode --client codex --client antigravity --migrate-opencode
```

Select any subset with repeated `--client`. For a machine with the legacy OpenCode installation, include OpenCode in the first migration so its higher-priority private copies can be retired. The installer checks every selected destination first. Migration archives only originals matching the [audited file hashes](adapters/opencode/legacy-sha256.json), including a check for extra files in skill directories. A different file or dangling link stops installation. Review and reconcile that path explicitly. Existing configurations, model choices, global rules and Fish functions stay under their original ownership.

Directory and file links follow this checkout. After updating its contents, rerun the same client selection to install new paths. Reload OpenCode with `opencode reload`, or start a fresh client conversation. The optional `--sync-antigravity` installs synchronized regular copies for filesystems or client builds that cannot discover symlinks. Rerun that flag after changes. Edited synchronized copies cause a conflict. The original installer syntax and backup behavior remain available for the general skills, for example `./install-local.sh --dry-run repo-validate`.

### General skills shared across clients

[Runtime triage](runtime-triage/SKILL.md) guides a live reproduction across
device states or builds. [Worktree lifecycle](worktree-lifecycle/SKILL.md)
tracks task-owned checkouts and includes an optional read-only Git preflight.
[Task Architect](task-architect/SKILL.md) handles progress and short continuation
prompts during a task. [Development Handoff](dev-handoff/SKILL.md) handles
durable transfers and interrupted operations.

Use the shared user directory for Codex, OpenCode and Gemini CLI. For
Antigravity use `$HOME/.gemini/config/skills` instead. These general skills
use the named installer independently of the Rust and frontend harnesses.

```sh
for skill in runtime-triage worktree-lifecycle task-architect dev-handoff; do
  ./install-local.sh --target-root "$HOME/.agents/skills" --dry-run "$skill"
done
```

Check the preview for existing installations, then repeat without `--dry-run`.
Reusing an identical link is a no-op. Other destinations are backed up before
replacement. Avoid registering the same skill in another directory scanned by
the same client. To undo a named installation, remove only the link still
pointing to this checkout and restore the previous installation if recorded.

## Layout and client invocation

Seven procedure skills were imported from the installation: `rust-engineering`, `defect-remediation`, `rust-concurrency-testing`, `rust-fuzzing`, `rust-mutation-testing`, `rust-performance` and `rust-property-testing`. Each has its own `SKILL.md`. Eleven entry skills hold the original command authorities. OpenCode adapters forward the original arguments. A specialist selected from within another workflow inherits that workflow's authority.

| Entry | OpenCode | Codex | Antigravity | Scope |
| --- | --- | --- | --- | --- |
| Harden | `/rust/harden` | `$rust-harden` | `/rust-harden` | Durable tests and minimal confirmed fixes |
| Discover | `/rust/discover` | `$rust-discover` | `/rust-discover` | Read-only investigation, scratch probes |
| Verify | `/rust/verify` | `$rust-verify` | `/rust-verify` | Read-only checkout, existing checks in scratch |
| Resume | `/rust/resume` | `$rust-resume` | `/rust-resume` | Original bounds intersected with current authority |
| Remediate | `/rust/remediate` | `$rust-remediate` | `/rust-remediate` | One confirmed defect and regression |
| Mutation | `/rust/mutation` | `$rust-mutation` | `/rust-mutation` | Test strengthening and exact scratch replay |
| Property | `/rust/property` | `$rust-property` | `/rust-property` | Property and boundary tests |
| Concurrency | `/rust/concurrency` | `$rust-concurrency` | `/rust-concurrency` | Schedules, Tokio and applicable Loom models |
| Fuzz | `/rust/fuzz` | `$rust-fuzz` | `/rust-fuzz` | Bounded campaigns and regression cases |
| Performance | `/rust/perf` | `$rust-perf` | `/rust-perf` | Scratch measurement for an explicit objective |
| Help | `/rust/help` | `$rust-help` | `/rust-help` | Usage only |

OpenCode and Codex share one registration per skill at `~/.agents/skills/<id>`. Antigravity uses `~/.gemini/config/skills/<id>`. Shell users can run `~/.local/bin/rust-help` and `~/.local/bin/fe-help`; the existing Fish `oc-help` reads the same Rust guide through its historical path. Select a single harness with `--harness rust` or `--harness fe` (default `all`). For OpenCode argument expansion see the [OpenCode adapter notes](adapters/opencode/README.md).

### Frontend entries

Both harnesses use `defect-remediation`. An FE-only installation includes that procedure and the nine `fe-*` skills. If an older OpenCode copy shadows the shared procedure, migrate the audited Rust installation first. Roll back incremental installations newest first.

| Entry | OpenCode | Codex | Antigravity | Scope |
| --- | --- | --- | --- | --- |
| Discover | `/fe/discover` | `$fe-discover` | `/fe-discover` | Read-only hotspot scan and focused or cross-layer audit |
| Verify | `/fe/verify` | `$fe-verify` | `/fe-verify` | Read-only typecheck, lint, arch & test gates |
| Remediate | `/fe/remediate` | `$fe-remediate` | `/fe-remediate` | One confirmed defect & justified regression |
| Performance | `/fe/perf` | `$fe-perf` | `/fe-perf` | JS/Browser vs native WebView benchmark |
| Harden | `/fe/harden` | `$fe-harden` | `/fe-harden` | Coordinated audit, fixes & independent verify |
| Resume | `/fe/resume` | `$fe-resume` | `/fe-resume` | Resume external frontend checkpoint |
| Help | `/fe/help` | `$fe-help` | `/fe-help` | Usage only |

The shared skill extracts the original global rules for focused searches, complete results, structural rewrite review and surfacing errors. Client tool names, OpenCode DCP configuration and local terminal integration remain client-local.

The [references directory](rust-engineering/references) contains the gate protocol, JSON schema, task and report templates, guide and verifier protocol. [adapters](adapters) holds the eleven OpenCode command files, native agent configurations, installer and legacy hashes. OpenCode's seven original workflow paths are file links for existing scripts, documentation consumers and Fish. Each installation receipt lists every absolute link, archived destination and backup path.

## State and cross-client resume

Create a unique task directory under `${XDG_STATE_HOME:-$HOME/.local/state}/rust-engineering` for a new HARDEN run, or specify an external checkpoint. Keep logs, patches, snapshots, Cargo targets and receipts outside both the active project and the skills checkout. Legacy task directories under `${XDG_STATE_HOME:-$HOME/.local/state}/opencode/rust` remain readable in place, including absolute evidence paths. `checkpoint.py` resolves an existing path or an unambiguous task/file under either root.

From the same intended project checkout, for example, using a writable external task directory:

```text
OpenCode      /rust/harden my-crate depth=deep state=/tmp/rust-example/task-state.md
Codex         $rust-resume /tmp/rust-example/task-state.md budget=20m
Antigravity   /rust-resume /tmp/rust-example/task-state.md budget=20m
```

Use a persistent external directory for durable tasks. Read canonical JSON first. The publishing parent supplies `--origin CLIENT` for diagnostics. Resume compares candidate and semantic plan fingerprints, required tools, execution receipts, deadlines and prior transitions. An origin change alone leaves evidence applicable. The gate checker must pass before declaring VERIFIED (including no-change convergence) or INTEGRATED. Open required work remains PARTIAL or BLOCKED. The [gate protocol](rust-engineering/references/gates.md) specifies the v5.1 fallback, two-iteration repair limit and deadline.

Frontend workflow 1.1 keeps schema 1. When resuming 1.0 tasks, preserve the original state and valid per-gate receipts. Refresh the affected reviews in a sibling draft under the [frontend gate protocol](fe-engineering/references/gates.md#resume-and-evidence-reuse). Report edits alone leave review fingerprints unchanged.

## Independent verifier

The [shared protocol](rust-engineering/references/verifier.md) defines separate applicability preflight and final audits. Give a fresh child the objective, scope, input identities, summaries and evidence paths. The parent owns execution, scratch, state and publication. Return a missing prerequisite or a failed verdict to the parent. If independent context or required read access is unavailable, report the limitation. Keep any gate that requires independence open. The documented v5.1 inline fallback carries an explicit limitation where admissible.

| Tested client | Native adapter and acceptance boundary |
| --- | --- |
| OpenCode | Both verifier adapters specify default-deny permissions, read/search grants, secret-file prompts and a 32-step limit. |
| Codex CLI | `$CODEX_HOME/agents/rust-verifier.toml` (default `~/.codex`) uses a fresh context. The role inherits the parent's sandbox. For a writable parent, use a fresh read-only session for the audit, e.g. `codex exec --sandbox read-only -C "$PROJECT" - < "$AUDIT_REQUEST"`. The local request must reference the trusted shared verifier protocol, objective, phase and exact artifacts. Apply the shared deadline. If the new process cannot get the required isolation or read the evidence, record the gate as open. |
| Antigravity App | The installed panel discovered all 18 directory links and one `rust-verifier` inside the symlinked, local `rust-engineering-verifier` plugin. Its tool list allows reading and returning findings. The standalone global agent file did not appear in Custom Agents in the same build. Model dispatch was outside installation testing. |

Native configuration references: [OpenCode skills](https://opencode.ai/docs/skills/), [commands](https://opencode.ai/docs/commands/), [agents](https://opencode.ai/docs/agents/), [Codex skills](https://learn.chatgpt.com/docs/build-skills), [Codex subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents), [Antigravity skills](https://antigravity.google/docs/skills), [Antigravity agent plugins](https://antigravity.google/docs/build-plugins).

## Debugging and rollback

Run the following from the skills checkout. Supply absolute paths to the project and its external manifest.

```sh
python3 -B rust-engineering/scripts/test_rust_gate.py
python3 -B tests/test_rust_portability.py
python3 -B fe-engineering/scripts/test_fe_gate.py
python3 -B tests/test_fe_portability.py
python3 -B rust-engineering/scripts/rust_gate.py plan "$MANIFEST"
python3 -B rust-engineering/scripts/rust_gate.py check --root "$PROJECT" "$MANIFEST"
```

A checker exit of 1 reports unmet gates; 2 reports input or execution errors. Use `--previous OLD.json` when checking a transition. Inspect the OpenCode command list and agent inventory with `opencode api command.list` and `opencode debug agents`, the Codex skill picker with `/skills`, and Antigravity **Customizations → Installed**. Inspect the plugin's **Agents** tab for its verifier.

For rollback, use the exact receipt printed at installation. For multiple incremental installs, undo newest first. Preview before applying:

```sh
./install-local.sh --rollback "$RECEIPT" --dry-run
./install-local.sh --rollback "$RECEIPT"
```

Rollback checks the linked targets or synchronized content and restores archived originals to their recorded locations. A changed destination stops rollback. Keep the receipt and its backup directory together on the installation filesystem. Runtime checkpoints and evidence have a separate lifecycle.
