#!/usr/bin/env python3
"""Quasi-static 2D field solver for microstrip coupled lines (finite differences).

Used to size the PWR/SWR meter coupler: line impedances and backward coupling.
Cross-section: GND plane at y=0, FR4 substrate of height H, zero-thickness strips at y=H.
"""
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spl

E0 = 8.854e-12
C0 = 299792458.0


def cap_matrix(strips, H=1.51, er=4.5, d=0.02, width=24.0, height=10.0, er_on=True, gnd=()):
    """strips: list of (x0, x1) in mm, all at y=H. Returns Maxwell capacitance matrix [F/m]."""
    nx, ny = int(width / d) + 1, int(height / d) + 1
    jh = int(round(H / d))
    eps = np.ones((ny, nx))            # cell permittivity, cell (j,i) between nodes j..j+1
    if er_on:
        eps[:jh, :] = er
    idx = np.arange(nx * ny).reshape(ny, nx)
    xs = np.arange(nx) * d - width / 2
    cond = -np.ones((ny, nx), int)
    cond[0, :] = -2                     # ground
    cond[-1, :] = -2
    cond[:, 0] = -2
    cond[:, -1] = -2
    for k, (a, b) in enumerate(strips):
        sel = (xs >= a - 1e-9) & (xs <= b + 1e-9)
        cond[jh, sel] = k
    for (a, b) in gnd:                 # top-layer ground pour (held at 0 V)
        sel = (xs >= a - 1e-9) & (xs <= b + 1e-9)
        cond[jh, sel] = -2
    rows, cols, vals = [], [], []
    # edge permittivity: average of the two cells adjacent to the edge
    def eps_h(j, i):   # edge between (j,i) and (j,i+1)
        a = eps[j - 1, i] if j > 0 else eps[j, i]
        b = eps[j, i] if j < ny - 1 else eps[j - 1, i]
        return 0.5 * (a + b)

    def eps_v(j, i):   # edge between (j,i) and (j+1,i)
        return eps[j, i]
    for j in range(ny):
        for i in range(nx):
            n = idx[j, i]
            for (jj, ii, e) in ((j, i + 1, eps_h(j, i) if i + 1 < nx else 0), (j + 1, i, eps_v(j, i) if j + 1 < ny else 0)):
                if jj >= ny or ii >= nx:
                    continue
                m = idx[jj, ii]
                rows += [n, n, m, m]
                cols += [n, m, m, n]
                vals += [e, -e, e, -e]
    K = sp.csr_matrix((vals, (rows, cols)), shape=(nx * ny, nx * ny))
    fixed = cond.ravel() != -1
    free = ~fixed
    Kff = K[free][:, free].tocsc()
    Kfx = K[free][:, fixed]
    lu = spl.splu(Kff)
    ns = len(strips)
    Cm = np.zeros((ns, ns))
    cf = cond.ravel()
    for k in range(ns):
        V = np.zeros(nx * ny)
        V[cf == k] = 1.0
        V[free] = lu.solve(-(Kfx @ V[fixed]))
        Q = K @ V
        for m in range(ns):
            Cm[m, k] = Q[cf == m].sum() * E0
    return Cm


def analyse(strips, H=1.51, er=4.5, **kw):
    C = cap_matrix(strips, H, er, **kw)
    Ca = cap_matrix(strips, H, er, er_on=False, **kw)
    L = np.linalg.inv(Ca) / C0 ** 2
    z = [np.sqrt(L[i, i] / C[i, i]) for i in range(len(strips))]
    eeff = [C[i, i] / Ca[i, i] for i in range(len(strips))]
    return C, L, z, eeff


def coupling_db(C, L, i, j, length_mm, f, eeff):
    kc = -C[i, j] / np.sqrt(C[i, i] * C[j, j])
    kl = L[i, j] / np.sqrt(L[i, i] * L[j, j])
    kb = (kc + kl) / 2
    theta = 2 * np.pi * f * np.sqrt(eeff) * length_mm * 1e-3 / C0
    return 20 * np.log10(abs(kb * np.sin(theta))), kc, kl


if __name__ == "__main__":
    import sys
    wm, wc, s, Lc = (float(a) for a in sys.argv[1:5])
    strips = [(-wm / 2, wm / 2), (wm / 2 + s, wm / 2 + s + wc)]
    C, L, z, ee = analyse(strips)
    for f in (145e6, 435e6):
        db, kc, kl = coupling_db(C, L, 0, 1, Lc, f, np.mean(ee))
        print(f"f={f/1e6:.0f}MHz  Zmain={z[0]:.1f}  Zcpl={z[1]:.1f}  kc={kc:.4f} kl={kl:.4f}  C={db:.1f} dB")
