"""Click-through Windows keymap reference, toggled by F24 (Q + T in ZMK)."""
from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
import json
import math
from pathlib import Path
import sys

from PySide6.QtCore import QAbstractNativeEventFilter, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon, QWidget
from legends import displayed

REFERENCE_WIDTH = 1680
WIDTH, HEIGHT = 1512, 850
CARD_WIDTH = 476
CARD_STEP = CARD_WIDTH + 18
HALF_GAP_REDUCTION = 56
DEFAULT_OPACITY = 153
BG = QColor(16, 22, 33, DEFAULT_OPACITY)
TEXT = QColor("#edf3fc")
MUTED = QColor("#9eacc2")
ACCENT = QColor("#80c9ff")
HOLD = QColor("#f5c27b")
TITLES = {"Base": "BASE · основной", "Symbol": "SYMBOL · символы",
          "Number": "NUMBER · цифры и навигация", "Function": "FUNCTION · горячие клавиши",
          "Caret": "CARET · текстовый курсор"}
NOTES = {"Base": "Большая подпись — нажатие · золотая — удержание · голубая — русский",
         "Symbol": "Вход: удерживать левую большую клавишу Symbol",
         "Number": "Вход: удерживать Space · трекбол: медленный указатель",
         "Function": "Вход: удерживать , + . · трекбол: прокрутка",
         "Caret": "Вход: Z + B или N + / · выход: I + O · трекбол: стрелки"}


def key_center(pos):
    """KLE rotations use a shared pivot: thumb keys have identical raw x/y."""
    x, y = float(pos["x"]) + .5, float(pos["y"]) + .5
    angle = math.radians(float(pos.get("r", 0)))
    if angle:
        px, py = float(pos["rx"]), float(pos["ry"])
        dx, dy = x - px, y - py
        x, y = px + dx * math.cos(angle) - dy * math.sin(angle), py + dx * math.sin(angle) + dy * math.cos(angle)
    return x, y


def key_rect(pos, card_x, card_y):
    cx, cy = key_center(pos)
    half_offset = HALF_GAP_REDUCTION if int(pos["col"]) >= 6 else 0
    return QRectF(card_x + 32 + (cx - .5) * 36.2 - half_offset,
                  card_y + 80 + (cy - .5) * 43, 34, 41)


def asset_path() -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "assets/layout.json"


class Hotkeys(QAbstractNativeEventFilter):
    """Use native hotkeys, including modifier variants; never inspect typed text."""
    def __init__(self, toggle):
        super().__init__()
        self.toggle = toggle
        self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        self.user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
        self.user32.RegisterHotKey.restype = wintypes.BOOL
        self.user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
        self.user32.UnregisterHotKey.restype = wintypes.BOOL
        self.ids = []
        self.unavailable_modifiers = []
        try:
            for modifiers in range(16):
                ident = 0x4C00 + modifiers
                ctypes.set_last_error(0)
                if not self.user32.RegisterHotKey(None, ident, modifiers | 0x4000, 0x87):
                    error = ctypes.get_last_error()
                    # Windows reserves some Win-key combinations. They must not
                    # prevent the unmodified F24 shortcut from working.
                    if modifiers and error == 1409:
                        self.unavailable_modifiers.append(modifiers)
                        continue
                    detail = ("F24 уже занята другим приложением" if error == 1409 else
                              "Windows запретила регистрацию горячей клавиши. "
                              "Запустите приложение из обычного PowerShell, вне ограниченной среды Codex."
                              if error == 5 else ctypes.FormatError(error))
                    raise OSError(error, detail)
                self.ids.append(ident)
        except Exception:
            self.close()
            raise

    def nativeEventFilter(self, event_type, message):
        if event_type in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == 0x0312 and msg.wParam in self.ids:
                self.toggle()
                return True, 0
        return False, 0

    def close(self):
        for ident in self.ids:
            self.user32.UnregisterHotKey(None, ident)
        self.ids.clear()


