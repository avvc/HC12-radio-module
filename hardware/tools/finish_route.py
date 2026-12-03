#!/usr/bin/env python3
"""Route the last few unconnected items that the autorouter left behind.

Reads out/drc.txt, and for every unconnected pair (pad/track/zone) runs a grid A*
over F.Cu, In2.Cu and B.Cu (0.1 mm grid, through vias between layers),
avoiding all copper of other nets. GND targets may be any GND via or GND pad.

usage: /usr/bin/python3 finish_route.py
"""
import heapq
import math
import os
import re
import sys

import numpy as np
import pcbnew

import boardcfg as cfg

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = cfg.PRJ
PCB = cfg.PCB
DRC = os.path.join(PRJ, "out", "drc.txt")
OX, OY = 50.0, 50.0
G = 0.1                     # grid (mm)
N = int(max(cfg.W, cfg.H) / G) + 1
TW = 0.15                   # track width
CL = 0.2                    # clearance used for routing (rules: 0.15 signal, 0.2 power)
VD, VH = 0.45, 0.2          # via
LAYERS = [pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.B_Cu]
VIA_COST = 25


def mm(v):
    return pcbnew.FromMM(v)


def to_grid(x, y):
    return int(round(x / G)), int(round(y / G))


def paint_rect(grid, x0, y0, x1, y1):
    i0, j0 = max(0, int(math.floor(x0 / G))), max(0, int(math.floor(y0 / G)))
    i1, j1 = min(N - 1, int(math.ceil(x1 / G))), min(N - 1, int(math.ceil(y1 / G)))
    grid[j0:j1 + 1, i0:i1 + 1] = True


def paint_seg(grid, x0, y0, x1, y1, r):
    L = max(math.hypot(x1 - x0, y1 - y0), 1e-6)
    steps = int(L / (G / 2)) + 1
    ri = int(math.ceil(r / G))
    for k in range(steps + 1):
        x = x0 + (x1 - x0) * k / steps
        y = y0 + (y1 - y0) * k / steps
        ci, cj = int(round(x / G)), int(round(y / G))
        for dj in range(-ri, ri + 1):
            for di in range(-ri, ri + 1):
                if (di * G) ** 2 + (dj * G) ** 2 <= r * r:
                    i, j = ci + di, cj + dj
                    if 0 <= i < N and 0 <= j < N:
                        grid[j, i] = True


