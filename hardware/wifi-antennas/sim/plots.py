"""S11 and radiation pattern plots for the three antennas (NEC2, free space)."""
import json, os, re
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from bq import biquad
from yagi import build
from nec import parse, s11
from pat import pattern

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
p = json.load(open("yagi_p.json"))
models = {
    "yagi-10el": ("Yagi 10 el.", lambda: build(p)[0]),
    "biquad": ("Biquad", lambda: biquad(0.0303, 0.0116, 1, R=(0.12, 0.12), g=0.004)),
    "dbiquad": ("Double biquad", lambda: biquad(0.0306, 0.0116, 2, R=(0.235, 0.13), g=0.004)),
}
summary = {}
fig, ax = plt.subplots(figsize=(7, 3.6))
for key, (label, mk) in models.items():
    F, Z, G = parse(mk().run((2.30e9, 2.60e9, 31)))
    s = s11(Z)
    ax.plot(F, s, lw=2, label=label)
    band = (F >= 2400) & (F <= 2484)
    az, el = pattern(mk())
    summary[key] = dict(s11_worst=round(float(s[band].max()), 1), gain=round(float(np.mean(np.array(G)[band])), 1),
                        fb=round(float(az[0] - az[180]), 1))
    fp, axp = plt.subplots(1, 2, subplot_kw=dict(projection="polar"), figsize=(8, 4))
    names = ("V (vertical)", "H (horizontal)") if key == "yagi-10el" else ("H (horizontal)", "V (vertical)")
    for a, g, t in ((axp[0], az, names[0]), (axp[1], el, names[1])):
        ang = np.radians(np.arange(len(g)))
        if a is axp[1]:
            ang = np.radians(np.arange(len(g)) - 90)
        a.plot(ang, np.maximum(g, -30), lw=2)
        a.set_rlim(-30, max(g) + 2)
        a.set_theta_zero_location("E")
        a.set_title(f"{label}: {t}", fontsize=10)
    fp.tight_layout()
    d = os.path.join(OUT, key if key == "yagi-10el" else key + "-radiator", "docs")
    fp.savefig(os.path.join(d, "pattern.png"), dpi=130)
ax.axvspan(2400, 2484, color="0.9")
ax.axhline(-10, color="0.5", ls="--", lw=1)
ax.set_xlabel("MHz"); ax.set_ylabel("S11, dB"); ax.set_ylim(-35, 0); ax.grid(alpha=.3); ax.legend()
fig.tight_layout(); fig.savefig(os.path.join(OUT, "s11.png"), dpi=130)
json.dump(summary, open("summary.json", "w"), indent=1)
print(summary)
