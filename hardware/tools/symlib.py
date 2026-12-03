"""Symbol library helpers: load KiCad library symbols and build custom ones."""
import copy
import os

from kisexp import parse, dump, find, find1, unq

KICAD_SYM_DIR = "/usr/share/kicad/symbols"
_cache = {}


def _load_lib(lib):
    if lib not in _cache:
        path = os.path.join(KICAD_SYM_DIR, lib + ".kicad_sym")
        root = parse(open(path).read())[0]
        _cache[lib] = {unq(s[1]): s for s in find(root, "symbol")}
    return _cache[lib]


def _rename_units(sym, old, new):
    for sub in find(sym, "symbol"):
        name = unq(sub[1])
        if name.startswith(old + "_"):
            sub[1] = '"' + new + name[len(old):] + '"'


def library_symbol(lib_id):
    """Return a flattened copy of a stock KiCad symbol named 'Lib:Name'."""
    lib, name = lib_id.split(":")
    syms = _load_lib(lib)
    sym = copy.deepcopy(syms[name])
    ext = find1(sym, "extends")
    if ext:
        base = copy.deepcopy(syms[unq(ext[1])])
        base_name = unq(base[1])
        own_props = {unq(p[1]): p for p in find(sym, "property")}
        out = [base[0], '"' + name + '"']
        for item in base[2:]:
            if isinstance(item, list) and item[0] == "property" and unq(item[1]) in own_props:
                out.append(own_props.pop(unq(item[1])))
            else:
                out.append(item)
        out.extend(own_props.values())
        _rename_units(out, base_name, name)
        sym = out
    sym[1] = '"' + lib_id + '"'
    return sym


def symbol_pins(sym):
    """Yield (number, name, etype, x, y, angle, hidden) for every pin."""
    pins = []
    for sub in find(sym, "symbol"):
        for pin in find(sub, "pin"):
            at = find1(pin, "at")
            pins.append((
                unq(find1(pin, "number")[1]),
                unq(find1(pin, "name")[1]),
                pin[1],
                float(at[1]), float(at[2]), int(float(at[3])),
                "hide" in pin,
            ))
    return pins


# --------------------------------------------------------------------------
# Custom symbols (sa818_radio library)
# --------------------------------------------------------------------------

def _font(size=1.27):
    return f"(effects (font (size {size} {size})))"


def _prop(key, val, x, y, hide=False, justify=None):
    j = f" (justify {justify})" if justify else ""
    h = " hide" if hide else ""
    return f'(property "{key}" "{val}" (at {x} {y} 0) (effects (font (size 1.27 1.27)){j}{h}))'


