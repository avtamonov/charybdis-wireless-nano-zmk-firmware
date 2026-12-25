# Charybdis Wireless Nano ZMK Firmware

Firmware configuration for a wireless Charybdis Nano 3x5 build with a PMW3610
trackball and SuperMini nRF52840 controllers.

The repo builds ZMK firmware for two operating modes:

- Bluetooth/USB split: right half is the central half, left half is the peripheral.
- Dongle split: left and right halves connect to a dedicated dongle.

The default keymap is QWERTY. Additional keymaps live in `config/keymap/`.

## Hardware

- Keyboard: Charybdis Nano 3x5
- Controllers: SuperMini nRF52840
- Sensor: PMW3610 trackball on the right half
- Matrix: 4 rows x 6 scanned columns per half, with a 3x5 physical layout
- Main layout transform: `five_column_transform`

This build uses direct `gpio0`/`gpio1` references for the SuperMini matrix rows
where the Pro Micro/nice!nano aliases do not match the actual board labels.

### SuperMini Matrix Pinout

Rows are the same on both halves:

| Matrix row | SuperMini label | ZMK GPIO |
| ---------- | --------------- | -------- |
| R1 | `031` | `&gpio0 31` |
| R2 | `115` | `&gpio1 15` |
| R3 | `024` | `&gpio0 24` |
| R4 | `022` | `&gpio0 22` |

Left columns:

| Matrix column | SuperMini label | ZMK GPIO |
| ------------- | --------------- | -------- |
| C1 | `002` | `&gpio0 2` |
| C2 | `029` | `&gpio0 29` |
| C3 | `009` | `&gpio0 9` |
| C4 | `100` | `&gpio1 0` |
| C5 | `011` | `&gpio0 11` |
| C6 | not populated | unused |

The left overlay keeps one unused scanned column at index 0 because
`five_column_transform` maps the left main keys to columns `1..5`.

Right columns currently keep the existing Pro Micro aliases because that side is
working with the current wiring and transform.

## Firmware Outputs

GitHub Actions builds the configured firmware artifacts from `build.yaml`.

Main shields:

- `charybdis_left`
- `charybdis_right`
- `charybdis_dongle`
- `settings_reset`

Main keymap:

- `qwerty`

## Flashing

1. Download the firmware artifact from GitHub Actions.
2. Unzip the artifact.
3. Connect the target controller by USB.
4. Double-click reset to mount the UF2 bootloader drive.
5. Copy the matching UF2 file to the drive.
6. Wait for the controller to reboot.
7. Repeat for each required half or dongle.

For Bluetooth split mode, flash:

- `charybdis_left` to the left half
- `charybdis_right` to the right half

The right half is the central half. The computer connects to the right half; the
left half sends key events to it over split BLE.

For dongle split mode, flash:

- `charybdis_dongle` to the USB dongle
- `charybdis_left` to the left half
- `charybdis_right` to the right half

After `settings_reset`, power on the dongle first, then the left half, then the
right half. The dongle display labels split battery slots as `L` and `R` in that
pairing order.

Use `settings_reset` when flashing for the first time, changing between dongle
and Bluetooth modes, clearing BLE profiles, or recovering from split pairing
issues. Routine keymap or matrix changes usually do not require a reset flash.

## Pairing Notes

After `settings_reset`, flash normal firmware to both halves again, then:

1. Power off both halves.
2. Power on the right half.
3. Power on the left half.
4. Pair/connect the host to the right half.

The left half will not type directly into the host when plugged in by USB with
the normal split firmware, because it is built as a peripheral.

## Keymap Overview

The base keymap is in `config/keymap/qwerty.keymap`.

Rendered diagrams:

- Base layer: `keymap-drawer/base/qwerty.svg`
- Full layout: `keymap-drawer/qwerty.svg`
- A4 landscape reference sheet (Base, Symbol, Number, Mouse, Function):
  `output/pdf/qwerty-a4.pdf`. The small blue legends on Base show the standard
  Russian host layout; they are not an extra firmware layer. The lower-right
  block embeds a Keymap Drawer diagram of typing combos, both Caret toggles,
  Double Shift, and Layout Help, excluding the other layer toggles and
  bootloader. The source SVG is
  `keymap-drawer/combos/qwerty.svg`. Pink keys on the layer cards are the
  held positions reported by Keymap Drawer for layer activation.

To regenerate the PDF from the current Keymap Drawer outputs, run:

```sh
python scripts/render_keymap_a4.py --keymap keymap-drawer/qwerty.yaml --layout config/qwerty.json --full-svg keymap-drawer/qwerty.svg --combo-svg keymap-drawer/combos/qwerty.svg --output output/pdf/qwerty-a4.pdf
```

