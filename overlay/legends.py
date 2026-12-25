"""Printable legends for standard US and Windows Russian layouts.

Shift already encoded by a symbol binding is additive, not a toggle: holding
Shift while sending EXCL still produces !, not 1. No input is remapped here.
"""
from __future__ import annotations

LETTERS = dict(zip("qwertyuiopasdfghjklzxcvbnm", "йцукенгшщзфывапролдячсмить", strict=True))
PUNCTUATION = {
    "`": ("~", "ё", "Ё"), "[": ("{", "х", "Х"), "]": ("}", "ъ", "Ъ"),
    ";": (":", "ж", "Ж"), "'": ('"', "э", "Э"), ",": ("<", "б", "Б"),
    ".": (">", "ю", "Ю"), "/": ("?", ".", ","), "\\": ("|", "\\", "/"),
    "-": ("_", "-", "_"), "=": ("+", "=", "+"),
    "1": ("!", "1", "!"), "2": ("@", "2", '"'), "3": ("#", "3", "№"),
    "4": ("$", "4", ";"), "5": ("%", "5", "%"), "6": ("^", "6", ":"),
    "7": ("&", "7", "?"), "8": ("*", "8", "*"), "9": ("(", "9", "("),
    "0": (")", "0", ")"),
}
SHIFTED = {shifted: shifted_ru for shifted, plain_ru, shifted_ru in PUNCTUATION.values()}
ALPHABET = "абвгдеёжзийклмнопрстуфхцчшщъыьэюя"


def variants(value: str) -> tuple[str, str, str, str]:
    """Return US, US+Shift, RU, RU+Shift for a printable binding legend."""
    if len(value) == 1 and value.lower() in LETTERS:
        letter = value.lower()
        ru = LETTERS[letter]
        return letter, letter.upper(), ru, ru.upper()
    if value in PUNCTUATION:
        shifted, ru, shifted_ru = PUNCTUATION[value]
        return value, shifted, ru, shifted_ru
    if value in SHIFTED:
        ru = SHIFTED[value]
        return value, value, ru, ru
    return value, value, "", ""


def annotate(item: dict) -> None:
    for action in ("tap", "hold"):
        plain, shifted, ru, shifted_ru = variants(item[action])
        item[f"plain_{action}"] = plain
        item[f"shift_{action}"] = shifted
        item["ru" if action == "tap" else "hold_ru"] = ru
        item[f"shift_{action}_ru"] = shifted_ru


def displayed(item: dict, shift: bool) -> tuple[str, str, str]:
    prefix = "shift" if shift else "plain"
    tap = item[f"{prefix}_tap"]
    ru = item["shift_tap_ru"] if shift else item["ru"]
    hold = item[f"{prefix}_hold"]
    hold_ru = item["shift_hold_ru"] if shift else item["hold_ru"]
    if hold_ru and hold_ru != hold:
        hold += "·" + hold_ru
    return tap, hold, ru if ru != tap else ""


def missing_letters(keys: list[dict], include_hold: bool) -> list[str]:
    found = {item[field].lower() for item in keys for field in
             (("ru", "hold_ru") if include_hold else ("ru",)) if len(item[field]) == 1}
    return [letter for letter in ALPHABET if letter not in found]
