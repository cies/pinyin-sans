#!/usr/bin/env python3
"""Make Pinyin Sans 1.100 from the 1.000 TTFs.

    derive-from-1.000.py SRC_TTF_DIR OUT_DIR

  - tone marks with straight instead of round ends, and a slightly wider macron
  - longer tone marks in the light weights, growing upwards from the same low point
  - acute a little to the right and grave a little to the left on i, a, e, o
  - ê/Ê: a blunter circumflex, closer to the letter, with the tone marks on top
  - ǹ, ḿ and their capitals as characters of their own
  - single-storey a and g by default; ss01/ss02 give the double-storey ones

SRC must be version 1.000: running this on its own output would apply it twice.
Needs fontTools and brotli.
"""
import copy, math, os, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables as ot
from fontTools.ttLib.tables.ttProgram import Program
from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphComponent, GlyphCoordinates

TONES = ('macron', 'acute', 'caron', 'grave')
COMB = {'macron': 'uni0304', 'acute': 'acutecomb', 'caron': 'uni030C', 'grave': 'gravecomb'}
# How far a straight end reaches past the centre of the round one, in half stroke
# widths. pi/4 keeps the amount of ink, so the marks do not look longer or shorter.
REACH = math.pi / 4
# Length of the tone marks relative to 1.000, by weight class. The macron has no
# low point to grow from: it gets half of this, spread over both ends.
GROW = {100: 1.22, 200: 1.14, 300: 1.07, 400: 1.03}
# Extra length of the macron, in all weights.
MACRON = 1.12
# Sideways shift of acute (right) and grave (left), relative to the mark's width.
NUDGE = {'i': .21, 'a': .14, 'e': .14, 'o': .14}
NUDGE_ON_HAT = .10  # the same on ê/Ê
# What is taken off the top of acute and grave, relative to their length.
TRIM = .07
# The circumflex of ê/Ê: steepness relative to Plex, and what is left of the space
# between it and the letter (with a minimum, in units).
BLUNT = .58
CLOSER = {'e': (.44, 19), 'E': (.66, 34)}
# Height of the tone marks on that circumflex, in units, relative to the same
# distance as between the dots of ü and the macron above them.
RAISE = {'macron': 12, 'acute': -18, 'grave': -18, 'caron': 0}
# Extra height of the macron above the dots of ü/Ü, in units.
MACRON_ON_DOTS = {'': 16, '.case': 8}
VERSION = '1.100'


# ── contours as [((x, y), on_curve), …] ──

def contours(glyph):
    out, s = [], 0
    for e in glyph.endPtsOfContours:
        out.append([(tuple(glyph.coordinates[i]), glyph.flags[i] & 1) for i in range(s, e + 1)])
        s = e + 1
    return out

def write(font, name, conts):
    g = Glyph()
    g.numberOfContours = len(conts)
    pts = [p for c in conts for p in c]
    g.coordinates = GlyphCoordinates([(round(x), round(y)) for (x, y), _ in pts])
    g.flags = bytearray(on for _, on in pts)
    ends, n = [], -1
    for c in conts:
        n += len(c)
        ends.append(n)
    g.endPtsOfContours = ends
    g.program = Program()
    g.program.fromBytecode(b'')
    adv = font['hmtx'].metrics[name][0]
    font['glyf'].glyphs[name] = g
    g.recalcBounds(font['glyf'])
    font['hmtx'].metrics[name] = (adv, g.xMin)

def tone_index(conts):
    return max(range(len(conts)), key=lambda i: max(p[1] for p, _ in conts[i]))


# ── straight ends ──

def longest_at(cont, n):
    """Where the n longest straight segments start, in contour order."""
    segs = []
    for i, (a, on) in enumerate(cont):
        b, on2 = cont[(i + 1) % len(cont)]
        if on and on2:
            segs.append((math.dist(a, b), i))
    return sorted(i for _, i in sorted(segs, reverse=True)[:n])

