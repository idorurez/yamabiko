# Yamabiko hardware, rev 0.1 generated

Initial schematic, libraries, and PCB for Alfred to open in KiCad and noodle.
Generated programmatically on 2026-12-09 because KiCad is not installed on the
machine that produced these files. **ERC and DRC have not been run.** Run both
on first open, and refill zones (B key in pcbnew) before judging clearances.

![Placement preview](placement-preview.png)

## Files

- `yamabiko.kicad_pro`, `yamabiko.kicad_sch`, `yamabiko.kicad_pcb`: KiCad project.
  File format versions are KiCad 7/8 era (schematic 20231120, PCB 20240108);
  KiCad 10 should open and upgrade them.
- `lib/yamabiko.kicad_sym`: project symbol library.
- `lib/yamabiko.pretty/*.kicad_mod`: project footprint library.
- `sym-lib-table`, `fp-lib-table`: point at the project libraries, self-contained.
- `scripts/generate-yamabiko.py`: regenerates everything above from one design
  data table. Edit the data there, rerun, or just edit in KiCad and abandon the
  generator. Both are fine; the generator is a starting point, not a leash.
- `scripts/validate-yamabiko.py`: s-expression parse plus schematic-label and
  PCB-pad-net cross-check against the design data. Not ERC, not DRC.

## State of the design

- Schematic: complete connectivity for all 49 components, by net label. Every
  pin has a stub wire and a label, so the sheet reads as a pin/net table rather
  than a drawn circuit. Redraw to taste.
- PCB: 153 x 50 mm outline, 3 mm corner radius, 2-layer, 1.6 mm. All parts
  placed per layout M, all pad nets assigned. **Routing is partial**: the LED
  ring chain (15 segments, back layer) is routed, GND zones exist on both
  layers (unfilled in the file), everything else is ratsnest. No vias placed.
- Mounting: 4x M2 clearance holes (2.2 mm NPTH) at the corners, for M2 screws
  into heat-set inserts in the printed case. Corner holes sit under the display
  module footprint and near the NEXT key; check case boss placement.

## Controller decision: Waveshare RP2040-Zero

Pin budget is the crux. Needed GPIO:

| Function | Pins |
|---|---|
| 5 keys, direct (no matrix, no diodes) | 5 |
| Encoder A, B, push | 3 |
| DOGM128 SPI: SI, SCL, CS, A0, RST | 5 |
| Backlight PWM | 1 |
| LED ring data | 1 |
| Mic LED | 1 |
| **Total** | **16** |

- Seeed XIAO RP2040: 11 GPIO. Too few, even dropping the mic LED and tying
  RST/CS cleverly. Rejected on pin count, despite winning the earlier costing.
- Waveshare RP2040-Zero: 20 GPIO on castellated edge pads (GP0-GP15,
  GP26-GP29), USB-C, 23.5 x 18 mm, about $4. Chosen. 4 spare GPIO remain
  (GP0, GP1, GP4, GP29) for future sins.
- SparkFun Pro Micro RP2040: enough pins, but about $11 and a bigger board.
- Integrated RP2040: QFN, crystal, flash, USB-C, LDO. More schematic risk for
  a one-off; revisit only if this becomes a product.

QMK/Vial target. The Zero is a known QMK board type (waveshare_rp2040_zero
converter family); firmware is out of scope here.

Placement: module on the **back** side under the display, USB-C at the top
edge for cable exit toward the desk underside. It overlaps display pin tails
on the back; mount it raised on header pins (about 2.5 mm standoff) and trim
the display pins, or move it. This needs a physical check with real parts.
Underside components on the Zero also argue for the standoff.

### Pin map

| GPIO | Net | GPIO | Net |
|---|---|---|---|
| GP2 | LCD_SCL (SPI0 SCK) | GP10 | ENC_A |
| GP3 | LCD_SI (SPI0 TX) | GP11 | ENC_B |
| GP5 | LCD_CS | GP12 | ENC_PUSH |
| GP6 | LCD_A0 | GP13 | KEY_PREV |
| GP7 | LCD_RST | GP14 | KEY_PLAY |
| GP8 | BL_PWM | GP15 | KEY_NEXT |
| GP9 | LED_DATA | GP26 | KEY_MENU |
| GP28 | MIC_LED | GP27 | KEY_MIC |

