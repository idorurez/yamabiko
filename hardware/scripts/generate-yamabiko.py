#!/usr/bin/env python3
"""Generate Yamabiko KiCad project files programmatically.

No KiCad install is required. Output: schematic, PCB (placed, nets assigned,
LED ring chain routed, other nets left as ratsnest), project-local symbol and
footprint libraries. Run from anywhere: python3 generate-yamabiko.py
Files land in the hardware/ directory that contains scripts/.
"""
from __future__ import annotations
import json, math, pathlib, uuid

HW = pathlib.Path(__file__).resolve().parent.parent
LIB = HW / "lib"
PRETTY = LIB / "yamabiko.pretty"

def U() -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "yamabiko-" + str(U.counter.__next__())))
U.counter = iter(range(100000))

def fnum(v: float) -> str:
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return s if s not in ("-0", "") else "0"

# ---------------------------------------------------------------- design data
# RP2040-Zero edge pads, physical order: 1-9 left top-to-bottom (USB at top),
# 10-14 bottom left-to-right, 15-23 right bottom-to-top.
ZERO_PINS = [
    ("1", "5V"), ("2", "GND"), ("3", "3V3"), ("4", "GP29"), ("5", "GP28"),
    ("6", "GP27"), ("7", "GP26"), ("8", "GP15"), ("9", "GP14"),
    ("10", "GP13"), ("11", "GP12"), ("12", "GP11"), ("13", "GP10"), ("14", "GP9"),
    ("15", "GP8"), ("16", "GP7"), ("17", "GP6"), ("18", "GP5"), ("19", "GP4"),
    ("20", "GP3"), ("21", "GP2"), ("22", "GP1"), ("23", "GP0"),
]
ZERO_NET = {
    "5V": "+5V", "GND": "GND", "3V3": "+3V3",
    "GP29": "SPARE_GP29", "GP28": "MIC_LED", "GP27": "KEY_MIC",
    "GP26": "KEY_MENU", "GP15": "KEY_NEXT", "GP14": "KEY_PLAY",
    "GP13": "KEY_PREV", "GP12": "ENC_PUSH", "GP11": "ENC_B", "GP10": "ENC_A",
    "GP9": "LED_DATA", "GP8": "BL_PWM", "GP7": "LCD_RST", "GP6": "LCD_A0",
    "GP5": "LCD_CS", "GP4": "SPARE_GP4", "GP3": "LCD_SI", "GP2": "LCD_SCL",
    "GP1": "SPARE_GP1", "GP0": "SPARE_GP0",
}
# EA DOGM128-6 pin table, Display Visions datasheet p.8 (see hardware/README.md)
DOGM_PINS = (
    [(str(i), n) for i, n in enumerate(
        ["A1+", "A2+", "A3+"] + [f"NC{i}" for i in range(4, 18)] + ["C1-", "C2-", "C3-"], start=1)]
    + [(str(i), n) for i, n in enumerate(
        ["V0", "V1", "V2", "V3", "V4", "VSS", "CAP2N", "CAP2P", "CAP1P", "CAP1N",
         "CAP3P", "VOUT", "VSS2", "VDD2", "VDD", "SI", "SCL", "A0", "RST", "CS1B"], start=21)]
)
DOGM_NET = {
    "A1+": "BL_A1", "A2+": "BL_A2", "A3+": "BL_A3",
    "C1-": "BL_K", "C2-": "BL_K", "C3-": "BL_K",
    "V0": "LCD_V0", "V1": "LCD_V1", "V2": "LCD_V2", "V3": "LCD_V3", "V4": "LCD_V4",
    "VSS": "GND", "VSS2": "GND", "CAP2N": "LCD_CAP2N", "CAP2P": "LCD_CAP2P",
    "CAP1P": "LCD_CAP1P", "CAP1N": "LCD_CAP1N", "CAP3P": "LCD_CAP3P",
    "VOUT": "LCD_VOUT", "VDD2": "+3V3", "VDD": "+3V3",
    "SI": "LCD_SI", "SCL": "LCD_SCL", "A0": "LCD_A0", "RST": "LCD_RST", "CS1B": "LCD_CS",
}
ENC_PINS = [("1", "A"), ("2", "C"), ("3", "B"), ("4", "SW1"), ("5", "SW2"), ("6", "MP")]
ENC_NET = {"A": "ENC_A", "C": "GND", "B": "ENC_B", "SW1": "ENC_PUSH", "SW2": "GND", "MP": "GND"}
LED_PINS = [("1", "VDD"), ("2", "DOUT"), ("3", "GND"), ("4", "DIN")]
N_RING = 16

# component list: ref, value, symbol, footprint, {pin_number: net}, pcb (x, y, rot, layer)
COMPONENTS = []
def comp(ref, value, symbol, footprint, pin_nets, pcb):
    COMPONENTS.append(dict(ref=ref, value=value, symbol=symbol, footprint=footprint,
                           pin_nets=pin_nets, pcb=pcb))

comp("U1", "RP2040-Zero", "RP2040_Zero", "RP2040_Zero_Castellated",
     {num: ZERO_NET[name] for num, name in ZERO_PINS}, (29.5, 12.0, 0, "B.Cu"))
