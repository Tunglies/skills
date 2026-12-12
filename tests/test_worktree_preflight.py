"""Exercise the read-only worktree checks against disposable Git repositories."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "worktree-lifecycle/scripts/preflight.py"


class WorktreePreflight(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="worktree checks ")
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name).resolve()
        self.repo, self.target = home / "primary", home / "linked checkout"
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(HOME=str(home), XDG_CONFIG_HOME=str(home), GIT_CONFIG_NOSYSTEM="1")
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        (self.repo / ".gitignore").write_text("cache/\n")
        self.git("add", ".gitignore")
        self.git("commit", "-qm", "base")
        self.tip = self.git("rev-parse", "HEAD")
        self.git("worktree", "add", "-q", "-b", "topic", self.target)

    def git(self, *args):
        return subprocess.check_output(["git", "-C", self.repo, *args],
                                       env=self.env, text=True).strip()

    def check(self, code, *, target=None, repo=None, tip=None, keep="refs/heads/topic"):
        before = self.git("worktree", "list", "--porcelain")
        result = subprocess.run(
            [sys.executable, "-B", SCRIPT, "--repo", repo or self.repo,
             "--worktree", target or self.target, "--expected-head", tip or self.tip,
             "--keep-ref", keep], env=self.env, capture_output=True, text=True
        )
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        self.assertEqual(self.git("worktree", "list", "--porcelain"), before)
        return result

    def test_preserve_unmerged_branch_and_detached_result(self):
        self.git("-C", self.target, "commit", "-qm", "local", "--allow-empty")
        current = self.git("-C", self.target, "rev-parse", "HEAD")
        self.check(1)  # recorded tip changed
        self.check(0, tip=current)
        self.git("-C", self.target, "switch", "-q", "--detach")
        self.check(1, tip=current, keep="refs/heads/main")
        self.check(0, tip=current)
        self.git("worktree", "remove", "--", self.target)
        self.assertEqual(self.git("rev-parse", "topic"), current)
        self.assertFalse(self.target.exists())

    def test_ignored_untracked_staged_and_modified(self):
        cache = self.target / "cache"
        cache.mkdir()
        private = cache / "private.txt"
        private.write_text("local")
        self.assertEqual(self.git("-C", self.target, "status", "--porcelain"), "")
        result = self.check(1)
        self.assertNotIn(private.name, result.stdout + result.stderr)
        self.assertEqual(private.read_text(), "local")
        private.unlink()
        other = self.target / "line\nbreak"
        other.write_text("new")
        self.check(1)
        self.git("-C", self.target, "add", other)
        self.check(1)
        self.git("-C", self.target, "restore", "--staged", "--", other)
        other.unlink()
        (self.target / ".gitignore").write_text("changed")
        self.check(1)
        self.git("-C", self.target, "update-index", "--assume-unchanged", ".gitignore")
        self.check(1)

    def test_unknown_or_protected_target(self):
        self.check(0)
        self.check(2, target=self.repo, repo=self.target)
        self.check(2, target=self.repo.parent)
        self.check(2, keep="refs/heads/missing")
        self.check(2, keep="HEAD")
        self.git("worktree", "lock", self.target)
        self.check(1)
        self.git("worktree", "unlock", self.target)
        admin = Path(self.git("-C", self.target, "rev-parse", "--absolute-git-dir"))
        (admin / "index.lock").touch()
        self.check(1)
        self.assertTrue((admin / "index.lock").exists())


if __name__ == "__main__":
    unittest.main()
