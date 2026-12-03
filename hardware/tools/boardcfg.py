"""Board variant configuration shared by the PCB tools.

Select with the environment variable SA818_VARIANT = "dual" (default) or "single".
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
VARIANT = os.environ.get("SA818_VARIANT", "dual")

DIRNAME = None
if VARIANT in ("single", "single_rf"):
    NAME = "sa818-single"
    W, H = 85.0, 90.0
    # (tag, sma, coupler, filter2, filter1, module, supply ferrite)
    CHAINS = [("S", "J101", "DC101", "FL102", "FL101", "U101", "FB3")]
    SHEETS = ["power", "radio", "swr", "control", "audio", "ui"]
    FIXED = {
        # RF chain (x = 25) and module
        "J101": (25.0, 2.1, 180),
        "DC101": (25.0, 22.5, 90),
        "FL102": (25.0, 27.0, 90),
        "FL101": (25.0, 31.3, 90),
        "U101": (13.0, 48.85, 90),
        "C104": (6.6, 24.5, 0),
        "FB3": (21.0, 70.5, 0),
        # detectors next to the coupler
        "U301": (15.0, 12.5, 0),
        "U302": (37.0, 14.0, 0),
        # host connector, LEDs
        "J401": (48.0, 5.0, 90),
        "D601": (66.0, 4.5, 0), "D602": (70.0, 4.5, 0),
        # control
        "U405": (38.0, 25.0, 0),           # ADS1115
        "U401": (46.0, 36.0, 0),           # SC16IS752
        "Y401": (46.0, 46.0, 0),
        "U402": (62.0, 30.0, 0),           # TCA9554
        "U403": (60.0, 44.0, 0),           # 74LVC1G123
        "U404": (67.0, 44.0, 0),           # 74LVC1G00
        # power (bottom left)
        "J1": (12.5, 86.2, 0),             # USB-C
        "J2": (28.0, 77.5, 0),             # DC jack
        "U1": (11.0, 75.0, 0),             # BQ25895
        "L1": (18.5, 72.5, 0),
        "J3": (37.5, 85.0, 0),             # battery JST-XH
        "U2": (42.0, 77.0, 0),             # DW01A
        "Q2": (46.0, 77.0, 0),             # FS8205A
        "SW1": (3.0, 70.5, 90),            # power switch on the left edge
        "U3": (36.0, 70.0, 180),           # TPS63001
        "L2": (41.0, 70.0, 90),
        # audio / UI (bottom right)
        "U501": (58.0, 57.0, 0),           # PAM8302
        "U502": (70.0, 57.0, 0),           # TDA1308
        "J502": (75.3, 74.0, 270),         # TRRS jack, right edge
        "SW601": (52.0, 69.0, 0),          # encoder
        "J601": (47.0, 85.0, 0),           # PTT JST
        "J501": (56.5, 85.0, 0),           # speaker JST
        "J503": (66.0, 85.0, 0),           # mic JST
        "H601": (3.5, 3.5, 0), "H602": (81.5, 3.5, 0), "H603": (3.5, 86.5, 0), "H604": (81.5, 86.5, 0),
    }
    REGIONS = {
        "/Power/": (0.5, 64.0, 50.0, 89.5),
        "/Radio/": (0.5, 0.5, 33.0, 68.0),
        "/SWR meter/": (0.5, 0.5, 44.0, 30.0),
        "/Control/": (31.0, 8.0, 84.5, 54.0),
        "/Audio/": (48.0, 50.0, 84.5, 89.5),
        "/UI and mechanics/": (56.0, 0.5, 84.5, 12.0),
        "/UI and mechanics/B": (44.0, 50.0, 84.5, 89.5),
        "ANY": (0.5, 0.5, 84.5, 89.5),
    }
    EDGE_GAPS = [(19.5, 30.5)]     # SMA openings on the top edge (x ranges)
    SMA_REFS = ["J101"]
    if VARIANT == "single_rf":
        # same schematic and placement; only the RF chain and the SWR/PWR meter are routed
        DIRNAME = "sa818-single-rf"
else:
    NAME = "sa818-radio-board"
    W, H = 100.0, 100.0
    CHAINS = [("V", "J101", "DC101", "FL102", "FL101", "U101", "FB3"),
              ("U", "J201", "DC201", "FL202", "FL201", "U201", "FB4")]
    SHEETS = ["power", "radio_vhf", "radio_uhf", "swr", "control", "audio", "ui"]
    FIXED = None   # defined in build_pcb.py
    REGIONS = None
    EDGE_GAPS = [(19.5, 30.5), (82.5, 93.5)]
    SMA_REFS = ["J101", "J201"]

PRJ = os.path.normpath(os.path.join(HERE, "..", DIRNAME or NAME))
PCB = os.path.join(PRJ, NAME + ".kicad_pcb")
PRO = os.path.join(PRJ, NAME + ".kicad_pro")
MODULES = [c[5] for c in CHAINS]
COUPLERS = [c[2] for c in CHAINS]