def sides(cont, tone):
    """Start indices of the long sides. For the caron: outer left (going up),
    inner left (down), inner right (up), outer right (down)."""
    at = longest_at(cont, 4 if tone == 'caron' else 2)
    if tone == 'caron':
        def is_outer_left(i):
            a, b = cont[i][0], cont[(i + 1) % len(cont)][0]
            return b[1] > a[1] and b[0] < a[0]
        k = next(k for k, i in enumerate(at) if is_outer_left(i))
        at = at[k:] + at[:k]
    return at

def side(cont, i):
    return cont[i][0], cont[(i + 1) % len(cont)][0]

def unit(a, b):
    d = math.dist(a, b)
    return ((b[0] - a[0]) / d, (b[1] - a[1]) / d)

def dot(a, b):
    return a[0] * b[0] + a[1] * b[1]

def meet(p, u, q, v):
    """Where the line p+t·u crosses the line q+s·v."""
    det = u[0] * v[1] - u[1] * v[0]
    t = ((q[0] - p[0]) * v[1] - (q[1] - p[1]) * v[0]) / det
    return (p[0] + t * u[0], p[1] + t * u[1])

def cut(far1, far2, d, across):
    """The two corners of a straight end: far1/far2 are where the two sides stop
    being straight, d points out of the stroke, across is the direction of the cut."""
    n = (-d[1], d[0])
    r = abs(dot((far2[0] - far1[0], far2[1] - far1[1]), n)) / 2
    mid = ((far1[0] + far2[0]) / 2 + d[0] * r * REACH, (far1[1] + far2[1]) / 2 + d[1] * r * REACH)
    return meet(far1, d, mid, across), meet(far2, d, mid, across)

def straight(cont, tone, slant):
    if tone == 'caron':
        s = [side(cont, i) for i in sides(cont, tone)]
        (ol0, ol1), (il0, il1), (ir0, ir1), (or0, or1) = s
        dl, dr = unit(ol0, ol1), unit(ir0, ir1)
        a, b = cut(ol1, il0, dl, (-dl[1], dl[0]))
        c, d = cut(ir1, or0, dr, (-dr[1], dr[0]))
        inner = meet(il0, dl, ir0, dr)
        # a flat foot, like the top of the Plex circumflex
        foot = min(p[1] for p, _ in cont)
        e, f = meet(or1, dr, (0, foot), (1, 0)), meet(ol0, dl, (0, foot), (1, 0))
        pts = [f, a, b, inner, c, d, e]
    else:
        (a0, a1), (b0, b1) = [side(cont, i) for i in sides(cont, tone)]
        d = unit(a0, a1)
        back = (-d[0], -d[1])
        across = (slant, 1) if tone == 'macron' else (-d[1], d[0])
        p, q = cut(a1, b0, d, across)
        r, s = cut(b1, a0, back, across)
        pts = [s, p, q, r]
    return [(p, 1) for p in pts]


# ── longer marks ──

def grow(cont, tone, factor):
    """Lengthen the strokes at their upper ends; the lowest point does not move."""
    cont = list(cont)
    n = len(cont)
    at = sides(cont, tone)
    pts = [p for p, _ in cont]
    def move(first, last, d, by):
        """Shift the end of a stroke: the points from first to last, inclusive."""
        i = first % n
        while True:
            (x, y), on = cont[i]
            cont[i] = ((x + d[0] * by, y + d[1] * by), on)
            if i == last % n:
                break
            i = (i + 1) % n
    def extent(ps, d):
        v = [dot(p, d) for p in ps]
        return max(v) - min(v)
    if tone == 'caron':
        dl, dr = unit(*side(cont, at[0])), unit(*side(cont, at[2]))
        by = (factor - 1) * math.dist(*side(cont, at[0])), (factor - 1) * math.dist(*side(cont, at[3]))
        move(at[0] + 1, at[1], dl, by[0])
        move(at[2] + 1, at[3], dr, by[1])
    else:
        d = unit(*side(cont, at[0]))
        length = extent(pts, d)
        back = (-d[0], -d[1])
        ends = ((at[0] + 1, at[1], d), (at[1] + 1, at[0], back))
        if tone == 'macron':
            for first, last, dd in ends:
                move(first, last, dd, length * ((1 + (factor - 1) / 2) * MACRON - 1) / 2)
        else:
            move(*next(e for e in ends if e[2][1] > 0), length * (factor - 1))
    return cont


