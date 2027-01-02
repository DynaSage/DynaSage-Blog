"""The carousel of an app from GitHub (Instagram, Threads, X): the social image, only with "Swipe" in its corner, then one slide
for each screen of the app with a short line over it, and a last one that says where to get it. They are drawn as one long picture
that is cut into slides at the very end: whoever swipes sees no seam, neither in the background nor in the ribbon, its glow or the
shadows. Pillow only.

run.py decides whether a post gets one (three good, different screens at least) and writes the lines.
"""
import math
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

import brandart
import devices
from brandart import ASSETS, PAPER, step

W, H, M = 1080, 1440, 72
TOP = 196               # where the line over a screen starts
LIGHT = "Poppins-Medium.ttf"
LINE = 0.68             # how light the ribbon is (the button: 0.82)
VIEW = 0.5              # how much of the place can be seen behind the screens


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
    """{pop: the bright colour of the button and the second half of each line; line, line2: the ribbon, deeper, so that the button
    stands out from it; top, low, glow, glow2: the dark background}, from the app's icon (or its screens). Ours if it has no
    colour of its own."""
    h = brandart._hue(icon) if icon else None
    for s in shots:
        h = brandart._hue(s, 0.015) if h is None else h
    import colorsys
    deg = 175 if h is None else 360 * _hue_of([255 * v for v in colorsys.hsv_to_rgb(h, 0.9, 0.95)])
    k = next(i for i in range(1, len(GROUNDS)) if deg <= GROUNDS[i][0])
    (a, x), (b, y) = GROUNDS[k - 1:k + 1]
    g, p = (x + (y - x) * (deg - a) / (b - a)) / 360, deg / 360
    return {"pop": _shade(0.87 if 80 < deg < 130 else 0.82, 0.19, p), "line": _shade(LINE, 0.17, p), "line2": _shade(LINE - 0.07, 0.17, p - 0.035),
            "dark": _shade(0.13, 0.03, g), "haze": _shade(0.58, 0.09, g), "top": _shade(0.17, 0.035, g), "low": _shade(0.36, 0.085, g), "glow": _shade(0.62, 0.13, g), "glow2": _shade(0.56, 0.13, g + 0.07)}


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


def _across(wide, f):
    return brandart.across((wide, H), f)


def _down(wide, f):
    """A grey picture whose rows are f(y), 0 to 1."""
    col = Image.new("L", (1, H))
    col.putdata([round(255 * f(y)) for y in range(H)])
    return col.resize((wide, H))


def _view(cover, n, dark):
    """What is behind the first slide, over all of them: every second time mirrored, so it goes on at every edge. dark: where it is
    dark, for the words."""
    behind = cover.info.get("behind")
    if not behind:          # only its right edge is known: drawn out
        return cover.crop((W - 8, 0, W, H)).resize((1, H), Image.BOX).filter(ImageFilter.GaussianBlur(6)).resize((n * W, H))
    out, turned = Image.new("RGB", (n * W, H)), ImageOps.mirror(behind)
    for i in range(n):
        out.paste(turned if i % 2 else behind, (i * W, 0))
    out = brandart.calm(out, dark)
    # something on the first slide may reach its edge, a shadow for example: it fades out on the second one
    a, b = (p.resize((1, H), Image.BOX).filter(ImageFilter.GaussianBlur(3)) for p in (cover.crop((W - 6, 0, W, H)), out.crop((W, 0, W + 6, H))))
    side, away = (W, 0, 2 * W, H), _across(W, lambda x: 1 - step(x, 0, 300))
    for more, less, do in ((a, b, ImageChops.add), (b, a, ImageChops.subtract)):
        gap = ImageChops.multiply(ImageChops.subtract(more, less).resize((W, H)), Image.merge("RGB", (away,) * 3))
        out.paste(do(out.crop(side), gap), side)
    return out


