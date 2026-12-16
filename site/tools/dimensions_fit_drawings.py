#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Matteo Beretta
# SPDX-License-Identifier: GPL-3.0-or-later
"""The three drawings of the dimensions-and-fit guide, from the generator's own geometry.

    python3 -I site/tools/dimensions_fit_drawings.py <path to hexcalibr-core> [out dir]

Writes img/maps/dimensions-fit_base.svg, _jaws.svg and _threads.svg. Nothing is redrawn by hand:
the script runs hexcalibr-core's suite/tests/dimensions_fit.py with a recorder in place of the mesh,
so every outline is the polygon the 3MF is extruded from, at the place build() puts it on the bed.
Only the callout letters, the caliper jaws and the two dimension lines are added here.

The drawings carry no words (letters and the numbers 104 and 96 only): one file for every language.
Colours are attributes, with currentColor for the lines, so the drawings follow the page's text colour
in light and dark and stay readable without the stylesheet (see maps/pressure-advance.svg).
"""
import math
import os
import sys

AMBER = "#efa00b"
SW = 0.45            # outline width, mm


class Rec:
    """Stands in for suite.mesh.Mesh: keeps the polygons, not the triangles."""
    def __init__(self):
        self.polys = []

    def add(self, poly):
        self.polys.append([(float(x), float(y)) for x, y in poly])
        return self

    def extrude(self, poly, z0, z1):
        return self.add(poly)

    def prism(self, poly, a0, a1, axis="z"):
        return self.add(poly)

    def bounds(self):
        xs = [x for p in self.polys for x, _ in p]
        ys = [y for p in self.polys for _, y in p]
        return (min(xs), min(ys), 0.0), (max(xs), max(ys), 1.0)


def record(core):
    sys.path.insert(0, core)
    from suite.tests import dimensions_fit as D
    D.Mesh = Rec
    D.solid = lambda m, poly, z0, z1, bottom=0.0, top=0.0: m.add(poly)
    # a thread seen from above: the hole you look through (minor diameter) for a nut, the major diameter for the bolt
    D.nut_void = lambda m, t, cx, gap: m.add(D.circle(cx, 0.0, t["d"] / 2 - 5 / 16 * D.SQ3 * t["pitch"] + gap))
    D.bolt_thread = lambda m, t: m.add(D.circle(0.0, 0.0, t["d"] / 2))
    return D


def parts(D, variant):
    """{object name: {volume name: [polygons on the bed]}}, y up."""
    out = {}
    for o in D.build(variant).project.objects:
        px, py = o.position[0], o.position[1]
        out[o.name] = {v.name: [[(x + px, y + py) for x, y in p] for p in v.mesh.polys] for v in o.volumes}
    return out


