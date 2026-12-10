# Yamabiko hardware, rev 0.2 integrated RP2040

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

- Schematic: complete connectivity for all 94 components, by net label. Every
  pin has a stub wire and a label, so the sheet reads as a pin/net table rather
  than a drawn circuit. Redraw to taste.
- PCB: 153 x 50 mm outline, 3 mm corner radius, 2-layer, 1.6 mm. All parts
  placed per layout M, all pad nets assigned. **Routing is partial**: the LED
  ring chain (15 segments, back layer) is routed, GND zones exist on both
  layers (unfilled in the file), everything else is ratsnest. No vias placed.
- Mounting: 4x M2 clearance holes (2.2 mm NPTH) at the corners, for M2 screws
  into heat-set inserts in the printed case. Corner holes sit under the display
  module footprint and near the NEXT key; check case boss placement.

## Controller decision: integrated RP2040, Umiko-style (rev 0.2)

Alfred decided Dec 9, 2026: replace the rev 0.1 Waveshare RP2040-Zero devkit
with the integrated RP2040 design he already proved on Umiko. Rationale:
support circuit, footprints, LCSC parts, and JLC assembly flow are known
quantities; the case gets thinner (no devkit standoff over display pin
tails); USB-C placement is free instead of wherever the module puts it.
Tradeoff: JLC PCBA fixed fees and QFN/WSON assembly, roughly +$30 versus the
devkit route from the earlier costing. The Zero land-pattern and clearance
concerns from rev 0.1 are gone; QFN assembly and footprint-geometry concerns
replace them, listed under weakest points.

Pin budget: 16 GPIO used (5 keys, 3 encoder, 5 display SPI, backlight PWM,
LED data, mic LED) plus GP19 VBUS detect, of 30 GPIO. Spares: GP0, GP1, GP4,
GP16, GP17, GP18, GP20, GP21, GP22, GP23, GP24, GP25, GP29 (nets SPARE_GPx,
pads only). Reserved: QSPI flash pins 51-56, USB D+/D- pins 46/47, crystal
pins 20/21, SWD pins 24/25 broken out to test pads TP1-TP4 (CLK/IO/GND/3V3,
back side bottom edge, Umiko-style).

### Copied from Umiko vs new

Copied from Umiko (part choices and values from its README BOM and netlist,
adapted, not wholesale file copies):

| Circuit | Umiko part/value | Yamabiko |
|---|---|---|
| MCU | RP2040 QFN-56, LCSC C2040 | U1, same |
| Flash | W25Q128JVPIQ WSON-8, C190862 | U2, same, QSPI wiring identical |
| LDO | LP5907SNX-3.3 XDFN-4, C133572 | U3, same (Umiko substituted it for Helios TLV75533) |
| Crystal | 12 MHz 2520 4-pin, C2149204 | Y1, same, 15 pF load caps, 1k series on XTAL_OUT |
| USB-C | HRO TYPE-C-31-M-12, C165948 | J1, same part, top edge |
| USB ESD | USBLC6-2P6 SOT-666, C2827693 | U4, same, 27 ohm series to MCU |
| CC pull-downs | 5.1k x2 | R12, R13 |
| Polyfuse | Bourns MF-FSMF050X-2 500 mA, C210357 | F1 |
| Schottky | PMEG2010BELD SOD-882D, C552820 | D18, power path (see Power) |
| Shield | 600 ohm ferrite bead to GND | FB1 |
| LED level shifter | 74LVC1T45 SOT-563, DIR tied high | U5, ring data 3V3 to 5V |
| VBUS detect | 5.1k/10k divider to GP19 | R18, R19, GP19 |
| Decoupling | 100 nF per IOVDD, 1 uF bulk, DVDD 100 nF x2, VREG_VOUT 1 uF | C15-C27 |
| BOOTSEL | 4x4x1.5 SMD tact, C589221 class | SW6, simplified (below) |
| SWD | Test pads CLK/IO/GND/3V3 | TP1-TP4 |

New or changed for Yamabiko:

- BOOTSEL simplified: Umiko uses a dual-FET circuit so one button does
  reset-plus-boot; its README still describes BOOTSEL-only flashing and no
  reset circuit. Yamabiko uses the plain Pico pattern instead: SW6 pulls
  QSPI_SS_N low through 1k (R16), 10k pull-up on CS (R15, Umiko value), plus
  a separate RESET button SW7 pulling RUN low with 10k pull-up (R17). Both
  buttons on the back at the bottom edge; the case needs pinhole or flexure
  access, since the back faces the desk underside when mounted.
- Single USB port, so the Schottky is reverse protection only, not split
  OR-ing. It drops roughly 0.3 V on the +5V rail; ring and backlight run at
  about 4.7 V, which is fine, but jumper D18 if that ever matters.
- GPIO map is Yamabiko's own (below), keeping rev 0.1 numbers.
- ADC_AVDD tied straight to +3V3 with local 100 nF, as in Umiko (no ferrite
  filter). ADC pins GP26-GP28 are used as digital key/LED pins, GP29 spare.

