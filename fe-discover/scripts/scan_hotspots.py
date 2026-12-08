#!/usr/bin/env python3
"""Read-only frontend hotspot scanner for subscriptions, timers, cloning, and storage writes."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

CATEGORIES = {
    "listeners_and_observers": (
        r"\b(addEventListener|removeEventListener|onFocusChanged|onResized|"
        r"onCloseRequested|ResizeObserver|IntersectionObserver|MutationObserver|"
        r"useVisibility)\b|\blisten\("
    ),
    "timers_and_polling": (
        r"\b(setInterval|setTimeout|refreshInterval|refetchInterval|"
        r"requestAnimationFrame)\b"
    ),
    "streams_and_stores": (
        r"\b(WebSocket|EventSource|useSyncExternalStore|createContext|useSWR|"
        r"useQuery|use\w*Subscription|refetchOnWindowFocus)\b"
    ),
    "cloning_sorts_and_storage": (
        r"(structuredClone\(|JSON\.parse\(\s*JSON\.stringify\(|cloneDeep\(|"
        r"localStorage\.setItem\(|\.sort\()"
    ),
}

GLOBS = ["*.ts", "*.tsx", "*.js", "*.jsx", "*.mts", "*.cts", "*.vue", "*.svelte"]
SKIP_DIRS = {"node_modules", ".git", "dist", "build", "target", ".next", ".turbo", "coverage"}


def scan_with_rg(target: Path, pattern: str, max_matches: int) -> list[dict]:
    cmd = ["rg", "--no-heading", "--line-number", "--color=never", "-e", pattern]
    for g in GLOBS:
        cmd.extend(["-g", g])
    for d in SKIP_DIRS:
        cmd.extend(["-g", f"!{d}/**"])
    cmd.append(str(target))
    proc = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    if proc.returncode not in (0, 1):
        raise RuntimeError(proc.stderr.strip() or f"rg failed with {proc.returncode}")
    matches = []
    for line in proc.stdout.splitlines():
        parts = line.split(":", 2)
        if len(parts) == 3:
            file_path, lineno, text = parts
            matches.append({
                "file": str(Path(file_path)),
                "line": int(lineno),
                "preview": text.strip()[:160],
            })
            if len(matches) >= max_matches:
                break
    return matches


def scan_with_python(target: Path, pattern: str, max_matches: int) -> list[dict]:
    regex = re.compile(pattern)
    exts = {g[1:] for g in GLOBS}
    matches = []
    files = [target] if target.is_file() else sorted(target.rglob("*"))
    for path in files:
        if not path.is_file() or path.suffix not in exts:
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        try:
            content = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for idx, line in enumerate(content.splitlines(), 1):
            if regex.search(line):
                matches.append({
                    "file": str(path),
                    "line": idx,
                    "preview": line.strip()[:160],
                })
                if len(matches) >= max_matches:
                    return matches
    return matches


def scan(target: Path, max_per_category: int) -> dict:
    use_rg = shutil.which("rg") is not None
    results = {}
    for name, pattern in CATEGORIES.items():
        hits = (
            scan_with_rg(target, pattern, max_per_category)
            if use_rg
            else scan_with_python(target, pattern, max_per_category)
        )
        by_file: dict[str, int] = {}
        for h in hits:
            by_file[h["file"]] = by_file.get(h["file"], 0) + 1
        top_files = sorted(by_file.items(), key=lambda kv: (-kv[1], kv[0]))[:15]
        results[name] = {
            "count": len(hits),
            "truncated": len(hits) >= max_per_category,
            "top_files": [{"file": f, "hits": c} for f, c in top_files],
            "samples": hits[:40],
        }
    return {
        "target": str(target.resolve()),
        "scanner": "rg" if use_rg else "python",
        "categories": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", help="Frontend directory or file to scan")
    parser.add_argument("--max-per-category", type=int, default=200)
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args()

    target = Path(args.target)
    if not target.exists():
        print(f"error: target does not exist: {target}", file=sys.stderr)
        return 2

    report = scan(target, args.max_per_category)
    if args.json:
        print(json.dumps(report, indent=2))
        return 0

    print(f"# Frontend Hotspot Scan: {report['target']} (via {report['scanner']})")
    for cat, data in report["categories"].items():
        suffix = "+" if data["truncated"] else ""
        print(f"\n## {cat} ({data['count']}{suffix} hits)")
        for item in data["top_files"]:
            print(f"- {item['file']} ({item['hits']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
