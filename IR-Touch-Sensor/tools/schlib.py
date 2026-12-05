"""
schlib.py - tiny KiCad 7 schematic writer used by gen_schematics.py

Places library symbols, draws a short wire stub from every pin and ends it
with a net label, a power symbol or a no-connect flag.  Nets are joined by
name, which keeps the generated sheets readable and easy to review.
"""
import math
import re
import uuid as _uuid

KICAD_SYM = "/usr/share/kicad/symbols"
STUB = 2.54


def uid(*key):
    """Deterministic UUID so regenerating does not churn the git diff."""
    return str(_uuid.uuid5(_uuid.NAMESPACE_URL, "ir-touch/" + "/".join(map(str, key))))


# ----------------------------------------------------------------- library --
def _block(text, start):
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    raise ValueError("unbalanced")


def _find_top(text, name):
    m = re.search(r'\n  \(symbol "%s"' % re.escape(name), text)
    if not m:
        raise KeyError(name)
    return _block(text, m.start() + 1)


_lib_cache = {}


def lib_symbol(lib, name, custom=None):
    """Return a flattened lib_symbols entry named "lib:name" (text) and its pins."""
    key = (lib, name)
    if key in _lib_cache:
        return _lib_cache[key]
    if custom is not None:
        text = open(custom).read()
    else:
        text = open(f"{KICAD_SYM}/{lib}.kicad_sym").read()
    blk = _find_top(text, name)
    m = re.search(r'\(extends "([^"]+)"\)', blk)
    if m:
        parent = m.group(1)
        pblk = _find_top(text, parent)
        fp = re.search(r'\(property "Footprint" "([^"]*)"', blk)
        out = pblk.replace(f'(symbol "{parent}"', f'(symbol "{lib}:{name}"', 1)
        out = out.replace(f'"{parent}_', f'"{name}_')
        out = re.sub(r'\(property "Value" "[^"]*"', f'(property "Value" "{name}"', out, 1)
        if fp:
            out = re.sub(r'\(property "Footprint" "[^"]*"',
                         f'(property "Footprint" "{fp.group(1)}"', out, 1)
    else:
        out = blk.replace(f'(symbol "{name}"', f'(symbol "{lib}:{name}"', 1)
    pins = {}
    for pm in re.finditer(
            r'\(pin (\w+) (\w+)\s*\(at ([-\d.]+) ([-\d.]+) ([-\d.]+)\)\s*\(length ([-\d.]+)\)'
            r'(?:\s*hide)?\s*\(name "([^"]*)".*?\(number "([^"]*)"', out, re.S):
        etype, _, x, y, a, ln, pname, num = pm.groups()
        pins[num] = dict(x=float(x), y=float(y), a=float(a), name=pname, type=etype)
    _lib_cache[key] = (out, pins)
    return out, pins


# --------------------------------------------------------------- schematic --
def fmt(v):
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if s == "-0" else s