def trim(cont):
    """Shorten a straight acute or grave at its upper end."""
    p = [q for q, _ in cont]
    assert len(p) == 4
    if math.dist(p[0], p[1]) < math.dist(p[1], p[2]):
        p = p[1:] + p[:1]
    # now p[0]-p[1] and p[2]-p[3] are the long sides
    if p[1][1] + p[2][1] < p[0][1] + p[3][1]:
        p = p[2:] + p[:2]
    d, by = unit(p[0], p[1]), TRIM * math.dist(p[0], p[1])
    for k in (1, 2):
        p[k] = (p[k][0] - d[0] * by, p[k][1] - d[1] * by)
    return [(q, 1) for q in p]


# ── acute and grave off centre ──

def nudge(font):
    glyf = font['glyf']
    for letter, amount in NUDGE.items():
        for tone, sign in (('acute', 1), ('grave', -1)):
            for name in (letter + tone, letter + tone + '.alt01'):
                if name in glyf.glyphs:
                    c = next(c for c in glyf[name].components if c.glyphName == tone)
                    c.x += sign * round(amount * width(glyf, tone))

def width(glyf, tone):
    return glyf[tone].xMax - glyf[tone].xMin


# ── single-storey a and g ──

def swap_storeys(font, italic):
    """Make the .alt01 forms of a and g the default. The italic a already is
    single-storey, so there only g changes. Returns the swapped pairs."""
    gsub = font['GSUB'].table
    lookups = {}
    for r in gsub.FeatureList.FeatureRecord:
        lookups.setdefault(r.FeatureTag, set()).update(r.Feature.LookupListIndex)
    single = lambda tag: [st.mapping for i in lookups[tag] for st in gsub.LookupList.Lookup[i].SubTable
                          if gsub.LookupList.Lookup[i].LookupType == 1]
    pairs = {}
    for tag in (['ss02'] if italic else ['ss01', 'ss02']):
        for m in single(tag):
            pairs.update({k: v for k, v in m.items() if not k.startswith('alpha')})
    both = {**pairs, **{v: k for k, v in pairs.items()}}
    for table in font['cmap'].tables:
        if table.isUnicode():
            table.cmap = {u: both.get(n, n) for u, n in table.cmap.items()}
    for tag in ('ss01', 'ss02', 'salt', 'aalt'):
        for m in single(tag):
            for k in [k for k in m if k in pairs]:
                m[both[k]] = k
                del m[k]
        for i in lookups[tag]:
            if gsub.LookupList.Lookup[i].LookupType == 3:
                for st in gsub.LookupList.Lookup[i].SubTable:
                    for k in [k for k in st.alternates if k in pairs]:
                        st.alternates[both[k]] = [both.get(n, n) for n in st.alternates.pop(k)]
    for m in single('ordn'):
        for k in [k for k in m if k in pairs]:
            m[both[k]] = m[k]
    for r in font['name'].names:
        if r.nameID in (256, 257):
            r.string = 'double-storey lowercase ' + 'ag'[r.nameID - 256]
    return both


# ── tone marks on the circumflex ──

def outline(cont):
    """Contour as a polygon (curves flattened), for measuring distances."""
    pts = []
    n = len(cont)
    full = []
    for i in range(n):
        (p, on), (q, on2) = cont[i], cont[(i + 1) % n]
        full.append((p, on))
        if not on and not on2:
            full.append((((p[0] + q[0]) / 2, (p[1] + q[1]) / 2), 1))
    n = len(full)
    for i in range(n):
        p, on = full[i]
        if on:
            pts.append(p)
        else:
            a, b = full[i - 1][0], full[(i + 1) % n][0]
            for t in (.25, .5, .75):
                pts.append(tuple((1 - t) ** 2 * a[k] + 2 * t * (1 - t) * p[k] + t * t * b[k] for k in (0, 1)))
    return pts

