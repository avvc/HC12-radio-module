#!/usr/bin/env python3
"""Footprints of the PWR/SWR meter (library "pwrswr").

Coupler_50W_16mm: one coupler section made of PCB copper for JLCPCB 2-layer 1.6 mm FR4.
  Main line 2.6 mm (50 ohm with the top pour 1.5 mm away), coupled line 2.6 mm at 1.2 mm gap,
  16 mm coupled length (cpl_solver.py: kc 0.101, kl 0.171, -38.6 dB @145, -29.2 dB @435 uncompensated).
  Compensation: at each end of the coupled line a via drops to a 2.0 x 2.95 mm B.Cu pad that reaches
  1.0 mm under the main line (~0.067 pF per end, parallel plate + fringe). This adds the missing mutual
  capacitance (kc -> kl) so the forward leak cancels: directivity ~12 dB -> >20 dB (calculated).
  Net tie: 1-2 main line, 3-4 coupled line. A rule area stops the F.Cu pour near the lines.
CapTap_0p15pF: B.Cu pad 2.2 x 2.2 mm under the main line (~0.15 pF) for the band detector.
N_Jack_Panel_Edge: solder pad for the centre pin of a panel N jack at the board edge + GND strap holes.
ESP32C3_SuperMini: 2 x 8 pins, 2.54 mm pitch, rows 15.24 mm apart.
"""
import os
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "pwr-swr-meter", "lib", "pwrswr.pretty")
NS = uuid.UUID("2c6e9a41-55b0-4d2e-8f3c-0e7d6a1b9c44")

W = 2.6          # 50 ohm line width
GAP = 1.2        # coupled-line gap
LC = 16.0        # coupled length
POUR = 1.5       # F.Cu pour distance from the RF lines
X0 = 3.0         # coupled section starts here (pad 1 at x = 0)
LEN = LC + 2 * X0


def u(*a):
    return str(uuid.uuid5(NS, "/".join(map(str, a))))


def text(kind, val, x, y, layer, size=1.0, hide=False):
    h = " hide" if hide else ""
    return (f'  (fp_text {kind} "{val}" (at {x} {y}) (layer "{layer}"){h}\n'
            f'    (effects (font (size {size} {size}) (thickness {size * 0.15:.2f})))\n    (tstamp {u(kind, val, x, y)}))\n')


def line(x1, y1, x2, y2, layer, w):
    return (f'  (fp_line (start {x1:.3f} {y1:.3f}) (end {x2:.3f} {y2:.3f}) '
            f'(stroke (width {w}) (type solid)) (layer "{layer}") (tstamp {u("l", x1, y1, x2, y2, layer)}))\n')


def rect(x1, y1, x2, y2, layer, w=0.1):
    return (line(x1, y1, x2, y1, layer, w) + line(x2, y1, x2, y2, layer, w) +
            line(x2, y2, x1, y2, layer, w) + line(x1, y2, x1, y1, layer, w))


def smd(num, x, y, sx, sy, layers='"F.Cu" "F.Mask"', clearance=None):
    c = f" (clearance {clearance})" if clearance else ""
    return (f'  (pad "{num}" smd rect (at {x:.3f} {y:.3f}) (size {sx:.3f} {sy:.3f}) '
            f'(layers {layers}){c} (tstamp {u("p", num, x, y, layers)}))\n')


def tht(num, x, y, size, drill, layers='"*.Cu" "*.Mask"', shape="circle", clearance=None):
    c = f" (clearance {clearance})" if clearance else ""
    return (f'  (pad "{num}" thru_hole {shape} (at {x:.3f} {y:.3f}) (size {size} {size}) (drill {drill}) '
            f'(layers {layers}){c} (tstamp {u("t", num, x, y)}))\n')


def cpad(num, x, y, prims, ax=1.0, ay=1.0):
    """Custom F.Cu pad (no mask): anchor rect + line primitives (relative coordinates, width)."""
    pr = " ".join(f"(gr_line (start {a:.3f} {b:.3f}) (end {c:.3f} {d:.3f}) (width {w}))" for a, b, c, d, w in prims)
    return (f'  (pad "{num}" smd custom (at {x:.3f} {y:.3f}) (size {ax} {ay}) (layers "F.Cu")\n'
            f'    (options (clearance outline) (anchor rect))\n    (primitives {pr})\n'
            f'    (tstamp {u("c", num, x, y)}))\n')


