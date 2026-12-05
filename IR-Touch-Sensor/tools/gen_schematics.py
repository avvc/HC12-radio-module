#!/usr/bin/env python3
"""
gen_schematics.py - single source of the IR touch-frame schematics (KiCad 7).

Generates:
  kicad/lib/ir_touch.kicad_sym                 custom symbols (IR_SL position, Pico 2)
  kicad/segment-5mm/segment-5mm.kicad_sch      universal segment, 8 positions x 5 mm  (40 mm)
  kicad/segment-10mm/segment-10mm.kicad_sch    same circuit, 8 positions x 10 mm      (80 mm)
  kicad/controller/controller.kicad_sch        Pico 2 corner board

Run from anywhere:  python3 tools/gen_schematics.py
"""
import os
import sys
import json

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import schlib  # noqa: E402
from schlib import Sheet  # noqa: E402

ROOT = os.path.dirname(HERE)
KICAD = os.path.join(ROOT, "kicad")
LIB = os.path.join(KICAD, "lib", "ir_touch.kicad_sym")
DATE = "2026-12-05"

# ----------------------------------------------------------------------------
# FFC bus: 16 conductors, 0.5 mm pitch.  Index = physical conductor 1..16.
# J2 ("OUT") pin p == conductor p.  J1 ("IN") sits at the other board end,
# rotated 180 deg, so J1 pin (17-p) == conductor p  (straight cable, same-side
# contacts).  The controller connectors behave like J2.
# ----------------------------------------------------------------------------
BUS = {
    1: "GND", 2: "+5V", 3: "GND", 4: "ANA", 5: "GND", 6: "S0", 7: "S1", 8: "S2",
    9: "R_CLK", 10: "R_DAT", 11: "~{E_OE}", 12: "E_LAT", 13: "E_CLK", 14: "E_DAT",
    15: "+5V", 16: "GND",
}

R0603 = "Resistor_SMD:R_0603_1608Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"
C1206 = "Capacitor_SMD:C_1206_3216Metric"
FFC = "Connector_FFC-FPC:Hirose_FH12-16S-0.5SH_1x16-1MP_P0.50mm_Horizontal"
TSSOP16 = "Package_SO:TSSOP-16_4.4x5mm_P0.65mm"
SOT235 = "Package_TO_SOT_SMD:SOT-23-5"
OPTO_FP = "ir_touch:Vishay_SL_SideView_2.3x2.55"
PICO_FP = "ir_touch:RaspberryPi_Pico2_SMD"


