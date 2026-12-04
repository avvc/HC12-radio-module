---
name: pcb-antenna-design
description: Design, simulate (NEC2 + openEMS FDTD with FR4) and produce JLCPCB-ready KiCad boards for printed antennas (Yagi, biquad, double biquad, dipoles) and other RF PCBs in this repository. Use when the user asks for a new PCB antenna, a change to the WiFi antennas, re-verification of antenna dimensions, or when the antenna/RF toolchain (KiCad 7 python API, nec2c, openEMS) must be installed in a fresh cloud container.
---

# PCB antenna design workflow (KiCad + NEC2 + openEMS)

> ქართულად მოკლედ: ეს ფაილი აღწერს, რა ინსტრუმენტები დავაყენეთ, როგორ, და რა თანმიმდევრობით
> ვაპროექტებთ და ვამოწმებთ ბეჭდურ ანტენებს, რომ შემდეგ სესიაში ყველაფრის თავიდან გაკეთება აღარ
> დაგვჭირდეს. მთავარი წესი: **NEC2 მხოლოდ საწყისი პროექტისთვისაა; შეკვეთამდე ყოველი ანტენა
> openEMS-ით (FR4-ის ჩათვლით) უნდა შემოწმდეს.**

## 0. Golden rules (learned the hard way)

1. **NEC2 is not enough for PCB antennas.** NEC2 (thin wires in free space) was 7–9 % off in
   frequency for traces on FR4 fingers, and it cannot model a printed balun/feed. Every design
   MUST be verified in openEMS with the FR4 board, the real copper shapes and the real feed
   before anything is published "ready to order".
2. **FR4 shortening on narrow fingers is larger than a 2-D quasi-static estimate suggests.**
   A 3 mm trace on a 6 mm wide 1.6 mm FR4 finger: 2-D solver said k = 0.925; full-wave FDTD
   gave k ≈ 0.86–0.89. Always derive the final scale from FDTD, never from the 2-D number.
3. **Model the feed region as built** (pads, gaps, coax hole). NEC's ideal 4 mm gap source
   moved the biquad resonance by ~3 %.
4. **Mesh convergence**: openEMS resonance rises with finer mesh (biquad: h=1.0 mm 2280 MHz,
   0.5 mm 2350, 0.35 mm 2360). Tune at h ≈ 0.6 mm, confirm at h ≈ 0.45 mm, expect +0.5–1 %.
5. **Acceptance criterion**: S11 ≤ −10 dB over 2400–2484 MHz (WiFi ch 1–13, EU/GE) *with FR4*,
   efficiency > 85 %, gain at boresight reported from NF2FF (directivity × Prad/P_acc).
6. Use stock mechanical parts: nylon standoffs exist in 10/12/15/20 mm — tune the spacing to a
   stock length, not to an arbitrary number.
7. Never publish "do-not-order" designs silently; if verification fails, put a warning in the
   README on `main` until fixed.

## 1. Tool installation (fresh Ubuntu 24.04 cloud container)

All of this took ~25 min the first time; scratch paths are under the session scratchpad
(`$S`). Re-run in order.

```bash
S=<scratchpad>            # e.g. /tmp/claude-0/.../scratchpad
# --- KiCad 7 (Ubuntu repo; provides pcbnew python module + kicad-cli 7.0.x)
apt-get update -qq
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
    kicad kicad-symbols kicad-footprints
kicad-cli version                       # 7.0.11 was used

# --- NEC2 (thin-wire MoM) for quick design/optimisation
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq nec2c

# --- python packages (pip copies must shadow broken dist-packages ones)
pip install -q shapely scipy
pip install -q --ignore-installed matplotlib h5py

# --- openEMS (FDTD) from source  (needs the user's OK for cmake/make in this harness)
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq build-essential cmake libhdf5-dev \
    libvtk9-dev libboost-all-dev libcgal-dev libtinyxml-dev python3-dev python3-numpy \
    cython3 python3-setuptools
cd $S && git clone -q --recursive --depth 1 https://github.com/thliebig/openEMS-Project.git
cd openEMS-Project && mkdir -p build && cd build
cmake .. -DCMAKE_INSTALL_PREFIX=$S/opt/openEMS -DBUILD_APPCSXCAD=NO
make -j$(nproc)                         # installs into $S/opt/openEMS (~10 min on 4 cores)
O=$S/opt/openEMS; export CSXCAD_INSTALL_PATH=$O OPENEMS_INSTALL_PATH=$O
pip install -q cython setuptools
(cd $S/openEMS-Project/CSXCAD/python  && pip install -q .)
(cd $S/openEMS-Project/openEMS/python && pip install -q .)
cd / && LD_LIBRARY_PATH=$O/lib python3 -c "import CSXCAD, openEMS; print('ok')"
```