Keys and encoder switch to GND, use RP2040 internal pull-ups in firmware.
Spare: GP0, GP1, GP4, GP29 (nets SPARE_GPx, pads only).

## Display: EA DOGM128W-6 + EA LED55x46-A

Pinout verified from the Display Visions datasheet, page 8 pin table:
40 pins, two rows of 20, pitch 2.54 mm, row spacing 43.18 mm (row spacing
cross-checked against an existing KiCad footprint, see Sources). Module
55 x 46 mm, viewing area 51 x 31 mm, stack about 5.8 mm with backlight.

- Pins 1-3: backlight anodes A1+ A2+ A3+. Pins 18-20: cathodes C1- C2- C3-.
- Pins 4-17: NC (pads included, no-connect nets NC_DS1_x).
- Pins 21-25: V0-V4 LC drive. 26: VSS. 27-31: CAP2N CAP2P CAP1P CAP1N CAP3P.
  32: VOUT. 33: VSS. 34: VDD2. 35: VDD. 36: SI. 37: SCL. 38: A0. 39: RST.
  40: CS1B.
- Supply: single 3.0-3.3 V, about 270 uA typical for the glass. VDD and VDD2
  both to +3V3 from the Zero regulator. Trivial load.
- Charge pump: datasheet says single-supply operation requires 9 external
  capacitors. Fitted as 1 uF 0603: CAP1P-CAP1N, CAP2P-CAP2N, CAP3P-CAP1N,
  VOUT-GND, and V0-V4 each to GND. The CAP3P connection is the one I am least
  sure of; sources conflict (CAP1N vs CAP1P). Verify against the application
  example drawing in the datasheet before fab. It is a one-net change.
- Backlight: amber, forward voltage about 1.9 V, three separate LED paths.
  Datasheet limiting resistor per path: 47 ohm at 3.3 V, 103 ohm at 5 V, and
  a 40 mA current figure whose scope (per path or total) is ambiguous in the
  table. Design choice: run from +5V through 180 ohm per path (about 17 mA
  per path, about 51 mA total at full duty), cathodes commoned to an AO3400A
  MOSFET, PWM on GP8 for dimming. Conservative versus the table, PWM gives
  headroom. Verify brightness and current on the bench; resistor value is a
  one-part change. Never connect the backlight without current limiting.
- RST and CS have 10k pull-ups to +3V3 (R6, R7).
- Orientation: footprint rotated 90 degrees so the pin rows run along the top
  and bottom edges of the bar. Confirm viewing direction (6:00 vs 12:00) and
  the ADC/COM init settings in firmware match the physical rotation. The
  datasheet init examples cover both; leftmost column numbering shifts in
  12:00 mode.

## Encoder and knob

EC11E vertical with push switch, Alps style footprint: A/C/B row and push
row 14.5 mm apart, 2.5 mm pitch within rows, frame tabs at x +/-5.5 mm with
1.5 x 2.6 mm slots. Shaft sits about 0.25 mm off the footprint origin; the
footprint is placed so the shaft lands on the knob center (75.4, 25).
24 mm knob on a 6 mm D-shaft, nut and washer through the printed case for
the Pikatea panel-mount feel. Turn is volume, press is speaker mute, common
and push return to GND, frame tabs to GND.

Bourns PEC16 as upgrade: same general 5-pin plus tabs arrangement in some
variants, but body is 16 mm, pin order and spacing differ between PEC16
variants, and the middle pin is not always common. It is **not** a drop-in
for this footprint without checking the exact variant datasheet. If the fat
detent feel matters, pick the exact PEC16 part first, then redraw the
footprint. EC11 is the safe default.

## Switches

