#!/usr/bin/env python3
"""openEMS (FDTD) check of the three WiFi antennas with the FR4 boards modelled directly.

Independent of the NEC2 design flow: copper is PEC sheets, FR4 is a lossy dielectric
(er, tan d below), geometry is taken from the same functions that draw the KiCad boards.
usage: fdtd.py biquad|dbiquad|yagi [er] [scale]
(no scale / FDTD_STANDOFF given = exactly the published boards)
"""
import math
import os
import sys
import tempfile

import numpy as np
from CSXCAD import ContinuousStructure
from openEMS import openEMS
from openEMS.physical_constants import C0, EPS0
from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
import gen_wifi_antennas as G  # noqa: E402

F0, FC = 2.45e9, 0.55e9
TAND = 0.02
H = 1.6
MARGIN = float(os.environ.get("FDTD_MARGIN", "100"))  # air + PML around the structure, mm
FREQ = np.linspace(1.95e9, 2.95e9, 101)


def setup(er):
    fdtd = openEMS(NrTS=60000, EndCriteria=1e-4)
    fdtd.SetGaussExcite(F0, FC)
    fdtd.SetBoundaryCond(["PML_8"] * 6)
    csx = ContinuousStructure()
    fdtd.SetCSX(csx)
    mesh = csx.GetGrid()
    mesh.SetDeltaUnit(1e-3)
    fr4 = csx.AddMaterial("fr4", epsilon=er, kappa=TAND * 2 * math.pi * F0 * EPS0 * er)
    air = csx.AddMaterial("air", epsilon=1.0)
    cu = csx.AddMetal("cu")
    return fdtd, csx, mesh, fr4, air, cu


def add_poly2d(prop, geom, normdir, elev, prio, length=None):
    """Add a shapely (multi)polygon in a plane; interiors are filled with 'hole' priority by caller."""
    gs = geom.geoms if hasattr(geom, "geoms") else [geom]
    for g in gs:
        pts = np.array(g.exterior.coords[:-1]).T
        if length is None:
            prop.AddPolygon(pts, normdir, elev, priority=prio)
        else:
            prop.AddLinPoly(pts, normdir, elev, length, priority=prio)


def poly_lines(geom, step):
    """Mesh lines at polygon vertices (both coordinates), thinned to 'step'."""
    gs = geom.geoms if hasattr(geom, "geoms") else [geom]
    a, b = [], []
    for g in gs:
        for ring in [g.exterior] + list(g.interiors):
            for x, y in ring.coords:
                a.append(x)
                b.append(y)
    return a, b


def clean_lines(mesh, d, min_gap):
    """Merge mesh lines closer than min_gap (tiny cells would shrink the FDTD time step)."""
    ls = np.sort(np.array(mesh.GetLines(d)))
    keep = [ls[0]]
    for v in ls[1:]:
        if v - keep[-1] >= min_gap:
            keep.append(v)
    mesh.SetLines(d, keep)


def finish(fdtd, csx, mesh, port, name, res_fine, boresight):
    res = C0 / (F0 + FC) / 1e-3 / 20
    mesh.SmoothMeshLines("all", res, 1.4)
    nf2ff = fdtd.CreateNF2FFBox()
    path = os.path.join(tempfile.gettempdir(), "fdtd_" + name)
    ncell = len(mesh.GetLines("x")) * len(mesh.GetLines("y")) * len(mesh.GetLines("z"))
    print(f"{name}: {ncell / 1e6:.2f} M cells", flush=True)
    fdtd.Run(path, cleanup=True, verbose=0, numThreads=4)
    port.CalcPort(path, FREQ)
    s11 = 20 * np.log10(np.abs(port.uf_ref / port.uf_inc))
    zin = port.uf_tot / port.if_tot
    out = {"f": FREQ, "s11": s11, "zin": zin}
    fb = [2.40e9, 2.442e9, 2.4835e9]
    theta, phi = boresight
    gains = []
    r = nf2ff.CalcNF2FF(path, fb, [theta], [phi], center=[0, 0, 0], read_cached=False, verbose=0)
    port.CalcPort(path, fb)
    for k, f in enumerate(fb):
        eff = r.Prad[k] / np.real(port.P_acc[k])
        d0 = 4 * math.pi * r.P_rad[k][0, 0] / r.Prad[k]
        gains.append((f, 10 * math.log10(d0 * eff), 10 * math.log10(d0), eff))
    out["gain"] = gains
    return out


