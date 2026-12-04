"""Side view of the biquad / double biquad assembly (not to scale in width)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
f, a = plt.subplots(figsize=(8, 4.2))
cu, fr = "#d4a032", "#2f7d4f"
a.add_patch(Rectangle((0, 0), 1.6, 60, color=fr)); a.add_patch(Rectangle((1.6, 0), 0.25, 60, color=cu))
a.add_patch(Rectangle((-0.25, 0), 0.25, 60, color=cu))
a.add_patch(Rectangle((11.85, 12), 1.6, 36, color=fr)); a.add_patch(Rectangle((13.45, 12), 0.25, 36, color=cu))
for y in (14, 46):
    a.add_patch(Rectangle((1.85, y - 1.5), 10, 3, color="0.75"))
a.plot([-14, 13.7], [30.6, 30.6], color="k", lw=4, solid_capstyle="butt")
a.plot([13.7, 14.6], [30.6, 31.8], color="k", lw=1.5); a.plot([13.7, 14.6], [30.6, 29.2], color="0.4", lw=2)
a.annotate("", (1.85, 52), (11.85, 52), arrowprops=dict(arrowstyle="<->"))
a.text(6.85, 53.5, "10 mm nylon M3", ha="center")
a.annotate("", (1.85, 6), (13.7, 6), arrowprops=dict(arrowstyle="<->"))
a.text(7.8, 2.0, "copper to copper ~11.6-12 mm", ha="center")
a.text(-0.5, 62, "REFLECTOR\n(copper both sides)", ha="center", va="bottom")
a.text(15, 44, "RADIATOR\n(copper FRONT)", ha="left", va="bottom")
a.text(-13.5, 33, "coax RG316\n(RP-SMA male\nto router)", va="bottom")
a.text(1.9, 27.2, "shield soldered\nto reflector ring", fontsize=8, va="top")
a.text(15, 33, "shield -> SHIELD pad\ncore -> CORE pad", fontsize=8)
a.annotate("beam", (30, 30.6), (21, 22), arrowprops=dict(arrowstyle="->", lw=2), fontsize=11)
a.set_xlim(-15, 32); a.set_ylim(-1, 72); a.axis("off")
f.tight_layout(); f.savefig("../biquad-assembly.png", dpi=130)
