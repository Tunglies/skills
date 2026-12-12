---
name: cross-repo-integrator
description: Coordinate source and consumer revisions, dependency wiring, validation, and delivery order across repositories or a dependency edge. Excludes independent folders in one repository and merely reading external code.
---

# Cross-Repository Integrator

Keep a multi-repository change coherent from source contract through consumer proof and delivery order. Within host constraints, the current request overrides workflow defaults.

## Rules

- Record every in-scope repository independently: root, instructions, branch, HEAD, upstream/divergence, dirty paths, allowed scope, and user-owned work.
- Model each dependency edge with source, consumer, contract, current and target identity, wiring type, and required proof.
- Distinguish temporary development wiring from deliverable dependency state. Remove temporary path, link, patch, replace, or local checkout wiring before final delivery unless the user explicitly makes it the deliverable.
- Use a topological implementation and delivery order. Land source before consumer when the changed contract or reachable revision requires it.
- Regenerate manifests and locks when necessary for the authorized dependency update, inspect the result, and explain version changes. Do not infer authorization for history rewrites, commits, pushes, PRs, tags, publication, or release.
- Reuse the user's authorization for each repository and action. Permission for one repository does not extend to the whole workspace.
- For coordinated implementation, use one contract and designated writer. Use IRS when available. Otherwise retain ownership and evidence directly, continue authorized work and disclose missing reviews. Explicitly required IRS gates remain binding.
- Record an intermediate source checkpoint when a consumer needs a newly reachable revision. For a blocked transition, cite the applicable rule and missing prerequisite. Continue independent authorized local work.

## Choose One Mode

- **Map:** Return the graph, mismatches, order and stop conditions read-only. Mapping alone needs no writer or IRS reviews.
- **Implement:** Coordinate authorized repository, edge, order, and wiring state for the designated implementation owner.
- **Resume or deliver:** Revalidate every repository, graph edge, temporary wiring, lock/version mapping, evidence, and authorization before continuing or handing actions to delivery.

Read [references/workflow.md](references/workflow.md) for graph fields, ordering, wiring transitions, and proof requirements.

## Companion Routing

- An active IRS contract owns scope, the sole writer and reviews. This skill owns repository states, dependency edges, order and wiring transitions.
- Use `repo-validate` for nontrivial per-repository checks and dependency-edge proof. A passing source test does not prove the consumer resolved or exercised that source.
- Use `git-delivery` only for explicitly requested Git actions. Refresh the graph after it verifies the delivered source identity is reachable.
- Use `dev-handoff` only for durable pause or transfer capture, or resume from an existing durable handoff, so every repository and edge is revalidated.

Companion activation is conditional description matching, not a guaranteed cascade. Do not require the user to manually restate the same goal to each skill.

## Completion

Report the repository table, dependency graph, implementation and delivery order, temporary versus deliverable wiring, source/consumer revision and lock proof, validation per edge, authorization per repository, completed and unperformed delivery actions, and residual mismatches.
