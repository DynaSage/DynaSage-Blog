"""The app's own screen out of an advert. Many apps show nothing else in the stores: a headline, and under it a drawn
phone with the app on it. The screen in that phone is real, and our own pictures show screens on devices of their own
(devices.py), so the phone is found here, its screen cut out along its edges, its round corners filled up and the
camera in it painted over.

Only Pillow, no AI. What is found here goes through the same AI look as every screenshot (run.choose_screens), and
whatever is not clearly a whole, straight, uncovered screen is left alone."""
import io
import math

from PIL import Image, ImageChops, ImageFilter, PngImagePlugin

BANDS = 60              # a line is followed in this many pieces
SHAPES = {"phone": (1.6, 2.45), "window": (0.42, 0.84)}     # height / width
LEAST = {"phone": 440, "window": 900}                       # px wide: a smaller screen looks soft drawn large
MOST = 16_000_000       # px: a picture with more is halved first
TALL, WHOLE = 2.1, 1.77 # height / width of a phone's screen today; from this on a screen can stand as it is
OPEN = 1.5              # so much of a phone that runs out of the picture has to be seen (height / width)


def _turn(im):
    return im.transpose(Image.TRANSPOSE)


def _edge(im):
    """How much every pixel differs from the one two to its left, in the colour that differs the most."""
    r, g, b = ImageChops.difference(im, ImageChops.offset(im, 2, 0)).split()
    d = ImageChops.lighter(ImageChops.lighter(r, g), b)
    d.paste(0, (0, 0, 2, d.height))
    return d


def _stretches(row, least=190, hole=2):
    """The stretches of pieces with an edge in them, holes of up to `hole` pieces allowed: [(first, last, share of it)]."""
    out, start, last, miss, full = [], None, 0, 0, 0
    for i, v in enumerate(list(row) + [0] * (hole + 1)):
        if v >= least:
            if start is None:
                start, full = i, 0
            last, miss = i, 0
            full += 1
        elif start is not None:
            miss += 1
            if miss > hole:
                out.append((start, last, full / (last - start + 1)))
                start, miss = None, 0
    return out


