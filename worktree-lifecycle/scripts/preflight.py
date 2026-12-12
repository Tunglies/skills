"""Read-only inspection of one linked worktree. Never grants removal authority."""

import argparse
import os
from pathlib import Path
import subprocess
import sys


def git(root, *args, allow_negative=False):
    result = subprocess.run(
        ["git", "--no-optional-locks", "-C", root, *args], capture_output=True
    )
    if allow_negative and result.returncode == 1 and not result.stderr:
        return None
    if result.returncode or result.stderr:
        # Diagnostics can contain private filenames or command arguments.
        raise ValueError(f"could not verify {args[0]} without errors or warnings")
    return result.stdout


def registration(repo, target):
    records = git(repo, "worktree", "list", "--porcelain", "-z").split(b"\0\0")
    for index, record in enumerate(records):
        fields = {}
        for item in record.split(b"\0"):
            key, _, value = item.partition(b" ")
            fields[key] = value
        if fields.get(b"worktree") == os.fsencode(target):
            if index == 0 or b"bare" in fields:
                raise ValueError("primary or bare worktree")
            return fields
    raise ValueError("target is not registered at this exact path")


def inspect(repo, target, expected, keep):
    if any(k in os.environ for k in ("GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE",
                                    "GIT_INDEX_FILE", "GIT_NAMESPACE")):
        raise ValueError("use a shell without repository or index overrides")
    if target.is_symlink():
        raise ValueError("use the registered path directly")
    repo, target = repo.resolve(strict=True), target.resolve(strict=True)
    if repo.is_relative_to(target):
        raise ValueError("inspect from a separate checkout")
    if not keep.startswith(("refs/heads/", "refs/remotes/", "refs/tags/")):
        raise ValueError("use a full branch, tracking, or tag ref")
    git(repo, "check-ref-format", keep)
    entry = registration(repo, target)
    if b"locked" in entry or b"prunable" in entry:
        return ["locked or prunable registration"]
    if git(target, "rev-parse", "--show-toplevel") != os.fsencode(target) + b"\n":
        raise ValueError("target root mismatch")
    common = ("rev-parse", "--path-format=absolute", "--git-common-dir")
    if git(repo, *common) != git(target, *common):
        raise ValueError("different common Git directory")
    if (entry.get(b"HEAD") != expected.encode() or
            git(target, "rev-parse", "--verify", "HEAD").strip() != expected.encode()):
        return ["tip differs from the recorded full commit"]

    holds = []
    admin = Path(os.fsdecode(git(target, "rev-parse", "--absolute-git-dir")[:-1]))
    markers = ("index.lock", "HEAD.lock", "MERGE_HEAD", "CHERRY_PICK_HEAD",
               "REVERT_HEAD", "BISECT_START", "rebase-merge", "rebase-apply", "sequencer")
    if any((admin / name).exists() for name in markers):
        holds.append("operation in progress")
    if git(target, "status", "--porcelain=v1", "-z", "--untracked-files=all",
           "--ignored=matching", "--ignore-submodules=none"):
        holds.append("local changes, untracked or ignored files")
    entries = git(target, "ls-files", "-v", "--stage", "-z").split(b"\0")
    if any(item.startswith(b"S ") or item[:1].islower() or item[2:9] == b"160000 "
           for item in entries):
        holds.append("review skipped entries, assumed-unchanged files or submodules")
    retained = git(repo, "rev-parse", "--verify", keep + "^{commit}").strip()
    if git(repo, "merge-base", "--is-ancestor", expected, retained.decode(),
           allow_negative=True) is None:
        holds.append("tip is not reachable from the retention ref")
    if registration(repo, target) != entry:
        holds.append("registration changed during inspection")
    return holds


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--worktree", type=Path, required=True)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--keep-ref", required=True)
    args = parser.parse_args()
    try:
        holds = inspect(args.repo, args.worktree, args.expected_head, args.keep_ref)
    except (OSError, ValueError) as error:
        print("Incomplete:", error if isinstance(error, ValueError) else type(error).__name__,
              file=sys.stderr)
        return 2
    if holds:
        for reason in holds:
            print("Hold:", reason)
        return 1
    print("Git checks passed. Verify ownership, active users and authority separately.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
