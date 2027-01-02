"""The lead picture of an article about an app: real screens of it, large, on the devices it runs on (devices.py), in
front of a place where people use it, out of focus and in the colours of a film (places.py). Without a drawn place the background
is a pattern in the app's own colour.

The screens are the ones run.choose_screens picked: one picture of the app each, edge to edge, of a phone or a computer.
How they stand (LAYOUTS) depends on how many there are. That and the pattern of the background (PATTERNS) change from one
article to the next."""
import math
import random

import brandart
import cutout
import devices
import places
import slides
from PIL import Image, ImageChops, ImageDraw, ImageFilter

W, H = 1600, 900
# layout: does it work with this many phone screens and windows?
LAYOUTS = {
    "fan": lambda phones, windows: phones >= 3,
    "wall": lambda phones, windows: phones >= 5,
    "row": lambda phones, windows: phones >= 4,
    "pair": lambda phones, windows: phones in (2, 3),
    "detail": lambda phones, windows: phones in (1, 2) and not windows,
    "giant": lambda phones, windows: phones and not windows,
    "both": lambda phones, windows: phones and windows,
    "desk": lambda phones, windows: windows >= 2,
    "window": lambda phones, windows: windows and not phones,
    "close": lambda phones, windows: windows and not phones,
}
WHOLE = ("fan", "wall", "row")              # phones are seen down to their lower end: none whose lower part is missing (cutout.py)
LARGE = {"giant": 640, "detail": 760}       # px: a screen of less than that looks soft so large


# ----------------------------------------------------------------------------- backgrounds
# Light and colour first, lines only as thin as a hair and fading out: the app's screens are what people should look at.
MOODS = ("deep", "vivid", "light")


def palette(icon, shots=(), mood="vivid"):
    """The colours of a background, from the app's own one (slides.colours): base, three lights, the line on top of them."""
    c, s, f = slides.colours(icon, shots), slides._shade, slides._hue_of
    g = f(c["glow"])
    away = (f(c["pop"]) - g + 0.5) % 1 - 0.5            # the way from the ground's colour to the app's, the short one
    step = max(0.075, min(0.17, abs(away))) * (1 if away >= 0 else -1)      # neighbours only: others turn to mud where they meet
    near, p = g + 0.55 * step, g + step
    if mood == "light":
        return {"base": s(0.95, 0.022, g), "a": s(0.83, 0.095, g), "b": s(0.88, 0.085, near), "c": s(0.90, 0.075, p), "low": s(0.78, 0.09, g),
                "line": s(0.50, 0.13, g), "high": (255, 255, 255), "glow": c["glow"], "much": 0.62}
    if mood == "deep":
        return {"base": s(0.17, 0.045, g), "a": s(0.50, 0.185, g), "b": s(0.58, 0.19, near), "c": s(0.66, 0.17, p), "low": s(0.11, 0.03, g),
                "line": (255, 255, 255), "high": s(0.88, 0.10, near), "glow": c["glow"], "much": 1.0}
    return {"base": s(0.47, 0.17, g), "a": s(0.66, 0.17, near), "b": s(0.75, 0.15, p), "c": s(0.60, 0.20, g - 0.3 * step), "low": s(0.33, 0.13, g),
            "line": (255, 255, 255), "high": s(0.93, 0.07, near), "glow": c["glow"], "much": 1.0}


def _mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def _field(w, h, f, k=8):
    """A soft grey picture from f(x, y): x and y in heights of the picture, 0 at its top left; worked out small."""
    sw, sh = math.ceil(w / k), math.ceil(h / k)
    im = Image.new("L", (sw, sh))
    im.putdata([max(0, min(255, round(255 * f(x / sh, y / sh)))) for y in range(sh) for x in range(sw)])
    return im.resize((w, h), Image.BICUBIC)


def _blend(w, h, c, rnd, spots):
    """Lights that melt into each other on the base colour. spots: (colour, x, y, radius, strength), x and y 0 to 1."""
    k = 8
    sw, sh = math.ceil(w / k), math.ceil(h / k)
    im = Image.new("RGB", (sw, sh), c["base"])
    for name, x, y, r, a in spots:
        m, x, y, r = Image.new("L", (sw, sh)), x * sw, y * sh, r * sh
        ImageDraw.Draw(m).ellipse((x - r, y - r, x + r, y + r), fill=round(255 * a))
        im.paste(c[name], mask=m.filter(ImageFilter.GaussianBlur(r * 0.55)))
    return im