def _lines(d, least, t):
    """Straight lines from top to bottom in a picture of edges: [(x, where it starts, where it ends, how strong it is)], at
    least `least` px long, edges from t on. x is the first column behind the line."""
    w, h = d.size
    data = d.point([255 if v >= t else 0 for v in range(256)]).resize((w, BANDS), Image.BOX).tobytes()
    groups = []             # neighbours are one line
    for x in range(w):
        row = data[x::w]
        if sum(row) < least / h * BANDS * 150:
            continue
        for a, b, share in _stretches(row):
            if share >= 0.8 and (b - a + 1) * h / BANDS >= least:
                mine = next((g for g in groups if x - g[-1][0] <= 1 and min(b, g[-1][2]) > max(a, g[-1][1])), None)
                if mine is None:
                    groups.append(mine := [])
                mine.append((x, a, b, sum(row[a:b + 1])))
    out = []
    for x, a, b, _ in (max(g, key=lambda f: (f[3], -f[0])) for g in groups):        # its strongest column
        x0, x1 = max(0, x - 1), min(w, x + 2)
        three = d.crop((x0, 0, x1, h)).tobytes()
        col = [max(three[i:i + x1 - x0]) for i in range(0, len(three), x1 - x0)]
        a, b = round((a + 0.5) * h / BANDS), round((b + 0.5) * h / BANDS)
        usual = sorted(col[a:b])[(b - a) // 2]
        while a > 0 and sum(v >= t for v in col[max(0, a - 12):a]) >= 8:        # to the very ends of the line
            a -= 1
        while b < h and sum(v >= t for v in col[b:b + 12]) >= 8:
            b += 1
        out.append((x, a, b, usual))
    return out


EYES = {False: (16, 7), True: (28, 12)}


def _seen(d, least, lossy):
    """The lines of a picture of edges, strong and faint ones, each once: [(x, start, end)]. lossy: a JPEG has noise beside every
    strong line: faint copies of it, and its ends look longer than they are."""
    beside = lambda k, l, most: abs(k[0] - l[0]) <= most and min(k[2], l[2]) > max(k[1], l[1])
    strict, kind = EYES[lossy]
    out = _lines(d, least, strict)
    for l in _lines(d, least, kind):
        k = next((i for i, o in enumerate(out) if beside(o, l, 2)), None)
        if k is None:
            out.append(l)
        elif l[2] - l[1] > (1.12 if lossy else 1) * (out[k][2] - out[k][1]):      # a part of it is faint
            out[k] = l
    return sorted(l[:3] for l in out if not (lossy and any(beside(o, l, 9) and o[3] >= 4 * l[3] for o in out)))


def _alike(a, b):
    """Two sizes of round corners that can belong together."""
    return abs(a - b) <= 0.3 * max(a, b) + 9


def _boxes(up, across, size, shape):
    """The rectangles these lines make: [(left, top, right, bottom, radius at the top, at the bottom)]. Corners may be
    round: then the lines end before they meet, all four in the same way. A phone may run out of the picture at the bottom."""
    low, high = SHAPES[shape]
    out = []
    for i, (l, la, lb) in enumerate(up):
        for r, ra, rb in up[i + 1:]:
            w = r - l
            if w < LEAST[shape] or not (_alike(0, (la - ra) / 3) and _alike(0, (lb - rb) / 3)):
                continue
            most = 0.24 * w if shape == "phone" else 0.06 * w
            ends = [(size[1], 0)] if shape == "phone" and min(lb, rb) >= size[1] - 12 else []     # it runs out of the picture
            tops = []
            for y, xa, xb in across:
                left, right = xa - l, r - xb            # how far before the corner the line ends
                if not (-4 <= left <= most and -4 <= right <= most and _alike(left, right)):
                    continue
                for a, b, found in ((la - y, ra - y, tops), (y - lb, y - rb, ends)):
                    if -4 <= a <= most and -4 <= b <= most and max(left - a, right - b) <= 0.3 * max(left, right) + 9:
                        found.append((y, max(left, right, a, b)))
            out += [(l, t, r, e, max(0, a), max(0, b)) for t, a in tops for e, b in ends if (OPEN if e == size[1] else low) <= (e - t) / w <= high]
    return out


def _ground(im, x0, y0, x1, y1):
    """The colour of a small place, as a list of three."""
    return im.crop((x0, y0, max(x0 + 1, x1), max(y0 + 1, y1))).resize((1, 1), Image.BOX).getpixel((0, 0))


def _far(a, b):
    return max(abs(x - y) for x, y in zip(a, b))


def _free(im, edges, box):
    """Nothing stands over the screen's edge: where its line is missing, what is beside it has the colour it has before and after."""
    l, t, r, b, ra, rb = box
    sides = [(im, edges[0], l, -5, t + ra, b - rb), (im, edges[0], r, 3, t + ra, b - rb), (_turn(im), edges[1], t, -5, l + ra, r - ra)]
    if b < im.height:       # a phone that runs out of the picture has no lower edge
        sides.append((sides[2][0], edges[1], b, 3, l + rb, r - rb))
    for pic, edge, x, beside, y, end in sides:
        at, h = min(max(0, x + beside), pic.width - 2), pic.height
        strip = pic.crop((at, 0, at + 2, h)).resize((1, h), Image.BOX).tobytes()
        line = edge.crop((max(0, x - 2), 0, min(pic.width, x + 3), h)).resize((1, h), Image.BOX).tobytes()
        while y < end:
            n = y
            while n < end and not line[n]:
                n += 1
            if n - y >= 6:
                usual = [strip[3 * k:3 * k + 3] for k in (max(0, y - 8), min(h - 1, n + 8))]
                if any(min(_far(strip[3 * k:3 * k + 3], u) for u in usual) > 20 for k in range(y, n)):
                    return False
            y = n + 1
    return True


def _bare_corners(im, box):
    """Round corners show what is round the screen, the phone's frame or the ground: nothing stands over one of them."""
    l, t, r, b, ra, rb = box
    for y, n, sy in ((t, ra, 1), (b - 1, rb, -1)):
        if n < 16:
            continue
        k, seen = max(2, round(n * 0.1)), []
        for x, sx in ((l, 1), (r - 1, -1)):
            at = lambda xa, ya, xb, yb: _ground(im, min(xa, xb), min(ya, yb), max(xa, xb), max(ya, yb))
            seen.append((at(x, y, x + sx * k, y + sy * k), at(x - sx * 5, y + sy * n, x - sx * 3, y + sy * (n + 12)),
                         at(x + sx * n, y - sy * 5, x + sx * (n + 12), y - sy * 3)))
        for (here, beside, over), other in zip(seen, seen[::-1]):
            if min(_far(here, beside), _far(here, over), _far(here, other[0])) > 60:
                return False
    return True


def _inside(box, up):
    """Is this only a part of a screen, a dialog in the middle of it? Then the edges of the screen run on both sides of it."""
    l, t, r, b = box[:4]
    w, h = r - l, b - t
    sides = [[x for x, a, e in up if min(b, e) - max(t, a) > 0.8 * h and near(x)] for near in (
        lambda x: l - 0.6 * w < x < l - 0.085 * w, lambda x: r + 0.085 * w < x < r + 0.6 * w)]
    return any(abs((l - x) - (y - r)) < 0.03 * w for x in sides[0] for y in sides[1])


def _card(b, screen):
    """Is this only a card on a phone's screen: nearly as wide, with round corners, and well inside of it above and below?"""
    w = screen[2] - screen[0]
    sides, ends = (b[0] - screen[0], screen[2] - b[2]), (b[1] - screen[1], screen[3] - b[3])
    return 0 <= min(sides) and max(sides) <= 0.085 * w < min(ends) and min(b[4], b[5]) >= 0.02 * w


def _innermost(outer, boxes, up, across, low, shape="phone"):
    """The screen in the device whose outline is `outer`: the smallest box in it, as the frame is thin, as wide on the left as on
    the right and about as wide above and below. None if an edge of the frame still shows inside of that one. low: where the
    picture ends."""
    w = outer[2] - outer[0]

    def in_it(b):
        m = [b[0] - outer[0], b[1] - outer[1], outer[2] - b[2]] + ([outer[3] - b[3]] if outer[5] or b[3] != outer[3] else [])
        return 0.004 * w <= min(m) and max(m) <= min(0.085 * w, 2.2 * min(m) + 4) and abs(m[0] - m[2]) <= 0.012 * w + 2
    best = min([b for b in boxes if in_it(b)] or [outer], key=lambda b: (b[2] - b[0]) * (b[3] - b[1]))
    l, t, r, b, ra, rb = best
    near = lambda d, most: 3 < d < most * (r - l)
    cards = [x for c in boxes if shape == "phone" and _card(c, best) for x in (c[0], c[2])]      # their sides are no frame
    sides = [[d(x) for x, a, e in up if near(d(x), 0.05) and min(b - rb, e) - max(t + ra, a) > 0.8 * (b - t - ra - rb)
              and all(abs(x - c) > 6 for c in cards)] for d in (lambda x: x - l, lambda x: r - x)]
    thin = [[d for d in s if near(d, 0.027)] for s in sides]
    if shape == "window":       # its title, a list or a scroll bar have such an edge as well, a frame has it on both sides
        return None if any(abs(i - k) <= 3 for i in thin[0] for k in thin[1]) else best
    # a frame's edges are as far in on the left as on the right; above and below its edge is in the middle, unlike a line of the app
    both = any(abs(i - k) <= 4 for i in sides[0] for k in sides[1])
    over = any((near(y - t, 0.04) or b < low and near(b - y, 0.027)) and min(r - ra, e) - max(l + ra, a) > 0.8 * (r - l - 2 * ra)
               and _alike(a - l, r - e) for y, a, e in across)
    return None if both or over or any(thin) else best


def find(im, shape="phone"):
    """Where whole, straight screens are in this picture, the largest first: [(left, top, right, bottom, how round at the top,
    at the bottom)]. One that is only a small part of the picture (a dialog, a phone among many things) is none."""
    edges = _edge(im), _edge(_turn(im))
    return _look(im, edges, shape, False) or _look(im, edges, shape, True)


def _look(im, edges, shape, lossy):
    """The same, with the eyes for a clean picture or for one with the noise of a JPEG."""
    up = _seen(edges[0], 0.55 * LEAST[shape] * SHAPES[shape][0], lossy)
    if len(up) < 2:
        return []
    across = _seen(edges[1], 0.55 * LEAST[shape], lossy)
    edges = [e.point([255 if v >= EYES[lossy][1] else 0 for v in range(256)]) for e in edges]
    large = (lambda b: max(b[3] - b[1], (b[2] - b[0]) * TALL * (b[3] == im.height)) > 0.48 * im.height) if shape == "phone" else (
        lambda b: b[2] - b[0] > 0.5 * im.width)
    boxes = sorted((b for b in _boxes(up, across, im.size, shape) if large(b) and (_alike(b[4], b[5]) or b[3] == im.height)),
                   key=lambda b: (b[0] - b[2]) * (b[3] - b[1]))
    tried, out = [], []
    for outer in boxes:       # the largest first
        w = outer[2] - outer[0]
        if (any(all(-3 <= d <= 0.1 * w for d in (outer[0] - o[0], outer[1] - o[1], o[2] - outer[2], o[3] - outer[3]))
                or shape == "phone" and _card(outer, o) for o in tried)
                or any(min(outer[2], o[2]) > max(outer[0], o[0]) and min(outer[3], o[3]) > max(outer[1], o[1]) for o in out)):
            continue
        tried.append(outer)
        box = _innermost(outer, boxes, up, across, im.height, shape)
        if box and not _inside(box, up) and _free(im, edges, box) and _bare_corners(im, box):
            out.append(box)
        if len(tried) == 8:
            break
    return out


def _fill(s, n, where):
    """One round corner of a screen filled up. n: where the straight edges begin. In a calm corner only the frame goes (all
    that hangs together with the edge of the picture and is not the screen's plain ground), so that a clock close to it stays;
    in front of a picture every row goes on to the edge in the colour it has beside the corner."""
    w, h = s.size
    r = round(n + math.sqrt(5 * n) + 3)
    px, at = s.load(), (lambda i, k: (i if "left" in where else w - 1 - i, k if "top" in where else h - 1 - k))
    rows = [min(w - 2, round(r - math.sqrt(max(0, r * r - (r - k) ** 2))) + 2) for k in range(min(r, h))]
    beside = [px[at(reach + 1, k)] for k, reach in enumerate(rows)]
    usual = sorted(beside, key=sum)[len(rows) // 2]
    if sum(_far(c, usual) < 14 for c in beside) > 0.7 * len(rows):
        frame, todo = set(), [(i, 0) for i in range(rows[0] + 1)] + [(0, k) for k in range(len(rows))]
        while todo:
            p = i, k = todo.pop()
            if p not in frame and 0 <= k < len(rows) and 0 <= i <= rows[k] and _far(px[at(i, k)], usual) > 8:
                frame.add(p)
                todo += [(i + 1, k), (i - 1, k), (i, k + 1), (i, k - 1)]
        for i, k in frame:
            px[at(i, k)] = usual
        return
    for k, reach in enumerate(rows):
        for i in range(reach + 1):
            px[at(i, k)] = beside[k]


def _no_camera(s):
    """The camera (a black dot or pill in the middle of the upper edge) painted over, if it stands on something calm."""
    w, deep = s.width, round(0.15 * s.width)
    for a, b, much in ((0.41, 0.59, 24), (0.31, 0.69, 24), (0.41, 0.59, 9), (0.31, 0.69, 9)):       # a dot, a pill; on a dark ground
        x0, x1, edge = round(a * w), round(b * w), max(2, round(0.012 * w))
        zone = s.crop((x0, 0, x1, deep))
        left, right = (zone.crop(c).resize((1, deep), Image.BOX) for c in ((0, 0, edge, deep), (zone.width - edge, 0, zone.width, deep)))
        bare = Image.new("RGB", (2, deep))
        bare.paste(left, (0, 0))
        bare.paste(right, (1, 0))
        bare = bare.resize((zone.width, deep), Image.BILINEAR)
        red, green, blue = ImageChops.difference(zone, bare).split()
        spots = ImageChops.lighter(ImageChops.lighter(red, green), blue).point([255 if v > much else 0 for v in range(256)])
        rows = spots.resize((1, deep), Image.BOX).tobytes()
        first = next((y for y in range(deep) if rows[y]), deep)
        last = next((y for y in range(first, deep) if not rows[y]), deep)
        spot = spots.crop((0, 0, zone.width, last)).getbbox()       # the first thing from the top; under it the app begins
        if not spot or last == deep or spot[0] < 4 or spot[2] > zone.width - 4:
            continue
        sw, sh, mid = spot[2] - spot[0], spot[3] - spot[1], (spot[0] + spot[2]) / 2 / zone.width
        black = _ground(zone, spot[0] + sw // 4, spot[1] + sh // 4, spot[2] - sw // 4, spot[3] - sh // 4)
        if 0.02 * w < sh < 0.125 * w and sw > 0.7 * sh and abs(mid - 0.5) < 0.07 and max(black) < 75:
            around = (spot[0] - 4, max(0, spot[1] - 4), spot[2] + 4, min(deep, spot[3] + 4))
            s.paste(bare.crop(around), (x0 + around[0], around[1]))
            break
    return s


def screen(im, box, shape="phone"):
    """What `find` found, edge to edge like a screenshot. If the lower part of a phone is not in the picture, a plain ground
    stands for it, and `real` says how much is the app's own: our pictures show such a phone running out of them as well."""
    l, t, r, b, top, low = box
    s = im.crop((l + 1, t + 1, r - 1, b - 1))
    for n, where in ((top, "top left"), (top, "top right"), (low, "low left"), (low, "low right")):
        if n >= 4:
            _fill(s, n, where)
    if shape != "phone":
        return s
    _no_camera(s)
    w, h = s.size
    if b < im.height or h >= WHOLE * w:
        return s
    left, right = _ground(s, 1, h - 6, 1 + w // 60, h - 1), _ground(s, w - 1 - w // 60, h - 6, w - 1, h - 1)
    out = Image.new("RGB", (w, round(TALL * w)), left if _far(left, right) < 30 or sum(left) < sum(right) else right)
    out.paste(s, (0, 0))
    out.info["real"] = "%.3f" % (h / out.height)
    return out


def real(im):
    """How much of a screen is the app's own, from its top, 0 to 1."""
    try:
        return min(1.0, max(0.1, float(im.info.get("real") or 1)))
    except ValueError:
        return 1.0


def _empty(s):
    """Hardly anything on it: a drawn panel, a screen that is switched off."""
    w, h = 200, round(200 * s.height * real(s) / s.width)
    g = s.convert("L").resize((w, h), Image.BOX, (0, 0, s.width, round(s.height * real(s)))).filter(ImageFilter.FIND_EDGES)
    return sum(g.crop((2, 2, w - 2, h - 2)).histogram()[24:]) < 0.01 * w * h


def _bare(im):
    """A picture of a window with see-through room round it (a Mac's own screenshots, with the shadow): only the window."""
    a = im.getchannel("A")
    box = a.point([255 if v > 250 else 0 for v in range(256)]).getbbox()
    if not box:
        return None
    full = a.crop(box)
    holes = sum(full.histogram()[:251]) / (full.width * full.height)
    if holes > 0.02:            # not a rectangle
        return None
    s = im.crop(box).convert("RGB")
    first = full.crop((0, 1, full.width, 2)).tobytes()
    n = next((x for x, v in enumerate(first) if v > 250), 0)
    if 0 < n < 0.1 * s.width:
        for where in ("top left", "top right", "low left", "low right"):
            _fill(s, n, where)
    return s


def cut(b, shapes=("phone", "window")):
    """The screens in a picture (its bytes) that is no screenshot itself: [(bytes of a PNG, "phone" or "window")], at most
    four. shapes: what the app runs on, phones or computers."""
    im = Image.open(io.BytesIO(b))
    while im.width * im.height > MOST:          # nobody needs it that large
        im = (im.convert("RGBA") if im.mode == "P" else im).reduce(2)
    out, see = [], "A" in im.getbands() or "transparency" in im.info
    if see:
        im = im.convert("RGBA")
        see = sum(im.getchannel("A").histogram()[:251]) > 0.01 * im.width * im.height
    alone = _bare(im) if see else None
    if alone:
        out = [(alone, k) for k in shapes if alone.width >= LEAST[k] and SHAPES[k][0] <= alone.height / alone.width <= SHAPES[k][1]]
    else:
        if see:                 # a phone with nothing behind it: on plain grey its edges show
            im = Image.alpha_composite(Image.new("RGBA", im.size, (128, 128, 128, 255)), im)
        im = im.convert("RGB")
        for k in shapes:
            out += [(screen(im, box, k), k) for box in sorted(find(im, k)[:4])]
    done = []
    for s, k in [x for x in out if not _empty(x[0])][:4]:
        more, f = PngImagePlugin.PngInfo(), io.BytesIO()
        if real(s) < 1:
            more.add_text("real", s.info["real"])
        s.save(f, "PNG", pnginfo=more)
        done.append((f.getvalue(), k))
    return done
