#!/usr/bin/env python3
"""Create pwr-swr-meter.kicad_pcb from the schematic netlist and place all parts.

Usage:
    kicad-cli sch export netlist --format kicadxml -o out/net.xml pwr-swr-meter.kicad_sch
    /usr/bin/python3 hardware/tools/build_meter.py

Board 96 x 69 mm with 5 x 5 mm corner notches (fits a Hammond 1590BB), 2 layers 1.6 mm,
all parts on the top side. RF line along y = 12 between the two N jacks.
"""
import json
import math
import os
import sys
import xml.etree.ElementTree as ET

import pcbnew


HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.normpath(os.path.join(HERE, "..", "pwr-swr-meter"))
PCB = os.path.join(PRJ, "pwr-swr-meter.kicad_pcb")
NETXML = os.path.join(PRJ, "out", "net.xml")
SYSLIB = "/usr/share/kicad/footprints"
W, H = 96.0, 69.0
NOTCH = 5.0   # corner notches for the lid-screw bosses of the Hammond 1590BB
OX, OY = 50.0, 50.0  # board origin offset inside the KiCad page

POWER_NETS = {"GND", "+3V3", "+3.3VA", "+5V", "+5VA", "VIN_P"}


def mm(v):
    return pcbnew.FromMM(v)


def pt(x, y):
    return pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))


# ------------------------------------------------------------------ netlist
def read_netlist():
    root = ET.parse(NETXML).getroot()
    comps = {}
    for c in root.iter("comp"):
        sp = c.find("sheetpath")
        comps[c.get("ref")] = {
            "value": c.findtext("value"),
            "footprint": c.findtext("footprint"),
            "path": sp.get("tstamps") + c.findtext("tstamps"),
            "sheet": sp.get("names"),
            "dnp": any(p.get("name") == "dnp" for p in c.iter("property")),
        }
    nets = {}
    for n in root.iter("net"):
        nets[n.get("name")] = [(x.get("ref"), x.get("pin")) for x in n.iter("node")]
    return comps, nets


# ------------------------------------------------------------------ fixed placement (x, y, rotation)
Y_RF = 12.0
DY = 3.0      # everything below the RF line moved down with it
FIXED = {
    # RF line along y = 12: N 'TX' left edge, tap, FWD coupler, REF coupler, N 'ANT' right edge
    "J101": (0.0, Y_RF, 0),
    "CT101": (12.0, Y_RF, 0),
    "DC101": (20.0, Y_RF, 0),
    "DC102": (52.0, Y_RF, 0),
    "J102": (96.0, Y_RF, 180),
    # coupler ports (y = Y_RF + 7): terminations and the first attenuator resistors right at the port
    "R101": (39.0, Y_RF + 10.0, 270),  # 51R FWD line termination
    "R102": (55.0, Y_RF + 10.0, 270),  # 51R REF line termination
    "R201": (21.0, Y_RF + 10.0, 270),  # FWD pad: 150R shunt
    "R202": (25.0, Y_RF + 10.0, 270),  # FWD pad: 37R4 series
    "R206": (73.0, Y_RF + 10.0, 270),  # REF pad: 150R shunt
    "R207": (69.0, Y_RF + 10.0, 270),  # REF pad: 37R4 series
    # detectors under their coupler ports, buffers between them
    "U201": (31.5, 27.0, 0),
    "U202": (63.5, 27.0, 0),
    "U203": (47.5, 27.0, 0),          # MCP6002
    # alarm / control row
    "RV301": (24.0, 41.0, 0),         # SWR alarm trimmer
    "U301": (38.0, 41.0, 90),         # LM339
    "U401": (50.0, 41.0, 0),          # ADS1115
    "U402": (60.0, 41.0, 0),          # TCA9554
    # power, bottom-left; DC jack and USB-C mouths at the bottom edge (that side goes against the box wall)
    "J1": (12.0, 58.0, 0),            # DC jack
    "J2": (29.0, 65.6, 0),            # USB-C
    "U1": (8.0, 50.0, 0),             # LMR16006
    "L1": (14.5, 50.0, 0),
    "U2": (24.0, 52.0, 0),            # AP2112K
    # MCU on the right, its USB-C towards the right wall (programming)
    "A401": (93.1, 33.0, 270),
    # headers for the lid (display, panel, CYD), FAULT out
    "J404": (42.0, 66.8, 90),         # CYD 1x4
    "J401": (55.0, 66.8, 90),         # ST7735 1x8
    "J403": (47.0, 59.5, 90),         # front panel 2x5
    "J402": (62.0, 59.5, 90),         # expansion 1x4
    "J301": (39.0, 53.0, 0),          # FAULT out JST-PH
    "H1": (9.5, 4.0, 0), "H2": (86.5, 4.0, 0), "H3": (4.5, 39.0, 0), "H4": (86.0, 63.0, 0),
}

