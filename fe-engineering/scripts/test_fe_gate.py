import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

SCRIPTS = Path(__file__).resolve().parent
GATE = SCRIPTS / "fe_gate.py"
CHECKPOINT = SCRIPTS / "checkpoint.py"


class FeGateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="fe-gate-test-")
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        (self.repo / "src").mkdir()
        (self.repo / "src/app.ts").write_text("export const x = 1;\n")
        (self.repo / "package.json").write_text('{"name":"fixture"}\n')
        self.run_cmd("git", "init", self.repo)
        self.run_cmd(
            "git", "-C", self.repo, "-c", "user.name=Fixture", "-c", "user.email=test@invalid",
            "-c", "commit.gpgsign=false", "add", ".",
        )
        self.run_cmd(
            "git", "-C", self.repo, "-c", "user.name=Fixture", "-c", "user.email=test@invalid",
            "-c", "commit.gpgsign=false", "commit", "-m", "init",
        )
        self.state_dir = self.tmp / "state"
        self.state_dir.mkdir()

    def run_cmd(self, *args, ok=True, env=None):
        res = subprocess.run(args, capture_output=True, text=True, env=env)
        if ok:
            self.assertEqual(res.returncode, 0, res.stderr)
        else:
            self.assertNotEqual(res.returncode, 0)
        return res

    def gate(self, *args, ok=True):
        return self.run_cmd(sys.executable, "-B", str(GATE), *args, ok=ok)

    def test_init_run_publish_and_check(self):
        manifest_path = self.state_dir / "gate-manifest.json"
        draft_path = self.state_dir / "draft.json"
        init_res = self.gate(
            "init", "--root", str(self.repo), "--mode", "HARDEN", "--depth", "default",
            "--target", "src", "--scope", "src", "--seconds", "1800",
        )
        draft_path.write_text(init_res.stdout)
        self.gate("publish", "--root", str(self.repo), str(manifest_path), str(draft_path), "--origin", "opencode")

        # Fail check while gates are pending
        chk_fail = self.gate("check", "--root", str(self.repo), str(manifest_path), ok=False)
        self.assertEqual(chk_fail.returncode, 1)

        inputs_json = self.state_dir / "inputs.json"
        inputs_json.write_text(json.dumps(["src/app.ts", "package.json"]))
        run_spec = self.state_dir / "run.json"
        run_spec.write_text(json.dumps({
            "gate": "normal",
            "command": [sys.executable, "-c", "print('ok')"],
            "inputs": ["src/app.ts", "package.json"],
            "timeout_seconds": 30,
        }))
        rec_res = self.gate(
            "run", "--root", str(self.repo), "--state", str(manifest_path),
            str(run_spec), str(self.state_dir / "run-normal"),
        )
        rec_path = json.loads(rec_res.stdout)["receipt_path"]

        manifest = json.loads(manifest_path.read_text())
        for g in ("normal", "typecheck", "lint"):
            manifest["gates"][g] = {"status": "PASS", "inputs": {"files": {}}, "evidence": [rec_path]}
        plan_tmp = self.state_dir / "plan-tmp.json"
        plan_tmp.write_text(json.dumps(manifest))
        plan_hash = self.gate("plan", str(plan_tmp)).stdout.strip()

        verdict_path = self.state_dir / "verdict.json"
        verdict_path.write_text(json.dumps({
            "verdict": "PASS",
            "candidate": manifest["candidate"],
            "plan": plan_hash,
            "review": "independent",
        }))
        manifest["gates"]["final-verify"] = {"status": "PASS", "inputs": {"files": {}}, "evidence": [str(verdict_path)]}
        manifest["outcome"] = "VERIFIED"
        draft_path.write_text(json.dumps(manifest))

        before = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
        self.gate(
            "publish", "--root", str(self.repo), str(manifest_path), str(draft_path),
            "--origin", "codex", "--expected", before,
        )
        chk_ok = self.gate("check", "--root", str(self.repo), str(manifest_path))
        self.assertEqual(chk_ok.stdout.strip(), "OK")

    def init_manifest(self, mode="HARDEN", depth="deep"):
        return json.loads(self.gate(
            "init", "--root", str(self.repo), "--mode", mode, "--depth", depth,
            "--target", "src", "--scope", "src", "--seconds", "1800",
        ).stdout)

    def test_probe_reports_status_and_requires_state(self):
        manifest_path = self.state_dir / "gate-manifest.json"
        original = json.dumps(self.init_manifest())
        manifest_path.write_text(original)

        ok = self.gate("probe", "--root", str(self.repo), "--state", str(manifest_path), "git")
        self.assertEqual(ok.returncode, 0, ok.stderr)
        record = json.loads(ok.stdout)
        self.assertEqual(record["status"], "AVAILABLE")
        self.assertEqual(record["exit"], 0)
        self.assertEqual(manifest_path.read_text(), original)

        unavailable = self.gate(
            "probe", "--root", str(self.repo), "--state", str(manifest_path),
            "definitely-missing-tool-xyz", ok=False,
        )
        self.assertEqual(unavailable.returncode, 1)
        self.assertEqual(json.loads(unavailable.stdout)["status"], "UNAVAILABLE")

        no_state = self.gate("probe", "--root", str(self.repo), "git", ok=False)
        self.assertEqual(no_state.returncode, 2)

    def test_probe_fails_when_deadline_expired(self):
        manifest_path = self.state_dir / "gate-manifest.json"
        manifest = self.init_manifest(depth="default")
        manifest["budget"]["deadline_unix"] = int(time.time()) - 5
        manifest_path.write_text(json.dumps(manifest))

        expired = self.gate(
            "probe", "--root", str(self.repo), "--state", str(manifest_path), "git", ok=False,
        )
        self.assertEqual(expired.returncode, 1)
        self.assertEqual(expired.stdout, "")

    def test_preflight_fingerprint_is_deterministic(self):
        manifest_path = self.state_dir / "gate-manifest.json"
        manifest_path.write_text(json.dumps(self.init_manifest()))

        first = self.gate("preflight", str(manifest_path)).stdout.strip()
        self.assertEqual(first, self.gate("preflight", str(manifest_path)).stdout.strip())
        self.assertRegex(first, r"\A[0-9a-f]{64}\Z")

        manifest = json.loads(manifest_path.read_text())
        manifest["risks"] = [{"id": "R1", "risk": "listener leak", "contract_source": "specification"}]
        manifest_path.write_text(json.dumps(manifest))
        self.assertNotEqual(self.gate("preflight", str(manifest_path)).stdout.strip(), first)

        manifest["gates"]["hotspot-audit"] = {
            "status": "NOT_APPLICABLE",
            "applicability": {"kind": "OUT_OF_SCOPE", "reason": "no hotspots in scope"},
        }
        manifest_path.write_text(json.dumps(manifest))
        self.assertNotEqual(self.gate("preflight", str(manifest_path)).stdout.strip(), first)

    def test_preflight_check_validates_verdict(self):
        manifest_path = self.state_dir / "gate-manifest.json"
        manifest = self.init_manifest()
        manifest_path.write_text(json.dumps(manifest))
        record = json.loads(self.gate(
            "probe", "--root", str(self.repo), "--state", str(manifest_path), "git",
        ).stdout)
        manifest["tool_probes"] = {"git": record}
        manifest_path.write_text(json.dumps(manifest))

        assessment = self.gate("preflight", str(manifest_path)).stdout.strip()
        verdict_path = self.state_dir / "preflight-verdict.json"
        verdict_path.write_text(json.dumps({"verdict": "PASS", "assessment": assessment}))

        missing_verdict = self.gate(
            "preflight", str(manifest_path), "--check", "--root", str(self.repo), ok=False,
        )
        self.assertEqual(missing_verdict.returncode, 1)

        manifest["preflight"] = {"path": "preflight-verdict.json"}
        manifest_path.write_text(json.dumps(manifest))
        relative = self.gate("preflight", str(manifest_path), "--check", "--root", str(self.repo))
        self.assertEqual(relative.returncode, 0, relative.stderr)
        self.assertEqual(relative.stdout.strip(), assessment)

        manifest["preflight"] = {"path": str(verdict_path)}
        manifest_path.write_text(json.dumps(manifest))
        absolute = self.gate("preflight", str(manifest_path), "--check", "--root", str(self.repo))
        self.assertEqual(absolute.returncode, 0, absolute.stderr)

        drifted = self.run_cmd(
            sys.executable, "-B", str(GATE), "preflight", str(manifest_path),
            "--check", "--root", str(self.repo),
            env=dict(os.environ, PATH=str(self.tmp)), ok=False,
        )
        self.assertEqual(drifted.returncode, 1)
        self.assertIn("re-probe", drifted.stderr)

        verdict_path.write_text(json.dumps({"verdict": "FAIL", "assessment": assessment}))
        bad_verdict = self.gate(
            "preflight", str(manifest_path), "--check", "--root", str(self.repo), ok=False,
        )
        self.assertEqual(bad_verdict.returncode, 1)

        verdict_path.write_text(json.dumps({"verdict": "PASS", "assessment": "0" * 64}))
        bad_assessment = self.gate(
            "preflight", str(manifest_path), "--check", "--root", str(self.repo), ok=False,
        )
        self.assertEqual(bad_assessment.returncode, 1)

        verdict_path.write_text(json.dumps({"verdict": "PASS", "assessment": assessment}))
        no_root = self.gate("preflight", str(manifest_path), "--check", ok=False)
        self.assertEqual(no_root.returncode, 2)

    def test_checkpoint_resolution(self):
        env = dict(os.environ, XDG_STATE_HOME=str(self.state_dir))
        target = self.state_dir / "fe-engineering/task1/gate-manifest.json"
        target.parent.mkdir(parents=True)
        target.write_text("{}\n")
        res = self.run_cmd(sys.executable, "-B", str(CHECKPOINT), "task1/gate-manifest.json", env=env)
        self.assertEqual(Path(res.stdout.strip()), target)


if __name__ == "__main__":
    unittest.main()
