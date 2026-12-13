#!/usr/bin/env python3
"""Generate Yamabiko KiCad project files programmatically.

No KiCad install is required. Output: schematic, PCB (placed, nets assigned,
LED ring chain routed, other nets left as ratsnest. Rev 0.2: integrated RP2040, Umiko-style support circuit), project-local symbol and
footprint libraries. Run from anywhere: python3 generate-yamabiko.py
Files land in the hardware/ directory that contains scripts/.
"""
from __future__ import annotations
import json, math, pathlib, re, uuid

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
# Integrated RP2040 (QFN-56), Umiko-style support circuit. Pin names and
# numbers cross-checked against the Umiko netlist (U4) and RP2040 datasheet.
RP2040_PINS = [
    ("1", "IOVDD"), ("2", "GPIO0"), ("3", "GPIO1"), ("4", "GPIO2"),
    ("5", "GPIO3"), ("6", "GPIO4"), ("7", "GPIO5"), ("8", "GPIO6"),
    ("9", "GPIO7"), ("10", "IOVDD"), ("11", "GPIO8"), ("12", "GPIO9"),
    ("13", "GPIO10"), ("14", "GPIO11"), ("15", "GPIO12"), ("16", "GPIO13"),
    ("17", "GPIO14"), ("18", "GPIO15"), ("19", "TESTEN"), ("20", "XTAL_IN"),
    ("21", "XTAL_OUT"), ("22", "IOVDD"), ("23", "DVDD"), ("24", "SWCLK"),
    ("25", "SWDIO"), ("26", "RUN"), ("27", "GPIO16"), ("28", "GPIO17"),
    ("29", "GPIO18"), ("30", "GPIO19"), ("31", "GPIO20"), ("32", "GPIO21"),
    ("33", "IOVDD"), ("34", "GPIO22"), ("35", "GPIO23"), ("36", "GPIO24"),
    ("37", "GPIO25"), ("38", "GPIO26_ADC0"), ("39", "GPIO27_ADC1"),
    ("40", "GPIO28_ADC2"), ("41", "GPIO29_ADC3"), ("42", "IOVDD"),
    ("43", "ADC_AVDD"), ("44", "VREG_VIN"), ("45", "VREG_VOUT"),
    ("46", "USB_DM"), ("47", "USB_DP"), ("48", "USB_VDD"), ("49", "IOVDD"),
    ("50", "DVDD"), ("51", "QSPI_SD3"), ("52", "QSPI_SCLK"),
    ("53", "QSPI_SD0"), ("54", "QSPI_SD2"), ("55", "QSPI_SD1"),
    ("56", "QSPI_SS_N"), ("57", "GND_EP"),
]
# GPIO assignments keep the rev 0.1 numbers where they existed.
GPIO_NET = {
    "GPIO2": "LCD_SCL", "GPIO3": "LCD_SI", "GPIO5": "LCD_CS",
    "GPIO6": "LCD_A0", "GPIO7": "LCD_RST", "GPIO8": "BL_PWM",
    "GPIO9": "LED_DATA", "GPIO10": "ENC_A", "GPIO11": "ENC_B",
    "GPIO12": "ENC_PUSH", "GPIO13": "KEY_PREV", "GPIO14": "KEY_PLAY",
    "GPIO15": "KEY_NEXT", "GPIO19": "VBUS_DETECT", "GPIO26_ADC0": "KEY_MENU",
    "GPIO27_ADC1": "KEY_MIC", "GPIO28_ADC2": "MIC_LED",
}
RP2040_NET = {}
for _num, _name in RP2040_PINS:
    if _name in ("IOVDD", "ADC_AVDD", "VREG_VIN", "USB_VDD"):
        RP2040_NET[_name] = "+3V3"
    elif _name == "DVDD":
        RP2040_NET[_name] = "DVDD_1V1"
    elif _name in ("TESTEN", "GND_EP"):
        RP2040_NET[_name] = "GND"
    elif _name == "XTAL_IN":
        RP2040_NET[_name] = "XTAL_IN"
    elif _name == "XTAL_OUT":
        RP2040_NET[_name] = "XTAL_OUT_R"
    elif _name == "VREG_VOUT":
        RP2040_NET[_name] = "VREG_VOUT"
    elif _name == "USB_DM":
        RP2040_NET[_name] = "USB_DM_MCU"
    elif _name == "USB_DP":
        RP2040_NET[_name] = "USB_DP_MCU"
    elif _name == "SWCLK":
        RP2040_NET[_name] = "SWD_CLK"
    elif _name == "SWDIO":
        RP2040_NET[_name] = "SWD_IO"
    elif _name == "RUN":
        RP2040_NET[_name] = "RUN_N"
    elif _name.startswith("QSPI"):
        RP2040_NET[_name] = _name
    elif _name in GPIO_NET:
        RP2040_NET[_name] = GPIO_NET[_name]
    else:
        RP2040_NET[_name] = "SPARE_" + _name.split("_")[0]
FLASH_PINS = [("1", "CS_N"), ("2", "DO_IO1"), ("3", "IO2"), ("4", "GND"),
              ("5", "DI_IO0"), ("6", "CLK"), ("7", "IO3"), ("8", "VCC"),
              ("9", "GND_EP")]
FLASH_NET = {"CS_N": "QSPI_SS_N", "DO_IO1": "QSPI_SD1", "IO2": "QSPI_SD2",
             "GND": "GND", "DI_IO0": "QSPI_SD0", "CLK": "QSPI_SCLK",
             "IO3": "QSPI_SD3", "VCC": "+3V3", "GND_EP": "GND"}
LDO_PINS = [("1", "VOUT"), ("2", "GND"), ("3", "EN"), ("4", "VIN"), ("5", "TP_EP")]
LDO_NET = {"VOUT": "+3V3", "GND": "GND", "EN": "+5V", "VIN": "+5V", "TP_EP": "GND"}
ESD_PINS = [("1", "IO1_A"), ("2", "GND"), ("3", "IO2_A"), ("4", "IO2_B"),
            ("5", "VBUS"), ("6", "IO1_B")]
ESD_NET = {"IO1_A": "USB_DP_ESD", "GND": "GND", "IO2_A": "USB_DM_ESD",
           "IO2_B": "USB_DM_CONN", "VBUS": "+5V", "IO1_B": "USB_DP_CONN"}
SHIFTER_PINS = [("1", "VCCA"), ("2", "GND"), ("3", "A"), ("4", "B"),
                ("5", "DIR"), ("6", "VCCB")]
SHIFTER_NET = {"VCCA": "+3V3", "GND": "GND", "A": "LED_DATA",
               "B": "LED_DATA_5V", "DIR": "+3V3", "VCCB": "+5V"}
# Pin list order sets schematic sides: first half draws left, rest right.
# Signals face the MCU (right side), power/NC/shield face away (left side).
USB_PINS = [("A1", "GND"), ("A4", "VBUS"), ("A9", "VBUS"), ("A12", "GND"),
            ("B1", "GND"), ("A8", "SBU1"), ("B8", "SBU2"), ("S1", "SHIELD"),
            ("S2", "SHIELD"),
            ("B4", "VBUS"), ("B9", "VBUS"), ("B12", "GND"), ("A6", "DP"),
            ("B6", "DP"), ("A7", "DM"), ("B7", "DM"), ("A5", "CC1"),
            ("B5", "CC2")]
USB_NET = {"A1": "GND", "A4": "VBUS", "A5": "USB_CC1", "A6": "USB_DP_CONN",
           "A7": "USB_DM_CONN", "A8": "NC_USB_A8", "A9": "VBUS", "A12": "GND",
           "B1": "GND", "B4": "VBUS", "B5": "USB_CC2", "B6": "USB_DP_CONN",
           "B7": "USB_DM_CONN", "B8": "NC_USB_B8", "B9": "VBUS", "B12": "GND",
           "S1": "USB_SHIELD", "S2": "USB_SHIELD"}
XTAL_PINS = [("1", "X1"), ("2", "GND"), ("3", "X2"), ("4", "GND")]
XTAL_NET = {"1": "XTAL_OUT_X", "2": "GND", "3": "XTAL_IN", "4": "GND"}
# EA DOGM128-6 pin table, Display Visions datasheet p.8 (see hardware/README.md)
# Signals + supply on the left (facing the MCU), backlight + NC on the right.
DOGM_PINS = (
    [(str(i), n) for i, n in enumerate(
        ["V0", "V1", "V2", "V3", "V4", "VSS", "CAP2N", "CAP2P", "CAP1P", "CAP1N",
         "CAP3P", "VOUT", "VSS2", "VDD2", "VDD", "SI", "SCL", "A0", "RST", "CS1B"], start=21)]
    + [(str(i), n) for i, n in enumerate(
        ["A1+", "A2+", "A3+"] + [f"NC{i}" for i in range(4, 18)] + ["C1-", "C2-", "C3-"], start=1)]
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
LED_PINS = [("1", "VDD"), ("2", "DOUT"), ("3", "VSS"), ("4", "DIN")]
N_RING = 16

# component list: ref, value, symbol, footprint, {pin_number: net}, pcb (x, y, rot, layer)
COMPONENTS = []
def comp(ref, value, symbol, footprint, pin_nets, pcb):
    COMPONENTS.append(dict(ref=ref, value=value, symbol=symbol, footprint=footprint,
                           pin_nets=pin_nets, pcb=pcb))

# MCU cluster on the back, under the display. USB-C at the top edge, x=63,
# in the gap between display pin rows (end x=53.5) and the LED ring.
comp("U1", "RP2040", "RP2040", "QFN-56-1EP_7x7_P0.4",
     {num: RP2040_NET[name] for num, name in RP2040_PINS}, (38.0, 24.0, 0, "B.Cu"))
comp("U2", "W25Q128JVPIQ", "W25Q128", "WSON-8_6x5",
     {num: FLASH_NET[name] for num, name in FLASH_PINS}, (48.5, 24.0, 0, "B.Cu"))
comp("U3", "LP5907SNX-3.3", "LP5907", "X2SON-4_1x1",
     {num: LDO_NET[name] for num, name in LDO_PINS}, (29.0, 13.0, 0, "B.Cu"))
comp("U4", "USBLC6-2P6", "USBLC6", "SOT-666",
     {num: ESD_NET[name] for num, name in ESD_PINS}, (58.0, 10.0, 0, "B.Cu"))
comp("U5", "74LVC1T45", "LVC1T45", "SOT-563",
     {num: SHIFTER_NET[name] for num, name in SHIFTER_PINS}, (60.0, 37.0, 0, "B.Cu"))
comp("J1", "HRO_TYPE-C-31-M-12", "USB_C", "USB_C_HRO_TYPE-C-31-M-12",
     dict(USB_NET), (63.0, 3.6, 0, "B.Cu"))
comp("Y1", "12MHz_2520", "Crystal_2520", "Crystal_SMD_2520-4Pin",
     dict(XTAL_NET), (33.0, 32.0, 0, "B.Cu"))
comp("F1", "MF-FSMF050X-2_500mA", "Polyfuse", "Fuse_0603",
     {"1": "VBUS", "2": "VBUS_FUSED"}, (55.0, 8.0, 0, "B.Cu"))
comp("D18", "PMEG2010BELD", "Schottky", "SOD-882D",
     {"1": "+5V", "2": "VBUS_FUSED"}, (52.0, 8.0, 0, "B.Cu"))
comp("SW6", "BOOTSEL", "Tact_Switch", "Tact_4x4",
     {"1": "GND", "2": "BOOTSEL_N"}, (36.0, 44.0, 0, "B.Cu"))
comp("SW7", "RESET_RUN", "Tact_Switch", "Tact_4x4",
     {"1": "GND", "2": "RUN_N"}, (43.0, 44.0, 0, "B.Cu"))
for _tp, _net, _x in [("TP1", "SWD_CLK", 50.0), ("TP2", "SWD_IO", 52.0),
                      ("TP3", "GND", 54.0), ("TP4", "+3V3", 56.0)]:
    comp(_tp, _net, "TestPoint", "TestPoint_Pad_D0.8",
         {"1": _net}, (_x, 44.0, 0, "B.Cu"))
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
    ("R9", "330R", "LED_DATA_5V", "LED_DATA_IN", (62.0, 40.0)),
]
# MCU support passives, values copied from Umiko (0402, JLC assembled).
# ref, value, net1, net2, pcb xy, all back side.
SUPPORT_0402 = [
    ("C15", "100nF", "+3V3", "GND", (33.0, 19.0)),   # IOVDD decoupling x6
    ("C16", "100nF", "+3V3", "GND", (43.0, 19.0)),
    ("C17", "100nF", "+3V3", "GND", (33.0, 29.0)),
    ("C18", "100nF", "+3V3", "GND", (43.0, 29.0)),
    ("C19", "100nF", "+3V3", "GND", (38.0, 18.0)),
    ("C20", "100nF", "+3V3", "GND", (38.0, 30.0)),
    ("C21", "1uF", "+3V3", "GND", (45.0, 30.0)),     # bulk near MCU
    ("C22", "100nF", "DVDD_1V1", "GND", (40.5, 30.0)),  # DVDD (core 1V1) x2
    ("C23", "100nF", "DVDD_1V1", "GND", (35.5, 18.0)),
    ("C24", "1uF", "VREG_VOUT", "GND", (41.0, 18.0)),   # core regulator out
    ("C25", "100nF", "+3V3", "GND", (44.0, 21.0)),   # ADC_AVDD / USB_VDD area
    ("C26", "100nF", "+3V3", "GND", (44.0, 27.0)),   # flash VCC
    ("C27", "100nF", "+3V3", "GND", (48.5, 19.5)),   # flash VCC at U2
    ("C28", "10uF", "+5V", "GND", (26.5, 13.0)),     # LDO input
    ("C29", "10uF", "+3V3", "GND", (31.5, 13.0)),    # LDO output
    ("C30", "15pF", "XTAL_IN", "GND", (31.0, 34.5)), # crystal load caps
    ("C31", "15pF", "XTAL_OUT_X", "GND", (35.0, 34.5)),
    ("C32", "10uF", "VBUS", "GND", (57.0, 5.0)),     # VBUS bulk
    ("C33", "100nF", "+3V3", "GND", (58.0, 37.0)),   # level shifter VCCA
    ("C34", "100nF", "+5V", "GND", (62.0, 37.0)),    # level shifter VCCB
    ("R10", "27R", "USB_DP_ESD", "USB_DP_MCU", (55.0, 12.0)),  # USB series
    ("R11", "27R", "USB_DM_ESD", "USB_DM_MCU", (55.0, 14.0)),
    ("R12", "5.1k", "USB_CC1", "GND", (60.0, 7.0)),  # CC pull-downs
    ("R13", "5.1k", "USB_CC2", "GND", (66.0, 7.0)),
    ("R14", "1k", "XTAL_OUT_R", "XTAL_OUT_X", (33.0, 35.5)),  # crystal series
    ("R15", "10k", "+3V3", "QSPI_SS_N", (48.5, 28.5)),  # flash CS pull-up
    ("R16", "1k", "QSPI_SS_N", "BOOTSEL_N", (40.0, 44.0)),  # BOOTSEL series
    ("R17", "10k", "+3V3", "RUN_N", (46.0, 44.0)),   # RUN pull-up
    ("R18", "5.1k", "VBUS", "VBUS_DETECT", (57.0, 16.0)),  # VBUS detect div
    ("R19", "10k", "VBUS_DETECT", "GND", (57.0, 18.0)),
    ("FB1", "600R_ferrite", "USB_SHIELD", "GND", (63.0, 8.5)),  # shield to GND
]
for ref, val, n1, n2, (x, y) in SUPPORT_0402:
    sym = "C" if ref.startswith("C") else "R"
    fp = "C_0402" if sym == "C" else "R_0402"
    comp(ref, val, sym, fp, {"1": n1, "2": n2}, (x, y, 0, "B.Cu"))