# ---------------------------------------------------------------- biquads
def biquad(n, er, scale=1.0):
    q = round((G.BQ_SIDE_NEC if n == 1 else G.DBQ_SIDE_NEC) * G.FR4_K * scale, 2)
    D, paths = G.bq_paths(q, n)
    W, Hh = (120.0, 120.0) if n == 1 else (235.0, 130.0)
    xr = 0.0                       # reflector copper (front face)
    xs = float(os.environ.get("FDTD_STANDOFF", "10")) + H   # radiator copper (front face of radiator board)
    fdtd, csx, mesh, fr4, air, cu = setup(er)
    # KiCad (kx, ky down) -> model (y = kx, z = -ky); boresight +x
    tr = lambda p: (p[0], -p[1])
    strips = []
    for pts in paths:
        p = [tr(a) for a in pts]
        strips.append(LineString(p).buffer(G.TRACE / 2, join_style=2, mitre_limit=3, cap_style=2))
    pads = [box(-1.5, 2.0, 1.5, 5.0), box(-1.5, -5.0, 1.5, -2.0)]
    copper = unary_union(strips + pads)
    # radiator FR4 frame (same recipe as the board outline)
    geo = [LineString([tr(a) for a in pts]).buffer(G.FINGER / 2, join_style=2, mitre_limit=3) for pts in paths]
    geo.append(Point(0, 0).buffer(7.5))
    frame = unary_union(geo)
    # radiator: FR4 slab, interiors back to air, copper on top
    add_poly2d(fr4, frame, "x", xs - H, 1, length=H)
    for g in (frame.geoms if hasattr(frame, "geoms") else [frame]):
        for hole in g.interiors:
            air.AddLinPoly(np.array(hole.coords[:-1]).T, "x", xs - H, H, priority=2)
    for g in (copper.geoms if hasattr(copper, "geoms") else [copper]):
        cu.AddPolygon(np.array(g.exterior.coords[:-1]).T, "x", xs, priority=10)
        for hole in g.interiors:   # copper rings: punch the diamond interiors back out
            air.AddPolygon(np.array(hole.coords[:-1]).T, "x", xs, priority=11)
    # reflector: FR4 behind a PEC sheet
    fr4.AddBox([xr - H, -W / 2, -Hh / 2], [xr, W / 2, Hh / 2], priority=1)
    cu.AddBox([xr, -W / 2, -Hh / 2], [xr, W / 2, Hh / 2], priority=10)
    port = fdtd.AddLumpedPort(1, 50, [xs, -1.5, -2.0], [xs, 1.5, 2.0], "z", 1.0, priority=20)
    # mesh
    m = float(os.environ.get("FDTD_RES", "1.0" if n == 1 else "1.2"))
    ylines, zlines = poly_lines(copper, 0)
    mesh.AddLine("x", [-MARGIN, xr - H, xr, xs - H, xs, xs + MARGIN])
    mesh.AddLine("x", np.linspace(xs - H, xs, 4))
    mesh.AddLine("y", [-W / 2 - MARGIN, W / 2 + MARGIN] + list(np.arange(-W / 2 + 2, W / 2, m)))
    mesh.AddLine("z", [-Hh / 2 - MARGIN, Hh / 2 + MARGIN] + list(np.arange(-Hh / 2 + 2, Hh / 2, m)))
    mesh.AddLine("y", [-W / 2, W / 2, -1.5, 1.5])
    mesh.AddLine("z", [-Hh / 2, Hh / 2, -2, 2, -5, 5])
    return finish(fdtd, csx, mesh, port, f"bq{n}_{er}_{scale}_{xs}", m, (90, 0))


