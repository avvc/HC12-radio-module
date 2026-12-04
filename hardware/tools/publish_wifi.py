#!/usr/bin/env python3
"""Assemble the release layout of the WiFi antennas (one folder per antenna) into <dest>."""
import os
import shutil
import sys

SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "wifi-antennas")
LAYOUT = {
    "Yagi-10el": (["yagi-10el"], ["yagi-10el/docs/pattern.png"]),
    "Biquad": (["biquad-radiator", "biquad-reflector"], ["biquad-radiator/docs/pattern.png", "biquad-assembly.png"]),
    "Double-Biquad": (["dbiquad-radiator", "dbiquad-reflector"], ["dbiquad-radiator/docs/pattern.png", "dbiquad-assembly.png"]),
}


def main(dest):
    shutil.rmtree(dest, ignore_errors=True)
    os.makedirs(dest)
    rel = os.path.join(SRC, "release")
    shutil.copy(os.path.join(rel, "README.md"), dest)
    shutil.copy(os.path.join(SRC, "s11.png"), dest)
    shutil.copytree(os.path.join(SRC, "sim"), os.path.join(dest, "sim"),
                    ignore=shutil.ignore_patterns("__pycache__", "*.npy", "*.npz"))
    for folder, (boards, extra) in LAYOUT.items():
        d = os.path.join(dest, folder)
        for sub in ("JLCPCB", "kicad", "images"):
            os.makedirs(os.path.join(d, sub))
        shutil.copy(os.path.join(rel, folder + ".md"), os.path.join(d, "README.md"))
        shutil.copy(os.path.join(SRC, "s11.png"), os.path.join(d, "images"))
        for b in boards:
            shutil.copy(os.path.join(SRC, b, "production", b + "-gerbers.zip"), os.path.join(d, "JLCPCB"))
            for ext in (".kicad_pcb", ".kicad_pro"):
                shutil.copy(os.path.join(SRC, b, b + ext), os.path.join(d, "kicad"))
            for f in os.listdir(os.path.join(SRC, b, "docs")):
                if f.startswith(b):
                    shutil.copy(os.path.join(SRC, b, "docs", f), os.path.join(d, "images"))
        for e in extra:
            shutil.copy(os.path.join(SRC, e), os.path.join(d, "images"))


if __name__ == "__main__":
    main(sys.argv[1])