def build_obstacles(board, net):
    """Per routing layer: cells where the centre of a TW-wide track of `net` may not go."""
    infl = CL + TW / 2
    obs = {l: np.zeros((N, N), dtype=bool) for l in LAYERS}
    via_obs = np.zeros((N, N), dtype=bool)
    vinfl = CL + VD / 2
    for fp in board.GetFootprints():
        for p in fp.Pads():
            same = p.GetNetname() == net and net != ""
            b = p.GetBoundingBox()
            x0, y0 = pcbnew.ToMM(b.GetLeft()) - OX, pcbnew.ToMM(b.GetTop()) - OY
            x1, y1 = pcbnew.ToMM(b.GetRight()) - OX, pcbnew.ToMM(b.GetBottom()) - OY
            for l in LAYERS:
                if p.IsOnLayer(l) and not same:
                    paint_rect(obs[l], x0 - infl, y0 - infl, x1 + infl, y1 + infl)
            if not same:
                paint_rect(via_obs, x0 - vinfl, y0 - vinfl, x1 + vinfl, y1 + vinfl)
            if p.GetDrillSize().x > 0:
                paint_rect(via_obs, x0 - 0.3, y0 - 0.3, x1 + 0.3, y1 + 0.3)
        # never route through the couplers or under the SA818 castellations' keep-in
        if fp.GetReference() in cfg.COUPLERS:
            b = fp.GetBoundingBox(False, False)
            x0, y0 = pcbnew.ToMM(b.GetLeft()) - OX, pcbnew.ToMM(b.GetTop()) - OY
            x1, y1 = pcbnew.ToMM(b.GetRight()) - OX, pcbnew.ToMM(b.GetBottom()) - OY
            paint_rect(obs[pcbnew.F_Cu], x0, y0, x1, y1)
            paint_rect(via_obs, x0, y0, x1, y1)
    for t in board.GetTracks():
        same = t.GetNetname() == net
        w = pcbnew.ToMM(t.GetWidth()) / 2
        if t.GetClass() == "PCB_VIA":
            p = t.GetPosition()
            x, y = pcbnew.ToMM(p.x) - OX, pcbnew.ToMM(p.y) - OY
            if not same:
                for l in LAYERS:
                    paint_seg(obs[l], x, y, x, y, w + infl)
            paint_seg(via_obs, x, y, x, y, w + (VD / 2) + (0.0 if same else CL) + 0.1)
            continue
        if same:
            continue
        a, b = t.GetStart(), t.GetEnd()
        x0, y0 = pcbnew.ToMM(a.x) - OX, pcbnew.ToMM(a.y) - OY
        x1, y1 = pcbnew.ToMM(b.x) - OX, pcbnew.ToMM(b.y) - OY
        if t.GetLayer() in obs:
            paint_seg(obs[t.GetLayer()], x0, y0, x1, y1, w + infl)
        paint_seg(via_obs, x0, y0, x1, y1, w + vinfl) if t.GetLayer() in obs else None
    # board edge
    e = 0.5
    W, H = cfg.W, cfg.H
    for l in LAYERS:
        paint_rect(obs[l], 0, 0, W, e); paint_rect(obs[l], 0, H - e, W, H)
        paint_rect(obs[l], 0, 0, e, H); paint_rect(obs[l], W - e, 0, W, H)
    paint_rect(via_obs, 0, 0, W, 1); paint_rect(via_obs, 0, H - 1, W, H)
    paint_rect(via_obs, 0, 0, 1, H); paint_rect(via_obs, W - 1, 0, W, H)
    return obs, via_obs


def astar(obs, via_obs, starts, goals, via_goal=False):
    """starts/goals: lists of (layer_index, i, j). Returns list of (li, i, j).

    via_goal: any cell where a via fits is a goal (GND: the via lands on the In1 plane).
    """
    goalset = set(goals)
    gi = [g for g in goals]

    def h(li, i, j):
        if via_goal or not gi:
            return 0
        return min(abs(i - g[1]) + abs(j - g[2]) for g in gi[:50])
    openq = []
    best = {}
    for s in starts:
        best[s] = 0
        heapq.heappush(openq, (h(*s), 0, s, None))
    parent = {}
    nl = len(LAYERS)
    while openq:
        f, g, cur, par = heapq.heappop(openq)
        if cur in parent:
            continue
        parent[cur] = par
        if via_goal and cur[0] == 0 and not via_obs[cur[2], cur[1]] and par is not None:
            path = [cur]
            while parent[path[-1]] is not None:
                path.append(parent[path[-1]])
            path = path[::-1]
            path.append((1, cur[1], cur[2]))  # layer change = via to the plane
            return path
        if cur in goalset:
            path = [cur]
            while parent[path[-1]] is not None:
                path.append(parent[path[-1]])
            return path[::-1]
        if g > 6000:
            continue
        li, i, j = cur
        for di, dj, c in ((1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1),
                          (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)):
            ni, nj = i + di, j + dj
            if not (0 <= ni < N and 0 <= nj < N):
                continue
            nxt = (li, ni, nj)
            if obs[LAYERS[li]][nj, ni] and nxt not in goalset:
                continue
            ng = g + c
            if ng < best.get(nxt, 1e18):
                best[nxt] = ng
                heapq.heappush(openq, (ng + h(*nxt), ng, nxt, cur))
        if not via_obs[j, i]:
            for nli in range(nl):
                if nli == li:
                    continue
                nxt = (nli, i, j)
                if obs[LAYERS[nli]][j, i] and nxt not in goalset:
                    continue
                ng = g + VIA_COST
                if ng < best.get(nxt, 1e18):
                    best[nxt] = ng
                    heapq.heappush(openq, (ng + h(*nxt), ng, nxt, cur))
    return None