# ----------------------------------------------------------------- symbols --
def write_lib():
    pins = []
    left = ["GP0", "GP1", "GND", "GP2", "GP3", "GP4", "GP5", "GND", "GP6", "GP7",
            "GP8", "GP9", "GND", "GP10", "GP11", "GP12", "GP13", "GND", "GP14", "GP15"]
    right = ["VBUS", "VSYS", "GND", "3V3_EN", "3V3_OUT", "ADC_VREF", "GP28_A2", "AGND",
             "GP27_A1", "GP26_A0", "RUN", "GP22", "GND", "GP21", "GP20", "GP19", "GP18",
             "GND", "GP17", "GP16"]          # pins 40 .. 21, top to bottom
    types = {"GND": "power_in", "AGND": "power_in", "VBUS": "power_out",
             "3V3_OUT": "power_out", "VSYS": "passive", "ADC_VREF": "passive",
             "RUN": "input", "3V3_EN": "input"}

    def pin(num, name, x, y, ang):
        t = types.get(name, "bidirectional")
        return (f'      (pin {t} line (at {x} {y} {ang}) (length 2.54)\n'
                f'        (name "{name}" (effects (font (size 1.016 1.016))))\n'
                f'        (number "{num}" (effects (font (size 1.016 1.016)))))')

    for i, n in enumerate(left):
        pins.append(pin(i + 1, n, -15.24, round(24.13 - i * 2.54, 2), 0))
    for i, n in enumerate(right):
        pins.append(pin(40 - i, n, 15.24, round(24.13 - i * 2.54, 2), 180))
    pico = f'''  (symbol "RPi_Pico2" (pin_names (offset 1.016)) (in_bom yes) (on_board yes)
    (property "Reference" "U" (at 0 29.21 0) (effects (font (size 1.27 1.27))))
    (property "Value" "RPi_Pico2" (at 0 -29.21 0) (effects (font (size 1.27 1.27))))
    (property "Footprint" "{PICO_FP}" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
    (property "Datasheet" "https://datasheets.raspberrypi.com/pico/pico-2-datasheet.pdf" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
    (property "ki_description" "Raspberry Pi Pico 2 (RP2350) module, castellated, 40 pins" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
    (symbol "RPi_Pico2_0_1"
      (rectangle (start -12.7 26.67) (end 12.7 -26.67) (stroke (width 0.254) (type default)) (fill (type background))))
    (symbol "RPi_Pico2_1_1"
{chr(10).join(pins)}))'''
    opto = f'''  (symbol "IR_SL" (pin_names (offset 0.254) hide) (in_bom yes) (on_board yes)
    (property "Reference" "OP" (at 2.54 0.64 0) (effects (font (size 1.27 1.27)) (justify left)))
    (property "Value" "IR_SL" (at 2.54 -1.9 0) (effects (font (size 1.27 1.27)) (justify left)))
    (property "Footprint" "{OPTO_FP}" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
    (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
    (property "ki_description" "Side-looking IR position, Vishay SL package. Lead I (pin1) = VSMB2943SLX01 cathode = VEMT2023SLX01 collector; lead II (pin2) = anode = emitter" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
    (symbol "IR_SL_0_1"
      (rectangle (start -1.905 2.54) (end 1.905 -2.54) (stroke (width 0.254) (type default)) (fill (type background)))
      (polyline (pts (xy 2.286 1.27) (xy 3.556 2.54)) (stroke (width 0.2) (type default)) (fill (type none)))
      (polyline (pts (xy 2.286 0) (xy 3.556 1.27)) (stroke (width 0.2) (type default)) (fill (type none)))
      (text "IR" (at 0 0 0) (effects (font (size 1.016 1.016)))))
    (symbol "IR_SL_1_1"
      (pin passive line (at 0 5.08 270) (length 2.54) (name "K/C" (effects (font (size 1.016 1.016)))) (number "1" (effects (font (size 1.016 1.016)))))
      (pin passive line (at 0 -5.08 90) (length 2.54) (name "A/E" (effects (font (size 1.016 1.016)))) (number "2" (effects (font (size 1.016 1.016)))))))'''
    os.makedirs(os.path.dirname(LIB), exist_ok=True)
    open(LIB, "w").write("(kicad_symbol_lib (version 20220914) (generator gen_schematics)\n"
                         + opto + "\n" + pico + "\n)\n")


def sym_lib_table(d):
    open(os.path.join(d, "sym-lib-table"), "w").write(
        '(sym_lib_table\n  (lib (name "ir_touch")(type "KiCad")(uri "${KIPRJMOD}/../lib/ir_touch.kicad_sym")'
        '(options "")(descr "IR touch frame parts"))\n)\n')


def project_file(d, name):
    pro = {"meta": {"filename": f"{name}.kicad_pro", "version": 1},
           "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []},
           "sheets": [], "text_variables": {}}
    open(os.path.join(d, f"{name}.kicad_pro"), "w").write(json.dumps(pro, indent=2) + "\n")


