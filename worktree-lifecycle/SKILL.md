---
name: worktree-lifecycle
description: Create, reuse, hand off, integrate, or safely retire an isolated Git worktree for a task. Use for explicit worktree requests or a concrete checkout conflict. Parallel agents, ordinary Git status, and commit or push alone do not require a new checkout.
---

# Worktree lifecycle

## Choose the checkout

- Honor the requested location and repository convention. Inspect the current
  checkout, common Git directory, worktree list, requested base and local
  changes. Resolve the starting commit. A new worktree omits uncommitted input.
  If that input matters, resolve its use before switching.
- Default to one checkout per root task per repository. Reuse its worktree
  across agents, assign disjoint edits, and serialize shared index operations.
  Use separate isolation only for independent tasks or incompatible states.
  A status or cleanup request alone never creates a worktree.
- Prefer the host's lifecycle manager when it owns the checkout. Otherwise
  use a unique unused path and a fresh branch from the resolved base, or a
  detached checkout for disposable inspection. Never displace another checkout.
  Verify the new root, branch or detached HEAD, base, and inherited identity.
- Keep a small ownership record in the task context. Include the root task,
  common directory, original checkout, exact worktree path, branch or detached
  state, starting and latest verified commits, owners, and requested end state.
  Distinguish created from borrowed resources. Carry this forward on transfer.

## Preserve the result

Before integration, recheck the destination and any concurrent changes. Follow
the requested delivery steps separately. A request to clean up grants no merge,
push, branch deletion, or permission to discard work. Verify the result on the
intended destination when integration is requested. For local-only commits,
keep a named branch pointing to the work. A passing test, open PR, or reflog
alone does not establish preservation.

## Retire only the intended checkout

On completion, interruption, or failure, reconcile the ownership record with
live state. Respect any request to keep the checkout. For authorized cleanup,
finish or transfer active writers and stop only owned jobs. From outside the
target, check registration, ownership, locks, in-progress operations, staged,
unstaged, untracked, ignored and submodule contents, and commit retention.
Preserve borrowed, ambiguous, active or unexpectedly changed resources.

For a local Git worktree, optionally run the read-only helper relative to this
skill directory. Supply the recorded full tip and the ref that must retain it.

```sh
python3 -B scripts/preflight.py --repo "$ORIGINAL" --worktree "$TARGET" \
  --expected-head "$TIP" --keep-ref "$REF"
```

Use a full ref such as `refs/heads/topic`. Exit 0 confirms only the Git checks
at sampling time. Ownership, live users, authority, and delivery remain separate.
Exit 1 identifies a hold and 2 an incomplete inspection. Inspect flagged files
locally. Clear only verified disposable outputs within scope, then recheck.
Without the helper, check the same facts directly.

If still authorized and unchanged, use the owning manager or
`git worktree remove -- "$TARGET"` for that exact path. Avoid force, broad
prune, recursive deletion, and implicit branch cleanup. Verify registration
and path removal, retained result, and original checkout state. Report what
remains and the reason. If already absent, reconcile both path and registration
without repeating removal.