def commit(board, path, net):
    ni = board.FindNet(net)
    # compress straight runs
    pts = [path[0]]
    for k in range(1, len(path) - 1):
        a, b, c = pts[-1], path[k], path[k + 1]
        if a[0] == b[0] == c[0] and (b[1] - a[1]) * (c[2] - b[2]) == (b[2] - a[2]) * (c[1] - b[1]):
            continue
        pts.append(b)
    pts.append(path[-1])
    nseg = nvia = 0
    for a, b in zip(pts, pts[1:]):
        if a[0] != b[0]:
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(pcbnew.VECTOR2I(mm(OX + a[1] * G), mm(OY + a[2] * G)))
            v.SetWidth(mm(VD))
            v.SetDrill(mm(VH))
            v.SetNet(ni)
            board.Add(v)
            nvia += 1
            continue
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(pcbnew.VECTOR2I(mm(OX + a[1] * G), mm(OY + a[2] * G)))
        t.SetEnd(pcbnew.VECTOR2I(mm(OX + b[1] * G), mm(OY + b[2] * G)))
        t.SetWidth(mm(TW))
        t.SetLayer(LAYERS[a[0]])
        t.SetNet(ni)
        board.Add(t)
        nseg += 1
    return nseg, nvia


def item_points(board, desc, xy, net):
    """Grid start/goal cells for an item description from the DRC report."""
    x, y = xy[0] - OX, xy[1] - OY
    m = re.match(r"Pad (\S+) \[[^\]]*\] of (\S+)", desc)
    cells = []
    if m:
        fp = board.FindFootprintByReference(m.group(2))
        for p in fp.Pads():
            if p.GetNumber() == m.group(1) and p.GetNetname() == net:
                b = p.GetBoundingBox()
                x0, y0 = pcbnew.ToMM(b.GetLeft()) - OX, pcbnew.ToMM(b.GetTop()) - OY
                x1, y1 = pcbnew.ToMM(b.GetRight()) - OX, pcbnew.ToMM(b.GetBottom()) - OY
                for li, l in enumerate(LAYERS):
                    if p.IsOnLayer(l):
                        i0, j0, i1, j1 = to_grid(x0 + 0.05, y0 + 0.05) + to_grid(x1 - 0.05, y1 - 0.05)
                        cells += [(li, i, j) for i in range(i0, i1 + 1) for j in range(j0, j1 + 1)]
        return cells
    m = re.match(r"(Track|Via) \[", desc)
    if m:
        # all cells along every track/via of this net that touches the reported point's item
        for t in board.GetTracks():
            if t.GetNetname() != net:
                continue
            a = t.GetStart() if t.GetClass() != "PCB_VIA" else t.GetPosition()
            b = t.GetEnd() if t.GetClass() != "PCB_VIA" else t.GetPosition()
            ax, ay = pcbnew.ToMM(a.x) - OX, pcbnew.ToMM(a.y) - OY
            bx, by = pcbnew.ToMM(b.x) - OX, pcbnew.ToMM(b.y) - OY
            if min(math.hypot(ax - x, ay - y), math.hypot(bx - x, by - y)) > 0.05:
                continue
            L = max(math.hypot(bx - ax, by - ay), 1e-6)
            for k in range(int(L / G) + 1):
                px, py = ax + (bx - ax) * k / max(int(L / G), 1), ay + (by - ay) * k / max(int(L / G), 1)
                i, j = to_grid(px, py)
                if t.GetClass() == "PCB_VIA":
                    cells += [(li, i, j) for li in range(len(LAYERS))]
                elif t.GetLayer() in LAYERS:
                    cells.append((LAYERS.index(t.GetLayer()), i, j))
        return cells
    return cells


