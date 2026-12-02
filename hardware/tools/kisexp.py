"""Minimal S-expression reader/writer for KiCad files."""
import re

_tok = re.compile(r'\s*(?:(\()|(\))|("(?:[^"\\]|\\.)*")|([^\s()"]+))')


def parse(text):
    """Parse KiCad s-expression text into nested lists. Strings keep quotes."""
    stack, cur = [], []
    pos = 0
    while True:
        m = _tok.match(text, pos)
        if not m or m.end() == pos:
            break
        pos = m.end()
        if m.group(1):
            stack.append(cur)
            cur = []
        elif m.group(2):
            done = cur
            cur = stack.pop()
            cur.append(done)
        else:
            cur.append(m.group(3) or m.group(4))
    return cur


def dump(node, indent=0):
    """Serialise nested lists back to text, preserving element order."""
    if not isinstance(node, list):
        return node
    if all(not isinstance(x, list) for x in node):
        return "(" + " ".join(node) + ")"
    pad = "  " * (indent + 1)
    out = "("
    prev_list = False
    for i, x in enumerate(node):
        if isinstance(x, list):
            out += "\n" + pad + dump(x, indent + 1)
            prev_list = True
        else:
            out += (("\n" + pad) if prev_list else ("" if i == 0 else " ")) + x
    return out + ")"


def unq(s):
    return s[1:-1] if s.startswith('"') else s


def find(node, key):
    return [x for x in node if isinstance(x, list) and x and x[0] == key]


def find1(node, key):
    r = find(node, key)
    return r[0] if r else None
