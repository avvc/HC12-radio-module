#!/usr/bin/env python3
"""
gen_footprints.py - custom footprints for the IR touch frame  ->  kicad/lib/ir_touch.pretty

Vishay_SL_SideView_2.3x2.55
    VSMB2943SLX01 / VEMT2023SLX01 side-looking package (2.3 x 2.55 x 2.3 mm).
    Pads: Vishay "solder pad proposal acc. IPC 7351" (datasheet text: 4.2 overall,
    1.2 x 0.9 pads) -> pads 1.2 x 0.9 mm at x = +-1.5 mm.
    Lens (dome, dia 1.8) looks towards -Y; the footprint origin is the pad centre line,
    the lens tip is 1.45 mm in front of it.  Pad 1 = lead I = cathode (emitter)
    = collector (phototransistor).
    PAD1_SIDE selects on which side pad 1 sits (viewed from the top, lens up).
    !! Verify against the package drawing in the datasheet before ordering !!

RaspberryPi_Pico2_SMD
    40 castellated pins, 2.54 mm pitch, rows 17.78 mm apart.  Each pad is an oval
    3.5 x 1.7 mm centred on the through-hole (dia 1.0), reaching the castellation,
    so the module can be soldered flat (SMD) or with pin headers.
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "kicad", "lib", "ir_touch.pretty")
PAD1_SIDE = -1          # -1: pad 1 on the left (-X) when the lens points up (-Y); +1: right

LENS_TIP = -1.45        # lens tip Y relative to the pad centre line
BACK = 1.10             # package back face Y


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
                     "Pads per Vishay IPC-7351 proposal. VERIFY pad-1 side against the datasheet drawing.",
                  "IR side view Vishay SL")
    o.append(text("reference", "REF**", 0, 2.1, "F.SilkS"))
    o.append(text("value", n, 0, 3.1, "F.Fab"))
    o += rect(-1.15, LENS_TIP + 0.35, 1.15, BACK, "F.Fab", 0.1)
    # dome lens
    o.append(f'  (fp_arc (start -0.9 {LENS_TIP + 0.35}) (mid 0 {LENS_TIP}) (end 0.9 {LENS_TIP + 0.35}) '
             f'(stroke (width 0.1) (type solid)) (layer "F.Fab"))')
    # light direction arrow
    o.append(line(0, 0.4, 0, -0.9, "F.Fab", 0.1))
    o.append(line(0, -0.9, -0.3, -0.5, "F.Fab", 0.1))
    o.append(line(0, -0.9, 0.3, -0.5, "F.Fab", 0.1))
    o += rect(-2.35, LENS_TIP - 0.25, 2.35, BACK + 0.35, "F.CrtYd", 0.05)
    # silk: back edge + pad-1 marker
    o.append(line(-0.75, BACK + 0.2, 0.75, BACK + 0.2, "F.SilkS", 0.12))
    for num, sx in (("1", PAD1_SIDE), ("2", -PAD1_SIDE)):
        o.append(f'  (pad "{num}" smd rect (at {sx * 1.5} 0) (size 1.2 0.9) '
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
