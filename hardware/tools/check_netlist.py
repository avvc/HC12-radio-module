#!/usr/bin/env python3
"""Compare KiCad-exported netlist (kicadxml) with the intended nets.json."""
import json
import sys
import xml.etree.ElementTree as ET

xml_path, json_path = sys.argv[1], sys.argv[2]
want = {k: [p for p in v if not p.startswith("#")] for k, v in json.load(open(json_path)).items()}
root = ET.parse(xml_path).getroot()
got = {}
for net in root.iter("net"):
    nodes = sorted(f'{n.get("ref")}.{n.get("pin")}' for n in net.iter("node")
                   if not n.get("ref").startswith("#"))
    if nodes:
        got[net.get("name")] = nodes

universe = {p for v in want.values() for p in v}
got = {k: [p for p in v if p in universe] for k, v in got.items()
       if not k.startswith("unconnected-")}
got = {k: v for k, v in got.items() if v}


def norm(name):
    return name.lstrip("/").split("/")[-1]

want_sets = {frozenset(v): k for k, v in want.items()}
got_sets = {frozenset(v): k for k, v in got.items()}
bad = 0
for s, k in want_sets.items():
    if s not in got_sets:
        # find the kicad nets these pins ended up in
        where = {got_sets[g] for g in got_sets for p in s if p in g}
        print(f"MISMATCH intended {k}: {sorted(s)} -> kicad nets {sorted(where)}")
        bad += 1
    elif norm(got_sets[s]) != k:
        print(f"name differs: {k} vs {got_sets[s]}")
for s, k in got_sets.items():
    if s not in want_sets:
        print(f"EXTRA kicad net {k}: {sorted(s)}")
        bad += 1
comps = root.find("components")
print(f"components: {len(list(comps))}, intended nets: {len(want)}, kicad nets: {len(got)}, problems: {bad}")
sys.exit(1 if bad else 0)
