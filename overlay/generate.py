"""Build the overlay data from the actual ZMK keymap, never checked-in diagrams."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys

import yaml

ROOT = Path(__file__).resolve().parents[1]
from legends import annotate, missing_letters

LAYERS = ("Base", "Symbol", "Number", "Function", "Caret")
ALIASES = {
    "LGUI": "LWin", "RGUI": "RWin", "LCTRL": "LCtrl", "RCTRL": "RCtrl",
    "LSHFT": "LShift", "RSHFT": "RShift", "LSHIFT": "LShift",
    "RSHIFT": "RShift", "LALT": "LAlt", "RALT": "RAlt",
    "ENTER": "Enter", "SPACE": "Space", "BSPC": "Bksp", "BACK SPACE": "Bksp",
    "ESCAPE": "Esc", "TAB": "Tab", "DEL": "Del", "HOME": "Home", "END": "End",
    "PG UP": "PgUp", "PG DN": "PgDn", "PG_UP": "PgUp", "PG_DN": "PgDn",
    "UP": "↑", "DOWN": "↓", "LEFT": "←", "RIGHT": "→",
    "&mkp MB1": "ЛКМ", "&mkp MB2": "ПКМ", "&mkp MB3": "СКМ",
    "&usb_dongle": "USB", "&bt_profile_1": "BT 1", "&bt_profile_2": "BT 2",
    "&bt_profile_3": "BT 3", "&bt BT_CLR": "BT clear", "BT CLR": "BT clear",
    "Ctl+Alt+ DEL": "C+A+Del", "Ctl+ BACK SPACE": "Ctrl+Bksp",
    "Gui+ SPACE": "Win+Space", "Layout Help": "Подсказка", "BOOT LDR": "Bootloader",
    "Double Shift": "Shift × 2",
}


def label(value: object) -> str:
    text = str(value or "")
    return ALIASES.get(text, text.replace("Ctl+ ", "Ctrl+").replace("Gui+ ", "Win+").replace("Sft+ ", "Shift+"))


def key(value: object) -> dict:
    raw = value if isinstance(value, dict) else {"t": value}
    kind = raw.get("type", "")
    transparent = kind == "trans"
    return {"tap": "▽" if transparent else label(raw.get("t")),
            "hold": label(raw.get("h")), "type": kind, "ru": ""}


def generate() -> Path:
    assets = ROOT / "overlay/assets"
    assets.mkdir(parents=True, exist_ok=True)
    parsed_file = assets / "parsed.yaml"
    env = dict(os.environ, PYTHONUTF8="1")
    subprocess.run([sys.executable, "-X", "utf8", "-m", "keymap_drawer", "-c",
                    str(ROOT / "keymap-drawer/config.yaml"), "parse", "-z",
                    str(ROOT / "config/keymap/qwerty.keymap"), "-o", str(parsed_file)],
                   check=True, env=env, cwd=ROOT)
    parsed = yaml.safe_load(parsed_file.read_text(encoding="utf-8"))
    geometry = json.loads((ROOT / "config/qwerty.json").read_text(encoding="utf-8"))
    positions = geometry["layouts"]["default_transform"]["layout"]
    count = len(positions)
    layers = {name: [key(item) for item in parsed["layers"][name]] for name in LAYERS}
    if any(len(keys) != count for keys in layers.values()):
        raise ValueError("Layer length does not match the physical layout")
    source = (ROOT / "config/keymap/qwerty.keymap").read_text(encoding="utf-8")
    # Drawer uses identical held-only markers for blocked and transparent
    # activators. Restore these two semantics from the original bindings.
    raw_layers = dict(re.findall(r'display-name\s*=\s*"([^"]+)";\s*bindings\s*=\s*<([^>]+)>', source))
    for name, keys in layers.items():
        bindings = [part.strip() for part in re.split(r"(?=&)", raw_layers[name]) if part.strip()]
        if len(bindings) != count:
            raise ValueError(f"Cannot recover original bindings for {name}")
        for item, binding in zip(keys, bindings, strict=True):
            if binding in {"&none", "&trans"}:
                item["tap"] = "▽" if binding == "&trans" else ""
            annotate(item)
    metadata = {}
    for body in re.findall(r"\bcombo_\w+\s*\{([^}]+)\}", source):
        p = re.search(r"key-positions\s*=\s*<([^>]+)>", body)
        b = re.search(r"bindings\s*=\s*<([^>]+)>", body)
        if p and b:
            metadata[tuple(map(int, p[1].split()))] = b[1].strip()
    combos = []
    for combo in parsed["combos"]:
        indexes = combo["p"]
        if any(index < 0 or index >= count for index in indexes):
            raise ValueError(f"Invalid combo positions: {indexes}")
        binding = metadata.get(tuple(indexes), "")
        action = key(combo["k"])
        mode = "держать" if binding.startswith("&mo ") else "перейти" if binding.startswith("&to ") else ""
        combos.append({"positions": indexes,
                       "keys": " + ".join(layers["Base"][i]["tap"] for i in indexes),
                       "action": action["tap"], "mode": mode,
                       "layers": combo.get("l", []), "binding": binding})
    data = {"layers": layers, "positions": positions, "combos": combos,
            "source": "config/keymap/qwerty.keymap", "schema": 2,
            "russian_coverage": {"base_tap_missing": missing_letters(layers["Base"], False),
                                 "base_tap_hold_missing": missing_letters(layers["Base"], True)}}
    output = assets / "layout.json"
    output.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Generated {output}: {count} keys, {len(layers)} layers, {len(combos)} combos")
    return output


if __name__ == "__main__":
    generate()
