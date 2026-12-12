#!/usr/bin/env python3
"""Local frontend gate checks, execution receipts, and manifest validation."""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

WORKFLOW_VERSION = "1.1"
COMMAND_GATES = {"normal", "typecheck", "lint", "arch", "build", "perf"}
SUCCESS = {"VERIFIED", "INTEGRATED"}
STATUSES = {"PASS", "PARTIAL", "PENDING", "BLOCKED", "NOT_APPLICABLE"}
DEEP_GATES = {"hotspot-audit", "build", "residual-risk"}
SPECIALISTS = {"hotspot-audit", "perf", "arch", "build", "typecheck", "lint"}
MODES = ("HARDEN", "VERIFY", "REMEDIATE", "DISCOVER")
CONTRACT_SOURCES = (
    "specification",
    "repository-guardrail",
    "callers-and-tests",
    "implementation-only",
)
REPORT_FIELDS = {
    "report",
    "report_metadata",
    "notes",
    "updated_at",
    "reopened",
    "next_action",
    "history",
    "historical_evidence",
}
RUN_ENV = (
    "PATH",
    "NODE_ENV",
    "NODE_OPTIONS",
    "COREPACK_HOME",
    "PNPM_HOME",
    "npm_config_user_agent",
    "CI",
    "BROWSER",
)