class Sheet:
    def __init__(self, project, title, paper="A3", rev="A", comments=()):
        self.project = project
        self.title = title
        self.paper = paper
        self.rev = rev
        self.comments = comments
        self.root = uid(project, "root")
        self.libs = {}
        self.items = []
        self.pwr_n = 0
        self.netpins = {}          # net -> [(ref, pin)]  for self-checks

    # -- helpers
    def _use(self, lib, name, custom=None):
        lid = f"{lib}:{name}"
        if lid not in self.libs:
            self.libs[lid] = lib_symbol(lib, name, custom)
        return lid, self.libs[lid][1]

    def _sym_text(self, lid, ref, value, fp, x, y, rot, pins, ds="", extra_props=(),
                  ref_at=None, val_at=None, hide_ref=False, mirror=None, in_bom=True):
        u = uid(self.project, "sym", ref)
        rx, ry, rj = ref_at
        vx, vy, vj = val_at
        hide = " hide" if hide_ref else ""
        just = lambda j: f" (justify {j})" if j else ""
        t = [f'  (symbol (lib_id "{lid}") (at {fmt(x)} {fmt(y)} {rot}) (unit 1)',
             f'    (in_bom {"yes" if in_bom else "no"}) (on_board yes) (dnp no)',
             f'    (uuid {u})',
             f'    (property "Reference" "{ref}" (at {fmt(rx)} {fmt(ry)} 0)',
             f'      (effects (font (size 1.27 1.27)){just(rj)}{hide}))',
             f'    (property "Value" "{value}" (at {fmt(vx)} {fmt(vy)} 0)',
             f'      (effects (font (size 1.27 1.27)){just(vj)}{hide}))',
             f'    (property "Footprint" "{fp}" (at {fmt(x)} {fmt(y)} 0)',
             f'      (effects (font (size 1.27 1.27)) hide))',
             f'    (property "Datasheet" "{ds}" (at {fmt(x)} {fmt(y)} 0)',
             f'      (effects (font (size 1.27 1.27)) hide))']
        for k, v in extra_props:
            t += [f'    (property "{k}" "{v}" (at {fmt(x)} {fmt(y)} 0)',
                  f'      (effects (font (size 1.27 1.27)) hide))']
        for num in pins:
            t.append(f'    (pin "{num}" (uuid {uid(self.project, "pin", ref, num)}))')
        t += [f'    (instances (project "{self.project}"',
              f'      (path "/{self.root}" (reference "{ref}") (unit 1))))',
              '  )']
        return "\n".join(t)

    @staticmethod
    def _xf(px, py, x, y, rot):
        r = math.radians(rot)
        qx = px * math.cos(r) - py * math.sin(r)
        qy = px * math.sin(r) + py * math.cos(r)
        return round(x + qx, 2), round(y - qy, 2)

    # -- public API
    def part(self, lib, name, ref, value, fp, x, y, conn, rot=0, ds="", custom=None,
             props=(), text_side="tb", in_bom=True):
        """conn: {pin_number: net | 'NC'}; net names starting with '+' or 'GND' are power."""
        lid, pins = self._use(lib, name, custom)
        ys = [p["y"] for p in pins.values()] or [0]
        xs = [p["x"] for p in pins.values()] or [0]
        if text_side == "tb":
            ref_at = (x, y - max(ys) - 2.54, None)
            val_at = (x, y - min(ys) + 2.54, None)
        else:  # right of a small vertical part
            ref_at = (x + 2.54, y - 0.64, "left")
            val_at = (x + 2.54, y + 1.9, "left")
        self.items.append(self._sym_text(lid, ref, value, fp, x, y, rot, pins, ds, props,
                                         ref_at, val_at, in_bom=in_bom))
        missing = set(pins) - set(conn)
        if missing:
            raise ValueError(f"{ref}: pins not assigned {sorted(missing)}")
        for num, net in conn.items():
            p = pins[num]
            px, py = self._xf(p["x"], p["y"], x, y, rot)
            if net == "NC":
                self.items.append(f'  (no_connect (at {fmt(px)} {fmt(py)}) (uuid {uid(self.project, "nc", ref, num)}))')
                continue
            self.netpins.setdefault(net, []).append((ref, num))
            d = (p["a"] + 180 + rot) % 360
            ex = round(px + STUB * math.cos(math.radians(d)), 2)
            ey = round(py - STUB * math.sin(math.radians(d)), 2)
            self.wire(px, py, ex, ey, (ref, num))
            self.netlabel(net, ex, ey, d, (ref, num))

    def wire(self, x1, y1, x2, y2, key):
        self.items.append(f'  (wire (pts (xy {fmt(x1)} {fmt(y1)}) (xy {fmt(x2)} {fmt(y2)})) '
                          f'(stroke (width 0) (type default)) (uuid {uid(self.project, "w", *key, x1, y1, x2, y2)}))')

    def netlabel(self, net, x, y, d, key):
        if net in ("GND", "+5V", "+3V3"):
            self.power(net, x, y, d, key)
            return
        just = "left bottom" if d in (0, 90) else "right bottom"
        self.items.append(f'  (label "{net}" (at {fmt(x)} {fmt(y)} {int(d)}) (fields_autoplaced)\n'
                          f'    (effects (font (size 1.27 1.27)) (justify {just}))\n'
                          f'    (uuid {uid(self.project, "lbl", *key)}))')

    def power(self, net, x, y, d, key, flag=False):
        lid, pins = self._use("power", "PWR_FLAG" if flag else net)
        base = 90 if (flag or net != "GND") else 270
        rot = int((d - base) % 360)
        self.pwr_n += 1
        ref = f"#{'FLG' if flag else 'PWR'}{self.pwr_n:03d}"
        val = "PWR_FLAG" if flag else net
        # value text a little beyond the symbol along d
        tx = x + 5.08 * math.cos(math.radians(d))
        ty = y - 5.08 * math.sin(math.radians(d))
        txt = self._sym_text(lid, ref, val, "", x, y, rot, pins, "", (),
                             (x, y, None), (tx, ty, None), hide_ref=False)
        if rot in (90, 270):   # keep the net name horizontal next to a sideways symbol
            j = "right" if (d == 180) != (rot == 90) else "left"
            txt = txt.replace(f'(property "Value" "{val}" (at {fmt(tx)} {fmt(ty)} 0)\n      (effects (font (size 1.27 1.27)))',
                              f'(property "Value" "{val}" (at {fmt(tx)} {fmt(ty)} 90)\n      (effects (font (size 1.27 1.27)) (justify {j}))')
        self.items.append(txt)
        # hide reference of power symbols
        self.items[-1] = self.items[-1].replace(
            f'(property "Reference" "{ref}" (at {fmt(x)} {fmt(y)} 0)\n      (effects (font (size 1.27 1.27)))',
            f'(property "Reference" "{ref}" (at {fmt(x)} {fmt(y)} 0)\n      (effects (font (size 1.27 1.27)) hide)')

    def pwr_flag(self, net, x, y):
        """PWR_FLAG joined to a power symbol of `net` (marks the net as driven for ERC)."""
        key = ("flag", net, x, y)
        self.wire(x, y, x, y + 2.54, key)
        if net == "GND":
            self.power("PWR_FLAG", x, y, 90, key + ("f",), flag=True)
            self.power(net, x, y + 2.54, 270, key)
        else:
            self.power(net, x, y, 90, key)
            self.power("PWR_FLAG", x, y + 2.54, 270, key + ("f",), flag=True)

    def text(self, s, x, y, size=1.5, bold=False):
        s = s.replace('"', '\\"').replace("\n", "\\n")
        b = " bold" if bold else ""
        self.items.append(f'  (text "{s}" (at {fmt(x)} {fmt(y)} 0)\n'
                          f'    (effects (font (size {size} {size}){b}) (justify left top))\n'
                          f'    (uuid {uid(self.project, "txt", x, y, s[:20])}))')

    def save(self, path, date):
        out = ['(kicad_sch (version 20230121) (generator eeschema)', '',
               f'  (uuid {self.root})', '', f'  (paper "{self.paper}")', '',
               f'  (title_block (title "{self.title}") (date "{date}") (rev "{self.rev}") (company "avvc")']
        for i, c in enumerate(self.comments, 1):
            out[-1] += f' (comment {i} "{c}")'
        out[-1] += ')'
        out += ['', '  (lib_symbols']
        for lid, (txt, _) in sorted(self.libs.items()):
            out.append("    " + txt.replace("\n", "\n  "))
        out += ['  )', '']
        out += self.items
        out += ['', '  (sheet_instances', '    (path "/" (page "1"))', '  )', ')', '']
        open(path, "w").write("\n".join(out))
