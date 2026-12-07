import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from rust_gate import (EXECUTION_GATES, LOOM_AUDIT, WORKFLOW_VERSION, digest, fingerprint,
                       plan_fingerprint, preflight_fingerprint, probe_tool, repair_progress,
                       run_evidence, validate, workspace)


class CompletionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        environment = patch.dict(os.environ, {"PATH": f"{self.bin}:/usr/bin:/bin"})
        environment.start()
        self.addCleanup(environment.stop)
        cargo = self.bin / "cargo"
        cargo.write_text('#!/bin/sh\nif command -v cargo-mutants >/dev/null; then '
                         'exec cargo-mutants --version; fi\n'
                         "echo 'error: no such command: `mutants`' >&2\nexit 101\n")
        cargo.chmod(0o700)
        self.checkout = self.root / "checkout"
        self.checkout.mkdir()
        def git(*args):
            subprocess.run(["git", "-C", str(self.checkout), *args], check=True, capture_output=True)

        git("init")
        (self.checkout / "Cargo.toml").write_text("fixture\n")
        git("add", "Cargo.toml")
        git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
            "-c", "commit.gpgsign=false", "commit", "-m", "fixture")
        self.candidate = workspace(self.checkout)["fingerprint"]
        (self.root / "Cargo.toml").write_text("fixture")
        self.inputs = {
            "files": {"Cargo.toml": hashlib.sha256(b"fixture\n").hexdigest()},
            "toolchain": "rustc fixture", "tools": {"runner": "1"},
            "features": [], "flags": [], "target": "fixture",
            "parameters": {"command": ["fixture"]}, "bounds": {"cases": 1},
        }
        self.log = self.root / "check.log"
        self.log.write_text("fixture output\n")
        self.evidence = {
            "fingerprint": digest(self.inputs), "candidate": self.candidate,
            "path": self.log.name, "sha256": hashlib.sha256(self.log.read_bytes()).hexdigest(),
        }
        self.plan = ["normal", "mutation", "property", "concurrency", "loom", "fuzz",
                     "fault-detection", "residual-risk", "final-verify"]
        self.manifest = {
            "schema_version": 1, "workflow_version": WORKFLOW_VERSION, "target": "fixture",
            "authorization": {"mode": "HARDEN", "scope": "fixture"},
            "depth": "deep", "budget": {"seconds": 30, "expired": False,
                                        "deadline_unix": int(time.time()) + 30},
            "allocation": {"verification_seconds": 5, "checkpoint_seconds": 2},
            "capability_audit": {name: "Fixture method evaluated" for name in
                                 ("mutation", "property", "concurrency", "loom", "fuzz")},
            "tool_probes": {"cargo-mutants": probe_tool("cargo-mutants", self.checkout, 5)},
            "candidate": self.candidate, "outcome": "INTEGRATED",
            "feedback_iterations": 0,
            "required_gates": self.plan.copy(), "risks": [],
            "gates": {gate: {"status": "PASS", "inputs": copy.deepcopy(self.inputs),
                             "evidence": [dict(self.evidence)]} for gate in self.plan},
        }
        self.scratch = self.root / "scratch"
        self.scratch.mkdir()
        (self.scratch / "Cargo.toml").write_text("fixture\n")
        self.state = self.root / "runner-state.json"
        self.execution = self.run_check("baseline")
        for name in EXECUTION_GATES.intersection(self.plan):
            self.manifest["gates"][name]["evidence"].append(dict(self.execution))
        self.manifest["gates"]["final-verify"]["review"] = "independent"
        self.record_verdict()

    def run_check(self, name, **overrides):
        self.state.write_text(json.dumps(self.manifest))
        return run_evidence(self.checkout, self.state, {
            "inputs": self.inputs, "scratch": str(self.scratch), "command": ["/bin/echo", "pass"],
            "version_command": ["/bin/echo", "runner 1"], "timeout_seconds": 5,
            "env": {"CARGO_TARGET_DIR": str(self.root / f"{name}-target")},
            "configuration": "locked-fixture", **overrides,
        }, self.root / name)

    def record_verdict(self):
        preflight = self.root / "preflight.json"
        preflight.write_text(json.dumps({"verdict": "PASS", "candidate": self.candidate,
                                         "assessment": preflight_fingerprint(self.manifest),
                                         "review": "independent"}))
        self.manifest["preflight"] = {"path": preflight.name, "candidate": self.candidate,
                                      "sha256": hashlib.sha256(preflight.read_bytes()).hexdigest()}
        path = self.root / "verdict.json"
        path.write_text(json.dumps({"verdict": "PASS", "candidate": self.candidate,
                                    "plan": plan_fingerprint(self.manifest), "review": "independent"}))
        self.manifest["gates"]["final-verify"]["evidence"] = [
            dict(self.evidence, path=path.name, sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        ]

    def check(self, previous=None):
        return validate(self.manifest, self.checkout, self.candidate, previous, self.root)

    def test_all_pass(self):
        self.assertEqual(self.check(), [])

    def test_loom_omitted_even_from_plan(self):
        self.manifest["required_gates"].remove("loom")
        del self.manifest["gates"]["loom"]
        self.assertTrue(any("loom: missing required gate" in error for error in self.check()))

    def test_integrated_with_partial(self):
        self.manifest["gates"]["loom"].update(status="PARTIAL", reason="runner unavailable")
        self.assertTrue(self.check())

    def test_missing_or_changed_evidence(self):
        self.log.write_text("altered")
        self.assertTrue(self.check())
        self.log.unlink()
        self.assertTrue(self.check())

    def test_stale_candidate(self):
        self.manifest["candidate"] = digest("old candidate")
        self.assertTrue(self.check())

    def test_current_inputs_detect_changed_manifest(self):
        self.assertEqual(self.check(), [])
        (self.checkout / "Cargo.toml").write_text("new")
        self.assertTrue(any("mutation" in error for error in self.check()))

    def test_reuse_and_invalidation(self):
        gate = self.manifest["gates"]["mutation"]
        gate["evidence"][0].update(candidate=digest("prior"), reuse_reason="same locked inputs")
        self.record_verdict()
        self.assertEqual(self.check(), [])
        gate["inputs"]["flags"] = ["--cfg", "loom"]
        self.assertTrue(self.check())

    def test_upgrade_reopens_gate(self):
        previous = copy.deepcopy(self.manifest)
        previous["workflow_version"] = 3
        self.manifest["gates"]["loom"].update(status="PENDING", reason="new workflow requires Loom")
        self.manifest["outcome"] = "PARTIAL"
        self.assertTrue(any("reopen" in error for error in self.check(previous)))
        self.manifest["gates"]["loom"]["reopened"] = "v3 → v4: no Loom result"
        errors = self.check(previous)
        self.assertTrue(any("PENDING" in error for error in errors))
        self.assertFalse(any("reopen" in error for error in errors))

    def test_authorized_isolated_verification(self):
        self.manifest["authorization"]["mode"] = "VERIFY"
        self.manifest["outcome"] = "VERIFIED"
        for name in ("mutation", "property", "concurrency", "loom", "fuzz", "fault-detection"):
            self.manifest["gates"][name]["execution"] = "scratch"
        self.record_verdict()
        self.assertEqual(self.check(), [])
        self.manifest["gates"]["mutation"]["execution"] = "checkout"
        self.assertTrue(any("scratch" in error for error in self.check()))

    def test_plan_change_requires_new_verdict(self):
        self.manifest["gates"]["loom"]["inputs"]["bounds"]["cases"] = 8
        self.assertTrue(any("verdict does not pass" in error for error in self.check()))

    def test_report_only_changes_preserve_verdict(self):
        previous = copy.deepcopy(self.manifest)
        self.manifest["report_metadata"] = {"heading": "Reformatted"}
        self.manifest["gates"]["loom"]["notes"] = "Presentation only"
        self.assertFalse(repair_progress(previous, self.manifest)["review_identity_changed"])
        self.assertEqual(self.check(previous), [])

    def test_semantic_change_cannot_replace_independent_audit_with_inline(self):
        previous = copy.deepcopy(self.manifest)
        self.manifest["gates"]["residual-risk"]["high_relevance"] = True
        final = self.manifest["gates"]["final-verify"]
        final.update(review="inline", limitation="Reviewer unavailable")
        self.record_verdict()
        path = self.root / "verdict.json"
        verdict = json.loads(path.read_text())
        verdict["review"] = "inline"
        path.write_text(json.dumps(verdict))
        final["evidence"][0]["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        self.assertTrue(any("fresh independent audit" in error for error in self.check(previous)))

    def test_changed_capability_audit_requires_preflight(self):
        self.manifest["capability_audit"]["loom"] = "Component model discovered"
        self.assertTrue(any("preflight does not pass" in error for error in self.check()))

    def test_budget_exhaustion(self):
        self.manifest["budget"]["expired"] = True
        self.manifest["gates"]["loom"].update(status="PENDING", reason="budget exhausted")
        self.assertTrue(any("PENDING" in error for error in self.check()))

    def test_illegal_feedback_count(self):
        previous = copy.deepcopy(self.manifest)
        previous["feedback_iterations"] = 2
        self.assertTrue(any("decreased" in error for error in self.check(previous)))
        self.manifest["feedback_iterations"] = 3
        self.assertTrue(any("between zero and two" in error for error in self.check()))

    def test_risk_records_contract_source_and_probed_inputs(self):
        row = {"id": "usage-fields", "contract": "decoded usage fields",
               "risk": "a fraction reads as zero", "method": "mutation",
               "durable_check": "fixture replay", "positive": "fixture", "negative": "fixture",
               "bounds": "fixture", "limitations": "fixture"}
        self.manifest["risks"].append(row)
        self.record_verdict()
        self.assertTrue(any("usage-fields: risk needs contract_source" in error
                            for error in self.check()))
        row["contract_source"] = "tests"
        self.assertTrue(any("usage-fields: risk needs contract_source" in error
                            for error in self.check()))
        row["contract_source"] = "implementation-only"
        row["inputs_probed"] = "   "
        self.assertTrue(any("implementation-only contract needs inputs_probed" in error
                            for error in self.check()))
        row["inputs_probed"] = "integer, u64::MAX, non-numeric; non-numeric returns 0"
        self.assertTrue(any("name the implementation-only source in limitations" in error
                            for error in self.check()))
        row["limitations"] = "implementation-only contract; sender spellings unknown"
        self.record_verdict()
        self.assertEqual(self.check(), [])
        row["inputs_probed"] = "integer"
        self.assertTrue(any("verdict does not pass" in error for error in self.check()))
        row["inputs_probed"] = "integer, u64::MAX, non-numeric; non-numeric returns 0"
        self.record_verdict()
        row["contract_source"] = "specification"
        errors = self.check()
        self.assertTrue(any("preflight does not pass" in error for error in errors))
        self.assertTrue(any("verdict does not pass" in error for error in errors))

    def test_external_contract_source_needs_no_probed_inputs(self):
        row = {"id": "home-url", "contract": "home URL keeps scheme and host",
               "risk": "query dropped", "method": "property", "durable_check": "fixture test",
               "positive": "fixture", "negative": "fixture", "bounds": "fixture",
               "limitations": "fixture"}
        self.manifest["risks"].append(row)
        for source in ("specification", "captured-inputs", "other-implementation"):
            row["contract_source"] = source
            self.record_verdict()
            self.assertEqual(self.check(), [])
        row["contract_source"] = "callers-and-tests"
        row["inputs_probed"] = "schedules and values the callers exercise"
        self.record_verdict()
        self.assertEqual(self.check(), [])
        row["inputs_probed"] = ""
        self.assertTrue(any("callers-and-tests contract needs inputs_probed" in error
                            for error in self.check()))

    def test_unjustified_not_applicable(self):
        self.manifest["gates"]["loom"]["status"] = "NOT_APPLICABLE"
        self.assertTrue(any("NOT_APPLICABLE needs" in error for error in self.check()))

    def test_justified_not_applicable(self):
        self.manifest["gates"]["loom"].update(status="NOT_APPLICABLE", applicability={
            "kind": "NO_APPLICABLE_RISK", "reason": "fixture has no modeled synchronization",
            "basis": "fixture contract audit",
            "mechanisms": {key: {"disposition": "ABSENT", "basis": "Checked fixture"}
                           for key in LOOM_AUDIT},
        })
        self.record_verdict()
        self.assertEqual(self.check(), [])
        self.manifest["gates"]["loom"]["applicability"]["mechanisms"]["component_models"] = {
            "disposition": "MODELABLE", "basis": "Real coordination component",
        }
        self.record_verdict()
        self.assertTrue(any("conflicts with modelable" in error for error in self.check()))

    def test_whole_stack_loom_waiver_is_not_enough(self):
        self.manifest["gates"]["loom"].update(status="NOT_APPLICABLE", applicability={
            "kind": "NO_APPLICABLE_RISK", "reason": "whole stack cannot be instrumented",
            "basis": "runtime is not instrumented",
        })
        self.record_verdict()
        self.assertTrue(any("mechanism-by-mechanism" in error for error in self.check()))

    def test_missing_tool_probe(self):
        del self.manifest["tool_probes"]["cargo-mutants"]
        self.record_verdict()
        self.assertTrue(any("missing executable probe" in error for error in self.check()))

    def test_tool_becomes_available_and_reopens_mutation(self):
        previous = copy.deepcopy(self.manifest)
        self.assertEqual(previous["tool_probes"]["cargo-mutants"]["status"], "UNAVAILABLE")
        executable = self.bin / "cargo-mutants"
        executable.write_text("#!/bin/sh\necho cargo-mutants fixture-1\n")
        executable.chmod(0o700)
        self.manifest["tool_probes"]["cargo-mutants"] = probe_tool("cargo-mutants", self.checkout, 5)
        self.assertEqual(self.manifest["tool_probes"]["cargo-mutants"]["status"], "AVAILABLE")
        self.record_verdict()
        errors = self.check(previous)
        self.assertTrue(any("automated sampling" in error for error in errors))
        self.assertTrue(any("record reopened gate" in error for error in errors))
        gate = self.manifest["gates"]["mutation"]
        gate.update(strategy="automated", reopened="runner now available; reran sample")
        self.add_mutation_outcome(timeout=False)
        self.record_verdict()
        self.assertEqual(self.check(previous), [])

    def test_historical_pass_cannot_supersede_current_partial(self):
        previous = copy.deepcopy(self.manifest)
        self.manifest["gates"]["loom"].update(status="PARTIAL", reopened="new model needed")
        self.manifest["outcome"] = "PARTIAL"
        self.assertTrue(any("loom: PARTIAL" in error for error in self.check(previous)))

    def test_expired_deadline_refuses_new_stage(self):
        self.manifest["budget"]["deadline_unix"] = int(time.time()) - 1
        path = self.root / "current.json"
        path.write_text(json.dumps(self.manifest))
        result = subprocess.run([sys.executable, "-B", str(Path(__file__).with_name("rust_gate.py")),
                                 "budget", str(path)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("checkpoint incomplete work", result.stderr)

    def test_publish_current_partial_rejects_stale_writer(self):
        current = self.root / "current.json"
        draft = self.root / "draft.json"
        checkout = self.root / "publish-checkout"
        checkout.mkdir()
        command = [sys.executable, "-B", str(Path(__file__).with_name("rust_gate.py")),
                   "publish", "--root", str(checkout), str(current), str(draft)]
        self.manifest["outcome"] = "PENDING"
        draft.write_text(json.dumps(self.manifest))
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        original = hashlib.sha256(current.read_bytes()).hexdigest()
        self.manifest["outcome"] = "PARTIAL"
        self.manifest["gates"]["loom"]["status"] = "PARTIAL"
        draft.write_text(json.dumps(self.manifest))
        result = subprocess.run(command + ["--expected", original], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        result = subprocess.run(command + ["--expected", original], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(json.loads(current.read_text())["gates"]["loom"]["status"], "PARTIAL")

    def test_input_fingerprint_is_order_independent(self):
        self.assertEqual(fingerprint(self.inputs, self.root),
                         fingerprint(dict(reversed(list(self.inputs.items()))), self.root))

    def test_cli_and_concurrent_workspace_changes(self):
        checkout = self.checkout
        path = self.root / "manifest.json"
        path.write_text(json.dumps(self.manifest))
        command = [sys.executable, "-B", str(Path(__file__).with_name("rust_gate.py")),
                   "check", "--root", str(checkout), str(path)]
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        (checkout / "untracked.rs").write_text("concurrent edit")
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("candidate fingerprint changed", result.stderr)

    def add_mutation_outcome(self, timeout=True):
        raw_diff = "--- Cargo.toml\n+++ replace fixture\n@@ -1 +1 @@\n-fixture\n+fault\n"
        mutant = "Cargo.toml:1: replace fixture"
        outcomes = {"timeout": int(timeout), "total_mutants": 1,
                    "end_time": "2026-12-02T00:00:01Z", "outcomes": []}
        if timeout:
            outcomes["outcomes"].append({"summary": "Timeout", "diff_path": "mutant.diff",
                                         "scenario": {"Mutant": {"name": mutant, "file": "Cargo.toml"}}})
        command = [sys.executable, "-c",
                   "from pathlib import Path; import sys\n"
                   "Path('outcomes.json').write_text(sys.argv[1])\n"
                   "Path('mutant.diff').write_text(sys.argv[2])\n"
                   "sys.exit(int(sys.argv[3]))",
                   json.dumps(outcomes), raw_diff, "3" if timeout else "0"]
        raw = self.run_check("sweep", command=command, capture=["outcomes.json", "mutant.diff"])
        gate = self.manifest["gates"]["mutation"]
        gate.update(strategy="automated", mutation_outcome={
            "raw": raw["path"], "outcomes_file": "outcomes.json",
            "format": "cargo-mutants", "timeouts": [],
        })
        gate["evidence"].append(raw)
        return mutant, gate

    def test_exact_timeout_replay(self):
        mutant, gate = self.add_mutation_outcome()
        replay = self.run_check("replay", mutant=mutant, cargo_mutants_file="Cargo.toml",
                                fault_patch=str(self.root / "sweep/runner/mutant.diff"),
                                command=[sys.executable, "-c",
                                         "from pathlib import Path\n"
                                         "assert Path('Cargo.toml').read_text() == 'fixture\\n', "
                                         "'intended fixture assertion'"])
        gate["evidence"].append(replay)
        gate["mutation_outcome"]["timeouts"].append({
            "mutant": mutant, "replay": replay["path"], "configuration": "locked-fixture",
            "expected_rejection": "AssertionError: intended fixture assertion",
        })
        self.record_verdict()
        self.assertEqual(self.check(), [])
        gate["mutation_outcome"]["timeouts"][0]["configuration"] = "other"
        self.record_verdict()
        self.assertTrue(any("unresolved timeout" in error for error in self.check()))

    def test_unresolved_timeout_cannot_be_omitted(self):
        self.add_mutation_outcome()
        self.record_verdict()
        self.assertTrue(any("unresolved timeout" in error for error in self.check()))

    def test_different_patch_cannot_resolve_timeout(self):
        mutant, gate = self.add_mutation_outcome()
        patch_path = self.root / "different.diff"
        patch_path.write_text("--- a/Cargo.toml\n+++ b/Cargo.toml\n@@ -1 +1 @@\n-fixture\n+other\n")
        replay = self.run_check("wrong-fault", mutant=mutant, fault_patch=str(patch_path),
                                command=["/bin/sh", "-c", "echo assertion; exit 1"])
        gate["evidence"].append(replay)
        gate["mutation_outcome"]["timeouts"].append({
            "mutant": mutant, "replay": replay["path"], "configuration": "locked-fixture",
            "expected_rejection": "assertion",
        })
        self.record_verdict()
        self.assertTrue(any("unresolved timeout" in error for error in self.check()))

    def test_scratch_mismatch_is_refused_before_execution(self):
        (self.scratch / "Cargo.toml").write_text("wrong revision\n")
        with self.assertRaisesRegex(ValueError, "scratch input mismatch"):
            self.run_check("invalid")
        self.assertFalse((self.root / "invalid").exists())

    def test_missing_execution_provenance_is_historical_until_rerun(self):
        gate = self.manifest["gates"]["normal"]
        historical = dict(self.evidence, kind="execution")
        gate["evidence"] = [historical]
        self.record_verdict()
        self.assertTrue(any("execution-time provenance" in error for error in self.check()))
        gate["historical_evidence"] = [historical]
        gate["evidence"] = [self.run_check("rerun")]
        self.record_verdict()
        self.assertEqual(self.check(), [])

    def test_no_change_verification(self):
        self.manifest["outcome"] = "VERIFIED"
        self.assertEqual(self.check(), [])
        self.assertEqual(workspace(self.checkout)["fingerprint"], self.candidate)

    def test_cli_run_captures_input_drift(self):
        spec = self.root / "run.json"
        spec.write_text(json.dumps({
            "inputs": self.inputs, "scratch": str(self.scratch), "timeout_seconds": 5,
            "env": {"CARGO_TARGET_DIR": str(self.root / "external-target")},
            "version_command": ["/bin/echo", "runner 1"],
            "command": ["/bin/sh", "-c", "echo changed > Cargo.toml"],
        }))
        result = subprocess.run([sys.executable, "-B", str(Path(__file__).with_name("rust_gate.py")),
                                 "run", "--root", str(self.checkout), "--state", str(self.state),
                                 str(spec), str(self.root / "drift")], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.manifest["gates"]["normal"]["evidence"] = [json.loads(result.stdout)]
        self.record_verdict()
        self.assertTrue(any("inputs changed during execution" in error for error in self.check()))
        self.assertEqual(workspace(self.checkout)["fingerprint"], self.candidate)

    def test_repeated_repair_without_progress(self):
        self.manifest["gates"]["loom"]["status"] = "PARTIAL"
        previous = copy.deepcopy(self.manifest)
        self.manifest["gates"]["loom"]["notes"] = "Retry failed again"
        progress = repair_progress(previous, self.manifest)
        self.assertEqual(progress["repeated"], ["loom"])
        self.assertFalse(progress["substantive_progress"])
        self.assertFalse(progress["review_identity_changed"])
        self.manifest["required_gates"].append("other")
        self.manifest["gates"]["other"] = {"status": "PENDING"}
        progress = repair_progress(previous, self.manifest)
        self.assertEqual(progress["new_required"], ["other"])
        self.assertEqual(progress["repeated"], ["loom"])
        self.assertTrue(progress["review_identity_changed"])
        self.assertFalse(progress["substantive_progress"])
        self.manifest["gates"]["loom"]["status"] = "PASS"
        self.assertTrue(repair_progress(previous, self.manifest)["substantive_progress"])


if __name__ == "__main__":
    unittest.main()