def make_ic(name, ref, footprint, description, left=(), right=(), top=(), bottom=(),
            width=15.24, datasheet="", keywords=""):
    """Build a rectangular symbol.

    left/right/top/bottom: lists of (number, name, etype) or None for a gap.
    Pins are on a 2.54 mm pitch, 2.54 mm long.
    """
    pitch, plen = 2.54, 2.54
    rows = max(len(left), len(right), 1)
    height = (rows + 1) * pitch
    cols = max(len(top), len(bottom))
    width = max(width, (cols + 1) * pitch)
    # snap to 2.54 grid so pins land on the grid
    width = round(width / 2.54) * 2.54
    height = round(height / 2.54) * 2.54
    import math
    ly = math.floor((len(left) - 1) / 2) * pitch
    ry = math.floor((len(right) - 1) / 2) * pitch
    ext_y = max(ly, (len(left) - 1) * pitch - ly, ry, (len(right) - 1) * pitch - ry, 0)
    hh = math.ceil((ext_y + pitch) / 2.54) * 2.54
    tx = math.floor((len(top) - 1) / 2) * pitch if top else 0
    bx = math.floor((len(bottom) - 1) / 2) * pitch if bottom else 0
    ext_x = max(tx, bx, (len(top) - 1) * pitch - tx if top else 0, (len(bottom) - 1) * pitch - bx if bottom else 0)
    hw = max(math.ceil(width / 2 / 2.54) * 2.54, math.ceil((ext_x + pitch) / 2.54) * 2.54)
    pins = []

    def add1(num, pname, etype, x, y, ang, hide=False):
        pins.append(
            f'(pin {etype} line (at {x:.2f} {y:.2f} {ang}) (length {plen}){" hide" if hide else ""} '
            f'(name "{pname}" {_font()}) (number "{num}" {_font()}))'
        )

    def add(num, pname, etype, x, y, ang):
        if isinstance(num, tuple):  # stacked: first visible, rest hidden
            for i, (n, nm, et) in enumerate((num, *pname)):
                add1(n, nm, et if i == 0 else "passive", x, y, ang, hide=i > 0)
        else:
            add1(num, pname, etype, x, y, ang)

    y0 = ly
    for i, p in enumerate(left):
        if p and isinstance(p, list):
            add(p[0], p[1:], None, -hw - plen, y0 - i * pitch, 0)
        elif p:
            add(p[0], p[1], p[2], -hw - plen, y0 - i * pitch, 0)
    y0 = ry
    for i, p in enumerate(right):
        if p and isinstance(p, list):
            add(p[0], p[1:], None, hw + plen, y0 - i * pitch, 180)
        elif p:
            add(p[0], p[1], p[2], hw + plen, y0 - i * pitch, 180)
    x0 = -tx
    for i, p in enumerate(top):
        if p and isinstance(p, list):
            add(p[0], p[1:], None, x0 + i * pitch, hh + plen, 270)
        elif p:
            add(p[0], p[1], p[2], x0 + i * pitch, hh + plen, 270)
    x0 = -bx
    for i, p in enumerate(bottom):
        if p and isinstance(p, list):
            add(p[0], p[1:], None, x0 + i * pitch, -hh - plen, 90)
        elif p:
            add(p[0], p[1], p[2], x0 + i * pitch, -hh - plen, 90)

    text = (
        f'(symbol "{name}" (in_bom yes) (on_board yes)\n'
        f'  {_prop("Reference", ref, -hw, hh + 1.27, justify="left bottom")}\n'
        f'  {_prop("Value", name, hw, hh + 1.27, justify="right bottom")}\n'
        f'  {_prop("Footprint", footprint, 0, -hh - 5, hide=True)}\n'
        f'  {_prop("Datasheet", datasheet, 0, -hh - 7, hide=True)}\n'
        f'  {_prop("ki_keywords", keywords, 0, 0, hide=True)}\n'
        f'  {_prop("ki_description", description, 0, 0, hide=True)}\n'
        f'  (symbol "{name}_0_1" (rectangle (start {-hw:.2f} {hh:.2f}) (end {hw:.2f} {-hh:.2f}) '
        f'(stroke (width 0.254) (type default)) (fill (type background))))\n'
        f'  (symbol "{name}_1_1"\n    ' + "\n    ".join(pins) + "\n  )\n)"
    )
    return parse(text)[0]