def seg_dist(p, a, b):
    l = math.dist(a, b)
    if not l:
        return math.dist(p, a)
    t = max(0, min(1, ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / l / l))
    return math.dist(p, (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))

def distance(P, Q):
    return min(min(seg_dist(p, Q[i - 1], Q[i]) for p in P for i in range(len(Q))),
               min(seg_dist(q, P[i - 1], P[i]) for q in Q for i in range(len(P))))

def shift(cont, dx, dy):
    return [((x + dx, y + dy), on) for (x, y), on in cont]

def blunt(cont, slant, letter_top, letter):
    """The Plex circumflex with a wider angle and the same stroke thickness."""
    up = [(x - slant * y, y) for (x, y), _ in cont]  # upright
    y0, y1 = min(p[1] for p in up), max(p[1] for p in up)
    apex = sorted(p for p in up if p[1] > y1 - 3)
    low = sorted(up, key=lambda p: p[1])
    inner = sorted(low[:2])                          # the inner corners of the two ends
    outer = sorted(low[2:4])                         # the outer corners
    mid = next(p for p in up if p not in apex + inner + outer)
    cx = (apex[0][0] + apex[-1][0]) / 2
    flat = (apex[-1][0] - apex[0][0]) / 2
    half = (outer[1][0] - outer[0][0]) / 2
    run, rise = (inner[1][0] - inner[0][0]) / 2, mid[1] - y0
    old = math.atan2(rise, run)
    new = math.atan(BLUNT * rise / run)
    end = (math.dist(inner[0], outer[0]) + math.dist(inner[1], outer[1])) / 2
    thick = (y1 - mid[1]) * math.cos(old) / math.cos(new)
    lean = new * 1.1                                 # the arms taper, so the outside is steeper
    ix = half - end * math.sin(lean)
    share, least = CLOSER[letter]
    foot = letter_top + max(least, share * (y0 - letter_top))
    peak = foot + ix * math.tan(new)
    pts = [(cx + flat, peak + thick), (cx + half, foot + end * math.cos(lean)), (cx + ix, foot), (cx, peak),
           (cx - ix, foot), (cx - half, foot + end * math.cos(lean)), (cx - flat, peak + thick)]
    return [((x + slant * y, y), 1) for x, y in pts]