REGIONS = {"ANY": (0.5, 15.5, 95.5, 68.5)}
# per block (index in blocks.json): where its parts may go
BLOCK_REGIONS = [
    (0.5, 45.0, 40.0, 68.5),     # power inputs
    (0.5, 45.0, 40.0, 68.5),     # buck + LDO
    (17.0, 33.0, 50.0, 49.0),    # filtered rails
    None,                        # holes (fixed)
    (19.0, 16.0, 77.0, 26.0),    # RF line: coupler terminations
    (5.0, 15.5, 19.5, 35.0),     # band detector
    (19.0, 20.0, 42.0, 35.0),    # FWD detector
    (53.0, 20.0, 74.0, 35.0),    # REF detector
    (40.0, 20.0, 56.0, 36.0),    # buffers
    (17.0, 34.0, 68.0, 53.0),    # LM339 block
    (17.0, 43.0, 75.0, 63.0),    # alarm outputs
    (44.0, 35.0, 96.0, 59.0),    # ADS1115 + TCA9554
    (66.0, 20.0, 96.0, 68.5),    # version B (MCU)
    (36.0, 53.0, 80.0, 68.5),    # panel / CYD
]


def load_fp(fpid):
    lib, name = fpid.split(":")
    path = os.path.join(PRJ, "lib", lib + ".pretty") if lib == "pwrswr" else os.path.join(SYSLIB, lib + ".pretty")
    fp = pcbnew.FootprintLoad(path, name)
    if fp is None:
        raise SystemExit(f"footprint not found: {fpid}")
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp


def bbox(fp, margin=0.15):
    fp.BuildCourtyardsCache() if hasattr(fp, "BuildCourtyardsCache") else None
    cy = fp.GetCourtyard(pcbnew.F_CrtYd) if hasattr(fp, "GetCourtyard") else None
    if cy is not None and cy.OutlineCount() > 0:
        b = cy.BBox()
    else:
        b = fp.GetBoundingBox(False, False)
    x0 = pcbnew.ToMM(b.GetLeft()) - OX - margin
    y0 = pcbnew.ToMM(b.GetTop()) - OY - margin
    x1 = pcbnew.ToMM(b.GetRight()) - OX + margin
    y1 = pcbnew.ToMM(b.GetBottom()) - OY + margin
    return (x0, y0, x1, y1)


def overlaps(a, b):
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