class Svg:
    def __init__(self, x0, y0, x1, y1, width, name):
        self.box, self.width, self.name = (x0, y0, x1, y1), width, name
        self.defs, self.body, self.n = [], [], 0
        self.ext = [math.inf, math.inf, -math.inf, -math.inf]     # what was drawn, in SVG units

    def grow(self, u, v, r=0.0):
        e = self.ext
        e[0], e[1], e[2], e[3] = min(e[0], u - r), min(e[1], v - r), max(e[2], u + r), max(e[3], v + r)

    def pt(self, x, y):
        u, v = x - self.box[0], self.box[3] - y
        self.grow(u, v, SW)
        return "%.2f %.2f" % (u, v)

    def path(self, polys):
        return " ".join("M" + " L".join(self.pt(x, y) for x, y in p) + " Z" for p in polys)

    def solid(self, layers, holes, cuts=()):
        """Overlapping polygons drawn as one piece: their outlines first, the fills over them, so only
        the outer edge of the union keeps a line. `holes` are cut out with a mask and outlined; `cuts`
        (the stencil digits) are cut out without a line."""
        self.n += 1
        mid = "%s-m%d" % (self.name, self.n)
        w, h = self.box[2] - self.box[0], self.box[3] - self.box[1]
        x0, y0, w, h = -w, -h, 3 * w, 3 * h        # the mask must not clip what lies past the nominal box
        self.defs.append('<mask id="%s" maskUnits="userSpaceOnUse" x="%.2f" y="%.2f" width="%.2f" height="%.2f">'
                         '<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" fill="#fff"/><path fill="#000" d="%s"/></mask>'
                         % (mid, x0, y0, w, h, x0, y0, w, h, self.path(list(holes) + list(cuts))))
        g = ['<g mask="url(#%s)">' % mid]
        for polys, op in layers:
            d = self.path(polys)
            g.append('<path d="%s" fill="none" stroke="currentColor" stroke-width="%.2f" stroke-linejoin="round"/>'
                     % (d, 2 * SW))
            g.append('<path d="%s" fill="%s"%s/>' % (d, AMBER, ' fill-opacity="%s"' % op if op else ""))
        g.append("</g>")
        if holes:
            g.append('<path d="%s" fill="none" stroke="currentColor" stroke-width="%.2f" stroke-linejoin="round"/>'
                     % (self.path(holes), SW))
        self.body.append("".join(g))

    def outline(self, polys, fill="none", opacity=None, width=SW, dash=None):
        self.body.append('<path d="%s" fill="%s"%s stroke="currentColor" stroke-width="%.2f" stroke-linejoin="round"%s/>'
                         % (self.path(polys), fill, ' fill-opacity="%s"' % opacity if opacity else "", width,
                            ' stroke-dasharray="%s"' % dash if dash else ""))

    def line(self, a, b, width=SW):
        self.body.append('<path d="M%s L%s" fill="none" stroke="currentColor" stroke-width="%.2f" stroke-linecap="round"/>'
                         % (self.pt(*a), self.pt(*b), width))

    def letter(self, text, at, to, k=1.0):
        """A callout: a letter in a circle at `at`, a leader to `to`. `k` scales it."""
        r = 3.6 * k
        d = math.hypot(to[0] - at[0], to[1] - at[1])
        start = (at[0] + (to[0] - at[0]) * r / d, at[1] + (to[1] - at[1]) * r / d)
        self.line(start, to, 0.4)
        x, y = self.pt(*at).split()
        self.grow(float(x), float(y), r + 0.3)
        self.body.append('<circle cx="%s" cy="%s" r="%.1f" fill="none" stroke="currentColor" stroke-width="0.45"/>'
                         '<text x="%s" y="%.2f" font-size="%.1f" font-weight="700" text-anchor="middle" '
                         'fill="currentColor">%s</text>' % (x, y, r, x, float(y) + 1.65 * k, 4.6 * k, text))

    def text(self, s, at, size=5.2):
        x, y = self.pt(*at).split()
        self.grow(float(x), float(y) - size * 0.4, size * 0.6 * max(1, len(s)) / 2 + size * 0.4)
        self.body.append('<text x="%s" y="%s" font-size="%.1f" font-weight="700" text-anchor="middle" '
                         'fill="currentColor">%s</text>' % (x, y, size, s))

    def write(self, path, margin=1.0):
        """The viewBox is what was drawn plus a margin, so no callout is ever cut off when the parts grow;
        the nominal box only sets the scale (self.width pixels across it)."""
        x0, y0, x1, y1 = self.ext[0] - margin, self.ext[1] - margin, self.ext[2] + margin, self.ext[3] + margin
        w, h = x1 - x0, y1 - y0
        px = round(self.width * w / (self.box[2] - self.box[0]))
        s = ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" viewBox="%.2f %.2f %.2f %.2f" '
             'font-family="Helvetica,Arial,sans-serif" fill="currentColor">\n<defs>%s</defs>\n%s\n</svg>\n'
             % (px, x0, y0, w, h, "".join(self.defs), "\n".join(self.body)))
        with open(path, "w", encoding="utf-8") as f:
            f.write(s)
        print("%s: %d bytes" % (path, len(s)))


def draw_truss(s, truss, dx=0.0, dy=0.0):
    mv = lambda ps: [[(x + dx, y + dy) for x, y in p] for p in ps]
    s.solid([(mv(truss["labels"]), ".8"), (mv(truss["truss"]), None)], mv(truss["windows"]), mv(truss["label text"]))


