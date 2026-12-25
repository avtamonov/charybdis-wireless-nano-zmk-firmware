# Charybdis Layout Help (Windows)

Transparent, click-through keymap reference. Q + T sends
F24 in the firmware and toggles the overlay. It stays visible after release.
The app does not read or synchronize the active firmware layer.

It shows Base, Symbol, Number, Function and Caret, tap/hold actions, Russian
Base legends and all combos (including the shortcut to Game, without its layer
diagram). Mouse and Game layer diagrams are omitted.

## Set up

From the repository root, with [uv](https://docs.astral.sh/uv/) installed:

```powershell
$env:UV_CACHE_DIR = Join-Path (Get-Location) 'tmp/uv-cache'
uv venv --python 3.13 .venv-overlay
uv pip install --python .venv-overlay/Scripts/python.exe -r overlay/requirements.txt
```

## Run from source

```powershell
./overlay/run.ps1 -Show
```

Without `-Show`, the app starts hidden in the tray. The tray menu can toggle it
before the firmware with F24 is flashed, and also provides Exit. Run only one
instance. Hotkeys include available F24 modifier combinations and ignore key repeat.
Windows-reserved combinations are skipped. All clicks
pass through the window, which never takes keyboard focus. The window centers
on the primary monitor and scales to its available area. The whole reference
uses a 10% narrower arrangement with smaller gaps between keyboard halves and
narrower cards; fonts and keycaps keep their proportions. The global hint
footer is omitted.

`run.ps1` regenerates data directly from `config/keymap/qwerty.keymap`, using
Keymap Drawer's parser, `config/qwerty.json` geometry and the existing legend
configuration. Restart the source app after keymap changes. Generated assets,
the virtual environment and build output are ignored by Git.

`app.py --opacity 190` adjusts background opacity (100–255, default 153).
The default background opacity is about 60%, reduced by 30% from the initial
85% opacity. Cards use the same opacity as the background. Key surfaces are
10 percentage points more opaque (about 70% by default), with fully opaque
labels. Surface alpha is replaced rather than layered, preserving transparency.
Small gold labels mean hold, blue labels are standard Russian host-layout
legends, ▽ means fall through to a lower active layer, empty means no action.
Thumb key labels remain horizontal for readability.

The overlay reads the current Shift modifier from Windows while visible,
without taking focus. Letters and punctuation update on press and release;
symbols that already encode Shift (such as EXCL) stay shifted. Russian legends
also appear on hold actions and Symbol. All 33 Russian letters are accessible
on Base: hold Russian Е / US T for ё, ; for э, O for х and P for ъ. Without Shift they are lower
case. These are standard US and Russian layout legends; custom host layouts,
Caps Lock and application-specific remaps are not interpreted.

## Local Windows build

```powershell
./overlay/build.ps1
./dist/LayoutHelp/LayoutHelp.exe
```

Copy the entire `dist/LayoutHelp` folder, including `_internal`. Python, Qt,
Keymap Drawer and a repository checkout are not required on the target machine.
The app uses the layout embedded at build time. Rebuild after keymap changes.

## Verification

```powershell
./.venv-overlay/Scripts/python.exe -X utf8 overlay/generate.py
./.venv-overlay/Scripts/python.exe -X utf8 -m unittest discover -s overlay/tests
./.venv-overlay/Scripts/python.exe -X utf8 overlay/app.py --smoke-test tmp/overlay-preview.png
```

The smoke check verifies native Windows click-through/no-activation/layered
styles, hotkey registration, real F24 events, repeat suppression and foreground
preservation, saves a preview and exits. It also simulates Shift press/release
and saves a second, shifted preview. Run it from a normal Windows desktop
session, outside Codex's restricted execution sandbox (which denies hotkey registration).
Physical Q + T requires the updated firmware. Verify its behavior manually
while typing and clicking in an ordinary application.

## GitHub Actions

The **Build Windows Layout Help** workflow builds the app on Windows when its
source or the keymap changes, and can also be started manually. It runs the
regression tests and uses the same generator and PyInstaller script as the local
build. Download the **LayoutHelp-windows-x64** artifact from the completed run,
extract the ZIP, and start `LayoutHelp.exe` next to its `_internal` folder.

The layout is generated from that workflow's source revision, without relying
on committed diagram YAML. Real desktop hotkey, Shift and click-through smoke
checks remain local: CI runners do not provide an interactive user desktop.