comp("DS1", "EA_DOGM128W-6+LED55x46-A", "DOGM128", "EA_DOGM128-6",
     {num: (DOGM_NET[name] if name in DOGM_NET else f"NC_DS1_{num}") for num, name in DOGM_PINS},
     (29.5, 25.0, 90, "F.Cu"))
comp("ENC1", "EC11E_switch", "EC11_Switch", "EC11_Switch_Vertical",
     {num: ENC_NET[name] for num, name in ENC_PINS}, (75.4, 25.25, 0, "F.Cu"))

KEYS = [("SW1", "PREV", "KEY_PREV", 103.925, 15.475, "MX_HotSwap_1u"),
        ("SW2", "PLAY", "KEY_PLAY", 122.975, 15.475, "MX_HotSwap_1u"),
        ("SW3", "NEXT", "KEY_NEXT", 142.025, 15.475, "MX_HotSwap_1u"),
        ("SW4", "MENU", "KEY_MENU", 103.925, 34.525, "MX_HotSwap_1u"),
        ("SW5", "MIC_2u", "KEY_MIC", 132.5, 34.525, "MX_HotSwap_2u_Stab")]
for ref, val, net, x, y, fp in KEYS:
    comp(ref, val, "MX_Switch", fp, {"1": net, "2": "GND"}, (x, y, 0, "F.Cu"))

KNOB = (75.4, 25.0)
for i in range(N_RING):
    ang = math.radians(90 - i * 360.0 / N_RING)  # start at top, clockwise viewed from front
    x = KNOB[0] + 14.0 * math.cos(ang)
    y = KNOB[1] - 14.0 * math.sin(ang)
    din = "LED_DATA" if i == 0 else f"LED_CHAIN_{i}"
    dout = f"LED_CHAIN_{i+1}" if i < N_RING - 1 else "LED_CHAIN_END"
    comp(f"D{i+1}", "SK6812MINI-E", "SK6812MINI_E", "SK6812MINI-E_ReverseMount",
         {"1": "+5V", "2": dout, "3": "GND", "4": din},
         (round(x, 3), round(y, 3), round(math.degrees(ang) - 90, 1), "B.Cu"))
comp("D17", "LED_RED_0603", "LED", "LED_0603",
     {"1": "MIC_LED_R", "2": "GND"}, (146.5, 44.5, 0, "F.Cu"))

# passives: ref, value, net1, net2, pcb xy (back side unless noted)
PASSIVES = [
    # display charge-pump / LC-drive caps, 1uF 0603, back side near DS1 pin rows
    ("C1", "1uF", "LCD_CAP1P", "LCD_CAP1N", (58.5, 8.0)),
    ("C2", "1uF", "LCD_CAP2P", "LCD_CAP2N", (58.5, 12.0)),
    ("C3", "1uF", "LCD_CAP3P", "LCD_CAP1N", (58.5, 16.0)),
    ("C4", "1uF", "LCD_VOUT", "GND", (58.5, 20.0)),
    ("C5", "1uF", "LCD_V0", "GND", (58.5, 24.0)),
    ("C6", "1uF", "LCD_V1", "GND", (58.5, 28.0)),
    ("C7", "1uF", "LCD_V2", "GND", (58.5, 32.0)),
    ("C8", "1uF", "LCD_V3", "GND", (58.5, 36.0)),
    ("C9", "1uF", "LCD_V4", "GND", (58.5, 40.0)),
    ("C10", "100nF", "+3V3", "GND", (45.0, 8.0)),
    ("C11", "10uF", "+3V3", "GND", (45.0, 12.0)),
    ("C12", "100nF", "+5V", "GND", (62.0, 44.0)),
    ("C13", "10uF", "+5V", "GND", (66.0, 44.0)),
    ("C14", "100nF", "+5V", "GND", (84.0, 44.0)),
    # backlight limiting resistors, one per LED path, from +5V
    ("R1", "180R", "+5V", "BL_A1", (8.0, 44.0)),
    ("R2", "180R", "+5V", "BL_A2", (12.0, 44.0)),
    ("R3", "180R", "+5V", "BL_A3", (16.0, 44.0)),
    ("R4", "100R", "BL_PWM", "BL_GATE", (20.0, 44.0)),
    ("R5", "100k", "BL_GATE", "GND", (24.0, 44.0)),
    ("R6", "10k", "+3V3", "LCD_RST", (45.0, 16.0)),
    ("R7", "10k", "+3V3", "LCD_CS", (45.0, 20.0)),
    ("R8", "330R", "MIC_LED", "MIC_LED_R", (142.5, 44.5)),
    ("R9", "330R", "LED_DATA", "LED_DATA_IN", (62.0, 40.0)),
]
# LED_DATA goes through R9: rewire D1 DIN net
for c in COMPONENTS:
    if c["ref"] == "D1":
        c["pin_nets"]["4"] = "LED_DATA_IN"
for ref, val, n1, n2, (x, y) in PASSIVES:
    sym = "C" if ref.startswith("C") else "R"
    fp = "C_0603" if sym == "C" else "R_0603"
    layer = "F.Cu" if ref == "R8" else "B.Cu"
    comp(ref, val, sym, fp, {"1": n1, "2": n2}, (x, y, 0, layer))
comp("Q1", "AO3400A", "AO3400A", "SOT-23",
     {"1": "BL_GATE", "2": "GND", "3": "BL_K"}, (28.0, 44.0, 0, "B.Cu"))