class Overlay(QWidget):
    def __init__(self, data, opacity=DEFAULT_OPACITY):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
                         | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowTransparentForInput
                         | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.data = data
        self.opacity = opacity
        self.key_opacity = min(255, opacity + 26)
        self.shift_down = False
        self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        self.user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
        self.user32.GetAsyncKeyState.restype = ctypes.c_short
        self.modifier_timer = QTimer(self)
        self.modifier_timer.setInterval(33)
        self.modifier_timer.timeout.connect(self.refresh_modifiers)
        self.modifier_timer.start()
        self.setWindowTitle("Charybdis Layout Help")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def position(self):
        area = QApplication.primaryScreen().availableGeometry()
        scale = min(area.width() * .94 / REFERENCE_WIDTH, area.height() * .92 / HEIGHT, 1.15)
        self.resize(round(WIDTH * scale), round(HEIGHT * scale))
        self.move(area.x() + (area.width() - self.width()) // 2,
                  area.y() + (area.height() - self.height()) // 2)

    def toggle(self):
        if self.isVisible():
            self.hide()
        else:
            self.position()
            self.show()
            self.refresh_modifiers()

    def refresh_modifiers(self):
        if not self.isVisible():
            return
        shift = bool(self.user32.GetAsyncKeyState(0x10) & 0x8000)
        if shift != self.shift_down:
            self.shift_down = shift
            self.update()

    def viewport(self):
        scale = min(self.width() / WIDTH, self.height() / HEIGHT)
        return scale, (self.width() - WIDTH * scale) / 2, (self.height() - HEIGHT * scale) / 2

    @staticmethod
    def text(p, rect, text, size=13, color=TEXT, bold=False, align=Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, pixels=False):
        p.setPen(color)
        font = QFont("Segoe UI", size, QFont.Weight.DemiBold if bold else QFont.Weight.Normal)
        if pixels:
            font.setPixelSize(size)
        p.setFont(font)
        # Fit long behavior labels without clipping their meaning.
        while p.fontMetrics().horizontalAdvance(text) > rect.width() and size > 7:
            size -= 1
            font = p.font()
            if pixels:
                font.setPixelSize(size)
            else:
                font.setPointSize(size)
            p.setFont(font)
        p.drawText(rect, align, text)

    def card(self, p, x, y, title, subtitle):
        rect = QRectF(x, y, CARD_WIDTH, 338)
        p.save()
        # Replace the alpha below each surface instead of stacking translucent
        # fills, which would otherwise make cards and keys almost opaque.
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        p.setPen(QPen(QColor("#3a485c"), 1))
        p.setBrush(QColor(26, 35, 49, self.opacity))
        p.drawRoundedRect(rect, 14, 14)
        p.restore()
        self.text(p, QRectF(x + 18, y + 10, CARD_WIDTH - 36, 30), title, 13, TEXT, True)
        self.text(p, QRectF(x + 18, y + 43, CARD_WIDTH - 36, 24), subtitle, 9, MUTED)

    def layer(self, p, name, x, y):
        self.card(p, x, y, TITLES[name], NOTES[name])
        for pos, item in zip(self.data["positions"], self.data["layers"][name], strict=True):
            tap, hold, ru = displayed(item, self.shift_down)
            # Use physical key centers. Thumb rotations are simplified to keep text horizontal.
            r = key_rect(pos, x, y)
            xx, yy = r.x(), r.y()
            active = bool(item["tap"] or item["hold"])
            p.save()
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
            p.setBrush(QColor(38, 55, 75, self.key_opacity) if active
                       else QColor(28, 38, 52, self.key_opacity))
            p.setPen(QPen(QColor("#526a83") if item["type"] == "held" else QColor("#3a4b60"), 1))
            p.drawRoundedRect(r, 5, 5)
            p.restore()
            self.text(p, QRectF(xx + 2, yy + 1, 30, 11), hold, 9, HOLD,
                      align=Qt.AlignmentFlag.AlignCenter, pixels=True)
            self.text(p, QRectF(xx + 2, yy + 12, 30, 18), tap, 14,
                      MUTED if tap == "▽" else TEXT, True, Qt.AlignmentFlag.AlignCenter, pixels=True)
            self.text(p, QRectF(xx + 2, yy + 29, 30, 11), ru, 10, ACCENT,
                      align=Qt.AlignmentFlag.AlignCenter, pixels=True)
        footer = "▽ — действие нижнего активного слоя · пусто — нет действия"
        if name == "Function":
            footer = "C+A = Ctrl+Alt · USB: выход USB · BT 1–3: профиль · BT clear: очистить"
        elif name == "Base":
            footer = "Все 33 буквы: ё — держать Е/T · э — Ж/; · х — Щ/O · ъ — З/P"
        self.text(p, QRectF(x + 18, y + 302, CARD_WIDTH - 36, 23), footer, 8, MUTED)

    def combos(self, p, x, y):
        self.card(p, x, y, "COMBOS · одновременные нажатия", "Обозначения клавиш — по Base · иначе указано действие удержания")
        combos = self.data["combos"]
        for index, combo in enumerate(combos):
            yy = y + 78 + index * 19
            self.text(p, QRectF(x + 18, yy, 132, 19), combo["keys"], 9, ACCENT, True)
            action = combo["action"]
            if combo["mode"]:
                action += " · " + combo["mode"]
            if combo["layers"]:
                action += " · только " + ", ".join(combo["layers"])
            self.text(p, QRectF(x + 158, yy, CARD_WIDTH - 176, 19), action, 9)
        self.text(p, QRectF(x + 18, y + 309, CARD_WIDTH - 36, 19),
                  "Bootloader: Enter + Space после 2 с без нажатий", 8, HOLD)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        scale, dx, dy = self.viewport()
        p.translate(dx, dy)
        p.scale(scale, scale)
        self.render_scale = (p.transform().m11(), p.transform().m22())
        p.setPen(QPen(QColor("#52657c"), 1))
        bg = QColor(BG)
        bg.setAlpha(self.opacity)
        p.setBrush(bg)
        p.drawRoundedRect(QRectF(1, 1, WIDTH - 2, HEIGHT - 2), 22, 22)
        self.text(p, QRectF(26, 15, 650, 37), "CHARYBDIS / ПОДСКАЗКА", 21, TEXT, True)
        if self.shift_down:
            self.text(p, QRectF(680, 18, 200, 30), "SHIFT НАЖАТ", 12, HOLD, True)
        self.text(p, QRectF(WIDTH - 600, 17, 574, 32), "Q + T  /  F24 — показать или скрыть", 12, ACCENT,
                  align=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        for i, name in enumerate(self.data["layers"]):
            self.layer(p, name, 24 + (i % 3) * CARD_STEP, 76 + (i // 3) * 356)
        self.combos(p, 24 + 2 * CARD_STEP, 432)
        p.end()


def icon():
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)
    p = QPainter(pixmap)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QColor("#24374d"))
    p.setPen(QPen(ACCENT, 3))
    p.drawRoundedRect(QRectF(3, 10, 58, 44), 8, 8)
    for row in range(2):
        for col in range(4):
            p.drawRoundedRect(QRectF(12 + col * 11, 20 + row * 12, 6, 6), 1, 1)
    p.end()
    return QIcon(pixmap)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--show", action="store_true", help="Show overlay immediately")
    parser.add_argument("--opacity", type=int, default=DEFAULT_OPACITY, choices=range(100, 256), metavar="100..255")
    parser.add_argument("--smoke-test", type=Path, help="Save a preview and native-window checks, then exit")
    args = parser.parse_args()
    if sys.platform != "win32":
        parser.error("This application currently supports Windows only")
    app = QApplication(sys.argv[:1])
    app.setApplicationName("Charybdis Layout Help")
    app.setQuitOnLastWindowClosed(False)
    data = json.loads(asset_path().read_text(encoding="utf-8"))
    overlay = Overlay(data, args.opacity)
    try:
        hotkeys = Hotkeys(overlay.toggle)
    except OSError as exc:
        message = f"Не удалось зарегистрировать F24.\n{exc}"
        if args.smoke_test:
            print(message, file=sys.stderr)
        else:
            QMessageBox.critical(None, "Layout Help", message)
        return 1
    app.installNativeEventFilter(hotkeys)
    app.aboutToQuit.connect(hotkeys.close)

    tray = QSystemTrayIcon(icon(), app)
    tray.setToolTip("Charybdis: Q + T / F24 — подсказка")
    menu = QMenu()
    toggle_action = QAction("Показать / скрыть", menu)
    toggle_action.triggered.connect(overlay.toggle)
    menu.addAction(toggle_action)
    menu.addSeparator()
    quit_action = QAction("Выход", menu)
    quit_action.triggered.connect(app.quit)
    menu.addAction(quit_action)
    tray.setContextMenu(menu)
    tray.activated.connect(lambda reason: overlay.toggle() if reason == QSystemTrayIcon.ActivationReason.Trigger else None)
    tray.show()
    if args.show or args.smoke_test:
        overlay.toggle()

    if args.smoke_test:
        def verify():
            try:
                args.smoke_test.parent.mkdir(parents=True, exist_ok=True)
                assert overlay.isVisible()
                # Check real native styles, not just Qt's requested flags.
                get_style = hotkeys.user32.GetWindowLongW
                get_style.argtypes = [wintypes.HWND, ctypes.c_int]
                get_style.restype = wintypes.LONG
                styles = get_style(int(overlay.winId()), -20)
                assert styles & 0x20, "WS_EX_TRANSPARENT missing"
                assert styles & 0x08000000, "WS_EX_NOACTIVATE missing"
                assert styles & 0x00080000, "WS_EX_LAYERED missing"
                hotkeys.user32.WindowFromPoint.argtypes = [wintypes.POINT]
                hotkeys.user32.WindowFromPoint.restype = wintypes.HWND
                center = overlay.geometry().center()
                hit = hotkeys.user32.WindowFromPoint(wintypes.POINT(center.x(), center.y()))
                assert hit != int(overlay.winId()), "Overlay intercepted window hit testing"
                preview = overlay.grab()
                assert preview.save(str(args.smoke_test))
                image = preview.toImage()
                scale, dx, dy = overlay.viewport()
                ratio = preview.devicePixelRatio()
                def alpha_at(x, y):
                    return image.pixelColor(round((dx + x * scale) * ratio), round((dy + y * scale) * ratio)).alpha()
                background_alpha = alpha_at(12, 425)
                card_alpha = alpha_at(34, 154)
                first_key = key_rect(data["positions"][0], 24, 76)
                key_alpha = alpha_at(first_key.x() + 7, first_key.y() + 5)
                assert abs(overlay.render_scale[0] - overlay.render_scale[1]) < 1e-9, "Non-uniform rendering stretched the text"
                assert abs(background_alpha - overlay.opacity) <= 2, "Background alpha changed"
                assert abs(card_alpha - overlay.opacity) <= 2, "Card fills accumulated opacity"
                assert abs(key_alpha - overlay.key_opacity) <= 2, "Key fills accumulated opacity"
                overlay.toggle()
                assert not overlay.isVisible()
                overlay.toggle()
                assert overlay.isVisible()
                report = {"native_styles": hex(styles), "hotkeys_registered": len(hotkeys.ids),
                          "unavailable_modifier_masks": hotkeys.unavailable_modifiers,
                          "screen": QApplication.primaryScreen().name(),
                          "size": [overlay.width(), overlay.height()], "layers": list(data["layers"]),
                          "combo_count": len(data["combos"]), "toggle_test": "passed"}
                report["click_through_test"] = "passed"
                report["surface_alpha"] = {"background": background_alpha, "card": card_alpha, "key": key_alpha}
                report["render_scale"] = list(overlay.render_scale)
                # Exercise the actual Windows hotkey delivery, including repeat.
                u32 = hotkeys.user32
                u32.keybd_event.argtypes = [wintypes.BYTE, wintypes.BYTE, wintypes.DWORD, ctypes.c_size_t]
                u32.GetForegroundWindow.restype = wintypes.HWND
                foreground = u32.GetForegroundWindow()
                overlay.hide()
                shift_injected = False

                def finish():
                    args.smoke_test.with_suffix(".json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
                    print(json.dumps(report, ensure_ascii=True))
                    app.quit()

                def step(number):
                    nonlocal shift_injected
                    try:
                        if number == 1:
                            assert overlay.isVisible(), "Native F24 did not show overlay"
                            u32.keybd_event(0x87, 0, 0, 0)
                        elif number == 2:
                            assert overlay.isVisible(), "F24 repeat toggled overlay"
                            u32.keybd_event(0x87, 0, 2, 0)
                            u32.keybd_event(0x87, 0, 0, 0)
                            u32.keybd_event(0x87, 0, 2, 0)
                        elif number == 3:
                            assert not overlay.isVisible(), "Second F24 did not hide overlay"
                            assert u32.GetForegroundWindow() == foreground, "Foreground window changed"
                            report["native_f24_test"] = "passed"
                            report["repeat_test"] = "passed"
                            report["foreground_preserved"] = True
                            if u32.GetAsyncKeyState(0x10) & 0x8000:
                                report["shift_test"] = "skipped: physical Shift is already held"
                                finish()
                                return
                            overlay.toggle()
                            shift_injected = True
                            u32.keybd_event(0xA0, 0x2A, 0, 0)
                        elif number == 4:
                            assert overlay.shift_down, "Shift press not reflected in overlay"
                            shifted_preview = args.smoke_test.with_stem(args.smoke_test.stem + "-shift")
                            assert overlay.grab().save(str(shifted_preview))
                            u32.keybd_event(0xA0, 0x2A, 2, 0)
                            shift_injected = False
                        else:
                            assert not overlay.shift_down, "Shift release not reflected in overlay"
                            report["shift_test"] = "passed"
                            finish()
                            return
                        QTimer.singleShot(120, lambda: step(number + 1))
                    except Exception:
                        import traceback
                        traceback.print_exc()
                        u32.keybd_event(0x87, 0, 2, 0)
                        if shift_injected:
                            u32.keybd_event(0xA0, 0x2A, 2, 0)
                        app.exit(1)

                u32.keybd_event(0x87, 0, 0, 0)
                QTimer.singleShot(120, lambda: step(1))
            except Exception:
                import traceback
                traceback.print_exc()
                app.exit(1)
                return
        QTimer.singleShot(800, verify)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
