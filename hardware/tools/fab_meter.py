#!/usr/bin/env python3
"""PWR/SWR meter: JLCPCB fabrication + assembly outputs and documentation.

Writes into hardware/pwr-swr-meter/:
  production/gerbers/, production/pwr-swr-meter-gerbers.zip   (2 layers, 1.6 mm, Excellon drill)
  production/bom-jlcpcb.csv, production/cpl-jlcpcb.csv
  docs/schematic.pdf, docs/board-*.png
"""
import csv
import os
import shutil
import subprocess
import xml.etree.ElementTree as ET
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "pwr-swr-meter"
PRJ = os.path.join(HERE, "..", NAME)
PCB = os.path.join(PRJ, NAME + ".kicad_pcb")
SCH = os.path.join(PRJ, NAME + ".kicad_sch")
OUT = os.path.join(PRJ, "production")
DOCS = os.path.join(PRJ, "docs")

# board copper / not components / hand-soldered (through-hole, panel parts, the C3 module)
SKIP_PREFIX = ("H", "DC", "CT", "A")
HAND = {"J1", "J101", "J102", "J301", "J401", "J402", "J403", "J404", "RV301"}

# (value, footprint) -> LCSC basic/extended part numbers (check stock in the JLCPCB BOM tool)
LCSC = {
    ("100nF", "C_0603_1608Metric"): "C14663",
    ("1uF", "C_0603_1608Metric"): "C15849",
    ("10nF", "C_0603_1608Metric"): "C57112",
    ("10uF", "C_0805_2012Metric"): "C15850",
    ("22uF", "C_0805_2012Metric"): "C45783",
    ("10k", "R_0603_1608Metric"): "C25804",
    ("100k", "R_0603_1608Metric"): "C25803",
    ("1k", "R_0603_1608Metric"): "C21190",
    ("1M", "R_0603_1608Metric"): "C22935",
    ("100", "R_0603_1608Metric"): "C22775",
    ("5.1k", "R_0603_1608Metric"): "C23186",
    ("AD8307", "SOIC-8_3.9x4.9mm_P1.27mm"): "C652049",
    ("MCP6002", "SOIC-8_3.9x4.9mm_P1.27mm"): "C7377",
    ("LM339", "SOIC-14_3.9x8.7mm_P1.27mm"): "C7952",
    ("ADS1115", "TSSOP-10_3x3mm_P0.5mm"): "C37593",
    ("ADS1115", "MSOP-10_3x3mm_P0.5mm"): "C37593",
    ("TCA9554", "TSSOP-16_4.4x5mm_P0.65mm"): "C206010",
    ("AP2112K-3.3", "SOT-23-5"): "C51118",
    ("LMR16006", "SOT-23-6"): "C2867291",
    ("AO3400A", "SOT-23"): "C20917",
    ("1N4148", "D_SOD-323"): "C2128",
    ("BAT54C", "SOT-23"): "C181054",
    ("B5819W", "D_SOD-123"): "C8598",
    ("SS36", "D_SMA"): "C2858",
    ("SMAJ28A", "D_SMA"): "C113950",
    ("SMAJ30A", "D_SMA"): "C113951",
    ("SMS7630", "SOD-323"): "C2843972",
}


def run(*args):
    subprocess.run(args, check=True, capture_output=True)


def gerbers():
    gd = os.path.join(OUT, "gerbers")
    shutil.rmtree(gd, ignore_errors=True)
    os.makedirs(gd)
    layers = "F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts"
    run("kicad-cli", "pcb", "export", "gerbers", "--layers", layers, "--subtract-soldermask",
        "--no-x2", "-o", gd + "/", PCB)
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
        val = c.findtext("value")
        fp = c.findtext("footprint").split(":")[1]
        groups.setdefault((val, fp), []).append(ref)
    missing = []
    with open(os.path.join(OUT, "bom-jlcpcb.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC"])
        for (val, fp), refs in sorted(groups.items()):
            code = LCSC.get((val, fp), "")
            if not code:
                missing.append((val, fp))
            w.writerow([val, ",".join(sorted(refs, key=lambda r: (r.rstrip("0123456789"), int(r[len(r.rstrip("0123456789")):] or 0)))), fp, code])
    pos = os.path.join(PRJ, "out", "pos.csv")
    run("kicad-cli", "pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "front",
        "-o", pos, PCB)
    keep = {r for refs in groups.values() for r in refs}
    with open(pos) as fi, open(os.path.join(OUT, "cpl-jlcpcb.csv"), "w", newline="") as fo:
        w = csv.writer(fo)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for row in csv.DictReader(fi):
            if row["Ref"] in keep:
                w.writerow([row["Ref"], row["PosX"] + "mm", row["PosY"] + "mm", "Top", row["Rot"]])
    return len(groups), missing


def docs():
    os.makedirs(DOCS, exist_ok=True)
    run("kicad-cli", "sch", "export", "pdf", "-o", os.path.join(DOCS, "schematic.pdf"), SCH)
    js = os.path.join(HERE, "render_pcb.js")
    for name, layers in (("board-top", "F.Cu,F.SilkS,F.Fab,Edge.Cuts"),
                         ("board-bottom-gnd", "B.Cu,B.SilkS,Edge.Cuts"),
                         ("board-assembly", "F.SilkS,F.Fab,F.CrtYd,Edge.Cuts")):
        run("node", js, PCB, os.path.join(DOCS, name + ".png"), layers, "1600")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    z = gerbers()
    g, missing = bom_cpl()
    docs()
    print(f"gerbers -> {z}; BOM {g} lines; no LCSC number for: {missing}")
