import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from kisexp import parse, find, find1, unq
lib, name = sys.argv[1], sys.argv[2]
root = parse(open(f"/usr/share/kicad/symbols/{lib}.kicad_sym").read())[0]
syms = {unq(s[1]): s for s in find(root, "symbol")}
s = syms[name]
ext = find1(s, "extends")
base = syms[unq(ext[1])] if ext else s
for p in find(base, "property"):
    if unq(p[1]) in ("Footprint", "Description", "ki_description"): print(" ", unq(p[1]), "=", unq(p[2]))
for p in find(s, "property"):
    if unq(p[1]) in ("Footprint",): print("  own", unq(p[1]), "=", unq(p[2]))
for sub in find(base, "symbol"):
    for pin in find(sub, "pin"):
        at = find1(pin, "at"); nm = unq(find1(pin, "name")[1]); num = unq(find1(pin, "number")[1])
        hidden = "hide" in pin
        print(f"  {unq(sub[1])} {num:>4} {nm:<12} {pin[1]:<12} at {at[1:]} {'HIDDEN' if hidden else ''}")