The Draw Keymaps workflow also uploads the current PDF as an artifact; it does
not auto-commit the PDF, avoiding conflicts with edits to the checked-in copy.

Configured layers:

| # | Layer | Purpose |
| - | ----- | ------- |
| 0 | BASE | Main typing layer with home-row mods |
| 1 | MOUSE | Mouse buttons, activated temporarily by trackball movement |
| 2 | SYMBOL | Symbols |
| 3 | NUMBER | Numbers, navigation, and slow pointer mode |
| 4 | FUNCTION | Function keys and trackball scrolling |
| 5 | GAME | Gaming layer |
| 6 | CARET | Trackball-driven text-caret movement |

Bluetooth and USB output controls are on the top-right row of the Function
layer:

- `Y` disconnects the host Bluetooth profiles and selects USB output through
  the dongle.
- `U`, `I`, and `O` select Bluetooth profiles 1, 2, and 3 respectively and
  switch the output to Bluetooth.
- `P` clears the currently selected Bluetooth profile so it can be paired
  again.

Use the `, + .` combo to activate the Function layer before pressing one of
these controls.

On the Base layer, press `F + J` together to send `Win + Space` and switch the
host keyboard layout on Windows.
Press `U + I` together to send two separate Shift taps, for IDE search.

With the standard Russian Windows layout, all 33 Russian letters are available
on Base: tap actions cover 29 letters; hold `O` for `х`, `P` for `ъ`, `T` (Russian `Е`) for
`ё`, and `;` for `э`. These hold actions send the unshifted US key positions
`[`, `]`, grave and apostrophe respectively. With US host layout they type those
punctuation characters. Holding `;` replaces its previous right-hand Win action;
the left-hand Win on `A` is still available. Shift capitalizes the letters.

The dongle's modifier icons are ordered Win, Alt, Shift, Ctrl, matching the left
home row. Both local and GitHub firmware builds apply this order to the upstream
display module after `west update`.

Press `Q + T` together to send `F24`, reserved for toggling the desktop layout
help overlay. The desktop app must handle one toggle per press, ignoring key
repeat; the firmware only sends the key press and release. This replaces the
former ZMK Studio unlock combo. Until the desktop app is installed and running,
the combo only sends `F24` and does not display an overlay.

The Windows overlay and local/GitHub Actions build instructions are in
[`overlay/README.md`](overlay/README.md).

Enter the Caret layer with either existing outer-key combo:

- `Z + B` on the left half
- `N + /` on the right half

While Caret is active, trackball movement sends the corresponding arrow-key
taps instead of moving the mouse pointer. The movement threshold is 64 raw
sensor counts per arrow tap. Press `I + O` to return to the Base layer.

Common ZMK layer bindings:

```dts
&mo 1          // hold to activate layer 1
&tog 1         // toggle layer 1
&to 1          // switch to layer 1
&lt 1 SPACE    // tap Space, hold layer 1
```

Common number bindings:

```dts
&kp N1
&kp N2
&kp N3
```

## Trackball

Trackball configuration is split across:

- `config/charybdis_pmw3610.dtsi`
- `config/charybdis_pointer.dtsi`

The right half owns the PMW3610 sensor. In Bluetooth mode, the right half is also
the split central, so pointer events are sent directly from the central half.

## Editing

Useful files:

- `config/keymap/qwerty.keymap` - main keymap
- `config/keymap/behaviors.dtsi` - local behaviors
- `config/keymap/combos.dtsi` - combos
- `config/keymap/macros.dtsi` - macros
- `config/charybdis_pointer.dtsi` - pointer processing
- `boards/shields/charybdis_bt/` - Bluetooth split shield files
- `boards/shields/charybdis_dongle/` - dongle split shield files

ZMK Studio is enabled for Bluetooth builds on the right half.

## Building

The normal build path is GitHub Actions. Push changes and download the generated
artifacts from the workflow run.

Local container builds are available under `local-build/`:

```sh
cd local-build
docker-compose run --rm builder
```

## Troubleshooting

- If one half stops typing after `settings_reset`, reflash both halves and let
  them pair again.
- If an entire row is dead, verify the row line with a multimeter and compare it
  to the `row-gpios` entries.
- If an entire column is dead, verify the corresponding `C*` line and compare it
  to `col-gpios`.
- On SuperMini controllers, prefer the printed GPIO label such as `031`, `115`,
  or `024` and map it directly to `&gpio0`/`&gpio1` when the Pro Micro alias is
  not correct.

## Credits

- badjeff for the PMW3610 driver
- eigatech
- nickcoutsos for the keymap editor
- caksoylar for keymap-drawer and physical layout tooling
- urob for timeless home-row mod ideas
