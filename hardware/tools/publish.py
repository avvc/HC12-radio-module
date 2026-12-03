#!/usr/bin/env python3
"""Copy the final board files into a clean delivery folder.

usage: publish.py <target-dir>
Layout:  <target>/README.md, kicad/, JLCPCB/, PDF/
"""
import os
import shutil
import sys

import boardcfg as cfg

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = cfg.PRJ
NAME = cfg.NAME

KICAD_FILES = [NAME + ".kicad_pro", NAME + ".kicad_sch", NAME + ".kicad_pcb", NAME + ".kicad_dru"] + \
    [s + ".kicad_sch" for s in cfg.SHEETS] + ["sym-lib-table", "fp-lib-table"]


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
    files = ["bom-jlcpcb.csv", "cpl-jlcpcb.csv"]
    if cfg.VARIANT != "single_rf":   # the RF-only board is not fully routed: no gerbers yet
        files.insert(0, NAME + "-gerbers.zip")
    for f in files:
        shutil.copy2(os.path.join(prod, f), jd)
    pd = os.path.join(target, "PDF")
    os.makedirs(pd)
    for f in sorted(os.listdir(os.path.join(PRJ, "docs"))):
        shutil.copy2(os.path.join(PRJ, "docs", f), pd)
    shutil.copy2(os.path.join(PRJ, "DELIVERY_README.md"), os.path.join(target, "README.md"))
    print("published to", target)


if __name__ == "__main__":
    main(sys.argv[1])