def _mesh(w, h, c, rnd):
    """Three lights and a darker corner, somewhere else each time."""
    f, g = rnd.random() < 0.5, rnd.random() < 0.5
    at = lambda x, y: ((1 - x if f else x) + rnd.uniform(-0.07, 0.07), (1 - y if g else y) + rnd.uniform(-0.07, 0.07))
    return _blend(w, h, c, rnd, [(n, *at(x, y), r, a) for n, x, y, r, a in (("low", 0.55, 0.95, 0.70, 0.9), ("a", 0.10, 0.15, 0.72, 1), ("b", 0.92, 0.22, 0.60, 1),
                                                                             ("c", 0.12, 1.02, 0.46, 0.95), ("a", 0.98, 1.0, 0.44, 0.8))])


def _fades(w, h, rnd, near=0.15, far=1.15, x=None, y=None):
    """Where a fine pattern is seen: strongest at one place, gone further away."""
    x, y = rnd.choice((0.12, 0.5, 0.88)) if x is None else x, rnd.choice((0.0, 0.15, 1.0)) if y is None else y
    return _field(w, h, lambda u, v: max(0, min(1, 1 - (math.hypot(u - x * w / h, v - y) - near) / (far - near))) ** 1.4)


def _over(im, colour, mask, much=1.0):
    im.paste(colour, mask=mask.point([round(v * much) for v in range(256)]) if much != 1 else mask)
    return im


def _soft(w, h, c, rnd):
    """Nothing but light."""
    return _mesh(w, h, c, rnd).resize((w, h), Image.BICUBIC)


