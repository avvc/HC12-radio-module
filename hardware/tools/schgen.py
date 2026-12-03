"""Tiny KiCad 7 schematic writer.

Parts are placed in rows; every pin gets a short wire stub that ends in a
net label (local or global), a power symbol, or a no-connect flag. This keeps
the generated sheets readable and makes connectivity explicit and checkable.
"""
import math
import uuid

from kisexp import dump
from symlib import library_symbol, symbol_pins, custom_symbols

GRID = 1.27
STUB = 2.54
NS = uuid.UUID("6b1d7f5e-2a51-4f0e-9d7e-5a8f0c3e1b77")

POWER_SYMBOLS = {
    "GND": "power:GND",
    "+3V3": "power:+3V3",
    "+3.3VA": "power:+3.3VA",
    "VBUS": "power:VBUS",
    "+BATT": "power:+BATT",
}

_CUSTOM = custom_symbols()
CUSTOM_LIBS = {"sa818_radio", "pwrswr"}
COMMENT = "SA818 VHF/UHF radio board - "


def uid(*parts):
    return str(uuid.uuid5(NS, "/".join(str(p) for p in parts)))


def snap(v):
    return round(v / GRID) * GRID


def get_symbol(lib_id):
    lib, name = lib_id.split(":")
    if lib in CUSTOM_LIBS:
        import copy
        s = copy.deepcopy(_CUSTOM[name])
        s[1] = '"' + lib_id + '"'
        return s
    return library_symbol(lib_id)


def q(s):
    s = str(s).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    return '"' + s + '"'


class Part:
    def __init__(self, ref, lib_id, value, footprint="", conns=None, dnp=False,
                 fields=None, note=None):
        self.ref, self.lib_id, self.value, self.footprint = ref, lib_id, value, footprint
        self.conns = dict(conns or {})
        self.dnp = dnp
        self.fields = dict(fields or {})
        self.note = note
        self.sym = get_symbol(lib_id)
        self.pins = [p for p in symbol_pins(self.sym)]
        self.x = self.y = 0.0


class Sheet:
    def __init__(self, name, filename, title, page, paper="A3"):
        self.name, self.filename, self.title, self.page, self.paper = name, filename, title, page, paper
        self.blocks = []  # (title, [parts], note)
        self.texts = []

    def block(self, title, parts, note=None):
        self.blocks.append((title, parts, note))

    def parts(self):
        for _, ps, _ in self.blocks:
            yield from ps


def outward(angle):
    """Screen direction pointing away from the symbol for a pin angle."""
    return {0: (-1, 0), 180: (1, 0), 90: (0, 1), 270: (0, -1)}[angle]


def pin_screen(part, px, py):
    return (snap(part.x + px), snap(part.y - py))


def label_len(net, is_global):
    if net in POWER_SYMBOLS:
        return 5.0
    return len(net) * 1.05 + (4.0 if is_global else 1.5)


