#!/usr/bin/env python3
"""Hammond 1590BB drilling drawing for the PWR/SWR meter -> docs/enclosure-1590BB.svg (+ .pdf, .png).

Box numbers are nominal catalogue values (outer 119.5 x 94 x 34 mm incl. lid, ~3 mm walls with draft):
measure the real box before drilling. All hole positions are given from the outer box edges.
"""
import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
DOCS = os.path.join(HERE, "..", "pwr-swr-meter", "docs")

BL, BW, BH = 119.5, 94.0, 34.0          # outer box
WALL = 3.0                              # nominal wall
PW, PH = 96.0, 69.0                     # PCB
# PCB placement inside the box: centred lengthwise, DC/USB edge 1.5 mm from the front wall
PX = (BL - PW) / 2
PY = BW - WALL - 1.5 - PH               # top view: y = 0 is the back wall
STANDOFF = 10.0                         # M3 standoff height above the inner floor
FLOOR = 3.0
PCB_T = 1.6
# connector axis heights above the outer bottom face
Z_N = FLOOR + STANDOFF + PCB_T + 0.3    # centre pin of the panel N jack lies flat on the top pad
Z_DC = FLOOR + STANDOFF + PCB_T + 6.5   # PJ-063AH axis ~6.5 mm above the PCB
Z_USB = FLOOR + STANDOFF + PCB_T + 1.6  # USB4125 top-mount, axis ~1.6 mm above the PCB

HOLES = [(9.5, 4.0), (86.5, 4.0), (4.5, 39.0), (86.0, 63.0)]     # PCB coordinates (from build_meter.py)

S = 4.0          # px per mm
svg = []


def T(x, y, s, size=11, anchor="start", w="normal"):
    svg.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" text-anchor="{anchor}" font-weight="{w}" '
               f'font-family="DejaVu Sans, Arial">{s}</text>')


