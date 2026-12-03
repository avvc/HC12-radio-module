#!/usr/bin/env python3
"""Route only the RF chain and the SWR/PWR meter; everything else is left for manual routing.

usage:  SA818_VARIANT=single_rf /usr/bin/python3 route_rf_only.py
Board must be freshly placed by build_pcb.py.

- RF: SA818 ANT -> FL101 -> FL102 -> coupler -> SMA as 50 ohm lines, with GND via fences.
- SWR/PWR: coupler ports, terminations, both AD8307 input networks, their supply RC and outputs
  (up to the filter cap and test point), routed with the grid A* router.
- GND: vias next to every GND pad of these parts; In1 and B.Cu are solid GND planes,
  F.Cu GND pour only around the RF/SWR area. In2 is left empty for the user.
"""
import os
import sys
import xml.etree.ElementTree as ET

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boardcfg as cfg  # noqa: E402
import route_pcb as rp  # noqa: E402
import finish_route as fr  # noqa: E402

RF_AREA = (0.5, 0.5, 46.0, 36.5)   # F.Cu GND pour around the RF chain and the meter


def sheet_refs(netxml, sheet):
    root = ET.parse(netxml).getroot()
    return {c.get("ref") for c in root.iter("comp") if c.find("sheetpath").get("names") == sheet}


STUB_END = {}
FAILED = []


def net_copper_cells(board, net, refs):
    """Cells of all copper already belonging to `net` among `refs` pads and tracks."""
    cells = []
    for fp in board.GetFootprints():
        if fp.GetReference() in refs:
            for p in fp.Pads():
                if p.GetNetname() == net:
                    cells += pad_cells(board, fp, p, net)
    for t in board.GetTracks():
        if t.GetNetname() != net or t.GetClass() != "PCB_TRACK" or t.GetLayer() not in fr.LAYERS:
            continue
        a, b = t.GetStart(), t.GetEnd()
        ax, ay = pcbnew.ToMM(a.x) - fr.OX, pcbnew.ToMM(a.y) - fr.OY
        bx, by = pcbnew.ToMM(b.x) - fr.OX, pcbnew.ToMM(b.y) - fr.OY
        n = max(1, int(max(abs(bx - ax), abs(by - ay)) / fr.G))
        for k in range(n + 1):
            i, j = fr.to_grid(ax + (bx - ax) * k / n, ay + (by - ay) * k / n)
            cells.append((fr.LAYERS.index(t.GetLayer()), i, j))
    return cells


def pad_cells(board, fp, p, net):
    key = (fp.GetReference(), p.GetNumber())
    if key in STUB_END:   # coupler ports: start from the end of the hand-routed stub
        x, y = STUB_END[key]
        i, j = fr.to_grid(x, y)
        return [(0, i + di, j + dj) for di in (-1, 0, 1) for dj in (-1, 0, 1)]
    c = p.GetPosition()
    return fr.item_points(board, f"Pad {p.GetNumber()} [x] of {fp.GetReference()}",
                          (pcbnew.ToMM(c.x), pcbnew.ToMM(c.y)), net)


def route_subset(board, net, refs):
    """Connect the pads of `net` that belong to `refs` (tree, A*)."""
    pads = [(fp, p) for fp in board.GetFootprints() if fp.GetReference() in refs
            for p in fp.Pads() if p.GetNetname() == net]
    if len(pads) < 2:
        return 0, 0
    tree = pad_cells(board, *pads[0], net)
    ok = fail = 0
    for fp, p in pads[1:]:
        goal = pad_cells(board, fp, p, net)
        obs, via_obs = fr.build_obstacles(board, net)
        for s in tree + goal:
            obs[fr.LAYERS[s[0]]][s[2], s[1]] = False
        path = fr.astar(obs, via_obs, goal, tree)
        if not path:
            print(f"  NO PATH {net} -> {fp.GetReference()}.{p.GetNumber()}")
            FAILED.append((net, fp.GetReference(), p.GetNumber()))
            fail += 1
            continue
        fr.commit(board, path, net)
        tree += path + goal
        ok += 1
    return ok, fail