def _glass(w, h, c, rnd):
    """The lights behind ribbed glass: every rib shows a wider piece of them, squeezed."""
    n, im = rnd.choice((18, 22, 28)), _mesh(w, h, c, rnd)
    k, wide = im.width / w, w / n
    d = ImageDraw.Draw(im)
    for name, x in (("high", rnd.uniform(0.1, 0.35)), ("b", rnd.uniform(0.5, 0.75)), ("high", rnd.uniform(0.8, 1.0))):    # edges for the ribs to play with
        x, s = x * im.width, rnd.choice((-1, 1)) * im.height * rnd.uniform(0.25, 0.5)
        m = Image.new("L", im.size)
        ImageDraw.Draw(m).polygon(((x - 9, 0), (x + 9, 0), (x + 13 + s, im.height), (x - 13 + s, im.height)), fill=150 if name == "high" else 200)
        im.paste(c[name], mask=m.filter(ImageFilter.GaussianBlur(5)))
    del d
    soft = im.resize((w // 2, h // 2), Image.BICUBIC)
    out = Image.new("RGB", (w, h))
    for i in range(n):
        x0, x1 = round(i * wide), round((i + 1) * wide)
        mid, half = (x0 + x1) / 4, wide * 1.7
        l, r = max(0, mid - half / 2), min(soft.width, mid + half / 2)
        out.paste(soft.resize((x1 - x0, h), Image.BICUBIC, (l, 0, r, soft.height)).transpose(Image.FLIP_LEFT_RIGHT), (x0, 0))
    rib = Image.new("L", (w, 1))
    rib.putdata([round(70 * max(0, 1 - (x % wide) / wide * 5)) for x in range(w)])
    dark = Image.new("L", (w, 1))
    dark.putdata([round(70 * max(0, ((x % wide) / wide - 0.45) / 0.55) ** 2) for x in range(w)])
    _over(out, (255, 255, 255), rib.resize((w, h)))
    return _over(out, c["low"], dark.resize((w, h)))


def _silk(w, h, c, rnd):
    """Folds of cloth, lit from one side."""
    im = _mesh(w, h, c, rnd).resize((w, h), Image.BICUBIC)
    a, p, q = rnd.choice((-1, 1)) * rnd.uniform(0.5, 1.0), rnd.uniform(0, 6), rnd.uniform(0, 6)
    cs, sn = math.cos(a), math.sin(a)

    def height(x, y):
        u, v = x * cs + y * sn, y * cs - x * sn
        return math.sin(5.2 * u + 1.9 * math.sin(1.7 * v + p) + 0.8 * math.sin(2.9 * u + 2.2 * v + q)) + 0.35 * math.sin(11 * u + 2.6 * math.sin(1.9 * v + q))

    def slope(x, y):
        return (height(x + 0.02, y + 0.012) - height(x, y)) / 0.02
    _over(im, c["low"], _field(w, h, lambda x, y: max(0, -slope(x, y)) / 9), 0.85)
    return _over(im, c["high"], _field(w, h, lambda x, y: (max(0, slope(x, y)) / 8) ** 1.5), 0.62)


def _hills(w, h, c, rnd):
    """Wide curves of colour, one in front of the other, each melting into the dark below it."""
    im, f = _blend(w, h, c, rnd, [("a", rnd.uniform(0.2, 0.8), 0.0, 0.75, 1), ("b", rnd.choice((0.0, 1.0)), 0.25, 0.5, 0.8)]).resize((w, h), Image.BICUBIC), rnd.choice((-1, 1))
    p = rnd.uniform(0, 6)
    for i, name in enumerate(("b", "a", "c", "a")):
        y0, amp, s, tilt = 0.30 + 0.19 * i, 0.15 - 0.018 * i, 1.35 + 0.16 * i, f * (0.16 - 0.10 * i)
        line = lambda u: y0 + tilt * (u - 0.9) + amp * math.sin(s * 1.5 * u + p + 1.9 * i)
        pts = [(x * 2, 2 * h * line(x / h)) for x in range(0, w + 16, 16)]
        m = Image.new("L", (w * 2, h * 2))
        ImageDraw.Draw(m).polygon(pts + [(2 * w + 32, 2 * h), (0, 2 * h)], fill=255)
        m = m.reduce(2)
        sh = m.resize((w // 8, h // 8), Image.BOX).filter(ImageFilter.GaussianBlur(5)).resize((w, h), Image.BICUBIC)
        _over(im, c["low"], sh, 0.42)
        _over(im, c["base"], m)
        _over(im, c[name], ImageChops.multiply(m, _field(w, h, lambda u, v: max(0, min(1, 1 - (v - line(u)) / 0.42)) ** 1.35)), 0.96)
    return im


def _horizon(w, h, c, rnd):
    """The edge of a planet with the light coming up behind it."""
    x, top, r = rnd.choice((0.3, 0.5, 0.7)) * w / h, rnd.uniform(0.50, 0.62), 1.75
    if rnd.random() < 0.4:
        top, r = rnd.uniform(0.34, 0.44), 2.6
    im = _blend(w, h, c, rnd, [("a", x * h / w, 0.55, 0.85, 0.75), ("b", x * h / w + 0.12, 0.60, 0.50, 0.55)]).resize((w, h), Image.BICUBIC)
    d = lambda u, v: math.hypot(u - x, v - top - r) - r
    side = lambda u: max(0, 1 - abs(u - x) / 1.25) ** 0.8
    _over(im, c["low"], _field(w, h, lambda u, v: max(0, min(1, -d(u, v) / 0.02)) * 0.94, 4))
    _over(im, c["b"], _field(w, h, lambda u, v: math.exp(-(d(u, v) / 0.10) ** 2 if d(u, v) > 0 else -(d(u, v) / 0.055) ** 2) * side(u), 4))
    _over(im, c["c"], _field(w, h, lambda u, v: math.exp(-(d(u, v) / 0.032) ** 2) * side(u) ** 1.5, 4), 0.9)
    return _over(im, c["high"], _field(w, h, lambda u, v: math.exp(-(d(u, v) / 0.0095) ** 2) * side(u) ** 2.2, 2), 0.95)


def _aurora(w, h, c, rnd):
    """Curtains of light."""
    im, p, q = _blend(w, h, dict(c, base=_mix(c["base"], c["low"], 0.6)), rnd, [("low", 0.5, 1.0, 0.8, 0.8)]).resize((w, h), Image.BICUBIC), rnd.uniform(0, 6), rnd.uniform(0, 6)
    for name, y0, amp, s, much in (("a", 0.62, 0.16, 1.3, 1.0), ("b", 0.44, 0.20, 1.0, 0.95), ("c", 0.28, 0.14, 1.7, 0.85)):
        line = lambda u: y0 + amp * math.sin(s * 1.9 * u + p * s) + 0.05 * math.sin(4.3 * u + q)

        def curtain(u, v):
            d = line(u) - v                                          # above the lower edge
            ray = 0.70 + 0.30 * math.sin(13 * u + 2.4 * math.sin(4 * u + q)) * math.sin(6.1 * u + p)
            return (math.exp(-d / 0.26) * (1 - math.exp(-d / 0.05)) * 1.25 * ray if d > 0 else 0) + 0.55 * math.exp(-(d / 0.05) ** 2) * ray
        _over(im, c[name], _field(w, h, curtain, 5).filter(ImageFilter.GaussianBlur(3)), much * 0.92)
    return im


def _grid(w, h, c, rnd):
    """Squared paper that fades out, a few squares lit."""
    im, step = _soft(w, h, c, rnd), round(rnd.choice((96, 112, 136)) * h / 900)
    m = Image.new("L", (w, h))
    d, seen = ImageDraw.Draw(m), _fades(w, h, rnd)
    for x in range(step // 2, w, step):
        for y in range(step // 2, h, step):
            if rnd.random() < 0.05:
                d.rectangle((x, y, x + step, y + step), fill=rnd.choice((16, 24, 34)))
    for v in range(step // 2, max(w, h), step):
        d.line((v, 0, v, h), fill=62, width=2)
        d.line((0, v, w, v), fill=62, width=2)
    return _over(im, c["line"], ImageChops.multiply(m, seen), c["much"])


def _dots(w, h, c, rnd):
    im, step = _soft(w, h, c, rnd), rnd.choice((26, 32, 40)) * h / 900
    m, r = Image.new("L", (w * 2, h * 2)), step * 0.17
    d = ImageDraw.Draw(m)
    for j in range(math.ceil(h / step) + 1):
        for i in range(math.ceil(w / step) + 1):
            x, y = 2 * (i + 0.5) * step, 2 * (j + 0.5) * step
            d.ellipse((x - r, y - r, x + r, y + r), fill=150)
    return _over(im, c["line"], ImageChops.multiply(m.reduce(2), _fades(w, h, rnd)), c["much"])


def _orbits(w, h, c, rnd):
    """Hairline circles round the middle, going out like an echo."""
    im, m = _soft(w, h, c, rnd), Image.new("L", (w * 2, h * 2))
    d, x, y = ImageDraw.Draw(m), rnd.choice((0.32, 0.5, 0.68)) * 2 * w, rnd.choice((0.5, 0.62)) * 2 * h
    for i in range(1, 16):
        r = 2 * h * (0.10 + 0.085 * i + 0.0016 * i * i)
        d.ellipse((x - r, y - r, x + r, y + r), outline=round(112 * (1 - i / 17) ** 1.1), width=4)
    _over(im, c["line"], _field(w, h, lambda u, v: max(0, 1 - math.hypot(u - x / 2 / h, v - y / 2 / h) / 0.85) ** 2), 0.16 * c["much"])
    return _over(im, c["line"], m.reduce(2), c["much"])


def _waves(w, h, c, rnd):
    """A bundle of fine lines that swings through the picture."""
    im, m, n = _soft(w, h, c, rnd), Image.new("L", (w * 2, h * 2)), 34
    d, p, q, s = ImageDraw.Draw(m), rnd.uniform(0, 6), rnd.uniform(0, 6), rnd.choice((-1, 1))
    for i in range(n):
        t = i / (n - 1)
        pts = [(x, 2 * h * (0.52 + s * 0.20 * (0.5 - x / 2 / w) + (t - 0.5) * (0.40 + 0.34 * math.sin(1.1 + x / w * 1.7 + p))
                            + 0.15 * math.sin(x / w * 2.9 + p + 1.9 * t) + 0.06 * math.sin(x / w * 5.3 + q - 2.4 * t))) for x in range(0, 2 * w + 16, 16)]
        d.line(pts, fill=round(40 + 96 * math.sin(math.pi * t)), width=3, joint="curve")
    return _over(im, c["line"], m.reduce(2), c["much"])


def _contours(w, h, c, rnd):
    """The lines of a map that join places of the same height."""
    step, hills = 20 * h / 900, [(rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(0.18, 0.42) * h, rnd.choice((1, 1, -1))) for _ in range(12)]
    nx, ny = math.ceil(w / step) + 1, math.ceil(h / step) + 1
    z = [[sum(s * math.exp(-((x * step - a) ** 2 + (y * step - b) ** 2) / (2 * r * r)) for a, b, r, s in hills) for x in range(nx)] for y in range(ny)]
    im, m = _soft(w, h, c, rnd), Image.new("L", (w * 2, h * 2))
    d = ImageDraw.Draw(m)
    for k in range(-12, 30):
        v = k * 0.13 + 0.01
        for y in range(ny - 1):
            for x in range(nx - 1):
                a, b, e, g = z[y][x], z[y][x + 1], z[y + 1][x + 1], z[y + 1][x]
                if min(a, b, e, g) < v <= max(a, b, e, g):
                    p = [(x + (v - a) / (b - a), y) if (a < v) != (b < v) else None, (x + 1, y + (v - b) / (e - b)) if (b < v) != (e < v) else None,
                         (x + (v - g) / (e - g), y + 1) if (g < v) != (e < v) else None, (x, y + (v - a) / (g - a)) if (a < v) != (g < v) else None]
                    p = [(2 * step * i, 2 * step * j) for i, j in filter(None, p)]
                    for i in range(0, len(p) - 1, 2):
                        d.line((p[i], p[i + 1]), fill=120, width=3)
    return _over(im, c["line"], ImageChops.multiply(m.reduce(2), _fades(w, h, rnd, 0.35, 1.5)), c["much"])


PATTERNS = {"silk": _silk, "glass": _glass, "horizon": _horizon, "waves": _waves, "hills": _hills, "grid": _grid, "aurora": _aurora,
            "orbits": _orbits, "soft": _soft, "contours": _contours, "dots": _dots}
DARK_ONLY = ("horizon", "aurora")       # light that needs the dark


def moods(shot, pattern):
    """The moods that suit: dark screens stand out on a light or vivid background, light ones on a deep or vivid one."""
    if pattern in DARK_ONLY:
        return ("deep",)
    im = shot.convert("L").resize((16, 16), Image.BOX).tobytes()
    return ("light", "vivid") if sum(im) / len(im) < 110 else ("deep", "vivid")


def ground(c, rnd, pattern="soft", size=(W, H)):
    """The background. c: a palette."""
    return brandart._grain(PATTERNS.get(pattern, _soft)(*size, c, rnd), 5)


# ----------------------------------------------------------------------------- layouts
def _put(im, thing, cx, cy, angle=0, shade=0.5, drop=46, blur=44):
    """A thing drawn twice as large (a device, a card), turned a little, with its middle at (cx, cy) and a soft shadow. A phone
    whose screen is not all there stands lower, so that the picture ends before what is missing."""
    if thing.info.get("end"):
        a, w, h = math.radians(angle), thing.width / 2, thing.height / 2
        cy = max(cy, im.height + 4 + w / 2 * abs(math.sin(a)) - (thing.info["end"] - 0.5) * h * math.cos(a))
    thing = (thing.rotate(angle, Image.BICUBIC, expand=True) if angle else thing).reduce(2)
    x, y, k = round(cx - thing.width / 2), round(cy - thing.height / 2), 6
    alpha = thing.getchannel("A")
    if shade:
        sh = Image.new("L", (im.width // k, im.height // k))
        a = alpha.resize((max(1, thing.width // k), max(1, thing.height // k)))
        sh.paste(a, (round(x / k), round((y + drop) / k)), a)
        sh = sh.filter(ImageFilter.GaussianBlur(blur / k)).resize(im.size, Image.BICUBIC)
        im.paste((3, 5, 14), mask=sh.point([round(v * shade) for v in range(256)]))
    im.paste(thing.convert("RGB"), (x, y), alpha)


def _calm(shot, y, reach):
    """A row near y, at most `reach` away, that nothing stands on, with some room round it: a card cut there cuts no
    words in half."""
    first, last = max(0, round(y - reach)), min(shot.height, round(y + reach))
    if y <= 0 or y >= shot.height or first >= last:
        return y
    g = shot.crop((round(shot.width * 0.03), first, round(shot.width * 0.97), last)).convert("L").resize((120, last - first), Image.BOX).tobytes()
    gaps, start = [], None
    for i in range(last - first + 1):       # where nothing changes from left to right
        calm = i < last - first and sum(abs(a - b) for a, b in zip(g[120 * i:120 * i + 119], g[120 * i + 1:120 * i + 120])) < 130
        if calm and start is None:
            start = i
        elif not calm and start is not None:
            gaps.append((first + start, first + i))
            start = None
    room = 0.022 * shot.width
    cuts = [(min(max(y, a + min(room, (b - a) / 2)), b - min(room, (b - a) / 2)), b - a) for a, b in gaps]
    return min(cuts, key=lambda c: abs(c[0] - y) - 1.5 * min(c[1], 3 * room))[0] if cuts else y


def _part(shot, box):
    """The part of a phone's screen that tells the most, in a good shape for a card (1.1 to 1.9 times as wide as high)."""
    share = cutout.real(shot)
    if share < 1:
        shot, box = shot.crop((0, 0, shot.width, round(shot.height * share))), (box[0], box[1] / share, box[2], min(1, box[3] / share))
    sw, sh = shot.size
    left, top, right, bottom = box[0] * sw, box[1] * sh, box[2] * sw, box[3] * sh
    w = max(right - left, 0.72 * sw)
    h = min(max(bottom - top, w / 1.9), w / 1.1)
    w = min(sw, max(w, h * 1.1))
    x = min(max(0, (left + right - w) / 2), sw - w)
    y = min(max(0, (top + bottom - h) / 2), sh - h)
    y, low = _calm(shot, y, 0.16 * h), _calm(shot, y + h, 0.16 * h)
    return shot.crop((round(x), round(y), round(x + w), round(low)))


def _tall(shot, w, most):
    """How wide a phone is that is not higher than `most`."""
    return min(w, round(most * shot.width / shot.height))


def layouts(shots):
    """The layouts that work with these screens. shots: [(picture, "phone" or "window", part)], the best one first."""
    phones = [s[0] for s in shots if s[1] == "phone"]
    whole, windows = sum(cutout.real(p) == 1 for p in phones), len(shots) - len(phones)
    some = len(phones) if whole == len(phones) else min(3, len(phones))         # not enough whole ones: the layouts for a few
    fit = [k for k, fits in LAYOUTS.items() if fits(whole if k in WHOLE else some, windows)]
    return [k for k in fit if not phones or phones[0].width >= LARGE.get(k, 0)] or fit


def draw(shots, icon=None, layout="", seed=1, platforms=(), pattern="soft", mood="", place=None):
    """The picture (1600 x 900). icon: the app's, for the colour. layout: one of layouts(shots). platforms: where the
    app runs ("android", "iphone", "windows", "mac", ...), for the devices. place: the drawn place behind them (drawings.py).
    Without one: pattern, one of PATTERNS, and mood, one of MOODS."""
    rnd = random.Random(seed)
    layout = layout if layout in layouts(shots) else layouts(shots)[0]
    flip = -1 if rnd.random() < 0.5 else 1
    phones, windows = ([s for s in shots if s[1] == kind] for kind in ("phone", "window"))
    phones = [s for s in phones if cutout.real(s[0]) == 1] if layout in WHOLE else phones
    pics = [s[0] for s in shots[:3]]
    mood = mood or rnd.choice(moods(pics[0], pattern))
    c, tone = palette(icon, pics, mood), rnd.choice(("graphite", "natural", "graphite") if mood == "light" else ("natural", "silver", "silver"))

    def device(s, w, which=""):
        thing, box = devices.draw(s[0], which or devices.pick(s[0], s[1], platforms), 2 * round(w), tone, c["glow"])
        thing.info["end"] = devices.short_of(s[0], box) if s[1] == "phone" else None
        return thing, box

    def high(s, most, w):
        """The same, but not higher than `most`."""
        d = device(s, w)
        return d if d[0].height <= 2 * most else device(s, w * 2 * most / d[0].height)

    def on(im):
        if layout == "fan":
            for i, (dx, dy, a, k) in ((1, (-430, 62, 9, 0.9)), (2, (430, 62, -9, 0.9)), (0, (0, 0, 0, 1.0))):
                _put(im, device(phones[i], _tall(phones[i][0], 380, 830) * k)[0], W / 2 + dx, H / 2 + 8 + dy, a)
        elif layout == "pair":
            w = _tall(phones[0][0], 470, 1040)
            _put(im, device(phones[1], w * 0.9)[0], W / 2 + flip * 262, H / 2 + 140, -8 * flip)
            _put(im, device(phones[0], w)[0], W / 2 - flip * 232, H / 2 + 92, 6 * flip)
        elif layout == "wall":
            w, a, there = 330, -14 * flip, []
            things = [device(s, w)[0] for s in phones]
            step, t = max(p.height for p in things) / 2 + 44, math.radians(-a)
            for col in (0, -1, 1, -2, 2, -3, 3):          # the best screens in the middle
                for row in (0, 1, -1):
                    u, v = col * (w + 44), row * step + (col % 2) * step * 0.42 - 60
                    x, y = W / 2 + u * math.cos(t) - v * math.sin(t), H / 2 + u * math.sin(t) + v * math.cos(t)
                    if -w < x < W + w and -step / 1.6 < y < H + step / 1.6:
                        # each one once, then the one whose copies are farthest away: never the same screen side by side
                        n = len(there) if len(there) < len(things) else max(range(len(things)), key=lambda k: min(
                            math.dist((x, y), at) for m, at in there if m == k))
                        there.append((n, (x, y)))
                        _put(im, things[n], x, y, a, 0.42)
        elif layout == "row":
            n = min(5, len(phones))
            w = 345 if n == 4 else 335
            for i, k in enumerate((1, 0, 2, 3) if n == 4 else (3, 1, 0, 2, 4)):
                _put(im, device(phones[k], w)[0], W / 2 + (i - (n - 1) / 2) * (w + 38), H / 2 + (-64 if (n - i) % 2 else 64) + 6, 0, 0.45)
        elif layout == "detail":
            s = phones[0]
            _put(im, device(s, _tall(s[0], 450, 1040))[0], W / 2 - flip * 420, H / 2 + 110, 7 * flip)
            card = _part(s[0], s[2])
            _put(im, brandart._window(card, 2 * round(min(850, 620 * card.width / card.height))), W / 2 + flip * 235, H / 2 - 10, -3 * flip)
        elif layout == "giant":
            s, a = phones[0], 16 * flip
            thing, box = device(s, 800)
            v = box[1] + (box[3] - box[1]) * (s[2][1] + s[2][3]) / 2 - 0.5      # what tells the most, from its middle
            v = max(-0.5 + 410 / (thing.height / 2), min(0.5 - 410 / (thing.height / 2), v)) * thing.height / 2
            _put(im, thing, W / 2 - v * math.sin(math.radians(a)), H / 2 - v * math.cos(math.radians(a)), a)
        elif layout == "both":
            _put(im, high(windows[0], 760, 1250)[0], W / 2 - flip * 120, H / 2 - 24)
            _put(im, device(phones[0], _tall(phones[0][0], 300, 660))[0], W / 2 + flip * 482, H / 2 + 92)
        elif devices.pick(windows[0][0], "window", platforms) not in ("macbook", "laptop"):      # a tablet, a phone on its side
            if layout == "desk":
                _put(im, high(windows[1], 700, 1040)[0], W / 2 + flip * 290, H / 2 - 120, -6 * flip)
                _put(im, high(windows[0], 700, 1120)[0], W / 2 - flip * 190, H / 2 + 90, 4 * flip)
            else:
                _put(im, high(windows[0], 780, 1240 if layout == "window" else 1400)[0], W / 2, H / 2, (-5 if layout == "window" else 9) * flip)
        elif layout == "desk":
            back, _ = device(windows[1], 1130, "display")
            front = high(windows[0], 640, 1010)[0]
            _put(im, back, W / 2 + 205, 46 + back.height / 4)         # the laptop on the left: the blog's mark is on the right
            _put(im, front, W / 2 - 262, H - 42 - front.height / 4, 0, 0.62)
        elif layout == "close":
            s = windows[0]
            wide = s[2][2] - s[2][0]
            w = min(2150, 1420 / (0.84 * max(0.3, wide)))
            thing, box = device(s, max(1500, w))
            tw, th = thing.width / 2, thing.height / 2
            at = lambda i, k: box[i] + (box[i + 2] - box[i]) * (s[2][i] + s[2][i + 2]) / 2 * k
            x, y = at(0, 1) * tw, at(1, 1) * th
            # the nearer corner of the laptop stays in view, and what tells the most is never cut off
            left = 90 if x < tw / 2 else W - 90 - tw
            left = min(max(left, 70 - (box[0] + (box[2] - box[0]) * s[2][0]) * tw), W - 70 - (box[0] + (box[2] - box[0]) * s[2][2]) * tw)
            top = 70 if y < th * 0.55 else H - 60 - th
            _put(im, thing, left + tw / 2, top + th / 2)
        else:
            thing = high(windows[0], 800, 1340)[0]
            _put(im, thing, W / 2, H / 2 + 4)
    im = places.behind(place, (W, H), seed, seen=places.free(on, (W, H))) if place else ground(c, rnd, pattern)
    on(im)
    return im
