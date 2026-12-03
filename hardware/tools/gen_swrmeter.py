#!/usr/bin/env python3
"""Generate the KiCad schematic of the PWR/SWR meter (144 + 430 MHz, 50 W).

Run:  python3 hardware/tools/gen_swrmeter.py
Output goes to hardware/pwr-swr-meter/.
The circuit is described below as plain data (parts + net names); the schematic
files are regenerated from it, so edit this file, not the .kicad_sch.

Coupler numbers come from cpl_solver.py (2D field solver):
JLCPCB 2-layer 1.6 mm FR4 (er 4.5), 50 ohm line 2.6 mm wide with the top GND pour 1.5 mm away.
Coupled line 2.6 mm, gap 1.2 mm, 16 mm long: about -37 dB at 145 MHz and -27 dB at 435 MHz
(with end compensation). Plain microstrip directivity would be only ~12 dB because kc != kl;
printed compensation capacitors (B.Cu pads under the main line, ~0.067 pF per end) equalise them.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import schgen  # noqa: E402
from schgen import Part, Sheet, Project  # noqa: E402
from symlib import write_custom_library, PWRSWR_SYMBOLS  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "pwr-swr-meter")
NAME = "pwr-swr-meter"

schgen.COMMENT = "PWR/SWR meter 144/430 MHz 50 W - "
schgen.POWER_SYMBOLS.update({"+5V": "power:+5V", "+5VA": "power:+5VA"})

R0603 = "Resistor_SMD:R_0603_1608Metric"
R0805 = "Resistor_SMD:R_0805_2012Metric"
R1206 = "Resistor_SMD:R_1206_3216Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"
C1206 = "Capacitor_SMD:C_1206_3216Metric"
L0603 = "Inductor_SMD:L_0603_1608Metric"
SOT23 = "Package_TO_SOT_SMD:SOT-23"
TPPAD = "TestPoint:TestPoint_Pad_D1.0mm"


class Refs:
    def __init__(self, base):
        self.base, self.n = base, {}

    def __call__(self, prefix):
        self.n[prefix] = self.n.get(prefix, 0) + 1
        return f"{prefix}{self.base + self.n[prefix]}"


ref = Refs(0)


def R(value, a, b, fp=R0603):
    return Part(ref("R"), "Device:R_Small", value, fp, {"1": a, "2": b})


def C(value, a, b, fp=C0603):
    return Part(ref("C"), "Device:C_Small", value, fp, {"1": a, "2": b})


def L(value, a, b, fp=L0603):
    return Part(ref("L"), "Device:L_Small", value, fp, {"1": a, "2": b})


def FB(value, a, b, fp=L0603):
    return Part(ref("FB"), "Device:FerriteBead_Small", value, fp, {"1": a, "2": b})


def DS(value, anode, cathode, fp="Diode_SMD:D_SMA"):
    return Part(ref("D"), "Device:D_Schottky_Small", value, fp, {"2": anode, "1": cathode})


def NFET(g, s, d):
    return Part(ref("Q"), "Transistor_FET:AO3400A", "AO3400A", SOT23, {"1": g, "2": s, "3": d})


_flag = [0]


def FLAG(net):
    _flag[0] += 1
    return Part(f"#FLG{_flag[0]:02d}", "power:PWR_FLAG", "PWR_FLAG", "", {"1": net})


def TP(net, expect):
    return Part(ref("TP"), "Connector:TestPoint", expect, TPPAD, {"1": net})


def HDR(value, pins, fp):
    lib = f"Connector_Generic:Conn_01x{len(pins):02d}"
    return Part(ref("J"), lib, value, fp, {str(i + 1): n for i, n in enumerate(pins)})


proj = Project(NAME, "PWR/SWR meter 144/430 MHz, 50 W", "2026-12-03", "A")

# ====================================================================== POWER
ref = Refs(0)
pw = proj.add_sheet(Sheet("Power", "power.kicad_sch", "Power: 7-28 V input, USB-C, 5 V buck, 3.3 V", 2))
pw.block("Inputs: DC jack 7-28 V (same supply as the transceiver) and USB-C 5 V", [
    Part(ref("J"), "Connector:Barrel_Jack_Switch", "DC 7-28V 5.5/2.1 (centre +)",
         "Connector_BarrelJack:BarrelJack_CUI_PJ-063AH_Horizontal", {"1": "VIN_RAW", "2": "GND", "3": None}),
    Part(ref("F"), "Device:Polyfuse_Small", "1A hold 30V", "Fuse:Fuse_1206_3216Metric", {"1": "VIN_RAW", "2": "VIN_F"}),
    DS("B5819W", "VIN_F", "VIN_P", "Diode_SMD:D_SOD-123"),
    Part(ref("D"), "Device:D_TVS", "SMAJ28A", "Diode_SMD:D_SMA", {"1": "GND", "2": "VIN_P"}),
    C("10uF 50V", "VIN_P", "GND", C1206),
    C("100nF 50V", "VIN_P", "GND"),
    R("100k 1%", "VIN_P", "VIN_SENSE"),
    R("10k 1%", "VIN_SENSE", "GND"),
    C("100nF", "VIN_SENSE", "GND"),
    TP("VIN_P", "VIN 6.5-27.5V"),
    Part(ref("J"), "Connector:USB_C_Receptacle_PowerOnly_6P", "USB-C 5V",
         "Connector_USB:USB_C_Receptacle_GCT_USB4125-xx-x_6P_TopMnt_Horizontal",
         {"A9": "VBUS_C", "A12": "GND", "A5": "USB_CC1", "B5": "USB_CC2", "S1": "GND"}),
    R("5.1k", "USB_CC1", "GND"),
    R("5.1k", "USB_CC2", "GND"),
    Part(ref("F"), "Device:Polyfuse_Small", "1A hold", "Fuse:Fuse_1206_3216Metric", {"1": "VBUS_C", "2": "VBUS_F"}),
    DS("B5819W", "VBUS_F", "+5V", "Diode_SMD:D_SOD-123"),
    FLAG("VIN_P"),
], note="B5819W = reverse-polarity protection. SMAJ28A clamps spikes (LMR16006 abs. max 44 V). "
        "VIN_SENSE = VIN/11 -> ADS1115 AIN3 (supply voltage on the display). Both inputs may be connected.")

pw.block("5 V buck (LMR16006, 0.6 A) + 3.3 V LDO", [
    Part(ref("U"), "Regulator_Switching:LMR16006YQ", "LMR16006YDDCR", "Package_TO_SOT_SMD:SOT-23-6",
         {"5": "VIN_P", "4": "VIN_P", "1": "BUCK_CB", "6": "BUCK_SW", "3": "BUCK_FB", "2": "GND"}),
    C("100nF", "BUCK_CB", "BUCK_SW"),
    DS("SS36", "GND", "BUCK_SW"),
    L("22uH 1A", "BUCK_SW", "BUCK_OUT", "Inductor_SMD:L_Bourns-SRN4018"),
    R("100k 1%", "BUCK_OUT", "BUCK_FB"),
    R("16.9k 1%", "BUCK_FB", "GND"),
    C("22uF 10V", "BUCK_OUT", "GND", C0805),
    C("22uF 10V", "BUCK_OUT", "GND", C0805),
    DS("B5819W", "BUCK_OUT", "+5V", "Diode_SMD:D_SOD-123"),
    C("22uF 10V", "+5V", "GND", C0805),
    C("100nF", "+5V", "GND"),
    Part(ref("U"), "Regulator_Linear:AP2112K-3.3", "AP2112K-3.3", "Package_TO_SOT_SMD:SOT-23-5",
         {"1": "+5V", "3": "+5V", "2": "GND", "5": "+3V3"}),
    C("10uF", "+3V3", "GND", C0805),
    C("100nF", "+3V3", "GND"),
    TP("+5V", "+5V 4.6-5.0V"),
    TP("+3V3", "+3V3 3.30V"),
    FLAG("+5V"),
], note="Buck output 0.765 V x (1 + 100k/16.9k) = 5.3 V, minus the B5819W = ~5.0 V. Load: CYD or ESP32-C3 + display "
        "~350 mA peak with Wi-Fi.")

pw.block("Filtered analog rails", [
    FB("600R@100MHz", "+5V", "+5VA"),
    C("10uF", "+5VA", "GND", C0805),
    C("100nF", "+5VA", "GND"),
    FB("600R@100MHz", "+3V3", "+3.3VA"),
    C("10uF", "+3.3VA", "GND", C0805),
    C("100nF", "+3.3VA", "GND"),
    FLAG("+5VA"), FLAG("+3.3VA"), FLAG("GND"),
], note="+5VA: AD8307, MCP6002, LM339. +3.3VA: ADS1115, comparator references, alarm trimmer.")

pw.block("Mounting holes (M3, grounded: also the RF ground to the box)", [
    Part(ref("H"), "Mechanical:MountingHole_Pad", "M3", "MountingHole:MountingHole_3.2mm_M3_Pad_Via", {"1": "GND"})
    for _ in range(4)
])

# ====================================================================== RF
ref = Refs(100)
rf = proj.add_sheet(Sheet("RF", "rf.kicad_sch", "RF: N connectors, couplers, band detector", 3))
rf.block("Through line: N 'TX' -> FWD coupler -> REF coupler -> N 'ANT' (50 ohm, 2.6 mm)", [
    Part(ref("J"), "Connector:Conn_Coaxial", "N female 'TX' (from radio)", "pwrswr:N_Jack_Panel_Edge",
         {"1": "RF_IN", "2": "GND"}),
    Part(ref("CT"), "pwrswr:CapTap", "CapTap ~0.15pF", "pwrswr:CapTap_0p15pF", {"1": "BAND_TAP"}),
    Part(ref("DC"), "pwrswr:Coupler", "FWD coupler 16mm", "pwrswr:Coupler_50W_16mm",
         {"1": "RF_IN", "2": "RF_MID", "3": "CPL_FWD", "4": "CPL_FWD_T"}),
    Part(ref("DC"), "pwrswr:Coupler", "REF coupler 16mm", "pwrswr:Coupler_50W_16mm",
         {"1": "RF_MID", "2": "RF_OUT", "3": "CPL_REF_T", "4": "CPL_REF"}),
    R("51 1% 1206", "CPL_FWD_T", "GND", R1206),
    R("51 1% 1206", "CPL_REF_T", "GND", R1206),
    Part(ref("J"), "Connector:Conn_Coaxial", "N female 'ANT'", "pwrswr:N_Jack_Panel_Edge",
         {"1": "RF_OUT", "2": "GND"}),
], note="Backward coupling: the FWD line's port is at the TX end, the REF line's port at the ANT end; the other "
        "ends are terminated in 51 ohm. Max 50 W continuous. The PCB is symmetrical only electrically: TX and ANT "
        "must not be swapped (FWD and REF would swap).")

rf.block("Band detector: 145 MHz vs 435 MHz (series-resonant branches + zero-bias Schottky)", [
    L("120nH", "BAND_TAP", "BV1"),
    C("10pF C0G", "BV1", "BV2"),
    R("100", "BV2", "GND"),
    DS("SMS7630", "BV2", "DET_V", "Diode_SMD:D_SOD-323"),
    C("10nF", "DET_V", "GND"),
    R("100k", "DET_V", "GND"),
    L("33nH", "BAND_TAP", "BU1"),
    C("3.9pF C0G", "BU1", "BU2"),
    R("100", "BU2", "GND"),
    DS("SMS7630", "BU2", "DET_U", "Diode_SMD:D_SOD-323"),
    C("10nF", "DET_U", "GND"),
    R("100k", "DET_U", "GND"),
    TP("DET_V", "DET_V (>DET_U on 2 m)"),
    TP("DET_U", "DET_U (>DET_V on 70 cm)"),
], note="120 nH + 10 pF resonate at 145 MHz, 33 nH + 3.9 pF at ~440 MHz. The branch at resonance gets ~9 dB more "
        "than the other, so the comparator (LM339 #3) tells the band. Valid above ~0.3 W.")

# ====================================================================== DETECTORS
ref = Refs(200)
dt = proj.add_sheet(Sheet("Detectors", "detectors.kicad_sch", "Detectors: 6 dB pads, 2x AD8307, buffers", 4))
for ch, cpl in (("FWD", "CPL_FWD"), ("REF", "CPL_REF")):
    p = ch + "_"
    dt.block(f"{ch} detector", [
        R("150 1206", cpl, "GND", R1206),
        R("37.4 1206", cpl, p + "ATT", R1206),
        R("150", p + "ATT", "GND"),
        R("52.3 1%", p + "ATT", "GND"),
        C("10nF", p + "ATT", p + "INP"),
        C("10nF", p + "INM", "GND"),
        Part(ref("U"), "pwrswr:AD8307", "AD8307ARZ", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
             {"8": p + "INP", "1": p + "INM", "6": "+5VA", "4": p + "LOG", "3": None, "5": None,
              "7": p + "VPS", "2": "GND"}),
        R("4.7", "+5VA", p + "VPS"),
        C("100nF", p + "VPS", "GND"),
        C("1nF", p + "LOG", "GND"),
        FLAG(p + "VPS"),
    ], note="6 dB pi pad (150/37.4/150) then the AD8307 50 ohm input (52.3 || 1.1k). 50 W at 435 MHz gives about "
            "+14 dBm at the AD8307 (max +16).")
dt.block("Buffers (AD8307 output is 12.5 kohm) + ADC feed", [
    Part(ref("U"), "pwrswr:MCP6002", "MCP6002-I/SN", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
         {"3": "FWD_LOG", "2": "FWD", "1": "FWD", "5": "REF_LOG", "6": "REF", "7": "REF",
          "8": "+5VA", "4": "GND"}),
    C("100nF", "+5VA", "GND"),
    R("1k", "FWD", "FWD_ADC"),
    C("10nF", "FWD_ADC", "GND"),
    R("1k", "REF", "REF_ADC"),
    C("10nF", "REF_ADC", "GND"),
    TP("FWD", "FWD 0.3-2.5V (25mV/dB)"),
    TP("REF", "REF 0.3-2.5V (25mV/dB)"),
], note="P[dBm at the line] = V/0.025 - 84 + 6 (pad) + coupling (about 37 dB @145, 27 dB @435). "
        "SWR from the difference: RL[dB] = (FWD - REF)/0.025. Calibrated in firmware per band.")

# ====================================================================== ALARM
ref = Refs(300)
al = proj.add_sheet(Sheet("Alarm", "alarm.kicad_sch", "Hardware SWR alarm, band comparator, buzzer, FAULT output", 5))
al.block("LM339: SWR comparator, power gate, band, 1 s hold", [
    Part(ref("U"), "pwrswr:LM339", "LM339DR", "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm",
         {"7": "ALM_P", "6": "ALM_M", "1": "ALM_RAW",
          "5": "FWD", "4": "VMIN", "2": "ALM_RAW",
          "9": "DET_U", "8": "DET_V", "14": "BAND",
          "11": "ALM_HOLD", "10": "VREF1", "13": "HW_ALARM",
          "3": "+5VA", "12": "GND"}),
    C("100nF", "+5VA", "GND"),
    R("100k 1%", "REF", "ALM_P"),
    R("100k 1%", "ALM_TRIM", "ALM_P"),
    R("100k 1%", "FWD", "ALM_M"),
    R("100k 1%", "ALM_M", "GND"),
    R("82k", "+3.3VA", "VMIN"),
    R("100k", "VMIN", "GND"),
    C("100nF", "VMIN", "GND"),
    R("47k", "+3.3VA", "TRIM_TOP"),
    Part(ref("RV"), "Device:R_Potentiometer_Trim", "10k 25-turn (SWR alarm level)",
         "Potentiometer_THT:Potentiometer_Bourns_3296W_Vertical", {"1": "TRIM_TOP", "2": "ALM_TRIM", "3": "GND"}),
    C("100nF", "ALM_TRIM", "GND"),
    R("10k", "+3.3VA", "ALM_RAW"),
    Part(ref("D"), "Diode:1N4148W", "1N4148W", "Diode_SMD:D_SOD-123", {"2": "ALM_RAW", "1": "ALM_HOLD"}),
    C("1uF", "ALM_HOLD", "GND"),
    R("1M", "ALM_HOLD", "GND"),
    R("22k", "+3.3VA", "VREF1"),
    R("10k", "VREF1", "GND"),
    R("10k", "+3V3", "BAND"),
    R("10k", "+3V3", "HW_ALARM"),
    TP("ALM_TRIM", "TRIM 0-0.58V"),
    TP("HW_ALARM", "HW_ALARM 0V ok / 3.3V alarm"),
], note="#1: alarm when (REF+TRIM)/2 > FWD/2, i.e. return loss < TRIM/25mV (SWR 2.0 = 240 mV). "
        "#2: only above VMIN = 1.8 V (about 1 W on 2 m, 0.15 W on 70 cm). #1 and #2 are wired-AND. "
        "#4 holds the alarm ~1 s. #3: band (1 = 70 cm). TRIM is read by ADS1115 AIN2: the display shows the "
        "hardware alarm level in SWR while you turn RV301.")

al.block("Alarm outputs: buzzer (on the front panel), FAULT (open drain), red LED. Hardware OR firmware", [
    Part(ref("D"), "Diode:BAT54C", "BAT54C", SOT23, {"1": "HW_ALARM", "2": "BUZ_FW", "3": "BUZ_G"}),
    R("100k", "BUZ_G", "GND"),
    NFET("BUZ_G", "GND", "BUZ_K"),
    Part(ref("D"), "Diode:1N4148W", "1N4148W", "Diode_SMD:D_SOD-123", {"2": "BUZ_K", "1": "+5V"}),
    Part(ref("D"), "Diode:BAT54C", "BAT54C", SOT23, {"1": "HW_ALARM", "2": "FAULT_FW", "3": "FLT_G"}),
    R("100k", "FLT_G", "GND"),
    NFET("FLT_G", "GND", "FAULT_OUT"),
    Part(ref("D"), "Device:D_TVS", "SMAJ30A", "Diode_SMD:D_SMA", {"1": "GND", "2": "FAULT_OUT"}),
    Part(ref("J"), "Connector_Generic:Conn_01x02", "FAULT OUT (open drain, 30V 0.5A)",
         "Connector_JST:JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical", {"1": "FAULT_OUT", "2": "GND"}),
    NFET("FLT_G", "GND", "LED_R_K"),
    R("330", "+3V3", "LED_R_A"),
    R("1k", "+3V3", "LED_G_A"),
], note="FAULT_OUT pulls to GND on alarm: connect to the amplifier's or radio's PTT/inhibit line (it shorts PTT "
        "to GND = check polarity) or drive a relay (diode across the coil). The buzzer and FAULT can't be "
        "silenced by firmware while the hardware alarm is active.")

# ====================================================================== CONTROL
ref = Refs(400)
ct = proj.add_sheet(Sheet("Control", "control.kicad_sch", "Control: ADC, I/O expander, ESP32-C3 or CYD, display, panel", 6))
ct.block("ADS1115 (0x48) + TCA9554 (0x20)", [
    Part(ref("U"), "Analog_ADC:ADS1115IDGS", "ADS1115IDGS", "Package_SO:TSSOP-10_3x3mm_P0.5mm",
         {"8": "+3.3VA", "3": "GND", "4": "FWD_ADC", "5": "REF_ADC", "6": "ALM_TRIM",
          "7": "VIN_SENSE", "1": "GND", "10": "I2C_SCL", "9": "I2C_SDA", "2": None}),
    C("100nF", "+3.3VA", "GND"),
    Part(ref("U"), "Interface_Expansion:TCA9554PW", "TCA9554PW", "Package_SO:TSSOP-16_4.4x5mm_P0.65mm",
         {"16": "+3V3", "8": "GND", "1": "GND", "2": "GND", "3": "GND",
          "14": "I2C_SCL", "15": "I2C_SDA", "13": "I2C_INT",
          "4": "BAND", "5": "HW_ALARM", "6": "BUZ_FW", "7": "FAULT_FW",
          "9": "GND", "10": "GND", "11": "GND", "12": "GND"}),
    C("100nF", "+3V3", "GND"),
    R("100k", "BUZ_FW", "GND"),
    R("100k", "FAULT_FW", "GND"),
    R("4.7k", "+3V3", "I2C_SDA"),
    R("4.7k", "+3V3", "I2C_SCL"),
    R("10k", "+3V3", "I2C_INT"),
], note="ADS1115: AIN0 FWD, AIN1 REF, AIN2 alarm trimmer, AIN3 supply/11. TCA9554: P0 BAND (in), P1 HW_ALARM (in), "
        "P2 buzzer (out), P3 FAULT (out), P4-P7 unused. INT fires on a band or alarm change.")

ct.block("Version B: ESP32-C3 SuperMini + ST7735 1.8\" display + 3 buttons", [
    Part(ref("A"), "pwrswr:ESP32C3_SuperMini", "ESP32-C3 SuperMini", "pwrswr:ESP32C3_SuperMini",
         {"1": "MCU_5V", "2": "GND", "3": None, "4": "TFT_SCK", "5": "I2C_INT", "6": "BTN_UP",
          "7": "I2C_SDA", "8": "I2C_SCL", "16": "TFT_RST", "15": "TFT_MOSI", "14": "TFT_CS",
          "13": "BTN_DOWN", "12": "BTN_OK", "11": "TFT_DC", "10": "EXP_RX", "9": "EXP_TX"}),
    DS("B5819W", "+5V", "MCU_5V", "Diode_SMD:D_SOD-123"),
    HDR("ST7735 1.8in (wire by name)", ["+3V3", "GND", "TFT_CS", "TFT_RST", "TFT_DC", "TFT_MOSI", "TFT_SCK", "TFT_LED"],
        "Connector_PinHeader_2.54mm:PinHeader_1x08_P2.54mm_Vertical"),
    R("22", "+3V3", "TFT_LED", R0805),
    R("10k", "+3V3", "BTN_UP"), C("10nF", "BTN_UP", "GND"),
    R("10k", "+3V3", "BTN_DOWN"), C("10nF", "BTN_DOWN", "GND"),
    R("10k", "+3V3", "BTN_OK"), C("10nF", "BTN_OK", "GND"),
    HDR("EXPANSION", ["+3V3", "EXP_RX", "EXP_TX", "GND"], "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical"),
    FLAG("MCU_5V"),
], note="GPIO: 0 SCL, 1 SDA, 3 INT, 4 SCK, 6 MOSI, 7 CS, 10 DC, 5 RST, 2 UP, 8 DOWN, 9 OK (= BOOT: hold while "
        "powering up for download mode). The B5819W stops the board from back-feeding the PC's USB. "
        "ST7735 module pin order differs between sellers: connect by the names printed on the module.")

ct.block("Front panel (buttons + LEDs) and version A: CYD", [
    Part(ref("J"), "Connector_Generic:Conn_02x05_Odd_Even", "FRONT PANEL",
         "Connector_PinHeader_2.54mm:PinHeader_2x05_P2.54mm_Vertical",
         {"1": "BTN_UP", "2": "BTN_DOWN", "3": "BTN_OK", "4": "GND", "5": "LED_R_A", "6": "LED_R_K",
          "7": "LED_G_A", "8": "GND", "9": "+5V", "10": "BUZ_K"}),
    DS("B5819W", "+5V", "CYD_5V", "Diode_SMD:D_SOD-123"),
    HDR("TO CYD: 5V GND SDA(IO27) SCL(IO22)", ["CYD_5V", "GND", "I2C_SDA", "I2C_SCL"],
        "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical"),
], note="Panel: buttons to GND; red LED anode pin 5, cathode pin 6 (driven by the alarm); green LED (power) "
        "anode pin 7, cathode pin 8; 5 V active buzzer (12 mm, on the lid) + to pin 9, - to pin 10. CYD: 5 V to its P1 VIN, SDA/SCL to CN1 (IO27/IO22). "
        "Fit EITHER the ESP32-C3 OR connect the CYD, never both.")

# ====================================================================== ROOT
root = Sheet("Root", NAME + ".kicad_sch", "PWR/SWR meter - overview", 1)
root.texts += [
    ("PWR / SWR METER 144 + 430 MHz, 50 W  (Rev A)", 25.4, 25.4, 3.0),
    ("Sub-sheets below. Nets with the same global label name are connected across sheets.", 25.4, 33.02, 1.5),
    ("RF: N 'TX' -> FWD coupler -> REF coupler -> N 'ANT'. Printed microstrip couplers, 2-layer 1.6 mm FR4.", 25.4, 135, 1.5),
    ("DETECT: 6 dB pads -> 2x AD8307 (25 mV/dB) -> MCP6002 buffers -> ADS1115 (I2C 0x48)", 25.4, 142, 1.5),
    ("BAND: capacitive tap -> 145/435 MHz resonant branches -> LM339 -> TCA9554 P0 (I2C 0x20)", 25.4, 149, 1.5),
    ("ALARM: LM339 hardware SWR alarm (trimmer RV301) OR firmware -> buzzer, FAULT open drain, red LED", 25.4, 156, 1.5),
    ("CONTROL: version A = CYD (I2C cable), version B = ESP32-C3 SuperMini + ST7735 1.8\" + 3 buttons", 25.4, 163, 1.5),
    ("POWER: DC 7-28 V (LMR16006 buck) or USB-C 5 V -> +5 V -> AP2112K 3.3 V", 25.4, 170, 1.5),
    ("SAFETY: max 50 W. Never transmit without an antenna or a 50 ohm dummy load on 'ANT'.", 25.4, 182, 1.5),
]

if __name__ == "__main__":
    os.makedirs(os.path.join(OUT, "lib"), exist_ok=True)
    errors, nets = proj.validate()
    if errors:
        print("\n".join(errors))
        sys.exit(1)
    write_custom_library(os.path.join(OUT, "lib", "pwrswr.kicad_sym"), PWRSWR_SYMBOLS + ("AD8307",))
    for f in os.listdir(OUT):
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
    with open(os.path.join(OUT, "sym-lib-table"), "w") as fh:
        fh.write('(sym_lib_table\n'
                 '  (lib (name "pwrswr")(type "KiCad")(uri "${KIPRJMOD}/lib/pwrswr.kicad_sym")(options "")(descr "PWR/SWR meter parts"))\n'
                 ')\n')
    with open(os.path.join(OUT, "fp-lib-table"), "w") as fh:
        fh.write('(fp_lib_table\n'
                 '  (lib (name "pwrswr")(type "KiCad")(uri "${KIPRJMOD}/lib/pwrswr.pretty")(options "")(descr "PWR/SWR meter footprints"))\n)\n')
    print(f"OK: {sum(1 for s in proj.sheets for _ in s.parts())} parts, {len(nets)} nets")