def main():
    rp.write_project_rules()
    board = pcbnew.LoadBoard(cfg.PCB)
    board.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
    gnd = board.FindNet("GND")

    # 1) RF chain by hand
    paths = rp.rf_routes(board)

    # coupler ports: short stubs out of the coupler, the router continues from their ends
    for dc in cfg.COUPLERS:
        rp.coupler_stubs(board, dc)
        x1, y1, _ = rp.pad_xy(board, dc, "1")
        x2, y2, _ = rp.pad_xy(board, dc, "2")
        vertical = abs(x1 - x2) < 0.01
        for num in ("3", "4", "5", "6"):
            x, y, _ = rp.pad_xy(board, dc, num)
            if vertical:
                STUB_END[(dc, num)] = (x + (1.25 if x > x1 else -1.25), y)
            else:
                STUB_END[(dc, num)] = (x, y + (1.25 if y > y1 else -1.25))

    # 2) SWR/PWR meter with the A* router (signal layers: F.Cu only, so In2 stays free)
    netxml = os.path.join(cfg.PRJ, "out", "net.xml")
    swr = sheet_refs(netxml, "/SWR meter/")
    radio = sheet_refs(netxml, "/Radio/")
    coupler_parts = {r for r in radio if r.startswith(("DC", "R")) and any(
        p.GetNetname().startswith(("/Radio/CPL_", "CPL_")) for p in board.FindFootprintByReference(r).Pads())}
    meter = swr | coupler_parts
    fr.LAYERS = [pcbnew.F_Cu]
    fr.G, fr.TW, fr.CL = 0.05, 0.2, 0.27   # RF netclass clearance is 0.25
    fr.N = int(max(cfg.W, cfg.H) / fr.G) + 1
    nets = sorted({p.GetNetname() for r in meter for p in board.FindFootprintByReference(r).Pads()
                   if p.GetNetname() and p.GetNetname() != "GND"})
    tot_ok = tot_fail = 0
    failed = []
    for n in nets:
        ok, fail = route_subset(board, n, meter)
        tot_ok += ok
        tot_fail += fail
        if fail:
            failed.append(n)
    print(f"meter, F.Cu only: {tot_ok} connections routed, {tot_fail} failed ({len(nets)} nets)")
    if FAILED:   # second pass: allow In2 (B.Cu stays a solid GND plane)
        fr.LAYERS = [pcbnew.F_Cu, pcbnew.In2_Cu]
        for net, ref, num in list(FAILED):
            fp = board.FindFootprintByReference(ref)
            p = [q for q in fp.Pads() if q.GetNumber() == num][0]
            goal = pad_cells(board, fp, p, net)
            tree = [c for c in net_copper_cells(board, net, meter) if c not in set(goal)]
            obs, via_obs = fr.build_obstacles(board, net)
            for c in tree + goal:
                obs[fr.LAYERS[c[0]]][c[2], c[1]] = False
            path = fr.astar(obs, via_obs, goal, tree)
            print(f"  retry {net} -> {ref}.{num} with In2:", "ok" if path else "NO PATH")
            if path:
                fr.commit(board, path, net)

    # 3) GND: a via next to every GND pad of the RF chain and the meter
    rf_parts = meter | {r for r in radio if r.startswith(("FL", "J", "DC"))}
    nv = 0
    for ref in sorted(rf_parts):
        fp = board.FindFootprintByReference(ref)
        for p in fp.Pads():
            if p.GetNetname() == "GND" and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD:
                if fr.via_next_to_pad(board, ref, p.GetNumber(), vd=0.45, vh=0.2):
                    nv += 1
    obs = rp.obstacles_all(board)
    obs += [rp.coupler_bbox(board, d) for d in cfg.COUPLERS]
    fence_paths = []
    for c in cfg.CHAINS:
        _, sma, dc, f2, f1, mod, fb = c
        fence_paths.append([rp.pad_xy(board, sma, "1")[:2], rp.pad_xy(board, dc, "2")[:2]])
        fence_paths.append([rp.pad_xy(board, dc, "1")[:2], rp.pad_xy(board, f1, "1")[:2]])
    nf = sum(rp.fence(board, p, gnd, obs) for p in fence_paths)
    print(f"GND vias: {nv} at pads, {nf} fence")

    # 4) planes
    rp.add_zone(board, pcbnew.In1_Cu, gnd, 0)
    rp.add_zone(board, pcbnew.B_Cu, gnd, 0)
    z = rp.add_zone(board, pcbnew.F_Cu, gnd, 0)
    x0, y0, x1, y1 = RF_AREA
    rp.set_outline(z, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(cfg.PCB)
    pcbnew.WriteDRCReport(board, os.path.join(cfg.PRJ, "out", "drc.txt"), pcbnew.EDA_UNITS_MILLIMETRES, True)
    print("saved", cfg.PCB)


if __name__ == "__main__":
    main()
