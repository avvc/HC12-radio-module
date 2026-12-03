#!/usr/bin/env python3
"""Create sa818-radio-board.kicad_pcb from the schematic netlist and place all parts.

Usage (KiCad 7+ python with pcbnew):
    kicad-cli sch export netlist --format kicadxml -o out/net.xml sa818-radio-board.kicad_sch
    /usr/bin/python3 hardware/tools/build_pcb.py

Key parts get fixed coordinates (RF chains, modules, connectors, ICs).
Passives are then placed automatically next to the part they connect to,
inside the region of their functional block, without overlaps.
Board: 100 x 100 mm, 4 layers (JLC04161H-7628), everything on the top side.
"""
import json
import math
import os
import sys
import xml.etree.ElementTree as ET

import pcbnew

import boardcfg as cfg

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = cfg.PRJ
PCB = cfg.PCB
NETXML = os.path.join(PRJ, "out", "net.xml")
SYSLIB = "/usr/share/kicad/footprints"
W, H = cfg.W, cfg.H
OX, OY = 50.0, 50.0  # board origin offset inside the KiCad page

POWER_NETS = {"GND", "+3V3", "+3.3VA", "VSYS", "VSW", "VRF_V", "VRF_U", "VAMP", "+BATT", "VIN", "VBUS"}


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
FIXED = {
    # --- VHF RF chain (x = 25) and module
    "J101": (25.0, 2.1, 180),            # SMA VHF on the top edge
    "DC101": (25.0, 22.5, 90),           # coupler: OUT at top, IN at bottom
    "FL102": (25.0, 27.0, 90),
    "FL101": (25.0, 31.3, 90),
    "U101": (13.0, 48.85, 90),           # SA818-V, ANT pad at (22.3, 35.5)
    # --- UHF RF chain (x = 88) and module
    "J201": (88.0, 2.1, 180),
    "DC201": (88.0, 22.5, 90),
    "FL202": (88.0, 27.0, 90),
    "FL201": (88.0, 31.3, 90),
    "U201": (76.0, 48.85, 90),
    # --- SA818 supply ferrites at the top of the power area, below each radio
    "FB3": (21.0, 70.5, 0),
    "FB4": (62.0, 68.8, 0),
    # --- detectors next to the couplers
    "U301": (15.0, 12.5, 0),             # VHF FWD
    "C104": (6.6, 24.5, 0),              # VHF 470uF bulk at the SA818 VBAT pin
    "C204": (68.5, 24.5, 0),             # UHF 470uF bulk
    "U302": (37.0, 14.0, 0),             # VHF REF
    "U303": (78.0, 12.5, 0),             # UHF FWD
    "U304": (95.0, 15.0, 90),            # UHF REF
    # --- host connector + control
    "J401": (45.0, 7.0, 90),             # 2x5 header, horizontal
    "U401": (41.0, 40.0, 0),             # SC16IS752
    "Y401": (41.0, 50.0, 0),
    "U402": (54.0, 34.0, 0),             # TCA9554 #1
    "U403": (54.0, 46.0, 0),             # TCA9554 #2
    "U404": (40.0, 60.0, 0),             # 74LVC1G123
    "U405": (47.0, 60.0, 0),             # 74LVC1G00
    "U406": (53.0, 60.0, 0),             # 74LVC1G19
    "U407": (33.0, 26.0, 0),             # ADS1115 #1
    "U408": (58.0, 24.0, 0),             # ADS1115 #2
    # --- power
    "J1": (12.5, 96.2, 0),               # USB-C bottom edge
    "J2": (27.0, 87.6, 0),               # DC jack bottom edge
    "U1": (16.0, 79.0, 0),               # BQ25895
    "L1": (24.0, 75.0, 0),
    "J3": (37.5, 95.0, 0),               # battery JST-XH
    "U2": (44.0, 86.0, 0),               # DW01A
    "Q2": (48.5, 86.5, 0),               # FS8205A
    "SW1": (3.0, 74.5, 90),              # power slide switch on the left edge
    "U3": (40.0, 74.0, 180),             # TPS63001 (L pins face the inductor)
    "L2": (45.0, 74.0, 90),
    # --- audio / UI
    "U501": (60.0, 73.0, 0),             # 74LVC2G66
    "U502": (68.0, 73.0, 0),             # PAM8302
    "U503": (80.0, 73.0, 0),             # TDA1308
    "J502": (90.3, 85.5, 270),           # TRRS jack, right edge
    "J501": (56.5, 94.0, 0),           # speaker JST-PH (horizontal)
    "J503": (76.0, 94.0, 0),           # mic JST-PH
    "J601": (47.0, 94.0, 0),           # PTT JST-PH
    "SW601": (62.0, 81.5, 0),            # encoder
    # --- LEDs top centre
    "D601": (47.0, 15.0, 0), "D602": (51.0, 15.0, 0),
    "D603": (55.0, 15.0, 0), "D604": (59.0, 15.0, 0),
    # --- mounting holes
    "H601": (3.5, 3.5, 0), "H602": (96.5, 3.5, 0), "H603": (3.5, 96.5, 0), "H604": (96.5, 96.5, 0),
}

