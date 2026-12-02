#!/usr/bin/env python3
"""ERC-style checks on a KiCad kicadxml netlist (power drivers, output conflicts, undriven inputs).

PWR_FLAG symbols are not exported to the netlist, so flagged nets are read from nets.json.
"""
import json
import sys
import xml.etree.ElementTree as ET

root = ET.parse(sys.argv[1]).getroot()
flagged = {k for k, v in json.load(open(sys.argv[2])).items() if any(p.startswith("#FLG") for p in v)}
issues = []
for net in root.iter("net"):
    nodes = [(n.get("ref"), n.get("pin"), n.get("pintype") or "") for n in net.iter("node")]
    name = net.get("name")
    short = name.split("/")[-1]
    types = [t for _, _, t in nodes]
    if name.startswith("unconnected-"):
        if not any("no_connect" in t for t in types):
            issues.append(f"pin left open without NC flag: {nodes}")
        continue
    has_driver = any(t.startswith("power_out") for t in types) or short in flagged
    if any(t.startswith("power_in") for t in types) and not has_driver:
        issues.append(f"{name}: power input pins but no power source / PWR_FLAG")
    outs = [n for n in nodes if n[2] == "output"]
    if len(outs) > 1:
        issues.append(f"{name}: several outputs drive the net {outs}")
    if any(t == "input" for t in types) and all(t in ("input", "power_in") for t in types):
        issues.append(f"{name}: inputs only, nothing drives it {nodes}")
print("\n".join(issues) or "ERC-lite: no issues")
sys.exit(1 if issues else 0)
