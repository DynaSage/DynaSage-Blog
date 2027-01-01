"""The Instagram carousel of an app from GitHub: the social image, only with "Swipe" in its corner, then one slide for
each screen of the app with a short line over it, and a last one that says where to get it. From the second one on they are
drawn as one long picture that is cut into slides, so the ribbon runs on from one to the next. Pillow only.

run.py decides whether a post gets one (three good, different screens at least) and writes the lines.
"""
import math
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

import brandart
import devices
import places
from brandart import ASSETS, PAPER

W, H, M = 1080, 1440, 72
TOP = 196               # where the line over a screen starts
LIGHT = "Poppins-Medium.ttf"


# ----------------------------------------------------------------------------- colours
def _shade(light, strength, hue):
    """A colour by how light it looks (0..1), how strong it is and its hue (0..1 round the circle; OKLCH):
    blue, yellow and red of the same lightness look equally bright, so every app's own colour reads well."""
    for k in range(20):       # less strong until a screen can show it
        a, b = (strength * (1 - k / 20) * f(2 * math.pi * hue) for f in (math.cos, math.sin))
        l, m, s = ((light + x * a + y * b) ** 3 for x, y in ((0.3963377774, 0.2158037573), (-0.1055613458, -0.0638541728),
                                                             (-0.0894841775, -1.2914855480)))
        rgb = (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
               -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)
        if min(rgb) > -0.002 and max(rgb) < 1.002:
            break
    return tuple(round(255 * (12.92 * c if c < 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055)) for c in (min(1, max(0, v)) for v in rgb))


def _hue_of(rgb):
    """The hue of a colour on the same circle."""
    r, g, b = (c / 255 / 12.92 if c < 10.3 else ((c / 255 + 0.055) / 1.055) ** 2.4 for c in rgb)
    l, m, s = ((x * r + y * g + z * b) ** (1 / 3) for x, y, z in ((0.4122214708, 0.5363325363, 0.0514459929),
                                                                 (0.2119034982, 0.6806995451, 0.1073969566),
                                                                 (0.0883024619, 0.2817188376, 0.6299787005)))
    a = 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s
    b = 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s
    return math.atan2(b, a) / (2 * math.pi) % 1


# an app's own colour (its hue in degrees) and the one the background gets, where the same one would look muddy:
# a yellow or orange app on dark green or petrol, a red one on dark violet
GROUNDS = ((0, 300), (30, 295), (45, 205), (80, 185), (105, 168), (140, 178), (175, 205), (215, 250), (262, 278), (300, 285), (335, 290), (360, 300))


def colours(icon, shots=()):
    """{pop, pop2: the bright colour of the ribbon, the second half of each line and the button; top, low,
    glow, glow2: the dark background}, from the app's icon (or its screens). Ours if it has no colour of its own."""
    h = brandart._hue(icon) if icon else None
    for s in shots:
        h = brandart._hue(s, 0.015) if h is None else h
    import colorsys
    deg = 175 if h is None else 360 * _hue_of([255 * v for v in colorsys.hsv_to_rgb(h, 0.9, 0.95)])
    k = next(i for i in range(1, len(GROUNDS)) if deg <= GROUNDS[i][0])
    (a, x), (b, y) = GROUNDS[k - 1:k + 1]
    g, p = (x + (y - x) * (deg - a) / (b - a)) / 360, deg / 360
    return {"pop": _shade(0.87 if 80 < deg < 130 else 0.82, 0.19, p), "pop2": _shade(0.80 if 80 < deg < 130 else 0.74, 0.19, p - 0.035),
            "top": _shade(0.17, 0.035, g), "low": _shade(0.36, 0.085, g), "glow": _shade(0.62, 0.13, g), "glow2": _shade(0.56, 0.13, g + 0.07)}


