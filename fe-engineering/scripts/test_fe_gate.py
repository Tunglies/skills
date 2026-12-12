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

    def receipt(self, manifest_path, gate_id, label, exit_code=0):
        spec = self.state_dir / "run.json"
        spec.write_text(json.dumps({
            "gate": gate_id,
            "command": [sys.executable, "-c", f"print({label!r}); raise SystemExit({exit_code})"],
            "inputs": ["src/app.ts", "package.json"],
            "timeout_seconds": 30,
        }))
        result = self.gate("run", "--root", self.repo, "--state", manifest_path,
                           spec, self.state_dir / label)
        return json.loads(result.stdout)["receipt_path"]

    def reviewed_draft(self, manifest):
        draft = self.state_dir / "draft.json"
        draft.write_text(json.dumps(manifest))
        verdict = self.state_dir / f"verdict-{manifest['workflow_version']}.json"
        verdict.write_text(json.dumps({
            "verdict": "PASS",
            "candidate": manifest["candidate"],
            "plan": self.gate("plan", draft).stdout.strip(),
            "review": "independent",
        }))
        manifest["gates"]["final-verify"] = {"status": "PASS", "evidence": [verdict.name]}
        manifest["outcome"] = "VERIFIED"
        draft.write_text(json.dumps(manifest))
        return draft

    def record_checks(self, current):
        manifest = json.loads(current.read_text())
        for name in ("normal", "typecheck", "lint"):
            receipt = self.receipt(current, name, name)
            manifest["gates"][name] = {"status": "PASS", "evidence": [receipt]}
        return manifest

    def test_init_run_publish_and_check(self):
        current = self.state_dir / "gate-manifest.json"
        draft = self.state_dir / "draft.json"
        draft.write_text(json.dumps(self.init_manifest(depth="default")))
        self.gate("publish", "--root", self.repo, current, draft, "--origin", "opencode")
        pending = self.gate("check", "--root", self.repo, current, ok=False)
        self.assertEqual(pending.returncode, 1)
        before = hashlib.sha256(current.read_bytes()).hexdigest()
        draft = self.reviewed_draft(self.record_checks(current))
        self.gate("publish", "--root", self.repo, current, draft, "--origin", "codex", "--expected", before)
        self.assertEqual(self.gate("check", "--root", self.repo, current).stdout.strip(), "OK")

    def test_review_reuse_requires_unchanged_receipts(self):
        current = self.state_dir / "gate-manifest.json"
        current.write_text(json.dumps(self.init_manifest(depth="default")))
        manifest = self.record_checks(current)
        draft = self.reviewed_draft(manifest)
        manifest["report_metadata"] = {"notes": "edited"}
        draft.write_text(json.dumps(manifest))
        self.gate("check", "--root", self.repo, draft)
        receipt = Path(manifest["gates"]["lint"]["evidence"][0])
        original = receipt.read_bytes()
        changed = json.loads(original)
        changed["command"] = ["pnpm", "test"]
        receipt.write_text(json.dumps(changed))
        stale = self.gate("check", "--root", self.repo, draft, ok=False)
        self.assertIn("verdict plan fingerprint mismatch", stale.stderr)
        receipt.write_bytes(original)
        self.gate("check", "--root", self.repo, draft)

    def test_upgrade_preserves_matching_receipts(self):
        legacy = self.state_dir / "legacy.json"
        legacy.write_text(json.dumps(dict(self.init_manifest(depth="default"), workflow_version="1.0")))
        manifest = self.record_checks(legacy)
        receipts = [Path(g["evidence"][0]) for g in manifest["gates"].values() if g["evidence"]]
        before = [file.read_bytes() for file in receipts]
        legacy.write_bytes(self.reviewed_draft(manifest).read_bytes())
        old_verdict = self.state_dir / "verdict-1.0.json"
        old_verdict_bytes = old_verdict.read_bytes()
        old = self.gate("check", "--root", self.repo, legacy, ok=False)
        self.assertIn("workflow_version", old.stderr)
        manifest["workflow_version"] = "1.1"
        draft = self.reviewed_draft(manifest)
        self.gate("check", "--root", self.repo, "--previous", legacy, draft)
        self.assertEqual([file.read_bytes() for file in receipts], before)
        self.assertEqual(old_verdict.read_bytes(), old_verdict_bytes)

    def test_every_command_receipt_must_pass_and_match(self):
        current = self.state_dir / "gate-manifest.json"
        current.write_text(json.dumps(self.init_manifest(depth="default")))
        manifest = self.record_checks(current)
        evidence = manifest["gates"]["lint"]["evidence"]
        evidence.append(self.receipt(current, "lint", "extra"))
        draft = self.reviewed_draft(manifest)
        self.gate("check", "--root", self.repo, draft)
        (self.state_dir / "extra/output.log").unlink()
        for path, error in [
            (evidence[1], "log missing or hash mismatch"),
            (self.receipt(current, "lint", "failed", 1), "execution receipt exit is 1"),
            (manifest["gates"]["normal"]["evidence"][0], "execution receipt gate mismatch"),
        ]:
            with self.subTest(error=error):
                evidence[1] = path
                draft = self.reviewed_draft(manifest)
                bad = self.gate("check", "--root", self.repo, draft, ok=False)
                self.assertIn("lint: " + error, bad.stderr)
                self.assertNotIn("plan fingerprint mismatch", bad.stderr)

    def test_scope_and_mode_change_both_review_fingerprints(self):
        current = self.state_dir / "current.json"
        manifest = self.init_manifest()
        for action in ("preflight", "plan"):
            current.write_text(json.dumps(manifest))
            before = self.gate(action, current).stdout
            for field, value in (("scope", "src/hooks"), ("mode", "VERIFY")):
                with self.subTest(action=action, field=field):
                    current.write_text(json.dumps({**manifest, field: value}))
                    self.assertNotEqual(self.gate(action, current).stdout, before)

    def test_existing_run_directory_preserves_evidence(self):
        current = self.state_dir / "current.json"
        current.write_text(json.dumps(self.init_manifest()))
        spec = self.state_dir / "spec.json"
        spec.write_text(json.dumps({
            "gate": "lint", "inputs": ["src/app.ts"],
            "command": [sys.executable, "-c", "print('replacement')"],
        }))
        run_dir = self.state_dir / "existing"
        run_dir.mkdir()
        log = run_dir / "output.log"
        log.write_text("existing")
        result = self.gate("run", "--root", self.repo, "--state", current, spec, run_dir, ok=False)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(log.read_text(), "existing")

    def test_final_review_and_resume_limits(self):
        previous = self.state_dir / "previous.json"
        current = self.state_dir / "current.json"
        manifest = self.init_manifest(mode="VERIFY", depth="default")
        previous.write_text(json.dumps(manifest))
        manifest["mode"] = "HARDEN"
        manifest["authorization"] = "internal-harden"
        manifest["gates"]["final-verify"] = {
            "status": "NOT_APPLICABLE",
            "applicability": {"kind": "OUT_OF_SCOPE", "reason": "short on time"},
        }
        manifest["feedback_iterations"] = 3
        current.write_text(json.dumps(manifest))
        result = self.gate("check", "--root", self.repo, "--previous", previous, current, ok=False)
        self.assertIn("final-verify: required", result.stderr)
        self.assertIn("feedback_iterations", result.stderr)
        self.assertIn("mode changed", result.stderr)
        self.assertIn("authorization changed", result.stderr)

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

        pending = self.gate("check", "--root", self.repo, manifest_path, ok=False)
        self.assertNotIn("preflight", pending.stderr)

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

        stale = self.gate("check", "--root", self.repo, manifest_path, ok=False)
        self.assertIn("current applicability assessment", stale.stderr)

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