Every FDTD run needs: `export LD_LIBRARY_PATH=$O/lib TMPDIR=$S` (TMPDIR: openEMS writes
GBs of field dumps; keep them on the scratch disk, `cleanup=True` removes them).

Versions that worked: Ubuntu 24.04, KiCad 7.0.11, nec2c 1.3, openEMS master (2026),
numpy 2.2, shapely 2.2, scipy 1.18, matplotlib 3.11, h5py 3.16.

Permissions note: the harness classifier blocked `cmake` until the user approved it in chat;
Claude cannot write `.claude/settings.json` to grant itself permissions — the user must do that.

## 2. Repository layout

| Path | What |
|---|---|
| `hardware/tools/gen_wifi_antennas.py` | single source of geometry: constants, `yagi()`, `bq_paths()`, `radiator()`, `reflector()`, KiCad `Board` helper, DRC, gerbers/drill zip (`fab()`) |
| `hardware/tools/publish_wifi.py` | copies boards/docs/plots into `main:WiFi-2.4GHz-antennas/{Yagi-10el,Biquad,Double-Biquad,sim}` |
| `hardware/wifi-antennas/release/*.md` | Georgian per-antenna README (specs, dimensions, BOM, assembly) |
| `hardware/wifi-antennas/sim/nec.py`, `yagi.py`, `bq.py` | NEC2 models + Nelder–Mead optimiser |
| `hardware/wifi-antennas/sim/fdtd.py` | openEMS verification (imports geometry from the generator) |
| `hardware/wifi-antennas/sim/dipcheck.py` | NEC2 ↔ openEMS cross-check on a plain strip dipole (agree within 0.6 %) |
| `hardware/wifi-antennas/sim/plots.py` | S11 / pattern plots |

Branches: develop on the session branch, publish finished files to `main` through a worktree
(`git worktree add $S/main-wt main`), run `publish_wifi.py`, commit, push.

## 3. Design flow

1. **Start in NEC2** (`nec.py`): strip width w ↔ wire radius w/4. Optimise in free space
   (Nelder–Mead). Run nec2c with `cwd=tempdir` (long paths break it), always add `PT -1` and an
   `RP` card or there is no usable output; parse the block after "ANTENNA INPUT PARAMETERS".
2. **Move to PCB**: multiply lengths by an FR4 factor (first guess 0.88 for 3 mm on 6 mm
   fingers), draw with `gen_wifi_antennas.py`.
3. **Verify/tune in openEMS** (`fdtd.py`):
   ```bash
   cd hardware/wifi-antennas/sim
   FDTD_RES=0.6 FDTD_STANDOFF=14 python3 fdtd.py biquad 4.4 0.91   # which er scale
   ```
   Defaults of `python3 fdtd.py <which> <er>` equal the published boards
   (scale from `G.BQ_FDTD` / `G.YAGI_FDTD`, standoff 15 mm biquad / 10 mm double biquad).
   - env: `FDTD_RES` (biquad mesh mm), `FDTD_STANDOFF` (nylon standoff mm), `FDTD_MARGIN`
     (air+PML, 100 mm — less makes PML overlap the Yagi), `YAGI_RES` (Yagi mesh factor,
     0.6 = fine check, ~10 M cells, ~40 min), `YAGI_MODE=coax|direct|full|feedonly|qw`
     (`coax` = published board; `full` = old printed balun; `qw` = rejected λ/4 transformer),
     `YAGI_S1/S2/SD` spacing overrides.
   - npz name `fdtd_{which}_{er}_{scale}_{standoff or 10}.npz`; scale is printed as a python
     float (`0.9`, not `0.90`) — format with `float()` when loading in shell helpers.
   - `fdtd_s11.py` plots the published three (er 4.2/4.4/4.7) into `../s11.png` and writes
     `fdtd_results.csv` (committed; npz files are not).
   - output line `RESULT ...` + gains at 2400/2442/2484 MHz; `.npz` with f, s11, zin (gitignored).
   - Sweep scale first (resonance), then reflector spacing / feed (resistance). Biquad: larger
     standoff → higher R (10 mm: 30 Ω, 14 mm: 50 Ω, 18 mm: 75 Ω).
   - Runtime: 2.7–3.4 M cells ≈ 4–6 min on 4 threads.
   - Pitfalls fixed in fdtd.py: near-duplicate mesh lines collapse the time step
     (`clean_lines(min_gap=0.25)`); NF2FF must use `read_cached=False` when frequencies change;
     staircased 45° traces need h ≤ 0.6 mm.
