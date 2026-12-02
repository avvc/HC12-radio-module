#!/usr/bin/env python3
"""JLCPCB fabrication + assembly outputs.

Writes into hardware/sa818-radio-board/production/:
  gerbers/ + <name>-gerbers.zip   (4 layers, Excellon drill)
  bom-jlcpcb.csv                  (Comment, Designator, Footprint, LCSC)
  cpl-jlcpcb.csv                  (Designator, Mid X, Mid Y, Layer, Rotation)
LCSC numbers are filled only where they were taken from production BOMs of
other boards (kv4p HT, OMOTE, blinkekatze, PiFinder); the rest must be
matched in the JLCPCB BOM tool.
"""
import csv
import os
import shutil
import subprocess
import xml.etree.ElementTree as ET
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.normpath(os.path.join(HERE, "..", "sa818-radio-board"))
NAME = "sa818-radio-board"
PCB = os.path.join(PRJ, NAME + ".kicad_pcb")
OUT = os.path.join(PRJ, "production")

# (value, footprint name) -> LCSC, taken from production BOMs of reference boards
LCSC = {
    ("0", "R_0603_1608Metric"): "C21189",
    ("1.2k", "R_0603_1608Metric"): "C22765",
    ("100", "R_0603_1608Metric"): "C22775",
    ("100k", "R_0603_1608Metric"): "C25803",
    ("10k", "R_0603_1608Metric"): "C25804",
    ("5.1k", "R_0603_1608Metric"): "C26000",
    ("100nF", "C_0603_1608Metric"): "C14663",
    ("100pF", "C_0603_1608Metric"): "C14858",
    ("1uF", "C_0603_1608Metric"): "C15849",
    ("10uF", "C_0805_2012Metric"): "C15850",
    ("22uF", "C_0805_2012Metric"): "C45783",
    ("2.2nF", "C_0603_1608Metric"): "C2168957",
    ("220pF", "C_0603_1608Metric"): "C388907",
    ("LFCN-160+", "Filter_Mini-Circuits_FV1206"): "C879890",
    ("LFCN-490+", "Filter_Mini-Circuits_FV1206"): "C5333288",
    ("TPS63001", "Texas_DRC0010J_ThermalVias"): "C28060",
    ("RED TX VHF", "LED_0603_1608Metric"): "C2286",
    ("RED TX UHF", "LED_0603_1608Metric"): "C2286",
    ("GREEN RX VHF", "LED_0603_1608Metric"): "C72043",
    ("GREEN RX UHF", "LED_0603_1608Metric"): "C72043",
}
# parts that are not assembled by JLCPCB (hand-soldered or not components)
SKIP_PREFIX = ("TP", "H", "DC")
HAND = {"U101", "U201"}  # SA818 modules: not stocked at LCSC, solder by hand


def run(*args):
    subprocess.run(args, check=True, capture_output=True)


def gerbers():
    gd = os.path.join(OUT, "gerbers")
    shutil.rmtree(gd, ignore_errors=True)
    os.makedirs(gd)
    layers = "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts"
    run("kicad-cli", "pcb", "export", "gerbers", "--layers", layers, "--subtract-soldermask",
        "--no-x2", "--use-drill-file-origin", "-o", gd + "/", PCB)
    run("kicad-cli", "pcb", "export", "drill", "--format", "excellon", "--excellon-separate-th",
        "--generate-map", "--map-format", "gerberx2", "-o", gd + "/", PCB)
    z = os.path.join(OUT, NAME + "-gerbers.zip")
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(os.listdir(gd)):
            zf.write(os.path.join(gd, f), f)
    return z


def bom_cpl():
    net = ET.parse(os.path.join(PRJ, "out", "net.xml")).getroot()
    groups = {}
    for c in net.iter("comp"):
        ref = c.get("ref")
        if ref.startswith(SKIP_PREFIX) or ref in HAND:
            continue
        if any(p.get("name") == "dnp" for p in c.iter("property")):
            continue
        val = c.findtext("value")
        fp = c.findtext("footprint").split(":")[1]
        groups.setdefault((val, fp), []).append(ref)
    with open(os.path.join(OUT, "bom-jlcpcb.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC"])
        for (val, fp), refs in sorted(groups.items()):
            w.writerow([val, ",".join(sorted(refs)), fp, LCSC.get((val.split(" ")[0] if val.split(" ")[0] in
                        ("2.2nF", "220pF") else val, fp), "")])
    pos = os.path.join(PRJ, "out", "pos.csv")
    run("kicad-cli", "pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "front",
        "--use-drill-file-origin", "-o", pos, PCB)
    keep = {r for refs in groups.values() for r in refs}
    with open(pos) as fi, open(os.path.join(OUT, "cpl-jlcpcb.csv"), "w", newline="") as fo:
        w = csv.writer(fo)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for row in csv.DictReader(fi):
            if row["Ref"] in keep:
                w.writerow([row["Ref"], row["PosX"] + "mm", row["PosY"] + "mm", "Top", row["Rot"]])
    n_lcsc = sum(1 for (v, f) in groups if LCSC.get((v, f)) or LCSC.get((v.split(" ")[0], f)))
    return len(groups), n_lcsc


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    z = gerbers()
    g, n = bom_cpl()
    print(f"gerbers -> {z}; BOM {g} lines ({n} with LCSC numbers)")