def add_e(font, slant):
    glyf, hmtx = font['glyf'], font['hmtx'].metrics
    gsub, gpos, gdef = font['GSUB'].table, font['GPOS'].table, font['GDEF'].table
    for base, case, acute, grave in (('ecircumflex', '', 'uni1EBF', 'uni1EC1'), ('Ecircumflex', '.case', 'uni1EBE', 'uni1EC0')):
        hat = next(c for c in glyf[base].components if c.glyphName == 'circumflex' + case)
        own = 'circumflex.e' + case
        font.setGlyphOrder(font.getGlyphOrder() + [own])
        hmtx[own] = (0, 0)
        write(font, own, [blunt(contours(glyf[hat.glyphName])[0], slant, glyf[base[0]].yMax, base[0])])
        gdef.GlyphClassDef.classDefs[own] = 3
        hat.glyphName = own
        glyf[base].recalcBounds(glyf)
        hat_c = shift(contours(glyf[own])[0], hat.x, hat.y)
        top = max(p[1] for p, _ in hat_c)
        apex = [p[0] for p, _ in hat_c if p[1] == top]
        apex = sum(apex) / len(apex)
        # the same room as between the dots of ü and the macron above them
        d = contours(glyf['dieresismacron' + case])
        i = tone_index(d)
        gap = min(distance(outline(d[i]), outline(c)) for j, c in enumerate(d) if j != i)
        for tone in TONES:
            d = contours(glyf['dieresis' + tone + case])
            mark = d[tone_index(d)]
            poly = outline(mark)
            ys, xs = [p[1] for p in poly], [p[0] for p in poly]
            if tone == 'caron':
                cy = min(ys)
                foot = [p[0] for p in poly if p[1] <= cy + 1]
                cx = (min(foot) + max(foot)) / 2
            else:
                cy, cx = (min(ys) + max(ys)) / 2, (min(xs) + max(xs)) / 2
            off = {'acute': 1, 'grave': -1}.get(tone, 0) * NUDGE_ON_HAT * (max(xs) - min(xs))
            place = lambda dy: shift(mark, apex + off + slant * (cy + dy - top) - cx, dy)
            hat_p = outline(hat_c)
            dy = top + 200 - min(ys)
            while (room := distance(outline(place(dy)), hat_p) - gap) > 0 and min(ys) + dy > top - 60:
                dy -= max(1, math.floor(room / math.hypot(1, slant)))  # never past the gap
            dy += RAISE[tone]
            part = 'circumflex%s.tone%s' % (tone, case)
            whole = {'acute': acute, 'grave': grave}.get(tone, base + tone)
            for n in (part, whole):
                if n not in glyf.glyphs:
                    font.setGlyphOrder(font.getGlyphOrder() + [n])
            hmtx[part] = (0, 0)
            write(font, part, [place(dy)])
            g = copy.deepcopy(glyf[base])
            c = GlyphComponent()
            c.glyphName, c.x, c.y, c.flags = part, 0, 0, 0x4
            g.components.append(c)
            glyf.glyphs[whole] = g
            g.recalcBounds(glyf)
            hmtx[whole] = (hmtx[base][0], g.xMin)
            gdef.GlyphClassDef.classDefs[whole] = 1
            if whole not in (acute, grave):
                same_spacing(gpos, base, whole)
            # ê + mark and e + ^ + mark
            plain = base[0]
            st = next(l for l in gsub.LookupList.Lookup if l.LookupType == 4 and 'uni0302' in l.SubTable[0].ligatures).SubTable[0]
            for first, rest in ((base, [COMB[tone]]), (plain, ['uni0302', COMB[tone]])):
                lig = ot.Ligature()
                lig.LigGlyph, lig.Component, lig.CompCount = whole, rest, len(rest) + 1
                st.ligatures.setdefault(first, []).append(lig)

def add_nasals(font):
    """ǹ ḿ Ǹ Ḿ: without these, some programs take the whole letter from another font."""
    glyf, hmtx, gpos = font['glyf'], font['hmtx'].metrics, font['GPOS'].table
    for char, base, mark in (('ǹ', 'n', 'grave'), ('Ǹ', 'N', 'grave.case'), ('ḿ', 'm', 'acute'), ('Ḿ', 'M', 'acute.case')):
        name = 'uni%04X' % ord(char)
        above = next(l.SubTable[0] for l in gpos.LookupList.Lookup
                     if l.LookupType == 4 and mark in l.SubTable[0].MarkCoverage.glyphs)
        a = above.BaseArray.BaseRecord[above.BaseCoverage.glyphs.index(base)].BaseAnchor[0]
        m = above.MarkArray.MarkRecord[above.MarkCoverage.glyphs.index(mark)].MarkAnchor
        g = Glyph()
        g.numberOfContours = -1
        g.components = []
        for n, x, y in ((base, 0, 0), (mark, a.XCoordinate - m.XCoordinate, a.YCoordinate - m.YCoordinate)):
            c = GlyphComponent()
            c.glyphName, c.x, c.y, c.flags = n, x, y, 0x4
            g.components.append(c)
        g.components[0].flags |= 0x200  # USE_MY_METRICS
        font.setGlyphOrder(font.getGlyphOrder() + [name])
        glyf.glyphs[name] = g
        g.recalcBounds(glyf)
        hmtx[name] = (hmtx[base][0], g.xMin)
        font['GDEF'].table.GlyphClassDef.classDefs[name] = 1
        same_spacing(gpos, base, name)
        for table in font['cmap'].tables:
            if table.isUnicode():
                table.cmap[ord(char)] = name

