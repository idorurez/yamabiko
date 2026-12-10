#!/usr/bin/env python3
"""Generate Yamabiko KiCad project files programmatically.

No KiCad install is required. Output: schematic, PCB (placed, nets assigned,
LED ring chain routed, other nets left as ratsnest. Rev 0.2: integrated RP2040, Umiko-style support circuit), project-local symbol and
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
USB_PINS = [("A1", "GND"), ("A4", "VBUS"), ("A5", "CC1"), ("A6", "DP"),
            ("A7", "DM"), ("A8", "SBU1"), ("A9", "VBUS"), ("A12", "GND"),
            ("B1", "GND"), ("B4", "VBUS"), ("B5", "CC2"), ("B6", "DP"),
            ("B7", "DM"), ("B8", "SBU2"), ("B9", "VBUS"), ("B12", "GND"),
            ("S1", "SHIELD"), ("S2", "SHIELD")]
USB_NET = {"A1": "GND", "A4": "VBUS", "A5": "USB_CC1", "A6": "USB_DP_CONN",
           "A7": "USB_DM_CONN", "A8": "NC_USB_A8", "A9": "VBUS", "A12": "GND",
           "B1": "GND", "B4": "VBUS", "B5": "USB_CC2", "B6": "USB_DP_CONN",
           "B7": "USB_DM_CONN", "B8": "NC_USB_B8", "B9": "VBUS", "B12": "GND",
           "S1": "USB_SHIELD", "S2": "USB_SHIELD"}
XTAL_PINS = [("1", "X1"), ("2", "GND"), ("3", "X2"), ("4", "GND")]
XTAL_NET = {"1": "XTAL_OUT_X", "2": "GND", "3": "XTAL_IN", "4": "GND"}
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
    sym = "C" if ref.startswith("C") else "R"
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
    "R": ("R", [("1", "1"), ("2", "2")], "Resistor 0603 or 0402 per footprint"),
    "C": ("C", [("1", "1"), ("2", "2")], "Capacitor 0603 or 0402 per footprint"),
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
    (rev "0.2-integrated-rp2040")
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
    LIB.mkdir(parents=True, exist_ok=True)
    write_symbol_lib()
    write_footprint_lib()
    write_schematic()
    write_pcb()
    write_project_files()
    write_preview()
    print(f"generated in {HW}: {len(COMPONENTS)} components, {len(NETS)} nets")