### Pin map

| GPIO | Net | GPIO | Net |
|---|---|---|---|
| GP2 | LCD_SCL (SPI0 SCK) | GP10 | ENC_A |
| GP3 | LCD_SI (SPI0 TX) | GP11 | ENC_B |
| GP5 | LCD_CS | GP12 | ENC_PUSH |
| GP6 | LCD_A0 | GP13 | KEY_PREV |
| GP7 | LCD_RST | GP14 | KEY_PLAY |
| GP8 | BL_PWM | GP15 | KEY_NEXT |
| GP9 | LED_DATA (via U5 shifter) | GP26 | KEY_MENU |
| GP19 | VBUS_DETECT | GP27 | KEY_MIC |
| GP28 | MIC_LED | | |

Keys and encoder switch to GND, use RP2040 internal pull-ups in firmware.
QMK target: generic RP2040 board definition, not a devkit converter.

Placement: MCU cluster on the **back** under the display (U1 at 38,24; flash
east of it; crystal south; LDO northwest). USB-C J1 on the back at the top
edge, x=63, in the gap between the display pin rows (which end at x=53.5)
and the LED ring, opening flush with the top board edge for cable exit
toward the desk underside. Display pin tails on the back must be trimmed
flush so they clear the MCU cluster; integrated parts are about 1 mm tall,
so case depth is set by the display stack and switches, not the controller.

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
  both to +3V3 from the LP5907. Trivial load.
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
through the 74LVC1T45 level shifter (U5, copied from Umiko) and 330 ohm (R9),
so the first LED sees a real 5V logic level. Power from +5V.

Ring behavior, decided Dec 9, 2026: 16 LEDs kept, dim idle, arc only while
turning. Idle: ring off except one dim segment for mic state (amber live,
red muted, about 5-10% brightness). Turning: volume arc at moderate amber,
about 30%, fades after about 1 second. Speaker mute: short red segment.
Frosted diffuser ring over the LEDs so it reads as a soft arc, not dots.
Firmware brightness cap mandatory for the current budget below.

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

USB-C J1 is the only power input. VBUS goes through polyfuse F1 (500 mA
hold) and Schottky D18 to the +5V rail (about 4.7 V after the diode drop).
LP5907 U3 makes +3V3 from +5V, EN tied to +5V, 10 uF in and out (C28, C29,
Umiko values). 3V3 loads: RP2040, flash, display glass (about 270 uA), level
shifter VCCA. Well inside the LP5907 250 mA rating; Umiko measured about
150 mA peak per half with far more LEDs on the 5V side. Ring and backlight
run from +5V as above. Core 1V1: VREG_VIN from +3V3, VREG_VOUT with 1 uF
(C24), DVDD pins decoupled with 100 nF x2 (C22, C23). No other supply should
feed the +5V rail while USB is connected.

## BOM, candidate parts

| Ref | Part | Notes |
|---|---|---|
| U1 | RP2040 QFN-56 | LCSC C2040. JLC assembled, exposed pad. |
| U2 | W25Q128JVPIQ | LCSC C190862. WSON-8, JLC assembled. |
| U3 | LP5907SNX-3.3 | LCSC C133572. XDFN-4. JLC rotation +90 per Umiko note. |
| U4 | USBLC6-2P6 | LCSC C2827693. SOT-666. |
| U5 | 74LVC1T45 | SOT-563. LED data level shifter. |
| J1 | HRO TYPE-C-31-M-12 | LCSC C165948. Footprint approximate, replace with 0xCB. |
| Y1 | 12 MHz crystal 2520 4-pin | LCSC C2149204. 15 pF load caps C30, C31. |
| F1 | Bourns MF-FSMF050X-2 | LCSC C210357. Polyfuse 500 mA hold, 0603. |
| D18 | PMEG2010BELD | LCSC C552820. SOD-882D, pin1 K. |
| SW6, SW7 | 4x4x1.5 SMD tact | LCSC C589221 class. BOOTSEL, RESET. |
| DS1 | EA DOGM128W-6 + EA LED55x46-A | Glass plus amber backlight. About $27 at DigiKey/Mouser before shipping/tariff, Dec 2026 check. |
| ENC1 | EC11E vertical, push switch, 6 mm D-shaft | Alps EC11E15244B2 class. Detent count to choose. |
| SW1-SW5 | MX switches + Kailh CPG151101S11 sockets x5 | Switch type open, blind-search test decides. |
| D1-D16 | SK6812MINI-E | Reverse-mount addressable RGB. |
| D17 | Red LED 0603 | Mic indicator. |
| Q1 | AO3400A | Backlight MOSFET, SOT-23. |
| C1-C9 | 1 uF 0603 | Display charge pump / LC drive. Voltage rating 16 V or more for VOUT side. |
| C10, C12, C14 | 100 nF 0603 | Decoupling. |
| C11, C13 | 10 uF 0603 | Bulk. |
| C15-C34 | 0402, values in schematic | MCU support decoupling, crystal load, LDO in/out. JLC assembled. |
| R1-R3 | 180 ohm 0603 | Backlight limiting, one per path. Tune on bench. |
| R4, R5 | 100 ohm, 100k 0603 | MOSFET gate series and pull-down. |
| R6, R7 | 10k 0603 | LCD RST, CS pull-ups. |
| R8, R9 | 330 ohm 0603 | Mic LED, LED data series. |
| R10-R19, FB1 | 0402, values in schematic | USB series/CC, crystal, CS/RUN pull-ups, VBUS divider, shield ferrite. |
| TP1-TP4 | Test pads | SWD CLK/IO/GND/3V3. |
| MH1-MH4 | M2 screws + heat-set inserts | Inserts in printed case, not on PCB. |
| Knob | 24 mm, 6 mm D-shaft | Source not yet vetted. |