# ----------------------------------------------------------------- segment --
def segment(pitch):
    name = f"segment-{pitch}mm"
    length = 8 * pitch
    s = Sheet(name, f"IR touch frame - universal segment {pitch} mm pitch ({length} mm)",
              comments=(f"8 positions x {pitch} mm = {length} mm, daisy-chained with 16-pin 0.5 mm FFC",
                        "Variant E (emitter) / Variant R (receiver): see population table on the sheet",
                        "Generated by tools/gen_schematics.py - edit the generator, not this file"))
    cust = LIB

    # connectors -------------------------------------------------------------
    j2 = {str(p): n for p, n in BUS.items()}
    j1 = {str(17 - p): n for p, n in BUS.items()}
    j1[str(17 - 10)] = "R_DAT_IN"
    j1[str(17 - 14)] = "E_DAT_IN"
    j2["10"] = "R_DAT_OUT"
    j2["14"] = "E_DAT_OUT"
    s.part("Connector_Generic", "Conn_01x16", "J1", "FFC_IN", FFC, 30.48, 101.6, j1,
           props=(("MPN", "Hirose FH12-16S-0.5SH or equivalent"),))
    s.part("Connector_Generic", "Conn_01x16", "J2", "FFC_OUT", FFC, 30.48, 165.1,
           {k: v for k, v in j2.items()}, props=(("MPN", "Hirose FH12-16S-0.5SH or equivalent"),))

    # emitter driver -----------------------------------------------------------
    u1 = {"16": "+3V3", "1": "GND", "2": "E_DAT_IN", "3": "E_CLK", "4": "E_LAT",
          "13": "~{E_OE}", "15": "REXT", "14": "E_DAT_OUT"}
    for i in range(8):
        u1[str(5 + i)] = f"SIG{i + 1}"
    s.part("Driver_LED", "TLC5916", "U1", "TLC5916IPWR", TSSOP16, 101.6, 76.2, u1,
           ds="https://www.ti.com/lit/ds/symlink/tlc5916.pdf",
           props=(("LCSC", "C193571"), ("Variant", "E")))
    s.part("Device", "R_Small", "R1", "200R 1%", R0603, 81.28, 99.06, {"1": "REXT", "2": "GND"},
           text_side="r", props=(("Variant", "E"),))
    s.text("R1: I_LED = 15 x 1.26 V / R1  ->  200R = 94 mA pulse", 66.04, 111.76, 1.27)
    s.part("Device", "C_Small", "C1", "100n", C0603, 124.46, 66.04, {"1": "+3V3", "2": "GND"},
           text_side="r")
    s.part("Device", "C_Small", "C2", "10u 10V", C0805, 134.62, 66.04, {"1": "+5V", "2": "GND"},
           text_side="r")
    s.part("Device", "C_Small", "C3", "100n", C0603, 144.78, 66.04, {"1": "+5V", "2": "GND"},
           text_side="r")

    # receiver mux + chain flip-flop -------------------------------------------
    u2 = {"16": "+3V3", "8": "GND", "7": "GND", "3": "ANA", "11": "S0", "10": "S1", "9": "S2",
          "6": "R_DAT_OUT"}
    for i, a in enumerate(["13", "14", "15", "12", "1", "5", "2", "4"]):   # A0..A7
        u2[a] = f"SIG{i + 1}"
    s.part("74xx", "74HC4051", "U2", "74HC4051PW", TSSOP16, 190.5, 76.2, u2,
           ds="https://assets.nexperia.com/documents/data-sheet/74HC_HCT4051.pdf",
           props=(("Variant", "R"),))
    s.part("74xGxx", "74LVC1G79", "U3", "74LVC1G79DBV", SOT235, 254.0, 76.2,
           {"1": "R_DAT_IN", "2": "R_CLK", "3": "GND", "4": "R_DAT_OUT", "5": "+3V3"},
           ds="https://www.ti.com/lit/ds/symlink/sn74lvc1g79.pdf", props=(("Variant", "R"),))
    s.part("Device", "C_Small", "C4", "100n", C0603, 215.9, 60.96, {"1": "+3V3", "2": "GND"},
           text_side="r", props=(("Variant", "R"),))
    s.part("Device", "C_Small", "C5", "100n", C0603, 274.32, 66.04, {"1": "+3V3", "2": "GND"},
           text_side="r", props=(("Variant", "R"),))

    # variant jumpers (0R) -------------------------------------------------------
    s.part("Device", "R_Small", "R2", "0R", R0603, 304.8, 63.5, {"1": "+5V", "2": "VPOS"},
           text_side="r", props=(("Variant", "E"),))
    s.part("Device", "R_Small", "R3", "0R", R0603, 320.04, 63.5, {"1": "GND", "2": "VPOS"},
           text_side="r", props=(("Variant", "R"),))
    s.part("Device", "R_Small", "R4", "0R", R0603, 304.8, 86.36, {"1": "E_DAT_IN", "2": "E_DAT_OUT"},
           text_side="r", props=(("Variant", "R"),))
    s.part("Device", "R_Small", "R5", "0R", R0603, 320.04, 86.36, {"1": "R_DAT_IN", "2": "R_DAT_OUT"},
           text_side="r", props=(("Variant", "E"),))

    # optical positions --------------------------------------------------------
    x0 = 96.52
    for i in range(8):
        x = x0 + i * 25.4
        s.part("ir_touch", "IR_SL", f"OP{i + 1}", "IR_SL", OPTO_FP, x, 147.32,
               {"1": f"SIG{i + 1}", "2": "VPOS"}, custom=cust, text_side="r",
               props=(("E", "VSMB2943SLX01"), ("R", "VEMT2023SLX01")))
        s.part("Device", "R_Small", f"R{11 + i}", "10k", R0603, x + 10.16, 147.32,
               {"1": "+3V3", "2": f"SIG{i + 1}"}, text_side="r", props=(("Variant", "R"),))

    # local 3.3 V regulator (each board makes its own logic supply) ------------
    s.part("Regulator_Linear", "XC6206PxxxMR", "U4", "XC6206P332MR", "Package_TO_SOT_SMD:SOT-23-3",
           358.14, 101.6, {"3": "+5V", "2": "+3V3", "1": "GND"},
           ds="https://www.torexsemi.com/file/xc6206/XC6206.pdf")
    s.part("Device", "C_Small", "C6", "1u", C0603, 342.9, 116.84, {"1": "+5V", "2": "GND"},
           text_side="r")
    s.part("Device", "C_Small", "C7", "1u", C0603, 373.38, 116.84, {"1": "+3V3", "2": "GND"},
           text_side="r")
    s.text("U4: +5V -> +3V3 for this board only (TLC5916 ~16-22 mA,\n"
           "or 74HC4051 + 74LVC1G79 + receivers). No 3.3 V on the FFC.", 337.82, 132.08, 1.27)

    # optional 5 V injection pads (large frames: feed +5V every ~1 m) ----------
    s.part("Connector", "TestPoint", "TP1", "+5V_INJ", "TestPoint:TestPoint_Pad_2.0x2.0mm",
           345.44, 152.4, {"1": "+5V"})
    s.part("Connector", "TestPoint", "TP2", "GND_INJ", "TestPoint:TestPoint_Pad_2.0x2.0mm",
           365.76, 152.4, {"1": "GND"})
    s.text("TP1/TP2: solder pads for extra 5 V feed wires (big TVs).", 337.82, 165.1, 1.27)

    # power flags ---------------------------------------------------------------
    s.pwr_flag("+5V", 355.6, 55.88)
    s.pwr_flag("GND", 381.0, 55.88)

    # notes ---------------------------------------------------------------------
    s.text(f"IR TOUCH FRAME - SEGMENT, {pitch} mm PITCH ({length} mm long), rev A", 15.24, 15.24, 3, True)
    s.text("One PCB, two assembly variants. Every position (OP1..OP8) is the same footprint:\n"
           "  E = emitter board  : OPn = VSMB2943SLX01 (pin1 cathode -> SIGn = TLC5916 OUTn, pin2 anode -> VPOS = +5V via R2)\n"
           "  R = receiver board : OPn = VEMT2023SLX01 (pin1 collector -> SIGn, 10k pull-up to +3V3; pin2 emitter -> VPOS = GND via R3)\n"
           "  (Vishay SL taping table, drawing 9.800-5123.01-4: lead I = cathode / collector.) Receiver output is inverted: more light = lower SIGn.\n"
           "  NEVER fit R2 and R3 on the same board (shorts +5V to GND).\n"
           "Populate:  E: U1, R1, R2, R5, U4, C1-C3, C6, C7, OP1-8 = VSMB2943SLX01\n"
           "           R: U2, U3, R3, R4, R11-R18, U4, C1-C7, OP1-8 = VEMT2023SLX01   (U1 not fitted)\n"
           "Power: only +5V comes over the FFC (conductors 2 and 15); U4 makes the local +3V3.",
           15.24, 22.86, 1.5)
    s.text("CHAINS:\n"
           "  E chain: E_DAT_IN -> TLC5916 shift reg -> E_DAT_OUT (R4 bypass on R boards). One LED on at a time,\n"
           "           pulse width set by ~{E_OE} (low = LEDs on, pulled high on controller).\n"
           "  R chain: R_DAT_IN -> 74LVC1G79 D-FF -> R_DAT_OUT (R5 bypass on E boards). Walking ZERO:\n"
           "           Q = 0 enables this board's 74HC4051 (~{E}); S0..S2 pick the receiver -> ANA bus.",
           15.24, 190.5, 1.5)
    rows = "\n".join(f"  {p:2d}  {BUS[p]:<8}  J2 pin {p:2d} / J1 pin {17 - p:2d}" for p in range(1, 17))
    s.text("FFC CONDUCTORS (straight 16-pin 0.5 mm cable, same-side contacts):\n" + rows +
           "\n  (conductor 10 / 14: R_DAT / E_DAT IN on J1, OUT on J2)", 15.24, 218.44, 1.27)
    s.text("PINOUT: Vishay taping table (drawing 9.800-5123.01-4) - lead I = cathode (VSMB2943SLX01)\n"
           "= collector (VEMT2023SLX01). Hence common-emitter receiver: collector = signal, emitter = GND.",
           200.66, 218.44, 1.5)

    d = os.path.join(KICAD, name)
    os.makedirs(d, exist_ok=True)
    s.save(os.path.join(d, f"{name}.kicad_sch"), DATE)
    sym_lib_table(d)
    project_file(d, name)
    return s