def same_spacing(gpos, like, new):
    """Give `new` the kerning and the lower-mark anchors of `like`."""
    def cover(cov):
        cov.glyphs.append(new)
    for lookup in gpos.LookupList.Lookup:
        for st in lookup.SubTable:
            if lookup.LookupType == 2 and st.Format == 1:
                for ps in st.PairSet:
                    for r in [r for r in ps.PairValueRecord if r.SecondGlyph == like]:
                        r = copy.deepcopy(r)
                        r.SecondGlyph = new
                        ps.PairValueRecord.append(r)
                if like in st.Coverage.glyphs:
                    st.PairSet.append(copy.deepcopy(st.PairSet[st.Coverage.glyphs.index(like)]))
                    cover(st.Coverage)
            elif lookup.LookupType == 2:
                if like in st.Coverage.glyphs:
                    cover(st.Coverage)
                for cd in (st.ClassDef1.classDefs, st.ClassDef2.classDefs):
                    if like in cd:
                        cd[new] = cd[like]
            elif lookup.LookupType == 4 and like in st.BaseCoverage.glyphs:
                st.BaseArray.BaseRecord.append(copy.deepcopy(st.BaseArray.BaseRecord[st.BaseCoverage.glyphs.index(like)]))
                cover(st.BaseCoverage)


def derive(path, out):
    font = TTFont(path)
    for t in ('GSUB', 'GPOS', 'GDEF'):
        font[t].ensureDecompiled(recurse=True)
    slant = math.tan(math.radians(-font['post'].italicAngle))
    glyf = font['glyf']
    factor = GROW.get(font['OS/2'].usWeightClass, 1)
    nudge(font)
    for tone in TONES:
        for name in (tone, tone + '.case', 'dieresis' + tone, 'dieresis' + tone + '.case'):
            cs = contours(glyf[name])
            i = tone_index(cs)
            cs[i] = straight(grow(cs[i], tone, factor), tone, slant)
            write(font, name, cs)
    add_e(font, slant)
    # After add_e, which takes its spacing from the original height.
    for case, up in MACRON_ON_DOTS.items():
        name = 'dieresismacron' + case
        cs = contours(glyf[name])
        i = tone_index(cs)
        cs[i] = shift(cs[i], slant * up, up)
        write(font, name, cs)
    # Last, so that the lower ends stay exactly where everything above put them.
    for tone in ('acute', 'grave'):
        for case in ('', '.case'):
            for name in (tone + case, 'dieresis' + tone + case, 'circumflex' + tone + '.tone' + case):
                cs = contours(glyf[name])
                i = tone_index(cs)
                cs[i] = trim(cs[i])
                write(font, name, cs)
    add_nasals(font)
    # Side bearings of the letters that contain the marks
    for n in font.getGlyphOrder():
        g = glyf[n]
        if g.isComposite():
            g.recalcBounds(glyf)
            font['hmtx'].metrics[n] = (font['hmtx'].metrics[n][0], g.xMin)
    swapped = swap_storeys(font, slant > 0)
    font['head'].fontRevision = float(VERSION)
    for r in font['name'].names:
        if r.nameID in (3, 5):
            r.string = str(r).replace('1.000', VERSION)
        if r.nameID == 10:
            r.string = str(r).replace('round-ended', 'straight-ended')
    font.save(out / 'ttf' / path.name)
    # The default a and g get the plain glyph names. Names live only in post,
    # so nothing else changes.
    font = TTFont(out / 'ttf' / path.name)
    font.setGlyphOrder([swapped.get(n, n) for n in font.getGlyphOrder()])
    font['post'].extraNames, font['post'].mapping = [], {}
    font.save(out / 'ttf' / path.name)
    font.flavor = 'woff2'
    font.save(out / 'woff2' / (path.stem + '.woff2'))
    return path.stem


def main():
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    for d in ('ttf', 'woff2'):
        (out / d).mkdir(parents=True, exist_ok=True)
    paths = sorted(src.glob('*.ttf'))
    for path in paths:
        if 'Version 1.000' not in TTFont(path, lazy=True)['name'].getDebugName(5):
            sys.exit(f'{path} is not version 1.000')
    with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) - 2)) as pool:
        for name in pool.map(derive, paths, [out] * len(paths)):
            print(name)


if __name__ == '__main__':
    main()