4. **Acceptance:** S11 ≤ −10 dB over 2400–2484 MHz at er 4.4 on a mesh-converged run
   (re-run one finer mesh — resonance moves *up* slightly with a finer mesh), then check
   er 4.2 and 4.7 and publish the worst case honestly.
5. **Write the tuned numbers back** into the generator constants (the generator is the single
   source of truth for both KiCad and FDTD), regenerate, re-run FDTD on the regenerated geometry.

## 4. KiCad 7 python API pitfalls (pcbnew)

- Footprint pads: call `pad.SetPos0()` *and* `pad.SetPosition()`, else pads land at the origin.
- Zones: use `zone.SetLayerSet(LSET)`; `SetLayer` alone put zones on the wrong layer.
- NPTH holes are not knocked out of zones by the v7 filler here → add rule-area keepouts
  around each NPTH (`Board.keepout()`).
- Run DRC via `pcbnew.WriteDRCReport`; require 0 errors / 0 unconnected before publishing.
- Fab: `kicad-cli pcb export gerbers --subtract-soldermask --no-x2` + `export drill
  --format excellon --excellon-separate-th`, zip → upload to JLCPCB (FR4 1.6 mm, HASL or ENIG,
  1 oz, any colour; "remove order number" optional).

## 5. Antenna-specific notes (WiFi 2.4 GHz, current repo)

- Channels: centre = 2407 + 5n MHz; ch 1–13 occupy 2401–2483 MHz (20 MHz wide).
- Connector: router antennas are **RP-SMA**; the antennas use an RP-SMA male pigtail (cut an
  RP-SMA male–male RG316 cable in half) or an edge RP-SMA jack → screws straight onto the router
  or via an RP-SMA extension cable. RG316 loss ≈ 1.2 dB/m at 2.4 GHz — keep it short.
- Biquad / double biquad: copper on the front face of the radiator, nylon standoffs to the
  reflector board, coax through the plated hole in the reflector (shield → reflector ring and
  SHIELD pad, centre → CORE pad).
- Biquad (published): side 25.51 mm (NEC × 0.925 × `BQ_FDTD`=0.91), standoff **15 mm**
  → S11 ≤ −15.4 dB (er 4.4), −16.0 / −14.6 dB (er 4.2 / 4.7), 9.6–9.8 dBi, eff ~97 %.
- Double biquad: side 25.76 mm, standoff **10 mm** → ≤ −16.1 dB, −16.7 / −15.4 dB, 11.0–11.4 dBi.
- Yagi 10 el. (published): coax (RG316) soldered **directly** across a 1 mm gap at the driven
  element (SHIELD / CORE pads), shield runs back along the boom on the top layer (symmetry
  plane → FDTD with the shield modelled: −0.1…−0.2 dB only), cable-tie holes; reflector on
  B.Cu, **floating**. Spacings R→DE 32 mm, DE→D1 18 mm, directors as NEC, lengths
  NEC × 0.925 × `YAGI_FDTD`=0.89. Board 284 × 53 mm. Fine mesh: S11 ≤ −12.1 dB, 12.2–12.9 dBi;
  er 4.2: −11.7 dB; er 4.7: −9.9 dB at 2484 MHz.
- Yagi lessons (do not repeat):
  - The printed microstrip → tapered-ground → DSPSL balun with the reflector tied to ground
    made a common-mode resonance (ground + reflector + one DE arm): SWR ~3 whatever was tuned.
  - A λ/4 DSPSL transformer to lift the low DE resistance (10-el. Yagi DE R ≈ 25–35 Ω) was too
    narrowband (≤ −7 dB in band) — rejected; instead DE spacings were tuned so R ≈ 30–35 Ω,
    which already gives ≤ −12 dB.
  - An early "direct" FDTD mode accidentally filtered out the parasitic elements and simulated a
    lone dipole — always print/inspect the element list (count!) before trusting a result.
  - The NEC2 design (ideal centre source) does **not** survive FDTD; the feed must be modelled.

## 6. Reporting to the user

The user writes Georgian; answer in Georgian, state measured/simulated numbers plainly,
say what was not verified, and only call files "ready to order" after FDTD with FR4 passes the
acceptance criterion. Recommend a 6 GHz-capable VNA (LiteVNA / NanoVNA-F V3) to check 2.4 GHz
antennas — NanoVNA-H4 stops at 1.5 GHz.
