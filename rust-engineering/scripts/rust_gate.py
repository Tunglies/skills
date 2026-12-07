"""Local Rust gate checks and execution evidence."""

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time


WORKFLOW_VERSION = "5.2"
SUCCESS = {"VERIFIED", "INTEGRATED"}
STATUSES = {"PASS", "PARTIAL", "PENDING", "BLOCKED", "NOT_APPLICABLE"}
DEEP_GATES = {"mutation", "property", "concurrency", "loom", "fuzz",
              "fault-detection", "residual-risk"}
SPECIALISTS = {"mutation", "property", "concurrency", "loom", "fuzz",
               "fault-detection", "performance"}
MODES = ("HARDEN", "VERIFY", "REMEDIATE", "DISCOVER")
CONTRACT_SOURCES = ("specification", "captured-inputs", "other-implementation",
                    "callers-and-tests", "implementation-only")
CODE_SOURCES = ("callers-and-tests", "implementation-only")
LOOM_AUDIT = ("atomics_cas", "claim_release", "transactions", "resource_lifecycle",
              "component_models", "conditional_adapters", "tokio_waiters")
REPORT_FIELDS = {"report", "report_metadata", "notes", "updated_at", "reopened",
                 "next_action", "history", "historical_evidence"}
EXECUTION_GATES = (SPECIALISTS - {"fault-detection"}) | {"normal"}
RUN_ENV = ("PATH", "CARGO_HOME", "RUSTUP_HOME", "RUSTUP_TOOLCHAIN", "RUSTC", "RUSTFLAGS",
           "CARGO_ENCODED_RUSTFLAGS", "CARGO_TARGET_DIR", "CARGO_BUILD_TARGET", "RUSTC_WRAPPER",
           "RUSTC_WORKSPACE_WRAPPER", "RUSTDOC", "RUSTDOCFLAGS", "CARGO_INCREMENTAL")


def recorded_env(key):
    return key in RUN_ENV or re.fullmatch(r"(LOOM|PROPTEST|RUST_TEST)_[A-Z0-9_]+", key)


def mandatory_gates(mode, depth):
    base = {"normal", "final-verify"}
    return base | DEEP_GATES if depth == "deep" and mode in {"HARDEN", "VERIFY"} else base


def plan_fingerprint(manifest):
    payload = {key: manifest[key] for key in ("workflow_version", "target", "authorization",
                                             "depth", "required_gates", "risks")}
    payload["required_gates"] = sorted(payload["required_gates"])
    payload["tool_probes"] = manifest.get("tool_probes", {})
    payload["capability_audit"] = manifest.get("capability_audit", {})
    payload["gates"] = {name: {key: value for key, value in gate.items() if key not in REPORT_FIELDS}
                        if isinstance(gate, dict) else gate
                        for name, gate in manifest["gates"].items()
                        if name != "final-verify"}
    payload["risks"] = [{key: value for key, value in risk.items() if key not in REPORT_FIELDS}
                        if isinstance(risk, dict) else risk for risk in payload["risks"]]
    return digest(payload)


