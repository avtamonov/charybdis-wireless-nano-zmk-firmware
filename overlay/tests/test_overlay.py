"""Regression tests for the source data and Windows hotkey error handling."""
import ctypes
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import CARD_WIDTH, Hotkeys, key_center, key_rect
from generate import generate
from legends import annotate, displayed, variants
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from patch_dongle_modifiers import reorder


class HotkeyTests(unittest.TestCase):
    def test_reserved_modifier_does_not_disable_plain_f24(self):
        native = MagicMock()
        native.RegisterHotKey.side_effect = lambda hwnd, ident, mods, vk: ident != 0x4C08
        with patch.object(ctypes, "WinDLL", return_value=native), patch.object(ctypes, "get_last_error", return_value=1409):
            hotkeys = Hotkeys(lambda: None)
            self.assertIn(0x4C00, hotkeys.ids)
            self.assertEqual(hotkeys.unavailable_modifiers, [8])
            hotkeys.close()
            self.assertEqual(native.UnregisterHotKey.call_count, 15)

    def test_access_denied_is_not_reported_as_key_conflict(self):
        native = MagicMock()
        native.RegisterHotKey.return_value = False
        with patch.object(ctypes, "WinDLL", return_value=native), patch.object(ctypes, "get_last_error", return_value=5):
            with self.assertRaises(OSError) as caught:
                Hotkeys(lambda: None)
            self.assertEqual(caught.exception.errno, 5)
            self.assertIn("запретила", str(caught.exception))
            self.assertNotIn("занята", str(caught.exception))

    def test_fatal_error_releases_successful_registrations(self):
        native = MagicMock()
        native.RegisterHotKey.side_effect = [True, False]
        with patch.object(ctypes, "WinDLL", return_value=native), patch.object(ctypes, "get_last_error", return_value=5):
            with self.assertRaises(OSError):
                Hotkeys(lambda: None)
            native.UnregisterHotKey.assert_called_once_with(None, 0x4C00)


class DataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(generate().read_text(encoding="utf-8"))

    def test_current_keymap_has_complete_reference(self):
        data = self.data
        self.assertEqual(list(data["layers"]), ["Base", "Symbol", "Number", "Function", "Caret"])
        for keys in data["layers"].values():
            self.assertEqual(len(keys), 35)
        self.assertEqual(data["layers"]["Base"][0]["ru"], "й")
        self.assertEqual(data["layers"]["Base"][33]["hold"], "Number")
        self.assertEqual(data["russian_coverage"]["base_tap_hold_missing"], [])
        self.assertEqual(data["layers"]["Base"][4]["ru"], "е")
        self.assertEqual(data["layers"]["Base"][4]["hold_ru"], "ё")
        self.assertEqual(data["layers"]["Base"][2]["hold_ru"], "")
        self.assertEqual(data["layers"]["Base"][19]["hold_ru"], "э")
        self.assertEqual(data["layers"]["Caret"][16]["tap"], "ЛКМ")
        self.assertEqual(data["layers"]["Symbol"][31]["tap"], "")
        self.assertEqual(data["layers"]["Symbol"][32]["tap"], "▽")
        self.assertEqual(data["layers"]["Function"][27]["tap"], "")
        overlay_combo = next(c for c in data["combos"] if c["positions"] == [0, 4])
        self.assertEqual(overlay_combo["binding"], "&kp F24")
        function_combo = next(c for c in data["combos"] if c["positions"] == [27, 28])
        self.assertEqual(function_combo["mode"], "держать")

    def test_thumb_keys_have_distinct_visible_centers(self):
        centers = [key_center(pos) for pos in self.data["positions"]]
        self.assertEqual(len(set(centers)), 35)
        thumbs = centers[30:]
        for i, (x, y) in enumerate(thumbs):
            self.assertLess(y, 4.3)
            for other_x, other_y in thumbs[i + 1:]:
                self.assertGreater(abs(x - other_x), .95)

    def test_compact_layout_preserves_key_shapes_without_overlap(self):
        rects = [key_rect(pos, 0, 0) for pos in self.data["positions"]]
        for i, rect in enumerate(rects):
            self.assertEqual((rect.width(), rect.height()), (34, 41))
            self.assertGreaterEqual(rect.left(), 0)
            self.assertLessEqual(rect.right(), CARD_WIDTH)
            for other in rects[i + 1:]:
                self.assertFalse(rect.intersects(other))


class ShiftTests(unittest.TestCase):
    def test_russian_letters_and_case(self):
        self.assertEqual(variants("E"), ("e", "E", "у", "У"))
        self.assertEqual(variants("'"), ("'", '"', "э", "Э"))
        self.assertEqual(variants("`"), ("`", "~", "ё", "Ё"))
        self.assertEqual(variants("["), ("[", "{", "х", "Х"))

    def test_symbol_bindings_already_include_shift(self):
        self.assertEqual(variants("!"), ("!", "!", "!", "!"))
        self.assertEqual(variants("@"), ("@", "@", '"', '"'))
        self.assertEqual(variants("3"), ("3", "#", "3", "№"))
        self.assertEqual(variants("/"), ("/", "?", ".", ","))
        self.assertEqual(variants("{"), ("{", "{", "Х", "Х"))

    def test_hold_russian_legend_changes_with_shift(self):
        item = {"tap": ";", "hold": "'"}
        annotate(item)
        self.assertEqual(displayed(item, False), (";", "'·э", "ж"))
        self.assertEqual(displayed(item, True), (":", '"·Э', "Ж"))


class DongleOrderTests(unittest.TestCase):
    SOURCE = ('struct modifier_symbol *modifier_symbols[] = {\n'
              '    &ms_control, &ms_opt, &ms_cmd, &ms_shift\n};\n'
              '#else\nstruct modifier_symbol *modifier_symbols[] = {\n'
              '    &ms_win, &ms_alt, &ms_control, &ms_shift\n};\n#endif\n')

    def test_order_and_mac_array_unchanged(self):
        result = reorder(self.SOURCE)
        self.assertIn('&ms_win,\n    &ms_alt,\n    &ms_shift,\n    &ms_control', result)
        self.assertEqual(result.split('#else')[0], self.SOURCE.split('#else')[0])
        self.assertEqual(reorder(result), result)

    def test_unexpected_upstream_change_is_rejected(self):
        with self.assertRaises(ValueError):
            reorder(self.SOURCE.replace('&ms_win, &ms_alt', '&ms_alt, &ms_win'))


if __name__ == "__main__":
    unittest.main()