def gnd_targets(board):
    cells = []
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA" and t.GetNetname() == "GND":
            p = t.GetPosition()
            i, j = to_grid(pcbnew.ToMM(p.x) - OX, pcbnew.ToMM(p.y) - OY)
            cells += [(li, i, j) for li in range(len(LAYERS))]
    return cells


def gnd_islands(board):
    """F.Cu GND fill pieces without a via: route one of their GND pads to a new via."""
    z = [board.GetArea(i) for i in range(board.GetAreaCount())
         if not board.GetArea(i).GetIsRuleArea() and board.GetArea(i).GetNetname() == "GND"
         and board.GetArea(i).GetLayer() == pcbnew.F_Cu][0]
    polys = z.GetFilledPolysList(pcbnew.F_Cu)
    vias = [t.GetPosition() for t in board.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == "GND"]
    n = 0
    for k in range(polys.OutlineCount()):
        ol = polys.Outline(k)
        if any(ol.PointInside(v) for v in vias):
            continue
        for fp in board.GetFootprints():
            pads = [p for p in fp.Pads() if p.GetNetname() == "GND" and p.IsOnLayer(pcbnew.F_Cu)
                    and (ol.PointInside(p.GetPosition()) or ol.Collide(p.GetPosition(), mm(0.3)))]
            if not pads:
                continue
            p = pads[0]
            desc = f"Pad {p.GetNumber()} [GND] of {fp.GetReference()}"
            c = p.GetPosition()
            starts = item_points(board, desc, (pcbnew.ToMM(c.x), pcbnew.ToMM(c.y)), "GND")
            obs, via_obs = build_obstacles(board, "GND")
            path = astar(obs, via_obs, starts, [], via_goal=True)
            if path:
                commit(board, path, "GND")
                n += 1
                print("island stitched at", desc)
            break
    return n


def main():
    board = pcbnew.LoadBoard(PCB)
    txt = open(DRC).read()
    done = 0
    for blk in re.split(r"\n(?=\[)", txt):
        if not blk.startswith("[unconnected_items]"):
            continue
        items = re.findall(r"@\(([\d.]+) mm, ([\d.]+) mm\): (.*)", blk)
        if len(items) != 2:
            continue
        nets = re.findall(r"\[([^\]]+)\]", " ".join(i[2] for i in items))
        net = nets[0]
        a, b = items
        if a[2].startswith("Zone") and b[2].startswith("Zone"):
            continue   # handled by the GND island pass in route_pcb.py
        src_item = a if not a[2].startswith("Zone") else b
        starts = item_points(board, src_item[2], (float(src_item[0]), float(src_item[1])), net)
        if net == "GND":
            goals = gnd_targets(board)
        else:
            other = b if src_item is a else a
            goals = item_points(board, other[2], (float(other[0]), float(other[1])), net)
        if not starts or not goals:
            print("skip (no cells):", net, a[2][:40], "|", b[2][:40])
            continue
        obs, via_obs = build_obstacles(board, net)
        for s in starts:  # the start item itself is never an obstacle
            obs[LAYERS[s[0]]][s[2], s[1]] = False
        path = astar(obs, via_obs, starts, goals, via_goal=(net == "GND"))
        if not path:
            print("NO PATH:", net, a[2][:45], "|", b[2][:45])
            continue
        ns, nv = commit(board, path, net)
        done += 1
        print(f"routed {net}: {ns} segments, {nv} vias")
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    done += gnd_islands(board)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(PCB)
    pcbnew.WriteDRCReport(board, DRC, pcbnew.EDA_UNITS_MILLIMETRES, True)
    print("finished", done)


if __name__ == "__main__":
    main()