def environment(root):
    names = ("PATH", "CARGO_HOME", "RUSTUP_HOME", "RUSTUP_TOOLCHAIN", "RUSTC",
             "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "CARGO_BUILD_TARGET", "RUSTC_WRAPPER")
    return digest({"root": str(root.resolve()), "env": {key: os.environ.get(key) for key in names}})


def remaining(budget, now=None):
    return budget["deadline_unix"] - (time.time() if now is None else now)


def probe_tool(name, root, timeout):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", name):
        raise ValueError("tool must be an executable name")
    invocation = ["cargo", "mutants", "--version"] if name == "cargo-mutants" else [name, "--version"]
    paths = {tool: shutil.which(tool) for tool in {name, invocation[0]}}
    command = [paths[invocation[0]] or invocation[0], *invocation[1:]]
    record = {"command": command, "paths": paths, "environment": environment(root),
              "exit": None, "version": "", "status": "ERROR"}
    try:
        run = subprocess.run(command, cwd=root, capture_output=True, text=True,
                             errors="replace", timeout=timeout)
        output = (run.stdout + run.stderr).strip()
        record.update(exit=run.returncode, version=output if run.returncode == 0 else "",
                      output=output, status="AVAILABLE" if run.returncode == 0 and output else "ERROR")
        if (name == "cargo-mutants" and run.returncode != 0 and not paths[name]
                and "no such command: `mutants`" in output):
            record["status"] = "UNAVAILABLE"
    except FileNotFoundError as error:
        record.update(exit=127, output=str(error), status="UNAVAILABLE")
    except subprocess.TimeoutExpired:
        record["output"] = "version probe timed out"
    return record


def probe_errors(probe, root, name):
    if not isinstance(probe, dict) or not isinstance(probe.get("command"), list) or not (
            probe["command"] and all(text(arg) for arg in probe["command"])
            and isinstance(probe.get("paths"), dict) and name in probe["paths"]
            and type(probe.get("exit")) is int and text(probe.get("output"))):
        return ["missing executable probe evidence (command, paths, exit and output)"]
    if probe.get("environment") != environment(root):
        return ["tool probe environment changed; re-probe"]
    expected = ["cargo", "mutants", "--version"] if name == "cargo-mutants" else [name, "--version"]
    if [Path(probe["command"][0]).name, *probe["command"][1:]] != expected:
        return ["unexpected version probe command; re-probe"]
    if probe["paths"][name] != shutil.which(name):
        return ["resolved executable path changed; re-probe"]
    if name == "cargo-mutants" and probe["paths"].get("cargo") != shutil.which("cargo"):
        return ["resolved Cargo executable changed; re-probe"]
    if probe.get("status") == "AVAILABLE" and probe["exit"] == 0 and text(probe.get("version")):
        return []
    if probe.get("status") == "UNAVAILABLE" and not probe["paths"][name]:
        if probe["exit"] == 127 or (
                name == "cargo-mutants" and probe["exit"] != 0
                and "no such command: `mutants`" in probe["output"]):
            return []
    return ["tool probe inconclusive; resolve failure or keep the gate open"]


def tool_changes(previous, current):
    return {name for name, probe in current.items()
            if isinstance(probe, dict) and probe.get("status") == "AVAILABLE"
            and isinstance(previous.get(name), dict)
            and previous[name].get("status") == "UNAVAILABLE"}


def preflight_fingerprint(manifest):
    plan = {key: manifest[key] for key in ("workflow_version", "target", "authorization", "depth")}
    plan["required_gates"] = sorted(manifest["required_gates"])
    plan["risks"] = [{**{key: row[key] for key in ("id", "contract", "risk", "method")},
                      "contract_source": row.get("contract_source")}
                     for row in manifest["risks"]]
    plan["waivers"] = {name: gate.get("applicability") for name, gate in manifest["gates"].items()
                       if gate.get("status") == "NOT_APPLICABLE"}
    plan["tool_probes"] = manifest.get("tool_probes", {})
    plan["capability_audit"] = manifest.get("capability_audit", {})
    plan["allocation"] = manifest.get("allocation")
    return digest(plan)


def preflight_errors(manifest, directory, root):
    audit = manifest.get("capability_audit")
    if not isinstance(audit, dict) or any(not text(audit.get(method)) for method in
                                         ("mutation", "property", "concurrency", "loom", "fuzz")):
        return ["preflight needs capability audit entries for mutation, property, concurrency, Loom and fuzz"]
    allocation = manifest.get("allocation")
    if not isinstance(allocation, dict) or any(type(allocation.get(key)) is not int
            or allocation[key] <= 0 for key in ("verification_seconds", "checkpoint_seconds")):
        return ["preflight needs positive verification and checkpoint reserves"]
    if sum(allocation[key] for key in ("verification_seconds", "checkpoint_seconds")) >= (
            manifest["budget"]["seconds"]):
        return ["preflight reserves leave no execution time"]
    gates = manifest["gates"]
    probes = manifest.get("tool_probes", {})
    if not isinstance(probes, dict):
        return ["preflight needs valid tool probe records"]
    if gates.get("mutation", {}).get("status") != "NOT_APPLICABLE":
        errors = probe_errors(probes.get("cargo-mutants"), root, "cargo-mutants")
        if errors:
            return [f"preflight cargo-mutants: {error}" for error in errors]
    review = manifest.get("preflight")
    if not isinstance(review, dict):
        return ["deep HARDEN requires a preflight applicability review"]
    try:
        path = (directory / review["path"]).resolve(strict=True)
        if not path.is_relative_to(directory.resolve()) or file_digest(path) != review["sha256"]:
            raise ValueError("preflight artifact path or hash differs")
        result = json.loads(path.read_text())
        if (result["verdict"] != "PASS" or not checksum(result["candidate"])
                or result["candidate"] != review.get("candidate")
                or result["assessment"] != preflight_fingerprint(manifest)):
            raise ValueError("preflight does not pass the current applicability assessment")
        if result["review"] == "inline" and text(result.get("limitation")):
            return []
        if result["review"] != "independent":
            raise ValueError("record independent review or inline fallback limitation")
    except (KeyError, OSError, TypeError, ValueError, RuntimeError) as error:
        return [f"preflight: {error}"]
    return []


def publish(path, payload):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            json.dump(payload, stream, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


def file_digest(path):
    with path.open("rb") as stream:
        checksum = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(chunk)
        return checksum.hexdigest()


def git(root, *args):
    return subprocess.check_output(["git", "-C", os.fspath(root), *args],
                                   env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"})


def workspace(root):
    root = root.resolve()
    if Path(os.fsdecode(git(root, "rev-parse", "--show-toplevel").rstrip(b"\n"))) != root:
        raise ValueError("--root must be the active Git worktree root")
    head = git(root, "rev-parse", "HEAD").decode().strip()
    diffs = {}
    for label, options in (("staged", ["--cached"]), ("unstaged", [])):
        patch = git(root, "diff", *options, "--binary", "--no-ext-diff",
                    "--no-textconv", "--ignore-submodules=none", "--")
        diffs[label] = hashlib.sha256(patch).hexdigest()
    untracked = {}
    for name in git(root, "ls-files", "--others", "--exclude-standard", "-z").split(b"\0"):
        if name:
            path = root / os.fsdecode(name)
            untracked[os.fsdecode(name)] = (
                digest(["symlink", os.readlink(path)]) if path.is_symlink() else file_digest(path)
            )
    snapshot = {"root": str(root), "head": head, "diffs": diffs, "untracked": untracked}
    return {**snapshot, "fingerprint": digest(snapshot)}


def fingerprint(inputs, root):
    return digest(resolve_inputs(inputs, root))


def resolve_inputs(inputs, root):
    return {**inputs, "files": {
        name: file_digest((root / name).resolve(strict=True)) for name in inputs["files"]
    }}


def source_hashes(root, names, optional=()):
    result = {}
    for name in names:
        path = (root / name).resolve()
        if Path(name).is_absolute() or not path.is_relative_to(root):
            raise ValueError(f"execution input must be inside its source root: {name}")
        result[name] = None if name in optional and not path.exists() else file_digest(path)
    return result


def cargo_mutant_patch(patch, name):
    """cargo-mutants puts a change description in the new-file label."""
    header, separator, hunks = patch.partition(b"\n@@ ")
    labels = header.splitlines()
    path = os.fsencode(name)
    if (not separator or len(labels) != 2 or labels[0] != b"--- " + path
            or not labels[1].startswith(b"+++ ") or b"\n" in path):
        raise ValueError("unexpected cargo-mutants diff headers")
    return b"--- a/" + path + b"\n+++ b/" + path + separator + hunks


def run_evidence(root, state_path, spec, output):
    """Execute a trusted argv and publish a receipt only after the log is complete."""
    root = root.resolve()
    task = state_path.resolve().parent
    output = output.resolve()
    if task.is_relative_to(root) or not output.is_relative_to(task) or output == task:
        raise ValueError("use a new evidence directory inside the external task directory")
    state = json.loads(state_path.read_text())
    allocation = state.get("allocation", {})
    reserve = allocation.get("checkpoint_seconds", 0)
    if not spec.get("final_verification"):
        reserve += allocation.get("verification_seconds", 0)
    available = remaining(state["budget"]) - reserve
    timeout = spec["timeout_seconds"]
    if type(timeout) is not int or timeout <= 0 or available <= 0:
        raise ValueError("positive run timeout and shared budget are required")
    deadline = time.monotonic() + min(timeout, available)
    candidate = workspace(root)["fingerprint"]
    if candidate != state["candidate"]:
        raise ValueError("candidate changed; revalidate and publish state before executing")
    inputs = spec["inputs"]
    names = inputs["files"]
    if not names:
        raise ValueError("record a nonempty execution input inventory")
    baseline = source_hashes(root, names)
    if baseline != names:
        raise ValueError("candidate execution inputs changed before the run")

    source = Path(spec.get("scratch", root)).resolve(strict=True)
    cwd = (source / spec.get("cwd", ".")).resolve(strict=True)
    scratch = source != root
    if not cwd.is_dir() or not cwd.is_relative_to(source):
        raise ValueError("working directory must be inside the source root")
    if scratch and (source.is_relative_to(root) or root.is_relative_to(source)
                    or output.is_relative_to(source) or source.is_relative_to(output)):
        raise ValueError("scratch source, evidence output and active checkout must be isolated")
    if source_hashes(source, names) != baseline:
        raise ValueError("scratch input mismatch before applying any replay patch")
    command = spec["command"]
    version_command = spec["version_command"]
    if any(not isinstance(argv, list) or not argv or not text(argv[0])
           or not all(isinstance(arg, str) for arg in argv)
           for argv in (command, version_command)):
        raise ValueError("command and version_command must be argv arrays")
    overrides = spec.get("env", {})
    additional_env = spec.get("env_keys", [])
    if not isinstance(additional_env, list) or any(
            not isinstance(key, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key)
            for key in additional_env):
        raise ValueError("env_keys must list material, non-secret environment names")
    if any(not recorded_env(key) and key not in additional_env for key in overrides):
        raise ValueError("use only supported non-secret execution environment overrides")
    env = {**os.environ, **overrides}
    target = Path(env.get("CARGO_TARGET_DIR", ""))
    if not target.is_absolute() or target.resolve().is_relative_to(root):
        raise ValueError("set an isolated external CARGO_TARGET_DIR")
    captures = spec.get("capture", [])
    if any(not scratch or Path(pattern).is_absolute() or ".." in Path(pattern).parts
           for pattern in captures):
        raise ValueError("runner artifacts must be captured from inside scratch")

    def left():
        seconds = deadline - time.monotonic()
        if seconds <= 0:
            raise ValueError("execution window exhausted before check started")
        return seconds

    version = subprocess.run(version_command, cwd=cwd, env=env, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, errors="replace",
                             timeout=min(10, left()), check=True).stdout.strip()
    if not version:
        raise ValueError("version probe produced no version")
    patches = {}
    added = set()
    before = baseline
    for kind in ("instrumentation_patch", "fault_patch"):
        if kind not in spec:
            continue
        if not scratch:
            raise ValueError("replay patches require a disposable scratch source")
        patch = Path(spec[kind]).read_bytes()
        if kind == "fault_patch" and "cargo_mutants_file" in spec:
            patch = cargo_mutant_patch(patch, spec["cargo_mutants_file"])
        patches[kind] = patch
        paths = subprocess.check_output(["git", "apply", "--numstat", "-z"], input=patch,
                                        cwd=source, timeout=left())
        rows = [row.split(b"\t", 2) for row in paths.split(b"\0") if row]
        if any(len(row) != 3 or not row[2] for row in rows):
            raise ValueError("replay patches must use explicit file paths without renames")
        touched = {os.fsdecode(row[2]) for row in rows}
        extras = touched.difference(names, added)
        if not touched or (
                extras and (kind != "instrumentation_patch"
                            or any(value is not None for path in (root, source)
                                   for value in source_hashes(path, extras, extras).values()))):
            raise ValueError("replay patch paths must be inventoried or new scratch instrumentation")
        added.update(extras)
        subprocess.run(["git", "apply", "-"], cwd=source, input=patch, check=True, timeout=left())
        changed = source_hashes(source, names.keys() | added)
        if changed == before:
            raise ValueError("replay patch did not change inventoried inputs")
        before = changed
    if (source_hashes(source, before) != before or source_hashes(root, names) != baseline
            or any(value is not None for value in source_hashes(root, added, added).values())):
        raise ValueError("execution inputs changed during preparation")
    if any(path.is_file() for pattern in captures for path in cwd.glob(pattern)):
        raise ValueError("use fresh scratch output; a runner artifact already exists")
    left()
    output.mkdir()
    patch_hashes = {}
    for kind, patch in patches.items():
        (output / f"{kind}.diff").write_bytes(patch)
        patch_hashes[kind] = hashlib.sha256(patch).hexdigest()
    log = output / "output.log"
    start = time.time()
    clock = time.monotonic()
    timed_out = False
    with log.open("xb") as stream:
        process = subprocess.Popen(command, cwd=cwd, env=env, stdout=stream,
                                   stderr=subprocess.STDOUT, start_new_session=True)
        try:
            process.wait(timeout=max(0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
        os.fsync(stream.fileno())
    end = time.time()
    duration = time.monotonic() - clock
    try:
        after = source_hashes(source, before)
        candidate_after = source_hashes(root, names)
        candidate_added_after = source_hashes(root, added, added)
    except (OSError, ValueError):
        after = candidate_after = candidate_added_after = None
    artifacts = {}
    for pattern in captures:
        for path in cwd.glob(pattern):
            if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(source):
                continue
            name = str(path.relative_to(cwd))
            if name in artifacts:
                continue
            destination = output / "runner" / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, destination)
            artifacts[name] = file_digest(destination)
    receipt = {
        "format": "rust-execution/1", "candidate": candidate, "fingerprint": digest(inputs),
        "candidate_before": baseline, "candidate_after": candidate_after,
        "scratch_added": sorted(added), "candidate_added_after": candidate_added_after,
        "source": str(source), "scratch": scratch, "before": before, "after": after,
        "executed_fingerprint": digest(before),
        "fault_sha256": patch_hashes.get("fault_patch"),
        "instrumentation_sha256": patch_hashes.get("instrumentation_patch"),
        "mutant": spec.get("mutant"),
        "configuration": spec.get("configuration"), "cwd": str(cwd), "command": command,
        "version_command": version_command, "version": version,
        "environment": {key: env.get(key) for key in sorted(
            set(RUN_ENV) | set(additional_env) | {key for key in env if recorded_env(key)})},
        "started": start, "ended": end, "duration": duration,
        "exit": process.returncode, "timed_out": timed_out,
        "log": log.name, "log_sha256": file_digest(log), "artifacts": artifacts,
    }
    path = output / "execution.json"
    publish(path, receipt)
    return {"kind": "execution", "path": str(path.relative_to(task)), "sha256": file_digest(path),
            "candidate": candidate, "fingerprint": receipt["fingerprint"]}


def text(value):
    return isinstance(value, str) and bool(value.strip())


def checksum(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def artifact_errors(records, directory, expected, candidate, gate):
    if not isinstance(records, list) or not records:
        return ["missing evidence"]
    errors = []
    for record in records:
        if not isinstance(record, dict) or not text(record.get("path")):
            errors.append("invalid evidence reference")
            continue
        if record.get("fingerprint") != expected:
            errors.append(f"stale evidence fingerprint: {record['path']}")
        origin = record.get("candidate")
        if not checksum(origin) or (origin != candidate and
                (gate == "final-verify" or not text(record.get("reuse_reason")))):
            errors.append("evidence candidate differs; record justified reuse or rerun")
        try:
            path = (directory / record["path"]).resolve(strict=True)
            if not path.is_relative_to(directory.resolve()) or not path.is_file():
                raise ValueError("artifact must be a file inside the task directory")
            if file_digest(path) != record.get("sha256"):
                errors.append(f"evidence artifact hash differs: {record['path']}")
        except (OSError, ValueError, RuntimeError) as error:
            errors.append(f"invalid evidence artifact {record['path']}: {error}")
    return errors


def artifact_path(directory, name):
    path = (directory / name).resolve(strict=True)
    if not path.is_relative_to(directory.resolve()) or not path.is_file():
        raise ValueError(f"invalid task artifact: {name}")
    return path


def execution_record(directory, reference, inputs, require_scratch):
    path = artifact_path(directory, reference["path"])
    try:
        receipt = json.loads(path.read_text())
    except ValueError as error:
        raise ValueError("missing execution-time provenance; retain historically and rerun") from error
    if not isinstance(receipt, dict) or receipt.get("format") != "rust-execution/1":
        raise ValueError("missing execution-time provenance; retain historically and rerun")
    if (receipt.get("candidate") != reference["candidate"]
            or receipt.get("fingerprint") != reference["fingerprint"]
            or receipt.get("candidate_before") != inputs["files"]
            or receipt.get("candidate_after") != inputs["files"]):
        raise ValueError("execution candidate or method inputs differ; rerun")
    before = receipt["before"]
    fault = receipt["fault_sha256"]
    instrumentation = receipt["instrumentation_sha256"]
    added = set(receipt["scratch_added"])
    if (added.intersection(inputs["files"]) or added and instrumentation is None
            or receipt["candidate_added_after"] != dict.fromkeys(added)
            or set(before) != inputs["files"].keys() | added or before != receipt.get("after")
            or digest(before) != receipt["executed_fingerprint"]
            or (fault is None and instrumentation is None and before != inputs["files"])):
        raise ValueError("scratch replay input mismatch or inputs changed during execution")
    for kind, sha in (("fault_patch", fault), ("instrumentation_patch", instrumentation)):
        if sha is not None and (receipt["scratch"] is not True or not checksum(sha)
                                or file_digest(artifact_path(directory, path.parent / f"{kind}.diff")) != sha):
            raise ValueError(f"invalid execution replay patch: {kind}")
    if require_scratch and receipt["scratch"] is not True:
        raise ValueError("expected isolated scratch execution")
    if (not all(text(receipt.get(key)) for key in ("source", "cwd", "version"))
            or not isinstance(receipt.get("environment"), dict)
            or not isinstance(receipt.get("command"), list) or not receipt["command"]
            or not isinstance(receipt.get("version_command"), list) or not receipt["version_command"]
            or type(receipt.get("exit")) is not int or type(receipt.get("timed_out")) is not bool
            or not all(type(receipt.get(key)) in (int, float) for key in ("started", "ended", "duration"))
            or receipt["ended"] < receipt["started"] or receipt["duration"] < 0):
        raise ValueError("incomplete execution-time provenance")
    log = artifact_path(directory, path.parent.relative_to(directory.resolve()) / receipt["log"])
    if file_digest(log) != receipt["log_sha256"]:
        raise ValueError("execution log hash differs")
    for name, sha in receipt["artifacts"].items():
        artifact = artifact_path(directory, path.parent / "runner" / name)
        if file_digest(artifact) != sha:
            raise ValueError(f"runner artifact hash differs: {name}")
    return receipt, log


def mutation_timeout_errors(gate, executions):
    outcome = gate.get("mutation_outcome")
    if outcome is None and gate.get("strategy") not in ("automated", "project-runner"):
        return []
    if not isinstance(outcome, dict) or not isinstance(outcome.get("timeouts"), list):
        return ["record raw automated mutation outcome and timeout inventory"]
    raw = executions.get(outcome["raw"]) if text(outcome.get("raw")) else None
    if (not raw or raw[0]["scratch"] is not True or raw[0]["fault_sha256"] is not None
            or raw[0]["timed_out"]):
        return ["raw automated mutation outcome needs its original execution receipt"]
    raw_receipt, raw_log = raw
    name = outcome.get("outcomes_file")
    if not text(name) or name not in raw_receipt["artifacts"]:
        return ["capture the raw mutation outcome file at execution"]
    original = json.loads((raw_log.parent / "runner" / name).read_text())
    runner = outcome.get("format")
    if runner == "cargo-mutants":
        if not original.get("end_time") or not original.get("total_mutants"):
            return ["raw mutation sample did not complete or selected no mutants"]
        rows = [row for row in original["outcomes"] if row["summary"] == "Timeout"]
        directory = Path(name).parent
        timeouts = {row["scenario"]["Mutant"]["name"]:
                    (str(directory / row["diff_path"]), row["scenario"]["Mutant"]["file"])
                    for row in rows}
        if original.get("timeout") != len(rows):
            return ["raw timeout count differs from recorded scenarios"]
    elif runner == "project-runner":
        rows = original["timeouts"]
        timeouts = {row["mutant"]: (row["patch"], None) for row in rows}
    else:
        return ["unknown raw mutation outcome format"]
    if len(timeouts) != len(rows):
        return ["ambiguous mutant identities in raw timeout inventory"]
    errors = []
    seen = set()
    for entry in outcome["timeouts"]:
        if not isinstance(entry, dict) or not text(entry.get("mutant")):
            errors.append("timeout entry needs original mutant identity")
            continue
        mutant = entry["mutant"]
        if mutant in seen:
            errors.append(f"duplicate raw timeout: {mutant}")
        seen.add(mutant)
        replay = executions.get(entry["replay"]) if text(entry.get("replay")) else None
        if not replay:
            errors.append(f"unresolved timeout: {mutant}; run an exact targeted replay")
            continue
        receipt, log = replay
        expected = entry.get("expected_rejection")
        patch, source_file = timeouts.get(mutant, (None, None))
        original_sha = raw_receipt["artifacts"].get(patch)
        if original_sha and source_file is not None:
            original_diff = (raw_log.parent / "runner" / patch).read_bytes()
            original_sha = hashlib.sha256(cargo_mutant_patch(original_diff, source_file)).hexdigest()
        raw_env = {key: value for key, value in raw_receipt["environment"].items()
                   if key != "CARGO_TARGET_DIR"}
        replay_env = {key: value for key, value in receipt["environment"].items()
                      if key != "CARGO_TARGET_DIR"}
        if (replay is raw or receipt["scratch"] is not True or receipt["mutant"] != mutant
                or not checksum(original_sha) or original_sha != receipt["fault_sha256"]
                or not text(entry.get("configuration"))
                or entry["configuration"] != raw[0]["configuration"]
                or entry["configuration"] != receipt["configuration"]
                or raw_env != replay_env
                or receipt["instrumentation_sha256"] != raw[0]["instrumentation_sha256"]
                or receipt["exit"] <= 0 or receipt["timed_out"]
                or not text(expected) or expected not in log.read_text(errors="replace")):
            errors.append(f"unresolved timeout: {mutant}; replay did not prove the intended rejection")
    errors.extend(f"unresolved timeout: {mutant}; missing replay disposition"
                  for mutant in sorted(set(timeouts) - seen))
    return errors


def gate_errors(name, gate, root, directory, candidate, mode, depth):
    if not isinstance(gate, dict) or gate.get("status") not in tuple(STATUSES):
        return ["invalid or missing gate status"]
    status = gate["status"]
    if status in {"PENDING", "PARTIAL", "BLOCKED"}:
        return [f"{status}: {gate.get('reason') or 'record the blocker and next action'}"]
    errors = []
    if status == "NOT_APPLICABLE":
        decision = gate.get("applicability")
        if name in {"normal", "final-verify", "fault-detection", "residual-risk"}:
            errors.append("mandatory gate cannot be NOT_APPLICABLE")
        if not isinstance(decision, dict) or not all(
                text(decision.get(key)) for key in ("reason", "basis")
        ) or decision.get("kind") not in {"OUT_OF_SCOPE", "NO_APPLICABLE_RISK"}:
            errors.append("NOT_APPLICABLE needs kind, reason and contract/scope basis")
        if name == "loom" and depth == "deep":
            assessment = decision.get("mechanisms") if isinstance(decision, dict) else None
            if not isinstance(assessment, dict) or any(
                    not isinstance(assessment.get(key), dict)
                    or not text(assessment[key].get("basis"))
                    or assessment[key].get("disposition") not in
                    ("ABSENT", "OUT_OF_SCOPE", "RUNTIME_ONLY", "MODELABLE", "BLOCKED")
                    for key in LOOM_AUDIT):
                errors.append("Loom waiver needs mechanism-by-mechanism applicability evidence")
            elif any(assessment[key]["disposition"] in ("MODELABLE", "BLOCKED") for key in LOOM_AUDIT):
                errors.append("Loom waiver conflicts with modelable or blocked applicable work")
    if mode == "VERIFY" and name in SPECIALISTS and status == "PASS":
        if gate.get("execution") != "scratch":
            errors.append("VERIFY specialist execution must use disposable scratch")
    if name == "final-verify" and status == "PASS":
        if gate.get("review") not in {"independent", "inline"}:
            errors.append("record independent or inline review")
        if gate.get("review") == "inline" and not text(gate.get("limitation")):
            errors.append("inline review needs the independence limitation")
    inputs = gate.get("inputs")
    fields = {"files": dict, "toolchain": str, "tools": dict, "features": list,
              "flags": list, "target": str, "parameters": dict, "bounds": dict}
    if not isinstance(inputs, dict) or any(
            not isinstance(inputs.get(key), kind) for key, kind in fields.items()):
        return errors + ["missing method inputs (files, toolchain, tools, features, flags, "
                         "target, parameters or bounds)"]
    if not all(text(inputs[key]) for key in ("toolchain", "target")):
        errors.append("record actual toolchain and target")
    if name in SPECIALISTS and (not inputs["files"] or not inputs["tools"]):
        errors.append("record specialist input files and tool versions")
    try:
        expected = fingerprint(inputs, root)
        if expected != digest(inputs):
            errors.append("method inputs changed; recapture and rerun this gate")
        errors.extend(artifact_errors(gate.get("evidence"), directory, expected, candidate, name))
        if status == "PASS" and (name in EXECUTION_GATES or gate.get("execution_backed") is True):
            executions = {}
            for reference in gate.get("evidence") or []:
                if isinstance(reference, dict) and reference.get("kind") == "execution":
                    executions[reference["path"]] = execution_record(
                        directory, reference, inputs,
                        name == "mutation" or mode == "VERIFY" and name in SPECIALISTS)
            if not executions:
                errors.append("missing execution-time provenance; retain historical evidence and rerun")
            elif not any(receipt["exit"] == 0 and not receipt["timed_out"]
                         and receipt["fault_sha256"] is None
                         and (name != "normal" or receipt["instrumentation_sha256"] is None)
                         for receipt, _ in executions.values()):
                errors.append("missing successful unmutated execution")
            if name == "mutation":
                errors.extend(mutation_timeout_errors(gate, executions))
    except (OSError, KeyError, TypeError, ValueError, RuntimeError) as error:
        errors.append(f"cannot fingerprint inputs: {error}")
    return errors


def repair_progress(previous, current):
    old = previous.get("gates", {})
    new = current.get("gates", {})
    closed = {"PASS", "NOT_APPLICABLE"}
    resolved = sorted(name for name, gate in old.items()
                      if name != "final-verify" and gate.get("status") not in closed
                      and new.get(name, {}).get("status") in closed)
    independent = sorted(name for name in new
                         if name != "final-verify"
                         and (name not in old or old[name].get("status") in closed)
                         and name in current.get("required_gates", [])
                         and new[name].get("status") not in closed)
    repeated = sorted(name for name, gate in old.items()
                      if name != "final-verify" and gate.get("status") not in closed
                      and name in new and new[name].get("status") not in closed)
    old_risks = {risk["id"] for risk in previous.get("risks", [])}
    new_risks = sorted(risk["id"] for risk in current.get("risks", [])
                       if risk["id"] not in old_risks)
    candidate_changed = previous.get("candidate") != current.get("candidate")
    semantic_changed = plan_fingerprint(previous) != plan_fingerprint(current)
    return {"resolved": resolved, "new_required": independent, "repeated": repeated,
            "new_risks": new_risks, "candidate_changed": candidate_changed,
            "semantic_changed": semantic_changed, "substantive_progress": bool(resolved),
            "review_identity_changed": candidate_changed or semantic_changed}


def validate(manifest, root, candidate, previous=None, directory=None):
    directory = directory or root
    errors = []
    if not isinstance(manifest, dict):
        return ["manifest must be a JSON object"]
    if manifest.get("schema_version") != 1 or manifest.get("workflow_version") != WORKFLOW_VERSION:
        errors.append("unsupported schema or stale rules version; revalidate against current gates")
    if manifest.get("candidate") != candidate or not checksum(candidate):
        errors.append("candidate fingerprint changed; recapture and revalidate affected gates")
    authorization = manifest.get("authorization")
    mode = authorization.get("mode") if isinstance(authorization, dict) else None
    if mode not in MODES or not text(
            authorization.get("scope")) or not text(manifest.get("target")):
        errors.append("record target, execution mode and authorized scope")
    outcome = manifest.get("outcome")
    if outcome not in tuple(SUCCESS):
        errors.append(f"outcome {outcome!r} is not complete")
    if mode in ("VERIFY", "DISCOVER") and outcome == "INTEGRATED":
        errors.append(f"{mode} cannot declare INTEGRATED")
    budget = manifest.get("budget")
    if not isinstance(budget, dict) or type(budget.get("seconds")) is not int or (
            budget["seconds"] <= 0 or type(budget.get("expired")) is not bool
            or type(budget.get("deadline_unix")) is not int or budget["deadline_unix"] <= 0):
        errors.append("record a positive budget, shared Unix deadline and expiry flag")
    iterations = manifest.get("feedback_iterations")
    if type(iterations) is not int or not 0 <= iterations <= 2:
        errors.append("record feedback_iterations between zero and two")
    elif iterations:
        ledger = manifest.get("repair_history")
        if not isinstance(ledger, list) or len(ledger) != iterations or any(
                not isinstance(entry, dict) or (
                    entry.get("historical") is not True
                    and (type(entry.get("substantive_progress")) is not bool
                         or type(entry.get("review_identity_changed")) is not bool
                         or not all(isinstance(entry.get(key), list) for key in
                                    ("resolved", "new_required", "new_risks", "repeated"))))
                for entry in ledger):
            errors.append("record a progress comparison for each feedback iteration")
    depth = manifest.get("depth")
    if depth not in ("default", "deep"):
        errors.append("invalid depth")

    planned = manifest.get("required_gates")
    gates = manifest.get("gates")
    if not isinstance(planned, list) or not all(text(item) for item in planned) \
            or len(set(planned)) != len(planned) or not isinstance(gates, dict):
        return errors + ["required_gates must contain unique IDs and gates must be an object"]
    required = set(planned)
    mandatory = mandatory_gates(mode, depth)
    errors.extend(f"{name}: missing from required gate plan" for name in sorted(mandatory - required))
    risks = manifest.get("risks")
    if not isinstance(risks, list):
        errors.append("record the high-relevance risk matrix")
        risks = []
    for risk in risks:
        fields = ("id", "contract", "risk", "method", "durable_check", "positive",
                  "negative", "bounds", "limitations")
        if not isinstance(risk, dict) or not all(text(risk.get(key)) for key in fields):
            errors.append("risk row lacks contract, check, positive/negative disposition or bounds")
            continue
        source = risk.get("contract_source")
        if source not in CONTRACT_SOURCES:
            errors.append(f"{risk['id']}: risk needs contract_source "
                          f"({', '.join(CONTRACT_SOURCES)})")
        elif source in CODE_SOURCES and not text(risk.get("inputs_probed")):
            errors.append(f"{risk['id']}: {source} contract needs inputs_probed")
        if source == "implementation-only" and source not in risk["limitations"]:
            errors.append(f"{risk['id']}: name the implementation-only source in limitations")
        name = risk["method"]
        if name not in required or not isinstance(gates.get(name), dict) \
                or gates[name].get("status") != "PASS":
            errors.append(f"{risk['id']}: high-relevance risk needs passing gate {name}")

    probes = manifest.get("tool_probes", {})
    if not isinstance(probes, dict):
        errors.append("tool_probes must be an object")
        probes = {}
    mutation = gates.get("mutation")
    if depth == "deep" and isinstance(mutation, dict) and mutation.get("status") == "PASS":
        errors.extend(f"cargo-mutants: {error}" for error in
                      probe_errors(probes.get("cargo-mutants"), root, "cargo-mutants"))
        if isinstance(probes.get("cargo-mutants"), dict):
            if (probes["cargo-mutants"].get("status") == "AVAILABLE"
                    and mutation.get("strategy") not in ("automated", "project-runner")):
                errors.append("mutation: cargo-mutants is available; run automated sampling, "
                              "retaining targeted negative replays")
    for name, probe in probes.items():
        if name != "cargo-mutants":
            errors.extend(f"{name}: {error}" for error in probe_errors(probe, root, name))
    if depth == "deep" and mode == "HARDEN":
        try:
            errors.extend(preflight_errors(manifest, directory, root))
        except (KeyError, TypeError, ValueError) as error:
            errors.append(f"invalid preflight inputs: {error}")

    if previous is not None:
        if not isinstance(previous, dict):
            return errors + ["previous manifest must be an object"]
        for key in ("target", "authorization", "depth"):
            if key in previous and previous[key] != manifest.get(key):
                errors.append(f"invalid transition: {key} changed")
        old_iterations = previous.get("feedback_iterations", 0)
        if type(iterations) is int and type(old_iterations) is int and iterations < old_iterations:
            errors.append("invalid transition: feedback count decreased")
        old_plan = previous.get("required_gates", [])
        old_gates = previous.get("gates", {})
        if not isinstance(old_plan, list) or not all(text(item) for item in old_plan) \
                or not isinstance(old_gates, dict):
            return errors + ["malformed previous gate plan"]
        for name in sorted(set(old_plan) - required):
            errors.append(f"{name}: previously required gate removed")
        for name, old in old_gates.items():
            new = gates.get(name)
            if isinstance(old, dict) and isinstance(new, dict) and old.get("status") != new.get("status"):
                was_closed = old.get("status") in ("PASS", "NOT_APPLICABLE")
                waived = new.get("status") == "NOT_APPLICABLE"
                if (was_closed or waived) and not text(new.get("reopened")):
                    errors.append(f"{name}: record why the prior decision was reopened")
            if (isinstance(old, dict) and isinstance(new, dict)
                    and old.get("status") == new.get("status") == "PASS"
                    and old.get("inputs") != new.get("inputs")
                    and not text(new.get("reopened"))):
                errors.append(f"{name}: inputs changed; record revalidation before PASS")
        old_probes = previous.get("tool_probes", {})
        if isinstance(old_probes, dict):
            for name in sorted(tool_changes(old_probes, probes)):
                if name == "cargo-mutants" and isinstance(mutation, dict) and not text(mutation.get("reopened")):
                    errors.append("mutation: cargo-mutants became available; record reopened gate")

    for name in sorted(required | mandatory):
        if name not in gates:
            errors.append(f"{name}: missing required gate")
            continue
        errors.extend(f"{name}: {error}" for error in
                      gate_errors(name, gates[name], root, directory, candidate, mode, depth))
    final = gates.get("final-verify")
    if isinstance(final, dict) and final.get("status") == "PASS":
        try:
            verdict_path = (directory / final["evidence"][0]["path"]).resolve(strict=True)
            if not verdict_path.is_relative_to(directory.resolve()):
                raise ValueError("verdict escaped task directory")
            verdict = json.loads(verdict_path.read_text())
            if verdict != {"verdict": "PASS", "candidate": candidate,
                           "plan": plan_fingerprint(manifest), "review": final["review"]}:
                errors.append("final-verify: audit verdict does not pass this candidate and plan")
            required_independence = any(
                isinstance(gate, dict) and gate.get("status") == "NOT_APPLICABLE"
                and (name == "loom" or gate.get("high_relevance") is True)
                for name, gate in gates.items()
            )
            if depth == "deep" and required_independence and final.get("review") != "independent":
                errors.append("final-verify: high-relevance or Loom waiver needs independent review")
            if (final.get("review") != "independent"
                    and (type(iterations) is int and iterations > 0 or previous
                         and (previous.get("candidate") != candidate
                              or previous.get("workflow_version") != WORKFLOW_VERSION
                              or plan_fingerprint(previous) != plan_fingerprint(manifest)))):
                errors.append("final-verify: candidate or semantic change needs a fresh independent audit")
        except (KeyError, IndexError, OSError, TypeError, ValueError, RuntimeError) as error:
            errors.append(f"final-verify: missing or invalid verdict JSON: {error}")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("workspace", "fingerprint", "check"):
        command = commands.add_parser(action)
        command.add_argument("--root", type=Path, required=True)
        if action != "workspace":
            command.add_argument("file", type=Path)
        if action == "check":
            command.add_argument("--previous", type=Path)
    plan = commands.add_parser("plan", help="print the candidate and gate plan fingerprint")
    plan.add_argument("file", type=Path)
    progress = commands.add_parser("progress", help="compare gate progress and audit identity")
    progress.add_argument("previous", type=Path)
    progress.add_argument("file", type=Path)
    execute = commands.add_parser("run", help="execute bounded argv and publish a provenance receipt")
    execute.add_argument("--root", type=Path, required=True)
    execute.add_argument("--state", type=Path, required=True)
    execute.add_argument("spec", type=Path)
    execute.add_argument("output", type=Path)
    preflight = commands.add_parser("preflight", help="print the applicability assessment hash")
    preflight.add_argument("file", type=Path)
    preflight.add_argument("--check", action="store_true", help="check the recorded preflight verdict")
    preflight.add_argument("--root", type=Path, help="checkout root for probe validation with --check")
    budget = commands.add_parser("budget", help="check remaining time on the shared deadline")
    budget.add_argument("file", type=Path)
    budget.add_argument("--reserve", type=int, default=0)
    probe = commands.add_parser("probe", help="run a real version probe within the shared deadline")
    probe.add_argument("--root", type=Path, required=True)
    probe.add_argument("--state", type=Path, required=True)
    probe.add_argument("tool")
    save = commands.add_parser("publish", help="replace the external current state atomically")
    save.add_argument("--root", type=Path, required=True)
    save.add_argument("file", type=Path, help="canonical destination")
    save.add_argument("draft", type=Path)
    save.add_argument("--origin", help="client or terminal name for diagnostic metadata")
    save.add_argument("--expected", help="SHA-256 of existing current state; omit only for first write")
    init = commands.add_parser("init", help="print a manifest with mandatory gates pending")
    init.add_argument("--root", type=Path, required=True)
    init.add_argument("--mode", choices=MODES, required=True)
    init.add_argument("--depth", choices=("default", "deep"), required=True)
    init.add_argument("--target", required=True)
    init.add_argument("--scope", required=True)
    init.add_argument("--seconds", type=int, required=True)
    args = parser.parse_args()
    try:
        if args.action == "run":
            result = run_evidence(args.root, args.state, json.loads(args.spec.read_text()), args.output)
            print(json.dumps(result, indent=2))
            return 0
        if args.action == "progress":
            result = repair_progress(json.loads(args.previous.read_text()),
                                     json.loads(args.file.read_text()))
            print(json.dumps(result, indent=2))
            return 0
        if args.action in ("plan", "preflight"):
            payload = json.loads(args.file.read_text())
            if args.action == "preflight" and args.check:
                if args.root is None:
                    raise ValueError("preflight --check needs --root")
                errors = preflight_errors(payload, args.file.resolve().parent, args.root.resolve())
                if not errors and payload["preflight"]["candidate"] != payload["candidate"]:
                    errors.append("preflight candidate is not the current implementation baseline")
                if errors:
                    print("\n".join(errors), file=sys.stderr)
                    return 1
            calculate = plan_fingerprint if args.action == "plan" else preflight_fingerprint
            print(calculate(payload))
            return 0
        if args.action in ("budget", "probe"):
            state = args.file if args.action == "budget" else args.state
            seconds = remaining(json.loads(state.read_text())["budget"])
            reserve = args.reserve if args.action == "budget" else 0
            if reserve < 0:
                raise ValueError("--reserve must be nonnegative")
            if seconds <= reserve:
                print("Shared deadline or reserve reached; checkpoint incomplete work", file=sys.stderr)
                return 1
            if args.action == "budget":
                print(f"{seconds:.3f} seconds remaining")
                return 0
            record = probe_tool(args.tool, args.root.resolve(), min(seconds, 15))
            print(json.dumps(record, indent=2))
            return 0 if record["status"] == "AVAILABLE" else 1
        root = args.root.resolve()
        if args.action == "publish":
            path = args.file.resolve()
            if path.is_relative_to(root):
                raise ValueError("put current state outside the checkout")
            payload = json.loads(args.draft.read_text())
            if not isinstance(payload, dict) or not isinstance(payload.get("gates"), dict) \
                    or payload.get("workflow_version") != WORKFLOW_VERSION:
                raise ValueError("draft is not a current workflow manifest")
            with path.with_name(path.name + ".lock").open("a") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                if (file_digest(path) if path.exists() else None) != args.expected:
                    raise ValueError("current state changed; reread it before publishing")
                previous = json.loads(path.read_text()) if path.exists() else None
                iterations = payload["feedback_iterations"]
                if type(iterations) is not int or not 0 <= iterations <= 2:
                    raise ValueError("feedback count must be between zero and two")
                if previous:
                    if iterations < previous.get("feedback_iterations", 0):
                        raise ValueError("feedback count decreased")
                    history = previous.get("repair_history", [])
                    if payload.get("repair_history", [])[:len(history)] != history:
                        raise ValueError("preserve prior repair progress records")
                if payload.get("outcome") in tuple(SUCCESS):
                    candidate = workspace(root)["fingerprint"]
                    errors = validate(payload, root, candidate, previous, path.parent)
                    if errors:
                        print("\n".join(f"- {error}" for error in errors), file=sys.stderr)
                        return 1
                if args.origin:
                    metadata = payload.setdefault("report_metadata", {})
                    if not isinstance(metadata, dict):
                        raise ValueError("report_metadata must be an object")
                    metadata["execution_origin"] = args.origin
                publish(path, payload)
        elif args.action == "workspace":
            print(json.dumps(workspace(root), sort_keys=True, indent=2))
        elif args.action == "init":
            if args.seconds <= 0:
                raise ValueError("--seconds must be positive")
            names = sorted(mandatory_gates(args.mode, args.depth))
            manifest = {"schema_version": 1, "workflow_version": WORKFLOW_VERSION,
                        "target": args.target, "authorization": {"mode": args.mode, "scope": args.scope},
                        "depth": args.depth, "budget": {"seconds": args.seconds, "expired": False,
                                                        "deadline_unix": int(time.time()) + args.seconds},
                        "candidate": workspace(root)["fingerprint"], "outcome": "PENDING",
                        "feedback_iterations": 0,
                        "required_gates": names, "risks": [],
                        "gates": {name: {"status": "PENDING"} for name in names}}
            print(json.dumps(manifest, indent=2))
        elif args.action == "fingerprint":
            inputs = resolve_inputs(json.loads(args.file.read_text()), root)
            print(json.dumps({"inputs": inputs, "fingerprint": digest(inputs)}, indent=2))
        else:
            manifest_path = args.file.resolve()
            if manifest_path.is_relative_to(root):
                raise ValueError("put the gate manifest outside the checkout")
            before = workspace(root)["fingerprint"]
            previous = json.loads(args.previous.read_text()) if args.previous else None
            errors = validate(json.loads(manifest_path.read_text()), root, before, previous,
                              manifest_path.parent)
            if workspace(root)["fingerprint"] != before:
                errors.append("workspace changed during completion check; inspect concurrent edits")
            if errors:
                print("\n".join(f"- {error}" for error in errors), file=sys.stderr)
                return 1
            print(f"Completion structure and evidence fingerprints pass: {before}")
    except (OSError, TypeError, KeyError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"rust_gate: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
