#!/usr/bin/env python3
"""Plot openEMS (FDTD, FR4 modelled) S11 of the three published antennas -> ../s11.png,
and write the numbers to fdtd_results.csv (npz files are not committed).
Run after:  python3 fdtd.py {yagi,biquad,dbiquad} {4.2,4.4,4.7}"""
import csv
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
ANT = [("yagi", "0.89_10", "Yagi 10 el."),
       ("biquad", "0.91_15", "Biquad (15 mm standoff)"),
       ("dbiquad", "0.91_10", "Double biquad (10 mm standoff)")]
ERS = [("4.4", "-", "FR4 er 4.4"), ("4.2", "--", "er 4.2"), ("4.7", ":", "er 4.7")]


def load(w, er, tag):
    p = os.path.join(HERE, "fdtd_%s_%s_%s.npz" % (w, er, tag))
    if not os.path.exists(p):
        return None
    d = np.load(p)
    return d["f"] / 1e6, d["s11"], d["zin"]  # s11 already in dB


def main():
    fig, axs = plt.subplots(1, 3, figsize=(15, 4.6), sharey=True)
    rows = []
    for ax, (w, tag, title) in zip(axs, ANT):
        ax.axvspan(2400, 2484, color="0.9")
        for er, ls, lab in ERS:
            r = load(w, er, tag)
            if r is None:
                continue
            f, s, z = r
            band = (f >= 2400) & (f <= 2484)
            worst = s[band].max()
            ax.plot(f, s, ls, color="C0", label="%s (worst %.1f dB)" % (lab, worst))
            for fi, si, zi in zip(f, s, z):
                rows.append([w, er, "%.1f" % fi, "%.2f" % si, "%.2f" % zi.real, "%.2f" % zi.imag])
        ax.axhline(-10, color="r", lw=0.8)
        ax.set_title(title)
        ax.set_xlim(2200, 2700)
        ax.set_ylim(-30, 0)
        ax.set_xlabel("MHz")
        ax.grid(alpha=0.4)
        ax.legend(fontsize=8, loc="lower left")
    axs[0].set_ylabel("S11, dB")
    fig.suptitle("openEMS FDTD, FR4 1.6 mm modelled (tan d 0.02); grey = WiFi ch. 1-13")
    fig.tight_layout()
    fig.savefig(os.path.join(HERE, "..", "s11.png"), dpi=110)
    with open(os.path.join(HERE, "fdtd_results.csv"), "w", newline="") as fh:
        cw = csv.writer(fh)
        cw.writerow(["antenna", "er", "MHz", "S11_dB", "R_ohm", "X_ohm"])
        cw.writerows(rows)


if __name__ == "__main__":
    main()