# region (x0, y0, x1, y1) by sheet / block for automatic placement
REGIONS = {
    "/Power/": (0.5, 66.0, 55.0, 99.5),
    "/Radio VHF/": (0.5, 0.5, 34.0, 68.0),
    "/Radio UHF/": (62.5, 0.5, 99.5, 68.0),
    "/SWR meter/V": (0.5, 0.5, 42.0, 30.0),
    "/SWR meter/U": (60.0, 0.5, 99.5, 30.0),
    "/Control/": (28.0, 18.0, 64.0, 67.0),
    "/Audio/": (55.0, 66.0, 99.5, 99.5),
    "/UI and mechanics/": (42.0, 10.0, 62.0, 30.0),
    "/UI and mechanics/B": (44.0, 66.0, 99.5, 99.5),
    "ANY": (0.5, 0.5, 99.5, 99.5),
}


if cfg.FIXED is not None:
    FIXED = cfg.FIXED
    REGIONS = cfg.REGIONS


def load_fp(fpid):
    lib, name = fpid.split(":")
    path = os.path.join(PRJ, "lib", lib + ".pretty") if lib == "sa818_radio" else os.path.join(SYSLIB, lib + ".pretty")
    fp = pcbnew.FootprintLoad(path, name)
    if fp is None:
        raise SystemExit(f"footprint not found: {fpid}")
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp


def bbox(fp, margin=0.25):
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
    board.SetCopperLayerCount(4)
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
        sheet = comps[ref]["sheet"]
        if sheet == "/UI and mechanics/":
            b = blocks[block_of.get(ref, 0)]["block"]
            return REGIONS["/UI and mechanics/" if "LED" in b else "/UI and mechanics/B"]
        if sheet in REGIONS:
            return REGIONS[sheet]
        if sheet == "/SWR meter/":
            # which detector chain: look at the nets of the part
            nn = [pad_net.get((ref, p.GetNumber()), "") for p in fps[ref].Pads()]
            return REGIONS["/SWR meter/U" if any("_U" in n for n in nn) else "/SWR meter/V"]
        if sheet == "/UI and mechanics/":
            b = blocks[block_of.get(ref, 0)]["block"]
            return REGIONS["/UI and mechanics/" if "LED" in b else "/UI and mechanics/B"]
        return REGIONS[sheet]

    placed = []  # (ref, bbox)

    def place(ref, x, y, rot):
        fp = fps[ref]
        fp.SetOrientationDegrees(rot)
        fp.SetPosition(pt(x, y))
        placed.append((ref, bbox(fp)))

    for ref, (x, y, r) in FIXED.items():
        place(ref, x, y, r)

    # keep-outs: RF lines between modules/filters and SMA ground pads
    keepouts = [(FIXED[c[1]][0] - 1.4, 0.0, FIXED[c[1]][0] + 1.4, 36.0) for c in cfg.CHAINS]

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
        pending.sort(key=lambda r: (-(r[0] not in "RCLDFT" or r.startswith("FL")), -score(r)))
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
                for rot in (0, 90):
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
            raise SystemExit(f"no room for {ref}")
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
    seg(0, 0, W, 0); seg(W, 0, W, H); seg(W, H, 0, H); seg(0, H, 0, 0)

    board.Save(PCB)
    print(f"placed {len(placed)} footprints -> {PCB}")


if __name__ == "__main__":
    main()