def keepout(pts, layer="F.Cu"):
    p = " ".join(f"(xy {x:.3f} {y:.3f})" for x, y in pts)
    return (f'  (zone (net 0) (net_name "") (layers "{layer}") (tstamp {u("z", pts)}) (hatch edge 0.5)\n'
            '    (connect_pads (clearance 0))\n    (min_thickness 0.25) (filled_areas_thickness no)\n'
            '    (keepout (tracks allowed) (vias allowed) (pads allowed) (copperpour not_allowed) (footprints allowed))\n'
            '    (fill (thermal_gap 0.5) (thermal_bridge_width 0.5))\n'
            f'    (polygon (pts {p})))\n')


def head(name, descr, tags, attr="smd"):
    return (f'(footprint "{name}" (version 20221018) (generator pcbnew)\n  (layer "F.Cu")\n'
            f'  (descr "{descr}")\n  (tags "{tags}")\n  (attr {attr})\n')


def coupler():
    name = "Coupler_50W_16mm"
    yc = W / 2 + GAP + W / 2                 # coupled line centre
    s = head(name, f"Microstrip coupler section, 2-layer 1.6 mm FR4: line {W} mm, gap {GAP} mm, {LC} mm long, "
             "printed end compensation. ~-37 dB @145 MHz, ~-27 dB @435 MHz. Net tie 1-2 and 3-4.",
             "directional coupler SWR net tie", "smd exclude_from_pos_files exclude_from_bom")
    s += '  (net_tie_pad_groups "1, 2" "3, 4")\n'
    s += text("reference", "REF**", LEN / 2, -3.6, "F.SilkS")
    s += text("value", name, LEN / 2, yc + 5.5, "F.Fab")
    # main line: pad 1 = left half, pad 2 = right half, joined in the middle by a short net-tie line
    mid = LEN / 2
    s += cpad(1, 0, 0, [(0, 0, mid - 0.8, 0, W)], 1.0, W)
    s += cpad(2, LEN, 0, [(0, 0, -(mid - 0.8), 0, W)], 1.0, W)
    s += line(mid - 1.0, 0, mid + 1.0, 0, "F.Cu", W)
    # coupled line: pad 3 = left lead + left half, pad 4 = right lead + right half
    py = yc + 3.2
    cm = X0 + LC / 2
    s += cpad(3, X0, py, [(0, 0, 0, yc - py, W), (0, yc - py, cm - 0.8 - X0, yc - py, W)], W, 1.0)
    s += cpad(4, X0 + LC, py, [(0, 0, 0, yc - py, W), (0, yc - py, -(X0 + LC - cm - 0.8), yc - py, W)], W, 1.0)
    s += line(cm - 1.0, yc, cm + 1.0, yc, "F.Cu", W)
    # compensation: via inside the coupled line, B.Cu pad reaching 1.0 mm under the main line
    vy = W / 2 + GAP + 0.45
    for num, vx in ((3, X0 + 0.6), (4, X0 + LC - 0.6)):
        s += tht(num, vx, vy, 0.6, 0.3, layers='"*.Cu"', clearance=0.5)
        y1, y2 = W / 2 - 1.0, vy + 0.3
        s += smd(num, vx, (y1 + y2) / 2, 2.0, y2 - y1, layers='"B.Cu"', clearance=0.5)
    # no F.Cu pour closer than POUR to the lines
    top, bot = -W / 2 - POUR, yc + W / 2 + POUR
    s += keepout([(-0.5, top), (LEN + 0.5, top), (LEN + 0.5, bot), (X0 + LC + W / 2 + POUR, bot),
                  (X0 + LC + W / 2 + POUR, py), (X0 - W / 2 - POUR, py), (X0 - W / 2 - POUR, bot), (-0.5, bot)])
    s += text("user", "<- TX", -0.5, -2.2, "F.SilkS", 0.8)
    s += text("user", "ANT ->", LEN + 0.5, -2.2, "F.SilkS", 0.8)
    s += rect(-0.5, top, LEN + 0.5, py + 0.6, "F.CrtYd", 0.05)
    s += rect(0, -W / 2, LEN, yc + W / 2, "F.Fab")
    return name, s + ")\n"


