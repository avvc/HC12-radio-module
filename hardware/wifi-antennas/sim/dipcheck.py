"""Cross-check NEC2 vs openEMS on a plain 3 mm strip dipole in free space (grid aligned)."""
import math, os, sys, tempfile
import numpy as np
from CSXCAD import ContinuousStructure
from openEMS import openEMS
from openEMS.physical_constants import C0
from nec import Model, parse
L, W, GAP = 57.0, 3.0, 1.0
m = Model(); t = m.wire((0, -L/2/1000, 0), (0, L/2/1000, 0), W/4/1000, seg=57); m.ex = (t[0], 29)
F, Z, _ = parse(m.run((2.2e9, 2.7e9, 26)))
i = np.argmin(abs(Z.imag)); print("NEC2   : X=0 at %.0f MHz, R=%.1f" % (F[i], Z[i].real))
fd = openEMS(NrTS=60000, EndCriteria=1e-5); fd.SetGaussExcite(2.45e9, 0.55e9); fd.SetBoundaryCond(["PML_8"]*6)
csx = ContinuousStructure(); fd.SetCSX(csx); mesh = csx.GetGrid(); mesh.SetDeltaUnit(1e-3)
cu = csx.AddMetal("cu"); cu.AddBox([-W/2, -L/2, 0], [W/2, -GAP/2, 0], priority=10); cu.AddBox([-W/2, GAP/2, 0], [W/2, L/2, 0], priority=10)
port = fd.AddLumpedPort(1, 50, [-W/2, -GAP/2, 0], [W/2, GAP/2, 0], "y", 1.0, priority=5)
h = float(sys.argv[1]) if len(sys.argv) > 1 else 0.5
mesh.AddLine("x", [-80, 80, -W/2, W/2] + list(np.arange(-W/2, W/2+1e-9, h)))
mesh.AddLine("y", [-100, 100, -L/2, L/2, -GAP/2, GAP/2] + list(np.arange(-L/2, L/2+1e-9, h)))
mesh.AddLine("z", [-80, 80, 0] + list(np.arange(-3, 3.01, h)))
mesh.SmoothMeshLines("all", C0/3e9/1e-3/20, 1.4)
p = os.path.join(tempfile.gettempdir(), "dip"); fd.Run(p, cleanup=True, verbose=0, numThreads=4)
f = np.linspace(2.2e9, 2.7e9, 101); port.CalcPort(p, f); z = port.uf_tot/port.if_tot
i = np.argmin(abs(z.imag)); print("openEMS: X=0 at %.0f MHz, R=%.1f (h=%.2f)" % (f[i]/1e6, z[i].real, h))
