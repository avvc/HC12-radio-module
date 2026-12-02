#!/usr/bin/env python3
"""Copy the final board files into a clean delivery folder.

usage: publish.py <target-dir>
Layout:  <target>/README.md, kicad/, JLCPCB/, PDF/
"""
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.normpath(os.path.join(HERE, "..", "sa818-radio-board"))
NAME = "sa818-radio-board"

KICAD_FILES = [NAME + ".kicad_pro", NAME + ".kicad_sch", NAME + ".kicad_pcb", NAME + ".kicad_dru",
               "power.kicad_sch", "radio_vhf.kicad_sch", "radio_uhf.kicad_sch", "swr.kicad_sch",
               "control.kicad_sch", "audio.kicad_sch", "ui.kicad_sch", "sym-lib-table", "fp-lib-table"]


def main(target):
    if os.path.exists(target):
        shutil.rmtree(target)
    kd = os.path.join(target, "kicad")
    os.makedirs(kd)
    for f in KICAD_FILES:
        shutil.copy2(os.path.join(PRJ, f), kd)
    shutil.copytree(os.path.join(PRJ, "lib"), os.path.join(kd, "lib"))
    jd = os.path.join(target, "JLCPCB")
    os.makedirs(jd)
    prod = os.path.join(PRJ, "production")
    for f in (NAME + "-gerbers.zip", "bom-jlcpcb.csv", "cpl-jlcpcb.csv"):
        shutil.copy2(os.path.join(prod, f), jd)
    pd = os.path.join(target, "PDF")
    os.makedirs(pd)
    for f in sorted(os.listdir(os.path.join(PRJ, "docs"))):
        shutil.copy2(os.path.join(PRJ, "docs", f), pd)
    shutil.copy2(os.path.join(PRJ, "DELIVERY_README.md"), os.path.join(target, "README.md"))
    print("published to", target)


if __name__ == "__main__":
    main(sys.argv[1])