def custom_symbols():
    """All symbols of the project library, keyed by bare name."""
    S = {}
    S["SA818"] = make_ic(
        "SA818", "U", "sa818_radio:SA818",
        "G-NiceRF SA818/SA818S VHF/UHF FM transceiver module, 1 W, UART AT control "
        "(pin compatible with DRA818)",
        left=[("18", "MIC_IN", "input"), ("5", "~{PTT}", "input"), ("6", "PD", "input"),
              ("7", "H/~{L}", "input"), None, ("12", "ANT", "bidirectional"),
              None, ("2", "NC", "no_connect"), ("4", "NC", "no_connect"), ("11", "NC", "no_connect")],
        right=[("8", "VBAT", "power_in"), ("16", "RXD", "input"), ("17", "TXD", "output"),
               ("1", "SQ", "output"), ("3", "AF_OUT", "output"), None,
               ("13", "NC", "no_connect"), ("14", "NC", "no_connect"), ("15", "NC", "no_connect")],
        bottom=[[("9", "GND", "power_in"), ("10", "GND", "power_in")]],
        width=20.32, keywords="SA818 DRA818 VHF UHF transceiver",
    )
    S["AD8307"] = make_ic(
        "AD8307", "U", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
        "Analog Devices AD8307 log amplifier, DC-500 MHz, 92 dB, 25 mV/dB, SOIC-8",
        left=[("8", "INP", "input"), ("1", "INM", "input"), None, ("6", "ENB", "input")],
        right=[("4", "OUT", "output"), None, ("3", "OFS", "passive"), ("5", "INT", "passive")],
        top=[("7", "VPS", "power_in")], bottom=[("2", "COM", "power_in")],
        width=15.24, datasheet="https://www.analog.com/media/en/technical-documentation/data-sheets/AD8307.pdf",
        keywords="log amplifier RF detector",
    )
    S["TP4056"] = make_ic(
        "TP4056", "U", "Package_SO:SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.41x3.3mm",
        "1 A standalone linear Li-ion charger, ESOP-8",
        left=[("4", "VCC", "power_in"), ("8", "CE", "input"), ("2", "PROG", "passive"), ("1", "TEMP", "input")],
        right=[("5", "BAT", "power_out"), None, ("7", "~{CHRG}", "open_collector"), ("6", "~{STDBY}", "open_collector")],
        bottom=[[("3", "GND", "power_in"), ("9", "EP", "passive")]],
        width=15.24, keywords="Li-ion charger",
    )
    S["DW01A"] = make_ic(
        "DW01A", "U", "Package_TO_SOT_SMD:SOT-23-6",
        "One-cell Li-ion protection IC, SOT-23-6",
        left=[("5", "VCC", "power_in"), ("2", "CS", "input"), ("4", "TD", "input")],
        right=[("1", "OD", "output"), ("3", "OC", "output")],
        bottom=[("6", "GND", "power_in")],
        width=10.16, keywords="battery protection",
    )
    S["FS8205A"] = make_ic(
        "FS8205A", "Q", "Package_TO_SOT_SMD:SOT-23-6",
        "Dual N-channel MOSFET, common drain, 20 V 6 A, SOT-23-6 (battery protection switch)",
        left=[("1", "S1", "passive"), ("6", "G1", "input"), None, ("4", "G2", "input"), ("3", "S2", "passive")],
        right=[[("2", "D", "passive"), ("5", "D", "passive")]],
        width=10.16, keywords="dual MOSFET battery protection",
    )
    S["DirCoupler"] = make_ic(
        "DirCoupler", "DC", "sa818_radio:DirCoupler_Microstrip",
        "Dual directional coupler made from PCB microstrip coupled lines (forward + reflected)",
        left=[("1", "IN", "passive"), None, ("3", "FWD", "passive"), ("4", "FWD_TERM", "passive")],
        right=[("2", "OUT", "passive"), None, ("5", "REF", "passive"), ("6", "REF_TERM", "passive")],
        width=27.94, keywords="directional coupler SWR",
    )
    S["SC16IS752"] = make_ic(
        "SC16IS752", "U", "Package_SO:TSSOP-28_4.4x9.7mm_P0.65mm",
        "NXP SC16IS752 dual UART with I2C/SPI interface, 64-byte FIFOs, 8 GPIO, TSSOP-28",
        left=[("5", "~{RESET}", "input"), ("15", "~{IRQ}", "open_collector"), ("10", "A0/~{CS}", "input"),
              ("11", "A1/SI", "input"), ("12", "n.c./SO", "output"), ("13", "SCL/SCLK", "input"),
              ("14", "SDA/VSS", "bidirectional"), ("9", "I2C/~{SPI}", "input"), None,
              ("6", "XTAL1", "input"), ("7", "XTAL2", "output")],
        right=[("3", "TXA", "output"), ("4", "RXA", "input"), ("1", "~{RTSA}", "output"), ("2", "~{CTSA}", "input"),
               None, ("23", "TXB", "output"), ("24", "RXB", "input"), ("17", "~{RTSB}", "output"),
               ("16", "~{CTSB}", "input"), None,
               ("18", "GPIO0", "bidirectional"), ("19", "GPIO1", "bidirectional"), ("20", "GPIO2", "bidirectional"),
               ("21", "GPIO3", "bidirectional"), ("25", "GPIO4", "bidirectional"), ("26", "GPIO5", "bidirectional"),
               ("27", "GPIO6", "bidirectional"), ("28", "GPIO7", "bidirectional")],
        top=[("8", "VDD", "power_in")], bottom=[("22", "VSS", "power_in")],
        width=22.86, datasheet="https://www.nxp.com/docs/en/data-sheet/SC16IS752_SC16IS762.pdf",
        keywords="UART I2C bridge",
    )
    S["74LVC1G123"] = make_ic(
        "74LVC1G123", "U", "Package_SO:VSSOP-8_2.3x2mm_P0.5mm",
        "Single retriggerable monostable multivibrator with Schmitt-trigger inputs (US8/VSSOP-8)",
        left=[("1", "~{A}", "input"), ("2", "B", "input"), ("3", "~{CLR}", "input"), None,
              ("6", "Cext", "passive"), ("7", "RCext", "passive")],
        right=[("5", "Q", "output")],
        top=[("8", "VCC", "power_in")], bottom=[("4", "GND", "power_in")],
        width=12.7, keywords="monostable watchdog",
    )
    S["74LVC2G66"] = make_ic(
        "74LVC2G66", "U", "Package_SO:VSSOP-8_2.3x2mm_P0.5mm",
        "Dual bilateral analog switch, control high = ON (US8/VSSOP-8)",
        left=[("1", "1Y/Z", "passive"), ("7", "1E", "input"), None, ("5", "2Y/Z", "passive"), ("3", "2E", "input")],
        right=[("2", "1Z/Y", "passive"), None, None, ("6", "2Z/Y", "passive")],
        top=[("8", "VCC", "power_in")], bottom=[("4", "GND", "power_in")],
        width=12.7, keywords="analog switch",
    )
    S["TDA1308"] = make_ic(
        "TDA1308", "U", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
        "Class-AB stereo headphone driver, 3-7 V single supply, SOIC-8",
        left=[("3", "INA+", "input"), ("2", "INA-", "input"), None, ("5", "INB+", "input"), ("6", "INB-", "input")],
        right=[("1", "OUTA", "output"), None, None, ("7", "OUTB", "output")],
        top=[("8", "VDD", "power_in")], bottom=[("4", "VSS", "power_in")],
        width=12.7, keywords="headphone amplifier",
    )
    # ---- PWR/SWR meter parts (library "pwrswr")
    S["MCP6002"] = make_ic(
        "MCP6002", "U", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
        "Dual rail-to-rail CMOS op-amp, 1.8-6 V, 1 MHz, SOIC-8 (both units in one symbol)",
        left=[("3", "+A", "input"), ("2", "-A", "input"), None, ("5", "+B", "input"), ("6", "-B", "input")],
        right=[("1", "OUTA", "output"), None, None, ("7", "OUTB", "output")],
        top=[("8", "V+", "power_in")], bottom=[("4", "V-", "power_in")],
        width=12.7, keywords="op-amp rail-to-rail")
    S["LM339"] = make_ic(
        "LM339", "U", "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm",
        "Quad open-collector comparator, 2-36 V, SOIC-14 (all four units in one symbol)",
        left=[("7", "+1", "input"), ("6", "-1", "input"), ("5", "+2", "input"), ("4", "-2", "input"),
              ("9", "+3", "input"), ("8", "-3", "input"), ("11", "+4", "input"), ("10", "-4", "input")],
        right=[("1", "OUT1", "open_collector"), ("2", "OUT2", "open_collector"),
               ("14", "OUT3", "open_collector"), ("13", "OUT4", "open_collector")],
        top=[("3", "V+", "power_in")], bottom=[("12", "GND", "power_in")],
        width=12.7, keywords="comparator quad")
    S["ESP32C3_SuperMini"] = make_ic(
        "ESP32C3_SuperMini", "A", "pwrswr:ESP32C3_SuperMini",
        "ESP32-C3 SuperMini board, 22.5x18 mm, 2x8 pins 2.54 mm, rows 15.24 mm apart (USB-C at the top)",
        left=[("1", "5V", "power_in"), ("2", "GND", "power_in"), ("3", "3V3", "power_out"),
              ("4", "GPIO4", "bidirectional"), ("5", "GPIO3", "bidirectional"), ("6", "GPIO2", "bidirectional"),
              ("7", "GPIO1", "bidirectional"), ("8", "GPIO0", "bidirectional")],
        right=[("16", "GPIO5", "bidirectional"), ("15", "GPIO6", "bidirectional"), ("14", "GPIO7", "bidirectional"),
               ("13", "GPIO8", "bidirectional"), ("12", "GPIO9", "bidirectional"), ("11", "GPIO10", "bidirectional"),
               ("10", "GPIO20/RX", "bidirectional"), ("9", "GPIO21/TX", "bidirectional")],
        width=20.32, keywords="ESP32-C3 SuperMini")
    S["Coupler"] = make_ic(
        "Coupler", "DC", "pwrswr:Coupler_50W_16mm",
        "Single-section microstrip directional coupler made of PCB copper (net tie 1-2 main line, 3-4 coupled line)",
        left=[("1", "MAIN_L", "passive"), None, ("3", "CPL_L", "passive")],
        right=[("2", "MAIN_R", "passive"), None, ("4", "CPL_R", "passive")],
        width=17.78, keywords="directional coupler SWR")
    S["CapTap"] = make_ic(
        "CapTap", "CT", "pwrswr:CapTap_0p15pF",
        "Printed capacitive RF voltage sample: B.Cu pad under the 50 ohm line, about 0.15 pF",
        left=[("1", "TAP", "passive")], width=7.62, keywords="RF sample")
    return S


PWRSWR_SYMBOLS = ("MCP6002", "LM339", "ESP32C3_SuperMini", "Coupler", "CapTap")


def write_custom_library(path, names=None):
    syms = custom_symbols()
    if names is not None:
        syms = {k: v for k, v in syms.items() if k in names}
    body = "\n".join("  " + dump(s, 1) for s in syms.values())
    with open(path, "w") as fh:
        fh.write("(kicad_symbol_lib (version 20220914) (generator kicad_symbol_editor)\n")
        fh.write(body + "\n)\n")