def digest(obj) -> str:
    data = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def text(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def recorded_env(key: str) -> bool:
    return key in RUN_ENV or bool(re.fullmatch(r"(VITEST|PLAYWRIGHT|VITE)_[A-Z0-9_]+", key))


def mandatory_gates(mode: str, depth: str) -> set[str]:
    base = {"normal", "typecheck", "lint", "final-verify"}
    if depth == "deep" and mode in {"HARDEN", "VERIFY"}:
        return base | DEEP_GATES
    return base


def environment(root: Path) -> str:
    names = ("PATH", "NODE_ENV", "NODE_OPTIONS", "PNPM_HOME")
    return digest({"root": str(root.resolve()), "env": {k: os.environ.get(k) for k in names}})


def workspace_snapshot(root: Path) -> dict:
    root = root.resolve()
    git = ["git", "-C", str(root)]
    head = subprocess.run([*git, "rev-parse", "HEAD"], capture_output=True, text=True)
    if head.returncode != 0:
        raise ValueError(head.stderr.strip() or f"not a git repository: {root}")
    staged = subprocess.run([*git, "diff", "--cached", "--binary"], capture_output=True)
    unstaged = subprocess.run([*git, "diff", "--binary"], capture_output=True)
    untracked = subprocess.run(
        [*git, "ls-files", "--others", "--exclude-standard", "-z"],
        capture_output=True,
    )
    untracked_hashes = {}
    for raw in untracked.stdout.split(b"\0"):
        if not raw:
            continue
        rel = raw.decode("utf-8", errors="replace")
        p = root / rel
        if p.is_file():
            untracked_hashes[rel] = sha256_file(p)
    return {
        "root": str(root),
        "head": head.stdout.strip(),
        "staged_sha256": hashlib.sha256(staged.stdout).hexdigest(),
        "unstaged_sha256": hashlib.sha256(unstaged.stdout).hexdigest(),
        "untracked": untracked_hashes,
    }


def review_inputs(manifest: dict) -> dict:
    payload = {
        key: manifest[key]
        for key in ("workflow_version", "mode", "target", "scope", "authorization", "depth")
    }
    payload["required_gates"] = sorted(manifest["required_gates"])
    payload["tool_probes"] = manifest.get("tool_probes", {})
    payload["capability_audit"] = manifest.get("capability_audit", {})
    payload["risks"] = [
        ({k: v for k, v in r.items() if k not in REPORT_FIELDS} if isinstance(r, dict) else r)
        for r in manifest["risks"]
    ]
    return payload


def command_receipts(manifest: dict, directory: Path) -> dict:
    """Use the same bytes for the plan digest and execution checks."""
    receipts = {}
    for name, gate in (manifest.get("gates") or {}).items():
        if name not in COMMAND_GATES or not isinstance(gate, dict) or gate.get("status") != "PASS":
            continue
        refs = gate.get("evidence") or []
        if not isinstance(refs, list) or not all(text(ref) for ref in refs):
            raise ValueError(f"{name}: expected execution receipt paths")
        paths = (directory / ref for ref in refs)
        receipts[name] = [(path, path.read_bytes() if path.is_file() else None) for path in paths]
    return receipts


def plan_fingerprint(manifest: dict, receipts: dict | None = None) -> str:
    payload = review_inputs(manifest)
    payload["gates"] = {
        name: ({k: v for k, v in gate.items() if k not in REPORT_FIELDS} if isinstance(gate, dict) else gate)
        for name, gate in manifest["gates"].items()
        if name != "final-verify"
    }
    if receipts is None:
        receipts = command_receipts(manifest, Path("."))
    payload["receipt_sha256"] = {
        name: [hashlib.sha256(raw).hexdigest() if raw is not None else None for _, raw in records]
        for name, records in receipts.items()
    }
    return digest(payload)


def preflight_fingerprint(manifest: dict) -> str:
    payload = review_inputs(manifest)
    payload["waivers"] = {
        name: gate.get("applicability")
        for name, gate in manifest["gates"].items()
        if gate.get("status") == "NOT_APPLICABLE"
    }
    payload["allocation"] = manifest.get("allocation")
    return digest(payload)


def fingerprint_files(root: Path, rel_paths: list[str]) -> dict:
    root = root.resolve()
    result = {}
    for rel in sorted(set(rel_paths)):
        p = (root / rel).resolve()
        if not p.is_relative_to(root):
            raise ValueError(f"input escapes root: {rel}")
        if not p.is_file():
            raise ValueError(f"missing input file: {rel}")
        result[rel] = sha256_file(p)
    return result


def probe_tool(name: str, root: Path, timeout: float) -> dict:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", name):
        raise ValueError("tool must be an executable name")
    resolved = shutil.which(name)
    cmd = [resolved or name, "--version"]
    record = {
        "command": cmd,
        "paths": {name: resolved},
        "environment": environment(root),
        "exit": None,
        "version": "",
        "status": "ERROR",
    }
    try:
        proc = subprocess.run(cmd, cwd=root, capture_output=True, text=True, errors="replace", timeout=timeout)
        out = (proc.stdout + proc.stderr).strip()
        record.update(
            exit=proc.returncode,
            version=out if proc.returncode == 0 else "",
            output=out,
            status="AVAILABLE" if proc.returncode == 0 and out else "ERROR",
        )
    except FileNotFoundError as exc:
        record.update(exit=127, output=str(exc), status="UNAVAILABLE")
    except subprocess.TimeoutExpired:
        record["output"] = "version probe timed out"
    return record


def probe_errors(probe: dict, root: Path, name: str) -> list[str]:
    if not isinstance(probe, dict) or not isinstance(probe.get("command"), list) or not (
        probe["command"]
        and all(text(a) for a in probe["command"])
        and isinstance(probe.get("paths"), dict)
        and name in probe["paths"]
        and type(probe.get("exit")) is int
        and text(probe.get("output"))
    ):
        return ["missing executable probe evidence (command, paths, exit, output)"]
    if probe.get("environment") != environment(root):
        return ["tool probe environment changed; re-probe"]
    if probe["paths"][name] != shutil.which(name):
        return ["resolved executable path changed; re-probe"]
    if probe.get("status") == "AVAILABLE" and probe["exit"] == 0 and text(probe.get("version")):
        return []
    if probe.get("status") == "UNAVAILABLE" and not probe["paths"][name] and probe["exit"] == 127:
        return []
    return ["tool probe inconclusive"]


def preflight_errors(manifest: dict, directory: Path, root: Path) -> list[str]:
    probes = manifest.get("tool_probes") or {}
    if not isinstance(probes, dict):
        return ["preflight needs valid tool probe records"]
    errors = []
    for tool, probe in sorted(probes.items()):
        errors.extend(f"probe[{tool}]: {err}" for err in probe_errors(probe, root, tool))
    review = manifest.get("preflight")
    if not isinstance(review, dict) or not text(review.get("path")):
        errors.append("deep preflight requires a saved verdict file")
        return errors
    try:
        path = (directory / review["path"]).resolve(strict=True)
        result = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(result, dict):
            raise ValueError("preflight verdict must be a JSON object")
        if result.get("verdict") != "PASS":
            errors.append(f"preflight verdict is {result.get('verdict')}")
        if result.get("assessment") != preflight_fingerprint(manifest):
            errors.append("preflight does not match the current applicability assessment")
    except (KeyError, OSError, TypeError, ValueError, RuntimeError) as exc:
        errors.append(f"preflight: {exc}")
    return errors


def init_manifest(root: Path, mode: str, depth: str, target: str, scope: str, seconds: int) -> dict:
    if mode not in MODES:
        raise ValueError(f"invalid mode: {mode}")
    if depth not in ("default", "deep"):
        raise ValueError(f"invalid depth: {depth}")
    if seconds <= 0:
        raise ValueError("seconds must be positive")
    now = int(time.time())
    req = sorted(mandatory_gates(mode, depth))
    gates = {
        name: {
            "status": "PENDING",
            "inputs": {"files": {}},
            "evidence": [],
        }
        for name in req
    }
    return {
        "schema_version": 1,
        "workflow_version": WORKFLOW_VERSION,
        "mode": mode,
        "depth": depth,
        "target": target,
        "scope": scope,
        "authorization": f"internal-{mode.lower()}",
        "candidate": workspace_snapshot(root),
        "budget": {
            "allocated_seconds": seconds,
            "started_unix": now,
            "deadline_unix": now + seconds,
        },
        "required_gates": req,
        "gates": gates,
        "risks": [],
        "tool_probes": {},
        "capability_audit": {},
        "feedback_iterations": 0,
        "repair_history": [],
        "outcome": "PENDING",
        "report_metadata": {},
    }


def run_command_gate(root: Path, state_path: Path, run_spec_path: Path, run_dir: Path) -> dict:
    root = root.resolve()
    manifest = json.loads(state_path.read_text(encoding="utf-8"))
    spec = json.loads(run_spec_path.read_text(encoding="utf-8"))
    command = spec.get("command")
    if not isinstance(command, list) or not command or not all(isinstance(x, str) and x for x in command):
        raise ValueError("RUN.json requires non-empty literal command argv list")
    timeout = spec.get("timeout_seconds", 120)
    if not isinstance(timeout, (int, float)) or timeout <= 0:
        raise ValueError("timeout_seconds must be positive")
    cwd_rel = spec.get("cwd", ".")
    cwd = (root / cwd_rel).resolve()
    if not cwd.is_relative_to(root):
        raise ValueError("cwd escapes repository root")
    input_files = spec.get("inputs", [])
    if not isinstance(input_files, list) or not input_files:
        raise ValueError("RUN.json requires non-empty inputs file list")

    before_candidate = workspace_snapshot(root)
    if before_candidate != manifest.get("candidate"):
        raise ValueError("workspace candidate changed before execution")
    before_hashes = fingerprint_files(root, input_files)

    run_dir.mkdir(parents=True, exist_ok=True)
    if any(run_dir.iterdir()):
        raise ValueError("use a new run directory to preserve existing evidence")
    log_path = run_dir / "output.log"
    log_path.touch(exist_ok=False)  # Claim the directory before starting a concurrent run.
    env = dict(os.environ)
    for k, v in (spec.get("env") or {}).items():
        env[str(k)] = str(v)

    started = time.time()
    proc = subprocess.run(command, cwd=cwd, env=env, capture_output=True, text=True, errors="replace", timeout=timeout)
    elapsed = round(time.time() - started, 3)
    log_path.write_text(proc.stdout + ("\n--- STDERR ---\n" + proc.stderr if proc.stderr else ""), encoding="utf-8")

    after_hashes = fingerprint_files(root, input_files)
    if before_hashes != after_hashes:
        raise ValueError("input files mutated during execution")

    ver_cmd = spec.get("version_command")
    tool_version = ""
    if isinstance(ver_cmd, list) and ver_cmd:
        vproc = subprocess.run(ver_cmd, cwd=cwd, capture_output=True, text=True, errors="replace", timeout=15)
        tool_version = (vproc.stdout + vproc.stderr).strip()

    receipt = {
        "kind": "execution",
        "gate": spec.get("gate", "normal"),
        "candidate": before_candidate,
        "command": command,
        "cwd": cwd_rel,
        "tool_version": tool_version,
        "env": {k: env[k] for k in sorted(env) if recorded_env(k) or k in (spec.get("env_keys") or [])},
        "inputs": {"files": before_hashes},
        "exit": proc.returncode,
        "elapsed_seconds": elapsed,
        "log_path": str(log_path.resolve()),
        "log_sha256": sha256_file(log_path),
    }
    receipt_path = run_dir / "execution.json"
    tmp = run_dir / "execution.tmp"
    tmp.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    tmp.replace(receipt_path)
    return {"receipt_path": str(receipt_path.resolve()), "receipt": receipt}


def publish_manifest(root: Path, current_path: Path, draft_path: Path, origin: str, expected: str | None) -> None:
    if current_path.resolve().is_relative_to(root.resolve()):
        raise ValueError("gate manifest must stay outside the project checkout")
    draft = json.loads(draft_path.read_text(encoding="utf-8"))
    draft.setdefault("report_metadata", {})["execution_origin"] = origin
    current_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = current_path.parent / ".manifest.lock"
    with lock_path.open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if current_path.exists():
            actual = sha256_file(current_path)
            if expected and actual != expected:
                raise ValueError(f"manifest SHA mismatch: expected {expected}, actual {actual}")
        elif expected:
            raise ValueError("expected SHA provided but manifest does not exist")
        with tempfile.NamedTemporaryFile("w", dir=current_path.parent, delete=False, encoding="utf-8") as tmp:
            tmp.write(json.dumps(draft, indent=2) + "\n")
            tmp_path = Path(tmp.name)
        tmp_path.replace(current_path)


def check_manifest(root: Path, manifest_path: Path, previous_path: Path | None = None) -> list[str]:
    errors = []
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("schema_version") != 1:
        errors.append("unsupported schema_version")
    if manifest.get("workflow_version") != WORKFLOW_VERSION:
        errors.append(f"refresh workflow_version and reviews in a {WORKFLOW_VERSION} draft")
    directory = manifest_path.resolve().parent
    mode = manifest.get("mode")
    depth = manifest.get("depth")
    if mode not in MODES or depth not in ("default", "deep"):
        errors.append("invalid mode or depth")
        return errors

    live = workspace_snapshot(root)
    if manifest.get("candidate") != live:
        errors.append("workspace candidate drifted from manifest")

    req = set(manifest.get("required_gates") or [])
    expected_mandatory = mandatory_gates(mode, depth)
    missing_mandatory = sorted(expected_mandatory - req)
    if missing_mandatory:
        errors.append(f"missing mandatory gates: {', '.join(missing_mandatory)}")

    gates = manifest.get("gates") or {}
    receipts = command_receipts(manifest, directory)
    for gate_id in sorted(req):
        gate = gates.get(gate_id)
        if not isinstance(gate, dict):
            errors.append(f"missing gate entry: {gate_id}")
            continue
        status = gate.get("status")
        if status not in STATUSES:
            errors.append(f"invalid status for {gate_id}: {status}")
            continue
        if status == "NOT_APPLICABLE":
            if gate_id == "final-verify":
                errors.append("final-verify: required for completion")
                continue
            app = gate.get("applicability") or {}
            if app.get("kind") not in ("OUT_OF_SCOPE", "NO_APPLICABLE_RISK") or not text(app.get("reason")):
                errors.append(f"{gate_id}: NOT_APPLICABLE requires applicability.kind and reason")
            continue
        if status != "PASS":
            errors.append(f"{gate_id}: status is {status}, not PASS")
            continue

        if gate_id == "final-verify":
            ev = gate.get("evidence") or []
            if not ev:
                errors.append("final-verify: missing verdict evidence")
            else:
                vpath = directory / ev[0]
                if not vpath.is_file():
                    errors.append(f"final-verify: missing verdict file {vpath}")
                else:
                    verdict = json.loads(vpath.read_text(encoding="utf-8"))
                    if verdict.get("verdict") != "PASS":
                        errors.append(f"final-verify: verdict is {verdict.get('verdict')}")
                    if verdict.get("candidate") != manifest.get("candidate"):
                        errors.append("final-verify: verdict candidate mismatch")
                    if verdict.get("plan") != plan_fingerprint(manifest, receipts):
                        errors.append("final-verify: verdict plan fingerprint mismatch")
                    if verdict.get("review") not in ("independent", "inline"):
                        errors.append("final-verify: invalid review mode")
                    if verdict.get("review") == "inline" and not text(verdict.get("limitation")):
                        errors.append("final-verify: inline review requires limitation")
        elif gate_id in COMMAND_GATES:
            if not receipts[gate_id]:
                errors.append(f"{gate_id}: missing execution receipt")
            for path, raw in receipts[gate_id]:
                if raw is None:
                    errors.append(f"{gate_id}: missing receipt file {path}")
                    continue
                rec = json.loads(raw)
                if not isinstance(rec, dict) or rec.get("kind") != "execution" or rec.get("gate") != gate_id:
                    errors.append(f"{gate_id}: execution receipt gate mismatch in {path}")
                    continue
                if type(rec.get("exit")) is not int or rec["exit"] != 0:
                    errors.append(f"{gate_id}: execution receipt exit is {rec.get('exit')} in {path}")
                if rec.get("candidate") != manifest.get("candidate"):
                    errors.append(f"{gate_id}: execution receipt candidate mismatch in {path}")
                log = path.parent / rec["log_path"] if text(rec.get("log_path")) else None
                if log is None or not log.is_file() or sha256_file(log) != rec.get("log_sha256"):
                    errors.append(f"{gate_id}: log missing or hash mismatch for {path}")

    for idx, risk in enumerate(manifest.get("risks") or []):
        src = risk.get("contract_source")
        if src not in CONTRACT_SOURCES:
            errors.append(f"risk[{idx}]: invalid contract_source {src}")

    if depth == "deep":
        errors.extend(preflight_errors(manifest, directory, root))

    if manifest.get("outcome") not in SUCCESS:
        errors.append(f"outcome is {manifest.get('outcome')}, expected VERIFIED or INTEGRATED")
    if mode in ("VERIFY", "DISCOVER") and manifest.get("outcome") == "INTEGRATED":
        errors.append(f"{mode} cannot declare INTEGRATED")

    iterations = manifest.get("feedback_iterations", 0)
    if type(iterations) is not int or not 0 <= iterations <= 2:
        errors.append("feedback_iterations must be between zero and two")

    if previous_path is not None:
        prev = json.loads(previous_path.read_text(encoding="utf-8"))
        for field in ("mode", "depth", "target", "scope", "authorization"):
            if prev.get(field) != manifest.get(field):
                errors.append(f"{field} changed since previous checkpoint")
        prior = prev.get("feedback_iterations", 0)
        if type(prior) is not int or type(iterations) is not int or prior > iterations:
            errors.append("feedback_iterations cannot decrease")

    return errors


def compare_progress(before_path: Path, after_path: Path) -> dict:
    before = json.loads(before_path.read_text(encoding="utf-8"))
    after = json.loads(after_path.read_text(encoding="utf-8"))
    bg = {k: v.get("status") for k, v in (before.get("gates") or {}).items()}
    ag = {k: v.get("status") for k, v in (after.get("gates") or {}).items()}
    closed = sorted(k for k in bg if bg[k] != "PASS" and ag.get(k) == "PASS")
    repeated = sorted(k for k in bg if bg[k] != "PASS" and ag.get(k) != "PASS")
    new_gates = sorted(set(ag) - set(bg))
    return {"closed_gates": closed, "repeated_gates": repeated, "new_gates": new_gates}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_ws = sub.add_parser("workspace")
    p_ws.add_argument("--root", type=Path, required=True)

    p_init = sub.add_parser("init")
    p_init.add_argument("--root", type=Path, required=True)
    p_init.add_argument("--mode", required=True)
    p_init.add_argument("--depth", required=True)
    p_init.add_argument("--target", required=True)
    p_init.add_argument("--scope", required=True)
    p_init.add_argument("--seconds", type=int, required=True)

    p_fp = sub.add_parser("fingerprint")
    p_fp.add_argument("--root", type=Path, required=True)
    p_fp.add_argument("inputs", type=Path)

    p_probe = sub.add_parser("probe")
    p_probe.add_argument("--root", type=Path, required=True)
    p_probe.add_argument("--state", type=Path, required=True)
    p_probe.add_argument("--timeout", type=float, default=10.0)
    p_probe.add_argument("tool")

    p_run = sub.add_parser("run")
    p_run.add_argument("--root", type=Path, required=True)
    p_run.add_argument("--state", type=Path, required=True)
    p_run.add_argument("spec", type=Path)
    p_run.add_argument("run_dir", type=Path)

    p_plan = sub.add_parser("plan")
    p_plan.add_argument("manifest", type=Path)

    p_pf = sub.add_parser("preflight")
    p_pf.add_argument("file", type=Path)
    p_pf.add_argument("--check", action="store_true")
    p_pf.add_argument("--root", type=Path)

    p_pub = sub.add_parser("publish")
    p_pub.add_argument("--root", type=Path, required=True)
    p_pub.add_argument("current", type=Path)
    p_pub.add_argument("draft", type=Path)
    p_pub.add_argument("--origin", required=True)
    p_pub.add_argument("--expected")

    p_chk = sub.add_parser("check")
    p_chk.add_argument("--root", type=Path, required=True)
    p_chk.add_argument("--previous", type=Path)
    p_chk.add_argument("manifest", type=Path)

    p_prog = sub.add_parser("progress")
    p_prog.add_argument("before", type=Path)
    p_prog.add_argument("after", type=Path)

    p_bud = sub.add_parser("budget")
    p_bud.add_argument("manifest", type=Path)
    p_bud.add_argument("--reserve", type=int, default=0)

    args = parser.parse_args()
    try:
        if args.cmd == "workspace":
            print(json.dumps(workspace_snapshot(args.root), indent=2))
        elif args.cmd == "init":
            print(json.dumps(init_manifest(args.root, args.mode, args.depth, args.target, args.scope, args.seconds), indent=2))
        elif args.cmd == "fingerprint":
            files = json.loads(args.inputs.read_text(encoding="utf-8"))
            print(json.dumps(fingerprint_files(args.root, files), indent=2))
        elif args.cmd == "probe":
            state = json.loads(args.state.read_text(encoding="utf-8"))
            budget = state.get("budget")
            if not isinstance(budget, dict) or not isinstance(budget.get("deadline_unix"), (int, float)):
                raise ValueError("state budget requires deadline_unix")
            remaining = budget["deadline_unix"] - time.time()
            if remaining <= 0:
                print("Shared deadline reached; checkpoint incomplete work", file=sys.stderr)
                return 1
            record = probe_tool(args.tool, args.root.resolve(), min(remaining, args.timeout))
            print(json.dumps(record, indent=2))
            return 0 if record["status"] == "AVAILABLE" else 1
        elif args.cmd == "run":
            res = run_command_gate(args.root, args.state, args.spec, args.run_dir)
            print(json.dumps(res, indent=2))
        elif args.cmd == "plan":
            manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
            receipts = command_receipts(manifest, args.manifest.resolve().parent)
            print(plan_fingerprint(manifest, receipts))
        elif args.cmd == "preflight":
            payload = json.loads(args.file.read_text(encoding="utf-8"))
            if args.check:
                if args.root is None:
                    raise ValueError("preflight --check needs --root")
                errs = preflight_errors(payload, args.file.resolve().parent, args.root.resolve())
                if errs:
                    for e in errs:
                        print(e, file=sys.stderr)
                    return 1
            print(preflight_fingerprint(payload))
        elif args.cmd == "publish":
            publish_manifest(args.root, args.current, args.draft, args.origin, args.expected)
        elif args.cmd == "check":
            errs = check_manifest(args.root, args.manifest, args.previous)
            if errs:
                for e in errs:
                    print(e, file=sys.stderr)
                return 1
            print("OK")
        elif args.cmd == "progress":
            print(json.dumps(compare_progress(args.before, args.after), indent=2))
        elif args.cmd == "budget":
            m = json.loads(args.manifest.read_text(encoding="utf-8"))
            rem = int(m["budget"]["deadline_unix"] - time.time())
            usable = max(0, rem - args.reserve)
            print(json.dumps({"remaining_seconds": rem, "reserve_seconds": args.reserve, "usable_seconds": usable}))
            return 0 if rem > args.reserve else 1
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