# LED_DATA goes through R9: rewire D1 DIN net
for c in COMPONENTS:
    if c["ref"] == "D1":
        c["pin_nets"]["4"] = "LED_DATA_IN"
for ref, val, n1, n2, (x, y) in PASSIVES:
    sym = "Ferrite" if ref == "FB1" else ("C" if ref.startswith("C") else "R")
    fp = "C_0603" if sym == "C" else "R_0603"
    layer = "F.Cu" if ref == "R8" else "B.Cu"
    comp(ref, val, sym, fp, {"1": n1, "2": n2}, (x, y, 0, layer))
comp("Q1", "AO3400A", "AO3400A", "SOT-23",
     {"1": "BL_GATE", "2": "GND", "3": "BL_K"}, (28.0, 44.0, 0, "B.Cu"))

SYMBOLS = {
    "RP2040": ("U", RP2040_PINS, "Raspberry Pi RP2040 QFN-56, integrated, Umiko-style"),
    "W25Q128": ("U", FLASH_PINS, "Winbond W25Q128JVPIQ 16MB QSPI flash WSON-8"),
    "LP5907": ("U", LDO_PINS, "TI LP5907SNX-3.3 LDO X2SON-4"),
    "USBLC6": ("U", ESD_PINS, "USBLC6-2P6 USB ESD SOT-666"),
    "LVC1T45": ("U", SHIFTER_PINS, "74LVC1T45 level shifter SOT-563, LED data 3V3 to 5V"),
    "USB_C": ("J", USB_PINS, "HRO TYPE-C-31-M-12 USB-C receptacle USB2.0"),
    "Crystal_2520": ("Y", XTAL_PINS, "12MHz crystal 2520 4-pin, GND pins 2 and 4"),
    "Polyfuse": ("F", [("1", "1"), ("2", "2")], "Bourns MF-FSMF050X-2 polyfuse 500mA 0603"),
    "Schottky": ("D", [("1", "K"), ("2", "A")], "PMEG2010BELD Schottky SOD-882D, pin1 K"),
    "Tact_Switch": ("SW", [("1", "1"), ("2", "2")], "4x4x1.5mm SMD tact, BOOTSEL or RESET"),
    "TestPoint": ("TP", [("1", "1")], "SWD test pad"),
    "DOGM128": ("DS", DOGM_PINS, "EA DOGM128-6 128x64 ST7565R LCD + amber backlight"),
    "EC11_Switch": ("ENC", ENC_PINS, "EC11 vertical encoder with push switch"),
    "MX_Switch": ("SW", [("1", "1"), ("2", "2")], "MX switch in Kailh hot-swap socket"),
    "SK6812MINI_E": ("D", LED_PINS, "SK6812MINI-E reverse-mount addressable RGB LED"),
    "LED": ("D", [("1", "A"), ("2", "K")], "LED 0603"),
    "Ferrite": ("FB", [("1", "1"), ("2", "2")], "Ferrite bead"),
    "R": ("R", [("1", "1"), ("2", "2")], "Resistor 0603 or 0402 per footprint"),
    "C": ("C", [("1", "1"), ("2", "2")], "Capacitor 0603 or 0402 per footprint"),
    "AO3400A": ("Q", [("1", "G"), ("2", "S"), ("3", "D")], "AO3400A N-MOSFET SOT-23"),
    "PWR_N": ("#PWR", [("1", "PWR")], "Power symbol, connection north"),
    "PWR_S": ("#PWR", [("1", "PWR")], "Power symbol, connection south"),
    "PWR_E": ("#PWR", [("1", "PWR")], "Power symbol, connection east"),
    "PWR_W": ("#PWR", [("1", "PWR")], "Power symbol, connection west"),
}

# ------------------------------------------------------------- symbol library
SYM_NLEFT = {"W25Q128_mir": 4}  # exact-mirror left counts (odd pin totals)

