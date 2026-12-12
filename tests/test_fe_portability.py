import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
FE_COMMANDS = "discover harden help perf remediate resume verify".split()
FE_SKILLS = "fe-engineering fe-performance defect-remediation".split() + ["fe-" + c for c in FE_COMMANDS]


class FePortability(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="fe portability ")
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.env = dict(
            os.environ,
            HOME=str(self.home),
            XDG_STATE_HOME=str(self.home / "state"),
            XDG_CONFIG_HOME=str(self.home / "config"),
            CODEX_HOME=str(self.home / ".codex"),
        )
        self.installer = self.home / "install harness"
        self.installer.symlink_to(ROOT / "install-local.sh")
        self.clients = ["--harness", "fe", "--client", "opencode", "--client", "codex", "--client", "antigravity"]

    def invoke(self, *args, ok=True):
        result = subprocess.run(args, cwd=self.home, env=self.env, text=True, capture_output=True)
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
        return result

    def test_fe_install_and_rollback(self):
        self.invoke(self.installer, *self.clients, "--dry-run")
        self.assertEqual(list(self.home.iterdir()), [self.installer])
        output = self.invoke(self.installer, *self.clients)
        receipt = Path(output.stdout.split("Rollback receipt: ")[1].strip())
        for skill in FE_SKILLS:
            for root in [".agents/skills", ".gemini/config/skills"]:
                path = self.home / root / skill / "SKILL.md"
                self.assertEqual(path.resolve(), ROOT / skill / "SKILL.md")
        for command in FE_COMMANDS:
            path = self.home / f"config/opencode/commands/fe/{command}.md"
            self.assertIn(f"`fe-{command}`", path.read_text())
            self.assertEqual(path.read_text().count("$ARGUMENTS"), 1)
        self.assertTrue((self.home / "config/opencode/agents/fe-verifier.md").is_symlink())
        self.assertTrue((self.home / ".codex/agents/fe-verifier.toml").is_symlink())
        self.assertTrue((self.home / ".gemini/config/plugins/fe-engineering-verifier").is_symlink())
        self.assertEqual(self.invoke(self.installer, *self.clients).stdout.strip(), "Already installed")
        self.assertEqual(
            self.invoke(self.home / ".local/bin/fe-help").stdout,
            (ROOT / "fe-engineering/references/README.md").read_text(),
        )
        self.invoke(self.installer, "--rollback", receipt)
        self.assertFalse((self.home / ".local/bin/fe-help").is_symlink())
        self.assertFalse((self.home / ".agents/skills/defect-remediation").is_symlink())

    def test_fe_only_rejects_duplicate_legacy_procedure(self):
        legacy = self.home / "config/opencode/skills/defect-remediation"
        legacy.mkdir(parents=True)
        (legacy / "SKILL.md").write_text("local changes")
        result = self.invoke(self.installer, *self.clients, "--dry-run", ok=False)
        self.assertIn(str(legacy), result.stderr)
        self.assertEqual((legacy / "SKILL.md").read_text(), "local changes")

    def test_shared_procedure_survives_incremental_rollback(self):
        shared = self.home / ".agents/skills/defect-remediation"
        for order in (("rust", "fe"), ("fe", "rust")):
            receipts = []
            for harness in order:
                result = self.invoke(self.installer, "--client", "codex", "--harness", harness)
                receipts.append(Path(result.stdout.split("Rollback receipt: ")[1].strip()))
            self.invoke(self.installer, "--rollback", receipts[1])
            self.assertEqual(shared.resolve(), ROOT / "defect-remediation")
            self.invoke(self.installer, "--rollback", receipts[0])
            self.assertFalse(shared.is_symlink())

    def test_single_file_scan_matches_directory_and_python(self):
        scanner = ROOT / "fe-discover/scripts/scan_hotspots.py"
        src = self.home / "src"
        src.mkdir()
        path = src / "status:panel.tsx"
        path.write_text("export function useStatus() {\n  const onFocus: () => void = useVisibility()\n"
                        "  setTimeout(onFocus, 0)\n  setTimeout(onFocus, 1)\n}\n")
        for target in (src, path):
            for backend in ("default", "python"):
                with self.subTest(target=target, backend=backend):
                    env = self.env if backend == "default" else dict(self.env, PATH=str(self.home))
                    result = subprocess.run(
                        [sys.executable, "-B", scanner, target, "--json", "--max-per-category", "1"],
                        env=env, text=True, capture_output=True,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    categories = json.loads(result.stdout)["categories"]
                    self.assertTrue(categories["timers_and_polling"]["truncated"])
                    hits = categories["listeners_and_observers"]
                    self.assertEqual(hits["count"], 1)
                    self.assertEqual(hits["samples"][0]["file"], str(path))
                    self.assertEqual(hits["samples"][0]["line"], 2)
                    self.assertFalse(hits["truncated"])

    def test_cross_client_fe_gate_and_hotspot_scanner(self):
        self.invoke(self.installer, *self.clients)
        checkout = self.home / "fe-project"
        (checkout / "src").mkdir(parents=True)
        (checkout / "src/useThing.ts").write_text(
            "export function useThing() { window.addEventListener('focus', () => {}); }\n"
        )
        (checkout / "package.json").write_text('{"name":"fe-fixture"}\n')
        self.invoke("git", "init", checkout)
        self.invoke(
            "git", "-C", checkout, "-c", "user.name=Fixture", "-c", "user.email=test@invalid",
            "-c", "commit.gpgsign=false", "add", ".",
        )
        self.invoke(
            "git", "-C", checkout, "-c", "user.name=Fixture", "-c", "user.email=test@invalid",
            "-c", "commit.gpgsign=false", "commit", "-m", "init",
        )
        scan = self.invoke(
            sys.executable, "-B",
            self.home / ".agents/skills/fe-discover/scripts/scan_hotspots.py",
            checkout / "src", "--json",
        )
        scan_data = json.loads(scan.stdout)
        self.assertGreaterEqual(scan_data["categories"]["listeners_and_observers"]["count"], 1)

        state_dir = self.home / "state/fe-engineering/task"
        state_dir.mkdir(parents=True)
        manifest = state_dir / "gate-manifest.json"
        draft = state_dir / "draft.json"
        codex_scripts = self.home / ".agents/skills/fe-engineering/scripts"
        ag_scripts = self.home / ".gemini/config/skills/fe-engineering/scripts"
        draft.write_text(
            self.invoke(
                sys.executable, "-B", codex_scripts / "fe_gate.py",
                "init", "--root", checkout, "--mode", "HARDEN", "--depth", "default",
                "--target", "src", "--scope", "src", "--seconds", "60",
            ).stdout
        )
        self.invoke(
            sys.executable, "-B", codex_scripts / "fe_gate.py",
            "publish", "--root", checkout, manifest, draft, "--origin", "opencode",
        )
        found = self.invoke(
            sys.executable, "-B", ag_scripts / "checkpoint.py", "task/gate-manifest.json"
        ).stdout.strip()
        self.assertEqual(Path(found), manifest)
        before = hashlib.sha256(manifest.read_bytes()).hexdigest()
        draft.write_bytes(manifest.read_bytes())
        self.invoke(
            sys.executable, "-B", ag_scripts / "fe_gate.py",
            "publish", "--root", checkout, manifest, draft, "--expected", before, "--origin", "antigravity",
        )
        self.assertEqual(json.loads(manifest.read_text())["report_metadata"]["execution_origin"], "antigravity")


if __name__ == "__main__":
    unittest.main()