# ---------------------------------------------------------------- yagi
def yagi(er, scale=1.0):
    p = dict(G.YAGI_NEC)
    p.update(getattr(G, "YAGI_FDTD_GEOM", {}))
    for k in ("s1", "s2", "sd"):                       # spacing overrides for tuning (mm)
        if os.environ.get("YAGI_" + k.upper()):
            p[k] = float(os.environ["YAGI_" + k.upper()])
    nd = p["nel"] - 2
    xs = [0.0, p["s1"]] + [p["s1"] + p["s2"] + k * p["sd"] for k in range(nd)]
    ls = [p["lr"], p["ld"]] + [p["l1"] + (p["lN"] - p["l1"]) * k / (nd - 1) for k in range(nd)]
    ls = [l * G.FR4_K * scale for l in ls]
    x_rear, x_end, sp, s1 = -18.0, xs[-1] + 8.0, 6.0, p["s1"]
    xf = float(os.environ.get("YAGI_FEED_X", getattr(G, "YAGI_FEED_X", x_rear)))   # coax / port position
    xt0 = float(os.environ.get("YAGI_XT0", G.YAGI_XT0))
    xt1 = s1 - float(os.environ.get("YAGI_XT1_BACK", G.YAGI_XT1_BACK))
    ds = float(os.environ.get("YAGI_DSPSL_W", G.DSPSL_W))
    w, ms = G.TRACE, G.MS_W
    fdtd, csx, mesh, fr4, air, cu = setup(er)
    # board in the xy plane: FR4 z in [0, H]; top copper z=H, bottom copper z=0
    shapes = [box(x_rear, -sp, x_end, sp), box(x_rear, -15, -6, 15)]
    for x, l in zip(xs, ls):
        shapes.append(box(x - G.FINGER / 2, -(l / 2 + 2), x + G.FINGER / 2, l / 2 + 2))
    board = unary_union(shapes)
    add_poly2d(fr4, board, "z", 0, 1, length=H)
    top, bot = [], []
    # feed
    top.append(box(xf + 0.5, -ms / 2, xt0, ms / 2))
    top.append(box(xt0, -ms / 2, xt1, ms / 2).union(
        __import__("shapely.geometry", fromlist=["Polygon"]).Polygon(
            [(xt0, -ms / 2), (xt1, -ds / 2), (xt1, ds / 2), (xt0, ms / 2)])))
    top.append(box(xt1, -ds / 2, s1 + ds / 2, ds / 2))
    from shapely.geometry import Polygon
    bot.append(Polygon([(xf + 0.5, -sp + 0.5), (xt0, -sp + 0.5), (xt1, -ds / 2), (s1 + ds / 2, -ds / 2),
                        (s1 + ds / 2, ds / 2), (xt1, ds / 2), (xt0, sp - 0.5), (xf + 0.5, sp - 0.5)]))
    # elements (track with round caps ~ rectangle 0.6 mm shorter)
    e = 0.6
    bot.append(box(-w / 2, -(ls[0] / 2 - e / 2), w / 2, ls[0] / 2 - e / 2))          # reflector
    top.append(box(s1 - w / 2, -(ls[1] / 2 - e / 2), s1 + w / 2, 0))                # DE top arm (-y)
    bot.append(box(s1 - w / 2, 0, s1 + w / 2, ls[1] / 2 - e / 2))                    # DE bottom arm (+y)
    for x, l in zip(xs[2:], ls[2:]):
        top.append(box(x - w / 2, -(l / 2 - e / 2), x + w / 2, l / 2 - e / 2))
    mode = os.environ.get("YAGI_MODE", "coax")   # coax = the published board; full = old printed balun
    if mode != "full":                 # debug: driven element only
        top = [g for g in top if g.bounds[0] >= s1 - w / 2 - 1e-6 or g.bounds[2] <= s1 + ds / 2 + 1e-6]
        top = [g for g in top if not (g.bounds[0] > s1 + 1)]
        bot = [g for g in bot if g.bounds[2] > 2]
    if mode in ("direct", "coax"):     # dipole arms only, port across the arm gap
        top = [box(s1 - w / 2, -(ls[1] / 2 - e / 2), s1 + w / 2, -0.5),
               box(s1 - w / 2, 0.5, s1 + w / 2, ls[1] / 2 - e / 2)]
        for x, l in zip(xs[2:], ls[2:]):
            top.append(box(x - w / 2, -(l / 2 - e / 2), x + w / 2, l / 2 - e / 2))
        bot = [box(-w / 2, -(ls[0] / 2 - e / 2), w / 2, ls[0] / 2 - e / 2)]   # floating reflector
    if mode == "qw":                   # coax -> lambda/4 parallel-strip transformer -> DE (arms on opposite layers)
        lq = float(os.environ.get("YAGI_QW_L", getattr(G, "YAGI_QW_L", 16.0)))
        xf = s1 - lq
        top = [box(xf, -ds / 2, s1 + ds / 2, ds / 2), box(s1 - w / 2, -(ls[1] / 2 - e / 2), s1 + w / 2, 0)]
        bot = [box(xf, -ds / 2, s1 + ds / 2, ds / 2), box(s1 - w / 2, 0, s1 + w / 2, ls[1] / 2 - e / 2),
               box(-w / 2, -(ls[0] / 2 - e / 2), w / 2, ls[0] / 2 - e / 2)]
        for x, l in zip(xs[2:], ls[2:]):
            top.append(box(x - w / 2, -(l / 2 - e / 2), x + w / 2, l / 2 - e / 2))
        rc = 1.25                      # RG316 shield under the board, soldered to the bottom strip
        cu.AddCylinder([xf + 1.5, 0, -rc], [x_rear - MARGIN, 0, -rc], rc, priority=10)
    if mode == "coax":                 # RG316 shield (2.5 mm) lying on the board along the boom, soldered to the -y arm
        rc = 1.25
        cu.AddCylinder([s1 - w / 2, -1.5, H + rc], [x_rear - MARGIN, -1.5, H + rc], rc, priority=10)
        cu.AddBox([s1 - w / 2, -1.5 - rc, H], [s1 + w / 2, -0.5, H + rc], priority=10)    # solder joint to the arm
    for g in top:
        cu.AddPolygon(np.array(g.exterior.coords[:-1]).T, "z", H, priority=10)
    for g in bot:
        cu.AddPolygon(np.array(g.exterior.coords[:-1]).T, "z", 0, priority=10)
    if mode in ("direct", "coax"):
        port = fdtd.AddLumpedPort(1, 50, [s1 - w / 2, -0.5, H], [s1 + w / 2, 0.5, H], "y", 1.0, priority=20)
    elif mode == "qw":
        port = fdtd.AddLumpedPort(1, 50, [xf, -1.0, 0], [xf + 1.0, 1.0, H], "z", 1.0, priority=20)
    else:
        port = fdtd.AddLumpedPort(1, 50, [xf + 0.5, -ms / 2, 0], [xf + 1.5, ms / 2, H], "z", 1.0, priority=20)
    # mesh: element edges (thirds rule-ish), feed, board
    xl = [x_rear - MARGIN, x_end + MARGIN, x_rear, x_end, xf + 0.5, xf + 1.5, xt0, xt1, s1 + ds / 2]
    for x in xs:
        xl += [x - w / 2, x + w / 2, x]
    yl = [-30 - MARGIN, 30 + MARGIN, -ms / 2, ms / 2, -ds / 2, ds / 2, -sp + 0.5, sp - 0.5, 0]
    for l in ls:
        yl += [-(l / 2 - e / 2), l / 2 - e / 2]
    if mode in ("direct", "coax"):
        yl += [-0.5, 0.5, -1.5 - 1.25, -1.5 + 1.25]
    if mode == "qw":
        xl += [xf, xf + 1.0]
        yl += [-1.0, 1.0, -1.25, 1.25]
    mesh.AddLine("x", xl)
    mesh.AddLine("y", yl)
    mesh.AddLine("z", [-MARGIN, MARGIN, 0, H] + list(np.linspace(0, H, 4)))
    yr = float(os.environ.get("YAGI_RES", "1.0"))   # mesh refinement factor (<1 = finer)
    for d, r in (("x", 2.0 * yr), ("y", 1.5 * yr), ("z", 5.0 * yr)):
        clean_lines(mesh, d, 0.25)
        mesh.SmoothMeshLines(d, r, 1.4)
    # boresight +x: theta=90, phi=0
    return finish(fdtd, csx, mesh, port, f"yagi_{er}_{scale}", 1.0, (90, 0))