def captap():
    name = "CapTap_0p15pF"
    s = head(name, "Printed capacitive RF sample: 2.2x2.2 mm B.Cu pad under a 2.6 mm 50 ohm line (~0.15 pF)",
             "RF voltage sample", "smd exclude_from_pos_files exclude_from_bom")
    s += text("reference", "REF**", 2.5, 5.2, "F.SilkS", 0.8)
    s += text("value", name, 0, -3.0, "F.Fab", 0.8)
    s += smd(1, 0, 0, 2.2, 2.2, layers='"B.Cu"', clearance=0.5)
    s += smd(1, 0, 2.6, 0.4, 3.4, layers='"B.Cu"', clearance=0.5)
    s += tht(1, 0, 4.3, 0.8, 0.4, layers='"*.Cu"')
    s += rect(-1.6, -1.6, 1.6, 5.0, "F.CrtYd", 0.05)
    s += rect(-1.1, -1.1, 1.1, 1.1, "B.Fab")
    return name, s + ")\n"


def n_jack():
    name = "N_Jack_Panel_Edge"
    s = head(name, "Panel N jack (rear-mount, D-flat, nut) centre pin soldered on a 2.6 mm pad at the board edge. "
             "GND: strap holes for a copper strap / short braid to the jack body.", "N connector panel edge")
    s += text("reference", "REF**", 3.0, -7.4, "F.SilkS")
    s += text("value", name, 3.0, 7.8, "F.Fab")
    s += smd(1, 2.5, 0, 4.4, W)
    for y in (-5.0, 5.0):
        s += smd(2, 2.5, y, 4.4, 3.0, layers='"F.Cu" "F.Paste" "F.Mask"')
        s += tht(2, 4.0, y, 2.2, 1.3)
        s += tht(2, 1.6, y - 0.9, 0.6, 0.3, layers='"*.Cu"')
        s += tht(2, 1.6, y + 0.9, 0.6, 0.3, layers='"*.Cu"')
    s += line(0.3, -6.7, 0.3, 6.7, "F.Fab", 0.1)
    s += text("user", "edge", -1.0, 0, "F.Fab", 0.6)
    s += rect(-0.5, -6.8, 5.2, 6.8, "F.CrtYd", 0.05)
    return name, s + ")\n"


def supermini():
    name = "ESP32C3_SuperMini"
    s = head(name, "ESP32-C3 SuperMini, 2x8 THT pins 2.54 mm, rows 15.24 mm apart, USB-C to the top. "
             "Solder directly (low profile) or with a socket.", "ESP32-C3 SuperMini", "through_hole")
    s += text("reference", "REF**", 7.62, -5.0, "F.SilkS")
    s += text("value", name, 7.62, 21.0, "F.Fab")
    for i in range(8):
        s += tht(i + 1, 0, i * 2.54, 1.7, 1.0, shape="rect" if i == 0 else "circle")
        s += tht(16 - i, 15.24, i * 2.54, 1.7, 1.0)
    x1, x2, y1, y2 = -1.38, 16.62, -3.6, 18.9
    s += rect(x1, y1, x2, y2, "F.SilkS", 0.12)
    s += rect(4.0, y1, 11.24, y1 + 7.0, "F.Fab", 0.1)
    s += text("user", "USB", 7.62, -1.6, "F.SilkS", 0.8)
    s += rect(-1.2, -1.2, 1.2, 7 * 2.54 + 1.2, "F.CrtYd", 0.05)
    s += rect(15.24 - 1.2, -1.2, 15.24 + 1.2, 7 * 2.54 + 1.2, "F.CrtYd", 0.05)
    return name, s + ")\n"


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for fn in (coupler, captap, n_jack, supermini):
        name, body = fn()
        with open(os.path.join(OUT, name + ".kicad_mod"), "w") as fh:
            fh.write(body)
        print("wrote", name)
