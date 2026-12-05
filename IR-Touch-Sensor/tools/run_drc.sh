#!/bin/bash
# run_drc.sh <project> - KiCad 9 DRC (with schematic parity) inside the /opt/kc chroot
set -e
P=$1
ROOT=$(cd "$(dirname "$0")/.." && pwd)
sudo rm -rf /opt/kc/work && sudo cp -r "$ROOT" /opt/kc/work
sudo chroot /opt/kc bash -c "cd /work/kicad/$P && HOME=/root kicad-cli pcb drc --schematic-parity --severity-all --format report -o /work/drc-$P.rpt $P.kicad_pcb >/dev/null 2>&1; true"
mkdir -p "$ROOT/ERC"
sudo cp /opt/kc/work/drc-$P.rpt "$ROOT/ERC/drc-$P.rpt" && sudo chown $(id -u) "$ROOT/ERC/drc-$P.rpt"
grep -E "Found|\*\*" "$ROOT/ERC/drc-$P.rpt"
grep -E "^\[" "$ROOT/ERC/drc-$P.rpt" | sed 's/:.*//' | sort | uniq -c | sort -rn