## Verified vs assumed

Verified from sources below, confidence high:
- DOGM128 pin table, module size, viewing area, supply, backlight forward
  voltage and limiting-resistor table, 9-capacitor requirement.
- RP2040 pin numbers/functions, flash/LDO/ESD/shifter pinouts, and support
  values, cross-checked against the Umiko netlist and README BOM (LCSC codes
  above). Umiko is a working board, so these are proven in his build.
- MX hot-swap socket hole pattern and 2u stabilizer spacing.
- EC11E hole pattern dimensions.

Assumed or approximate, verify before fab, confidence medium or lower:
- CAP3P capacitor connection (CAP1N chosen, sources conflict).
- Backlight current scope in the datasheet table; 180 ohm choice is a
  conservative estimate, bench-tune it.
- New footprint geometry is approximate for: USB-C J1 (replace with the 0xCB
  footprint Umiko uses before fab, this is the weakest footprint in the
  design), WSON-8 flash, X2SON-4 LDO, SOT-666, SOT-563, crystal 2520,
  SOD-882D, tact switch. QFN-56 pad size 0.2 x 0.85 at +/-3.325 should be
  checked against the KiCad stock QFN-56-1EP footprint. Pin numbering
  direction (pin 1 top-left, counter-clockwise) follows the datasheet/Umiko.
- QFN exposed pad via stitching: 3x3 vias, 0.3 mm drill, in the EP. Decide
  tenting/plugging with the fab; JLC assembly of QFN/WSON/XDFN is assumed,
  hand-soldering these is not realistic (Umiko assembly notes agree).
- Crystal and flash layout sensitivity: parts are placed near the MCU but
  unrouted. Keep crystal traces short with guard ground, flash QSPI traces
  short and length-aware, USB D+/D- as a tight pair with the ESD at the
  connector when routing. None of that exists yet, it is all ratsnest.
- BOOTSEL/RESET buttons on the back need case access (pinhole or flexure).
- SK6812MINI-E pad geometry and pin order.
- Display footprint row spacing 43.18 mm from a community footprint, not
  from the datasheet drawing directly. Pitch 2.54 mm is consistent across
  sources. Print the footprint 1:1 and lay the module on it.
- Display pin tails trimmed flush to clear the back-side MCU cluster.
- Stabilizer wire orientation vs menu socket.
- No ERC, no DRC, zones unfilled, most nets unrouted. LED chain segments
  were computed, not checked for clearance against encoder tabs and holes.

## Open questions for Alfred

1. CAP3P: check the datasheet application drawing, or bench-test both.
2. Encoder exact part and detent feel; EC11 default vs PEC16 redraw.
3. Switch family: MX hot-swap assumed. KS-33 would change footprints.
4. BOOTSEL/RESET case access: pinhole, flexure, or move buttons to an edge.
5. USB exit: top edge at x=63 assumed. Under-desk cable routing may prefer an end; moving J1 is a placement change only.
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
- Umiko design (Alfred's working board): local reference, README BOM and
  netlist for RP2040/flash/LDO/crystal/USB/ESD parts and values. LCSC codes
  in the BOM table. Reference design behind Umiko: 0xCB Helios,
  https://github.com/0xCB-dev/0xCB-Helios and footprints
  https://github.com/0xCB-dev/0xCB-libs
- RP2040 datasheet: https://datasheets.raspberrypi.com/rp2040/rp2040-datasheet.pdf
  Hardware design guide (crystal, decoupling, QSPI, USB):
  https://datasheets.raspberrypi.com/rp2040/hardware-design-with-rp2040.pdf
- EC11E footprint dimensions:
  https://wiki.adom.inc/adom/ec11e15244b2/files/README.md
- Kailh MX hot-swap socket pattern:
  https://www.xemstudio.com/objects/kailh-mx-hot-swap-socket-footprint/
  https://deepwiki.com/daprice/keyswitches.pretty/2.2-hot-swap-socket-mount-(mx)
- 2u stabilizer spacing:
  https://deepwiki.com/daprice/keyswitches.pretty/4-other-components
- SK6812MINI-E datasheet reference:
  https://cdn-shop.adafruit.com/product-files/4960/4960_SK6812MINI-E_REV02_EN.pdf
