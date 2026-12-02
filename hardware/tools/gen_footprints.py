#!/usr/bin/env python3
"""Generate the project footprints (sa818_radio.pretty).

SA818: 18 castellated pads, 35.6 x 19 mm body. Pad geometry follows the
kv4p HT production footprint for the pin-compatible DRA818V.

DirCoupler_Microstrip: dual directional coupler made of PCB copper.
Main 50-ohm line plus two parallel coupled lines (forward and reflected)
for the JLCPCB JLC04161H-7628 4-layer stack (L1-L2 dielectric 0.21 mm,
er ~4.4): 0.38 mm lines, 0.20 mm gap, 15 mm coupled length.
Estimated coupling about -30 dB at 435 MHz and -40 dB at 145 MHz.
It is a net-tie footprint: pads 1-2, 3-4 and 5-6 are each joined by copper.
"""
import os
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "sa818-radio-board", "lib", "sa818_radio.pretty")
NS = uuid.UUID("0f3e2b1c-7d6a-4c55-9e1f-3a2b1c0d9e8f")

W_RF = 0.38       # 50 ohm line width (mm)
GAP = 0.20        # coupled-line gap (edge to edge)
L_CPL = 15.0      # coupled length (mm)


def u(*a):
    return str(uuid.uuid5(NS, "/".join(map(str, a))))


def text(kind, val, x, y, layer, hide=False):
    h = " hide" if hide else ""
    return (f'  (fp_text {kind} "{val}" (at {x} {y}) (layer "{layer}"){h}\n'
            f'    (effects (font (size 1 1) (thickness 0.15)))\n    (tstamp {u(kind, val, x, y)}))\n')


def line(x1, y1, x2, y2, layer, w):
    return (f'  (fp_line (start {x1:.3f} {y1:.3f}) (end {x2:.3f} {y2:.3f}) '
            f'(stroke (width {w}) (type solid)) (layer "{layer}") (tstamp {u("l", x1, y1, x2, y2, layer)}))\n')


def rect(x1, y1, x2, y2, layer, w=0.1):
    return (line(x1, y1, x2, y1, layer, w) + line(x2, y1, x2, y2, layer, w) +
            line(x2, y2, x1, y2, layer, w) + line(x1, y2, x1, y1, layer, w))


def pad(num, x, y, sx, sy, shape="rect"):
    return (f'  (pad "{num}" smd {shape} (at {x:.3f} {y:.3f}) (size {sx} {sy}) '
            f'(layers "F.Cu" "F.Paste" "F.Mask") (tstamp {u("p", num, x, y)}))\n')


def sa818():
    name = "SA818"
    s = (f'(footprint "{name}" (version 20221018) (generator pcbnew)\n  (layer "F.Cu")\n'
         '  (descr "G-NiceRF SA818 / SA818S VHF/UHF module, 18 castellated pads, 35.6x19 mm (DRA818 compatible)")\n'
         '  (tags "SA818 DRA818 transceiver module")\n  (attr smd)\n')
    s += text("reference", "REF**", -15.8, -12.9, "F.SilkS")
    s += text("value", name, 0, 12.2, "F.Fab")
    top = [(1, -13.35), (2, -8.9), (3, -4.45), (4, 0.0), (5, 4.45), (6, 8.9), (7, 13.35)]
    for n, x in top:
        s += pad(n, x, -9.325, 1.88, 3.47)
    for n, y in [(8, -6.9), (9, -2.3), (10, 2.3), (11, 6.9)]:
        s += pad(n, 17.625, y, 3.47, 1.88)
    bot = [(12, 13.35), (13, 8.9), (14, 4.45), (15, 0.0), (16, -4.45), (17, -8.9), (18, -13.35)]
    for n, x in bot:
        s += pad(n, x, 9.325, 1.88, 3.47)
    s += rect(-17.8, -9.5, 17.8, 9.5, "F.Fab")
    s += rect(-19.0, -11.2, 19.6, 11.2, "F.CrtYd", 0.05)
    # silk: outline segments between pads + pin-1 mark
    s += line(-17.9, -2.6, -17.9, 2.6, "F.SilkS", 0.12)
    s += line(-15.0, -11.3, -11.7, -11.3, "F.SilkS", 0.12)
    s += line(-17.9, -11.3, -15.0, -11.3, "F.SilkS", 0.12)
    s += text("user", "ANT", 13.35, 6.0, "F.SilkS")
    s += text("user", "${REFERENCE}", 0, 0, "F.Fab")
    return name, s + ")\n"


def coupler():
    name = "DirCoupler_Microstrip"
    pitch = W_RF + GAP
    yf, yr = -pitch, pitch           # forward line above, reflected below the main line
    off = 2.0                        # ports break away from the main line by this much
    s = (f'(footprint "{name}" (version 20221018) (generator pcbnew)\n  (layer "F.Cu")\n'
         f'  (descr "Dual directional coupler, microstrip coupled lines, w={W_RF} gap={GAP} L={L_CPL} mm, '
         f'JLC04161H-7628. ~-30 dB @435 MHz, ~-40 dB @145 MHz. Net tie 1-2, 3-4, 5-6.")\n'
         '  (tags "directional coupler SWR net tie")\n'
         '  (attr smd exclude_from_pos_files exclude_from_bom)\n'
         '  (net_tie_pad_groups "1, 2" "3, 4" "5, 6")\n')
    s += text("reference", "REF**", L_CPL / 2, -4.0, "F.SilkS")
    s += text("value", name, L_CPL / 2, 4.2, "F.Fab")
    # main line: pad 1 (IN) at x=-1, pad 2 (OUT) at x=L+1
    s += pad(1, -1.0, 0, W_RF, W_RF)
    s += pad(2, L_CPL + 1.0, 0, W_RF, W_RF)
    s += line(-1.0, 0, L_CPL + 1.0, 0, "F.Cu", W_RF)
    # forward line (y<0): coupled port 3 at the input end, termination 4 at the output end
    s += line(0, yf, L_CPL, yf, "F.Cu", W_RF)
    s += line(0, yf, -off + pitch, -off, "F.Cu", W_RF)
    s += line(L_CPL, yf, L_CPL + off - pitch, -off, "F.Cu", W_RF)
    s += pad(3, -off + pitch, -off, W_RF, W_RF)
    s += pad(4, L_CPL + off - pitch, -off, W_RF, W_RF)
    # reflected line (y>0): coupled port 5 at the output end, termination 6 at the input end
    s += line(0, yr, L_CPL, yr, "F.Cu", W_RF)
    s += line(0, yr, -off + pitch, off, "F.Cu", W_RF)
    s += line(L_CPL, yr, L_CPL + off - pitch, off, "F.Cu", W_RF)
    s += pad(5, L_CPL + off - pitch, off, W_RF, W_RF)
    s += pad(6, -off + pitch, off, W_RF, W_RF)
    s += text("user", "IN", -1.5, -0.9, "F.Fab")
    s += text("user", "OUT", L_CPL + 1.5, -0.9, "F.Fab")
    s += text("user", "FWD", -1.2, -3.0, "F.SilkS")
    s += text("user", "REF", L_CPL + 1.2, 3.0, "F.SilkS")
    s += rect(-2.0, -3.0, L_CPL + 2.0, 3.0, "F.CrtYd", 0.05)
    s += rect(-1.2, -2.4, L_CPL + 1.2, 2.4, "F.Fab")
    return name, s + ")\n"


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for fn in (sa818, coupler):
        name, body = fn()
        with open(os.path.join(OUT, name + ".kicad_mod"), "w") as fh:
            fh.write(body)
        print("wrote", name)
