"""Locate an existing frontend checkpoint without relocating its evidence or changing state."""
from __future__ import annotations

import argparse
import os
from pathlib import Path


def resolve_checkpoint(value: str) -> Path:
    requested = Path(value).expanduser()
    if requested.is_file():
        return requested.resolve()
    if requested.is_absolute() or ".." in requested.parts:
        raise ValueError(f"checkpoint does not exist: {value}")
    state = Path(os.getenv("XDG_STATE_HOME") or Path.home() / ".local/state")
    matches = {
        p.resolve()
        for root in (state / "fe-engineering", state / "opencode/fe")
        for p in [root / requested]
        if p.is_file()
    }
    if len(matches) != 1:
        raise ValueError(f"expected one checkpoint for {value}, found {len(matches)}; supply its absolute path")
    return matches.pop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoint")
    args = parser.parse_args()
    try:
        print(resolve_checkpoint(args.checkpoint))
    except (ValueError, OSError) as exc:
        parser.exit(1, f"{exc}\n")