def ripup_and_route(board, gnd_pad, neighbour_nets):
    """Remove the tracks/vias of neighbour nets, connect the GND pad first, then re-route the neighbours."""
    for t in list(board.GetTracks()):
        if t.GetNetname() in neighbour_nets:
            board.Delete(t)
    ref, num = gnd_pad
    fp = board.FindFootprintByReference(ref)
    p = [p for p in fp.Pads() if p.GetNumber() == num][0]
    c = p.GetPosition()
    st = item_points(board, f"Pad {num} [GND] of {ref}", (pcbnew.ToMM(c.x), pcbnew.ToMM(c.y)), "GND")
    obs, via_obs = build_obstacles(board, "GND")
    for s in st:
        obs[LAYERS[s[0]]][s[2], s[1]] = False
    path = astar(obs, via_obs, st, [], via_goal=True)
    ok = bool(path)
    if path:
        commit(board, path, "GND")
    for net in neighbour_nets:
        pads = [(f2, q) for f2 in board.GetFootprints() for q in f2.Pads() if q.GetNetname() == net]
        if len(pads) < 2:
            continue

        def cells(f2, q):
            cc = q.GetPosition()
            return item_points(board, f"Pad {q.GetNumber()} [x] of {f2.GetReference()}",
                               (pcbnew.ToMM(cc.x), pcbnew.ToMM(cc.y)), net)
        tree = cells(*pads[0])
        for f2, q in pads[1:]:
            goal = cells(f2, q)
            obs, via_obs = build_obstacles(board, net)
            for s in tree + goal:
                obs[LAYERS[s[0]]][s[2], s[1]] = False
            pth = astar(obs, via_obs, goal, tree)
            if not pth:
                print("  could not re-route", net, "to", f2.GetReference(), q.GetNumber())
                ok = False
                continue
            commit(board, pth, net)
            tree += pth + goal
    return ok


def via_next_to_pad(board, ref, num, net="GND", vd=0.45, vh=0.2, clear=0.16):
    """Place a via (to the plane) beside a pad, connected by a short F.Cu track, using exact
    shape collision checks against all other-net copper. Returns True on success."""
    ni = board.FindNet(net)
    fp = board.FindFootprintByReference(ref)
    p = [q for q in fp.Pads() if q.GetNumber() == num][0]
    c = p.GetPosition()
    cx, cy = pcbnew.ToMM(c.x) - OX, pcbnew.ToMM(c.y) - OY
    bb = p.GetBoundingBox()
    hx, hy = pcbnew.ToMM(bb.GetWidth()) / 2, pcbnew.ToMM(bb.GetHeight()) / 2
    cands = []
    for d in [0.05 * k for k in range(3, 40)]:
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, -1), (-1, 1), (1, 1)):
            cands.append((cx + dx * (hx + d + vd / 2), cy + dy * (hy + d + vd / 2)))
    layers = (pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)
    others = [t for t in board.GetTracks() if t.GetNetname() != net]
    allvias = [t.GetPosition() for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]
    opads = [q for f2 in board.GetFootprints() for q in f2.Pads() if q.GetNetname() != net]
    for x, y in cands:
        if x < 1 or y < 1 or x > cfg.W - 1 or y > cfg.H - 1:
            continue
        if any(math.hypot(pcbnew.ToMM(v.x) - OX - x, pcbnew.ToMM(v.y) - OY - y) < vd + 0.25 for v in allvias):
            continue
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(pcbnew.VECTOR2I(mm(OX + x), mm(OY + y)))
        v.SetWidth(mm(vd))
        v.SetDrill(mm(vh))
        v.SetNet(ni)
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(c)
        t.SetEnd(v.GetPosition())
        t.SetWidth(mm(0.2))
        t.SetLayer(pcbnew.F_Cu)
        t.SetNet(ni)
        bad = False
        for o in others + opads:
            for lay in layers:
                if not o.IsOnLayer(lay):
                    continue
                sh = o.GetEffectiveShape(lay)
                if sh.Collide(v.GetEffectiveShape(lay), mm(clear)) or \
                        (lay == pcbnew.F_Cu and sh.Collide(t.GetEffectiveShape(lay), mm(clear))):
                    bad = True
                    break
            if bad:
                break
        if not bad:
            board.Add(v)
            board.Add(t)
            return (round(x, 2), round(y, 2))
    return None