def _behind(n, c, cover, place):
    """The background of all slides in one. The first slide's goes on and turns into the dark one in the app's colours, in which the
    place can still be seen a little; on the last slide it is there again as it is, above the words."""
    wide, last = n * W, (n - 1) * W
    ground = _ground(n, c)
    view = _view(cover, n, _across(wide, lambda x: brandart.into(x) * (1 - step(x, last - 120, last + 320) if place else 1)))
    if place and VIEW:
        small = view.resize((wide // 6, H // 6), Image.BOX).convert("L")
        tinted = ImageOps.colorize(ImageOps.autocontrast(small, 1), c["dark"], c["haze"]).resize((wide, H), Image.BICUBIC)
        ground.paste(tinted, mask=_down(wide, lambda y: VIEW * (1 - step(y, 480, 1000))))
    ground = brandart._grain(ground, 6)           # no banding; the screens and the words stay clean
    ground.paste(view, mask=_across(wide, lambda x: 1 - step(x, W + 60, W + 860)))
    if place:
        mask = ImageChops.multiply(_across(wide, lambda x: step(x, last - 260, last + 300)), _down(wide, lambda y: 1 - step(y, 0.24 * H, 0.49 * H)))
        ground.paste(view, mask=mask)
    return ground


# ----------------------------------------------------------------------------- the ribbon
def _way(n, rnd):
    """The ribbon's way, as points: up from below on the second slide (the first one is the social image as it is), in
    waves behind the screens, and to its end under the button on the last one. Never where words are."""
    end = (n - 1) * W
    pts = [(W - 60, 1800), (W + 250, 1330)]
    x, low = W + 700, False
    while x < end - 420:
        pts.append((x, (1290 if low else 905) + rnd.uniform(-35, 35)))
        x, low = x + 850, not low
    return pts + [(end + 60, 1146), (end + W / 2, 1146)]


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


def _band(curve, broad, wide, k):
    """Mask of a band along the curve, k times as large."""
    left, right = [], []
    for (ax, ay), (bx, by) in zip(curve, curve[1:]):
        n = math.hypot(bx - ax, by - ay) or 1
        nx, ny = -(by - ay) / n * broad / 2, (bx - ax) / n * broad / 2
        left.append(((ax + nx) * k, (ay + ny) * k))
        right.append(((ax - nx) * k, (ay - ny) * k))
    m = Image.new("L", (round(wide * k), round(H * k)))
    ImageDraw.Draw(m).polygon(left + right[::-1], fill=255)
    return m


def _ribbon(n, way, c):
    """The ribbon over all slides: a broad band, a thin one under it, and their glow (RGBA)."""
    wide, last, curve = n * W, (n - 1) * W, _smooth(way)
    under = [(x, y + 108 * min(1, max(0, (last + 40 - x) / 700)) ** 0.8) for x, y in curve]
    row = Image.new("RGB", (wide, 1))
    row.putdata([tuple(round(a + (b - a) * (0.5 - 0.5 * math.cos(x / 1500 * math.pi))) for a, b in zip(c["line"], c["line2"])) for x in range(wide)])
    alpha = _band(curve, 150, wide, 0.25).filter(ImageFilter.GaussianBlur(11)).resize((wide, H), Image.BICUBIC).point([v * 46 // 100 for v in range(256)])
    full = Image.new("L", (wide, H), 255)
    alpha = Image.composite(full, alpha, _band(curve, 72, wide, 2).reduce(2))
    alpha = Image.composite(full, alpha, _band(under, 26, wide, 2).reduce(2).point([v * 85 // 100 for v in range(256)]))
    col = brandart._grain(row.resize((wide, H)), 6)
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
    sh = Image.new("L", (im.width // k, im.height // k))
    a = alpha.resize((max(1, alpha.width // k), max(1, alpha.height // k)))
    sh.paste(a, (round(xy[0] / k), round((xy[1] + drop) / k)), a)
    sh = sh.filter(ImageFilter.GaussianBlur(blur / k)).resize(im.size, Image.BICUBIC)
    im.paste((2, 4, 10), mask=sh.point([round(v * strength) for v in range(256)]))


def _part(shot, left, right):
    """The screenshot from left to right (pixels), each side moved a little, mostly outwards, to where it cuts through no word or
    button: where the least changes from top to bottom."""
    grey, room = shot.convert("L"), shot.width // 22
    marks = ImageChops.difference(grey, ImageChops.offset(grey, 0, 1)).point([min(255, 5 * v) for v in range(256)])
    marks = marks.resize((shot.width, 1), Image.BOX).resize((shot.width, 3)).filter(ImageFilter.BoxBlur(3)).tobytes()[:shot.width]
    if left > 0:
        left = min(range(max(0, left - room), left + room // 4), key=lambda x: marks[x] + 3 * abs(x - left) / room if x else 0)
    if right < shot.width:
        right = min(range(right - room // 4, min(shot.width, right + room) + 1), key=lambda x: marks[x] + 3 * abs(x - right) / room if x < shot.width else 0)
    return shot.crop((left, 0, right, shot.height))


def _screen(shot, kind, part, below, turn, platforms=(), inside=False):
    """(The device with the app's screen, x, y) for a slide, large, running off its lower end, a phone's on a phone it runs on. part: (left, top, right, bottom) of what
    tells the most on it, 0..1. A computer's screen is enlarged to that part, and cut left and right of it: nothing but the ribbon
    goes on over the edge of a slide. inside: it shows no more than the inside of a window; then it gets the window of the system the
    app runs on. A phone whose telling part is far down moves up, and comes out of the dark under the words."""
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
        angle, end = (-2.5, 2, 2.5, -2)[turn % 4], None
        system = {"macbook": "mac", "laptop": "windows"}.get(devices.pick(shot, kind, platforms)) if inside and platforms else None
        if system and devices.own_bar(shot):
            system = None
        w = max(W - 2 * M, min(1640, shot.width * 1.25, (W - 2 * M) / max(0.3, right - left)))
        if w < 1.25 * (W - 2 * M):               # hardly larger: rather all of it, as wide as it can lean without reaching the edge
            w = round(min(w, (W - 24) / (1 + (shot.height / shot.width + 0.05) * math.sin(math.radians(abs(angle))))))
        else:
            wide = round(shot.width * (W - 2 * M) / w)
            x = round(min(shot.width - wide, max(0, (left + right) / 2 * shot.width - wide / 2)))
            shot, w = _part(shot, x, x + wide), W - 2 * M
        thing, bar = devices.window(shot, 2 * w, system)
        top, bottom = ((bar + (thing.height - bar) * v) / thing.height for v in (top, bottom))
        x = (W - w) / 2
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
        thing.putalpha(ImageChops.multiply(alpha, m))
    return thing, x, y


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
def _top(line):
    """Where the words of a slide end and its screen begins."""
    f, parts = line["set"]
    return max(round(TOP + f.size * 1.03 * sum(map(len, parts)) + 44), 520)


def _words(im, name, icon, line):
    """The line over a screen: the first half white, the second in the app's colour. Above it our logo and the app's name."""
    d = ImageDraw.Draw(im)
    _head(im, d, name, icon)
    f, parts = line["set"]
    y = TOP + f.size * 0.89
    for lines, col in zip(parts, (PAPER, line["pop"])):
        for ln in lines:
            _write(d, M - f.size * 0.03, round(y), ln, f, col)
            y += f.size * 1.03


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
    """The last slide: the icon, where to get the app, one thing to know, the button, and the blog's address. The same words for
    every network: the link itself is in the bio on Instagram and in the text elsewhere, and a shared slide comes without its text."""
    d = ImageDraw.Draw(im)
    f, got = _headline(parts, W - 2 * M, range(100, 59, -2), 3)
    drop = f.size * 1.08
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
    tall = side + 76 + drop * (len(rows) - 1) + 0.7 * f.size + (92 + 54 * (len(text) - 1) if text else 0)
    y = round(124 + (1072 - 124 - 64 - tall) / 2)
    _shadow(im, ic.getchannel("A"), ((W - side) // 2, y), 0.5, 46, 40)
    im.paste(ic, ((W - side) // 2, y), ic)
    y += side + 76 + 0.7 * f.size                # the capitals' height
    for ln, col in rows:
        _write(d, W / 2, round(y), ln, f, col, middle=True)
        y += drop
    y += 92 - drop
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
    d.text((W - M, 1305), "How to get it", font=_font(29, LIGHT), fill=(222, 226, 226), anchor="rm")
    d.text((W - M, 1346), brandart.SITE, font=_font(35), fill=PAPER, anchor="rm")


def _over_screen(parts):
    """The words over a screen: on three lines at most, so that the screen gets its room; on four only if they would get small."""
    return _headline(parts, W - 2 * M, range(118, 77, -2), 3) or _headline(parts, W - 2 * M, range(118, 83, -2), 4)


def fits(white, coloured):
    """Can these words stand over a screen, large enough to read?"""
    return bool(_over_screen((white, coloured)))


def draw(name, icon, cover, shots, lines, get, know="", seed=1, place=None):
    """The slides, as pictures. cover: the first one, finished (the social image with "Swipe"), the screen on it (bytes) and
    where the app runs, as {picture, shot, platforms}. shots: [(bytes, kind, only the inside of a window?)], lines: [(white part, coloured part, (left, top,
    right, bottom) of what tells the most)] for each. get: the two parts of the last headline. place: is a drawn place behind the
    first one (drawings.py)? None if a text does not fit."""
    rnd, n = random.Random(seed), len(shots) + 2
    c = colours(icon, [brandart._open(cover["shot"])])
    ready = [_over_screen(ln[:2]) for ln in lines]
    if not all(ready) or not _headline(get, W - 2 * M, range(100, 59, -2), 3):
        return None
    ready = [{"set": a, "part": ln[2], "pop": c["pop"]} for a, ln in zip(ready, lines)]
    im = _behind(n, c, cover["picture"], place)
    rib = _ribbon(n, _way(n, rnd), c)
    im.paste(rib.convert("RGB"), mask=rib.getchannel("A"))
    things = [_screen(brandart._open(shot[0]), shot[1], ln["part"], _top(ln), i, cover.get("platforms", ()), *shot[2:]) for i, (shot, ln) in enumerate(zip(shots, ready))]
    edge = im.crop((W, 0, W + 100, H))
    for i, (thing, x, y) in enumerate(things, 1):           # all shadows first: one may reach the next slide
        _shadow(im, thing.getchannel("A"), (i * W + x, y))
    im.paste(edge, (W, 0), _across(100, lambda x: 1 - step(x, 0, 100)))       # but none the first one, which stays as it is
    for i, (thing, x, y) in enumerate(things, 1):
        im.paste(thing.convert("RGB"), (i * W + x, y), thing.getchannel("A"))
    out = [cover["picture"]] + [im.crop((i * W, 0, (i + 1) * W, H)) for i in range(1, n)]
    for one, ln in zip(out[1:], ready):
        _words(one, name, icon, ln)
    _last(out[-1], icon, get, know, c)
    return out
