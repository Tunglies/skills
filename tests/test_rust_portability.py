import hashlib
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
COMMANDS = "concurrency discover fuzz harden help mutation perf property remediate resume verify".split()
SPECIALISTS = "defect-remediation rust-concurrency-testing rust-engineering rust-fuzzing rust-mutation-testing rust-performance rust-property-testing".split()


class Portability(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="rust migration ")
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.env = dict(os.environ, HOME=str(self.home), XDG_STATE_HOME=str(self.home / "state"),
                        XDG_CONFIG_HOME=str(self.home / "config"), CODEX_HOME=str(self.home / ".codex"))
        self.installer = self.home / "install harness"
        self.installer.symlink_to(ROOT / "install-local.sh")
        self.clients = ["--client", "opencode", "--client", "codex", "--client", "antigravity"]

    def invoke(self, *args, ok=True):
        result = subprocess.run(args, cwd=self.home, env=self.env, text=True, capture_output=True)
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
        return result

    def test_discovery_and_rollback(self):
        self.invoke(self.installer, *self.clients, "--dry-run")
        self.assertEqual(list(self.home.iterdir()), [self.installer])
        output = self.invoke(self.installer, *self.clients)
        receipt = Path(output.stdout.split("Rollback receipt: ")[1].strip())
        for skill in SPECIALISTS + ["rust-" + command for command in COMMANDS]:
            for root in [".agents/skills", ".gemini/config/skills"]:
                path = self.home / root / skill / "SKILL.md"
                self.assertEqual(path.resolve(), ROOT / skill / "SKILL.md")
        for command in COMMANDS:
            path = self.home / f"config/opencode/commands/rust/{command}.md"
            self.assertIn(f"`rust-{command}`", path.read_text())
            self.assertEqual(path.read_text().count("$ARGUMENTS"), 1)
        self.assertEqual(self.invoke(self.installer, *self.clients).stdout.strip(), "Already installed")
        self.assertEqual(self.invoke(self.home / ".local/bin/rust-help").stdout,
                         (ROOT / "rust-engineering/references/README.md").read_text())
        self.invoke(self.installer, "--rollback", receipt)
        self.assertFalse((self.home / ".local/bin/rust-help").is_symlink())

    def test_conflicts_and_missing_adapter(self):
        path = self.home / ".codex/agents/rust-verifier.toml"
        path.parent.mkdir(parents=True)
        path.symlink_to("dangling")
        self.invoke(self.installer, *self.clients, ok=False)
        self.assertEqual(os.readlink(path), "dangling")
        self.assertFalse((self.home / ".agents/skills").exists())
        path.unlink()
        self.invoke(self.installer, "--client", "antigravity")
        self.assertFalse(path.exists())
        config = self.home / "config/opencode/commands/rust/help.md"
        config.parent.mkdir(parents=True)
        config.write_text("user edits")
        self.invoke(self.installer, *self.clients, "--migrate-opencode", ok=False)
        self.assertEqual(config.read_text(), "user edits")

    def test_audited_migration_requires_exact_contents(self):
        # Only an original matching an audited hash is eligible, and only by opt-in.
        repo = self.home / "source copy"
        shutil.copytree(ROOT, repo, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        original = b"legacy workflow original\n"
        edited = original + b"local edit\n"
        (repo / "adapters/opencode/legacy-sha256.json").write_text(json.dumps(
            {"workflows/test_rust_gate.py": hashlib.sha256(original).hexdigest()}))
        installer = repo / "install-local.sh"
        old = self.home / "config/opencode/workflows/test_rust_gate.py"
        old.parent.mkdir(parents=True)
        old.write_bytes(edited)
        self.invoke(installer, "--client", "opencode", "--migrate-opencode", ok=False)
        self.assertEqual(old.read_bytes(), edited)
        old.write_bytes(original)
        self.invoke(installer, "--client", "opencode", ok=False)
        result = self.invoke(installer, "--client", "opencode", "--migrate-opencode")
        self.assertTrue(old.is_symlink())
        receipt = Path(result.stdout.split("Rollback receipt: ")[1].strip())
        self.invoke(installer, "--rollback", receipt)
        self.assertFalse(old.is_symlink())
        self.assertEqual(old.read_bytes(), original)

    def test_missing_adapter_source(self):
        repo = self.home / "source copy"
        shutil.copytree(ROOT, repo, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        (repo / "adapters/codex/agents/rust-verifier.toml").unlink()
        result = self.invoke(repo / "install-local.sh", "--client", "codex", ok=False)
        self.assertIn("missing source", result.stderr)
        self.assertFalse((self.home / ".agents/skills").exists())

    def test_copy_sync_detects_local_edits(self):
        self.invoke(self.installer, "--client", "antigravity", "--sync-antigravity")
        skill = self.home / ".gemini/config/skills/rust-harden"
        self.assertFalse(skill.is_symlink())
        self.assertIn("Already installed", self.invoke(self.installer, "--client", "antigravity",
                                                       "--sync-antigravity").stdout)
        (skill / "SKILL.md").write_text("user edit")
        self.invoke(self.installer, "--client", "antigravity", "--sync-antigravity", ok=False)
        self.assertEqual((skill / "SKILL.md").read_text(), "user edit")

    def test_cross_client_checkpoint(self):
        self.invoke(self.installer, *self.clients)
        checkout = self.home / "project"
        self.invoke("git", "init", checkout)
        self.invoke("git", "-C", checkout, "-c", "user.name=Fixture", "-c", "user.email=test@invalid",
                    "-c", "commit.gpgsign=false", "commit", "--allow-empty", "-m", "fixture")
        legacy = self.home / "state/opencode/rust/task"
        legacy.mkdir(parents=True)
        manifest = legacy / "gate-manifest.json"
        draft = legacy / "draft.json"
        codex = self.home / ".agents/skills/rust-engineering/scripts"
        ag = self.home / ".gemini/config/skills/rust-engineering/scripts"
        oc = self.home / "config/opencode/workflows/rust_gate.py"
        def gate(script, *args, ok=True):
            return self.invoke(sys.executable, "-B", script, *args, ok=ok)
        draft.write_text(gate(oc, "init", "--root", checkout, "--mode", "HARDEN", "--depth", "deep",
                              "--scope", "fixture", "--target", "fixture", "--seconds", "60").stdout)
        gate(oc, "publish", "--root", checkout, manifest, draft, "--origin", "opencode")
        plan = gate(oc, "plan", manifest).stdout
        for scripts, client in [(codex, "codex"), (ag, "antigravity")]:
            found = gate(scripts / "checkpoint.py", "task/gate-manifest.json").stdout.strip()
            self.assertEqual(Path(found), manifest)
            script = scripts / "rust_gate.py"
            draft.write_bytes(manifest.read_bytes())
            before = hashlib.sha256(manifest.read_bytes()).hexdigest()
            gate(script, "publish", "--root", checkout, manifest, draft, "--expected", before,
                 "--origin", client)
            self.assertEqual(json.loads(manifest.read_text())["report_metadata"]["execution_origin"], client)
            self.assertEqual(gate(script, "plan", manifest).stdout, plan)
            check = gate(script, "check", "--root", checkout, manifest, ok=False)
            self.assertEqual(check.returncode, 1)
            self.assertEqual(check.stderr, gate(oc, "check", "--root", checkout, manifest, ok=False).stderr)
        other = self.home / "state/rust-engineering/task/gate-manifest.json"
        other.parent.mkdir(parents=True)
        other.write_bytes(manifest.read_bytes())
        gate(codex / "checkpoint.py", "task/gate-manifest.json", ok=False)
        self.assertEqual(gate(codex / "checkpoint.py", other).stdout.strip(), str(other))


if __name__ == "__main__":
    unittest.main()
