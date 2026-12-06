#!/usr/bin/env python3
"""
gen_footprints.py - custom footprints for the IR touch frame  ->  kicad/lib/ir_touch.pretty

Vishay_SL_SideView_2.3x2.55
    VSMB2943SLX01 / VEMT2023SLX01 side-looking package (2.3 x 2.55 x 2.3 mm).
    Checked against the package drawings (VSMB2943SLX01 rev 1.2 p.5, VEMT2023SLX01 rev 1.0 p.4,
    drawing 6.544-5410.0x-4):
      - solder pad proposal acc. IPC 7351: two pads 0.9 (X) x 1.2 (Y) mm, 4.2 mm overall
        -> pad centres at x = +-1.65 mm;
      - pads sit at the lens end of the body: pad centre 0.5 mm behind the front face,
        body 1.6 mm deep, dome 0.85 mm -> lens tip 1.35 mm in front of the pad centre line;
      - front view (looking into the lens, PCB below): cathode / collector on the LEFT foot,
        anode / emitter on the RIGHT.  Seen from the top with the lens pointing up (-Y)
        that puts pad 1 (cathode / collector) on the RIGHT (+X)  ->  PAD1_SIDE = +1.

RaspberryPi_Pico2_SMD
    40 castellated pins, 2.54 mm pitch, rows 17.78 mm apart.  Each pad is an oval
    3.5 x 1.7 mm centred on the through-hole (dia 1.0), reaching the castellation,
    so the module can be soldered flat (SMD) or with pin headers.
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "kicad", "lib", "ir_touch.pretty")
PAD1_SIDE = +1          # pad 1 (cathode / collector) on the right (+X) when the lens points up (-Y)

LENS_TIP = -1.35        # lens tip Y relative to the pad centre line
FRONT = -0.5            # front face of the body (dome base)
BACK = 1.10             # package back face Y (body 1.6 mm deep)


def fp_header(name, descr, tags, smd=True):
    attr = "smd" if smd else "through_hole"
    return [f'(footprint "{name}" (version 20221018) (generator gen_footprints)',
            '  (layer "F.Cu")',
            f'  (descr "{descr}")',
            f'  (tags "{tags}")',
            f'  (attr {attr})']


def text(kind, val, x, y, layer, hide=False):
    h = " hide" if hide else ""
    return (f'  (fp_text {kind} "{val}" (at {x} {y}) (layer "{layer}"){h}\n'
            f'    (effects (font (size 0.8 0.8) (thickness 0.12))))')


def line(x1, y1, x2, y2, layer, w):
    return f'  (fp_line (start {x1} {y1}) (end {x2} {y2}) (stroke (width {w}) (type solid)) (layer "{layer}"))'


def rect(x1, y1, x2, y2, layer, w):
    return [line(x1, y1, x2, y1, layer, w), line(x2, y1, x2, y2, layer, w),
            line(x2, y2, x1, y2, layer, w), line(x1, y2, x1, y1, layer, w)]


def vishay_sl():
    n = "Vishay_SL_SideView_2.3x2.55"
    o = fp_header(n, "Vishay side-looking SMD IR emitter/detector (VSMB2943SLX01, VEMT2023SLX01), "
                     "2.3x2.55x2.3 mm, lens towards -Y. Pad 1 = cathode / collector (lead I). "
                     "Pads per Vishay IPC-7351 proposal, checked against the package drawing.",
                  "IR side view Vishay SL")
    o.append(text("reference", "REF**", 0, 2.1, "F.SilkS"))
    o.append(text("value", n, 0, 3.1, "F.Fab"))
    o += rect(-1.15, FRONT, 1.15, BACK, "F.Fab", 0.1)
    # dome lens
    o.append(f'  (fp_arc (start -0.9 {FRONT}) (mid 0 {LENS_TIP}) (end 0.9 {FRONT}) '
             f'(stroke (width 0.1) (type solid)) (layer "F.Fab"))')
    # light direction arrow
    o.append(line(0, 0.4, 0, -0.9, "F.Fab", 0.1))
    o.append(line(0, -0.9, -0.3, -0.5, "F.Fab", 0.1))
    o.append(line(0, -0.9, 0.3, -0.5, "F.Fab", 0.1))
    o += rect(-2.35, LENS_TIP - 0.25, 2.35, BACK + 0.35, "F.CrtYd", 0.05)
    o.append(text("user", "K/C", PAD1_SIDE * 1.65, 1.2, "F.Fab"))
    # silk: back edge + pad-1 marker
    o.append(line(-0.75, BACK + 0.2, 0.75, BACK + 0.2, "F.SilkS", 0.12))
    for num, sx in (("1", PAD1_SIDE), ("2", -PAD1_SIDE)):
        o.append(f'  (pad "{num}" smd rect (at {sx * 1.65} 0) (size 0.9 1.2) '
                 f'(layers "F.Cu" "F.Paste" "F.Mask"))')
    o.append(")")
    return n, o


def pico2():
    n = "RaspberryPi_Pico2_SMD"
    o = fp_header(n, "Raspberry Pi Pico 2 module, 21x51 mm, castellated or pin-header mount, USB towards -Y",
                  "Raspberry Pi Pico RP2350", smd=False)
    o.append(text("reference", "REF**", 0, -27.2, "F.SilkS"))
    o.append(text("value", n, 0, 27.2, "F.Fab"))
    o += rect(-10.5, -25.5, 10.5, 25.5, "F.Fab", 0.1)
    o += rect(-4.0, -26.8, 4.0, -21.5, "F.Fab", 0.1)          # micro-USB
    o += rect(-11.8, -27.1, 11.8, 25.8, "F.CrtYd", 0.05)
    o += rect(-10.62, -25.62, 10.62, 25.62, "F.SilkS", 0.12)
    o.append(line(-10.62, -23.0, -12.0, -23.0, "F.SilkS", 0.12))  # pin-1 tick
    for i in range(20):
        y = round(-24.13 + i * 2.54, 3)
        for num, side in ((i + 1, -1), (40 - i, 1)):
            cx = side * 8.89            # hole on the 17.78 mm grid, pad reaches the castellation
            shape = "rect" if num == 1 else "oval"
            o.append(f'  (pad "{num}" thru_hole {shape} (at {cx} {y}) (size 3.5 1.7) '
                     f'(drill 1.0) (layers "*.Cu" "*.Mask"))')
    o.append(")")
    return n, o


def main():
    os.makedirs(OUT, exist_ok=True)
    for f in (vishay_sl, pico2):
        n, lines = f()
        open(os.path.join(OUT, n + ".kicad_mod"), "w").write("\n".join(lines) + "\n")
        print("wrote", n)


if __name__ == "__main__":
    main()
