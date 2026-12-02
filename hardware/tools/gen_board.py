#!/usr/bin/env python3
"""Generate the KiCad schematic of the dual-band SA818 radio board (Rev B).

Run:  python3 hardware/tools/gen_board.py
Output goes to hardware/sa818-radio-board/.
The circuit is described below as plain data (parts + net names); the
schematic files are regenerated from it, so edit this file, not the .kicad_sch.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from schgen import Part, Sheet, Project  # noqa: E402
from symlib import write_custom_library  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "sa818-radio-board")
NAME = "sa818-radio-board"

# ---------------------------------------------------------------- footprints
R0603 = "Resistor_SMD:R_0603_1608Metric"
R1206 = "Resistor_SMD:R_1206_3216Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"
C1206 = "Capacitor_SMD:C_1206_3216Metric"
L0603 = "Inductor_SMD:L_0603_1608Metric"
L0805 = "Inductor_SMD:L_0805_2012Metric"
L1206 = "Inductor_SMD:L_1206_3216Metric"
LED = "LED_SMD:LED_0603_1608Metric"
SOT23 = "Package_TO_SOT_SMD:SOT-23"
SOT23_5 = "Package_TO_SOT_SMD:SOT-23-5"
SOT23_6 = "Package_TO_SOT_SMD:SOT-23-6"
JST2 = "Connector_JST:JST_PH_S2B-PH-SM4-TB_1x02-1MP_P2.00mm_Horizontal"
SMA = "Connector_Coaxial:SMA_Samtec_SMA-J-P-X-ST-EM1_EdgeMount"
TPPAD = "TestPoint:TestPoint_Pad_D1.0mm"
TPLOOP = "TestPoint:TestPoint_Loop_D2.50mm_Drill1.0mm"
CPOL = "Capacitor_SMD:CP_Elec_8x10.5"
CPOL_S = "Capacitor_SMD:CP_Elec_6.3x5.4"


class Refs:
    """Per-sheet reference numbering: R101, R102 ... on sheet base 100."""

    def __init__(self, base):
        self.base = base
        self.n = {}

    def __call__(self, prefix):
        self.n[prefix] = self.n.get(prefix, 0) + 1
        return f"{prefix}{self.base + self.n[prefix]}"


ref = Refs(0)


def R(value, a, b, fp=R0603, dnp=False):
    return Part(ref("R"), "Device:R_Small", value, fp, {"1": a, "2": b}, dnp=dnp)


def C(value, a, b, fp=C0603, dnp=False):
    return Part(ref("C"), "Device:C_Small", value, fp, {"1": a, "2": b}, dnp=dnp)


def CP(value, plus, minus, fp=CPOL):
    return Part(ref("C"), "Device:C_Polarized_Small", value, fp, {"1": plus, "2": minus})


def FB(value, a, b, fp=L0603):
    return Part(ref("FB"), "Device:FerriteBead_Small", value, fp, {"1": a, "2": b})


def PMOS(value, g, s, d, lib="Transistor_FET:AO3401A"):
    return Part(ref("Q"), lib, value, SOT23, {"1": g, "2": s, "3": d})


def NMOS(value, g, s, d):
    return Part(ref("Q"), "Transistor_FET:2N7002", value, SOT23, {"1": g, "2": s, "3": d})


def LEDp(value, anode, cathode):
    return Part(ref("D"), "Device:LED_Small", value, LED, {"2": anode, "1": cathode})


_flag = [0]


def FLAG(net):
    _flag[0] += 1
    return Part(f"#FLG{_flag[0]:02d}", "power:PWR_FLAG", "PWR_FLAG", "", {"1": net})


def TP(net, expect, fp=TPPAD):
    """Test point. 'expect' (what a healthy board shows) is printed as its value."""
    return Part(ref("TP"), "Connector:TestPoint", expect, fp, {"1": net})


def SCOPE_GND(where):
    return Part(ref("TP"), "Connector:TestPoint", f"GND loop ({where})", TPLOOP, {"1": "GND"})


def JST(value, p1, p2, fp=JST2):
    return Part(ref("J"), "Connector_Generic:Conn_01x02", value, fp, {"1": p1, "2": p2})


def SMAc(value, center):
    return Part(ref("J"), "Connector:Conn_Coaxial", value, SMA, {"1": center, "2": "GND"})


# ======================================================================
proj = Project(NAME, "SA818 dual-band VHF/UHF radio board", "2026-12-02", "B")

# ====================================================================== POWER
ref = Refs(0)
pw = proj.add_sheet(Sheet("Power", "power.kicad_sch",
                          "Power: inputs, BQ25895 charger, 3.3 V", 2, paper="A2"))
pw.block("Inputs: USB-C 5 V and DC jack 5-12 V (diode-OR)", [
    Part(ref("J"), "Connector:USB_C_Receptacle_PowerOnly_6P", "USB-C 5V",
         "Connector_USB:USB_C_Receptacle_GCT_USB4125-xx-x_6P_TopMnt_Horizontal",
         {"A9": "VBUS_C", "A12": "GND", "A5": "USB_CC1", "B5": "USB_CC2", "S1": "GND"}),
    R("5.1k", "USB_CC1", "GND"),
    R("5.1k", "USB_CC2", "GND"),
    Part(ref("F"), "Device:Polyfuse_Small", "2A hold", "Fuse:Fuse_1812_4532Metric", {"1": "VBUS_C", "2": "VBUS_CF"}),
    Part(ref("D"), "Device:D_Schottky_Small", "SS54", "Diode_SMD:D_SMB", {"2": "VBUS_CF", "1": "VIN"}),
    Part(ref("J"), "Connector:Barrel_Jack_Switch", "DC 5-12V 5.5/2.1", "Connector_BarrelJack:BarrelJack_CUI_PJ-063AH_Horizontal",
         {"1": "VDC_RAW", "2": "GND", "3": None}),
    Part(ref("F"), "Device:Polyfuse_Small", "3A hold", "Fuse:Fuse_1812_4532Metric", {"1": "VDC_RAW", "2": "VDC_F"}),
    Part(ref("D"), "Device:D_Schottky_Small", "SS54", "Diode_SMD:D_SMB", {"2": "VDC_F", "1": "VIN"}),
    Part(ref("D"), "Device:D_TVS", "SMBJ15CA", "Diode_SMD:D_SMB", {"1": "VIN", "2": "GND"}),
    R("100k", "VIN", "VIN_SENSE"),
    R("22k", "VIN_SENSE", "GND"),
    C("100nF", "VIN_SENSE", "GND"),
    TP("VIN", "VIN 4.5-14V"),
], note="Either input (or both) may be connected; the higher one wins. The Schottky diodes also give reverse-polarity "
        "protection. VIN_SENSE = VIN x 0.18 (ADS1115 #2 AIN3). 5 V 5 A or 12 V 2 A supplies are fine (BQ25895 max 14 V).")

pw.block("BQ25895 charger + power path (I2C 0x6A)", [
    FB("120R@100MHz 4A", "VIN", "VBUS", L1206),
    C("4.7uF 25V", "VBUS", "GND", C0805),
    C("1uF 25V", "VBUS", "GND"),
    C("100nF", "VBUS", "GND"),
    Part(ref("U"), "Battery_Management:BQ25895RTW", "BQ25895RTW",
         "Package_DFN_QFN:Texas_RTW_WQFN-24-1EP_4x4mm_P0.5mm_EP2.7x2.7mm_ThermalVias",
         {"1": "VBUS", "2": None, "3": None, "4": "CHG_STAT", "5": "I2C_SCL", "6": "I2C_SDA",
          "7": "IO_INT", "8": "GND", "9": "GND", "10": "CHG_ILIM", "11": "CHG_TS", "12": "TP_QON",
          "13": "+BATT", "15": "VSYS", "17": "GND", "19": "CHG_SW", "21": "CHG_BTST",
          "22": "CHG_REGN", "23": "CHG_PMID", "24": None}),
    C("22uF 25V", "CHG_PMID", "GND", C1206),
    C("22uF 25V", "CHG_PMID", "GND", C1206),
    C("47nF", "CHG_BTST", "CHG_SW"),
    Part(ref("L"), "Device:L_Small", "2.2uH 5A", "Inductor_SMD:L_Bourns_SRP5030T", {"1": "CHG_SW", "2": "VSYS"}),
    C("4.7uF", "CHG_REGN", "GND", C0805),
    R("10k", "CHG_REGN", "CHG_TS"),
    R("10k", "CHG_TS", "GND"),
    R("120", "CHG_ILIM", "GND"),
    C("22uF", "VSYS", "GND", C0805),
    C("22uF", "VSYS", "GND", C0805),
    C("100nF", "VSYS", "GND"),
    C("10uF", "+BATT", "GND", C0805),
    C("10uF", "+BATT", "GND", C0805),
    LEDp("YELLOW charging", "VSYS", "CHG_LED_K"),
    R("680", "CHG_LED_K", "CHG_STAT"),
    TP("TP_QON", "QON (ship-mode exit)"),
    TP("CHG_REGN", "REGN ~5V with input"),
    TP("VSYS", "VSYS 3.5-4.4V"),
    TP("+BATT", "BAT 3.0-4.2V"),
    FLAG("VBUS"), FLAG("VSYS"),
], note="NVDC power path: VSYS runs from the input and the cell together; charging continues while operating. "
        "TS 10k/10k = 'room temperature' (no cell NTC). ILIM 120R caps input current at boot; firmware sets IINLIM, "
        "ICHG (<=1.5 A) and disables the I2C watchdog. CHECK: ILIM/ICHG values against the TI datasheet before ordering.")

pw.block("18650 cell: reverse-polarity + DW01A/FS8205A protection", [
    JST("BATTERY 1S Li-ion", "BAT_IN", "BAT_N", fp="Connector_JST:JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical"),
    PMOS("AO3401A", "Q_REV_G", "+BATT", "BAT_IN"),
    R("100k", "Q_REV_G", "GND"),
    Part(ref("U"), "sa818_radio:DW01A", "DW01A", SOT23_6,
         {"5": "DW_VCC", "2": "DW_CS", "4": None, "1": "DW_OD", "3": "DW_OC", "6": "BAT_N"}),
    R("100", "+BATT", "DW_VCC"),
    C("100nF", "DW_VCC", "BAT_N"),
    R("1k", "DW_CS", "GND"),
    Part(ref("Q"), "sa818_radio:FS8205A", "FS8205A", SOT23_6,
         {"1": "BAT_N", "6": "DW_OD", "4": "DW_OC", "3": "GND", "2": None}),
    R("100k", "+BATT", "VBAT_SENSE"),
    R("100k", "VBAT_SENSE", "GND"),
    C("100nF", "VBAT_SENSE", "GND"),
    FLAG("+BATT"), FLAG("BAT_N"), FLAG("DW_VCC"),
], note="JST-XH (3 A). Q_REV: P-MOS reverse protection, conducts both ways when the cell is the right way round. "
        "VBAT_SENSE = Vcell/2 (ADS1115 #1 AIN3).")

pw.block("Power switch + 3.3 V buck-boost", [
    PMOS("AO3401A", "SW_G", "VSYS", "VSW"),
    R("100k", "VSYS", "SW_G"),
    Part(ref("SW"), "Switch:SW_SPDT", "POWER", "Button_Switch_SMD:SW_SPDT_PCM12", {"2": "SW_G", "1": "GND", "3": None}),
    C("10uF", "VSW", "GND", C0805),
    Part(ref("U"), "Regulator_Switching:TPS63001", "TPS63001", "Package_SON:Texas_DRC0010J_ThermalVias",
         {"5": "VSW", "8": "VSW", "6": "VSW", "7": "VSW", "4": "BB_L1", "2": "BB_L2",
          "1": "+3V3", "10": "+3V3", "9": "GND", "3": "GND"}),
    Part(ref("L"), "Device:L_Small", "2.2uH 2A", "Inductor_SMD:L_Bourns-SRN4018", {"1": "BB_L1", "2": "BB_L2"}),
    C("10uF", "VSW", "GND", C0805),
    C("100nF", "VSW", "GND"),
    C("22uF", "+3V3", "GND", C0805),
    C("22uF", "+3V3", "GND", C0805),
    C("100nF", "+3V3", "GND"),
    TP("VSW", "VSW = VSYS when ON"),
    TP("+3V3", "+3V3 3.30V"),
    FLAG("VSW"),
], note="PS/SYNC tied to VIN = fixed-frequency PWM (power-save off), lowest audio/RF noise.")

pw.block("Filtered rails", [
    FB("600R@100MHz 0.5A", "+3V3", "+3.3VA"),
    C("10uF", "+3.3VA", "GND", C0805),
    C("100nF", "+3.3VA", "GND"),
    FB("120R@100MHz 3A", "VSW", "VRF_V", L1206),
    FB("120R@100MHz 3A", "VSW", "VRF_U", L1206),
    FB("120R@100MHz 2A", "VSW", "VAMP", L0805),
    C("10uF", "VAMP", "GND", C0805),
    TP("+3.3VA", "+3.3VA 3.30V"),
    TP("VAMP", "VAMP = VSW"),
    FLAG("+3.3VA"), FLAG("VRF_V"), FLAG("VRF_U"), FLAG("VAMP"), FLAG("GND"),
    SCOPE_GND("power"),
], note="+3.3VA: analog (AD8307, ADS1115, bias). VRF_V / VRF_U: one supply branch per SA818. VAMP: audio amps.")


# ====================================================================== RADIOS
def radio_sheet(band, base, page):
    """One SA818 channel: module, control, decoupling, low-pass filters, coupler, antenna."""
    global ref
    ref = Refs(base)
    b = band[0]  # 'V' or 'U'
    s = f"_{b}"
    uart = "A" if b == "V" else "B"
    vhf = b == "V"
    sh = proj.add_sheet(Sheet(f"Radio {band}", f"radio_{band.lower()}.kicad_sch",
                              f"Radio {band}: SA818S-{b}, filters, coupler", page))
    byp = "2.2nF" if vhf else "220pF"
    sh.block(f"SA818S-{b} module ({'134-174' if vhf else '400-480'} MHz)", [
        Part(ref("U"), "sa818_radio:SA818", f"SA818S-{b}", "sa818_radio:SA818",
             {"18": "MIC_IN" + s, "5": "PTT" + s + "_N", "6": "SA_PD" + s, "7": "SA_HL" + s, "12": "RF_SA" + s,
              "2": None, "4": None, "11": None, "13": None, "14": None, "15": None,
              "8": "VRF" + s, "16": "SA_RXD" + s, "17": "SA_TXD" + s, "1": "SA_SQ_RAW" + s, "3": "AF_OUT" + s,
              "9": "GND"}),
        R("1k", f"UART_{uart}_TX", "SA_RXD" + s),
        R("1k", "SA_TXD" + s, f"UART_{uart}_RX"),
        R("1k", "SA_SQ_RAW" + s, "SQ" + s),
        R("100k", "+3V3", "SQ" + s),
        R("100k", "SA_PD" + s, "GND"),
        NMOS("2N7002", "HL_LOW" + s, "GND", "SA_HL" + s),
        R("100k", "HL_LOW" + s, "GND"),
        C(byp, "MIC_IN" + s, "GND"),
        C(byp, "AF_OUT" + s, "GND"),
        C(byp, "PTT" + s + "_N", "GND"),
        R("100", "MIC_SUM", "MIC_IN" + s),
        TP("PTT" + s + "_N", "PTT 3.3V RX / 0V TX"),
        TP("SQ" + s, "SQ 3.3V idle / 0V signal"),
        TP("SA_RXD" + s, f"UART {uart} TX 9600"),
        TP("SA_TXD" + s, f"UART {uart} RX 9600"),
        TP("AF_OUT" + s, "AF out (audio)"),
    ], note=f"UART {uart} of the SC16IS752. H/L is open-drain only (float = 1 W, low = 0.5 W). "
            f"RF bypass caps {byp} on MIC/AF/PTT keep the transmitter out of the audio and logic.")
    sh.block("Supply decoupling + temperature", [
        CP("470uF 10V low-ESR", "VRF" + s, "GND"),
        C("22uF", "VRF" + s, "GND", C0805),
        C("100nF", "VRF" + s, "GND"),
        C("100pF", "VRF" + s, "GND"),
        Part(ref("TH"), "Device:Thermistor_NTC", "10k B3950", R0603, {"1": "NTC" + s, "2": "GND"}),
        R("10k", "+3.3VA", "NTC" + s),
        C("100nF", "NTC" + s, "GND"),
        TP("VRF" + s, "VRF = VSW (sags <0.2V in TX)"),
        TP("NTC" + s, "NTC ~1.65V @25C"),
    ], note="Place the caps at the VBAT pin, the NTC under/next to the module.")
    filt1 = "LFCN-160+" if vhf else "LFCN-490+"
    filt2 = "LFCN-160+" if vhf else "LFCN-490+ or 0R 1206"
    sh.block(f"RF path: SA818 -> {filt1} x2 -> directional coupler -> antenna", [
        Part(ref("FL"), "RF_Filter:LFCN-160" if vhf else "RF_Filter:LFCN-490", filt1, "Filter:Filter_Mini-Circuits_FV1206",
             {"1": "RF_SA" + s, "3": "RF_MID" + s, "2": "GND"}),
        Part(ref("FL"), "RF_Filter:LFCN-160" if vhf else "RF_Filter:LFCN-490", filt2, "Filter:Filter_Mini-Circuits_FV1206",
             {"1": "RF_MID" + s, "3": "RF_FILT" + s, "2": "GND"}),
        Part(ref("DC"), "sa818_radio:DirCoupler", "DirCoupler", "sa818_radio:DirCoupler_Microstrip",
             {"1": "RF_FILT" + s, "2": "RF_ANT" + s, "3": "CPL_FWD" + s, "4": "CPL_FWD_T" + s,
              "5": "CPL_REF" + s, "6": "CPL_REF_T" + s}),
        R("51 1%", "CPL_FWD_T" + s, "GND", R1206),
        R("51 1%", "CPL_REF_T" + s, "GND", R1206),
        SMAc(f"ANTENNA {band}", "RF_ANT" + s),
        SCOPE_GND(f"RF {band}"),
    ], note=("VHF: two LFCN-160+ in series (one gives only ~15 dB at the 290 MHz 2nd harmonic)." if vhf else
             "UHF: one LFCN-490+ gives ~49 dB at 870 MHz; FL2 may be a 0R 1206.")
       + " All RF nets are 50 ohm grounded coplanar lines; no test points on RF.")


radio_sheet("VHF", 100, 3)
radio_sheet("UHF", 200, 4)

# ====================================================================== SWR
ref = Refs(300)
sw = proj.add_sheet(Sheet("SWR meter", "swr.kicad_sch", "SWR / power meters (4x AD8307)", 5))
for band in ("V", "U"):
    for ch, cpl in (("FWD", "CPL_FWD"), ("REF", "CPL_REF")):
        p = f"{ch}_{band}_"
        out = f"{ch}_{band}"
        sw.block(f"{'VHF' if band == 'V' else 'UHF'} {ch} detector", [
            R("52.3 1%", f"{cpl}_{band}", "GND"),
            C("10nF", f"{cpl}_{band}", p + "INP"),
            C("10nF", p + "INM", "GND"),
            Part(ref("U"), "sa818_radio:AD8307", "AD8307ARZ", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
                 {"8": p + "INP", "1": p + "INM", "6": "+3.3VA", "4": out, "3": None, "5": None,
                  "7": p + "VPS", "2": "GND"}),
            R("4.7", "+3.3VA", p + "VPS"),
            C("100nF", p + "VPS", "GND"),
            C("10nF", out, "GND"),
            TP(out, "0.3-2.5V (25mV/dB)"),
            FLAG(p + "VPS"),
        ])
sw.texts.append(("AD8307: 25 mV/dB, intercept about -84 dBm. P[dBm] = V/0.025 - 84 + coupling loss. "
                 "Coupler target about -30 dB at 435 MHz and -40 dB at 145 MHz. Calibrate each band in firmware.",
                 15.24, 270, 1.5))

# ====================================================================== CONTROL
ref = Refs(400)
ct = proj.add_sheet(Sheet("Control", "control.kicad_sch",
                          "Control: I2C, UARTs, PTT logic, watchdog", 6, paper="A2"))
ct.block("SC16IS752 dual UART (I2C 0x4D): UART A = VHF, UART B = UHF", [
    Part(ref("U"), "sa818_radio:SC16IS752", "SC16IS752IPW", "Package_SO:TSSOP-28_4.4x9.7mm_P0.65mm",
         {"8": "+3V3", "22": "GND", "5": "UB_RST_N", "15": "IO_INT", "10": "GND", "11": "GND", "12": None,
          "13": "I2C_SCL", "14": "I2C_SDA", "9": "+3V3", "6": "UB_X1", "7": "UB_X2",
          "3": "UART_A_TX", "4": "UART_A_RX", "1": None, "2": "GND",
          "23": "UART_B_TX", "24": "UART_B_RX", "17": "UB_RTSB_CTSB", "16": "UB_RTSB_CTSB",
          "18": "AF_EN_V", "19": "AF_EN_U", "20": "HS_MIC_EN", "21": "HP_DET",
          "25": "TP_UB_GPIO4", "26": "TP_UB_GPIO5", "27": "TP_UB_GPIO6", "28": "TP_UB_GPIO7"}),
    C("100nF", "+3V3", "GND"),
    R("10k", "+3V3", "UB_RST_N"),
    C("100nF", "UB_RST_N", "GND"),
    Part(ref("Y"), "Device:Crystal_GND24_Small", "14.7456MHz", "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm",
         {"1": "UB_X1", "3": "UB_X2", "2": "GND", "4": "GND"}),
    C("22pF", "UB_X1", "GND"),
    C("22pF", "UB_X2", "GND"),
    R("100k", "+3V3", "AF_EN_V"),
    R("100k", "+3V3", "AF_EN_U"),
    R("100k", "HS_MIC_EN", "GND"),
    TP("TP_UB_GPIO4", "spare GPIO4"), TP("TP_UB_GPIO5", "spare GPIO5"),
    TP("TP_UB_GPIO6", "spare GPIO6"), TP("TP_UB_GPIO7", "spare GPIO7"),
    TP("UART_A_TX", "UART A TX (VHF)"), TP("UART_B_TX", "UART B TX (UHF)"),
], note="A1=A0=GND -> 7-bit address 0x4D (CHECK against the NXP address table). GPIO0/1 = RX audio enable VHF/UHF "
        "(pull-up: on after reset), GPIO2 = headset mic bias, GPIO3 = headphone detect.")

ct.block("TCA9554 #1 (0x20): radio control", [
    Part(ref("U"), "Interface_Expansion:TCA9554PW", "TCA9554PW", "Package_SO:TSSOP-16_4.4x5mm_P0.65mm",
         {"16": "+3V3", "8": "GND", "1": "GND", "2": "GND", "3": "GND",
          "14": "I2C_SCL", "15": "I2C_SDA", "13": "IO_INT",
          "4": "PTT_REQ", "5": "BAND_SEL", "6": "WD_KICK", "7": "SA_PD_V",
          "9": "SA_PD_U", "10": "HL_LOW_V", "11": "HL_LOW_U", "12": "PTT_BTN"}),
    C("100nF", "+3V3", "GND"),
    R("100k", "PTT_REQ", "GND"),
    R("100k", "BAND_SEL", "GND"),
    R("100k", "WD_KICK", "GND"),
], note="P0 PTT request (1 = TX) | P1 band (0 = VHF, 1 = UHF) | P2 watchdog kick (toggle <1 s while TX) | "
        "P3/P4 SA818 PD VHF/UHF | P5/P6 low power VHF/UHF | P7 PTT button (in). Reset = all inputs -> RX, sleep.")

ct.block("TCA9554 #2 (0x21): user interface", [
    Part(ref("U"), "Interface_Expansion:TCA9554PW", "TCA9554PW", "Package_SO:TSSOP-16_4.4x5mm_P0.65mm",
         {"16": "+3V3", "8": "GND", "1": "+3V3", "2": "GND", "3": "GND",
          "14": "I2C_SCL", "15": "I2C_SDA", "13": "IO_INT",
          "4": "ENC_A", "5": "ENC_B", "6": "ENC_SW", "7": "SQ_V",
          "9": "SQ_U", "10": "AMP_EN", "11": "MIC_BIAS_EN", "12": "TP_IO2_P7"}),
    C("100nF", "+3V3", "GND"),
    R("100k", "AMP_EN", "GND"),
    R("100k", "MIC_BIAS_EN", "GND"),
    TP("TP_IO2_P7", "spare P7"),
], note="P0/P1/P2 encoder A/B/push | P3/P4 squelch VHF/UHF (in) | P5 speaker amp enable | P6 internal mic bias | P7 spare.")

ct.block("PTT logic + hardware TX watchdog", [
    Part(ref("U"), "sa818_radio:74LVC1G123", "74LVC1G123", "Package_SO:VSSOP-8_2.3x2mm_P0.5mm",
         {"1": "WD_KICK", "2": "+3V3", "3": "+3V3", "6": "WD_C", "7": "WD_RC", "5": "WD_OK",
          "8": "+3V3", "4": "GND"}),
    R("470k", "+3V3", "WD_RC"),
    C("4.7uF X7R", "WD_C", "WD_RC", C0805),
    C("100nF", "+3V3", "GND"),
    Part(ref("U"), "74xGxx:74LVC1G00", "74LVC1G00", SOT23_5,
         {"1": "PTT_REQ", "2": "WD_OK", "4": "PTT_EN_N", "3": "GND", "5": "+3V3"}),
    C("100nF", "+3V3", "GND"),
    Part(ref("U"), "74xGxx:74LVC1G19", "74LVC1G19", SOT23_6,
         {"1": "BAND_SEL", "3": "PTT_EN_N", "6": "PTT_V_N", "4": "PTT_U_N", "2": "GND", "5": "+3V3"}),
    C("100nF", "+3V3", "GND"),
    TP("WD_OK", "WD_OK 3.3V while kicked"),
    TP("PTT_EN_N", "PTT_EN 3.3V idle / 0V TX"),
], note="WD_KICK falling edges on ~A retrigger the one-shot (B tied high). TX needs PTT_REQ = 1 AND a watchdog kick in the last ~2 s (470k x 4.7uF). If the ESP32 hangs, WD_OK drops "
        "and the transmitter stops. The 1-of-2 decoder can only ever key ONE radio (hardware interlock).")

ct.block("ADS1115 x2 (0x48, 0x49): power meters, temperatures, voltages", [
    Part(ref("U"), "Analog_ADC:ADS1115IDGS", "ADS1115IDGS", "Package_SO:TSSOP-10_3x3mm_P0.5mm",
         {"8": "+3.3VA", "3": "GND", "4": "FWD_V", "5": "REF_V", "6": "NTC_V",
          "7": "VBAT_SENSE", "1": "GND", "10": "I2C_SCL", "9": "I2C_SDA", "2": "GND"}),
    C("100nF", "+3.3VA", "GND"),
    Part(ref("U"), "Analog_ADC:ADS1115IDGS", "ADS1115IDGS", "Package_SO:TSSOP-10_3x3mm_P0.5mm",
         {"8": "+3.3VA", "3": "GND", "4": "FWD_U", "5": "REF_U", "6": "NTC_U",
          "7": "VIN_SENSE", "1": "+3.3VA", "10": "I2C_SCL", "9": "I2C_SDA", "2": "TP_ADC2_ALRT"}),
    C("100nF", "+3.3VA", "GND"),
    TP("TP_ADC1_ALRT", "spare pad"), TP("TP_ADC2_ALRT", "ADC2 ALERT"),
], note="#1: VHF fwd/ref, VHF temp, battery/2. #2: UHF fwd/ref, UHF temp, VIN x 0.18.")

ct.block("I2C bus + ESP32 host connector", [
    R("4.7k", "+3V3", "I2C_SDA"),
    R("4.7k", "+3V3", "I2C_SCL"),
    R("10k", "+3V3", "IO_INT"),
    Part(ref("J"), "Connector_Generic:Conn_02x05_Odd_Even", "TO ESP32 (CYD)",
         "Connector_PinHeader_2.54mm:PinHeader_2x05_P2.54mm_Vertical",
         {"1": "+3V3", "2": "+3V3", "3": "GND", "4": "GND", "5": "I2C_SDA", "6": "I2C_SCL",
          "7": "IO_INT", "8": "GND", "9": "AUD_RX_ESP", "10": "AUD_TX_ESP"}),
    TP("I2C_SDA", "SDA 3.3V idle"), TP("I2C_SCL", "SCL 3.3V idle"), TP("IO_INT", "INT 3.3V idle, 0V = event"),
    SCOPE_GND("digital"),
], note="I2C map: 0x20 TCA#1, 0x21 TCA#2, 0x48/0x49 ADS1115, 0x4D SC16IS752, 0x6A BQ25895. "
        "IO_INT is a wired-OR of TCA#1, TCA#2, SC16IS752 and BQ25895 (all open-drain). "
        "J6: 1,2 +3V3 out | 3,4,8 GND | 5 SDA | 6 SCL | 7 INT | 9 RX audio -> ESP ADC1 | 10 ESP DAC -> TX audio.")

# ====================================================================== AUDIO
ref = Refs(500)
au = proj.add_sheet(Sheet("Audio", "audio.kicad_sch",
                          "Audio: mixer, speaker, headset, mics", 7, paper="A2"))
au.block("RX audio: per-band enable switches + mixer", [
    C("1uF", "AF_OUT_V", "AFB_V"),
    C("1uF", "AF_OUT_U", "AFB_U"),
    R("100k", "+3.3VA", "AFB_V"), R("100k", "AFB_V", "GND"),
    R("100k", "+3.3VA", "AFB_U"), R("100k", "AFB_U", "GND"),
    Part(ref("U"), "sa818_radio:74LVC2G66", "74LVC2G66", "Package_SO:VSSOP-8_2.3x2mm_P0.5mm",
         {"1": "AFB_V", "2": "AFS_V", "7": "AF_EN_V", "5": "AFB_U", "6": "AFS_U", "3": "AF_EN_U",
          "8": "+3.3VA", "4": "GND"}),
    C("100nF", "+3.3VA", "GND"),
    R("10k", "AFS_V", "AF_MIX"),
    R("10k", "AFS_U", "AF_MIX"),
    R("100k", "+3.3VA", "AF_MIX"), R("100k", "AF_MIX", "GND"),
    TP("AF_MIX", "AF_MIX 1.65V DC + audio"),
], note="Signals are biased at 1.65 V so the analog switch passes them. AF_EN high = that band is heard "
        "(speaker, headset and web audio). Both on = dual watch.")

au.block("Speaker amplifier (PAM8302, 2.5 W class-D)", [
    C("1uF", "AF_MIX", "PAM_INP_C"),
    R("10k", "PAM_INP_C", "PAM_INP"),
    C("1uF", "GND", "PAM_INN_C"),
    R("10k", "PAM_INN_C", "PAM_INN"),
    Part(ref("U"), "Amplifier_Audio:PAM8302AAS", "PAM8302AASCR", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
         {"1": "AMP_EN", "3": "PAM_INP", "4": "PAM_INN", "5": "SPK_P", "8": "SPK_N",
          "6": "VAMP", "7": "GND"}),
    C("10uF", "VAMP", "GND", C0805),
    C("100nF", "VAMP", "GND"),
    JST("SPEAKER 8R", "SPK_P", "SPK_N"),
], note="Firmware turns AMP_EN off when a headset is plugged in (HP_DET high). "
        "SPK_P/SPK_N are bridged PWM: never probe them with a grounded scope probe.")

au.block("Headset jack (3.5 mm TRRS, CTIA) + headphone driver", [
    C("1uF", "AF_MIX", "HP_IN"),
    R("10k", "HP_IN", "HP_INA_N"),
    R("20k", "HP_OUTA", "HP_INA_N"),
    R("10k", "HP_IN", "HP_INB_N"),
    R("20k", "HP_OUTB", "HP_INB_N"),
    R("47k", "VAMP", "HP_REF"), R("47k", "HP_REF", "GND"),
    C("10uF", "HP_REF", "GND", C0805),
    Part(ref("U"), "sa818_radio:TDA1308", "TDA1308", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
         {"3": "HP_REF", "2": "HP_INA_N", "5": "HP_REF", "6": "HP_INB_N", "1": "HP_OUTA", "7": "HP_OUTB",
          "8": "VAMP", "4": "GND"}),
    C("100nF", "VAMP", "GND"),
    CP("100uF 10V", "HP_OUTA", "HP_L", CPOL_S),
    CP("100uF 10V", "HP_OUTB", "HP_R", CPOL_S),
    R("10k", "HP_L", "GND"), R("10k", "HP_R", "GND"),
    Part(ref("J"), "Connector_Audio:AudioJack4_SwitchTR1", "HEADSET 3.5mm TRRS", "Connector_Audio:Jack_3.5mm_PJ31060-I_Horizontal",
         {"T": "HP_L", "TN": "HP_DET", "R1": "HP_R", "R1N": None, "R2": "GND", "S": "HS_MIC"}),
    R("100k", "+3V3", "HP_DET"),
    R("1k", "HS_MIC_EN", "HS_BIAS_F"),
    C("10uF", "HS_BIAS_F", "GND", C0805),
    R("2.2k", "HS_BIAS_F", "HS_MIC"),
    C("1nF", "HS_MIC", "GND"),
    C("1uF", "HS_MIC", "HS_MIC_AC"),
    R("1k", "HS_MIC_AC", "MIC_SUM"),
    TP("HP_DET", "HP_DET 0V / 3.3V plugged"),
], note="CTIA: tip L, ring1 R, ring2 GND, sleeve mic. TN opens when a plug is inserted -> HP_DET goes high. "
        "TDA1308 gain -2, both channels carry the same mono audio.")

au.block("Microphones + ESP32 DAC -> MIC_SUM -> both SA818 MIC_IN", [
    JST("MIC electret (internal)", "MIC_EL", "GND"),
    R("1k", "MIC_BIAS_EN", "MIC_BIAS_F"),
    C("10uF", "MIC_BIAS_F", "GND", C0805),
    R("2.2k", "MIC_BIAS_F", "MIC_EL"),
    C("1uF", "MIC_EL", "MIC_EL_AC"),
    R("1k", "MIC_EL_AC", "MIC_SUM"),
    C("1uF", "AUD_TX_ESP", "AUD_TX_AC"),
    R("10k", "AUD_TX_AC", "MIC_SUM"),
    R("1.2k", "MIC_SUM", "GND"),
    TP("MIC_SUM", "MIC_SUM (mV audio)"),
], note="Each source is muted by switching off its bias (internal: MIC_BIAS_EN, headset: HS_MIC_EN) or by keeping the "
        "DAC idle. Only the keyed SA818 transmits, so both MIC_IN pins can share MIC_SUM. Tune R values for deviation.")

au.block("RX audio to ESP32 ADC (web audio)", [
    C("1uF", "AF_MIX", "AUD_RX_B"),
    R("100k", "+3.3VA", "AUD_RX_B"),
    R("100k", "AUD_RX_B", "GND"),
    R("1k", "AUD_RX_B", "AUD_RX_ESP"),
    C("10nF", "AUD_RX_ESP", "GND"),
    SCOPE_GND("audio"),
], note="Biased at 1.65 V, RC low-pass ~16 kHz. Use an ADC1 pin on the ESP32 (works with Wi-Fi).")

# ====================================================================== UI + MECHANICAL
ref = Refs(600)
ui = proj.add_sheet(Sheet("UI and mechanics", "ui.kicad_sch",
                          "UI: PTT, encoder, LEDs, mounting", 8))
ui.block("PTT button + rotary encoder", [
    JST("PTT BUTTON", "PTT_BTN", "GND"),
    R("10k", "+3V3", "PTT_BTN"),
    C("2.2nF", "PTT_BTN", "GND"),
    Part(ref("SW"), "Device:RotaryEncoder_Switch", "EC11 encoder + push",
         "Rotary_Encoder:RotaryEncoder_Alps_EC11E-Switch_Vertical_H20mm",
         {"A": "ENC_A", "B": "ENC_B", "C": "GND", "S1": "ENC_SW", "S2": "GND"}),
    R("10k", "+3V3", "ENC_A"), C("10nF", "ENC_A", "GND"),
    R("10k", "+3V3", "ENC_B"), C("10nF", "ENC_B", "GND"),
    R("10k", "+3V3", "ENC_SW"), C("10nF", "ENC_SW", "GND"),
], note="One PTT for both bands; the band is chosen on the display (BAND_SEL). Encoder: frequency/channel, push = menu.")

ui.block("TX / RX indicator LEDs (hardware driven)", [
    R("1k", "+3V3", "LED_TXV_A"), LEDp("RED TX VHF", "LED_TXV_A", "PTT_V_N"),
    R("1k", "+3V3", "LED_TXU_A"), LEDp("RED TX UHF", "LED_TXU_A", "PTT_U_N"),
    PMOS("BSS84", "SQ_V", "+3V3", "LED_RXV_D", lib="Transistor_FET:BSS84"),
    R("1k", "LED_RXV_D", "LED_RXV_A"), LEDp("GREEN RX VHF", "LED_RXV_A", "GND"),
    PMOS("BSS84", "SQ_U", "+3V3", "LED_RXU_D", lib="Transistor_FET:BSS84"),
    R("1k", "LED_RXU_D", "LED_RXU_A"), LEDp("GREEN RX UHF", "LED_RXU_A", "GND"),
], note="TX LEDs light from the actual PTT lines; RX LEDs from the squelch outputs. They work even if the ESP32 is stuck.")

ui.block("Mounting holes (M3, grounded)", [
    Part(ref("H"), "Mechanical:MountingHole_Pad", "M3", "MountingHole:MountingHole_3.2mm_M3_Pad_Via", {"1": "GND"})
    for _ in range(4)
])

# ====================================================================== ROOT
root = Sheet("Root", NAME + ".kicad_sch", "SA818 dual-band radio board - overview", 1)
root.texts += [
    ("SA818 DUAL-BAND VHF/UHF RADIO BOARD  (Rev B)", 25.4, 25.4, 3.0),
    ("Sub-sheets below. Nets with the same global label name are connected across sheets.", 25.4, 33.02, 1.5),
    ("RF:  SA818S-V -> 2x LFCN-160+ -> coupler -> SMA 'ANTENNA VHF'    |    SA818S-U -> LFCN-490+ (+opt. 2nd) -> coupler -> SMA 'ANTENNA UHF'", 25.4, 135, 1.5),
    ("CONTROL: ESP32 (CYD) via J6, I2C only: SC16IS752 (2x UART to the radios), 2x TCA9554, 2x ADS1115, BQ25895", 25.4, 142, 1.5),
    ("PTT: one button, band chosen in firmware. 74LVC1G19 keys only one radio; a 74LVC1G123 watchdog drops TX if the ESP32 stops.", 25.4, 149, 1.5),
    ("POWER: USB-C 5 V or DC jack 5-12 V -> BQ25895 (charges the 18650 and runs the radio at the same time) -> VSYS -> switch -> 3.3 V + radios", 25.4, 156, 1.5),
    ("AUDIO: both bands -> mute switches -> mixer -> speaker (PAM8302), headset (TDA1308), ESP32 ADC. Mic: internal, headset or ESP32 DAC -> both MIC_IN", 25.4, 163, 1.5),
    ("TEST POINTS show the expected reading as their value. GND loops (scope ground): power, RF VHF, RF UHF, digital, audio.", 25.4, 175, 1.5),
    ("SAFETY: never transmit without an antenna or 50 ohm dummy load on BOTH SMA outputs you key. LFCN filters: max 8 W.", 25.4, 182, 1.5),
    ("CHECK BEFORE ORDERING: BQ25895 ILIM/TS values, SC16IS752 address pins, 74LVC1G123 timing (TI/NXP datasheets).", 25.4, 189, 1.5),
]

if __name__ == "__main__":
    os.makedirs(os.path.join(OUT, "lib"), exist_ok=True)
    errors, nets = proj.validate()
    if errors:
        print("\n".join(errors))
        sys.exit(1)
    write_custom_library(os.path.join(OUT, "lib", "sa818_radio.kicad_sym"))
    for f in os.listdir(OUT):  # drop sheets that no longer exist
        if f.endswith(".kicad_sch") and f not in {s.filename for s in proj.sheets} | {NAME + ".kicad_sch"}:
            os.remove(os.path.join(OUT, f))
    proj.write(OUT, root)
    with open(os.path.join(OUT, "nets.json"), "w") as fh:
        json.dump({k: sorted(v) for k, v in sorted(nets.items())}, fh, indent=1)
    blocks = []
    for sh in proj.sheets:
        for title, parts, _ in sh.blocks:
            blocks.append({"sheet": sh.name, "block": title,
                           "parts": [p.ref for p in parts if not p.ref.startswith("#")]})
    with open(os.path.join(OUT, "blocks.json"), "w") as fh:
        json.dump(blocks, fh, indent=1)
    print(f"OK: {sum(1 for s in proj.sheets for _ in s.parts())} parts, {len(nets)} nets")