def R(x, y, w, h, st="#000", fill="none", sw=1.2, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    svg.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" stroke="{st}" fill="{fill}" stroke-width="{sw}"{d}/>')


def C(x, y, r, st="#c00", fill="none", sw=1.5):
    svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" stroke="{st}" fill="{fill}" stroke-width="{sw}"/>')


def view(ox, oy, title):
    T(ox, oy - 12, title, 14, w="bold")
    return lambda x, y: (ox + x * S, oy + y * S)


# ---- 1. top view (lid off): PCB position and standoffs
v = view(40, 60, "1. Top view, lid off - PCB on 4 x M3 standoffs (%.0f mm)" % STANDOFF)
x0, y0 = v(0, 0)
R(x0, y0, BL * S, BW * S, sw=2)
R(*v(WALL, WALL), (BL - 2 * WALL) * S, (BW - 2 * WALL) * S, st="#888", dash="4 3")
R(*v(PX, PY), PW * S, PH * S, st="#060", fill="#e8f5e8")
T(*v(PX + 30, PY + 35), "PCB 96 x 69", 13)
for hx, hy in HOLES:
    cx, cy = v(PX + hx, PY + hy)
    C(cx, cy, 1.6 * S)
    T(cx + 8, cy + 4, f"{PX + hx:.1f} / {PY + hy:.1f}", 10)
T(*v(-1, PY + 12 + 1), "TX", 12, "end", "bold")
T(*v(BL + 1, PY + 12 + 1), "ANT", 12, "start", "bold")
T(*v(0, BW + 7), "Standoff holes (red), Ø3.2 through the floor, x / y measured from the left and back outer edges.", 11)
T(*v(0, BW + 11), "The DC/USB edge of the PCB sits 1.5 mm from the inner front wall so the jacks reach the wall.", 11)

# ---- 2. end walls: N jacks
for i, (name, side) in enumerate((("left end wall (TX)", "TX"), ("right end wall (ANT)", "ANT"))):
    v = view(40 + i * 300, 560, f"2{'ab'[i]}. {name}")
    R(*v(0, 0), BW * S * 0.5, BH * S * 0.5 * 2 / 2, sw=2)
    # simple scaled sketch: width BW, height BH at half scale
    k = 0.5
    ny = PY + 12
    # seen from outside: on the TX wall the back edge is on the right, on the ANT wall on the left
    cx, cy = 40 + i * 300 + (BW - ny if i == 0 else ny) * S * k, 560 + (BH - Z_N) * S * k
    C(cx, cy, 8.0 * S * k)
    T(40 + i * 300, 560 + BH * S * k + 16, f"N jack: Ø16 hole, centre {ny:.1f} mm from", 10)
    T(40 + i * 300, 560 + BH * S * k + 30, f"the back edge, {Z_N:.1f} mm above the bottom", 10)
    T(40 + i * 300, 560 + BH * S * k + 44, "(back = away from DC/USB); 4 x Ø3.2 flange", 10)

# ---- 3. front wall: DC jack + USB-C
v = view(640, 560, "3. Front long wall (seen from outside)")
k = 0.5
R(640, 560, BL * S * k, BH * S * k, sw=2)
dcx = PX + 12.0
usx = PX + 29.0
C(640 + dcx * S * k, 560 + (BH - Z_DC) * S * k, 5.5 * S * k)
R(640 + (usx - 5) * S * k, 560 + (BH - Z_USB - 2.0) * S * k, 10 * S * k, 4 * S * k, st="#c00", sw=1.5)
T(640, 560 + BH * S * k + 16, f"DC jack: Ø11, {dcx:.1f} mm from left, {Z_DC:.1f} mm up", 10)
T(640, 560 + BH * S * k + 30, f"USB-C: 10 x 4 slot (12 x 7 for thick plugs),", 10)
T(640, 560 + BH * S * k + 44, f"   centre {usx:.1f} mm from left, {Z_USB:.1f} mm up", 10)
T(640, 560 + BH * S * k + 58, "FAULT cable: Ø4 hole / grommet near J301", 10)

# ---- 4. lid: version A and B
v = view(40, 820, "4a. Lid, version A (CYD 2.8\")")
R(*v(0, 0), BL * S * 0.5, BW * S * 0.5, sw=2)
k = 0.5
lx, ly = 40, 820
R(lx + (BL / 2 - 31) * S * k, ly + (BW / 2 - 25) * S * k, 62 * S * k, 47 * S * k, st="#c00", sw=1.5)
C(lx + (BL - 14) * S * k, ly + 15 * S * k, 2.5 * S * k)
C(lx + (BL - 14) * S * k, ly + 27 * S * k, 2.5 * S * k)
C(lx + (BL - 14) * S * k, ly + (BW - 18) * S * k, 6.2 * S * k)
T(lx, ly + BW * S * k + 16, "Window ~62 x 47 (2.8\" CYD; measure your module), 4 x M3 from the CYD holes", 10)
T(lx, ly + BW * S * k + 30, "Ø5 LEDs red/green, Ø12.4 buzzer (12 mm, sound hole Ø3 if mounted inside)", 10)

v = view(500, 820, "4b. Lid, version B (ST7735 1.8\" + 3 buttons)")
lx, ly = 500, 820
R(lx, ly, BL * S * k, BW * S * k, sw=2)
R(lx + (BL / 2 - 25) * S * k, ly + 18 * S * k, 37 * S * k, 30 * S * k, st="#c00", sw=1.5)
for j in range(3):
    C(lx + (BL / 2 - 20 + j * 16) * S * k, ly + 70 * S * k, 3.6 * S * k)
C(lx + (BL - 14) * S * k, ly + 15 * S * k, 2.5 * S * k)
C(lx + (BL - 14) * S * k, ly + 27 * S * k, 2.5 * S * k)
C(lx + (BL - 14) * S * k, ly + (BW - 18) * S * k, 6.2 * S * k)
T(lx, ly + BW * S * k + 16, "Window ~37 x 30 (1.8\" ST7735), 3 x Ø7.2 for 12 mm tactile buttons + caps (UP DOWN OK)", 10)
T(lx, ly + BW * S * k + 30, "Ø5 LEDs, Ø12.4 buzzer - same as version A. Wire everything to the FRONT PANEL header J403", 10)

T(40, 1075, "All box dimensions are nominal (Hammond catalogue, walls have draft): check against your box and your", 11, w="bold")
T(40, 1090, "N jacks / DC jack before drilling. Heights assume 10 mm standoffs (a 25 mm N flange needs the axis >= 13 mm up) and a 3 mm floor.", 11, w="bold")

out = os.path.join(DOCS, "enclosure-1590BB.svg")
os.makedirs(DOCS, exist_ok=True)
with open(out, "w") as f:
    f.write('<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="1110" viewBox="0 0 1000 1110">'
            '<rect width="1000" height="1110" fill="#fff"/>' + "\n".join(svg) + "</svg>")
js = f"""
const {{ chromium }} = require('playwright');
(async () => {{
  const b = await chromium.launch(); const p = await b.newPage({{viewport: {{width: 1000, height: 1110}}}});
  await p.goto('file://{out}');
  await p.screenshot({{path: '{out[:-4]}.png'}});
  await p.pdf({{path: '{out[:-4]}.pdf', width: '1000px', height: '1115px', printBackground: true}});
  await b.close();
}})();"""
subprocess.run(["node", "-e", js], check=True)
print("wrote", out)
