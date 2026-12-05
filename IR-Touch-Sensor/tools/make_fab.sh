#!/bin/bash
# make_fab.sh <project> - JLCPCB files + renders, using KiCad 9 inside the /opt/kc chroot.
#   JLCPCB/<project>/  gerbers zip, BOM (from BOM/<project>.csv), CPL
#   PDF/<project>-top.png, -bottom.png
set -e
P=$1
ROOT=$(cd "$(dirname "$0")/.." && pwd)
sudo rm -rf /opt/kc/work && sudo cp -r "$ROOT" /opt/kc/work
sudo chroot /opt/kc bash -s <<EOF
set -e
export HOME=/root
cd /work/kicad/$P
rm -rf /tmp/fab && mkdir -p /tmp/fab/g
kicad-cli pcb export gerbers -o /tmp/fab/g/ \
  --layers F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts \
  --subtract-soldermask $P.kicad_pcb >/dev/null
kicad-cli pcb export drill -o /tmp/fab/g/ --format excellon --excellon-separate-th \
  --generate-map --map-format gerberx2 $P.kicad_pcb >/dev/null
kicad-cli pcb export pos -o /tmp/fab/pos.csv --format csv --units mm --side both $P.kicad_pcb >/dev/null
kicad-cli pcb render -o /tmp/fab/top.png --side top --width 1600 --height 900 --quality high $P.kicad_pcb >/dev/null 2>&1 || true
kicad-cli pcb render -o /tmp/fab/bottom.png --side bottom --width 1600 --height 900 --quality high $P.kicad_pcb >/dev/null 2>&1 || true
EOF
OUT="$ROOT/JLCPCB/$P"
rm -rf "$OUT" && mkdir -p "$OUT"
sudo bash -c "cd /opt/kc/tmp/fab/g && zip -q -r '$OUT/$P-gerbers.zip' ."
sudo cp /opt/kc/tmp/fab/pos.csv /tmp/$P-pos.csv
for s in top bottom; do
  [ -f /opt/kc/tmp/fab/$s.png ] && sudo cp /opt/kc/tmp/fab/$s.png "$ROOT/PDF/$P-$s.png"
done
sudo chown -R "$(id -u)" "$OUT" "$ROOT/PDF"
python3 - "$P" "$ROOT" <<'PY'
import csv, sys
p, root = sys.argv[1], sys.argv[2]
rows = list(csv.DictReader(open(f"/tmp/{p}-pos.csv")))
with open(f"{root}/JLCPCB/{p}/{p}-cpl.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
    for r in rows:
        if r["Ref"].startswith(("TP", "H")):
            continue
        w.writerow([r["Ref"], r["PosX"] + "mm", r["PosY"] + "mm",
                    "Top" if r["Side"] == "top" else "Bottom", r["Rot"]])
src = list(csv.DictReader(open(f"{root}/BOM/{p}.csv")))
with open(f"{root}/JLCPCB/{p}/{p}-bom.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
    for r in src:
        w.writerow([r["Comment"], r["Designator"], r["Footprint"], r["LCSC"]])
print(f"{p}: {len(rows)} placements")
PY
ls -la "$OUT"
