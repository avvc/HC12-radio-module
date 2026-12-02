#!/usr/bin/env python3
"""Generate the KiCad schematic of the SA818 radio board.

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
L0603 = "Inductor_SMD:L_0603_1608Metric"
L0805 = "Inductor_SMD:L_0805_2012Metric"
L1206 = "Inductor_SMD:L_1206_3216Metric"
LED = "LED_SMD:LED_0603_1608Metric"
SOT23 = "Package_TO_SOT_SMD:SOT-23"
JST2 = "Connector_JST:JST_PH_S2B-PH-SM4-TB_1x02-1MP_P2.00mm_Horizontal"
SMA = "Connector_Coaxial:SMA_Samtec_SMA-J-P-X-ST-EM1_EdgeMount"
TP = "TestPoint:TestPoint_Pad_D1.5mm"

RF_BYPASS = "2.2nF (VHF) / 220pF (UHF)"


def R(ref, value, a, b, fp=R0603, dnp=False, note=None):
    return Part(ref, "Device:R_Small", value, fp, {"1": a, "2": b}, dnp=dnp, note=note)


def C(ref, value, a, b, fp=C0603, dnp=False):
    return Part(ref, "Device:C_Small", value, fp, {"1": a, "2": b}, dnp=dnp)


def CP(ref, value, plus, minus, fp="Capacitor_SMD:CP_Elec_8x10.5"):
    return Part(ref, "Device:C_Polarized_Small", value, fp, {"1": plus, "2": minus})


def FB(ref, value, a, b, fp=L0603):
    return Part(ref, "Device:FerriteBead_Small", value, fp, {"1": a, "2": b})


def PMOS(ref, value, g, s, d):
    return Part(ref, "Transistor_FET:AO3401A", value, SOT23, {"1": g, "2": s, "3": d})


def NMOS(ref, value, g, s, d):
    return Part(ref, "Transistor_FET:2N7002", value, SOT23, {"1": g, "2": s, "3": d})


def LEDp(ref, value, anode, cathode):
    return Part(ref, "Device:LED_Small", value, LED, {"2": anode, "1": cathode})


def FLAG(ref, net):
    return Part(ref, "power:PWR_FLAG", "PWR_FLAG", "", {"1": net})


def TPp(ref, net):
    return Part(ref, "Connector:TestPoint", net.replace("TP_", ""), TP, {"1": net})


def JST(ref, value, p1, p2):
    return Part(ref, "Connector_Generic:Conn_01x02", value, JST2, {"1": p1, "2": p2})


def SMAc(ref, value, center):
    return Part(ref, "Connector:Conn_Coaxial", value, SMA, {"1": center, "2": "GND"})


# ======================================================================
proj = Project(NAME, "SA818 VHF/UHF radio board", "2026-12-02", "A")

# ---------------------------------------------------------------- POWER
pw = proj.add_sheet(Sheet("Power", "power.kicad_sch", "Power: USB-C, Li-ion charger, protection, 3.3 V", 2))
pw.block("USB-C input (5 V, power only)", [
    Part("J1", "Connector:USB_C_Receptacle_PowerOnly_6P", "USB-C power",
         "Connector_USB:USB_C_Receptacle_GCT_USB4125-xx-x_6P_TopMnt_Horizontal",
         {"A9": "VBUS_C", "A12": "GND", "A5": "USB_CC1", "B5": "USB_CC2", "S1": "GND"}),
    R("R1", "5.1k", "USB_CC1", "GND"),
    R("R2", "5.1k", "USB_CC2", "GND"),
    Part("F1", "Device:Polyfuse_Small", "1.5A hold", "Fuse:Fuse_1206_3216Metric", {"1": "VBUS_C", "2": "VBUS"}),
    Part("D1", "Device:D_TVS", "SMAJ5.0CA", "Diode_SMD:D_SMA", {"1": "VBUS", "2": "GND"}),
    C("C1", "10uF", "VBUS", "GND", C0805),
    FLAG("#FLG01", "VBUS"),
], note="5.1k CC pull-downs = 5 V sink. Polyfuse + TVS protect the input.")

pw.block("Li-ion charger (580 mA)", [
    Part("U1", "sa818_radio:TP4056", "TP4056", "Package_SO:SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.41x3.3mm",
         {"4": "VBUS", "8": "VBUS", "2": "CHG_PROG", "1": "GND", "5": "+BATT",
          "7": "CHG_LED_R", "6": "CHG_LED_G", "3": "GND"}),
    R("R3", "2k", "CHG_PROG", "GND", note="Icharge=1200/R"),
    LEDp("D2", "RED charging", "CHG_LED_RA", "CHG_LED_R"),
    R("R4", "1k", "VBUS", "CHG_LED_RA"),
    LEDp("D3", "GREEN full", "CHG_LED_GA", "CHG_LED_G"),
    R("R5", "1k", "VBUS", "CHG_LED_GA"),
    C("C2", "10uF", "+BATT", "GND", C0805),
], note="Rprog 2k -> ~580 mA. TEMP tied low = no cell NTC.")

pw.block("18650 cell: reverse-polarity + over-discharge/over-current protection", [
    JST("J2", "BATTERY 1S Li-ion", "BAT_IN", "BAT_N"),
    PMOS("Q1", "AO3401A", "Q1_G", "+BATT", "BAT_IN"),
    R("R6", "100k", "Q1_G", "GND"),
    Part("U2", "sa818_radio:DW01A", "DW01A", "Package_TO_SOT_SMD:SOT-23-6",
         {"5": "DW_VCC", "2": "DW_CS", "4": None, "1": "DW_OD", "3": "DW_OC", "6": "BAT_N"}),
    R("R7", "100", "+BATT", "DW_VCC"),
    C("C3", "100nF", "DW_VCC", "BAT_N"),
    R("R8", "1k", "DW_CS", "GND"),
    Part("Q2", "sa818_radio:FS8205A", "FS8205A", "Package_TO_SOT_SMD:SOT-23-6",
         {"1": "BAT_N", "6": "DW_OD", "4": "DW_OC", "3": "GND", "2": None}),
    FLAG("#FLG02", "+BATT"),
    FLAG("#FLG10", "DW_VCC"),
    FLAG("#FLG03", "BAT_N"),
], note="Q1: P-MOS ideal-diode reverse protection (bidirectional when on). DW01A+FS8205A: cut-off at ~2.4 V / over-current.")

pw.block("Load sharing + power switch", [
    Part("D4", "Device:D_Schottky_Small", "SS34", "Diode_SMD:D_SMA", {"2": "VBUS", "1": "VSYS"}),
    PMOS("Q3", "AO3401A", "VBUS", "VSYS", "+BATT"),
    R("R9", "100k", "VBUS", "GND"),
    C("C4", "10uF", "VSYS", "GND", C0805),
    PMOS("Q4", "AO3401A", "SW_G", "VSYS", "VSW"),
    R("R10", "100k", "VSYS", "SW_G"),
    Part("SW1", "Switch:SW_SPDT", "POWER", "Button_Switch_SMD:SW_SPDT_PCM12",
         {"2": "SW_G", "1": "GND", "3": None}),
    C("C5", "10uF", "VSW", "GND", C0805),
    FLAG("#FLG04", "VSYS"),
    FLAG("#FLG05", "VSW"),
], note="USB present: VSYS fed via D4, Q3 off, cell only charges. No USB: Q3 on, cell feeds VSYS. SW1 drives load switch Q4.")

pw.block("3.3 V buck-boost (ESP32 + display + logic)", [
    Part("U3", "Regulator_Switching:TPS63001", "TPS63001", "Package_SON:Texas_DRC0010J_ThermalVias",
         {"5": "VSW", "8": "VSW", "6": "VSW", "7": "BB_PS", "4": "BB_L1", "2": "BB_L2",
          "1": "+3V3", "10": "+3V3", "9": "GND", "3": "GND"}),
    Part("L1", "Device:L_Small", "2.2uH 2A", "Inductor_SMD:L_Bourns-SRN4018", {"1": "BB_L1", "2": "BB_L2"}),
    R("R11", "0", "VSW", "BB_PS", note="PS/SYNC high = fixed PWM (low noise)"),
    R("R12", "0", "BB_PS", "GND", dnp=True),
    C("C6", "10uF", "VSW", "GND", C0805),
    C("C7", "10uF", "VSW", "GND", C0805),
    C("C8", "100nF", "VSW", "GND"),
    C("C9", "22uF", "+3V3", "GND", C0805),
    C("C10", "22uF", "+3V3", "GND", C0805),
    C("C11", "100nF", "+3V3", "GND"),
], note="1.8-5.5 V in, 3.3 V out, ~1 A. R11 fitted = forced PWM; fit R12 instead for power-save mode.")

pw.block("Filtered rails", [
    FB("FB1", "600R@100MHz 0.5A", "+3V3", "+3.3VA"),
    C("C12", "10uF", "+3.3VA", "GND", C0805),
    C("C13", "100nF", "+3.3VA", "GND"),
    FB("FB2", "120R@100MHz 3A", "VSW", "VRF", L1206),
    FB("FB3", "120R@100MHz 2A", "VSW", "VAMP", L0805),
    C("C14", "10uF", "VAMP", "GND", C0805),
    FLAG("#FLG06", "+3.3VA"),
    FLAG("#FLG07", "VRF"),
    FLAG("#FLG08", "VAMP"),
    FLAG("#FLG09", "GND"),
    R("R13", "100k", "+BATT", "VBAT_SENSE"),
    R("R14", "100k", "VBAT_SENSE", "GND"),
    C("C15", "100nF", "VBAT_SENSE", "GND"),
    TPp("TP1", "VSYS"), TPp("TP2", "+3V3"), TPp("TP3", "VRF"), TPp("TP4", "GND"),
], note="+3.3VA: analog (AD8307, ADS1115, bias). VRF: SA818 supply. VAMP: speaker amp. VBAT_SENSE = Vcell/2.")

# ---------------------------------------------------------------- RADIO
rd = proj.add_sheet(Sheet("Radio", "radio.kicad_sch", "Radio: SA818 module, low-pass filters, coupler", 3))
rd.block("SA818 module (VHF or UHF version)", [
    Part("U4", "sa818_radio:SA818", "SA818S", "sa818_radio:SA818",
         {"18": "MIC_IN", "5": "SA_PTT_N", "6": "SA_PD", "7": "SA_HL", "12": "RF_SA",
          "2": None, "4": None, "11": None, "13": None, "14": None, "15": None,
          "8": "VRF", "16": "SA_RXD", "17": "SA_TXD", "1": "SA_SQ_RAW", "3": "AF_OUT",
          "9": "GND"}),
    R("R20", "1k", "ESP_TX", "SA_RXD"),
    R("R21", "1k", "SA_TXD", "ESP_RX"),
    R("R22", "1k", "SA_SQ_RAW", "SA_SQ"),
    R("R23", "10k", "+3V3", "SA_PTT_N", note="PTT idle high = RX"),
    R("R24", "100k", "SA_PD", "GND", note="module asleep until enabled"),
    NMOS("Q5", "2N7002", "HL_LOW", "GND", "SA_HL"),
    R("R25", "100k", "HL_LOW", "GND"),
    C("C20", RF_BYPASS, "MIC_IN", "GND"),
    C("C21", RF_BYPASS, "AF_OUT", "GND"),
], note="H/L must never be driven high: open-drain Q5 (float = 1 W, low = 0.5 W). UART is 3.3 V logic.")

rd.block("SA818 supply decoupling + temperature", [
    CP("C22", "470uF 10V low-ESR", "VRF", "GND"),
    C("C23", "22uF", "VRF", "GND", C0805),
    C("C24", "100nF", "VRF", "GND"),
    C("C25", "100pF", "VRF", "GND"),
    Part("TH1", "Device:Thermistor_NTC", "10k B3950", "Resistor_SMD:R_0603_1608Metric",
         {"1": "NTC_SENSE", "2": "GND"}),
    R("R26", "10k", "+3.3VA", "NTC_SENSE"),
    C("C26", "100nF", "NTC_SENSE", "GND"),
], note="Place C22..C25 at the VBAT pin. TH1 next to the module (thermal protection).")

rd.block("RF path: source select -> 2x LFCN low-pass -> directional coupler -> antenna", [
    R("R27", "0", "RF_SA", "RF_COM", note="link A: SA818"),
    SMAc("J3", "RF IN (external rig)", "RF_EXT"),
    R("R28", "0", "RF_EXT", "RF_COM", dnp=True, note="link B: external"),
    Part("FL1", "RF_Filter:LFCN-160", "LFCN-160+ (VHF) / LFCN-490+ (UHF)", "Filter:Filter_Mini-Circuits_FV1206",
         {"1": "RF_COM", "3": "RF_MID", "2": "GND"}),
    Part("FL2", "RF_Filter:LFCN-160", "LFCN-160+ (VHF) / LFCN-490+ (UHF)", "Filter:Filter_Mini-Circuits_FV1206",
         {"1": "RF_MID", "3": "RF_FILT", "2": "GND"}),
    Part("DC1", "sa818_radio:DirCoupler", "DirCoupler", "sa818_radio:DirCoupler_Microstrip",
         {"1": "RF_FILT", "2": "RF_ANT", "3": "CPL_FWD", "4": "CPL_FWD_T", "5": "CPL_REF",
          "6": "CPL_REF_T", "7": "GND"}),
    R("R29", "51 1%", "CPL_FWD_T", "GND", R1206),
    R("R30", "51 1%", "CPL_REF_T", "GND", R1206),
    SMAc("J4", "ANTENNA", "RF_ANT"),
], note="All RF nets: 50 ohm grounded coplanar line. FL1/FL2 pads also take a 1206 0R for bypass (30 W external-rig mode).")

# ---------------------------------------------------------------- SWR
sw = proj.add_sheet(Sheet("SWR meter", "swr.kicad_sch", "SWR / power meter: 2x AD8307 log detector", 4))
for ch, cpl, out, base, rb, cb in (("FWD", "CPL_FWD", "FWD_V", "U5", 31, 30),
                                   ("REF", "CPL_REF", "REF_V", "U6", 36, 34)):
    p = f"{ch}_"
    sw.block(f"{ch} detector (attenuator pad + AD8307)", [
        R(f"R{rb}", "DNP", cpl, "GND", R1206, dnp=True, note="pad shunt 1"),
        R(f"R{rb+1}", "0", cpl, p + "PAD", R1206, note="pad series"),
        R(f"R{rb+2}", "DNP", p + "PAD", "GND", R1206, dnp=True, note="pad shunt 2"),
        R(f"R{rb+3}", "52.3 1%", p + "PAD", "GND"),
        C(f"C{cb}", "10nF", p + "PAD", p + "INP"),
        C(f"C{cb+1}", "10nF", p + "INM", "GND"),
        Part(base, "sa818_radio:AD8307", "AD8307ARZ", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
             {"8": p + "INP", "1": p + "INM", "6": "+3.3VA", "4": out, "3": None, "5": None,
              "7": p + "VPS", "2": "GND"}),
        R(f"R{rb+4}", "4.7", "+3.3VA", p + "VPS"),
        C(f"C{cb+2}", "100nF", p + "VPS", "GND"),
        C(f"C{cb+3}", "10nF", out, "GND"),
        FLAG(f"#FLG{11 if ch == 'FWD' else 12}", p + "VPS"),
    ], note="Pad default 0 dB (SA818 <=5 W). See pad table on the root sheet for 30 W. "
            "Out: 25 mV/dB, intercept -84 dBm, 12.5k source.")

# ---------------------------------------------------------------- CONTROL
ct = proj.add_sheet(Sheet("Control", "control.kicad_sch", "Control: I2C ADC + I/O expander, ESP32 connector", 5))
ct.block("ADS1115 16-bit ADC (I2C 0x48)", [
    Part("U7", "Analog_ADC:ADS1115IDGS", "ADS1115IDGS", "Package_SO:TSSOP-10_3x3mm_P0.5mm",
         {"8": "+3.3VA", "3": "GND", "4": "FWD_V", "5": "REF_V", "6": "VBAT_SENSE",
          "7": "NTC_SENSE", "1": "GND", "10": "I2C_SCL", "9": "I2C_SDA", "2": "TP_ADC_ALRT"}),
    C("C40", "100nF", "+3.3VA", "GND"),
    TPp("TP5", "TP_ADC_ALRT"),
], note="AIN0 forward, AIN1 reflected, AIN2 battery/2, AIN3 SA818 temperature.")

ct.block("TCA9554 8-bit I/O expander (I2C 0x20)", [
    Part("U8", "Interface_Expansion:TCA9554PW", "TCA9554PW", "Package_SO:TSSOP-16_4.4x5mm_P0.65mm",
         {"16": "+3V3", "8": "GND", "1": "GND", "2": "GND", "3": "GND",
          "14": "I2C_SCL", "15": "I2C_SDA", "13": "IO_INT",
          "4": "SA_PTT_N", "5": "SA_PD", "6": "HL_LOW", "7": "SA_SQ",
          "9": "PTT_BTN", "10": "AMP_EN", "11": "MIC_BIAS_EN", "12": "TP_IO_P7"}),
    C("C41", "100nF", "+3V3", "GND"),
    R("R41", "4.7k", "+3V3", "I2C_SDA", note="DNP if host has pull-ups"),
    R("R42", "4.7k", "+3V3", "I2C_SCL"),
    R("R43", "10k", "+3V3", "IO_INT"),
    TPp("TP6", "TP_IO_P7"),
], note="P0 PTT(out,low=TX) P1 PD(out) P2 H/L low(out) P3 SQ(in) P4 PTT button(in) P5 amp enable(out) P6 mic bias(out) P7 spare. "
        "All pins are inputs after reset -> pull resistors keep the radio in RX/sleep.")

ct.block("PTT button + ESP32 host connector", [
    JST("J5", "PTT BUTTON", "PTT_BTN", "GND"),
    R("R44", "10k", "+3V3", "PTT_BTN"),
    C("C42", RF_BYPASS, "PTT_BTN", "GND"),
    Part("J6", "Connector_Generic:Conn_02x06_Odd_Even", "TO ESP32 (CYD)",
         "Connector_PinHeader_2.54mm:PinHeader_2x06_P2.54mm_Vertical",
         {"1": "+3V3", "2": "+3V3", "3": "GND", "4": "GND", "5": "ESP_TX", "6": "ESP_RX",
          "7": "I2C_SDA", "8": "I2C_SCL", "9": "IO_INT", "10": "GND",
          "11": "AUD_RX_ESP", "12": "AUD_TX_ESP"}),
], note="J6: 1,2 +3V3 out (~1 A) | 3,4,10 GND | 5 ESP TX->radio | 6 radio->ESP RX | 7 SDA | 8 SCL | 9 INT | "
        "11 RX audio -> ESP ADC1 | 12 ESP DAC -> TX audio")

# ---------------------------------------------------------------- AUDIO
au = proj.add_sheet(Sheet("Audio", "audio.kicad_sch", "Audio: speaker amplifier, microphone, ESP32 audio", 6))
au.block("Speaker amplifier (PAM8302, 2.5 W class-D)", [
    C("C50", "1uF", "AF_OUT", "AF_AC"),
    R("R50", "10k", "AF_AC", "PAM_INP"),
    C("C51", "1uF", "GND", "PAM_INN_C"),
    R("R51", "10k", "PAM_INN_C", "PAM_INN"),
    Part("U9", "Amplifier_Audio:PAM8302AAS", "PAM8302AASCR", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
         {"1": "AMP_EN", "3": "PAM_INP", "4": "PAM_INN", "5": "SPK_P", "8": "SPK_N",
          "6": "VAMP", "7": "GND"}),
    R("R52", "100k", "AMP_EN", "GND", note="amp off by default"),
    C("C52", "10uF", "VAMP", "GND", C0805),
    C("C53", "100nF", "VAMP", "GND"),
    JST("J7", "SPEAKER 8R", "SPK_P", "SPK_N"),
])

au.block("RX audio to ESP32 ADC (web audio)", [
    C("C54", "1uF", "AF_OUT", "AUD_RX_B"),
    R("R53", "100k", "+3.3VA", "AUD_RX_B"),
    R("R54", "100k", "AUD_RX_B", "GND"),
    R("R55", "1k", "AUD_RX_B", "AUD_RX_ESP"),
    C("C55", "10nF", "AUD_RX_ESP", "GND"),
], note="Biased at 1.65 V, RC low-pass ~16 kHz. Use an ADC1 pin on the ESP32 (works with Wi-Fi).")

au.block("Microphone (electret) + ESP32 DAC summed into SA818 MIC_IN", [
    JST("J8", "MIC electret", "MIC_EL", "GND"),
    R("R56", "1k", "MIC_BIAS_EN", "MIC_BIAS_F"),
    C("C56", "10uF", "MIC_BIAS_F", "GND", C0805),
    R("R57", "2.2k", "MIC_BIAS_F", "MIC_EL"),
    C("C57", "1uF", "MIC_EL", "MIC_EL_AC"),
    R("R58", "1k", "MIC_EL_AC", "MIC_IN"),
    C("C58", "1uF", "AUD_TX_ESP", "AUD_TX_AC"),
    R("R59", "10k", "AUD_TX_AC", "MIC_IN"),
    R("R60", "1.2k", "MIC_IN", "GND"),
], note="MIC_BIAS_EN (TCA P6) powers the electret: low = local mic muted (web/DAC audio). Tune R58/R59/R60 for deviation.")

# ---------------------------------------------------------------- ROOT
root = Sheet("Root", NAME + ".kicad_sch", "SA818 VHF/UHF radio board - overview", 1)
root.texts += [
    ("SA818 VHF/UHF RADIO BOARD", 25.4, 25.4, 3.0),
    ("Sub-sheets below. Nets with the same global label name are connected across sheets.", 25.4, 33.02, 1.5),
    ("SIGNAL CHAIN:  SA818 ANT -> link A -> FL1 -> FL2 -> DirCoupler -> SMA ANTENNA", 25.4, 135, 1.5),
    ("                                  (J3 RF IN -> link B for an external rig)", 25.4, 140, 1.5),
    ("CONTROL: ESP32 (CYD) via J6 -> UART (SA818 AT commands) + I2C (ADS1115 0x48, TCA9554 0x20)", 25.4, 147, 1.5),
    ("BUILD VARIANTS", 25.4, 160, 2.0),
    ("VHF  SA818S-V  | FL1, FL2 = LFCN-160+ | C20/C21/C42 = 2.2nF", 25.4, 167, 1.5),
    ("UHF  SA818S-U  | FL1 = LFCN-490+, FL2 = LFCN-490+ or 0R | C20/C21/C42 = 220pF", 25.4, 172, 1.5),
    ("EXTERNAL RIG (meter only, up to 30 W): no U4, no R27 | fit J3 + R28 | FL1/FL2 = 0R 1206 | pads per table", 25.4, 177, 1.5),
    ("SWR PAD VALUES (R31-R33 / R36-R38, 1206):  0 dB: series 0R, shunts DNP | 10 dB: 96R / 71R / 96R | 20 dB: 61R / 248R / 61R", 25.4, 190, 1.5),
    ("Coupler target: about -30 dB at 435 MHz, -40 dB at 145 MHz. SA818: 0 dB pads. 30 W rig: 10 dB pads. Calibrate per band in firmware.", 25.4, 195, 1.5),
    ("SAFETY: never transmit without an antenna or 50 ohm dummy load. LFCN filters: max 8 W.", 25.4, 205, 1.5),
]

if __name__ == "__main__":
    os.makedirs(os.path.join(OUT, "lib"), exist_ok=True)
    errors, nets = proj.validate()
    if errors:
        print("\n".join(errors))
        sys.exit(1)
    write_custom_library(os.path.join(OUT, "lib", "sa818_radio.kicad_sym"))
    proj.write(OUT, root)
    with open(os.path.join(OUT, "nets.json"), "w") as fh:
        json.dump({k: sorted(v) for k, v in sorted(nets.items())}, fh, indent=1)
    print(f"OK: {sum(1 for s in proj.sheets for _ in s.parts())} parts, {len(nets)} nets")