MX-style, Kailh CPG151101S11 hot-swap sockets on the back, so switch choice
for blind search can be tested by swapping. Socket pads and NPTH pattern from
the Kailh recommended layout via community footprints (see Sources): socket
holes 3.05 mm at (2.54,-5.08) and (-3.81,-2.54), center hole 4.0 mm, peg
holes 1.7 mm at (+/-5.08, 0), SMD pads 2.55 x 2.5 mm on the back.

Flag: KS-33 low-profile switches do **not** fit MX sockets or this footprint.
If KS-33 wins the blind-search test, the switch footprints and case height
both change. The hot-swap choice assumes MX-height tactile switches are the
likely winner.

Mic key: single switch centered under a 2u cap at the bottom-right corner,
PCB-mount stabilizer holes at x +/-11.9 mm (23.8 mm spacing, standard 2u),
large hole 3.988 mm, small hole 3.048 mm. Stabilizer orientation (which side
the wire sits) should be checked against the chosen stabilizer and the menu
key socket clearance below.

## LED ring and mic LED

16x SK6812MINI-E reverse-mount addressable LEDs on the back, radius 14 mm
around the encoder, light exiting through 2.2 mm holes in the PCB into a
printed diffuser ring. Outer diameter about 32 mm including diffuser. Chain
starts at the top LED and runs clockwise viewed from the front. Data from GP9
through 330 ohm (R9). Power from +5V.

Current math: SK6812 at full white is roughly 12-20 mA per LED depending on
source and brightness cap; 16 LEDs worst case is about 200-320 mA. Firmware
must cap brightness (the spec already says the ring is a peripheral
indicator, not a lamp). At a sane cap, budget about 100 mA. USB 5V total
budget: ring about 100 mA capped, backlight about 51 mA max, RP2040 and
display about 50 mA. Comfortably inside 500 mA, but only with the brightness
cap. 10 uF plus 100 nF bulk/decoupling on +5V near the ring (C12-C14).

Pad geometry for SK6812MINI-E is approximate (PLCC4 3.2 x 2.8 mm, 1.5 mm
pitch, pads 1.0 x 1.2 mm). Pin order used: 1 VDD, 2 DOUT, 3 GND, 4 DIN.
Verify both against the datasheet before fab; reverse-mount parts are easy
to mirror by accident.

Mic LED: separate red 0603 (D17) at the bottom-right corner with 330 ohm
(R8) from GP28, about 4 mA. It sits beside the mic cap, not under it, since
the cap is opaque. Ring color also carries mic state per spec; the discrete
LED is the always-visible corner indicator. Drop it if the ring is enough.

## Power

USB-C on the Zero is the only power input. +5V is the USB rail, +3V3 is the
Zero onboard regulator output. Display and logic on +3V3 (well under any
regulator limit; glass is about 270 uA). Ring and backlight on +5V as above.
No other supply should feed the 5V pad while USB is connected.

## BOM, candidate parts

| Ref | Part | Notes |
|---|---|---|
| U1 | Waveshare RP2040-Zero | Castellated, USB-C. About $4. |
| DS1 | EA DOGM128W-6 + EA LED55x46-A | Glass plus amber backlight. About $27 at DigiKey/Mouser before shipping/tariff, Dec 2026 check. |
| ENC1 | EC11E vertical, push switch, 6 mm D-shaft | Alps EC11E15244B2 class. Detent count to choose. |
| SW1-SW5 | MX switches + Kailh CPG151101S11 sockets x5 | Switch type open, blind-search test decides. |
| D1-D16 | SK6812MINI-E | Reverse-mount addressable RGB. |
| D17 | Red LED 0603 | Mic indicator. |
| Q1 | AO3400A | Backlight MOSFET, SOT-23. |
| C1-C9 | 1 uF 0603 | Display charge pump / LC drive. Voltage rating 16 V or more for VOUT side. |
| C10, C12, C14 | 100 nF 0603 | Decoupling. |
| C11, C13 | 10 uF 0603 | Bulk. |
| R1-R3 | 180 ohm 0603 | Backlight limiting, one per path. Tune on bench. |
| R4, R5 | 100 ohm, 100k 0603 | MOSFET gate series and pull-down. |
| R6, R7 | 10k 0603 | LCD RST, CS pull-ups. |
| R8, R9 | 330 ohm 0603 | Mic LED, LED data series. |
| MH1-MH4 | M2 screws + heat-set inserts | Inserts in printed case, not on PCB. |
| Knob | 24 mm, 6 mm D-shaft | Source not yet vetted. |

