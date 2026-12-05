#!/usr/bin/env python3
"""
make_outputs.py - netlist check, BOMs per variant and PDF/PNG exports.

  python3 tools/gen_schematics.py && python3 tools/make_outputs.py

Needs kicad-cli (KiCad 7) and pdftoppm (poppler-utils).
"""
import csv
import os
import re
import subprocess
import sys
from collections import OrderedDict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
K = os.path.join(ROOT, "kicad")
PDF = os.path.join(ROOT, "PDF")
BOM = os.path.join(ROOT, "BOM")
TMP = "/tmp/ir-touch"
PROJECTS = ["segment-5mm", "segment-10mm", "controller"]


def run(*a, cwd=None):
    subprocess.run(a, cwd=cwd, check=True, stdout=subprocess.DEVNULL)


def netlist(p):
    out = f"{TMP}/{p}.net"
    run("kicad-cli", "sch", "export", "netlist", "-o", out, f"{p}.kicad_sch", cwd=f"{K}/{p}")
    t = open(out).read()
    comps = OrderedDict()
    for m in re.finditer(r'\(comp \(ref "([^"]+)"\)(.*?)\(sheetpath', t, re.S):
        ref, body = m.groups()
        val = re.search(r'\(value "([^"]*)"\)', body).group(1)
        fp = re.search(r'\(footprint "([^"]*)"\)', body)
        fields = dict(re.findall(r'\(field \(name "([^"]+)"\) "([^"]*)"\)', body))
        comps[ref] = dict(value=val, fp=fp.group(1) if fp else "", **fields)
    nets = {}
    i = t.index("(nets")
    for b in re.split(r'\n\s*\(net ', t[i:])[1:]:
        n = re.search(r'\(name "([^"]*)"\)', b).group(1)
        nets[n] = re.findall(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', b)
    return comps, nets


def check(p, nets):
    bad = [n for n, nodes in nets.items() if len(nodes) < 2 and not n.startswith("unconnected-")]
    if bad:
        sys.exit(f"{p}: single-pin nets {bad}")
    print(f"{p}: {len(nets)} nets, no single-pin nets")


def write_bom(path, rows):
    groups = OrderedDict()
    for ref, c in rows:
        key = (c["value"], c["fp"], c.get("MPN", ""), c.get("LCSC", ""))
        groups.setdefault(key, []).append(ref)
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "Qty", "MPN", "LCSC"])
        for (v, fp, mpn, lcsc), refs in groups.items():
            w.writerow([v, ",".join(refs), fp.split(":")[-1], len(refs), mpn, lcsc])


def main():
    os.makedirs(TMP, exist_ok=True)
    os.makedirs(PDF, exist_ok=True)
    os.makedirs(BOM, exist_ok=True)
    for p in PROJECTS:
        comps, nets = netlist(p)
        check(p, nets)
        real = [(r, c) for r, c in comps.items() if not r.startswith(("#", "H", "TP"))]
        if p.startswith("segment"):
            for var in ("E", "R"):
                rows = []
                for r, c in real:
                    if r.startswith("OP"):
                        c = dict(c, value=c[var], MPN=c[var],
                                 LCSC="C2843576" if var == "R" else "")
                        rows.append((r, c))
                    elif c.get("Variant", "ER") in (var, "ER", ""):
                        rows.append((r, c))
                write_bom(f"{BOM}/{p}-variant-{var}.csv", rows)
        else:
            write_bom(f"{BOM}/{p}.csv", real)
        pdf = f"{PDF}/{p}-schematic.pdf"
        run("kicad-cli", "sch", "export", "pdf", "-o", pdf, f"{p}.kicad_sch", cwd=f"{K}/{p}")
        run("pdftoppm", "-r", "110", "-png", "-singlefile", pdf, pdf[:-4])
    print("BOMs ->", sorted(os.listdir(BOM)))


if __name__ == "__main__":
    main()