if __name__ == "__main__":
    which = sys.argv[1]
    er = float(sys.argv[2]) if len(sys.argv) > 2 else 4.4
    # default scale = the factor used on the published boards
    sc = float(sys.argv[3]) if len(sys.argv) > 3 else (G.YAGI_FDTD if which == "yagi" else G.BQ_FDTD)
    if which != "yagi":
        os.environ.setdefault("FDTD_STANDOFF", "%g" % (G.DBQ_STANDOFF if which == "dbiquad" else G.BQ_STANDOFF))
    r = {"biquad": lambda: biquad(1, er, sc), "dbiquad": lambda: biquad(2, er, sc), "yagi": lambda: yagi(er, sc)}[which]()
    band = (r["f"] >= 2.40e9) & (r["f"] <= 2.4835e9)
    i0 = int(np.argmin(r["s11"]))
    print(f"RESULT {which} er={er} scale={sc}: S11 worst in band {r['s11'][band].max():.1f} dB, "
          f"min {r['s11'][i0]:.1f} dB @ {r['f'][i0] / 1e6:.0f} MHz")
    for f, g, d, e in r["gain"]:
        print(f"  {f / 1e6:.0f} MHz: gain {g:.2f} dBi (directivity {d:.2f}, efficiency {e * 100:.0f}%)")
    np.savez(os.path.join(os.path.dirname(os.path.abspath(__file__)), f"fdtd_{which}_{er}_{sc}_{os.environ.get('FDTD_STANDOFF', '10')}.npz"),
             f=r["f"], s11=r["s11"], zin=r["zin"])