def symbol_geometry(pins, sym=None):
    """Return (half_w, half_h, {pin_number: (x, y, angle)}) in symbol coords (y up)."""
    # 2-pin R/C use the stock KiCad Device:R / Device:C body artwork (rotated
    # to horizontal pins, as KiCad places them), not a generic square box.
    # Pin endpoints stay at +/-5.08 (stock is +/-3.81; leads are drawn longer)
    # so the routed placement/stub tuning is untouched. Mirrored variants list
    # pins swapped, so pins[0] is always the west pin here.
    _base = (sym or "").removesuffix("_mir")
    if _base in ("R", "C") and len(pins) == 2:
        hw, hh = (2.54, 1.016) if _base == "R" else (0.762, 2.032)
        return hw, hh, {pins[0][0]: (-5.08, 0, 0), pins[1][0]: (5.08, 0, 180)}
    nl = SYM_NLEFT.get(sym, (len(pins) + 1) // 2) if sym else (len(pins) + 1) // 2
    left = pins[:nl]
    right = pins[nl:]
    rows = max(len(left), len(right), 2)
    half_h = (rows - 1) * 2.54 / 2 + 2.54 if rows > 2 else 2.54
    half_w = 2.54 if len(pins) <= 2 else (5.08 if len(pins) <= 6 else 7.62)
    pos = {}
    for i, (num, _name) in enumerate(left):
        pos[num] = (-half_w - 2.54, half_h - 2.54 - i * 2.54, 0)
    for i, (num, _name) in enumerate(right):
        pos[num] = (half_w + 2.54, half_h - 2.54 - i * 2.54, 180)
    return half_w, half_h, pos

# Pin electrical types that differ from the default (passive). Supply pins get
# real types so ERC can check power distribution instead of staying silent.
PIN_TYPES = {
    "USB_C": {"A4": "power_out", "A9": "power_out", "B4": "power_out",
              "B9": "power_out", "A1": "power_out", "A12": "power_out",
              "B1": "power_out", "B12": "power_out"},
    "LP5907": {"1": "power_out"},
}

# RP2040 symbol imported from the 0xCB library Umiko uses (LIB/symbols/
# 0xcb.kicad_sym, symbol RP2040), adapted: 6 hidden stacked power pins moved
# to free top-edge slots and unhidden, footprint default pointed at Yamabiko's.
# Pin NUMBERS are identical to the datasheet so the net map transfers untouched.
RP2040_DEF = (pathlib.Path(__file__).resolve().parent / "rp2040-0xcb.sym.inc").read_text()
RP2040_POS = {}
for _m in re.finditer(
        r'\(pin \S+ \S+ \(at ([\d.\-]+) ([\d.\-]+) (\d+)\)[^\n]*\n\s*'
        r'\(name "[^"]*"[^\n]*\n\s*\(number "([^"]+)"', RP2040_DEF):
    RP2040_POS[_m.group(4)] = (float(_m.group(1)), float(_m.group(2)), int(_m.group(3)))
assert len(RP2040_POS) == 57, f"RP2040 import has {len(RP2040_POS)} pins, want 57"
RP2040_HALF = (20.32, 44.45)  # pin extents, for text placement

# SK6812MINI-E symbol imported from the same 0xCB library (addressable RGB LED,
# VDD top / DOUT east / VSS bottom / DIN west). Pin NUMBERS match the datasheet
# so the net map transfers untouched; footprint default points at Yamabiko's.
SK6812_DEF = (pathlib.Path(__file__).resolve().parent / "sk6812-0xcb.sym.inc").read_text()
SK6812_POS = {}
for _m in re.finditer(
        r'\(pin \S+ \S+ \(at ([\d.\-]+) ([\d.\-]+) (\d+)\)[^\n]*\n\s*'
        r'\(name "[^"]*"[^\n]*\n\s*\(number "([^"]+)"', SK6812_DEF):
    SK6812_POS[_m.group(4)] = (float(_m.group(1)), float(_m.group(2)), int(_m.group(3)))
assert len(SK6812_POS) == 4, f"SK6812 import has {len(SK6812_POS)} pins, want 4"
SK6812_HALF = (5.08, 5.08)  # 10.16mm box, for text placement and body checks


def _mirror_sk6812_def():
    """Horizontally mirrored SK6812MINI-E def for the westward bottom ring row
    (DIN east, DOUT west): negate every x, flip E/W pin angles and text."""
    d = SK6812_DEF
    d = d.replace("(justify left", "(justify \x00L").replace(
        "(justify right", "(justify left").replace("(justify \x00L", "(justify right")
    out = []
    for _m in re.finditer(r'\(at (-?[\d.]+) (-?[\d.]+)( \d+)?\)|'
                          r'\(xy (-?[\d.]+) (-?[\d.]+)\)|'
                          r'\(center (-?[\d.]+) (-?[\d.]+)\)|'
                          r'\(start (-?[\d.]+) (-?[\d.]+)\)|'
                          r'\(end (-?[\d.]+) (-?[\d.]+)\)', d):
        out.append(_m)
    parts, last = [], 0
    for _m in out:
        parts.append(d[last:_m.start()])
        g = _m.groups()
        if g[0] is not None and g[2] is not None and g[2].strip():
            ang = {"0": "180", "180": "0"}.get(g[2].strip(), g[2].strip())
            parts.append(f"(at {fnum(-float(g[0]))} {g[1]} {ang})")
        elif g[0] is not None:
            parts.append(f"(at {fnum(-float(g[0]))} {g[1]})")
        elif g[3] is not None:
            parts.append(f"(xy {fnum(-float(g[3]))} {g[4]})")
        elif g[5] is not None:
            parts.append(f"(center {fnum(-float(g[5]))} {g[6]})")
        elif g[7] is not None:
            parts.append(f"(start {fnum(-float(g[7]))} {g[8]})")
        else:
            parts.append(f"(end {fnum(-float(g[9]))} {g[10]})")
        last = _m.end()
    parts.append(d[last:])
    d = "".join(parts)
    d = d.replace("SK6812MINI-E_0_0", "SK6812MINI_E_mir_0_0")
    d = d.replace("SK6812MINI-E_0_1", "SK6812MINI_E_mir_0_1")
    d = d.replace("SK6812MINI-E_1_1", "SK6812MINI_E_mir_1_1")
    return d

def symbol_def(name, prefix, pins, descr, footprint="", unit_base=None, sym=None):
    # Embedded schematic defs carry the lib prefix on the parent
    # ("yamabiko:RP2040") but KiCad requires unit children WITHOUT it
    # ("RP2040_0_1"), else load fails with "invalid symbol unit name prefix".
    ub = unit_base or name
    hw, hh, pos = symbol_geometry(pins, sym or name.split(":")[-1])
    _base = name.split(":")[-1].removesuffix("_mir")
    if _base in ("R", "C") and len(pins) == 2:
        # Stock KiCad Device:R / Device:C artwork (see symbol_geometry).
        _plen = 2.54 if _base == "R" else 4.318  # endpoint to body/plate edge
        _pins = []
        for num, _pname in pins:
            x, y, ang = pos[num]
            _pins.append(
                f'      (pin passive line (at {fnum(x)} {fnum(y)} {ang}) (length {_plen})\n'
                f'        (name "" (effects (font (size 1.27 1.27))))\n'
                f'        (number "{num}" (effects (font (size 1.27 1.27)))))')
        if _base == "R":
            _gfx = ('      (rectangle (start -2.54 1.016) (end 2.54 -1.016)\n'
                    '        (stroke (width 0.254) (type default)) (fill (type none)))')
        else:
            _gfx = ('      (polyline (pts (xy -0.762 -2.032) (xy -0.762 2.032))\n'
                    '        (stroke (width 0.508) (type default)) (fill (type none)))\n'
                    '      (polyline (pts (xy 0.762 -2.032) (xy 0.762 2.032))\n'
                    '        (stroke (width 0.508) (type default)) (fill (type none)))')
        return f'''  (symbol "{name}"
    (pin_names (offset 0.254))
    (exclude_from_sim no) (in_bom yes) (on_board yes)
    (property "Reference" "{prefix}" (at 0 {fnum(hh + 1.27)} 0)
      (effects (font (size 1.27 1.27))))
    (property "Value" "{ub}" (at 0 {fnum(-hh - 1.27)} 0)
      (effects (font (size 1.27 1.27))))
    (property "Footprint" "{footprint}" (at 0 0 0)
      (effects (font (size 1.27 1.27)) (hide yes)))
    (property "Datasheet" "" (at 0 0 0)
      (effects (font (size 1.27 1.27)) (hide yes)))
    (property "Description" "{descr}" (at 0 0 0)
      (effects (font (size 1.27 1.27)) (hide yes)))
    (symbol "{ub}_0_1"
{_gfx})
    (symbol "{ub}_1_1"
{chr(10).join(_pins)}))'''
    # Proper artwork for non-IC parts (stock KiCad glyphs, pin geometry
    # unchanged): switches, LED/diode, fuse/ferrite, crystal, testpoint,
    # MOSFET, addressable LED, encoder. ICs/modules keep the standard box.
    _STROKE = '(stroke (width 0.254) (type default)) (fill (type none))'
    _ARTWORK = {
        "MX_Switch": (
            f'      (circle (center -1.27 0) (radius 0.635)\n        {_STROKE})\n'
            f'      (circle (center 1.27 0) (radius 0.635)\n        {_STROKE})\n'
            f'      (polyline (pts (xy -1.27 0) (xy 1.27 1.524))\n        {_STROKE})'),
        "Tact_Switch": (
            f'      (circle (center -1.27 0) (radius 0.635)\n        {_STROKE})\n'
            f'      (circle (center 1.27 0) (radius 0.635)\n        {_STROKE})\n'
            f'      (polyline (pts (xy -1.27 1.016) (xy 1.27 1.016))\n        {_STROKE})\n'
            f'      (polyline (pts (xy 0 1.016) (xy 0 1.905))\n        {_STROKE})\n'
            f'      (polyline (pts (xy -1.016 1.905) (xy 1.016 1.905))\n        {_STROKE})'),
        "LED": (
            f'      (polyline (pts (xy -1.27 -1.905) (xy -1.27 1.905) (xy 1.27 0) (xy -1.27 -1.905))\n        {_STROKE})\n'
            f'      (polyline (pts (xy 1.27 -1.905) (xy 1.27 1.905))\n        {_STROKE})\n'
            f'      (polyline (pts (xy -0.254 1.651) (xy 1.016 2.54))\n        {_STROKE})\n'
            f'      (polyline (pts (xy -1.524 1.651) (xy -0.254 2.54))\n        {_STROKE})'),
        "Polyfuse": (
            f'      (rectangle (start -2.54 1.016) (end 2.54 -1.016)\n        {_STROKE})\n'
            f'      (polyline (pts (xy -2.54 0) (xy 2.54 0))\n        {_STROKE})'),
        "Ferrite": (
            '      (rectangle (start -2.54 1.016) (end 2.54 -1.016)\n'
            '        (stroke (width 0.254) (type default)) (fill (type background)))\n'
            f'      (polyline (pts (xy -0.847 -1.016) (xy -0.847 1.016))\n        {_STROKE})\n'
            f'      (polyline (pts (xy 0.847 -1.016) (xy 0.847 1.016))\n        {_STROKE})'),
        "TestPoint": (
            f'      (polyline (pts (xy -2.54 0) (xy -1.27 0))\n        {_STROKE})\n'
            f'      (circle (center 0 0) (radius 1.27)\n        {_STROKE})\n'
            f'      (circle (center 0 0) (radius 0.318)\n        {_STROKE})'),
        "Crystal_2520": (
            f'      (rectangle (start -1.016 2.54) (end 1.016 -2.54)\n        {_STROKE})\n'
            f'      (polyline (pts (xy -1.778 -2.54) (xy -1.778 2.54))\n        {_STROKE})\n'
            f'      (polyline (pts (xy 1.778 -2.54) (xy 1.778 2.54))\n        {_STROKE})\n'
            f'      (polyline (pts (xy -2.54 0) (xy -1.778 0))\n        {_STROKE})\n'
            f'      (polyline (pts (xy 1.778 0) (xy 2.54 0))\n        {_STROKE})\n'
            f'      (polyline (pts (xy -2.54 -2.54) (xy -1.778 -2.54))\n        {_STROKE})\n'
            f'      (polyline (pts (xy 1.778 -2.54) (xy 2.54 -2.54))\n        {_STROKE})'),
        "AO3400A": (
            f'      (polyline (pts (xy -2.54 0) (xy -1.27 0))\n        {_STROKE})\n'
            f'      (polyline (pts (xy -1.27 -1.27) (xy -1.27 1.27))\n        {_STROKE})\n'
            '      (polyline (pts (xy 0.508 -2.032) (xy 0.508 2.032))\n'
            '        (stroke (width 0.508) (type default)) (fill (type none)))\n'
            f'      (polyline (pts (xy 0.508 1.27) (xy 2.54 1.27) (xy 2.54 0))\n        {_STROKE})\n'
            f'      (polyline (pts (xy 0.508 -1.27) (xy -2.54 -2.54))\n        {_STROKE})\n'
            f'      (polyline (pts (xy -1.016 -1.778) (xy -0.254 -1.524) (xy -0.889 -1.016) (xy -1.016 -1.778))\n        {_STROKE})'),
        "EC11_Switch": (
            '      (rectangle (start -5.08 5.08) (end 5.08 -5.08)\n'
            '        (stroke (width 0.254) (type default)) (fill (type background)))\n'
            f'      (circle (center 0 0) (radius 2.032)\n        {_STROKE})\n'
            f'      (polyline (pts (xy 3.048 0) (xy 5.08 2.032))\n        {_STROKE})'),
    }
    if _base == "Schottky":
        _d = 1 if pins[0][1] == "A" else -1  # triangle points at the K pin
        _ARTWORK["Schottky"] = (
            f'      (polyline (pts (xy {fnum(-_d * 1.27)} -1.905) (xy {fnum(-_d * 1.27)} 1.905) (xy {fnum(_d * 1.27)} 0) (xy {fnum(-_d * 1.27)} -1.905))\n        {_STROKE})\n'
            f'      (polyline (pts (xy {fnum(_d * 1.27)} -1.905) (xy {fnum(_d * 1.27)} 1.905))\n        {_STROKE})\n'
            f'      (polyline (pts (xy {fnum(_d * 1.27)} 1.905) (xy {fnum(_d * 1.905)} 1.397))\n        {_STROKE})\n'
            f'      (polyline (pts (xy {fnum(_d * 1.27)} -1.905) (xy {fnum(_d * 1.905)} -1.397))\n        {_STROKE})')
    pin_lines = []
    ptypes = PIN_TYPES.get(name.split(":")[-1].removesuffix("_mir"), {})
    for num, pname in pins:
        x, y, ang = pos[num]
        ptype = ptypes.get(num, "passive")
        pin_lines.append(
            f'      (pin {ptype} line (at {fnum(x)} {fnum(y)} {ang}) (length 2.54)\n'
            f'        (name "{pname}" (effects (font (size 1.27 1.27))))\n'
            f'        (number "{num}" (effects (font (size 1.27 1.27)))))')
    return f'''  (symbol "{name}"
    (pin_names (offset 0.254))
    (exclude_from_sim no) (in_bom yes) (on_board yes)
    (property "Reference" "{prefix}" (at 0 {fnum(hh + 1.27)} 0)
      (effects (font (size 1.27 1.27))))
    (property "Value" "{ub}" (at 0 {fnum(-hh - 1.27)} 0)
      (effects (font (size 1.27 1.27))))
    (property "Footprint" "{footprint}" (at 0 0 0)
      (effects (font (size 1.27 1.27)) (hide yes)))
    (property "Datasheet" "" (at 0 0 0)
      (effects (font (size 1.27 1.27)) (hide yes)))
    (property "Description" "{descr}" (at 0 0 0)
      (effects (font (size 1.27 1.27)) (hide yes)))
    (symbol "{ub}_0_1"
{_ARTWORK.get(_base, f'      (rectangle (start {fnum(-hw)} {fnum(hh)}) (end {fnum(hw)} {fnum(-hh)})' + chr(10) + '        (stroke (width 0.254) (type default)) (fill (type background)))')})
    (symbol "{ub}_1_1"
{chr(10).join(pin_lines)}))'''

FP_FOR_SYMBOL = {}
for c in COMPONENTS:
    FP_FOR_SYMBOL.setdefault(c["symbol"], f'yamabiko:{c["footprint"]}')

def power_def(name, flip):
    """Ground (flip=False, connection on top) or VCC (flip=True, on bottom)."""
    s = -1 if flip else 1
    return f'''  (symbol "{name}" (power) (pin_numbers (hide yes))
    (pin_names (offset 0) (hide yes))
    (exclude_from_sim no) (in_bom no) (on_board no)
    (property "Reference" "#PWR" (at 0 {fnum(3.81 * s)} 0)
      (effects (font (size 1.27 1.27)) (hide yes)))
    (property "Value" "{name}" (at 0 {fnum(-3.81 * s)} 0)
      (effects (font (size 1.27 1.27))))
    (property "Footprint" "" (at 0 0 0)
      (effects (font (size 1.27 1.27)) (hide yes)))
    (property "Datasheet" "" (at 0 0 0)
      (effects (font (size 1.27 1.27)) (hide yes)))
    (property "Description" "" (at 0 0 0)
      (effects (font (size 1.27 1.27)) (hide yes)))
    (symbol "{name}_0_1"
      (polyline (pts (xy 0 {fnum(2.54 * s)}) (xy 0 0))
        (stroke (width 0.254) (type default)) (fill (type none)))
      (polyline (pts (xy -2.54 0) (xy 2.54 0) (xy 0 {fnum(-2.54 * s)}) (xy -2.54 0))
        (stroke (width 0.254) (type default)) (fill (type none))))
    (symbol "{name}_1_1"
      (pin power_in line (at 0 {fnum(2.54 * s)} {90 if flip else 270}) (length 0)
        (name "PWR" (effects (font (size 1.27 1.27))))
        (number "1" (effects (font (size 1.27 1.27)))))))'''

def power_side_def(name, east):
    """Sideways power symbol: connection on the east/west edge, body inward."""
    s = 1 if east else -1
    return f'''  (symbol "{name}" (power) (pin_numbers (hide yes))
    (pin_names (offset 0) (hide yes))
    (exclude_from_sim no) (in_bom no) (on_board no)
    (property "Reference" "#PWR" (at {fnum(3.81 * s)} 0 0)
      (effects (font (size 1.27 1.27)) (hide yes)))
    (property "Value" "{name}" (at {fnum(-3.81 * s)} 0 0)
      (effects (font (size 1.27 1.27))))
    (property "Footprint" "" (at 0 0 0)
      (effects (font (size 1.27 1.27)) (hide yes)))
    (property "Datasheet" "" (at 0 0 0)
      (effects (font (size 1.27 1.27)) (hide yes)))
    (property "Description" "" (at 0 0 0)
      (effects (font (size 1.27 1.27)) (hide yes)))
    (symbol "{name}_0_1"
      (polyline (pts (xy {fnum(2.54 * s)} 0) (xy 0 0))
        (stroke (width 0.254) (type default)) (fill (type none)))
      (polyline (pts (xy 0 -2.54) (xy 0 2.54) (xy {fnum(-2.54 * s)} 0) (xy 0 -2.54))
        (stroke (width 0.254) (type default)) (fill (type none))))
    (symbol "{name}_1_1"
      (pin power_in line (at {fnum(2.54 * s)} 0 {180 if east else 0}) (length 0)
        (name "PWR" (effects (font (size 1.27 1.27))))
        (number "1" (effects (font (size 1.27 1.27)))))))'''

def write_symbol_lib():
    defs = []
    for name, (prefix, pins, descr) in SYMBOLS.items():
        if name == "RP2040":
            defs.append(RP2040_DEF)
        elif name == "PWR_N":
            defs.append(power_def("PWR_N", False))
        elif name == "PWR_S":
            defs.append(power_def("PWR_S", True))
        elif name == "PWR_E":
            defs.append(power_side_def("PWR_E", True))
        elif name == "PWR_W":
            defs.append(power_side_def(name, False))
        else:
            fp = FP_FOR_SYMBOL.get(name, FP_FOR_SYMBOL.get(name.removesuffix("_mir"), ""))
            defs.append(symbol_def(name, prefix, pins, descr, fp))
    text = ('(kicad_symbol_lib\n  (version 20231120)\n  (generator "yamabiko-generator")\n'
            + "\n".join(defs) + "\n)\n")
    (LIB / "yamabiko.kicad_sym").write_text(text)

# ------------------------------------------------------------------ schematic
# Wired schematic: functional placement on the 2.54mm grid, explicit wires for
# signal nets, power symbols for supply nets, no-connect flags on single pins.
# Sheet coords below are millimeters, y down, all 2.54 multiples.
POWER_NETS = {"GND", "+3V3", "+5V", "VBUS", "DVDD_1V1", "VREG_VOUT"}

SCH_POS = {
    "U1": (190.5, 152.4),
    # left cluster: crystal, USB, ESD, flash, BOOTSEL, RUN, VREG, SWD
    "R14": (157.48, 154.94), "Y1": (139.7, 149.86),
    "C30": (157.48, 144.78), "C31": (139.7, 162.56),
    "R17": (157.48, 125.73), "SW7": (157.48, 132.08),
    "C24": (147.32, 113.03), "C22": (177.8, 105.41), "C23": (165.1, 105.41),
    "J1": (68.58, 144.78), "U4": (106.68, 144.78),
    "R10": (132.08, 139.7), "R11": (132.08, 144.78),
    "R12": (96.52, 152.4), "R13": (96.52, 157.48),
    "FB1": (40.64, 152.4), "F1": (99.06, 134.62), "D18": (116.84, 134.62),
    "U2": (119.38, 185.42), "R15": (147.32, 195.58), "R16": (162.56, 187.96),
    "SW6": (149.86, 182.88), "C26": (81.28, 185.42), "C27": (134.62, 193.04),
    "TP1": (144.78, 157.48), "TP2": (157.48, 162.56),
    "TP3": (172.72, 213.36), "TP4": (182.88, 213.36),
    # right cluster: display + charge pump + backlight
    "DS1": (251.46, 106.68),
    "C1": (218.44, 104.14), "C2": (218.44, 101.6), "C3": (218.44, 111.76),
    "C4": (228.6, 96.52),
    "C5": (218.44, 82.55), "C6": (218.44, 85.09), "C7": (218.44, 87.63),
    "C8": (218.44, 90.17), "C9": (218.44, 92.71),
    "R6": (233.68, 135.89), "R7": (233.68, 140.97),
    "R1": (284.48, 82.55), "R2": (284.48, 85.09), "R3": (284.48, 87.63),
    "Q1": (289.56, 128.27), "R4": (274.32, 128.27), "R5": (274.32, 132.08),
    # right cluster: encoder, keys, shifter, ring feed, mic LED, VBUS sense
    "ENC1": (251.46, 149.86),
    "SW1": (292.1, 153.67), "SW2": (292.1, 158.75), "SW3": (292.1, 166.37),
    "SW4": (292.1, 185.42), "SW5": (287.02, 187.96),
    "R8": (259.08, 193.04), "D17": (279.4, 193.04),
    "R18": (259.08, 161.29), "R19": (269.24, 171.45),
    "U5": (246.38, 172.72), "R9": (266.7, 175.26),
    # IOVDD decoupling bank (+3V3, 6x100n + 1u bulk + ADC/USB 100n), Umiko-style:
    # one row just north of U1's top edge (~18 off the pins), 12.7 pitch, so
    # each cap sits by the rail it decouples instead of 50 away in the bulk row
    "C21": (109.22, 90.17), "C15": (121.92, 90.17), "C16": (134.62, 90.17),
    "C17": (147.32, 90.17), "C18": (160.02, 90.17), "C19": (172.72, 90.17),
    "C20": (185.42, 90.17), "C25": (198.12, 90.17),
    "C10": (162.56, 77.47), "C11": (182.88, 77.47),
    "C28": (223.52, 77.47), "C29": (243.84, 77.47), "C12": (264.16, 77.47),
    "C13": (284.48, 77.47), "C14": (304.8, 77.47), "C34": (325.12, 77.47),
    # C32 VBUS bulk sits with its USB/fuse feed (J1/F1), not in the C-row
    "C32": (99.06, 129.54),
    # C33 decoupling for U5 VCCA sits with its load, not in the C-row above
    "C33": (238.76, 167.64),
    "U3": (134.62, 77.47),
}
# LED ring chain snakes along two straight rows (top row eastward D1-D8,
# bottom row westward D9-D16) so every hop is short and axis-clean
for _i in range(1, 9):
    SCH_POS[f"D{_i}"] = (300.0 + (_i - 1) * 22.86, 190.5)
for _i in range(9, 17):
    SCH_POS[f"D{_i}"] = (424.46 - (_i - 9) * 22.86, 208.28)

# refs drawn mirrored (pin sides swapped) so signals face their partners.
# KiCad instances cannot mirror, so mirrored refs use dedicated symbol defs
# (base name + "_mir") with swapped pin halves. Same pin numbers, same nets.
MIRROR = {"R14", "C30", "C24", "U4", "FB1", "D18", "U2", "C4", "C5", "C6",
          "C7", "C8", "C9", "R1", "R2", "R3", "R5", "R6", "R7", "R16",
          } | {f"D{i}" for i in range(9, 17)}
_COMP_BY_REF = {c["ref"]: c for c in COMPONENTS}
for _ref in sorted(MIRROR):
    _base = _COMP_BY_REF[_ref]["symbol"]
    if f"{_base}_mir" not in SYMBOLS:
        _prefix, _pins, _descr = SYMBOLS[_base]
        _half = (len(_pins) + 1) // 2
        SYMBOLS[f"{_base}_mir"] = (_prefix, _pins[_half:] + _pins[:_half],
                                   _descr + " (mirrored)")

def sch_symbol(ref):
    base = _COMP_BY_REF[ref]["symbol"]
    return base + "_mir" if ref in MIRROR else base

# per-pin routing stub lengths (default 5.08): DS1's west approach corridor
# would otherwise stack every net's corner on x=236.22, so its left pins cycle
# across three channels.
ROUTE_STUB = {}
for _i, (_num, _name) in enumerate(DOGM_PINS[:20]):
    ROUTE_STUB[("DS1", _num)] = (5.08, 10.16, 15.24)[_i % 3]
ROUTE_STUB[("R16", "1")] = 2.54  # hug U1's west edge up to QSPI_SS_N
ROUTE_STUB[("U1", "51")] = 10.16  # split QSPI_SD3 corner from QSPI_SD2's (165.1, 185.42)
ROUTE_STUB[("J1", "B6")] = 10.16  # split USB_DP corner from USB_DM's (83.82, 147.32)
ROUTE_STUB[("ENC1", "1")] = 15.24  # keep ENC_A west of R7's body
ROUTE_STUB[("U5", "3")] = 12.7  # keep LED_DATA west of R7's body
ROUTE_STUB[("C4", "1")] = 10.16  # keep VOUT east of DS1-34's stub end
ROUTE_STUB[("D1", "4")] = 10.16  # keep LED_DATA_IN west of D1.3/SW4

# detour points for legs that cannot run directly; each is tried in every
# chain slot and kept where it adds the least length
NET_VIAS = {
    "ENC_PUSH": [(220.98, 146.05), (220.98, 157.48)],
    "KEY_PREV": [(228.6, 148.59), (228.6, 158.75), (279.4, 158.75)],
    "KEY_PLAY": [(233.68, 151.13), (233.68, 158.75)],
    "KEY_NEXT": [(238.76, 158.75), (281.94, 161.29)],
    "LED_DATA": [(243.84, 138.43)],
    "QSPI_SCLK": [(104.14, 167.64)],
    "QSPI_SD3": [(101.6, 170.18)],
    "BL_K": [(284.48, 137.16)],
    "LCD_RST": [(231.14, 123.19)],
    "LCD_CS": [(220.98, 120.65), (243.84, 133.35), (243.84, 130.81)],
    "LCD_SI": [(226.06, 115.57)],
    "BL_PWM": [(231.14, 143.51), (269.24, 143.51)],
    "LCD_CAP1P": [(213.36, 109.22)],
    "LCD_CAP2P": [(213.36, 99.06)],
    "LCD_SCL": [(220.98, 107.95), (228.6, 113.03)],
    "LCD_CAP3P": [(213.36, 114.3), (218.44, 114.3)],
    "LED_DATA_IN": [(271.78, 205.74)],
}

# power-stub overrides: (ref, pin) -> ("straight", length) | ("L", out, tdir, tlen)
# default is a straight 7.62 stub into the facing-appropriate power symbol.
STUBS = {
    ("J1", "A4"): ("straight", 12.7), ("J1", "A9"): ("straight", 17.78),
    ("J1", "B1"): ("straight", 12.7), ("J1", "B9"): ("straight", 12.7),
    ("DS1", "33"): ("straight", 10.16),
    ("DS1", "35"): ("L", 17.78, (0, 1), 0),
    ("C4", "2"): ("L", 2.54, (0, 1), 5.08),
    ("C6", "2"): ("straight", 12.7), ("C8", "2"): ("straight", 12.7),
    ("R2", "1"): ("L", 17.78, (0, -1), 15.24),  # up to the east +5V rail
    ("R3", "1"): ("L", 12.7, (0, -1), 17.78),  # up to the east +5V rail
    ("R6", "1"): ("straight", 7.62), ("R7", "1"): ("L", 0, (0, -1), 22.86),
    ("Q1", "2"): ("L", 5.08, (0, -1), 5.08),
    ("R5", "2"): ("straight", 2.54),
    ("C31", "2"): ("L", 5.08, (0, 1), 10.16),
    ("F1", "1"): ("L", 2.54, (0, -1), 5.08),
    ("SW6", "1"): ("straight", 22.86),
    ("C27", "1"): ("L", 2.54, (0, 1), 5.08),
    ("U2", "9"): ("L", 2.54, (0, 1), 5.08),
    ("R19", "2"): ("L", 2.54, (0, -1), 5.08),
    ("TP4", "1"): ("L", 2.54, (0, -1), 5.08),
    ("C23", "2"): ("L", 0, (0, 1), 5.08),
    ("C22", "2"): ("L", 0, (0, 1), 12.7),
    ("U5", "6"): ("L", 0, (0, 1), 5.08),
    ("SW5", "2"): ("straight", 7.62), ("SW6", "1"): ("L", 5.08, (0, 1), 5.08),
    ("C22", "1"): ("L", 0, (0, 1), 5.08),
    ("C23", "1"): ("L", 5.08, (0, -1), 5.08),
    ("C8", "2"): ("straight", 7.62),
}
for _r in ("C10", "C11", "C12", "C13", "C14", "C15", "C16", "C17", "C18",
           "C19", "C20", "C21", "C25", "C26", "C27", "C28", "C29", "C32", "C33", "C34"):
    assert _r in SCH_POS, f"no schematic position for {_r}"
    STUBS[(_r, "1")] = ("L", 2.54, (0, -1), 5.08)
    STUBS[(_r, "2")] = ("L", 2.54, (0, 1), 5.08)
for _p, _d in (("1", (0, -1)), ("2", (0, 1)), ("3", (0, -1)), ("4", (0, -1)), ("5", (0, 1))):
    STUBS[("U3", _p)] = ("L", 5.08, _d, 5.08)
STUBS[("U3", "1")] = ("L", 5.08, (0, -1), 2.54)  # land on the west +3V3 rail
STUBS[("U3", "3")] = ("L", 7.62, (0, -1), 10.16)  # reach the east +5V rail level
STUBS[("R1", "1")] = ("L", 12.7, (0, -1), 12.7)  # up to the east +5V rail, no solo PWR
STUBS[("C27", "2")] = ("L", 5.08, (0, 1), 5.08)  # clear R15.1's x=142.24
# DVDD_1V1 rail (U1 core + C22/C23) rides y=102.87, clear of the bank GND bus
STUBS[("U1", "23")] = ("straight", 5.08)
STUBS[("U1", "50")] = ("straight", 5.08)
STUBS[("C23", "1")] = ("L", 5.08, (0, -1), 2.54)  # join the DVDD rail level
STUBS[("C22", "1")] = ("L", 0, (0, -1), 2.54)  # straight up onto the DVDD rail
# DVDD-area GND rail (C22/C23/C24) rides y=110.49, south of the caps' bodies
STUBS[("C22", "2")] = ("L", 0, (0, 1), 5.08)  # straight down onto the GND rail
STUBS[("C24", "2")] = ("L", 7.62, (0, -1), 2.54)  # west then up; jogs back south
# flash +3V3 rail (U2 VCC + C26) rides y=180.34, north of both bodies
STUBS[("U2", "8")] = ("L", 2.54, (0, -1), 5.08)
# flash GND rail (U2 GND_EP + C26) rides y=190.5, south of C26's body
STUBS[("U2", "9")] = ("L", 2.54, (0, 1), 2.54)
# east +5V rail rides 2.54 north of the west +3V3 rail so both stay clean
for _r in ("C28", "C12", "C13", "C14", "C34"):
    STUBS[(_r, "1")] = ("L", 2.54, (0, -1), 7.62)  # +5V north to y=69.85
# west GND rail sits south at y=82.55, clear of the C-row bodies
for _r in ("C10", "C11"):
    STUBS[(_r, "2")] = ("L", 2.54, (0, 1), 5.08)  # GND south to y=82.55
# east GND rail sits at y=80.01, 2.54 north of R1's row so nothing overlaps
# (C32 lives with F1 now and keeps a local GND PWR instead)
for _r in ("C28", "C29", "C12", "C13", "C14", "C34"):
    STUBS[(_r, "2")] = ("L", 2.54, (0, 1), 2.54)  # GND south to y=80.01
# C32 GND heads north, clear of the F1/D18 VBUS_FUSED through-wire to its south
STUBS[("C32", "2")] = ("L", 2.54, (0, -1), 5.08)
STUBS[("ENC1", "5")] = ("straight", 2.54)  # keep PWR east of ENC_PUSH's x=264.16
STUBS[("ENC1", "6")] = ("straight", 2.54)  # keep PWR east of ENC_PUSH's x=264.16
STUBS[("ENC1", "2")] = ("straight", 2.54)  # keep PWR east of ENC_B's x=238.76
# IOVDD bank (C15-C21, C25): 12.7 pitch leaves only 2.54 between neighbours,
# exactly the out-leg length, so stubs land on the next cap's pin (short).
# Turn-in-place instead: no sideways legs, nothing to coincide. The +3V3
# rail rides the C-row ground bodies north edge (graze, not through).
for _r in ("C15", "C16", "C17", "C18", "C19", "C20", "C21", "C25"):
    STUBS[(_r, "1")] = ("L", 0, (0, -1), 2.54)  # +3V3 straight up
    STUBS[(_r, "2")] = ("L", 0, (0, 1), 5.08)  # GND straight down
# C10/C11 west GND rail sits at y=82.55 (set above); C33 lives with U5 now,
# its GND stub runs straight south, clear of U5/R18/R19
STUBS[("C33", "2")] = ("L", 0, (0, 1), 5.08)  # straight south, clear of U5/R18/R19
# uniform-orientation (GND down / rails up) stub retunes: move the symbol
# body off wires it now sits on
STUBS[("J1", "A1")] = ("L", 5.08, (0, -1), 5.08)   # body north, clear of VBUS row
STUBS[("U1", "45")] = ("L", 10.16, (0, 1), 7.62)   # VREG body west of R17.2 pin
STUBS[("U1", "19")] = ("L", 10.16, (0, 1), 5.08)   # GND body south of QSPI_SS_N
STUBS[("R18", "1")] = ("L", 2.54, (0, 1), 7.62)    # VBUS body south, east edge of U5
STUBS[("U5", "2")] = ("L", 5.08, (0, 1), 7.62)     # GND body south of LED_DATA
STUBS[("U2", "8")] = ("L", 2.54, (0, -1), 5.08)  # up onto the flash +3V3 rail
STUBS[("U4", "2")] = ("L", 2.54, (0, -1), 7.62)    # GND body north-west of U4
STUBS[("D17", "2")] = ("L", 5.08, (0, -1), 7.62)   # GND body north, clear of LED_DATA_IN
# Ring LEDs use the imported 0xCB symbol: VDD faces north, VSS faces south,
# so short straight stubs head straight away from the E/W chain. (The old
# E/W-facing generic box needed the elbow overrides this replaces.)
# Bottom-row VDD stubs run long (7.62): their bodies would otherwise sit on
# the y=193.04 MIC/chain corridor (R8/D17 row).
for _i in range(1, 9):
    STUBS[(f"D{_i}", "1")] = ("straight", 5.08)  # VDD, north, clear of chain
    STUBS[(f"D{_i}", "3")] = ("straight", 0)  # VSS sits on the rail: no stub
for _i in range(9, 17):
    # VDD, short north stub: the 5.08-tall body fits between the y=193.04
    # MIC/R8 corridor below and the D-box above (longer stubs park the body
    # on the corridor or the top-row chain instead)
    STUBS[(f"D{_i}", "1")] = ("straight", 0)  # VDD sits on the rail: no stub
    STUBS[(f"D{_i}", "3")] = ("straight", 5.08)  # VSS, south, clear of chain

# sheet leave-directions by pin angle (y down): W, E, N, S
LEAVE = {0: (-1, 0), 180: (1, 0), 270: (0, -1), 90: (0, 1)}

def sch_pin(ref, num):
    """Sheet (x, y, dx, dy) for a pin: position + wire leave-direction."""
    x0, y0 = SCH_POS[ref]
    sym = sch_symbol(ref)
    if sym == "RP2040":
        px, py, ang = RP2040_POS[num]
    elif sym in ("SK6812MINI_E", "SK6812MINI_E_mir"):
        px, py, ang = SK6812_POS[num]
        if sym.endswith("_mir"):
            px = -px
            ang = {0: 180, 180: 0}.get(ang, ang)
    else:
        _hw, _hh, pos = symbol_geometry(SYMBOLS[sym][1], sym)
        px, py, ang = pos[num]
    dx, dy = LEAVE[ang]
    return (x0 + px, y0 - py, dx, dy)

def sch_body(ref):
    """Symbol body rect (xmin, ymin, xmax, ymax) on sheet, for routing cost."""
    x0, y0 = SCH_POS[ref]
    sym = sch_symbol(ref)
    if sym == "RP2040":
        hw, hh = RP2040_HALF
    elif sym in ("SK6812MINI_E", "SK6812MINI_E_mir"):
        hw, hh = SK6812_HALF
    else:
        hw, hh, _pos = symbol_geometry(SYMBOLS[sym][1], sym)
    return (x0 - hw, y0 - hh, x0 + hw, y0 + hh)

def _eq(a, b):
    return abs(a[0] - b[0]) < 1e-6 and abs(a[1] - b[1]) < 1e-6

def _rk(p):
    return (round(p[0], 3), round(p[1], 3))

def _dedup(pts):
    out = []
    for p in pts:
        if not out or not _eq(p, out[-1]):
            out.append(p)
    res = []
    for p in out:
        res.append(p)
        while len(res) >= 3:
            (x1, y1), (x2, y2), (x3, y3) = res[-3], res[-2], res[-1]
            if (abs(x1 - x2) < 1e-9 and abs(x2 - x3) < 1e-9) or \
               (abs(y1 - y2) < 1e-9 and abs(y2 - y3) < 1e-9):
                del res[-2]
            else:
                break
    return res

# epsilon for strict-interior tests: exact edge touches are legal grazes and
# float dust is ~1e-14, while real violations span millimeters
_GEOM_EPS = 1e-3

def _on_interior(p, a, b):
    (x, y), (x1, y1), (x2, y2) = p, a, b
    if abs(x1 - x2) < 1e-9:  # vertical
        return abs(x - x1) < _GEOM_EPS and min(y1, y2) + _GEOM_EPS < y < max(y1, y2) - _GEOM_EPS
    if abs(y1 - y2) < 1e-9:  # horizontal
        return abs(y - y1) < _GEOM_EPS and min(x1, x2) + _GEOM_EPS < x < max(x1, x2) - _GEOM_EPS
    return False

def _cross(a, b, c, d):
    if _eq(a, c) or _eq(a, d) or _eq(b, c) or _eq(b, d):
        return False
    return _on_interior(a, c, d) or _on_interior(b, c, d) or \
        _on_interior(c, a, b) or _on_interior(d, a, b)

def _seg_len(poly):
    return sum(abs(poly[i + 1][0] - poly[i][0]) + abs(poly[i + 1][1] - poly[i][1])
               for i in range(len(poly) - 1))

class _Router:
    """Routes L-legs, picking the candidate with the fewest violations."""

    def __init__(self, bodies, ref_nets, pinmap):
        self.bodies = bodies    # ref -> rect, incl. PWR symbols
        self.ref_nets = ref_nets
        self.pinmap = pinmap  # (x, y) -> net, all pins incl. PWR
        self.segs = []        # routed ((x,y),(x,y), net)
        self.vertmap = {}     # routed vertex -> net

    def cost(self, poly, net):
        total = _seg_len(poly) * 0.1
        for v in poly[1:-1]:
            rk = _rk(v)
            if rk in self.vertmap and self.vertmap[rk] != net:
                total += 10000
            if rk in self.pinmap and self.pinmap[rk] != net:
                total += 10000
        for i in range(len(poly) - 1):
            a, b = poly[i], poly[i + 1]
            approach = (i == 0 or i == len(poly) - 2)
            for ref, (bx1, by1, bx2, by2) in self.bodies.items():
                own = net in self.ref_nets.get(ref, set())
                if abs(a[1] - b[1]) < 1e-9:
                    if by1 + _GEOM_EPS < a[1] < by2 - _GEOM_EPS:
                        ix = min(max(a[0], b[0]), bx2) - max(min(a[0], b[0]), bx1)
                        if ix > _GEOM_EPS:
                            total += 0 if (own and approach) else 5000
                else:
                    if bx1 + _GEOM_EPS < a[0] < bx2 - _GEOM_EPS:
                        iy = min(max(a[1], b[1]), by2) - max(min(a[1], b[1]), by1)
                        if iy > _GEOM_EPS:
                            total += 0 if (own and approach) else 5000
            for (c, d, _n) in self.segs:
                if _cross(a, b, c, d):
                    total += 5
            for v, vn in self.vertmap.items():
                if vn != net and _on_interior(v, a, b):
                    total += 500
            for p, pn in self.pinmap.items():
                if pn != net and _on_interior(p, a, b):
                    total += 10000
                elif pn == net and _on_interior(p, a, b):
                    total += 500
        return total

    def _dirty(self, poly, net):
        """True if the poly touches foreign pins (vertex or interior): those
        become shorts or pin-on-wire errors, so they are hard to avoid."""
        for v in poly[1:-1]:
            rk = _rk(v)
            if rk in self.vertmap and self.vertmap[rk] != net:
                return True
            if rk in self.pinmap and self.pinmap[rk] != net:
                return True
        for i in range(len(poly) - 1):
            a, b = poly[i], poly[i + 1]
            for p, pn in self.pinmap.items():
                if pn != net and _on_interior(p, a, b):
                    return True
            for v, vn in self.vertmap.items():
                if vn != net and _on_interior(v, a, b):
                    return True
        return False

    def leg(self, A, B, da, db, net, sa=5.08, sb=5.08):
        if _eq(A, B):
            return [A]
        P1 = (A[0] + da[0] * sa, A[1] + da[1] * sa) if da else A
        P2 = (B[0] + db[0] * sb, B[1] + db[1] * sb) if db else B
        cands = [(_dedup([A, P1, (P2[0], P1[1]), P2, B]), -2),
                 (_dedup([A, P1, (P1[0], P2[1]), P2, B]), -2),
                 (_dedup([A, (B[0], A[1]), B]), 0),
                 (_dedup([A, (A[0], B[1]), B]), 0)]
        clean = [c for c in cands if not self._dirty(c[0], net)]
        pool = clean or cands
        if not clean:
            print(f"WARN {net}: no clean route for "
                  f"{[(round(x,2),round(y,2)) for x,y in [A, B]]}")
        best, best_c = pool[0][0], None
        for poly, bonus in pool:
            c = self.cost(poly, net) + bonus
            if best_c is None or c < best_c:
                best, best_c = poly, c
        return best

    def add(self, poly, net):
        for i in range(len(poly) - 1):
            self.segs.append((poly[i], poly[i + 1], net))
        for v in poly:
            self.vertmap.setdefault(_rk(v), net)

# power-symbol def by wire arrival direction (the connection faces the wire)
PWR_BY_ARRIVAL = {(0, -1): "PWR_S", (0, 1): "PWR_N", (1, 0): "PWR_E", (-1, 0): "PWR_W"}
PWR_CONN = {"PWR_N": (0, 2.54), "PWR_S": (0, -2.54),
            "PWR_E": (2.54, 0), "PWR_W": (-2.54, 0)}

def write_schematic():
    pin_nets = {}
    for c in COMPONENTS:
        for num, net in c["pin_nets"].items():
            pin_nets[(c["ref"], num)] = net
    nets = {}
    for k, net in pin_nets.items():
        nets.setdefault(net, []).append(k)
    pin_pts = {}
    for (ref, num) in pin_nets:
        x, y, dx, dy = sch_pin(ref, num)
        pin_pts[(ref, num)] = (x, y, dx, dy)
    bodies = {c["ref"]: sch_body(c["ref"]) for c in COMPONENTS}

    wires, pwr_insts, noconns = [], [], []
    # power stubs first (their bodies constrain signal routing); stacked power
    # pins (same net, same coordinates, e.g. RP2040 IOVDD x6) get one stub
    stubbed = {}
    # IOVDD decoupling bank: chained rail-to-rail like Umiko instead of one
    # PWR symbol per pin; stub ends join a shared bus with a single PWR each
    _BANK = {"C15", "C16", "C17", "C18", "C19", "C20", "C21", "C25"}
    _bank_ends = {}
    # C-row power, chip-fed: west +3V3 (U3 VOUT + C10/C11/C29 bulk) rides
    # y=72.39, west GND (U3 GND + C10/C11) rides y=82.55, east +5V (U3 VIN/EN
    # + C28/C12/C13/C14/C34) rides y=69.85, east GND rides y=80.01. One PWR
    # per rail instead of one per cap. (C33 lives with U5 and taps its pin.)
    _WEST3 = {("U3", "1"), ("C10", "1"), ("C11", "1"), ("C29", "1")}
    _west3_ends = []
    _WEST3_EXT = (109.22, 72.39)  # west tip so its PWR clears the east +5V rail
    _WESTG = {("U3", "2"), ("U3", "5"), ("C10", "2"), ("C11", "2")}
    _westg_ends = []
    _EAST5 = {("U3", "3"), ("U3", "4"), ("C28", "1"), ("C12", "1"),
              ("C13", "1"), ("C14", "1"), ("C34", "1"),
              ("R1", "1"), ("R2", "1"), ("R3", "1")}
    _east5_ends = []
    _EASTG = {("C28", "2"), ("C29", "2"), ("C12", "2"), ("C13", "2"),
              ("C14", "2"), ("C34", "2")}
    _eastg_ends = []
    # DVDD_1V1 rail (U1 core + C22/C23) and its GND rail (+ C24): one PWR each
    _DVDD = {("U1", "23"), ("U1", "50"), ("C22", "1"), ("C23", "1")}
    _dvdd_ends = []
    _DVGND = {("C22", "2"), ("C23", "2"), ("C24", "2")}
    _dvgnd_ends = []
    # flash rails (U2 + C26) with single PWRs; C27 taps U2's pins directly
    _FLSH3 = {("U2", "8"), ("C26", "1")}
    _flsh3_ends = []
    _FLSHG = {("C26", "2"), ("U2", "9")}
    _flshg_ends = []
    # ring-LED rails: top/bottom rows x +5V/GND, one PWR per rail
    _RINGT5 = {(f"D{i}", "1") for i in range(1, 9)}
    _ringt5_ends = []
    _RINGTG = {(f"D{i}", "3") for i in range(1, 9)}
    _ringtg_ends = []
    _RINGB5 = {(f"D{i}", "1") for i in range(9, 17)}
    _ringb5_ends = []
    _RINGBG = {(f"D{i}", "3") for i in range(9, 17)}
    _ringbg_ends = []
    _C59TAP = {("C4", "2")}  # collected end taps the C59 rail extension, no PWR
    _c59tap_ends = []
    # C5-C9 column (V0-V4 decoupling): GND pins all face west on one line,
    # so the rail runs straight through them with one PWR at the south end
    _C59 = {"C5", "C6", "C7", "C8", "C9"}
    _c59_ends = []
    # U1 top-edge +3V3 rail: one shared trace for all split IOVDD/USB/ADC
    # pins (Umiko-style) with a single PWR instead of a stub+PWR per pin
    _CHAIN3V3 = {("U1", n) for n in ("22", "10", "48", "1", "43", "33", "42", "49")}
    # DS1 power pins that drop straight onto an already-wired neighbour pin
    # instead of stamping their own PWR onto a crowded through-wire
    _DROPS = {("DS1", "34"): ("DS1", "35")}
    for (ref, num), net in sorted(pin_nets.items()):
        if net not in POWER_NETS:
            continue
        x, y, dx, dy = pin_pts[(ref, num)]
        if (ref, num) in _CHAIN3V3:
            continue  # wired by the shared rail below, not stubbed
        if (ref, num) in _DROPS:
            continue  # drops onto its neighbour pin below, no stub/PWR here
        if (ref, num) == ("DS1", "26"):
            continue  # taps the C59 rail westward, no stub/PWR of its own
        if (ref, num) == ("C33", "1"):
            continue  # taps U5-1's pin directly (see below), no home stub
        if (ref, num) == ("C32", "1"):
            continue  # taps F1-1's stub end directly (see below), no home stub
        if (ref, num) in (("C33", "2"), ("C24", "1"), ("C27", "1"),
                             ("C27", "2"), ("C30", "2"), ("C31", "2")):
            continue  # taps a chip pin directly (see below), no home stub
        if _rk((x, y)) in stubbed:
            assert net == stubbed[_rk((x, y))], f"stacked power pins disagree at {(x, y)}"
            continue
        stubbed[_rk((x, y))] = net
        spec = STUBS.get((ref, num), ("straight", 7.62))
        if spec[0] == "straight":
            ln = spec[1]
            end = (x + dx * ln, y + dy * ln)
            arrival = (dx, dy)
            stub = _dedup([(x, y), end])
        else:
            _k, out, tdir, tlen = spec
            corner = (x + dx * out, y + dy * out)
            end = (corner[0] + tdir[0] * tlen, corner[1] + tdir[1] * tlen)
            arrival = tdir
            stub = _dedup([(x, y), corner, end])
        # Conventional orientation everywhere, not arrival-facing: GND always
        # points down (PWR_N, wire arrives heading south), supply rails always
        # point up (PWR_S, wire arrives heading north). If the stub does not
        # already arrive that way, append a 5.08 approach jog into the pin.
        # Exception: ENC1.2 sits between ENC_A/ENC_B rows 2.54 away, so a
        # vertical body always covers a neighbour row; it stays arrival-facing.
        sym = "PWR_N" if net == "GND" else "PWR_S"
        want = (0, 1) if net == "GND" else (0, -1)
        if (ref, num) == ("ENC1", "2"):
            sym, want = PWR_BY_ARRIVAL[arrival], arrival
        if arrival != want:
            appr = (end[0] - want[0] * 5.08, end[1] - want[1] * 5.08)
            prev = stub[-2] if len(stub) > 1 else stub[-1]
            stub = _dedup(stub[:-1] + [(appr[0], prev[1]), appr, end])
        cx, cy = PWR_CONN[sym]
        ox, oy = (end[0] - cx, end[1] + cy) if sym in ("PWR_N", "PWR_S") \
            else (end[0] - cx, end[1] - cy)
        if ref in _BANK:
            # banked pin: keep the short stub, join its end to the shared bus
            # below instead of stamping a PWR symbol here
            wires.append((stub, net))
            _bank_ends.setdefault(net, []).append(end)
            continue
        if (ref, num) in _WEST3:
            wires.append((stub, net))
            _west3_ends.append(end)
            continue
        if (ref, num) in _WESTG:
            wires.append((stub, net))
            _westg_ends.append(end)
            continue
        if (ref, num) in _EAST5:
            wires.append((stub, net))
            _east5_ends.append(end)
            continue
        if (ref, num) in _EASTG:
            wires.append((stub, net))
            _eastg_ends.append(end)
            continue
        if (ref, num) in _DVDD:
            wires.append((stub, net))
            _dvdd_ends.append(end)
            continue
        if (ref, num) in _DVGND:
            wires.append((stub, net))
            _dvgnd_ends.append(end)
            continue
        if (ref, num) in _FLSH3:
            wires.append((stub, net))
            _flsh3_ends.append(end)
            continue
        if (ref, num) in _FLSHG:
            wires.append((stub, net))
            _flshg_ends.append(end)
            continue
        if (ref, num) in _RINGT5:
            wires.append((stub, net))
            _ringt5_ends.append(end)
            continue
        if (ref, num) in _RINGTG:
            wires.append((stub, net))
            _ringtg_ends.append(end)
            continue
        if (ref, num) in _RINGB5:
            wires.append((stub, net))
            _ringb5_ends.append(end)
            continue
        if (ref, num) in _RINGBG:
            wires.append((stub, net))
            _ringbg_ends.append(end)
            continue
        if (ref, num) in _C59TAP:
            wires.append((stub, net))
            _c59tap_ends.append(end)
            continue
        if ref in _C59 and net == "GND":
            # C5-C9 GND pins sit on one vertical line already: no stub, the
            # rail below passes straight through them to a single PWR
            _c59_ends.append((x, y))
            continue
        pwr_insts.append({"ref": f"#PWR{len(pwr_insts) + 1}", "symbol": sym,
                          "value": net, "pos": (ox, oy), "pin": end})
        bodies[pwr_insts[-1]["ref"]] = (ox - 2.54, oy - 2.54, ox + 2.54, oy + 2.54)
        wires.append((stub, net))

    # U1 top-edge +3V3 rail: west to east along the pin row, single PWR at
    # the east end; jog north around the interleaved DVDD pin (a south jog
    # would dive under U1's body fill and vanish, an east/west one hits parts)
    _corder = ["22", "10", "48", "1", "43", "33", "42", "49"]
    _cpts = [pin_pts[("U1", n)][:2] for n in _corder]
    _rail = [_cpts[0]]
    for _a, _b in zip(_cpts, _cpts[1:]):
        _blocked = any(
            _n2 != "+3V3" and abs(_y - _a[1]) < 1e-9 and min(_a[0], _b[0]) < _x < max(_a[0], _b[0])
            for (_x, _y, _dx, _dy), _n2 in zip([pin_pts[k] for k in pin_nets], [pin_nets[k] for k in pin_nets]))
        if _blocked:
            _rail += [(_a[0], _a[1] - 2.54), (_b[0], _a[1] - 2.54)]
        _rail.append(_b)
    _rail.append((210.0, _rail[0][1]))
    wires.append((_rail, "+3V3"))

    # shared bank buses: one horizontal rail per side through all stub ends,
    # with a single conventionally-oriented PWR symbol at the east end
    _bus3v3 = sorted(_bank_ends.get("+3V3", []))
    _busgnd = sorted(_bank_ends.get("GND", []))
    if _bus3v3:
        wires.append((_bus3v3, "+3V3"))
        _bend = _bus3v3[-1]
        _box, _by = _bend[0], _bend[1] - 2.54
        pwr_insts.append({"ref": f"#PWR{len(pwr_insts) + 1}", "symbol": "PWR_S",
                          "value": "+3V3", "pos": (_box, _by), "pin": _bend})
        bodies[pwr_insts[-1]["ref"]] = (_box - 2.54, _by - 2.54, _box + 2.54, _by + 2.54)
    if _busgnd:
        wires.append((_busgnd, "GND"))
        _bend = _busgnd[-1]
        _box, _by = _bend[0], _bend[1] + 2.54
        pwr_insts.append({"ref": f"#PWR{len(pwr_insts) + 1}", "symbol": "PWR_N",
                          "value": "GND", "pos": (_box, _by), "pin": _bend})
        bodies[pwr_insts[-1]["ref"]] = (_box - 2.54, _by - 2.54, _box + 2.54, _by + 2.54)

    # shared C-row buses: one PWR per rail, each rail lands on its chip feed.
    # West +3V3 runs west to a tip clear of the east +5V rail so its PWR
    # never sits on the other rail.
    _west3_ends = sorted(_west3_ends)
    if _west3_ends:
        _west3_ends = [_WEST3_EXT] + _west3_ends
        wires.append((_west3_ends, "+3V3"))
        _bend = _west3_ends[0]
        _box, _by = _bend[0], _bend[1] - 2.54
        pwr_insts.append({"ref": f"#PWR{len(pwr_insts) + 1}", "symbol": "PWR_S",
                          "value": "+3V3", "pos": (_box, _by), "pin": _bend})
        bodies[pwr_insts[-1]["ref"]] = (_box - 2.54, _by - 2.54, _box + 2.54, _by + 2.54)
    _east5_ends = sorted(set(_east5_ends))
    if _east5_ends:
        wires.append((_east5_ends, "+5V"))
        _bend = _east5_ends[-1]
        _box, _by = _bend[0], _bend[1] - 2.54
        pwr_insts.append({"ref": f"#PWR{len(pwr_insts) + 1}", "symbol": "PWR_S",
                          "value": "+5V", "pos": (_box, _by), "pin": _bend})
        bodies[pwr_insts[-1]["ref"]] = (_box - 2.54, _by - 2.54, _box + 2.54, _by + 2.54)
    for _ends in (sorted(_westg_ends), sorted(_eastg_ends)):
        if _ends:
            wires.append((_ends, "GND"))
            _bend = _ends[-1]
            _box, _by = _bend[0], _bend[1] + 2.54
            pwr_insts.append({"ref": f"#PWR{len(pwr_insts) + 1}", "symbol": "PWR_N",
                              "value": "GND", "pos": (_box, _by), "pin": _bend})
            bodies[pwr_insts[-1]["ref"]] = (_box - 2.54, _by - 2.54, _box + 2.54, _by + 2.54)
    # DVDD_1V1 rail (U1 core + C22/C23): PWR at the east end, clear of the bank
    _dvdd_ends = sorted(set(_dvdd_ends))
    if _dvdd_ends:
        wires.append((_dvdd_ends, "DVDD_1V1"))
        _bend = _dvdd_ends[-1]
        _box, _by = _bend[0], _bend[1] - 2.54
        pwr_insts.append({"ref": f"#PWR{len(pwr_insts) + 1}", "symbol": "PWR_S",
                          "value": "DVDD_1V1", "pos": (_box, _by), "pin": _bend})
        bodies[pwr_insts[-1]["ref"]] = (_box - 2.54, _by - 2.54, _box + 2.54, _by + 2.54)
    # DVDD-area GND rail (C22/C23/C24): PWR at the east end
    _dvgnd_ends = sorted(set(_dvgnd_ends))
    if _dvgnd_ends:
        wires.append((_dvgnd_ends, "GND"))
        _bend = _dvgnd_ends[-1]
        _box, _by = _bend[0], _bend[1] + 2.54
        pwr_insts.append({"ref": f"#PWR{len(pwr_insts) + 1}", "symbol": "PWR_N",
                          "value": "GND", "pos": (_box, _by), "pin": _bend})
        bodies[pwr_insts[-1]["ref"]] = (_box - 2.54, _by - 2.54, _box + 2.54, _by + 2.54)
    # flash rails (U2 + C26): PWRs at the west ends, clear of U2's body
    for _ends, _net in ((sorted(set(_flsh3_ends)), "+3V3"),
                        (sorted(set(_flshg_ends)), "GND")):
        if _ends:
            wires.append((_ends, _net))
            _bend = _ends[0]
            if _net == "GND":
                _box, _by = _bend[0], _bend[1] + 2.54
                _sym = "PWR_N"
            else:
                _box, _by = _bend[0], _bend[1] - 2.54
                _sym = "PWR_S"
            pwr_insts.append({"ref": f"#PWR{len(pwr_insts) + 1}", "symbol": _sym,
                              "value": _net, "pos": (_box, _by), "pin": _bend})
            bodies[pwr_insts[-1]["ref"]] = (_box - 2.54, _by - 2.54, _box + 2.54, _by + 2.54)
    # ring-LED rails: one PWR per rail. Top +5V/GND and bottom GND take the
    # east end; bottom +5V takes the west end so its PWR clears the top rail.
    _ringt5_ends = sorted(set(_ringt5_ends))
    if _ringt5_ends:
        wires.append((_ringt5_ends, "+5V"))
        _bend = _ringt5_ends[-1]
        _box, _by = _bend[0], _bend[1] - 2.54
        pwr_insts.append({"ref": f"#PWR{len(pwr_insts) + 1}", "symbol": "PWR_S",
                          "value": "+5V", "pos": (_box, _by), "pin": _bend})
        bodies[pwr_insts[-1]["ref"]] = (_box - 2.54, _by - 2.54, _box + 2.54, _by + 2.54)
    _ringb5_ends = sorted(set(_ringb5_ends))
    if _ringb5_ends:
        wires.append((_ringb5_ends, "+5V"))
        _bend = _ringb5_ends[0]
        _box, _by = _bend[0], _bend[1] - 2.54
        pwr_insts.append({"ref": f"#PWR{len(pwr_insts) + 1}", "symbol": "PWR_S",
                          "value": "+5V", "pos": (_box, _by), "pin": _bend})
        bodies[pwr_insts[-1]["ref"]] = (_box - 2.54, _by - 2.54, _box + 2.54, _by + 2.54)
    for _ends in (sorted(set(_ringtg_ends)), sorted(set(_ringbg_ends))):
        if _ends:
            wires.append((_ends, "GND"))
            _bend = _ends[-1]
            _box, _by = _bend[0], _bend[1] + 2.54
            pwr_insts.append({"ref": f"#PWR{len(pwr_insts) + 1}", "symbol": "PWR_N",
                              "value": "GND", "pos": (_box, _by), "pin": _bend})
            bodies[pwr_insts[-1]["ref"]] = (_box - 2.54, _by - 2.54, _box + 2.54, _by + 2.54)

    # C5-C9 GND column: pins already share one x, so the rail runs straight
    # through them; the single PWR sits mid-rail clear of the CAP2P via above
    _c59_ends = sorted(_c59_ends, key=lambda p: p[1])
    if _c59_ends:
        _c59x = _c59_ends[0][0]
        _c59_rail = _c59_ends + [(_c59x, _c59_ends[-1][1] + 2.54)]
        _bend = _c59_ends[len(_c59_ends) // 2]
        wires.append((_c59_rail, "GND"))
        _box, _by = _bend[0], _bend[1] + 2.54
        pwr_insts.append({"ref": f"#PWR{len(pwr_insts) + 1}", "symbol": "PWR_N",
                          "value": "GND", "pos": (_box, _by), "pin": _bend})
        bodies[pwr_insts[-1]["ref"]] = (_box - 2.54, _by - 2.54, _box + 2.54, _by + 2.54)
    # DS1-26 taps the C59 rail westward instead of stamping its own PWR onto
    # the CAP1P through-wire; ends on the rail's south tip (shared vertex)
    if _c59_ends:
        _d26 = pin_pts[("DS1", "26")][:2]
        _c59s = _c59_rail[-1]
        assert abs(_d26[1] - _c59s[1]) < 1e-9, "tap must run level into the rail end"
        wires.append(([_d26, _c59s], "GND"))
    # C4-2 taps north then east into the C59 rail tip; the rail tip is shared
    if _c59tap_ends:
        _c4end = sorted(set(_c59tap_ends))[0]
        _c4mid = (_c4end[0], _c59_rail[-1][1])
        assert abs(_d26[1] - _c59_rail[-1][1]) < 1e-9
        wires.append(([_c4end, _c4mid, _c59_rail[-1]], "GND"))

    # riser linking the U1 rail down to the bank rail east of everything,
    # so the bank's single PWR feeds the whole +3V3 tree (Umiko-style);
    # placed at x=210 to cross no wires and touch no bodies
    _RX = 210.0
    _bx, _by = _bus3v3[-1]
    wires.append(([(_bx, _by), (_RX, _by)], "+3V3"))
    wires.append(([(_RX, _by), (_RX, _rail[-1][1])], "+3V3"))

    # DS1 power pins that drop straight south onto an already-wired neighbour
    # pin instead of stamping their own PWR onto a crowded through-wire
    for _sk, _tk in sorted(_DROPS.items()):
        assert pin_nets[_sk] == pin_nets[_tk], f"drop {_sk}->{_tk} must stay on one net"
        _sx, _sy = pin_pts[_sk][:2]
        _tx, _ty = pin_pts[_tk][:2]
        assert _sx == _tx and _sy < _ty, f"drop {_sk}->{_tk} must run straight south"
        wires.append(([(_sx, _sy), (_tx, _ty)], pin_nets[_sk]))
    # C33 (+3V3) taps east then north straight into U5-1's pin instead of a
    # home-run PWR: the cap sits by the shifter it decouples for
    _ctap0 = pin_pts[("C33", "1")][:2]
    _ctap1 = (pin_pts[("U5", "1")][0], pin_pts[("C33", "1")][1])
    _ctap2 = pin_pts[("U5", "1")][:2]
    assert pin_nets[("C33", "1")] == pin_nets[("U5", "1")]
    wires.append(([_ctap0, _ctap1, _ctap2], pin_nets[("C33", "1")]))
    # C32 (VBUS bulk) taps west straight into F1-1's stub end instead of a
    # home-run PWR: the cap sits by the fuse it bulks for
    _fpin = pin_pts[("F1", "1")]
    _fspec = STUBS.get(("F1", "1"), ("straight", 7.62))
    assert _fspec[0] == "L"
    _fk, _fout, _ftdir, _ftlen = _fspec
    _fcorner = (_fpin[0] + _fpin[2] * _fout, _fpin[1] + _fpin[3] * _fout)
    _fend = (_fcorner[0] + _ftdir[0] * _ftlen, _fcorner[1] + _ftdir[1] * _ftlen)
    _c32tap0 = pin_pts[("C32", "1")][:2]
    assert pin_nets[("C32", "1")] == pin_nets[("F1", "1")]
    assert abs(_c32tap0[1] - _fend[1]) < 1e-9, "tap must run level into the stub end"
    wires.append(([_c32tap0, _fend], pin_nets[("C32", "1")]))
    # C33 (GND) taps south then west straight into U5-2's pin instead of a
    # home-run PWR: both sides of the cap land on the shifter
    _c33g0 = pin_pts[("C33", "2")][:2]
    _c33g1 = (pin_pts[("C33", "2")][0], pin_pts[("U5", "2")][1])
    _c33g2 = pin_pts[("U5", "2")][:2]
    assert pin_nets[("C33", "2")] == pin_nets[("U5", "2")]
    wires.append(([_c33g0, _c33g1, _c33g2], pin_nets[("C33", "2")]))
    # C24 (VREG out) taps east then south into U1-45's stub corner: the cap
    # sits by the regulator output it bulks for
    _u45pin = pin_pts[("U1", "45")]
    _u45spec = STUBS.get(("U1", "45"), ("straight", 7.62))
    assert _u45spec[0] == "L"
    _u45k, _u45out, _u45tdir, _u45tlen = _u45spec
    _u45corner = (_u45pin[0] + _u45pin[2] * _u45out,
                  _u45pin[1] + _u45pin[3] * _u45out)
    _c24tap0 = pin_pts[("C24", "1")][:2]
    assert pin_nets[("C24", "1")] == pin_nets[("U1", "45")]
    _c24tap1 = (_u45corner[0], _c24tap0[1])
    wires.append(([_c24tap0, _c24tap1, _u45corner], pin_nets[("C24", "1")]))
    # C27 (+3V3/GND) taps into U2's VCC/GND pins: the cap sits by the flash
    # it decouples for. The +3V3 tap lands on U2-8's stub corner, staying
    # west of U2-9's GND pin so the rails never short.
    _u8pin = pin_pts[("U2", "8")]
    _u8spec = STUBS.get(("U2", "8"), ("straight", 7.62))
    assert _u8spec[0] == "L"
    _u8k, _u8out, _u8tdir, _u8tlen = _u8spec
    _u8corner = (_u8pin[0] + _u8pin[2] * _u8out,
                 _u8pin[1] + _u8pin[3] * _u8out)
    _c27p0 = pin_pts[("C27", "1")][:2]
    _c27vx = (_u8corner[0] - 2.54, _c27p0[1])
    _c27vy = (_u8corner[0] - 2.54, _u8corner[1])
    assert pin_nets[("C27", "1")] == pin_nets[("U2", "8")]
    wires.append(([_c27p0, _c27vx, _c27vy, _u8corner], pin_nets[("C27", "1")]))
    _c27g0 = pin_pts[("C27", "2")][:2]
    _c27g1 = (_c27g0[0], pin_pts[("U2", "4")][1])
    assert pin_nets[("C27", "2")] == pin_nets[("U2", "4")]
    # land on U2-4's stub end (shared with its PWR), staying east of U2-5's
    # signal pin and clear of C27-1's own pin column
    _u4spec = STUBS.get(("U2", "4"), ("straight", 7.62))
    assert _u4spec[0] == "straight", f"U2-4 stub moved: {_u4spec}"
    _u4pin = pin_pts[("U2", "4")]
    _u4end = (_u4pin[0] + _u4pin[2] * _u4spec[1],
              _u4pin[1] + _u4pin[3] * _u4spec[1])
    wires.append(([_c27g0, _c27g1, _u4end], pin_nets[("C27", "2")]))
    # crystal load caps tap their GND sides into Y1's GND pins directly.
    # C30 runs south first, staying west of Y1 and clear of the USB series Rs.
    _c30g0 = pin_pts[("C30", "2")][:2]
    _c30g1 = (_c30g0[0], pin_pts[("Y1", "2")][1])
    _c30g2 = pin_pts[("Y1", "2")][:2]
    assert pin_nets[("C30", "2")] == pin_nets[("Y1", "2")]
    wires.append(([_c30g0, _c30g1, _c30g2], pin_nets[("C30", "2")]))
    _c31g0 = pin_pts[("C31", "2")][:2]
    _c31g1 = (pin_pts[("Y1", "4")][0], _c31g0[1])
    _c31g2 = pin_pts[("Y1", "4")][:2]
    assert pin_nets[("C31", "2")] == pin_nets[("Y1", "4")]
    wires.append(([_c31g0, _c31g1, _c31g2], pin_nets[("C31", "2")]))

    pinmap = {_rk((x, y)): n for (x, y, _dx, _dy), n in
              zip([pin_pts[k] for k in pin_nets], [pin_nets[k] for k in pin_nets])}
    ref_nets = {}
    for c in COMPONENTS:
        ref_nets[c["ref"]] = set(c["pin_nets"].values())
    for p in pwr_insts:
        pinmap[_rk(p["pin"])] = p["value"]
        ref_nets[p["ref"]] = {p["value"]}
    router = _Router(bodies, ref_nets, pinmap)
    for poly, net in wires:
        router.add(poly, net)

    # signal nets: chain sorted pins (plus vias) with routed L-legs
    for net in sorted(nets):
        if net in POWER_NETS:
            continue
        pins = sorted(nets[net], key=lambda k: (pin_pts[k][0], pin_pts[k][1]))
        if len(pins) < 2:
            x, y, _dx, _dy = pin_pts[pins[0]]
            noconns.append((x, y))
            continue
        chain = list(pins)
        # vias stay interior (never dangling ends) and keep their listed order
        los = [0]
        for via in NET_VIAS.get(net, []):
            best_i, best_add = los[0] + 1, None
            pts = [pin_pts[k][:2] if type(k[0]) is str else k for k in chain]
            for i in range(los[0] + 1, len(pts)):
                prev, nxt = pts[i - 1], pts[i]
                add = (abs(via[0] - prev[0]) + abs(via[1] - prev[1])
                       + abs(via[0] - nxt[0]) + abs(via[1] - nxt[1])
                       - abs(nxt[0] - prev[0]) - abs(nxt[1] - prev[1]))
                if best_add is None or add < best_add:
                    best_i, best_add = i, add
            chain.insert(best_i, via)
            los[0] = best_i
        for a, b in zip(chain, chain[1:]):
            pa = pin_pts[a][:2] if type(a[0]) is str else a
            pb = pin_pts[b][:2] if type(b[0]) is str else b
            da = pin_pts[a][2:] if type(a[0]) is str else None
            db = pin_pts[b][2:] if type(b[0]) is str else None
            sa = ROUTE_STUB.get(a, 5.08) if type(a[0]) is str else 5.08
            sb = ROUTE_STUB.get(b, 5.08) if type(b[0]) is str else 5.08
            poly = router.leg(pa, pb, da, db, net, sa, sb)
            router.add(poly, net)
            wires.append((poly, net))

    # junctions wherever 3+ segment endpoints/pins meet (file geometry:
    # each polyline corner is two segment endpoints after the 2-point split)
    degree = {}
    for poly, _net in wires:
        for a, b in zip(poly, poly[1:]):
            degree[_rk(a)] = degree.get(_rk(a), 0) + 1
            degree[_rk(b)] = degree.get(_rk(b), 0) + 1
    for p in pinmap:
        degree[p] = degree.get(p, 0) + 1
    junctions = sorted([p for p, d in degree.items() if d >= 3])

    lib_defs = []
    for name, (prefix, pins, descr) in SYMBOLS.items():
        if name == "RP2040":
            d = RP2040_DEF.replace('(symbol "RP2040"', '(symbol "yamabiko:RP2040"', 1)
        elif name == "SK6812MINI_E":
            d = SK6812_DEF.replace('(symbol "SK6812MINI-E"',
                                   '(symbol "yamabiko:SK6812MINI_E"', 1)
            d = d.replace("SK6812MINI-E_0_0", "SK6812MINI_E_0_0")
            d = d.replace("SK6812MINI-E_0_1", "SK6812MINI_E_0_1")
            d = d.replace("SK6812MINI-E_1_1", "SK6812MINI_E_1_1")
        elif name == "SK6812MINI_E_mir":
            d = _mirror_sk6812_def().replace(
                '(symbol "SK6812MINI-E"', '(symbol "yamabiko:SK6812MINI_E_mir"', 1)
        elif name == "PWR_N":
            d = power_def("PWR_N", False).replace('(symbol "PWR_N"', '(symbol "yamabiko:PWR_N"', 1)
        elif name == "PWR_S":
            d = power_def("PWR_S", True).replace('(symbol "PWR_S"', '(symbol "yamabiko:PWR_S"', 1)
        elif name == "PWR_E":
            d = power_side_def("PWR_E", True).replace('(symbol "PWR_E"', '(symbol "yamabiko:PWR_E"', 1)
        elif name == "PWR_W":
            d = power_side_def("PWR_W", False).replace('(symbol "PWR_W"', '(symbol "yamabiko:PWR_W"', 1)
        else:
            fp = FP_FOR_SYMBOL.get(name, FP_FOR_SYMBOL.get(name.removesuffix("_mir"), ""))
            d = symbol_def(f"yamabiko:{name}", prefix, pins, descr, fp, unit_base=name)
        lib_defs.append("    " + d.replace("\n", "\n    "))

    items = []
    for c in COMPONENTS:
        x0, y0 = SCH_POS[c["ref"]]
        sym = sch_symbol(c["ref"])
        prefix, pins, _descr = SYMBOLS[sym]
        if sym == "RP2040":
            _hw, hh = RP2040_HALF
        elif sym in ("SK6812MINI_E", "SK6812MINI_E_mir"):
            _hw, hh = SK6812_HALF
        else:
            _hw, hh, _pos = symbol_geometry(pins, sym)
        sym_uuid = U()
        pin_uuids = "\n".join(f'      (pin "{num}" (uuid "{U()}"))' for num, _ in pins)
        # Ring LEDs all share one Value string; hiding it removes 16 copies of
        # a 12-char label from the tight ring grid (display only, BOM keeps it)
        _vhide = " (hide yes)" if sym in ("SK6812MINI_E", "SK6812MINI_E_mir") else ""
        # decoupling caps sit back against their body like stock KiCad parts
        _lgap = 1.27 if sym in ("C", "C_mir") else 3.81
        items.append(f'''  (symbol (lib_id "yamabiko:{sym}") (at {fnum(x0)} {fnum(y0)} 0) (unit 1)
    (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no)
    (uuid "{sym_uuid}")
    (property "Reference" "{c["ref"]}" (at {fnum(x0)} {fnum(y0 - hh - _lgap)} 0)
      (effects (font (size 1.27 1.27))))
    (property "Value" "{c["value"]}" (at {fnum(x0)} {fnum(y0 + hh + _lgap)} 0)
      (effects (font (size 1.27 1.27)){_vhide}))
    (property "Footprint" "yamabiko:{c["footprint"]}" (at {fnum(x0)} {fnum(y0)} 0)
      (effects (font (size 1.27 1.27)) (hide yes)))
    (property "Datasheet" "" (at {fnum(x0)} {fnum(y0)} 0)
      (effects (font (size 1.27 1.27)) (hide yes)))
    (property "Description" "" (at {fnum(x0)} {fnum(y0)} 0)
      (effects (font (size 1.27 1.27)) (hide yes)))
{pin_uuids}
    (instances (project "yamabiko"
      (path "/{SCH_UUID}" (reference "{c["ref"]}") (unit 1)))))''')
    for p in pwr_insts:
        x0, y0 = p["pos"]
        # value label sits right at the triangle tip, stock position per side
        _vx, _vy = {"PWR_N": (x0, y0 + 3.81), "PWR_S": (x0, y0 - 3.81),
                    "PWR_E": (x0 - 3.81, y0), "PWR_W": (x0 + 3.81, y0)}[p["symbol"]]
        items.append(f'''  (symbol (lib_id "yamabiko:{p["symbol"]}") (at {fnum(x0)} {fnum(y0)} 0) (unit 1)
    (exclude_from_sim no) (in_bom no) (on_board no) (dnp no)
    (uuid "{U()}")
    (property "Reference" "{p["ref"]}" (at {fnum(x0)} {fnum(y0)} 0)
      (effects (font (size 1.27 1.27)) (hide yes)))
    (property "Value" "{p["value"]}" (at {fnum(_vx)} {fnum(_vy)} 0)
      (effects (font (size 1.27 1.27))))
    (property "Footprint" "" (at {fnum(x0)} {fnum(y0)} 0)
      (effects (font (size 1.27 1.27)) (hide yes)))
    (property "Datasheet" "" (at {fnum(x0)} {fnum(y0)} 0)
      (effects (font (size 1.27 1.27)) (hide yes)))
    (property "Description" "" (at {fnum(x0)} {fnum(y0)} 0)
      (effects (font (size 1.27 1.27)) (hide yes)))
      (pin "1" (uuid "{U()}"))
    (instances (project "yamabiko"
      (path "/{SCH_UUID}" (reference "{p["ref"]}") (unit 1)))))''')
    for poly, _net in wires:
        # KiCad schematic wires are strictly 2-point segments: split polylines
        for (x1, y1), (x2, y2) in zip(poly, poly[1:]):
            items.append(f'''  (wire (pts (xy {fnum(x1)} {fnum(y1)}) (xy {fnum(x2)} {fnum(y2)}))
    (stroke (width 0) (type default)) (uuid "{U()}"))''')
    for x, y in junctions:
        items.append(f'''  (junction (at {fnum(x)} {fnum(y)}) (diameter 0)
    (color 0 0 0 0) (uuid "{U()}"))''')
    for x, y in noconns:
        items.append(f'''  (no_connect (at {fnum(x)} {fnum(y)}) (uuid "{U()}"))''')
    text = f'''(kicad_sch
  (version 20231120)
  (generator "yamabiko-generator")
  (generator_version "1.0")
  (uuid "{SCH_UUID}")
  (paper "A2")
  (title_block
    (title "Yamabiko under-desk macropad")
    (rev "0.3-wired")
    (comment 1 "Generated by hardware/scripts/generate-yamabiko.py. Wired schematic, RP2040 symbol from 0xCB.")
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

def fp_qfn56():
    # QFN-56 7x7mm pitch 0.4, EP 3.2x3.2 (KiCad Package_DFN_QFN name in Umiko).
    # Pin 1 top-left, numbering counter-clockwise viewed from top (front).
    # Pad size 0.2 x 0.85, centers at +/-3.325. Approximate, verify in KiCad.
    pads = []
    offs = [-2.6 + i * 0.4 for i in range(14)]
    for i, o in enumerate(offs):      # left side, top to bottom, pins 1-14
        pads.append(P(str(i + 1), "smd", "roundrect", -3.325, o, 0.85, 0.2, None, "F.Cu F.Paste F.Mask"))
    for i, o in enumerate(offs):      # bottom, left to right, pins 15-28
        pads.append(P(str(15 + i), "smd", "roundrect", o, 3.325, 0.2, 0.85, None, "F.Cu F.Paste F.Mask"))
    for i, o in enumerate(reversed(offs)):  # right, bottom to top, pins 29-42
        pads.append(P(str(29 + i), "smd", "roundrect", 3.325, o, 0.85, 0.2, None, "F.Cu F.Paste F.Mask"))
    for i, o in enumerate(reversed(offs)):  # top, right to left, pins 43-56
        pads.append(P(str(43 + i), "smd", "roundrect", o, -3.325, 0.2, 0.85, None, "F.Cu F.Paste F.Mask"))
    pads.append(P("57", "smd", "rect", 0, 0, 3.2, 3.2, None, "F.Cu F.Paste F.Mask"))
    # EP via stitching to GND zone (thermal/electrical). Tent or plug per fab.
    for vx in (-1.0, 0.0, 1.0):
        for vy in (-1.0, 0.0, 1.0):
            pads.append(P("57", "thru_hole", "circle", vx, vy, 0.55, 0.55, 0.3, "*.Cu *.Mask"))
    return pads

def fp_wson8():
    # W25Q128JVPIQ WSON-8 6x5mm class. Pitch 1.27, row spacing approx 4.9.
    # Pad geometry approximate, verify against Winbond drawing / 0xCB footprint.
    pads = []
    ys = [-1.905, -0.635, 0.635, 1.905]
    for i, y in enumerate(ys):
        pads.append(P(str(i + 1), "smd", "roundrect", -2.45, y, 0.9, 0.45, None, "F.Cu F.Paste F.Mask"))
    for i, y in enumerate(reversed(ys)):
        pads.append(P(str(5 + i), "smd", "roundrect", 2.45, y, 0.9, 0.45, None, "F.Cu F.Paste F.Mask"))
    pads.append(P("9", "smd", "rect", 0, 0, 3.4, 3.0, None, "F.Cu F.Paste F.Mask"))
    return pads

def fp_x2son4():
    # LP5907 X2SON-4 / XDFN-4 1x1mm. Pin1 VOUT, 2 GND, 3 EN, 4 VIN, 5 TP(EP).
    # Geometry approximate. Umiko note: JLC rotation correction +90 for this part.
    return [P("1", "smd", "roundrect", -0.325, -0.325, 0.35, 0.35, None, "F.Cu F.Paste F.Mask"),
            P("2", "smd", "roundrect", -0.325, 0.325, 0.35, 0.35, None, "F.Cu F.Paste F.Mask"),
            P("3", "smd", "roundrect", 0.325, 0.325, 0.35, 0.35, None, "F.Cu F.Paste F.Mask"),
            P("4", "smd", "roundrect", 0.325, -0.325, 0.35, 0.35, None, "F.Cu F.Paste F.Mask"),
            P("5", "smd", "rect", 0, 0, 0.4, 0.4, None, "F.Cu F.Paste F.Mask")]

def fp_sot666():
    # USBLC6-2P6 SOT-666, pitch 0.5 approx. Pins 1 IO1, 2 GND, 3 IO2, 4 IO2, 5 VBUS, 6 IO1.
    pads = []
    for i, y in enumerate([-0.5, 0.0, 0.5]):
        pads.append(P(str(i + 1), "smd", "roundrect", -0.85, y, 0.7, 0.3, None, "F.Cu F.Paste F.Mask"))
    for i, y in enumerate([0.5, 0.0, -0.5]):
        pads.append(P(str(4 + i), "smd", "roundrect", 0.85, y, 0.7, 0.3, None, "F.Cu F.Paste F.Mask"))
    return pads

def fp_sot563():
    # 74LVC1T45 SOT-563 (SC-70-6), pitch 0.5 approx.
    pads = []
    for i, y in enumerate([-0.5, 0.0, 0.5]):
        pads.append(P(str(i + 1), "smd", "roundrect", -0.85, y, 0.7, 0.3, None, "F.Cu F.Paste F.Mask"))
    for i, y in enumerate([0.5, 0.0, -0.5]):
        pads.append(P(str(4 + i), "smd", "roundrect", 0.85, y, 0.7, 0.3, None, "F.Cu F.Paste F.Mask"))
    return pads

def fp_usb_c():
    # HRO TYPE-C-31-M-12, USB2.0 SMT receptacle. Signal pads pitch 0.5, two
    # rows; shell legs through-hole. Geometry APPROXIMATE: verify against the
    # 0xCB footprint Umiko uses before fab. Origin at connector center,
    # opening toward -Y (board top edge when placed at y=3.6 on back).
    pads = []
    cols = [("A1", -3.25), ("A4", -2.25), ("A5", -1.25), ("A6", -0.25),
            ("A7", 0.75), ("A8", 1.75), ("A9", 2.75), ("A12", 3.75)]
    # simplified: A row and B row mirrored, 0.5 pitch groups; see README caveat
    a_order = ["A1", "A4", "A5", "A6", "A7", "A8", "A9", "A12"]
    b_order = ["B12", "B9", "B8", "B7", "B6", "B5", "B4", "B1"]
    xs = [-2.75 + i * 0.786 for i in range(8)]
    for name, x in zip(a_order, xs):
        pads.append(P(name, "smd", "roundrect", round(x, 3), -1.6, 0.3, 1.2, None, "F.Cu F.Paste F.Mask"))
    for name, x in zip(b_order, xs):
        pads.append(P(name, "smd", "roundrect", round(x, 3), 1.6, 0.3, 1.2, None, "F.Cu F.Paste F.Mask"))
    pads.append(P("S1", "thru_hole", "oval", -4.3, 0, 1.4, 2.2, (0.8, 1.6), "*.Cu *.Mask"))
    pads.append(P("S2", "thru_hole", "oval", 4.3, 0, 1.4, 2.2, (0.8, 1.6), "*.Cu *.Mask"))
    return pads

def fp_crystal2520():
    # 2520 4-pin, pads approx 0.9x0.8 at x +/-0.8, y +/-0.65. Verify drawing.
    return [P("1", "smd", "roundrect", -0.8, -0.65, 0.9, 0.8, None, "F.Cu F.Paste F.Mask"),
            P("2", "smd", "roundrect", -0.8, 0.65, 0.9, 0.8, None, "F.Cu F.Paste F.Mask"),
            P("3", "smd", "roundrect", 0.8, 0.65, 0.9, 0.8, None, "F.Cu F.Paste F.Mask"),
            P("4", "smd", "roundrect", 0.8, -0.65, 0.9, 0.8, None, "F.Cu F.Paste F.Mask")]

def fp_0402():
    return [P("1", "smd", "roundrect", -0.48, 0, 0.55, 0.55, None, "F.Cu F.Paste F.Mask"),
            P("2", "smd", "roundrect", 0.48, 0, 0.55, 0.55, None, "F.Cu F.Paste F.Mask")]

def fp_sod882d():
    # PMEG2010BELD SOD-882D, pin1 K, pin2 A. Approx geometry, verify.
    return [P("1", "smd", "roundrect", -0.55, 0, 0.6, 0.5, None, "F.Cu F.Paste F.Mask"),
            P("2", "smd", "roundrect", 0.55, 0, 0.6, 0.5, None, "F.Cu F.Paste F.Mask")]

def fp_tact44():
    # 4x4x1.5mm SMD tact, 2 signal pads (Umiko C589221 class). Approx.
    return [P("1", "smd", "roundrect", -1.6, 0, 1.2, 1.6, None, "F.Cu F.Paste F.Mask"),
            P("2", "smd", "roundrect", 1.6, 0, 1.2, 1.6, None, "F.Cu F.Paste F.Mask")]

def fp_testpoint():
    return [P("1", "smd", "circle", 0, 0, 0.8, 0.8, None, "F.Cu F.Mask")]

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
    "QFN-56-1EP_7x7_P0.4": ("F.Cu", fp_qfn56, "RP2040 QFN-56 7x7 P0.4 EP3.2x3.2 with EP via stitching. Verify pad size vs KiCad stock footprint."),
    "WSON-8_6x5": ("F.Cu", fp_wson8, "W25Q128JVPIQ WSON-8. Verify pad geometry vs Winbond drawing."),
    "X2SON-4_1x1": ("F.Cu", fp_x2son4, "LP5907 X2SON-4/XDFN-4 1x1. JLC rotation +90 per Umiko note."),
    "SOT-666": ("F.Cu", fp_sot666, "USBLC6-2P6 SOT-666. Verify pitch vs datasheet."),
    "SOT-563": ("F.Cu", fp_sot563, "74LVC1T45 SOT-563. Verify pitch vs datasheet."),
    "USB_C_HRO_TYPE-C-31-M-12": ("F.Cu", fp_usb_c, "HRO TYPE-C-31-M-12 APPROXIMATE geometry. Replace with 0xCB footprint from Umiko before fab."),
    "Crystal_SMD_2520-4Pin": ("F.Cu", fp_crystal2520, "12MHz crystal 2520 4-pin. Verify pad drawing."),
    "R_0402": ("F.Cu", fp_0402, "Resistor 0402"),
    "C_0402": ("F.Cu", fp_0402, "Capacitor 0402"),
    "Fuse_0603": ("F.Cu", fp_0603, "Polyfuse 0603"),
    "SOD-882D": ("F.Cu", fp_sod882d, "PMEG2010BELD SOD-882D pin1 K. Verify geometry."),
    "Tact_4x4": ("F.Cu", fp_tact44, "4x4x1.5 SMD tact BOOTSEL/RESET. Verify pad drawing."),
    "TestPoint_Pad_D0.8": ("F.Cu", fp_testpoint, "SWD test pad 0.8mm"),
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
  (attr {"through_hole" if name in ("EA_DOGM128-6", "EC11_Switch_Vertical", "MX_HotSwap_1u", "MX_HotSwap_2u_Stab") else "smd"})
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
                       ("USB", 63.0, 9.5)]:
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
  (title_block (title "Yamabiko under-desk macropad") (rev "0.2-integrated-rp2040")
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


def write_preview():
    """Placement sanity render. Optional: needs Pillow, skips cleanly without."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        print("preview skipped: Pillow not available")
        return
    S = 8
    img = Image.new("RGB", (int(BOARD_W * S) + 20, int(BOARD_H * S) + 20), "white")
    d = ImageDraw.Draw(img)
    def xy(x, y):
        return (10 + x * S, 10 + y * S)
    d.rounded_rectangle([xy(0, 0), xy(BOARD_W, BOARD_H)], radius=3 * S, outline="black", width=2)
    # display module + viewing area
    d.rectangle([xy(2, 2), xy(57, 48)], outline="orange", width=2)
    d.rectangle([xy(4, 9.5), xy(55, 40.5)], fill=(240, 180, 80))
    d.text(xy(6, 23), "DOGM128 55x46", fill="black")
    # MCU cluster on back (dashed blue)
    for (x, y, w, h, label) in [(34.5, 20.5, 7, 7, "RP2040"), (45.5, 21.5, 6, 5, "FLASH"),
                                (28.5, 12.5, 1, 1, ""), (31.5, 30.5, 3, 2, "XTAL"),
                                (58.5, 0, 9, 7.2, "USB-C")]:
        d.rectangle([xy(x, y), xy(x + w, y + h)], outline="blue", width=2)
        if label:
            d.text(xy(x + 0.3, y + 0.3), label, fill="blue")
    d.text(xy(24, 16), "MCU cluster (back)", fill="blue")
    # knob + ring
    d.ellipse([xy(KNOB[0] - 16, KNOB[1] - 16), xy(KNOB[0] + 16, KNOB[1] + 16)], outline="purple", width=2)
    d.ellipse([xy(KNOB[0] - 12, KNOB[1] - 12), xy(KNOB[0] + 12, KNOB[1] + 12)], outline="black", width=2)
    for c in COMPONENTS:
        if c["symbol"] == "SK6812MINI_E":
            x, y = c["pcb"][0], c["pcb"][1]
            d.ellipse([xy(x - 1.6, y - 1.6), xy(x + 1.6, y + 1.6)], fill="purple")
    d.text(xy(KNOB[0] - 8, KNOB[1] - 1), "24mm knob", fill="black")
    # keys
    for ref, val, net, x, y, fp in KEYS:
        w = 38.1 if "2u" in val else 19.05
        d.rectangle([xy(x - w / 2, y - 9.525), xy(x + w / 2, y + 9.525)], outline="black", width=2)
        d.text(xy(x - w / 2 + 1, y - 1), val, fill="black")
    for x, y in [(4, 4), (149, 4), (4, 46), (149, 46)]:
        d.ellipse([xy(x - 1.1, y - 1.1), xy(x + 1.1, y + 1.1)], outline="red", width=2)
    img.save(HW / "placement-preview.png")
    print("preview written")

if __name__ == "__main__":
    import hashlib as _hl
    LIB.mkdir(parents=True, exist_ok=True)
    write_symbol_lib()
    write_footprint_lib()
    write_schematic()
    write_pcb()
    write_project_files()
    write_preview()
    _src = (pathlib.Path(__file__).read_bytes()
            + (pathlib.Path(__file__).parent / "rp2040-0xcb.sym.inc").read_bytes())
    print(f"generated in {HW}: {len(COMPONENTS)} components, {len(NETS)} nets "
          f"[src {_hl.sha256(_src).hexdigest()[:12]}]")