def _ground(n, c):
    """The background of all slides in one: dark at the top, behind the words, with soft light lower down."""
    k = 12
    w, h = n * W // k, H // k
    im = Image.new("RGB", (w, h))
    for y in range(h):
        t = (y / (h - 1)) ** 1.3
        im.paste(tuple(round(a + (b - a) * t) for a, b in zip(c["top"], c["low"])), (0, y, w, y + 1))
    for name, at in (("glow", 0), ("glow2", 1)):
        m = Image.new("L", (w, h))
        d = ImageDraw.Draw(m)
        for i in range(n):
            if i % 2 == at:
                x, y, r = ((i + 0.5) * W, 1180, 430) if i < n - 1 else ((i + 0.5) * W, 400, 430)
                d.ellipse(((x - r * 1.1) / k, (y - r * 0.8) / k, (x + r * 1.1) / k, (y + r * 0.8) / k), fill=215)
        im.paste(c[name], mask=m.filter(ImageFilter.GaussianBlur(190 / k)))
    return im.resize((n * W, H), Image.BICUBIC)


def _there(place, ground, seed):
    """The last slide stands where the first one does: the place above, beside the icon, and the plain background below,
    behind the words."""
    high, side, top = round(0.48 * H), 380, 124         # the icon is where _last puts it
    seen = places.free(lambda im: im.paste(0, ((W - side) // 2, top, (W + side) // 2, top + side)), (W, high))
    im = places.behind(place, (W, high), seed, seen=seen)
    ground.paste(im, (0, 0), places.slope((W, high), 90).point([round(255 * min(1, (255 - v) / 255 / 0.42)) for v in range(256)]))
    return ground


# ----------------------------------------------------------------------------- the ribbon
def _way(n, rnd):
    """The ribbon's way, as points: up from below on the second slide (the first one is the social image as it is), in
    waves behind the screens, and into the button on the last one. Never where words are."""
    end = (n - 1) * W
    pts = [(W - 60, 1800), (W + 250, 1330)]
    x, low = W + 700, False
    while x < end - 420:
        pts.append((x, (1290 if low else 905) + rnd.uniform(-35, 35)))
        x, low = x + 850, not low
    return pts + [(end + 60, 1146), (end + W + 300, 1146)]


def _smooth(pts, step=8):
    """A smooth curve through points from left to right that never swings beyond them (monotone cubic)."""
    d = [(b[1] - a[1]) / (b[0] - a[0]) for a, b in zip(pts, pts[1:])]
    m = [d[0]] + [0 if a * b <= 0 else 2 * a * b / (a + b) for a, b in zip(d, d[1:])] + [d[-1]]
    out = []
    for (x0, y0), (x1, y1), a, b in zip(pts, pts[1:], m, m[1:]):
        w = x1 - x0
        for i in range(max(1, round(w / step))):
            t = i * step / w
            out.append((x0 + w * t, (2 * t ** 3 - 3 * t * t + 1) * y0 + (t ** 3 - 2 * t * t + t) * w * a
                        + (3 * t * t - 2 * t ** 3) * y1 + (t ** 3 - t * t) * w * b))
    return out + [pts[-1]]


def _band(curve, x0, wide, k=2):
    """Mask of a band along the curve as it runs through the slide that starts at x0."""
    pts = [p for p in curve if x0 - 300 < p[0] < x0 + W + 300]
    left, right = [], []
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        n = math.hypot(bx - ax, by - ay) or 1
        nx, ny = -(by - ay) / n * wide / 2, (bx - ax) / n * wide / 2
        left.append(((ax + nx - x0) * k, (ay + ny) * k))
        right.append(((ax - nx - x0) * k, (ay - ny) * k))
    m = Image.new("L", (W * k, H * k))
    ImageDraw.Draw(m).polygon(left + right[::-1], fill=255)
    return m.reduce(k)


def _ribbon(i, n, way, c):
    """The ribbon as it runs through slide i: a broad band, a thin one under it, and their glow (RGBA)."""
    x0, curve = i * W, _smooth(way)
    last = (n - 1) * W
    thin = [(x, y + 108 * min(1, max(0, (last + 40 - x) / 700)) ** 0.8) for x, y in curve]
    wide, thin = _band(curve, x0, 72), _band(thin, x0, 26)
    col = Image.new("RGB", (W, H))
    for x in range(W):
        t = 0.5 - 0.5 * math.cos((x0 + x) / 1500 * math.pi)
        col.paste(tuple(round(a + (b - a) * t) for a, b in zip(c["pop"], c["pop2"])), (x, 0, x + 1, H))
    small = _band(curve, x0, 150, 1).resize((W // 4, H // 4)).filter(ImageFilter.GaussianBlur(11)).resize((W, H), Image.BICUBIC)
    alpha = small.point([v * 46 // 100 for v in range(256)])
    alpha = Image.composite(Image.new("L", (W, H), 255), alpha, wide)
    alpha = Image.composite(Image.new("L", (W, H), 255), alpha, thin.point([v * 85 // 100 for v in range(256)]))
    col = brandart._grain(col, 6)
    col.putalpha(alpha)
    return col


# ----------------------------------------------------------------------------- words
def _font(size, name=None):
    return ImageFont.truetype(ASSETS + "/" + name, size) if name else brandart._font(size)


def _long(text, font, track):
    return font.getlength(text) + track * font.size * len(text)


def _write(d, x, y, text, font, fill, track=-0.022, middle=False):
    """Large words set a little tighter than the font has them; y is the line they stand on."""
    if middle:
        x -= _long(text, font, track) / 2
    for i, ch in enumerate(text):
        d.text((x + _long(text[:i], font, track), y), ch, font=font, fill=fill, anchor="ls")


def _lines(text, font, width, track=-0.022):
    """The words over as few lines as fit, as even as possible, or None if one word is too long."""
    words = brandart._words(text)
    for n in range(1, len(words) + 1):
        best = None
        for cut in brandart.itertools.combinations(range(1, len(words)), n - 1):
            b = (0,) + cut + (len(words),)
            lines = [" ".join(words[b[i]:b[i + 1]]) for i in range(n)]
            w = max(_long(ln, font, track) for ln in lines)
            if w <= width and (best is None or w < best[0]):
                best = (w, lines)
        if best:
            return best[1]
    return None


def _headline(parts, width, sizes, most):
    """(font, [lines of each part]): as large as it can be, but rather a little smaller than over more lines or
    with one word alone on a line. None if it does not fit on `most` lines."""
    best = None
    for s in sizes:
        f = _font(s)
        got = [_lines(p, f, width) for p in parts if p]
        if not all(got) or sum(map(len, got)) > most:
            continue
        more = sum(map(len, got)) - len(got)
        alone = sum(len(g) > 1 and len(brandart._words(g[-1])) == 1 for g in got)
        points = s - 14 * more - 14 * alone
        if best is None or points > best[0]:
            best = (points, f, got)
    return best and best[1:]


# ----------------------------------------------------------------------------- screens
def _tilted(thing, angle):
    """Turned a little, with smooth edges: drawn twice as large first."""
    return thing.rotate(angle, Image.BICUBIC, expand=True).reduce(2)


def _shadow(im, alpha, xy, strength=0.55, drop=54, blur=58):
    """A soft shadow under what will stand there (worked out small, it is only a blur)."""
    k = 6
    sh = Image.new("L", (W // k, H // k))
    a = alpha.resize((max(1, alpha.width // k), max(1, alpha.height // k)))
    sh.paste(a, (round(xy[0] / k), round((xy[1] + drop) / k)), a)
    sh = sh.filter(ImageFilter.GaussianBlur(blur / k)).resize((W, H), Image.BICUBIC)
    im.paste((2, 4, 10), mask=sh.point([round(v * strength) for v in range(256)]))


def _screen(im, shot, kind, part, below, turn, platforms=()):
    """The app's screen on the slide, large, running off its lower end, a phone's on a phone it runs on. part: (left, top, right, bottom) of what
    tells the most on it, 0..1. A computer's screen is enlarged to that part. A phone whose telling part is far
    down moves up, and comes out of the dark under the words."""
    left, top, right, bottom = part
    if kind == "phone":
        angle = (-6, 5, 6, -5)[turn % 4]
        which = devices.pick(shot, kind, platforms)
        thing, at = devices.draw(shot, which, 2 * 660, "silver")
        high, end = thing.height / 2 / 660, devices.short_of(shot, at)
        top, bottom = (at[1] + (at[3] - at[1]) * v for v in (top, bottom))
        w = next((w for w in range(660, 579, -10) if below + 10 + bottom * high * w <= H - 24), 660) if not end else 660
        if w < 660:
            thing, _ = devices.draw(shot, which, 2 * w, "silver")
        x = (W - w) / 2 + (46, -24, -40, 30)[turn % 4]
    else:
        angle = (-2.5, 2, 2.5, -2)[turn % 4]
        w, end = round(max(W - 2 * M, min(1640, shot.width * 1.25, (W - 2 * M) / max(0.3, right - left)))), None
        thing = brandart._window(shot, 2 * w)
        x = min(M, max(W - M - w, W / 2 - (left + right) / 2 * w))
    h, y = thing.height / 2, below + (10 if kind == "phone" else 24)
    if h < H - below - 40:                       # all of it fits: in the middle of the room
        y = below + (H - below - h) / 2
    elif y + bottom * h > H - 24:                # what tells the most would be cut off: up
        y = max(H - 60 - h, min(y, max(H - 40 - bottom * h, below + 190 - top * h)))
    if end:                                      # a screen whose lower part is missing runs off the slide before that
        y = max(y, H + w / 2 * math.sin(math.radians(abs(angle))) - end * h)
    thing = _tilted(thing, angle)
    x, y = round(x + w / 2 - thing.width / 2), round(y + h / 2 - thing.height / 2)
    alpha = thing.getchannel("A")
    if y < below - 50:
        m = Image.new("L", thing.size, 255)
        for k in range(min(thing.height, below + 220 - y)):
            t = min(1, max(0, (k + y - below + 10) / 230))
            m.paste(round(255 * t * t * (3 - 2 * t)), (0, k, thing.width, k + 1))
        alpha = ImageChops.multiply(alpha, m)
    _shadow(im, alpha, (x, y))
    im.paste(thing.convert("RGB"), (x, y), alpha)


def _head(im, d, name, icon):
    """The row at the top: our logo and the app's icon and name."""
    lg = brandart._logo(52)
    im.paste(lg, (M, 74), lg)
    size = 27
    while _font(size).getlength(name) > 420 and size > 20:
        size -= 1
    f = _font(size)
    while f.getlength(name) > 420:
        name = name[:-2].rstrip() + "\u2026"
    w = round(f.getlength(name)) + 42 + 12 + 14 + 26
    x = W - M - w
    pill = brandart._rounded((w, 64), 32)
    im.paste((255, 255, 255), (x, 68), pill.point([v * 14 // 100 for v in range(256)]))
    ring = Image.composite(Image.new("L", (w, 64)), pill, _inset(brandart._rounded((w - 3, 61), 30), (w, 64)))
    im.paste((255, 255, 255), (x, 68), ring.point([v * 24 // 100 for v in range(256)]))
    ic = brandart.round_icon(icon, 48)          # as round as the pill's end, with the same room on all sides
    im.paste(ic, (x + 8, 76), ic)
    d.text((x + 68, 100), name, font=f, fill=PAPER, anchor="lm")


def _inset(mask, size):
    out = Image.new("L", size)
    out.paste(mask, ((size[0] - mask.width) // 2, (size[1] - mask.height) // 2))
    return out


# ----------------------------------------------------------------------------- slides
def _inner(im, name, icon, line, shot, turn, platforms):
    """One screen of the app, with its line over it: the first half white, the second in the app's colour."""
    d = ImageDraw.Draw(im)
    _head(im, d, name, icon)
    f, parts = line["set"]
    step = f.size * 1.03
    below = round(TOP + step * sum(map(len, parts)) + 44)
    _screen(im, brandart._open(shot[0]), shot[1], line["part"], max(below, 520), turn, platforms)
    y = TOP + f.size * 0.89
    for lines, col in zip(parts, (PAPER, line["pop"])):
        for ln in lines:
            _write(d, M - f.size * 0.03, round(y), ln, f, col)
            y += step


def _mark(h, col):
    """A bookmark, h pixels high."""
    k = 4
    w = round(h * 44 / 54)
    m = Image.new("L", (w * k, h * k))
    s = h * k / 54
    pts = [(x * s, y * s) for x, y in ((5, 4), (39, 4), (39, 49), (22, 36), (5, 49), (5, 4), (39, 4))]
    ImageDraw.Draw(m).line(pts, fill=255, width=round(6 * s), joint="curve")
    im = Image.new("RGBA", (w, h), col + (0,))
    im.putalpha(m.resize((w, h), Image.LANCZOS))
    return im


def _last(im, icon, parts, know, c):
    """The last slide: the icon, where to get the app, one thing to know, and the button."""
    d = ImageDraw.Draw(im)
    f, got = _headline(parts, W - 2 * M, range(100, 59, -2), 3)
    step = f.size * 1.08
    rows = [(ln, col) for lines, col in zip(got, (PAPER, c["pop"])) for ln in lines]
    small, text = None, []
    for size in range(40, 33, -2) if know else ():       # two lines at most, never cut off
        small = _font(size, LIGHT)
        text = _lines(know, small, W - 2 * 96, 0) or []
        if len(text) in (1, 2):
            break
        text = []
    side = 380 if len(rows) + len(text) < 5 else 340
    ic = brandart.app_icon(icon, side)
    tall = side + 76 + step * (len(rows) - 1) + 0.7 * f.size + (92 + 54 * (len(text) - 1) if text else 0)
    y = round(124 + (1072 - 124 - 64 - tall) / 2)
    _shadow(im, ic.getchannel("A"), ((W - side) // 2, y), 0.5, 46, 40)
    im.paste(ic, ((W - side) // 2, y), ic)
    y += side + 76 + 0.7 * f.size                # the capitals' height
    for ln, col in rows:
        _write(d, W / 2, round(y), ln, f, col, middle=True)
        y += step
    y += 92 - step
    for ln in text:
        d.text((W / 2, round(y)), ln, font=small, fill=(222, 226, 226), anchor="ms")
        y += 54
    w, h = W - 2 * M, 148
    shape = brandart._rounded((w, h), 44)
    _shadow(im, shape, (M, 1072), 0.35, 30, 30)
    im.paste(c["pop"], (M, 1072), shape)
    f, words = _font(50), "Save this for later"
    mk = _mark(54, (16, 16, 16))
    x = round((W - mk.width - 24 - _long(words, f, -0.01)) / 2)
    im.paste(mk, (x, 1072 + 47), mk)
    _write(d, x + mk.width + 24, 1072 + 92, words, f, (16, 16, 16), -0.01)
    lg = brandart._logo(52)
    im.paste(lg, (M, 1300), lg)
    d.text((W - M, 1326), "Link in bio", font=_font(32), fill=PAPER, anchor="rm")


def _over_screen(parts):
    """The words over a screen: on three lines at most, so that the screen gets its room; on four only if they would get small."""
    return _headline(parts, W - 2 * M, range(118, 77, -2), 3) or _headline(parts, W - 2 * M, range(118, 83, -2), 4)


def fits(white, coloured):
    """Can these words stand over a screen, large enough to read?"""
    return bool(_over_screen((white, coloured)))


def draw(name, icon, cover, shots, lines, get, know="", seed=1, place=None):
    """The slides, as pictures. cover: the first one, finished (the social image with "Swipe"), the screen on it (bytes) and
    where the app runs, as {picture, shot, platforms}. shots: [(bytes, kind)], lines: [(white part, coloured part, (left, top,
    right, bottom) of what tells the most)] for each. get: the two parts of the last headline. place: the drawn place behind the
    first one (drawings.py). None if a text does not fit."""
    rnd, n = random.Random(seed), len(shots) + 2
    c = colours(icon, [brandart._open(cover["shot"])])
    ready = [_over_screen(ln[:2]) for ln in lines]
    if not all(ready) or not _headline(get, W - 2 * M, range(100, 59, -2), 3):
        return None
    way, ground = _way(n, rnd), _ground(n, c)
    out = [cover["picture"]]
    for i in range(1, n):
        rib = _ribbon(i, n, way, c)
        im = brandart._grain(ground.crop((i * W, 0, (i + 1) * W, H)), 6)        # no banding; the screens and the words stay clean
        im = _there(place, im, seed) if place and i == n - 1 else im
        im.paste(rib.convert("RGB"), mask=rib.getchannel("A"))
        if i < n - 1:
            _inner(im, name, icon, {"set": ready[i - 1], "part": lines[i - 1][2], "pop": c["pop"]}, shots[i - 1], i - 1, cover.get("platforms", ()))
        else:
            _last(im, icon, get, know, c)
        out.append(im)
    return out
