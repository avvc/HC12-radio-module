"""
router.py - small 2-layer grid maze router (A*) for the IR touch frame boards.

Works on a 0.1 mm grid.  Copper is rasterised from pad bounding boxes; every net is
routed with its own width, keeping (width/2 + clearance + margin) away from copper of
other nets.  Multi-pin nets are grown as a tree (pad by pad, nearest first).
Output: list of (net, layer, [(x, y), ...]) polylines and (net, x, y) vias in mm.
"""
import heapq
import math

import numpy as np
from scipy import ndimage

G = 0.1          # grid pitch, mm
MARGIN = 0.05    # extra clearance for rasterisation error


def disk(r_cells):
    r = int(math.ceil(r_cells))
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
    return (xx * xx + yy * yy) <= r_cells * r_cells + 1e-9


class Router:
    def __init__(self, w_mm, h_mm, clearance=0.15, edge=0.3, via_d=0.6, via_cost=2.5, nl=2):
        self.nl = nl
        self.L = tuple(range(nl))
        self.nx = int(round(w_mm / G))
        self.ny = int(round(h_mm / G))
        self.clr = clearance + MARGIN
        self.via_r = via_d / 2
        self.via_cost = via_cost / G
        self.occ = np.zeros((nl, self.ny, self.nx), np.int32)      # 0 free, >0 net, -1 blocked
        e = int(math.ceil(edge / G))
        for l in self.L:
            self.occ[l, :e, :] = -1
            self.occ[l, -e:, :] = -1
            self.occ[l, :, :e] = -1
            self.occ[l, :, -e:] = -1
        self.novia = np.zeros((self.ny, self.nx), bool)
        self.keep_track = np.zeros((nl, self.ny, self.nx), bool)
        self.pads = {}          # net -> list of (layers, mask-slices)
        self.tracks = []
        self.vias = []
        self.edge_band = e

    # ---------------------------------------------------------------- input --
    def _cells(self, x0, y0, x1, y1):
        """grid index ranges of cells whose centres lie inside the rectangle"""
        ix0 = max(0, int(math.ceil(x0 / G - 0.5)))
        ix1 = min(self.nx, int(math.floor(x1 / G - 0.5)) + 1)
        iy0 = max(0, int(math.ceil(y0 / G - 0.5)))
        iy1 = min(self.ny, int(math.floor(y1 / G - 0.5)) + 1)
        if ix1 <= ix0:
            c = int(round((x0 + x1) / 2 / G - 0.5)); ix0, ix1 = c, c + 1
        if iy1 <= iy0:
            c = int(round((y0 + y1) / 2 / G - 0.5)); iy0, iy1 = c, c + 1
        return iy0, iy1, ix0, ix1

    def add_pad(self, net, layers, x0, y0, x1, y1, smd=True, name="", term=None):
        """net: int > 0, or -1 for an unconnected (mechanical) pad.
        term: optional smaller rectangle that is fully inside the copper (oval / round pads)"""
        iy0, iy1, ix0, ix1 = self._cells(x0, y0, x1, y1)
        for l in layers:
            self.occ[l, iy0:iy1, ix0:ix1] = net
        self.novia[iy0:iy1, ix0:ix1] = True
        if net > 0:
            box = self._cells(*term) if term else (iy0, iy1, ix0, ix1)
            self.pads.setdefault(net, []).append((tuple(layers), box, name))

    def keepout(self, x0, y0, x1, y1, tracks_layers=(0,), vias=True):
        iy0, iy1, ix0, ix1 = self._cells(x0, y0, x1, y1)
        for l in tracks_layers:
            self.keep_track[l, iy0:iy1, ix0:ix1] = True
        if not vias:
            self.novia[iy0:iy1, ix0:ix1] = True

    # -------------------------------------------------------------- routing --
    def route_net(self, net, width, max_expand=4_000_000, plane=False):
        pads = self.pads.get(net, [])
        if len(pads) < (1 if plane else 2):
            return True
        hw = width / 2
        rT = (hw + self.clr) / G
        rV = (self.via_r + self.clr) / G
        other = [(self.occ[l] != 0) & (self.occ[l] != net) for l in self.L]
        blkT = [ndimage.binary_dilation(other[l], disk(rT)) | self.keep_track[l] for l in self.L]
        blkV = ndimage.binary_dilation(self.novia, disk(self.via_r / G))
        for l in self.L:
            blkV |= ndimage.binary_dilation(other[l], disk(rV))
        # own pads are always enterable
        own = [np.zeros((self.ny, self.nx), bool) for _ in self.L]
        for layers, (a, b, c, d), _ in pads:
            for l in layers:
                own[l][a:b, c:d] = True
        free = [~blkT[l] | own[l] for l in self.L]
        if plane:
            # every pad only needs a path to a via (the plane layer is not in the grid)
            for p in pads:
                tree = np.zeros((self.nl, self.ny, self.nx), bool)
                ls, (a, b, c, d), _ = p
                for l in ls:
                    tree[l, a:b, c:d] = True
                path = self._astar(tree, None, free, blkV, max_expand, via_target=True)
                if path is None:
                    return False
                l, y, x = path[-1]
                self.vias.append((net, float((x + 0.5) * G), float((y + 0.5) * G)))
                self._commit(net, path, width, tree, free)
            return True

        # order pads: start with the first, then always connect the nearest remaining
        tree = np.zeros((self.nl, self.ny, self.nx), bool)
        layers, (a, b, c, d), _ = pads[0]
        for l in layers:
            tree[l, a:b, c:d] = True
        remaining = list(pads[1:])
        while remaining:
            path = self._astar(tree, remaining, free, blkV, max_expand)
            if path is None:
                return False
            hit = path[-1]
            for i, p in enumerate(remaining):
                ls, (a, b, c, d), _ = p
                if hit[0] in ls and a <= hit[1] < b and c <= hit[2] < d:
                    for l in ls:
                        tree[l, a:b, c:d] = True
                    remaining.pop(i)
                    break
            self._commit(net, path, width, tree, free)
        return True

    def _astar(self, tree, targets, free, blkV, max_expand, via_target=False):
        ny, nx, nl = self.ny, self.nx, self.nl
        tmask = np.zeros((nl, ny, nx), bool)
        centers = []
        if via_target:
            for l in self.L:
                tmask[l] = ~blkV & free[l]
        else:
            for ls, (a, b, c, d), _ in targets:
                for l in ls:
                    tmask[l, a:b, c:d] = True
                centers.append(((c + d) / 2, (a + b) / 2, a, b, c, d))

        def h(y, x):
            if via_target:
                return 0.0
            best = 1e18
            for _, _, a, b, c, d in centers:
                dx = max(c - x, 0, x - (d - 1))
                dy = max(a - y, 0, y - (b - 1))
                m, M = min(dx, dy), max(dx, dy)
                v = M + 0.4142 * m
                best = min(best, v)
            return best

        gs = np.full((nl, ny, nx), np.inf, np.float32)
        prev = np.full((nl, ny, nx), -1, np.int64)
        heap = []
        src = np.argwhere(tree)
        for l, y, x in src:
            if free[l][y, x] or tree[l, y, x]:
                gs[l, y, x] = 0
                heapq.heappush(heap, (h(y, x), 0.0, l, y, x))
        steps = ((1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
                 (1, 1, 1.4142), (1, -1, 1.4142), (-1, 1, 1.4142), (-1, -1, 1.4142))
        n = 0
        while heap:
            f, g, l, y, x = heapq.heappop(heap)
            if g > gs[l, y, x]:
                continue
            if tmask[l, y, x]:
                return self._trace(prev, l, y, x)
            n += 1
            if n > max_expand:
                return None
            fr = free[l]
            for dy, dx, cst in steps:
                yy, xx = y + dy, x + dx
                if 0 <= yy < ny and 0 <= xx < nx and fr[yy, xx]:
                    if dy and dx and not (fr[y, xx] and fr[yy, x]):
                        continue
                    ng = g + cst
                    if ng < gs[l, yy, xx]:
                        gs[l, yy, xx] = ng
                        prev[l, yy, xx] = (l * ny + y) * nx + x
                        heapq.heappush(heap, (ng + h(yy, xx), ng, l, yy, xx))
            if not blkV[y, x]:
                for ol in self.L:
                    if ol == l or not free[ol][y, x]:
                        continue
                    ng = g + self.via_cost
                    if ng < gs[ol, y, x]:
                        gs[ol, y, x] = ng
                        prev[ol, y, x] = (l * ny + y) * nx + x
                        heapq.heappush(heap, (ng + h(y, x), ng, ol, y, x))
        return None

    def _trace(self, prev, l, y, x):
        ny, nx = self.ny, self.nx
        out = [(l, y, x)]
        while True:
            p = prev[l, y, x]
            if p < 0:
                break
            l, r = divmod(int(p), ny * nx)
            y, x = divmod(r, nx)
            out.append((l, y, x))
        out.reverse()
        return out

    def _commit(self, net, path, width, tree, free):
        hw = width / 2 / G
        mark = [np.zeros((self.ny, self.nx), bool) for _ in self.L]
        seg = [path[0]]
        for i in range(1, len(path)):
            a, b = path[i - 1], path[i]
            if a[0] != b[0]:                     # via
                self.vias.append((net, float((b[2] + 0.5) * G), float((b[1] + 0.5) * G)))
                for ll in self.L:
                    mark[ll][b[1], b[2]] = True
                self._emit(net, seg, width)
                seg = [b]
            else:
                seg.append(b)
                mark[b[0]][b[1], b[2]] = True
            mark[a[0]][a[1], a[2]] = True
        self._emit(net, seg, width)
        vr = self.via_r / G
        for ll in self.L:
            m = ndimage.binary_dilation(mark[ll], disk(hw))
            self.occ[ll][m & (self.occ[ll] == 0)] = net
            tree[ll] |= mark[ll]
        for _, vx, vy in [v for v in self.vias if v[0] == net]:
            cy, cx = int(vy / G), int(vx / G)
            r = int(math.ceil(vr))
            sl = (slice(max(0, cy - r), cy + r + 1), slice(max(0, cx - r), cx + r + 1))
            d = disk(vr)[: sl[0].stop - sl[0].start, : sl[1].stop - sl[1].start]
            for ll in self.L:
                sub = self.occ[ll][sl]
                sub[(sub == 0) & d] = net

    def _commit_geom(self, net, path, width):
        seg = [path[0]]
        for i in range(1, len(path)):
            a, b = path[i - 1], path[i]
            if a[0] != b[0]:
                self._emit(net, seg, width)
                seg = [b]
            else:
                seg.append(b)
        self._emit(net, seg, width)

    def _emit(self, net, seg, width):
        if len(seg) < 2:
            return
        pts = [seg[0]]
        for i in range(1, len(seg) - 1):
            a, b, c = pts[-1], seg[i], seg[i + 1]
            d1 = (b[1] - seg[i - 1][1], b[2] - seg[i - 1][2])
            d2 = (c[1] - b[1], c[2] - b[2])
            if d1 != d2:
                pts.append(b)
        pts.append(seg[-1])
        xy = [(float((p[2] + 0.5) * G), float((p[1] + 0.5) * G)) for p in pts]
        self.tracks.append((net, seg[0][0], xy, width))


# ---------------------------------------------------------------------------
# Negotiated-congestion routing (PathFinder): nets may overlap while costs for
# shared cells grow every iteration until every net has a clean path.
# ---------------------------------------------------------------------------
HWMAX = 0.15


def _astar_cost(r, srcs, tmask, free, viaok, cost, max_expand, heur_boxes):
    ny, nx, nl = r.ny, r.nx, r.nl

    def h(y, x):
        if not heur_boxes:
            return 0.0
        best = 1e18
        for a, b, c, d in heur_boxes:
            dx = max(c - x, 0, x - (d - 1))
            dy = max(a - y, 0, y - (b - 1))
            m, M = min(dx, dy), max(dx, dy)
            best = min(best, M + 0.4142 * m)
        return best

    gs = np.full((nl, ny, nx), np.inf, np.float32)
    prev = np.full((nl, ny, nx), -1, np.int64)
    heap = []
    for l, y, x in srcs:
        gs[l, y, x] = 0
        heapq.heappush(heap, (h(y, x), 0.0, l, y, x))
    steps = ((1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
             (1, 1, 1.4142), (1, -1, 1.4142), (-1, 1, 1.4142), (-1, -1, 1.4142))
    n = 0
    while heap:
        f, g, l, y, x = heapq.heappop(heap)
        if g > gs[l, y, x]:
            continue
        if tmask[l, y, x]:
            return r._trace(prev, l, y, x)
        n += 1
        if n > max_expand:
            return None
        fr = free[l]
        cl = cost[l]
        for dy, dx, cst in steps:
            yy, xx = y + dy, x + dx
            if 0 <= yy < ny and 0 <= xx < nx and fr[yy, xx]:
                if dy and dx and not (fr[y, xx] and fr[yy, x]):
                    continue
                ng = g + cst * cl[yy, xx]
                if ng < gs[l, yy, xx]:
                    gs[l, yy, xx] = ng
                    prev[l, yy, xx] = (l * ny + y) * nx + x
                    heapq.heappush(heap, (ng + h(yy, xx), ng, l, yy, xx))
        if viaok[y, x]:
            for ol in r.L:
                if ol == l or not free[ol][y, x]:
                    continue
                ng = g + r.via_cost * cost[ol][y, x]
                if ng < gs[ol, y, x]:
                    gs[ol, y, x] = ng
                    prev[ol, y, x] = (l * ny + y) * nx + x
                    heapq.heappush(heap, (ng + h(y, x), ng, ol, y, x))
    return None


def negotiate(r, nets, iterations=40, max_expand=3_000_000, log=print):
    """nets: list of (net, width, plane).  Fills r.tracks / r.vias.  Returns unrouted list."""
    nl, ny, nx = r.nl, r.ny, r.nx
    padocc = r.occ.copy()                        # only pads + edge so far
    hist = np.zeros((nl, ny, nx), np.float32)
    center = {}                                  # net -> (nl,ny,nx) centre-line cells
    viacells = {}                                # net -> list of (y, x)
    paths = {}                                   # net -> list of paths
    zone = {}                                    # net -> exclusion zone for others
    width = {n: w for n, w, _ in nets}
    vdisk = disk((r.via_r + r.clr + HWMAX) / G)

    static = {}
    for n, w, plane in nets:
        hw = w / 2
        other = [(padocc[l] != 0) & (padocc[l] != n) for l in r.L]
        blkT = [ndimage.binary_dilation(other[l], disk((hw + r.clr) / G)) | r.keep_track[l] for l in r.L]
        own = [padocc[l] == n for l in r.L]
        free = [~blkT[l] | own[l] for l in r.L]
        hardV = ndimage.binary_dilation(r.novia, disk(r.via_r / G))
        for l in r.L:
            hardV |= ndimage.binary_dilation(other[l], disk((r.via_r + r.clr) / G))
        static[n] = (free, hardV)

    VW = round(2 * r.via_r, 3)
    widths = sorted({w for _, w, _ in nets} | {VW})

    def make_zone(n):
        """for every routing width w: cells where a centre-line of width w would violate net n"""
        out = {}
        c = center.get(n)
        vm = np.zeros((ny, nx), bool)
        for y, x in viacells.get(n, []):
            vm[y, x] = True
        for wq in widths:
            z = np.zeros((nl, ny, nx), bool)
            rr = (width[n] / 2 + r.clr + wq / 2) / G
            if c is not None:
                for l in r.L:
                    if c[l].any():
                        z[l] = ndimage.binary_dilation(c[l], disk(rr))
            if vm.any():
                vz = ndimage.binary_dilation(vm, disk((r.via_r + r.clr + wq / 2) / G))
                for l in r.L:
                    z[l] |= vz
            out[wq] = z
        return out

    S = {wq: np.zeros((nl, ny, nx), np.int16) for wq in widths}
    pfac = 0.5
    best = None
    for it in range(iterations):
        for n, w, plane in nets:
            if n in zone:
                for wq in S:
                    S[wq] -= zone[n][wq]
            free, hardV = static[n]
            present = S[w].astype(np.float32)
            cost = [(1.0 + hist[l]) * (1.0 + pfac * present[l]) for l in r.L]
            vpres = S[VW].max(axis=0).astype(np.float32)
            viaok = ~hardV
            cost_v = 1.0 + pfac * vpres
            costs = [c * 1.0 for c in cost]
            for l in r.L:
                costs[l] = np.maximum(costs[l], cost_v * 0 + costs[l])
            pads = r.pads.get(n, [])
            c = np.zeros((nl, ny, nx), bool)
            vc = []
            pl = []
            ok = True
            if plane:
                for p in pads:
                    ls, (a, b, cc, d), _ = p
                    srcs = [(l, y, x) for l in ls for y in range(a, b) for x in range(cc, d)]
                    tm = np.zeros((nl, ny, nx), bool)
                    ownv = np.zeros((ny, nx), bool)
                    for (vy, vx) in vc:
                        ownv[vy, vx] = True
                    near = ndimage.binary_dilation(ownv, disk(2.2 * r.via_r / G)) if ownv.any() else ownv
                    for l in r.L:
                        tm[l] = (viaok & free[l] & (vpres < 0.5) & ~near) | ownv
                    path = _astar_cost(r, srcs, tm, free, viaok, costs, max_expand, None)
                    if path is None:
                        tm2 = np.zeros((nl, ny, nx), bool)
                        for l in r.L:
                            tm2[l] = viaok & free[l]
                        path = _astar_cost(r, srcs, tm2, free, viaok, costs, max_expand, None)
                    if path is None:
                        ok = False
                        break
                    pl.append(path)
                    for (l, y, x) in path:
                        c[l, y, x] = True
                    if (path[-1][1], path[-1][2]) not in vc:
                        vc.append((path[-1][1], path[-1][2]))
                    for (a1, b1) in zip(path, path[1:]):
                        if a1[0] != b1[0]:
                            vc.append((b1[1], b1[2]))
            elif len(pads) >= 2:
                tree = np.zeros((nl, ny, nx), bool)
                ls, (a, b, cc, d), _ = pads[0]
                for l in ls:
                    tree[l, a:b, cc:d] = True
                remaining = list(pads[1:])
                while remaining:
                    tm = np.zeros((nl, ny, nx), bool)
                    boxes = []
                    for ls2, (a, b, cc, d), _ in remaining:
                        for l in ls2:
                            tm[l, a:b, cc:d] = True
                        boxes.append((a, b, cc, d))
                    srcs = list(map(tuple, np.argwhere(tree)))
                    path = _astar_cost(r, srcs, tm, free, viaok, costs, max_expand, boxes)
                    if path is None:
                        ok = False
                        break
                    pl.append(path)
                    hit = path[-1]
                    for i, p in enumerate(remaining):
                        ls2, (a, b, cc, d), _ = p
                        if hit[0] in ls2 and a <= hit[1] < b and cc <= hit[2] < d:
                            for l in ls2:
                                tree[l, a:b, cc:d] = True
                            remaining.pop(i)
                            break
                    for (l, y, x) in path:
                        c[l, y, x] = True
                        tree[l, y, x] = True
                    for (a1, b1) in zip(path, path[1:]):
                        if a1[0] != b1[0]:
                            vc.append((b1[1], b1[2]))
                            for l in r.L:
                                tree[l, b1[1], b1[2]] = True
            if not ok:
                log(f"    net {n}: no path at all")
            center[n] = c
            viacells[n] = vc
            paths[n] = pl
            zone[n] = make_zone(n)
            for wq in S:
                S[wq] += zone[n][wq]
        # conflicts: centre-lines / vias inside someone else's zone
        conflicts = 0
        over = np.zeros((nl, ny, nx), bool)
        bad = set()
        for n, w, _ in nets:
            others = S[w] - zone[n][w]
            hitc = center[n] & (others > 0)
            ov = S[VW] - zone[n][VW]
            for (vy, vx) in viacells.get(n, []):
                if (ov[:, vy, vx] > 0).any():
                    hitc[0, vy, vx] = True
            if hitc.any():
                conflicts += int(hitc.sum())
                over |= hitc
                bad.add(n)
        log(f"  iteration {it}: {conflicts} conflict cells, nets {len(bad)}")
        if best is None or conflicts < best[0]:
            best = (conflicts, {k: v for k, v in paths.items()}, {k: list(v) for k, v in viacells.items()})
        if conflicts == 0:
            break
        hist += ndimage.binary_dilation(over, np.ones((1, 3, 3), bool)).astype(np.float32) * 0.4
        pfac = min(pfac * 1.3, 50.0)
        # route congested nets first next time
        nets = sorted(nets, key=lambda t: t[0] not in bad)
    # emit the best iteration; nets still in conflict are ripped up and re-routed
    # greedily (hard clearance) around the fixed copper of all other nets.
    conflicts, paths, viacells = best
    widths_of = {n: (w, pl_) for n, w, pl_ in nets}
    centers = {}
    for n, w, _ in nets:
        c = np.zeros((nl, ny, nx), bool)
        for path in paths.get(n, []):
            for (l, y, x) in path:
                c[l, y, x] = True
        centers[n] = c
    bad = []
    for n, w, _ in nets:
        hw = w / 2
        clash = False
        for m, wm, _ in nets:
            if m == n:
                continue
            zm = np.zeros((nl, ny, nx), bool)
            for l in r.L:
                if centers[m][l].any():
                    zm[l] = ndimage.binary_dilation(centers[m][l], disk((wm / 2 + r.clr + hw) / G))
            vm = np.zeros((ny, nx), bool)
            for y, x in viacells.get(m, []):
                vm[y, x] = True
            if vm.any():
                vz = ndimage.binary_dilation(vm, disk((r.via_r + r.clr + hw) / G))
                for l in r.L:
                    zm[l] |= vz
            if (centers[n] & zm).any():
                clash = True
                break
            zv = np.zeros((ny, nx), bool)
            for l in r.L:
                if centers[m][l].any():
                    zv |= ndimage.binary_dilation(centers[m][l], disk((wm / 2 + r.clr + r.via_r) / G))
            if vm.any():
                zv |= ndimage.binary_dilation(vm, disk((2 * r.via_r + r.clr) / G))
            if any(zv[y, x] for y, x in viacells.get(n, [])):
                clash = True
                break
        if clash:
            bad.append(n)
    log(f"  clean-up: re-routing {bad}")
    r.tracks, r.vias = [], []
    for n, w, plane in nets:
        if n in bad:
            continue
        for path in paths.get(n, []):
            r._commit(n, path, w, np.zeros((nl, ny, nx), bool), None)
        for y, x in viacells.get(n, []):
            if not any(v[0] == n and abs(v[1] - (x + 0.5) * G) < 1e-6 and abs(v[2] - (y + 0.5) * G) < 1e-6
                       for v in r.vias):
                r.vias.append((n, float((x + 0.5) * G), float((y + 0.5) * G)))
    # make sure committed vias mark copper on all layers
    for n, vx, vy in list(r.vias):
        cy, cx = int(vy / G), int(vx / G)
        rr = int(math.ceil(r.via_r / G))
        d = disk(r.via_r / G)
        for l in r.L:
            sub = r.occ[l][max(0, cy - rr):cy + rr + 1, max(0, cx - rr):cx + rr + 1]
            dd = d[:sub.shape[0], :sub.shape[1]]
            sub[(sub == 0) & dd] = n
    import itertools
    import random as _rnd
    base = (r.occ.copy(), list(r.tracks), list(r.vias))
    def span(n):
        bx = [b for _, b, _ in r.pads.get(n, [])]
        if not bx:
            return 0
        return (max(b[1] for b in bx) - min(b[0] for b in bx)) + (max(b[3] for b in bx) - min(b[2] for b in bx))
    bad = sorted(bad, key=span, reverse=True)          # longest nets first
    orders = list(itertools.permutations(bad)) if len(bad) <= 4 else \
        [list(bad)] + [_rnd.Random(i).sample(bad, len(bad)) for i in range(23)]
    unrouted = list(bad)
    for od in orders[:24]:
        r.occ, r.tracks, r.vias = base[0].copy(), list(base[1]), list(base[2])
        un = []
        for n in od:
            w, plane = widths_of[n]
            if not r.route_net(n, w, plane=plane):
                un.append(n)
        if not un:
            unrouted = []
            break
        if len(un) < len(unrouted):
            unrouted, keep_state = un, (r.occ.copy(), list(r.tracks), list(r.vias))
    log(f"  clean-up result: unrouted {unrouted}")
    return unrouted, len(unrouted)
