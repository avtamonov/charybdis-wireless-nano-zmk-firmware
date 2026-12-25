"""Keep the upstream dongle's Windows icons in home-row order: Win Alt Shift Ctrl.

Run after west update. Changes the array of complete modifier descriptors, so
the icon and its active-state mask always move together. The Mac order is kept.
Fail on unexpected upstream changes instead of silently publishing wrong icons.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import re

OLD = ["win", "alt", "control", "shift"]
NEW = ["win", "alt", "shift", "control"]
ARRAY = re.compile(r"(struct modifier_symbol\s*\*modifier_symbols\[\]\s*=\s*\{)(.*?)(\};)", re.DOTALL)


def reorder(source: str) -> str:
    windows = [match for match in ARRAY.finditer(source) if "&ms_win" in match[2]]
    if len(windows) != 1:
        raise ValueError("Expected exactly one Windows modifier_symbols array")
    match = windows[0]
    names = re.findall(r"&ms_(\w+)", match[2])
    if names == NEW:
        return source
    if names != OLD:
        raise ValueError(f"Upstream modifier order changed unexpectedly: {names}")
    newline = "\r\n" if "\r\n" in match[2] else "\n"
    body = newline + "    // Charybdis home-row modifier order" + newline
    body += ",".join(newline + "    &ms_" + name for name in NEW).lstrip("\r\n") + newline
    return source[:match.start()] + match[1] + body + match[3] + source[match.end():]


def patch(module: Path) -> None:
    target = module / "boards/shields/dongle_display/widgets/modifiers.c"
    with target.open(encoding="utf-8", newline="") as stream:
        source = stream.read()
    updated = reorder(source)
    if updated != source:
        with target.open("w", encoding="utf-8", newline="") as stream:
            stream.write(updated)
    print(f"Dongle modifier order: Win Alt Shift Ctrl ({target})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("module", type=Path, help="Path to the west zmk-dongle-display checkout")
    patch(parser.parse_args().module)