def base(D, out):
    p = parts(D, "base")
    s = Svg(-66, -68, 66, 68, 520, "df-base")
    draw_truss(s, p["measuring truss"])
    lad = p["fit ladder"]
    s.solid([(lad["labels"], ".8"), (lad["ladder"] + lad["dovetails"], None)], lad["holes"], lad["label text"])
    key = p["key"]
    s.solid([(key["key"], None)], key["socket"])
    s.outline(key["peg"], fill=AMBER)
    # callouts: where things are, read off the recorded polygons
    c = lambda ps: (sum(x for q in ps for x, _ in q) / sum(len(q) for q in ps),
                    sum(y for q in ps for _, y in q) / sum(len(q) for q in ps))
    truss_pads = p["measuring truss"]["truss"][:3]
    top = max(truss_pads, key=lambda q: c([q])[1])
    tx, ty = c([top])
    s.letter("A", (tx + 26, ty + 2), (tx + 9.5, ty + 1))
    tab2 = min(p["measuring truss"]["labels"], key=lambda q: c([q])[0])
    bx, by = c([tab2])
    s.letter("B", (bx - 13, by + 9), (bx - 4.5, by + 3))
    px_, py_ = c(key["peg"])
    s.letter("C", (px_ + 13.5, py_ + 3), (px_ + 3.2, py_ + 0.7))
    sx, sy = c([key["socket"][0]])
    s.letter("D", (sx + 15, sy - 1), (sx + 4.5, sy))
    holes = sorted(lad["holes"], key=lambda q: c([q])[0])
    hx, hy = c([holes[-1]])
    s.letter("E", (hx + 14.5, hy + 5), (hx + 3.6, hy + 1.2))
    tails = sorted(lad["dovetails"], key=lambda q: c([q])[0])
    ax, ay = c([tails[0]])
    s.letter("F", (ax - 13.5, ay + 5.5), (ax - 3.6, ay + 1.5))
    lx0 = min(x for x, _ in lad["labels"][0])
    ly = c(lad["labels"])[1]
    s.letter("G", (lx0 - 9.5, ly - 3), (lx0 - 0.6, ly - 3))
    s.write(os.path.join(out, "dimensions-fit_base.svg"))


def jaws(D, out):
    """Side 1 twice: the outside jaws on the outer pad faces (104), the inside jaws on the far walls of the
    two windows (96). Jaw positions come from the definition, not from the picture."""
    d = D.load_definition()
    t = d["truss"]
    p = parts(D, "base")["measuring truss"]
    pads = p["truss"][:3]
    cy = min(sum(y for _, y in q) / len(q) for q in pads)            # the two pads of side 1
    half_out = (t["centres"] + t["pad"]) / 2                          # 52: outer faces, 104 apart
    half_in = (t["centres"] + t["window"]) / 2                        # 48: far window walls, 96 apart
    assert abs(2 * half_out - 104) < 1e-9 and abs(2 * half_in - 96) < 1e-9
    W = 132.0
    s = Svg(-68, -82, 66 + W, 66, 760, "df-jaws")
    for k, dx in enumerate((0.0, W)):
        draw_truss(s, p, dx)
        if k == 0:
            yb = cy - 21.0                                            # beam under the part, jaws pointing up
            beam = [(dx - half_out - 7, yb - 5), (dx + half_out + 7, yb - 5), (dx + half_out + 7, yb), (dx - half_out - 7, yb)]
            left = [(dx - half_out - 7, yb), (dx - half_out, yb), (dx - half_out, cy + 4.5), (dx - half_out - 2.2, cy + 4.5), (dx - half_out - 7, cy - 6)]
            right = [(2 * dx - x, y) for x, y in left]
            s.outline([beam, left, right], fill="currentColor", opacity=".4")
            yd = yb - 12.0
            for sx in (-1, 1):
                s.line((dx + sx * half_out, yb - 7), (dx + sx * half_out, yd - 2), 0.3)
            s.line((dx - half_out, yd), (dx + half_out, yd), 0.4)
            for sx in (-1, 1):
                s.line((dx + sx * half_out, yd), (dx + sx * (half_out - 2.4), yd + 1.3), 0.4)
                s.line((dx + sx * half_out, yd), (dx + sx * (half_out - 2.4), yd - 1.3), 0.4)
            s.text("104", (dx, yd - 8.5), 7.5)
            s.letter("A", (dx - half_out - 6, cy + 20), (dx - half_out - 1.5, cy + 3), 1.5)
        else:
            yb = cy + 14.0                                            # beam over the bar, blades pointing down
            beam = [(dx - half_in - 4, yb), (dx + half_in + 4, yb), (dx + half_in + 4, yb + 5), (dx - half_in - 4, yb + 5)]
            left = [(dx - half_in, yb), (dx - half_in, cy - 4.0), (dx - half_in + 2.2, cy - 2.0), (dx - half_in + 4.4, yb)]
            right = [(2 * dx - x, y) for x, y in left]
            s.outline([beam, left, right], fill="currentColor", opacity=".4")
            yd = cy - 33.0
            for sx in (-1, 1):
                s.line((dx + sx * half_in, cy - 12.5), (dx + sx * half_in, yd - 2), 0.3)
            s.line((dx - half_in, yd), (dx + half_in, yd), 0.4)
            for sx in (-1, 1):
                s.line((dx + sx * half_in, yd), (dx + sx * (half_in - 2.4), yd + 1.3), 0.4)
                s.line((dx + sx * half_in, yd), (dx + sx * (half_in - 2.4), yd - 1.3), 0.4)
            s.text("96", (dx, yd - 8.5), 7.5)
            s.letter("B", (dx - half_in - 12, cy + 30), (dx - half_in + 1.5, cy + 16.5), 1.5)
    s.write(os.path.join(out, "dimensions-fit_jaws.svg"))


