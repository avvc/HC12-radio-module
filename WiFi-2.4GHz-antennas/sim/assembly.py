"""Side view of the biquad / double biquad assembly (not to scale in width)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle


def draw(S, out):
    f, a = plt.subplots(figsize=(8, 4.2))
    cu, fr = "#d4a032", "#2f7d4f"
    a.add_patch(Rectangle((0, 0), 1.6, 60, color=fr)); a.add_patch(Rectangle((1.6, 0), 0.25, 60, color=cu))
    a.add_patch(Rectangle((-0.25, 0), 0.25, 60, color=cu))
    a.add_patch(Rectangle(((1.85 + S), 12), 1.6, 36, color=fr)); a.add_patch(Rectangle(((3.45 + S), 12), 0.25, 36, color=cu))
    for y in (14, 46):
        a.add_patch(Rectangle((1.85, y - 1.5), S, 3, color="0.75"))
    a.plot([-14, (3.7 + S)], [30.6, 30.6], color="k", lw=4, solid_capstyle="butt")
    a.plot([(3.7 + S), (4.6 + S)], [30.6, 31.8], color="k", lw=1.5); a.plot([(3.7 + S), (4.6 + S)], [30.6, 29.2], color="0.4", lw=2)
    a.annotate("", (1.85, 52), ((1.85 + S), 52), arrowprops=dict(arrowstyle="<->"))
    a.text(1.85 + S / 2, 53.5, f"{S:g} mm nylon M3 standoff", ha="center")
    a.annotate("", (1.85, 6), ((3.7 + S), 6), arrowprops=dict(arrowstyle="<->"))
    a.text(2.8 + S / 2, 2.0, f"copper to copper ~{S + 1.6:.1f} mm", ha="center")
    a.text(-0.5, 62, "REFLECTOR\n(copper both sides)", ha="center", va="bottom")
    a.text(5 + S, 44, "RADIATOR\n(copper FRONT)", ha="left", va="bottom")
    a.text(-13.5, 33, "coax RG316\n(RP-SMA male\nto router)", va="bottom")
    a.text(1.9, 27.2, "shield soldered\nto reflector ring", fontsize=8, va="top")
    a.text(5 + S, 33, "shield -> SHIELD pad\ncore -> CORE pad", fontsize=8)
    a.annotate("beam", (20 + S, 30.6), (11 + S, 22), arrowprops=dict(arrowstyle="->", lw=2), fontsize=11)
    a.set_xlim(-15, 22 + S); a.set_ylim(-1, 72); a.axis("off")
    f.tight_layout(); f.savefig(out, dpi=130)


if __name__ == "__main__":
    import os, sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
    import gen_wifi_antennas as G
    draw(G.BQ_STANDOFF, "../biquad-assembly.png")
    draw(G.DBQ_STANDOFF, "../dbiquad-assembly.png")
