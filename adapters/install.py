"""Install the shared Rust and frontend harnesses. Preflight the entire selection before staging changes."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
HOME = Path.home()
ADAPTERS = ROOT / "adapters"
LEGACY = json.loads((ADAPTERS / "opencode/legacy-sha256.json").read_text())
CONFIG = Path(os.getenv("XDG_CONFIG_HOME") or HOME / ".config") / "opencode"
STATE = Path(os.getenv("XDG_STATE_HOME") or HOME / ".local/state") / "rust-engineering"
RUST_SKILLS = sorted({p.split("/")[1] for p in LEGACY if p.startswith("skills/")} |
                     {"rust-" + Path(p).stem for p in LEGACY if p.startswith("commands/")})
FE_COMMANDS = ["discover", "harden", "help", "perf", "remediate", "resume", "verify"]
FE_SKILLS = sorted({"fe-engineering", "fe-performance", "defect-remediation"} | {"fe-" + c for c in FE_COMMANDS})


def selected_skills(harness):
    skills = []
    if harness in ("all", "rust"):
        skills.extend(RUST_SKILLS)
    if harness in ("all", "fe"):
        skills.extend(FE_SKILLS)
    return sorted(set(skills))


def exists(path):
    return os.path.lexists(path)


def inventory(path):
    if path.is_symlink():
        raise ValueError(f"unexpected symlink: {path}")
    if path.is_file():
        return {"": hashlib.sha256(path.read_bytes()).hexdigest()}
    result = {}
    for child in sorted(path.iterdir()):
        for nested, value in inventory(child).items():
            result[str(Path(child.name) / nested)] = value
        if child.is_dir():
            result[child.name + "/"] = "directory"
    return result


def layout(clients, harness="all"):
    skills = selected_skills(harness)
    links = {}
    if harness in ("all", "rust"):
        links[HOME / ".local/bin/rust-help"] = ROOT / "rust-engineering/scripts/rust-help"
    if harness in ("all", "fe"):
        links[HOME / ".local/bin/fe-help"] = ROOT / "fe-engineering/scripts/fe-help"
    if clients & {"codex", "opencode"}:
        links.update({HOME / ".agents/skills" / s: ROOT / s for s in skills})
    if "codex" in clients:
        dest = Path(os.getenv("CODEX_HOME") or HOME / ".codex")
        if harness in ("all", "rust"):
            links[dest / "agents/rust-verifier.toml"] = ADAPTERS / "codex/agents/rust-verifier.toml"
        if harness in ("all", "fe"):
            links[dest / "agents/fe-verifier.toml"] = ADAPTERS / "codex/agents/fe-verifier.toml"
    if "antigravity" in clients:
        dest = HOME / ".gemini/config"
        links.update({dest / "skills" / s: ROOT / s for s in skills})
        if harness in ("all", "rust"):
            links[dest / "plugins/rust-engineering-verifier"] = ADAPTERS / "antigravity/rust-engineering-verifier"
        if harness in ("all", "fe"):
            links[dest / "plugins/fe-engineering-verifier"] = ADAPTERS / "antigravity/fe-engineering-verifier"
    if "opencode" in clients:
        if harness in ("all", "rust"):
            for rel in LEGACY:
                if rel.startswith("skills/"):
                    links[CONFIG / Path(rel).parent] = None  # retire duplicate discovery
                elif rel.startswith("workflows/"):
                    folder = "scripts" if rel.endswith(".py") else "references"
                    links[CONFIG / rel] = ROOT / "rust-engineering" / folder / Path(rel).name
                else:
                    links[CONFIG / rel] = ADAPTERS / "opencode" / rel
        if harness in ("all", "fe"):
            links[CONFIG / "agents/fe-verifier.md"] = ADAPTERS / "opencode/agents/fe-verifier.md"
            for cmd in FE_COMMANDS:
                rel = f"commands/fe/{cmd}.md"
                links[CONFIG / rel] = ADAPTERS / "opencode" / rel
    return links


def audited(path):
    if not path.is_relative_to(CONFIG) or path.is_symlink():
        return False
    rel = str(path.relative_to(CONFIG))
    expected = ({"": LEGACY[rel]} if rel in LEGACY else
                {k[len(rel)+1:]: v for k, v in LEGACY.items() if k.startswith(rel + "/")})
    return bool(expected) and inventory(path) == expected


def matches_link(path, target):
    return path.is_symlink() and path.exists() and path.resolve() == target


def rollback(rows, dry):
    for row in reversed(rows):
        dest = Path(row["destination"])
        target = row["target"]
        backup = row["backup"]
        if backup and not exists(Path(backup)):
            raise ValueError(f"missing backup: {backup}")
        if target and row.get("copy"):
            ok = exists(dest) and inventory(dest) == row["copy"]
        else:
            ok = matches_link(dest, Path(target)) if target else not exists(dest)
        if not ok:
            raise ValueError(f"changed since installation: {dest}")
    for row in reversed(rows):
        dst = Path(row["destination"])
        print("undo", dst)
        if dry:
            continue
        if row["target"]:
            if dst.is_dir() and not dst.is_symlink():
                shutil.rmtree(dst)
            else:
                dst.unlink()
        if row["backup"]:
            Path(row["backup"]).rename(dst)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--client", action="append", choices=["opencode", "codex", "antigravity"])
    parser.add_argument("--harness", choices=["all", "rust", "fe"], default="all")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--migrate-opencode", action="store_true")
    parser.add_argument("--sync-antigravity", action="store_true")
    parser.add_argument("--rollback", type=Path)
    args = parser.parse_args()
    if STATE.resolve().is_relative_to(ROOT):
        raise ValueError("installation state must be outside the skills repository")
    if args.dry_run:
        apply(args)
        return
    parent = STATE / "installation"
    parent.mkdir(parents=True, exist_ok=True)
    with (parent / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        apply(args)


def apply(args):
    if args.rollback:
        receipt = args.rollback.resolve()
        if (receipt.name != "receipt.json" or
                receipt.parent.parent != (STATE / "installation").resolve()):
            raise ValueError("use an active receipt in the installation directory")
        rollback(json.loads(receipt.read_text()), args.dry_run)
        if not args.dry_run:
            receipt.rename(receipt.with_name("rolled-back.json"))
        return
    clients = set(args.client or [])
    if not clients or (args.sync_antigravity and "antigravity" not in clients):
        raise ValueError("select a client for this operation")
    # Only prior installer receipts can identify managed synchronized copies.
    managed = {}
    for receipt in sorted((STATE / "installation").glob("*/receipt.json"),
                          key=lambda p: p.stat().st_mtime_ns):
        for row in json.loads(receipt.read_text()):
            managed[row["destination"]] = row.get("copy")
    if clients & {"codex", "opencode"}:
        other_roots = [Path(os.getenv("CODEX_HOME") or HOME / ".codex") / "skills",
                       HOME / ".claude/skills"]
        # Only a Rust migration retires the legacy private copy of defect-remediation.
        if "opencode" not in clients or args.harness == "fe":
            other_roots.append(CONFIG / "skills")
        for root in other_roots:
            for skill in selected_skills(args.harness):
                if exists(root / skill):
                    raise ValueError(f"duplicate skill registration: {root / skill}")
    plan = []
    for dest, target in layout(clients, args.harness).items():
        copy = args.sync_antigravity and dest.is_relative_to(HOME / ".gemini/config")
        if target and not target.exists():
            raise ValueError(f"missing source: {target}")
        if target and matches_link(dest, target) and not copy:
            continue
        if not target and not exists(dest):
            continue
        previous = managed.get(str(dest))
        owned_copy = bool(previous and dest.exists() and not dest.is_symlink()
                          and inventory(dest) == previous)
        if copy and owned_copy and inventory(target) == previous:
            continue
        if exists(dest) and not (target and matches_link(dest, target) or owned_copy
                                 or args.migrate_opencode and audited(dest)):
            raise ValueError(f"conflict (including unmanaged or broken link): {dest}")
        original = None
        if exists(dest):
            original = os.readlink(dest) if dest.is_symlink() else inventory(dest)
        plan.append((dest, target, copy, original))
    if not plan:
        print("Already installed")
        return
    for dest, target, copy, _ in plan:
        print("sync" if copy else "link" if target else "archive", dest, target or "")
    if args.dry_run:
        return
    parent = STATE / "installation"
    parent.mkdir(parents=True, exist_ok=True)
    batch = Path(tempfile.mkdtemp(prefix="install-", dir=parent))
    receipt = batch / "receipt.json"
    rows = []
    try:
        for i, (dest, target, copy, original) in enumerate(plan):
            dest.parent.mkdir(parents=True, exist_ok=True)
            backup = batch / str(i) if original is not None else None
            if backup:
                dest.rename(backup)
            try:
                if backup:
                    current = os.readlink(backup) if backup.is_symlink() else inventory(backup)
                    if current != original:
                        raise ValueError(f"destination changed during installation: {dest}")
                if exists(dest):
                    raise ValueError(f"destination appeared during installation: {dest}")
                if target and copy:
                    with tempfile.TemporaryDirectory(dir=dest.parent) as staging:
                        staged = Path(staging) / "copy"
                        (shutil.copytree if target.is_dir() else shutil.copy2)(target, staged)
                        staged.rename(dest)
                elif target:
                    dest.symlink_to(target)
            except BaseException:
                if backup and not exists(dest):
                    backup.rename(dest)
                raise
            rows.append(dict(destination=str(dest), target=str(target) if target else None,
                             backup=str(backup) if backup else None,
                             copy=inventory(dest) if copy else None))
            draft = batch / "receipt.tmp"
            draft.write_text(json.dumps(rows, indent=2) + "\n")
            draft.replace(receipt)
    except BaseException:
        rollback(rows, False)
        if receipt.exists():
            receipt.rename(receipt.with_name("rolled-back.json"))
        raise
    print("Rollback receipt:", receipt)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