## Verified vs assumed

Verified from sources below, confidence high:
- DOGM128 pin table, module size, viewing area, supply, backlight forward
  voltage and limiting-resistor table, 9-capacitor requirement.
- RP2040-Zero edge GPIO count and pin order, board size.
- MX hot-swap socket hole pattern and 2u stabilizer spacing.
- EC11E hole pattern dimensions.

Assumed or approximate, verify before fab, confidence medium or lower:
- CAP3P capacitor connection (CAP1N chosen, sources conflict).
- Backlight current scope in the datasheet table; 180 ohm choice is a
  conservative estimate, bench-tune it.
- RP2040-Zero land pattern: 2.54 mm pitch, 15.24 mm row spacing, pad sizes
  derived, bottom-row pad positions inferred. One community footprint for
  this module is explicitly flagged wrong by its author. Measure the real
  module or check the Waveshare dimension drawing.
- SK6812MINI-E pad geometry and pin order.
- Display footprint row spacing 43.18 mm from a community footprint, not
  from the datasheet drawing directly. Pitch 2.54 mm is consistent across
  sources. Print the footprint 1:1 and lay the module on it.
- Controller placement clearance over display pin tails.
- Stabilizer wire orientation vs menu socket.
- No ERC, no DRC, zones unfilled, most nets unrouted. LED chain segments
  were computed, not checked for clearance against encoder tabs and holes.

## Open questions for Alfred

1. CAP3P: check the datasheet application drawing, or bench-test both.
2. Encoder exact part and detent feel; EC11 default vs PEC16 redraw.
3. Switch family: MX hot-swap assumed. KS-33 would change footprints.
4. Controller mount: header-raised Zero over display pins, or move it.
5. USB exit: top edge assumed. Under-desk cable routing may prefer an end.
6. Ring diffuser design and light-hole size; 2.2 mm is a guess.
7. Mic LED keep or drop.
8. Case bosses vs corner mounting holes under display and NEXT key.

## Sources

- DOGM128 datasheet (Display Visions, EA DOGM128-6):
  https://www.marutsu.co.jp/contents/shop/marutsu/ds/dogm128e.pdf
  and https://www.mouser.ch/datasheet/3/711/1/dogm128e.pdf
- Existing DOGM128 KiCad footprint, row spacing cross-check:
  https://repos.borg.ch/projects/kicad6/trunk/footprints/Display.pretty/EA_DOGM128-6.kicad_mod
- ST7565 capacitor connections, module datasheets:
  https://www.tme.eu/Document/23a3c56fd42504fc00a5f16bc8545bc7/RX12864A1-BIW.pdf
  https://www.datamate-j.com/wp-content/uploads/2013/06/GFG128064L-YPAESPEC.pdf
- RP2040-Zero pinout and GPIO count:
  https://mokxi.com/docs/boards/rp2040-zero
  https://qualityrcparts.com/tag/rp2040/
- RP2040-Zero land pattern caution:
  https://github.com/CountParadox/RP2040-Zero-Kicad
- EC11E footprint dimensions:
  https://wiki.adom.inc/adom/ec11e15244b2/files/README.md
- Kailh MX hot-swap socket pattern:
  https://www.xemstudio.com/objects/kailh-mx-hot-swap-socket-footprint/
  https://deepwiki.com/daprice/keyswitches.pretty/2.2-hot-swap-socket-mount-(mx)
- 2u stabilizer spacing:
  https://deepwiki.com/daprice/keyswitches.pretty/4-other-components
- SK6812MINI-E datasheet reference:
  https://cdn-shop.adafruit.com/product-files/4960/4960_SK6812MINI-E_REV02_EN.pdf