# -------------------------------------------------------------- controller --
def controller():
    name = "controller"
    s = Sheet(name, "IR touch frame - controller (Raspberry Pi Pico 2)",
              comments=("USB HID multi-touch + CDC diagnostics, drives the FFC segment chains",
                        "J1/J2 are in parallel: one branch for emitter boards, one for receiver boards",
                        "Generated by tools/gen_schematics.py - edit the generator, not this file"))
    pico = {str(i): "NC" for i in range(1, 41)}
    for p in (3, 8, 13, 18, 23, 28, 33, 38):
        pico[str(p)] = "GND"
    pico.update({"4": "GP2_ECLK", "5": "GP3_EDAT", "6": "GP4_ELAT", "7": "GP5_EOE",
                 "9": "GP6_RCLK", "10": "GP7_RDAT", "11": "GP8_S0", "12": "GP9_S1",
                 "14": "GP10_S2", "31": "ADC0", "32": "V5_MON", "40": "VBUS", "30": "RUN",
                 "36": "+3V3"})
    s.part("ir_touch", "RPi_Pico2", "U1", "Raspberry Pi Pico 2", PICO_FP, 76.2, 104.14, pico,
           custom=LIB, ds="https://datasheets.raspberrypi.com/pico/pico-2-datasheet.pdf")

    # series resistors (source termination, 33R)
    sigs = [("GP2_ECLK", "E_CLK"), ("GP3_EDAT", "E_DAT"), ("GP4_ELAT", "E_LAT"),
            ("GP5_EOE", "~{E_OE}"), ("GP6_RCLK", "R_CLK"), ("GP7_RDAT", "R_DAT"),
            ("GP8_S0", "S0"), ("GP9_S1", "S1"), ("GP10_S2", "S2")]
    for i, (a, b) in enumerate(sigs):
        s.part("Device", "R_Small", f"R{i + 1}", "33R", R0603, 132.08 + i * 12.7, 63.5,
               {"1": a, "2": b}, text_side="r")
    s.part("Device", "R_Small", "R10", "10k", R0603, 132.08, 88.9, {"1": "+3V3", "2": "~{E_OE}"},
           text_side="r")
    s.text("R10 keeps all LEDs off (OE high) until the firmware runs", 139.7, 96.52, 1.27)

    # analog buffer
    s.part("Device", "R_Small", "R11", "1M", R0603, 132.08, 129.54, {"1": "ANA", "2": "GND"},
           text_side="r")
    s.part("Amplifier_Operational", "TLV9061xDBV", "U2", "TLV9061IDBVR", SOT235, 160.02, 129.54,
           {"3": "ANA", "4": "ANA_BUF", "1": "ANA_BUF", "5": "+3V3", "2": "GND"},
           ds="https://www.ti.com/lit/ds/symlink/tlv9061.pdf")
    s.part("Device", "R_Small", "R12", "100R", R0603, 185.42, 129.54, {"1": "ANA_BUF", "2": "ADC0"},
           text_side="r")
    s.part("Device", "C_Small", "C6", "1n", C0603, 198.12, 129.54, {"1": "ADC0", "2": "GND"},
           text_side="r")
    s.part("Device", "C_Small", "C5", "100n", C0603, 172.72, 111.76, {"1": "+3V3", "2": "GND"},
           text_side="r")
    s.text("ANA bus (one enabled 74HC4051 at a time) -> unity buffer -> ADC0 (GP26)", 132.08, 142.24, 1.27)

    # 5 V monitor
    s.part("Device", "R_Small", "R13", "10k", R0603, 220.98, 124.46, {"1": "+5V", "2": "V5_MON"},
           text_side="r")
    s.part("Device", "R_Small", "R14", "10k", R0603, 220.98, 137.16, {"1": "V5_MON", "2": "GND"},
           text_side="r")

    # power: USB (VBUS) or external 5 V, each through a polyfuse and a Schottky diode
    s.part("Device", "Polyfuse_Small", "F1", "0.5A hold", "Fuse:Fuse_1206_3216Metric", 241.3, 63.5,
           {"1": "VBUS", "2": "VBUS_F"}, text_side="r")
    s.part("Device", "D_Schottky_Small", "D1", "SS34", "Diode_SMD:D_SMA", 254.0, 76.2,
           {"2": "VBUS_F", "1": "+5V"})
    s.part("Connector", "Screw_Terminal_01x02", "J3", "5V_EXT",
           "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal",
           228.6, 101.6, {"1": "VEXT", "2": "GND"})
    s.part("Device", "Polyfuse_Small", "F2", "2A hold", "Fuse:Fuse_1812_4532Metric", 241.3, 101.6,
           {"1": "VEXT", "2": "VEXT_F"}, text_side="r")
    s.part("Device", "D_Schottky_Small", "D2", "SS34", "Diode_SMD:D_SMA", 254.0, 114.3,
           {"2": "VEXT_F", "1": "+5V"})
    s.part("Device", "C_Small", "C1", "47u 10V", C1206, 276.86, 88.9, {"1": "+5V", "2": "GND"},
           text_side="r")
    s.part("Device", "C_Small", "C2", "100n", C0603, 289.56, 88.9, {"1": "+5V", "2": "GND"},
           text_side="r")
    s.text("+5V chain = USB (17\"-32\", <=0.5 A) OR external 5 V / 3 A on J3 (big TVs),\n"
           "both may be connected (D1/D2). +3V3 here = Pico 3V3_OUT (buffer + pull-up only);\n"
           "every segment makes its own 3.3 V, so no 3.3 V travels on the FFC.", 228.6, 127.0, 1.27)

    # reset button
    s.part("Switch", "SW_Push", "SW1", "RESET", "Button_Switch_SMD:SW_SPST_EVQP0", 132.08, 165.1,
           {"1": "RUN", "2": "GND"})

    # FFC connectors (both = "J2 style": pin p = conductor p)
    for k, x in (("J1", 254.0), ("J2", 317.5)):
        s.part("Connector_Generic", "Conn_01x16", k, "FFC_CHAIN", FFC, x, 177.8,
               {str(p): n for p, n in BUS.items()},
               props=(("MPN", "Hirose FH12-16S-0.5SH or equivalent"),))
    s.text("J1, J2 in parallel. Typical frame: controller in the bottom-left corner,\n"
           "J1 -> emitter boards (left side, then top), J2 -> receiver boards (bottom, then right).\n"
           "E_DAT simply passes through receiver boards (R4) and R_DAT through emitter boards (R5).",
           254.0, 205.74, 1.27)

    for i in range(4):
        s.part("Mechanical", "MountingHole", f"H{i + 1}", "M2.5", "MountingHole:MountingHole_2.7mm_M2.5",
               355.6 + i * 10.16, 30.48, {})

    s.pwr_flag("+5V", 355.6, 55.88)
    s.pwr_flag("GND", 368.3, 55.88)

    s.text("IR TOUCH FRAME - CONTROLLER, rev A", 15.24, 15.24, 3, True)
    s.text("Raspberry Pi Pico 2 (RP2350): PIO shifts the chains, ADC0 samples the receivers,\n"
           "USB = HID touchscreen (no driver) + CDC serial for the alignment / diagnostics tool.\n"
           "GPIO: GP2 E_CLK, GP3 E_DAT, GP4 E_LAT, GP5 ~E_OE (PWM), GP6 R_CLK, GP7 R_DAT,\n"
           "      GP8-10 S0-S2, GP26 ADC0 = receiver signal, GP27 ADC1 = 5 V monitor (/2).",
           15.24, 22.86, 1.5)

    d = os.path.join(KICAD, name)
    os.makedirs(d, exist_ok=True)
    s.save(os.path.join(d, f"{name}.kicad_sch"), DATE)
    sym_lib_table(d)
    project_file(d, name)
    return s


if __name__ == "__main__":
    write_lib()
    sheets = [segment(5), segment(10), controller()]
    for sh in sheets:
        print(sh.project, "nets:", len(sh.netpins))