class Project:
    def __init__(self, name, root_title, date, rev, company=""):
        self.name, self.root_title, self.date, self.rev, self.company = name, root_title, date, rev, company
        self.sheets = []
        self.root_texts = []
        self.root_uuid = uid(name, "root")
        self._pwr = 0
        self._flg = 0

    def add_sheet(self, sheet):
        self.sheets.append(sheet)
        return sheet

    # ------------------------------------------------------------------
    def net_sheets(self):
        m = {}
        for sh in self.sheets:
            for p in sh.parts():
                for n in p.conns.values():
                    if n:
                        m.setdefault(n, set()).add(sh.name)
        return m

    def validate(self):
        errors = []
        refs = {}
        nets = {}
        for sh in self.sheets:
            for p in sh.parts():
                if p.ref in refs:
                    errors.append(f"duplicate ref {p.ref}")
                refs[p.ref] = p
                visible = {pin[0] for pin in p.pins if not pin[6]}
                for num in visible:
                    if num not in p.conns:
                        errors.append(f"{p.ref} pin {num} not assigned")
                for num, net in p.conns.items():
                    if num not in visible:
                        errors.append(f"{p.ref} pin {num} unknown/hidden")
                    if net:
                        nets.setdefault(net, []).append(f"{p.ref}.{num}")
        for net, members in nets.items():
            if len(members) < 2 and not net.startswith("TP_"):
                errors.append(f"net {net} has a single connection {members}")
        return errors, nets

    # ------------------------------------------------------------------
    def layout(self, sheet, gnet):
        """Assign x/y to every part. Returns list of block title texts."""
        W, H = {"A3": (420, 297), "A2": (594, 420), "A4": (297, 210)}[sheet.paper]
        x0, y0, xmax = 15.24, 22.86, W - 15.24
        x, y = x0, y0
        row_h = 0
        texts = []
        for title, parts, note in sheet.blocks:
            # measure parts
            dims = []
            for p in parts:
                l = r = u = d = 0.0
                bx = [0.0]
                by = [0.0]
                for num, nm, et, px, py, ang, hid in p.pins:
                    if hid:
                        continue
                    net = p.conns.get(num)
                    ox, oy = outward(ang)
                    sx, sy = px, -py
                    lab = label_len(net, net in gnet) if net else 1.0
                    ex, ey = sx + ox * (STUB + lab), sy + oy * (STUB + lab)
                    l, r = min(l, ex - 1), max(r, ex + 1)
                    u, d = min(u, ey - 1.5), max(d, ey + 1.5)
                    bx.append(sx)
                    by.append(sy)
                # room for reference/value text
                txt = max(len(p.ref), len(str(p.value))) * 1.05
                if any(pp[5] == 180 and not pp[6] for pp in p.pins):
                    l = min(l, min(bx) - 1)
                    r = max(r, min(bx) + txt + 2)
                else:
                    r = max(r, max(bx) + 3.5 + txt)
                u = min(u, min(by) - 4)
                d = max(d, max(by) + 4)
                dims.append((p, l, r, u, d))
            bw = sum(r - l + 5.08 for _, l, r, _, _ in dims)
            bh = max(d - u for _, _, _, u, d in dims)
            if x + min(bw, xmax - x0) > xmax and x > x0:
                x, y = x0, y + row_h + 10.16
                row_h = 0
            # block title
            texts.append((title, x, y, 2.0))
            nlines = 0
            if note:
                import textwrap
                width_chars = min(150, max(60, int(min(bw, xmax - x) / 1.05)))
                lines = textwrap.wrap(note, width_chars)
                nlines = len(lines)
                texts.append(("\n".join(lines), x, y + 1.6, 1.27))
            cy = y + 5.08 + nlines * 2.2 + (1.27 if note else 0)
            cx = x
            line_h = 0
            start_x = x
            for p, l, r, u, d in dims:
                if cx - l + r > xmax and cx > start_x:
                    cx = start_x
                    cy += line_h + 5.08
                    line_h = 0
                p.x = snap(cx - l)
                p.y = snap(cy - u)
                cx += r - l + 5.08
                line_h = max(line_h, d - u)
            used_w = max(cx - x, 50)
            row_h = max(row_h, cy - y + line_h)
            x += used_w + 7.62
            if cy + line_h > H - 30:
                print(f"WARNING: sheet {sheet.name} overflows ({cy + line_h:.0f} mm)")
        return texts

    # ------------------------------------------------------------------
    def _symbol_instance(self, p, path, ref=None, value=None, lib_id=None, x=None, y=None,
                         rot=0, hide_ref=False, footprint=None, extra_props=None, pins=None,
                         dnp=False, in_bom=True, power_dir=None):
        ref = ref or p.ref
        x = p.x if x is None else x
        y = p.y if y is None else y
        lib_id = lib_id or p.lib_id
        value = p.value if value is None else value
        footprint = p.footprint if footprint is None else footprint
        su = uid(path, ref, lib_id, x, y)
        # property placement
        if p is not None and pins is None:
            vis = [pp for pp in p.pins if not pp[6]]
            xs = [pp[3] for pp in vis] or [0]
            ys = [-pp[4] for pp in vis] or [0]
            has_right = any(pp[5] == 180 for pp in vis)
            side_y = [-pp[4] for pp in vis if pp[5] in (0, 180)]
            if has_right:
                inner_l = min([pp[3] + 2.54 for pp in vis if pp[5] == 0] or [min(xs)])
                top = min(side_y) - 2.54
                bot = max(side_y) + 2.54
                rx, ry, rj = x + inner_l, y + top - 0.8, "left bottom"
                vx, vy, vj = x + inner_l, y + bot + 0.8, "left top"
                if any(pp[5] == 90 for pp in vis):  # bottom pins: keep value clear of them
                    vy = y + max(ys) + 6.5
            else:
                bx = max(max(xs), 1.27) + 1.8
                rx, ry, rj = x + bx, y - 0.9, "left"
                vx, vy, vj = x + bx, y + 1.3, "left"
        else:
            rx, ry, rj, vx, vy, vj = x, y - 2.5, "left", x, y + 3.5, "left"
            if power_dir is not None:
                ox, oy = power_dir
                vx, vy = x + ox * 4.0, y + oy * 4.0
                vj = "left" if ox > 0 else "right" if ox < 0 else "center"
        hide = " hide" if hide_ref else ""
        props = [
            f'(property "Reference" {q(ref)} (at {rx:.2f} {ry:.2f} 0) (effects (font (size 1.27 1.27)) (justify {rj}){hide}))',
            f'(property "Value" {q(value)} (at {vx:.2f} {vy:.2f} 0) (effects (font (size 1.27 1.27))'
            + (f' (justify {vj})' if vj != "center" else "") + '))',
            f'(property "Footprint" {q(footprint)} (at {x:.2f} {y:.2f} 0) (effects (font (size 1.27 1.27)) hide))',
            f'(property "Datasheet" "~" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.27 1.27)) hide))',
        ]
        for k, v in (extra_props or {}).items():
            props.append(f'(property {q(k)} {q(v)} (at {x:.2f} {y:.2f} 0) (effects (font (size 1.27 1.27)) hide))')
        pin_nums = pins if pins is not None else sorted({pp[0] for pp in p.pins})
        pin_txt = " ".join(f'(pin {q(n)} (uuid {uid(su, "pin", n)}))' for n in pin_nums)
        return (
            f'(symbol (lib_id {q(lib_id)}) (at {x:.2f} {y:.2f} {rot}) (unit 1)\n'
            f'  (in_bom {"yes" if in_bom else "no"}) (on_board {"yes" if in_bom else "no"}) (dnp {"yes" if dnp else "no"})\n'
            f'  (uuid {su})\n  ' + "\n  ".join(props) + f'\n  {pin_txt}\n'
            f'  (instances (project {q(self.name)} (path {q(path)} (reference {q(ref)}) (unit 1))))\n)'
        )

    def _power(self, net, x, y, ox, oy, path, lib_cache):
        lib_id = POWER_SYMBOLS[net]
        lib_cache.setdefault(lib_id, get_symbol(lib_id))
        self._pwr += 1
        ref = f"#PWR{self._pwr:03d}"
        if net == "GND":
            rot = {(0, 1): 0, (0, -1): 180, (-1, 0): 270, (1, 0): 90}[(ox, oy)]
        else:
            rot = {(0, -1): 0, (0, 1): 180, (-1, 0): 90, (1, 0): 270}[(ox, oy)]
        return self._symbol_instance(None, path, ref=ref, value=net, lib_id=lib_id, x=x, y=y,
                                     rot=rot, hide_ref=True, footprint="", pins=["1"], in_bom=False,
                                     power_dir=(ox, oy))

    def render_sheet(self, sheet, gnet, path, is_root=False, sheet_entries=""):
        lib_cache = {}
        items = []
        for p in sheet.parts():
            lib_cache.setdefault(p.lib_id, p.sym)
        texts = self.layout(sheet, gnet)
        for p in sheet.parts():
            extra = dict(p.fields)
            items.append(self._symbol_instance(p, path, dnp=p.dnp, extra_props=extra,
                                               hide_ref=p.ref.startswith("#")))
            for num, nm, et, px, py, ang, hid in p.pins:
                if hid:
                    continue
                sx, sy = pin_screen(p, px, py)
                net = p.conns.get(num)
                if not net:
                    items.append(f'(no_connect (at {sx:.2f} {sy:.2f}) (uuid {uid(path, p.ref, num, "nc")}))')
                    continue
                ox, oy = outward(ang)
                ex, ey = snap(sx + ox * STUB), snap(sy + oy * STUB)
                items.append(
                    f'(wire (pts (xy {sx:.2f} {sy:.2f}) (xy {ex:.2f} {ey:.2f})) '
                    f'(stroke (width 0) (type default)) (uuid {uid(path, p.ref, num, "w")}))'
                )
                if net in POWER_SYMBOLS:
                    items.append(self._power(net, ex, ey, ox, oy, path, lib_cache))
                    continue
                ang_l = {(1, 0): 0, (-1, 0): 180, (0, -1): 90, (0, 1): 270}[(ox, oy)]
                just = "left" if ang_l in (0, 90) else "right"
                lu = uid(path, p.ref, num, "lbl")
                if net in gnet:
                    shape = "bidirectional"
                    items.append(
                        f'(global_label {q(net)} (shape {shape}) (at {ex:.2f} {ey:.2f} {ang_l}) (fields_autoplaced)\n'
                        f'  (effects (font (size 1.27 1.27)) (justify {just}))\n  (uuid {lu})\n'
                        f'  (property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at {ex:.2f} {ey:.2f} 0)\n'
                        f'    (effects (font (size 1.27 1.27)) (justify {just}) hide)))'
                    )
                else:
                    items.append(
                        f'(label {q(net)} (at {ex:.2f} {ey:.2f} {ang_l}) (fields_autoplaced)\n'
                        f'  (effects (font (size 1.27 1.27)) (justify {just} bottom))\n  (uuid {lu}))'
                    )
        for i, (t, x, y, size) in enumerate(texts + sheet.texts):
            just = "left bottom" if size >= 1.5 else "left top"
            items.append(
                f'(text {q(t)} (at {x:.2f} {y:.2f} 0)\n  (effects (font (size {size} {size}) '
                f'{"bold" if size >= 2 else ""}) (justify {just}))\n  (uuid {uid(path, "text", i, t[:20])}))'
            )
        libs = "\n".join("    " + dump(s, 2) for s in lib_cache.values())
        tb = (
            f'(title_block (title {q(sheet.title)}) (date {q(self.date)}) (rev {q(self.rev)}) '
            f'(company {q(self.company)}) (comment 1 {q(COMMENT + sheet.name)}))'
        )
        su = self.root_uuid if is_root else uid(self.name, "file", sheet.filename)
        out = (
            f'(kicad_sch (version 20230121) (generator eeschema)\n\n  (uuid {su})\n\n'
            f'  (paper "{sheet.paper}")\n\n  {tb}\n\n  (lib_symbols\n{libs}\n  )\n\n'
            + "\n".join("  " + it.replace("\n", "\n  ") for it in items)
            + ("\n" + sheet_entries if sheet_entries else "")
        )
        if is_root:
            out += '\n  (sheet_instances (path "/" (page "1")))\n'
        out += ")\n"
        return out

    # ------------------------------------------------------------------
    def write(self, outdir, root_sheet):
        import os
        gnet = {n for n, s in self.net_sheets().items() if len(s) > 1}
        # sub sheets
        entries = []
        sx, sy = 25.4, 50.8
        for i, sh in enumerate(self.sheets):
            sheet_uuid = uid(self.name, "sheet", sh.filename)
            path = f"/{self.root_uuid}/{sheet_uuid}"
            text = self.render_sheet(sh, gnet, path)
            with open(os.path.join(outdir, sh.filename), "w") as fh:
                fh.write(text)
            x = sx + (i % 5) * 76.2
            y = sy + (i // 5) * 40.64
            entries.append(
                f'  (sheet (at {x:.2f} {y:.2f}) (size 60.96 25.4) (fields_autoplaced)\n'
                f'    (stroke (width 0.1524) (type solid))\n    (fill (color 0 0 0 0.0000))\n'
                f'    (uuid {sheet_uuid})\n'
                f'    (property "Sheetname" {q(sh.name)} (at {x:.2f} {y - 0.71:.2f} 0)\n'
                f'      (effects (font (size 1.27 1.27)) (justify left bottom)))\n'
                f'    (property "Sheetfile" {q(sh.filename)} (at {x:.2f} {y + 25.99:.2f} 0)\n'
                f'      (effects (font (size 1.27 1.27)) (justify left top)))\n'
                f'    (instances (project {q(self.name)} (path "/{self.root_uuid}" (page "{sh.page}"))))\n  )'
            )
        root_text = self.render_sheet(root_sheet, gnet, f"/{self.root_uuid}", is_root=True,
                                      sheet_entries="\n".join(entries))
        with open(os.path.join(outdir, self.name + ".kicad_sch"), "w") as fh:
            fh.write(root_text)