SYMBOLS = {
    "RP2040_Zero": ("U", ZERO_PINS, "Waveshare RP2040-Zero module, 20 edge GPIO, USB-C"),
    "DOGM128": ("DS", DOGM_PINS, "EA DOGM128-6 128x64 ST7565R LCD + amber backlight"),
    "EC11_Switch": ("ENC", ENC_PINS, "EC11 vertical encoder with push switch"),
    "MX_Switch": ("SW", [("1", "1"), ("2", "2")], "MX switch in Kailh hot-swap socket"),
    "SK6812MINI_E": ("D", LED_PINS, "SK6812MINI-E reverse-mount addressable RGB LED"),
    "LED": ("D", [("1", "A"), ("2", "K")], "LED 0603"),
    "R": ("R", [("1", "1"), ("2", "2")], "Resistor 0603"),
    "C": ("C", [("1", "1"), ("2", "2")], "Capacitor 0603"),
    "AO3400A": ("Q", [("1", "G"), ("2", "S"), ("3", "D")], "AO3400A N-MOSFET SOT-23"),
}

# ------------------------------------------------------------- symbol library
def symbol_geometry(pins):
    """Return (half_w, half_h, {pin_number: (x, y, angle)}) in symbol coords (y up)."""
    left = pins[:(len(pins) + 1) // 2]
    right = pins[(len(pins) + 1) // 2:]
    rows = max(len(left), len(right), 2)
    half_h = (rows - 1) * 2.54 / 2 + 2.54
    half_w = 7.62
    pos = {}
    for i, (num, _name) in enumerate(left):
        pos[num] = (-half_w - 2.54, half_h - 2.54 - i * 2.54, 0)
    for i, (num, _name) in enumerate(right):
        pos[num] = (half_w + 2.54, half_h - 2.54 - i * 2.54, 180)
    return half_w, half_h, pos

def symbol_def(name, prefix, pins, descr, footprint=""):
    hw, hh, pos = symbol_geometry(pins)
    pin_lines = []
    for num, pname in pins:
        x, y, ang = pos[num]
        pin_lines.append(
            f'      (pin passive line (at {fnum(x)} {fnum(y)} {ang}) (length 2.54)\n'
            f'        (name "{pname}" (effects (font (size 1.27 1.27))))\n'
            f'        (number "{num}" (effects (font (size 1.27 1.27)))))')
    return f'''  (symbol "{name}"
    (pin_names (offset 0.254))
    (exclude_from_sim no) (in_bom yes) (on_board yes)
    (property "Reference" "{prefix}" (at 0 {fnum(hh + 1.27)} 0)
      (effects (font (size 1.27 1.27))))
    (property "Value" "{name}" (at 0 {fnum(-hh - 1.27)} 0)
      (effects (font (size 1.27 1.27))))
    (property "Footprint" "{footprint}" (at 0 0 0)
      (effects (font (size 1.27 1.27)) (hide yes)))
    (property "Datasheet" "" (at 0 0 0)
      (effects (font (size 1.27 1.27)) (hide yes)))
    (property "Description" "{descr}" (at 0 0 0)
      (effects (font (size 1.27 1.27)) (hide yes)))
    (symbol "{name}_0_1"
      (rectangle (start {fnum(-hw)} {fnum(hh)}) (end {fnum(hw)} {fnum(-hh)})
        (stroke (width 0.254) (type default)) (fill (type background))))
    (symbol "{name}_1_1"
{chr(10).join(pin_lines)}))'''

FP_FOR_SYMBOL = {}
for c in COMPONENTS:
    FP_FOR_SYMBOL.setdefault(c["symbol"], f'yamabiko:{c["footprint"]}')

def write_symbol_lib():
    defs = [symbol_def(name, prefix, pins, descr, FP_FOR_SYMBOL.get(name, ""))
            for name, (prefix, pins, descr) in SYMBOLS.items()]
    text = ('(kicad_symbol_lib\n  (version 20231120)\n  (generator "yamabiko-generator")\n'
            + "\n".join(defs) + "\n)\n")
    (LIB / "yamabiko.kicad_sym").write_text(text)

# ------------------------------------------------------------------ schematic
# Grid placement, one symbol per cell, every pin gets a stub wire + net label.
# Connectivity is by label, which keeps the generated sheet readable and exact.
SCH_POS = {}
def sch_layout():
    order = [c["ref"] for c in COMPONENTS]
    cols = 6
    for i, ref in enumerate(order):
        SCH_POS[ref] = (40 + (i % cols) * 70, 40 + (i // cols) * 65)

def write_schematic():
    sch_layout()
    lib_defs = []
    for name, (prefix, pins, descr) in SYMBOLS.items():
        d = symbol_def(f"yamabiko:{name}", prefix, pins, descr, FP_FOR_SYMBOL.get(name, ""))
        lib_defs.append("    " + d.replace("\n", "\n    "))
    items = []
    for c in COMPONENTS:
        x0, y0 = SCH_POS[c["ref"]]
        prefix, pins, _descr = SYMBOLS[c["symbol"]]
        _hw, _hh, pos = symbol_geometry(pins)
        sym_uuid = U()
        pin_uuids = "\n".join(f'      (pin "{num}" (uuid "{U()}"))' for num, _ in pins)
        items.append(f'''  (symbol (lib_id "yamabiko:{c["symbol"]}") (at {fnum(x0)} {fnum(y0)} 0) (unit 1)
    (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no)
    (uuid "{sym_uuid}")
    (property "Reference" "{c["ref"]}" (at {fnum(x0)} {fnum(y0 - 12)} 0)
      (effects (font (size 1.27 1.27))))
    (property "Value" "{c["value"]}" (at {fnum(x0)} {fnum(y0 + 12)} 0)
      (effects (font (size 1.27 1.27))))
    (property "Footprint" "yamabiko:{c["footprint"]}" (at {fnum(x0)} {fnum(y0)} 0)
      (effects (font (size 1.27 1.27)) (hide yes)))
    (property "Datasheet" "" (at {fnum(x0)} {fnum(y0)} 0)
      (effects (font (size 1.27 1.27)) (hide yes)))
    (property "Description" "" (at {fnum(x0)} {fnum(y0)} 0)
      (effects (font (size 1.27 1.27)) (hide yes)))
{pin_uuids}
    (instances (project "yamabiko"
      (path "/{SCH_UUID}" (reference "{c["ref"]}") (unit 1)))))''')
        for num, _pname in pins:
            px, py, ang = pos[num]
            # schematic y axis points down; symbol y up, so flip
            sx, sy = x0 + px, y0 - py
            net = c["pin_nets"][num]
            if ang == 0:  # left pin, stub goes left
                ex, justify = sx - 5.08, "right"
            else:
                ex, justify = sx + 5.08, "left"
            items.append(f'''  (wire (pts (xy {fnum(sx)} {fnum(sy)}) (xy {fnum(ex)} {fnum(sy)}))
    (stroke (width 0) (type default)) (uuid "{U()}"))
  (label "{net}" (at {fnum(ex)} {fnum(sy)} 0)
    (effects (font (size 1.27 1.27)) (justify {justify} bottom))
    (uuid "{U()}"))''')
    text = f'''(kicad_sch
  (version 20231120)
  (generator "yamabiko-generator")
  (generator_version "1.0")
  (uuid "{SCH_UUID}")
  (paper "A2")
  (title_block
    (title "Yamabiko under-desk macropad")
    (rev "0.1-generated")
    (comment 1 "Generated by hardware/scripts/generate-yamabiko.py. Connectivity by net label.")
    (comment 2 "Run ERC on first open. See hardware/README.md for assumptions."))
  (lib_symbols
{chr(10).join(lib_defs)})
{chr(10).join(items)}
  (sheet_instances (path "/" (page "1")))
)
'''
    (HW / "yamabiko.kicad_sch").write_text(text)

SCH_UUID = "11111111-2222-4333-8444-555555555555"

# ----------------------------------------------------------------- footprints
# pad tuple: (number, type, shape, x, y, w, h, drill_or_None, layers)
def P(num, typ, shape, x, y, w, h, drill, layers):
    return dict(num=num, typ=typ, shape=shape, x=x, y=y, w=w, h=h, drill=drill, layers=layers)

def fp_zero():
    pads = []
    ys = [-8.89 + i * 2.54 for i in range(9)]  # -8.89 .. 11.43
    for i in range(9):
        pads.append(P(str(i + 1), "smd", "rect", -7.62, ys[i], 2.4, 1.2, None, "B.Cu B.Paste B.Mask"))
    for i in range(5):
        pads.append(P(str(10 + i), "smd", "rect", -5.08 + i * 2.54, 11.43, 1.2, 2.4, None, "B.Cu B.Paste B.Mask"))
    for i in range(9):
        pads.append(P(str(15 + i), "smd", "rect", 7.62, ys[8 - i], 2.4, 1.2, None, "B.Cu B.Paste B.Mask"))
    return pads

def fp_dogm():
    pads = []
    for pin in range(1, 21):
        pads.append(P(str(pin), "thru_hole", "rect" if pin == 1 else "circle",
                      -21.59, -24.13 + (pin - 1) * 2.54, 1.524, 1.524, 0.762, "*.Cu *.Mask"))
    for pin in range(21, 41):
        pads.append(P(str(pin), "thru_hole", "circle",
                      21.59, 24.13 - (pin - 21) * 2.54, 1.524, 1.524, 0.762, "*.Cu *.Mask"))
    return pads

def fp_ec11():
    return [
        P("1", "thru_hole", "circle", -2.5, 7.25, 1.8, 1.8, 1.0, "*.Cu *.Mask"),
        P("2", "thru_hole", "circle", 0, 7.25, 1.8, 1.8, 1.0, "*.Cu *.Mask"),
        P("3", "thru_hole", "circle", 2.5, 7.25, 1.8, 1.8, 1.0, "*.Cu *.Mask"),
        P("4", "thru_hole", "circle", -2.5, -7.25, 1.8, 1.8, 1.0, "*.Cu *.Mask"),
        P("5", "thru_hole", "circle", 2.5, -7.25, 1.8, 1.8, 1.0, "*.Cu *.Mask"),
        P("6", "thru_hole", "oval", -5.5, -0.25, 2.3, 3.4, (1.5, 2.6), "*.Cu *.Mask"),
        P("6", "thru_hole", "oval", 5.5, -0.25, 2.3, 3.4, (1.5, 2.6), "*.Cu *.Mask"),
    ]

def fp_mx(stab=False):
    pads = [
        P("1", "smd", "roundrect", 6.29, -5.08, 2.55, 2.5, None, "B.Cu B.Paste B.Mask"),
        P("2", "smd", "roundrect", -7.56, -2.54, 2.55, 2.5, None, "B.Cu B.Paste B.Mask"),
        P("", "np_thru_hole", "circle", 0, 0, 4.0, 4.0, 4.0, "*.Cu *.Mask"),
        P("", "np_thru_hole", "circle", -5.08, 0, 1.7, 1.7, 1.7, "*.Cu *.Mask"),
        P("", "np_thru_hole", "circle", 5.08, 0, 1.7, 1.7, 1.7, "*.Cu *.Mask"),
        P("", "np_thru_hole", "circle", 2.54, -5.08, 3.05, 3.05, 3.05, "*.Cu *.Mask"),
        P("", "np_thru_hole", "circle", -3.81, -2.54, 3.05, 3.05, 3.05, "*.Cu *.Mask"),
    ]
    if stab:
        for sx in (-11.9, 11.9):
            pads.append(P("", "np_thru_hole", "circle", sx, 8.255, 3.988, 3.988, 3.988, "*.Cu *.Mask"))
            pads.append(P("", "np_thru_hole", "circle", sx, -6.985, 3.048, 3.048, 3.048, "*.Cu *.Mask"))
    return pads

def fp_0603():
    return [P("1", "smd", "roundrect", -0.8, 0, 0.9, 0.95, None, "F.Cu F.Paste F.Mask"),
            P("2", "smd", "roundrect", 0.8, 0, 0.9, 0.95, None, "F.Cu F.Paste F.Mask")]

def fp_sot23():
    return [P("1", "smd", "roundrect", -0.95, -1.1, 0.9, 0.6, None, "F.Cu F.Paste F.Mask"),
            P("2", "smd", "roundrect", -0.95, 1.1, 0.9, 0.6, None, "F.Cu F.Paste F.Mask"),
            P("3", "smd", "roundrect", 0.95, 0, 0.9, 0.6, None, "F.Cu F.Paste F.Mask")]

def fp_sk6812():
    # reverse-mount: pads on B.Cu, light exits through PCB. Pin1 VDD, 2 DOUT, 3 GND, 4 DIN.
    # Pad geometry approximate for PLCC4 3.2x2.8 P1.5, verify against datasheet.
    return [P("1", "smd", "roundrect", -0.75, -1.0, 1.0, 1.2, None, "B.Cu B.Paste B.Mask"),
            P("2", "smd", "roundrect", 0.75, -1.0, 1.0, 1.2, None, "B.Cu B.Paste B.Mask"),
            P("3", "smd", "roundrect", 0.75, 1.0, 1.0, 1.2, None, "B.Cu B.Paste B.Mask"),
            P("4", "smd", "roundrect", -0.75, 1.0, 1.0, 1.2, None, "B.Cu B.Paste B.Mask"),
            P("", "np_thru_hole", "circle", 0, 0, 2.2, 2.2, 2.2, "*.Cu *.Mask")]

FOOTPRINTS = {
    "RP2040_Zero_Castellated": ("B.Cu", fp_zero, "Waveshare RP2040-Zero castellated lands, back side, USB at -Y. Verify row spacing 15.24 and pad order against module."),
    "EA_DOGM128-6": ("F.Cu", fp_dogm, "EA DOGM128-6, 2 rows of 20, pitch 2.54, row spacing 43.18. Module 55x46."),
    "EC11_Switch_Vertical": ("F.Cu", fp_ec11, "EC11E vertical with push switch. Shaft approx at (0,-0.25)."),
    "MX_HotSwap_1u": ("F.Cu", lambda: fp_mx(False), "MX switch, Kailh CPG151101S11 hot-swap socket on back."),
    "MX_HotSwap_2u_Stab": ("F.Cu", lambda: fp_mx(True), "MX 2u, Kailh hot-swap socket, PCB-mount stabilizer holes at x +/-11.9."),
    "R_0603": ("F.Cu", fp_0603, "Resistor 0603"),
    "C_0603": ("F.Cu", fp_0603, "Capacitor 0603"),
    "LED_0603": ("F.Cu", fp_0603, "LED 0603, pad1 anode"),
    "SOT-23": ("F.Cu", fp_sot23, "SOT-23, pin1 G pin2 S pin3 D for AO3400A"),
    "SK6812MINI-E_ReverseMount": ("B.Cu", fp_sk6812, "SK6812MINI-E reverse mount, pads back, 2.2mm light hole. Verify pad geometry."),
}

def pad_sexp(pad, net=None, at=None, rot=0):
    x, y = at if at else (pad["x"], pad["y"])
    drill = ""
    if pad["drill"] is not None:
        if isinstance(pad["drill"], tuple):
            drill = f' (drill oval {fnum(pad["drill"][0])} {fnum(pad["drill"][1])})'
        else:
            drill = f' (drill {fnum(pad["drill"])})'
    net_s = f' (net {net[0]} "{net[1]}")' if net else ""
    rr = ' (roundrect_rratio 0.25)' if pad["shape"] == "roundrect" else ""
    return (f'(pad "{pad["num"]}" {pad["typ"]} {pad["shape"]} (at {fnum(x)} {fnum(y)} {fnum(rot)}) '
            f'(size {fnum(pad["w"])} {fnum(pad["h"])}){drill} (layers {pad["layers"]}){rr}{net_s} '
            f'(uuid "{U()}"))')

def write_footprint_lib():
    PRETTY.mkdir(parents=True, exist_ok=True)
    for name, (layer, fn, descr) in FOOTPRINTS.items():
        pads = "\n  ".join(pad_sexp(p) for p in fn())
        text = f'''(footprint "{name}"
  (version 20240108)
  (generator "yamabiko-generator")
  (layer "{layer}")
  (descr "{descr}")
  (attr {"smd" if layer == "B.Cu" or "0603" in name or name == "SOT-23" else "through_hole"})
  (fp_text reference "REF**" (at 0 -3 0) (layer "{'B.SilkS' if layer == 'B.Cu' else 'F.SilkS'}")
    (effects (font (size 1 1) (thickness 0.15))) (uuid "{U()}"))
  (fp_text value "{name}" (at 0 3 0) (layer "{'B.Fab' if layer == 'B.Cu' else 'F.Fab'}")
    (effects (font (size 1 1) (thickness 0.15))) (uuid "{U()}"))
  {pads}
)
'''
        (PRETTY / f"{name}.kicad_mod").write_text(text)

# ------------------------------------------------------------------------ PCB
BOARD_W, BOARD_H, CORNER_R = 153.0, 50.0, 3.0
NETS = {}
def net_id(name):
    if name not in NETS:
        NETS[name] = len(NETS) + 1
    return NETS[name]
for c in COMPONENTS:
    for n in c["pin_nets"].values():
        net_id(n)

def flip_layers(layers):
    return layers.replace("F.Cu", "TMP").replace("B.Cu", "F.Cu").replace("TMP", "B.Cu") \
                 .replace("F.Paste", "TMP").replace("B.Paste", "F.Paste").replace("TMP", "B.Paste") \
                 .replace("F.Mask", "TMP").replace("B.Mask", "F.Mask").replace("TMP", "B.Mask")

def footprint_instance(c):
    x, y, rot, layer = c["pcb"]
    authored_layer, fn, descr = FOOTPRINTS[c["footprint"]]
    flip = (layer != authored_layer)
    silk = "B.SilkS" if layer == "B.Cu" else "F.SilkS"
    fab = "B.Fab" if layer == "B.Cu" else "F.Fab"
    pads = []
    for p in fn():
        q = dict(p)
        if flip:
            q["layers"] = flip_layers(q["layers"])
        net = None
        if p["num"] and p["num"] in c["pin_nets"]:
            nname = c["pin_nets"][p["num"]]
            net = (net_id(nname), nname)
        pads.append("    " + pad_sexp(q, net=net))
    return f'''  (footprint "yamabiko:{c["footprint"]}" (layer "{layer}")
    (uuid "{U()}")
    (at {fnum(x)} {fnum(y)} {fnum(rot)})
    (descr "{descr}")
    (property "Reference" "{c["ref"]}" (at 0 -3 {fnum(rot)}) (layer "{silk}")
      (effects (font (size 1 1) (thickness 0.15))) (uuid "{U()}"))
    (property "Value" "{c["value"]}" (at 0 3 {fnum(rot)}) (layer "{fab}")
      (effects (font (size 1 1) (thickness 0.15))) (uuid "{U()}"))
    (property "Footprint" "" (at 0 0 0) (layer "{fab}")
      (effects (font (size 1.27 1.27)) (hide yes)) (uuid "{U()}"))
    (property "Datasheet" "" (at 0 0 0) (layer "{fab}")
      (effects (font (size 1.27 1.27)) (hide yes)) (uuid "{U()}"))
    (property "Description" "" (at 0 0 0) (layer "{fab}")
      (effects (font (size 1.27 1.27)) (hide yes)) (uuid "{U()}"))
    (attr {"smd" if layer == "B.Cu" else "through_hole"})
{chr(10).join(pads)})'''

def world_pos(c, pad):
    x, y, rot, layer = c["pcb"]
    lx, ly = pad["x"], pad["y"]
    if layer == "B.Cu":
        lx = -lx
    th = math.radians(rot)
    return (x + lx * math.cos(th) + ly * math.sin(th),
            y - lx * math.sin(th) + ly * math.cos(th))

def outline_sexp():
    w, h, r = BOARD_W, BOARD_H, CORNER_R
    segs = []
    lines = [((r, 0), (w - r, 0)), ((w, r), (w, h - r)), ((w - r, h), (r, h)), ((0, h - r), (0, r))]
    for (x1, y1), (x2, y2) in lines:
        segs.append(f'  (gr_line (start {fnum(x1)} {fnum(y1)}) (end {fnum(x2)} {fnum(y2)}) '
                    f'(stroke (width 0.1) (type default)) (layer "Edge.Cuts") (uuid "{U()}"))')
    arcs = [((w - r, r), (w, r), (w - r, 0)), ((w - r, h - r), (w - r, h), (w, h - r)),
            ((r, h - r), (0, h - r), (r, h)), ((r, r), (r, 0), (0, r))]
    for (sx, sy), (mx, my), (ex, ey) in arcs:
        # mid point on arc at 45 degrees
        cx, cy = sx, sy
        import math as m
        a1 = m.atan2(my - cy, mx - cx); a2 = m.atan2(ey - cy, ex - cx)
        amid = (a1 + a2) / 2
        if abs(a2 - a1) > m.pi:
            amid += m.pi
        px, py = cx + r * m.cos(amid), cy + r * m.sin(amid)
        segs.append(f'  (gr_arc (start {fnum(mx)} {fnum(my)}) (mid {fnum(px)} {fnum(py)}) '
                    f'(end {fnum(ex)} {fnum(ey)}) (stroke (width 0.1) (type default)) '
                    f'(layer "Edge.Cuts") (uuid "{U()}"))')
    return segs

def write_pcb():
    fps = [footprint_instance(c) for c in COMPONENTS]
    # mounting holes, M2 clearance, mechanical only
    for i, (x, y) in enumerate([(4, 4), (149, 4), (4, 46), (149, 46)], start=1):
        fps.append(f'''  (footprint "yamabiko:MountingHole_M2" (layer "F.Cu")
    (uuid "{U()}") (at {x} {y} 0)
    (property "Reference" "MH{i}" (at 0 -2.5 0) (layer "F.SilkS")
      (effects (font (size 1 1) (thickness 0.15))) (uuid "{U()}"))
    (property "Value" "M2" (at 0 2.5 0) (layer "F.Fab")
      (effects (font (size 1 1) (thickness 0.15))) (uuid "{U()}"))
    (attr exclude_from_pos_files exclude_from_bom)
    (pad "" np_thru_hole circle (at 0 0) (size 2.2 2.2) (drill 2.2)
      (layers "*.Cu" "*.Mask") (uuid "{U()}")))''')
    # LED ring chain routing on B.Cu: DOUT of each LED to DIN of the next
    segs = []
    leds = [c for c in COMPONENTS if c["symbol"] == "SK6812MINI_E"]
    pad_by_num = {p["num"]: p for p in fp_sk6812()}
    for i in range(len(leds) - 1):
        x1, y1 = world_pos(leds[i], pad_by_num["2"])
        x2, y2 = world_pos(leds[i + 1], pad_by_num["4"])
        nname = leds[i]["pin_nets"]["2"]
        segs.append(f'  (segment (start {fnum(x1)} {fnum(y1)}) (end {fnum(x2)} {fnum(y2)}) '
                    f'(width 0.25) (layer "B.Cu") (net {net_id(nname)}) (uuid "{U()}"))')
    # silkscreen labels on front
    silk = []
    for text, x, y in [("YAMABIKO", 76.5, 47.5), ("PREV", 103.925, 6.5), ("PLAY", 122.975, 6.5),
                       ("NEXT", 142.025, 6.5), ("MENU", 103.925, 25.0), ("MIC", 132.5, 25.0),
                       ("USB", 29.5, 2.0)]:
        silk.append(f'  (gr_text "{text}" (at {fnum(x)} {fnum(y)} 0) (layer "F.SilkS") '
                    f'(uuid "{U()}") (effects (font (size 1.2 1.2) (thickness 0.18))))')
    # knob and ring guide circles, display viewing-area rectangle on silk
    guides = [
        f'  (gr_circle (center {KNOB[0]} {KNOB[1]}) (end {KNOB[0] + 12} {KNOB[1]}) '
        f'(stroke (width 0.12) (type dash)) (fill none) (layer "F.SilkS") (uuid "{U()}"))',
        f'  (gr_circle (center {KNOB[0]} {KNOB[1]}) (end {KNOB[0] + 16} {KNOB[1]}) '
        f'(stroke (width 0.12) (type dash)) (fill none) (layer "F.SilkS") (uuid "{U()}"))',
        f'  (gr_rect (start 4 9.5) (end 55 40.5) (stroke (width 0.12) (type dash)) '
        f'(fill none) (layer "F.SilkS") (uuid "{U()}"))',
    ]
    net_defs = "\n".join(f'  (net {i} "{n}")' for n, i in sorted(NETS.items(), key=lambda kv: kv[1]))
    zones = []
    for layer in ("F.Cu", "B.Cu"):
        zones.append(f'''  (zone (net {net_id("GND")}) (net_name "GND") (layer "{layer}") (uuid "{U()}")
    (hatch edge 0.5)
    (connect_pads (clearance 0.3))
    (min_thickness 0.25)
    (fill yes (thermal_gap 0.5) (thermal_bridge_width 0.5))
    (polygon (pts (xy 0.5 0.5) (xy 152.5 0.5) (xy 152.5 49.5) (xy 0.5 49.5))))''')
    text = f'''(kicad_pcb
  (version 20240108)
  (generator "yamabiko-generator")
  (generator_version "1.0")
  (general (thickness 1.6) (legacy_teardrops no))
  (paper "A3")
  (title_block (title "Yamabiko under-desk macropad") (rev "0.1-generated")
    (comment 1 "Placed, nets assigned, LED chain routed. Other nets unrouted. Run DRC."))
  (layers
    (0 "F.Cu" signal) (2 "B.Cu" signal)
    (9 "F.Adhes" user "F.Adhesive") (11 "B.Adhes" user "B.Adhesive")
    (13 "F.Paste" user) (15 "B.Paste" user)
    (5 "F.SilkS" user "F.Silkscreen") (7 "B.SilkS" user "B.Silkscreen")
    (1 "F.Mask" user) (3 "B.Mask" user)
    (17 "Dwgs.User" user "User.Drawings") (19 "Cmts.User" user "User.Comments")
    (21 "Eco1.User" user "User.Eco1") (23 "Eco2.User" user "User.Eco2")
    (25 "Edge.Cuts" user) (27 "Margin" user)
    (31 "F.CrtYd" user "F.Courtyard") (29 "B.CrtYd" user "B.Courtyard")
    (35 "F.Fab" user) (33 "B.Fab" user))
  (setup (pad_to_mask_clearance 0) (allow_soldermask_bridges_in_footprints no)
    (pcbplotparams (layerselection 0x00010fc_ffffffff) (plot_on_all_layers_selection 0x0000000_00000000)
      (disableapertmacros no) (usegerberextensions no) (usegerberattributes yes)
      (usegerberadvancedattributes yes) (creategerberjobfile yes) (dashed_line_dash_ratio 12)
      (dashed_line_gap_ratio 3) (svgprecision 4) (plotframeref no) (mode 1) (useauxorigin no)
      (hpglpennumber 1) (hpglpenspeed 20) (hpglpendiameter 15.000000) (pdf_front_fp_property_popups yes)
      (pdf_back_fp_property_popups yes) (dxfpolygonmode yes) (dxfimperialunits yes)
      (dxfusepcbnewfont yes) (psnegative no) (psa4output no) (plot_black_and_white yes)
      (sketchpadsonfab no) (plotpadnumbers no) (hidednponfab no) (sketchdnponfab yes)
      (crossoutdnponfab yes) (subtractmaskfromsilk no) (outputformat 1) (mirror no)
      (drillshape 1) (scaleselection 1) (outputdirectory "")))
  (net 0 "")
{net_defs}
{chr(10).join(outline_sexp())}
{chr(10).join(guides)}
{chr(10).join(silk)}
{chr(10).join(fps)}
{chr(10).join(segs)}
{chr(10).join(zones)}
)
'''
    (HW / "yamabiko.kicad_pcb").write_text(text)

def write_project_files():
    pro = {
        "board": {"design_settings": {"defaults": {}, "diff_pair_dimensions": [],
                  "drc_exclusions": [], "meta": {"version": 2}, "rules": {},
                  "rule_severities": {}, "teardrop_options": [], "teardrop_parameters": [],
                  "track_widths": [0.0, 0.25, 0.4], "via_dimensions": []},
                  "layer_presets": [], "viewports": []},
        "boards": [], "cvpcb": {"equivalence_files": []},
        "erc": {"erc_exclusions": [], "meta": {"version": 0}, "pin_map": [],
                "rule_severities": {}},
        "libraries": {"pinned_footprint_libs": ["yamabiko"], "pinned_symbol_libs": ["yamabiko"]},
        "meta": {"filename": "yamabiko.kicad_pro", "version": 3},
        "net_settings": {"classes": [{"bus_width": 12, "clearance": 0.2,
                         "diff_pair_gap": 0.25, "diff_pair_via_gap": 0.25,
                         "diff_pair_width": 0.2, "line_style": 0,
                         "microvia_diameter": 0.3, "microvia_drill": 0.1, "name": "Default",
                         "pcb_color": "rgba(0, 0, 0, 0.000)", "priority": 2147483647,
                         "schematic_color": "rgba(0, 0, 0, 0.000)", "track_width": 0.25,
                         "via_diameter": 0.6, "via_drill": 0.3, "wire_width": 6}],
                         "meta": {"version": 3}, "net_colors": None,
                         "netclass_assignments": None, "netclass_patterns": []},
        "pcbnew": {"last_paths": {}, "page_layout_descr_file": ""},
        "schematic": {"annotate_start_num": 0, "drawing": {}, "legacy_lib_dir": "",
                      "legacy_lib_list": [], "meta": {"version": 1},
                      "net_format_name": "", "page_layout_descr_file": "",
                      "plot_directory": "", "spice_adjust_passive_values": False,
                      "spice_external_command": "spice \"%I\"",
                      "subpart_first_id": 65, "subpart_id_separator": 0},
        "sheets": [[SCH_UUID, ""]],
        "text_variables": {},
    }
    (HW / "yamabiko.kicad_pro").write_text(json.dumps(pro, indent=2) + "\n")
    (HW / "sym-lib-table").write_text(
        '(sym_lib_table\n  (version 7)\n'
        '  (lib (name "yamabiko")(type "KiCad")(uri "${KIPRJMOD}/lib/yamabiko.kicad_sym")'
        '(options "")(descr "Yamabiko project symbols"))\n)\n')
    (HW / "fp-lib-table").write_text(
        '(fp_lib_table\n  (version 7)\n'
        '  (lib (name "yamabiko")(type "KiCad")(uri "${KIPRJMOD}/lib/yamabiko.pretty")'
        '(options "")(descr "Yamabiko project footprints"))\n)\n')

if __name__ == "__main__":
    LIB.mkdir(parents=True, exist_ok=True)
    write_symbol_lib()
    write_footprint_lib()
    write_schematic()
    write_pcb()
    write_project_files()
    print(f"generated in {HW}: {len(COMPONENTS)} components, {len(NETS)} nets")