def main():
    comps, nets = read_netlist()
    blocks = json.load(open(os.path.join(PRJ, "blocks.json")))
    block_of = {}
    for i, b in enumerate(blocks):
        for r in b["parts"]:
            block_of[r] = i

    board = pcbnew.NewBoard(PCB)
    board.SetCopperLayerCount(2)
    ds = board.GetDesignSettings()
    ds.SetBoardThickness(mm(1.6))

    # nets
    netinfo = {}
    for name in nets:
        ni = pcbnew.NETINFO_ITEM(board, name)
        board.Add(ni)
        netinfo[name] = ni
    pad_net = {}
    for name, nodes in nets.items():
        for ref, pin in nodes:
            pad_net[(ref, pin)] = name

    # footprints
    fps = {}
    for ref, c in sorted(comps.items()):
        fp = load_fp(c["footprint"])
        fp.SetReference(ref)
        fp.SetValue(c["value"])
        fp.SetPath(pcbnew.KIID_PATH(c["path"]))
        if c["dnp"]:
            fp.SetAttributes(fp.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
        for p in fp.Pads():
            n = pad_net.get((ref, p.GetNumber()))
            if n:
                p.SetNet(netinfo[n])
        board.Add(fp)
        fps[ref] = fp

    def region_for(ref):
        bi = block_of.get(ref)
        r = BLOCK_REGIONS[bi] if bi is not None and bi < len(BLOCK_REGIONS) else None
        return r or REGIONS["ANY"]

    placed = []  # (ref, bbox)

    def place(ref, x, y, rot):
        fp = fps[ref]
        fp.SetOrientationDegrees(rot)
        fp.SetPosition(pt(x, y))
        placed.append((ref, bbox(fp)))

    for ref, (x, y, r) in FIXED.items():
        place(ref, x, y, r)
    # the ESP32-C3 SuperMini sits on 2.54 mm headers (2.5 mm spacer): small SMD parts may go underneath,
    # only its two pin rows are blocked
    placed[:] = [(r, b) for r, b in placed if r != "A401"]
    for p in fps["A401"].Pads():
        v = p.GetPosition()
        x, y = pcbnew.ToMM(v.x) - OX, pcbnew.ToMM(v.y) - OY
        placed.append(("A401", (x - 1.4, y - 1.4, x + 1.4, y + 1.4)))

    # keep-outs: RF lines between modules/filters and SMA ground pads
    keepouts = [(0.0, Y_RF - 3.0, W, Y_RF + 3.0),                       # main line + pour gap
                (0.0, 0.0, NOTCH + 0.3, NOTCH + 0.3), (W - NOTCH - 0.3, 0.0, W, NOTCH + 0.3),
                (0.0, H - NOTCH - 0.3, NOTCH + 0.3, H), (W - NOTCH - 0.3, H - NOTCH - 0.3, W, H)]

    def free(b, region):
        if b[0] < region[0] or b[1] < region[1] or b[2] > region[2] or b[3] > region[3]:
            return False
        if b[0] < 0.3 or b[1] < 0.3 or b[2] > W - 0.3 or b[3] > H - 0.3:
            return False
        for k in keepouts:
            if overlaps(b, k):
                return False
        return not any(overlaps(b, pb) for _, pb in placed)

    def pad_xy(ref, net):
        for p in fps[ref].Pads():
            if p.GetNetname() == net:
                v = p.GetPosition()
                return pcbnew.ToMM(v.x) - OX, pcbnew.ToMM(v.y) - OY
        return None

    def anchor(ref):
        """Target point: pads of already-placed parts on the same signal nets; else block IC."""
        pts = []
        for p in fps[ref].Pads():
            n = p.GetNetname()
            if not n or n in POWER_NETS:
                continue
            for r2, _ in nets.get(n, []):
                if r2 != ref and r2 in {x for x, _ in placed}:
                    xy = pad_xy(r2, n)
                    if xy:
                        pts.append(xy)
        if pts:
            return sum(x for x, _ in pts) / len(pts), sum(y for _, y in pts) / len(pts)
        # decoupling caps etc: nearest IC in the same block sharing a power net
        bi = block_of.get(ref)
        mynets = {p.GetNetname() for p in fps[ref].Pads()} - {"GND", ""}
        if bi is not None:
            for r2 in blocks[bi]["parts"]:
                if r2[0] in "UQJ" and r2 in {x for x, _ in placed}:
                    if mynets & {p.GetNetname() for p in fps[r2].Pads()}:
                        xy = pad_xy(r2, next(iter(mynets & {p.GetNetname() for p in fps[r2].Pads()})))
                        if xy:
                            return xy
        reg = region_for(ref)
        return (reg[0] + reg[2]) / 2, (reg[1] + reg[3]) / 2

    # order: non-passive first, then passives by how connected they are to placed parts
    rest = [r for r in fps if r not in FIXED]
    rest.sort(key=lambda r: (r[0] in "RCLDF" and not r.startswith("FL"), r[0] == "T", r))
    pending = list(rest)
    while pending:
        placed_refs = {x for x, _ in placed}

        def score(r):
            s = 0
            for p in fps[r].Pads():
                n = p.GetNetname()
                if n and n not in POWER_NETS and any(r2 in placed_refs for r2, _ in nets.get(n, [])):
                    s += 1
            return s
        prio = {"/RF/": 0, "/Detectors/": 1, "/Alarm/": 2, "/Control/": 3, "/Power/": 4}
        pending.sort(key=lambda r: (-(r[0] not in "RCLDFT" or r.startswith("FL")),
                                    prio.get(comps[r]["sheet"], 5), -score(r)))
        ref = pending.pop(0)
        ax, ay = anchor(ref)
        reg = region_for(ref)
        fp = fps[ref]
        best = None
        for radius in [i * 0.5 for i in range(0, 80)]:
            steps = max(1, int(2 * math.pi * radius / 0.5))
            for k in range(steps):
                a = 2 * math.pi * k / steps
                x = round((ax + radius * math.cos(a)) * 4) / 4
                y = round((ay + radius * math.sin(a)) * 4) / 4
                for rot in (0, 90, 180, 270):
                    fp.SetOrientationDegrees(rot)
                    fp.SetPosition(pt(x, y))
                    b = bbox(fp)
                    if free(b, reg):
                        best = (x, y, rot)
                        break
                if best:
                    break
            if best:
                break
        if not best:  # fall back to anywhere on the board, nearest to the anchor
            for radius in [i * 0.5 for i in range(0, 200)]:
                steps = max(1, int(2 * math.pi * radius / 0.5))
                for k in range(steps):
                    a = 2 * math.pi * k / steps
                    x = round((ax + radius * math.cos(a)) * 4) / 4
                    y = round((ay + radius * math.sin(a)) * 4) / 4
                    fp.SetOrientationDegrees(0)
                    fp.SetPosition(pt(x, y))
                    if free(bbox(fp), REGIONS["ANY"]):
                        best = (x, y, 0)
                        break
                if best:
                    break
            print(f"note: {ref} placed outside its region at {best}")
        if not best:
            print(f"NO ROOM for {ref}"); continue
        place(ref, *best)

    # board outline
    def seg(x0, y0, x1, y1):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(pt(x0, y0))
        s.SetEnd(pt(x1, y1))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(mm(0.1))
        board.Add(s)
    n = NOTCH
    poly = [(n, 0), (W - n, 0), (W - n, n), (W, n), (W, H - n), (W - n, H - n), (W - n, H),
            (n, H), (n, H - n), (0, H - n), (0, n), (n, n)]
    for i in range(len(poly)):
        seg(*poly[i], *poly[(i + 1) % len(poly)])

    board.Save(PCB)
    print(f"placed {len(placed)} footprints -> {PCB}")


if __name__ == "__main__":
    main()