def threads(D, out):
    p = parts(D, "thread-M8")
    strip, bolt = p["M8 nuts"], p["M8 bolt"]
    xs = [x for v in ("nuts and holes", "labels") for q in strip[v] for x, _ in q] + [x for q in bolt["head"] for x, _ in q]
    ys = [y for v in ("nuts and holes", "labels") for q in strip[v] for _, y in q]
    s = Svg(min(xs) - 13, min(ys) - 11, max(xs) + 4, max(ys) + 11, 640, "df-threads")
    s.solid([(strip["labels"], ".8"), (strip["nuts and holes"], None)],
            strip["threads"] + strip["M3 holes"], strip["label text"])
    s.solid([(bolt["head"], None)], [])
    s.outline(bolt["thread"], fill=AMBER)
    c = lambda q: (sum(x for x, _ in q) / len(q), sum(y for _, y in q) / len(q))
    nuts = sorted(strip["threads"], key=lambda q: c(q)[0])
    holes = sorted(strip["M3 holes"], key=lambda q: c(q)[0])
    nx, ny = c(nuts[0])
    s.letter("A", (min(xs) - 7, ny - 2), (nx - 3.6, ny - 0.8))
    front = min(strip["labels"], key=lambda q: c(q)[1])
    fy = min(y for _, y in front)
    s.letter("B", (nx - 2, fy - 6), (nx, fy + 1.5))
    hx, hy = c(holes[0])
    s.letter("C", (min(xs) - 7, hy + 4), (hx - 1.6, hy + 0.5))
    back = max(strip["labels"], key=lambda q: c(q)[1])
    by = max(y for _, y in back)
    s.letter("D", (hx + 6, by + 6), (hx + 5, by - 1.5))
    tab = max(strip["labels"], key=lambda q: c(q)[0])
    tx = max(x for x, _ in tab)
    s.letter("E", (tx - 5, by + 6), (tx - 5.5, max(y for _, y in tab) - 0.8))
    bx, byc = c(bolt["head"][0])
    s.letter("F", (bx, fy - 6), (bx, byc - 7.2))
    s.write(os.path.join(out, "dimensions-fit_threads.svg"))


def main(argv):
    if not argv:
        raise SystemExit(__doc__)
    out = argv[1] if len(argv) > 1 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "img", "maps")
    D = record(os.path.abspath(argv[0]))
    base(D, out)
    jaws(D, out)
    threads(D, out)


if __name__ == "__main__":
    main(sys.argv[1:])
