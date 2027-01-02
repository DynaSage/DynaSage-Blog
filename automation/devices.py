"""The devices an app's screen is shown on: an iPhone or a Samsung Galaxy, a MacBook or another laptop, a display to
stand behind it, a tablet; and the window of a Mac or of Windows round it. All drawn here with Pillow: no product photos, no maker's logo.

Which one (pick) follows from where the app runs: readers who see an iPhone look for the app in the App Store."""
import functools
import math

import cutout
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps, ImageStat

# metal: where the light falls on it, its own colour, its shadow side
METALS = {"natural": ((232, 226, 217), (158, 151, 142), (74, 70, 65)), "silver": ((250, 251, 253), (186, 189, 194), (96, 99, 105)),
          "graphite": ((150, 152, 158), (84, 86, 92), (34, 35, 39)), "blue": ((150, 166, 190), (70, 86, 112), (28, 36, 52))}
BLACK = (5, 5, 7)


def _mask(size, r, corners=(True, True, True, True)):
    """A rectangle with round corners (top left, top right, bottom right, bottom left) and smooth edges."""
    k = 3
    m = Image.new("L", (size[0] * k, size[1] * k))
    ImageDraw.Draw(m).rounded_rectangle((0, 0, size[0] * k - 1, size[1] * k - 1), r * k, fill=255, corners=corners)
    return m.resize(size, Image.BOX)


def _light(size, f, n=48):
    """A soft grey picture: f(x, y), both 0 to 1, says how bright it is there, 0 to 1."""
    im = Image.new("L", (n, n))
    im.putdata([round(255 * min(1, max(0, f(i % n / (n - 1), i // n / (n - 1))))) for i in range(n * n)])
    return im.resize(size, Image.BICUBIC)


def _dim(rgb, by):
    return tuple(round(v * by) for v in rgb)


def pick(shot, kind, platforms):
    """What shows this screen: "iphone" if the app runs on one, else "galaxy"; "macbook" for a Mac or a browser, else
    "laptop"; for a phone app held sideways a phone on its side ("+") or a "tablet"."""
    on = set(platforms)
    phone = "iphone" if "iphone" in on else "galaxy"
    if kind == "phone":
        return phone
    if on and not on & {"windows", "mac", "linux", "browser"}:
        return phone + "+" if shot.width / shot.height > 1.9 else "tablet"
    return "macbook" if on & {"mac", "browser"} else "laptop"


# ----------------------------------------------------------------------------- phones
# corner, border, camera (wide, high, from the top), all as shares of the width; buttons: (right side?, from, to) of the height
PHONES = {"iphone": (0.172, 0.0365, (0.315, 0.092, 0.027), ((0, 0.196, 0.232), (0, 0.276, 0.346), (0, 0.366, 0.436), (1, 0.300, 0.412))),
          "galaxy": (0.086, 0.0320, (0.050, 0.050, 0.030), ((1, 0.205, 0.315), (1, 0.352, 0.412)))}


@functools.lru_cache(maxsize=12)
def _case(w, h, model, tone):
    """(an empty phone of w x h and the room for its buttons, its outline, the width of that room)."""
    light, mid, dark = METALS[tone]
    p, r, buttons = max(2, round(w * 0.007)), w * PHONES[model][0], PHONES[model][3]
    size = (w + 2 * p, h)
    shine = _light((w, h), lambda x, y: 0.42 + 0.34 * math.cos(2 * math.pi * (1.15 * x + 0.9 * y)) + 0.2 * math.cos(2 * math.pi * (2.3 * y - 0.4 * x)))
    metal = Image.merge("RGB", [shine.point([round(a + (b - a) * v / 255) for v in range(256)]) for a, b in zip(_dim(mid, 0.8), light)])
    im, out = Image.new("RGB", size, dark), Image.new("L", size)
    d, o = ImageDraw.Draw(im), ImageDraw.Draw(out)
    for right, a, b in buttons:
        box = (w + p - 1 if right else 0, round(a * h), w + 2 * p - 1 if right else p, round(b * h))
        o.rounded_rectangle(box, p * 0.45, fill=255)
        d.rectangle(box, fill=_dim(mid, 0.92))
        out_, in_ = (box[2] - 1, box[0]) if right else (box[0] + 1, box[2])
        d.line((out_, box[1] + 2, out_, box[3] - 2), fill=light, width=max(1, p // 4))
        d.line((in_, box[1], in_, box[3]), fill=_dim(dark, 0.6), width=max(1, p // 4))
    body = _mask((w, h), r)
    out.paste(255, (p, 0), body)

    def layer(inset, fill):
        i = round(inset * w)
        m = _mask((w - 2 * i, h - 2 * i), r - i)
        im.paste(fill if isinstance(fill, tuple) else fill.crop((i, i, w - i, h - i)), (p + i, i), m)
    layer(0, _dim(mid, 0.62))
    layer(0.0022, metal)
    q = round(0.012 * w)                 # the thin lines of its antennas
    for x, y in ((0, 0.083), (1, 0.083), (0, 0.914), (1, 0.914)):
        x = p + x * (w - q)
        d.rectangle((x, round(y * h), x + q, round(y * h) + max(2, round(0.006 * w))), fill=_dim(mid, 0.8))
    layer(0.0105, _dim(dark, 0.7))
    layer(0.0130, (46, 47, 52))
    layer(0.0155, BLACK)
    return im, out, p


def _own_camera(s):
    """Does the screenshot itself show a camera in the middle of its upper edge, a black dot or an iPhone's pill?"""
    w = s.width
    g = s.crop((round(w * 0.25), 0, round(w * 0.75), round(w * 0.14))).convert("L").resize((100, 28), Image.BOX)
    px = g.load()
    dark = {(x, y) for y in range(28) for x in range(100) if px[x, y] < 22}
    spot, todo = set(), [p for p in ((50, y) for y in range(28)) if p in dark][:1]       # what hangs together with the first dark place
    while todo:
        x, y = p = todo.pop()
        if p not in spot:
            spot.add(p)
            todo += [q for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)) if q in dark and q not in spot]
    if not spot:
        return False
    xs, ys = [p[0] for p in spot], [p[1] for p in spot]
    wide, high = max(xs) - min(xs) + 1, max(ys) - min(ys) + 1
    if any((x, y) in spot for x in (min(xs), max(xs)) for y in (min(ys), max(ys))):       # it has corners: a title, a button
        return False
    return 5 <= high <= 23 and 0.7 * high <= wide <= 84 and abs((max(xs) + min(xs)) / 2 - 49.5) < 4 and len(spot) > 0.55 * wide * high and max(ys) < 27


def _with_room(s, wide, deep):
    """The screen with a plain strip over it in its own colour, if the camera would hide something of the app."""
    w = s.width
    spot = s.crop((round(w * (0.5 - wide / 2 - 0.02)), 0, round(w * (0.5 + wide / 2 + 0.02)), round(w * (deep + 0.012)))).convert("L")
    if s.height / w > 1.95 and ImageStat.Stat(spot).stddev[0] < 7:
        return s, 0
    extra = round(w * (deep + 0.014))
    out = Image.new("RGB", (w, s.height + extra))
    edge = s.crop((0, 0, w, max(2, round(w * 0.006)))).resize((24, 1), Image.BOX).filter(ImageFilter.BoxBlur(3))
    out.paste(edge.resize((w, extra + 2), Image.BICUBIC), (0, 0))
    out.paste(s, (0, extra))
    return out, extra


def _phone(shot, w, model, tone):
    r, b, (wide, high, top), _ = PHONES[model]
    r, b = r * w, round(b * w)
    sw = w - 2 * b
    s = shot.convert("RGB").resize((sw, round(shot.height * sw / shot.width)), Image.LANCZOS)
    extra, own = 0, _own_camera(s)
    if not own:
        s, extra = _with_room(s, wide, top + high)
    case, outline, p = _case(w, s.height + 2 * b, model, tone)
    im = case.copy()
    im.paste(s, (p + b, b), _mask(s.size, r - b))
    if not own or model == "iphone":
        size = (round(wide * sw), round(high * sw))
        x, y = p + b + (sw - size[0]) // 2, b + round(top * sw)
        im.paste((0, 0, 0), (x, y), _mask(size, size[1] / 2))
        q = round(size[1] * 0.29)                            # the lens
        cx, cy = x + size[0] - size[1] // 2, y + size[1] // 2
        im.paste((16, 19, 34), (cx - q, cy - q), _mask((2 * q, 2 * q), q))
        q = max(1, round(q * 0.42))
        im.paste((44, 58, 104), (cx - q, cy - q), _mask((2 * q, 2 * q), q).point([v * 7 // 10 for v in range(256)]))
    im.putalpha(outline)
    return im, ((p + b) / im.width, (b + extra) / im.height, (p + b + sw) / im.width, (b + s.height) / im.height)


# ----------------------------------------------------------------------------- computers
def _wall(size, colour):
    """A calm desktop in the app's colour, for a window that does not fill the display."""
    w, h = size
    a, b = _dim(colour, 0.35), _dim(colour, 0.95)
    g = _light((w, h), lambda x, y: 0.5 + 0.3 * math.sin(3.2 * x + 2.2 * y + 0.8 * math.sin(4 * y)) + 0.2 * math.cos(5 * y - 2 * x), 64)
    return Image.merge("RGB", [g.point([round(p + (q - p) * v / 255) for v in range(256)]) for p, q in zip(a, b)])


def _display(shot, sw, colour, bar):
    """(what the display shows, where the screen is in it, in pixels). bar: room for the menu and the camera at the top."""
    r = shot.width / shot.height
    s = shot.convert("RGB")
    if 1.5 <= r <= 1.95:
        s = s.resize((sw, round(sw / r)), Image.LANCZOS)
        im = Image.new("RGB", (sw, s.height + bar))
        if bar:
            edge = s.crop((0, 0, sw, max(2, sw // 300))).resize((16, 1), Image.BOX).filter(ImageFilter.BoxBlur(2))
            im.paste(edge.resize((sw, bar + 2), Image.BICUBIC), (0, 0))
        im.paste(s, (0, bar))
        return im, (0, bar, sw, im.height)
    h = round(sw / 1.6)
    im = _wall((sw, h), colour)
    w = round(min(sw * 0.9, (h - bar) * 0.86 * r))
    s = s.resize((w, round(w / r)), Image.LANCZOS)
    x, y = (sw - w) // 2, bar + (h - bar - s.height) // 2
    m = _mask(s.size, sw * 0.009)
    sh = Image.new("L", (sw // 4, h // 4))
    sh.paste(150, (x // 4, (y + sw // 60) // 4), m.resize((s.width // 4, s.height // 4)))
    im.paste((0, 0, 0), mask=sh.filter(ImageFilter.GaussianBlur(sw / 160)).resize((sw, h), Image.BICUBIC))
    im.paste(s, (x, y), m)
    return im, (x, y, x + w, y + s.height)


def _laptop(shot, w, apple, tone, colour):
    light, mid, dark = METALS[tone]
    lid = round(w * 0.865)
    rim, b, low = max(2, round(lid * 0.0035)), round(lid * 0.0125), round(lid * (0.020 if apple else 0.030))
    sw = lid - 2 * (rim + b)
    bar = round(sw * 0.0225) if apple else 0
    s, spot = _display(shot, sw, colour, bar)
    top = rim + b + (0 if apple else round(lid * 0.004))
    lh = top + s.height + low
    foot = round(w * 0.0235)
    im, out = Image.new("RGB", (w, lh + foot), dark), Image.new("L", (w, lh + foot))
    x = (w - lid) // 2
    round_top = (True, True, False, False)
    r = lid * 0.021
    out.paste(255, (x, 0), _mask((lid, lh), r, round_top))
    edge = _light((lid, lh), lambda u, v: 0.55 + 0.45 * math.cos(2 * math.pi * (0.9 * u - 0.5 * v)))
    im.paste(Image.merge("RGB", [edge.point([round(a + (c - a) * v / 255) for v in range(256)]) for a, c in zip(mid, light)]), (x, 0))
    im.paste(BLACK, (x + rim, rim), _mask((lid - 2 * rim, lh), r - rim, round_top))
    im.paste(s, (x + rim + b, top), _mask(s.size, r - rim - b * 0.4, round_top if apple else (False,) * 4))
    d = ImageDraw.Draw(im)
    cx = w // 2
    if apple:
        nw, k = round(sw * 0.118), 4                        # the notch, with its round lower corners
        n = Image.new("L", ((nw + 2 * bar) * k, bar * k))
        q = ImageDraw.Draw(n)
        q.rounded_rectangle((bar * k, -bar * k, (bar + nw) * k, bar * k - 1), bar * 0.34 * k, fill=255)
        im.paste(BLACK, (cx - nw // 2 - bar, top), n.resize((nw + 2 * bar, bar), Image.BOX))
        q = max(2, round(bar * 0.16))
        im.paste((24, 30, 52), (cx - q, top + bar // 2 - q - 1), _mask((2 * q, 2 * q), q))
    else:
        q = max(2, round(lid * 0.0026))
        im.paste((38, 42, 58), (cx - q, rim + (top - rim) // 2 - q + 1), _mask((2 * q, 2 * q), q))
    # the lower half, seen from the front: its edge, lighter at the top, and the dent to open it
    base = _light((w, foot), lambda u, v: (0.86 - 0.62 * v ** 1.6) * (1 - 0.55 * max(0, abs(2 * u - 1) - 0.93) / 0.07) + 0.10 * math.cos(9 * u))
    base = Image.merge("RGB", [base.point([round(a + (c - a) * v / 255) for v in range(256)]) for a, c in zip(_dim(dark, 0.85), light)])
    im.paste(base, (0, lh))
    m = Image.new("L", (w, foot))
    m.paste(_mask((w, foot), foot * 0.62, (False, False, True, True)))
    out.paste(m, (0, lh))
    d.rectangle((x, lh - max(1, foot // 12), x + lid, lh), fill=(10, 10, 12))
    d.line((0, lh, w, lh), fill=_dim(light, 1.0), width=max(1, foot // 16))
    dw, dh = round(w * 0.135), round(foot * 0.40)
    dent = _light((dw, dh), lambda u, v: 0.25 + 0.35 * v + 0.25 * abs(2 * u - 1) ** 6)
    dent = Image.merge("RGB", [dent.point([round(a + (c - a) * v / 255) for v in range(256)]) for a, c in zip(_dim(dark, 0.9), light)])
    im.paste(dent, (cx - dw // 2, lh), _mask((dw, dh), dh * 0.85, (False, False, True, True)))
    im.putalpha(out)
    x0, y0 = x + rim + b, top
    return im, ((x0 + spot[0]) / im.width, (y0 + spot[1]) / im.height, (x0 + spot[2]) / im.width, (y0 + spot[3]) / im.height)


def _monitor(shot, w, tone, colour):
    """A large display on its foot, to stand behind a laptop."""
    light, mid, dark = METALS[tone]
    rim, b = max(2, round(w * 0.003)), round(w * 0.0165)
    sw = w - 2 * (rim + b)
    s, spot = _display(shot, sw, colour, 0)
    h, foot = s.height + 2 * (rim + b), round(w * 0.17)
    im, out = Image.new("RGB", (w, h + foot), mid), Image.new("L", (w, h + foot))
    fw = round(w * 0.235)
    metal = _light((fw, foot), lambda u, v: 0.62 - 0.5 * max(0, 0.35 - v) / 0.35 + 0.22 * math.cos(7 * u) + (0.2 if v > 0.9 else 0))
    im.paste(Image.merge("RGB", [metal.point([round(a + (c - a) * v / 255) for v in range(256)]) for a, c in zip(dark, light)]), ((w - fw) // 2, h))
    out.paste(255, ((w - fw) // 2, h - 20, (w + fw) // 2, h + foot))
    r = w * 0.012
    out.paste(255, (0, 0), _mask((w, h), r))
    im.paste(_dim(mid, 0.95), (0, 0), _mask((w, h), r))
    im.paste(BLACK, (rim, rim), _mask((w - 2 * rim, h - 2 * rim), r - rim))
    im.paste(s, (rim + b, rim + b))
    im.putalpha(out)
    return im, ((rim + b + spot[0]) / w, (rim + b + spot[1]) / im.height, (rim + b + spot[2]) / w, (rim + b + spot[3]) / im.height)


def _tablet(shot, w, tone):
    light, mid, dark = METALS[tone]
    rim, b = max(2, round(w * 0.0045)), round(w * 0.026)
    sw = w - 2 * (rim + b)
    s = shot.convert("RGB").resize((sw, round(shot.height * sw / shot.width)), Image.LANCZOS)
    size = (w, s.height + 2 * (rim + b))
    r = w * 0.036
    edge = _light(size, lambda u, v: 0.55 + 0.45 * math.cos(2 * math.pi * (0.8 * u + 0.7 * v)))
    im = Image.merge("RGB", [edge.point([round(a + (c - a) * v / 255) for v in range(256)]) for a, c in zip(_dim(mid, 0.8), light)])
    im.paste(BLACK, (rim, rim), _mask((w - 2 * rim, size[1] - 2 * rim), r - rim))
    im.paste(s, (rim + b, rim + b), _mask(s.size, w * 0.011))
    q = max(2, round(b * 0.13))
    im.paste((30, 36, 58), (w // 2 - q, rim + b // 2 - q), _mask((2 * q, 2 * q), q))
    im.putalpha(_mask(size, r))
    return im, ((rim + b) / w, (rim + b) / size[1], (rim + b + sw) / w, (rim + b + s.height) / size[1])


# ----------------------------------------------------------------------------- windows
# The buttons of a Mac's window as macOS 27 draws them: glass, with light from below. For light and for dark windows: (at the top,
# in the middle, where the light falls, the edge: left and right on a light window, above and below on a dark one) of each
DOTS = {True: (((250, 107, 96), (250, 126, 117), (247, 143, 136), (199, 15, 14)), ((250, 186, 40), (252, 201, 54), (255, 214, 70), (161, 20, 12)),
               ((96, 207, 39), (131, 215, 91), (158, 223, 125), (14, 91, 12))),
        False: (((249, 92, 80), (246, 80, 70), (240, 104, 98), (253, 176, 166)), ((251, 181, 0), (252, 179, 0), (254, 206, 50), (255, 236, 90)),
                ((48, 194, 8), (0, 188, 0), (80, 195, 59), (150, 242, 124)))}
BAR = 40                # how high a window's bar is, in points; a window counts as 800 points wide, so a phone shows its buttons


@functools.lru_cache(maxsize=12)
def _dot(n, light, size):
    """One of the three buttons (RGBA), size pixels wide."""
    k, im = 64, Image.new("RGBA", (64, 64))
    top, middle, shine, edge = DOTS[light][n]
    mix = lambda a, b, t: [p + (q - p) * min(1, max(0, t)) for p, q in zip(a, b)]
    dots = []
    for i in range(k * k):
        x, y = (i % k + 0.5) / k * 2 - 1, (i // k + 0.5) / k * 2 - 1
        r = math.hypot(x, y)
        col = mix(mix(top, middle, y + 1), shine, 1.15 * math.exp(-(x / (1.1 if light else 0.5)) ** 2 - ((y - 0.6) / 0.45) ** 2))
        col = mix(col, edge, min(1, max(0, (r - 0.87) / 0.08)) * ((x if light else y) / max(r, 0.01)) ** 2)
        dots.append(tuple(map(round, col)) + (255 if r <= 1 else 0,))
    im.putdata(dots)
    return im.resize((size, size), Image.BOX if size <= k else Image.BICUBIC)


def own_bar(shot):
    """Has a screenshot a Mac's three buttons in its upper left corner already?"""
    k = 1000 / shot.width
    s = shot.convert("RGB").crop((0, 0, round(150 / k), min(shot.height, round(90 / k))))
    s = s.resize((150, max(1, round(s.height * k))), Image.BOX)
    likes = (lambda r, g, b: r > 190 and g < 145 and b < 140 and r - g > 90, lambda r, g, b: r > 190 and 140 < g < 225 and b < 130,
             lambda r, g, b: g > 140 and r < 165 and b < 140 and g - r > 50)
    dots = list(zip(*[iter(s.tobytes())] * 3))
    found = [[(i % 150, i // 150) for i, p in enumerate(dots) if like(*p)] for like in likes]
    for top in range(0, s.height - 8, 3):                # row by row: something else below them may have their colours
        rows = [[x for x, y in at if top <= y < top + 20] for at in found]
        if all(len(xs) >= 12 and max(xs) - min(xs) <= 20 for xs in rows):
            a, b, c = (sum(xs) / len(xs) for xs in rows)
            if 7 < b - a < 32 and abs((c - b) - (b - a)) < 3:
                return True
    return False


def window(shot, w, system=None):
    """(the screenshot as a window w pixels wide, see-through round its soft corners; how high the bar over it is). system: "mac"
    draws a bar with the three buttons on the left, "windows" one with its three signs on the right, None none."""
    s, u = shot.convert("RGB").resize((w, round(shot.height * w / shot.width)), Image.LANCZOS), w / 800
    bar, r, hair = round(BAR * u) if system else 0, max(12, round(w * 0.016)), 70
    if system:
        r = round((16 if system == "mac" else 8) * u)
        edge = ImageStat.Stat(s.crop((0, 0, w, max(2, w // 120))))       # the bar goes on with what is at the window's upper edge
        light, calm = 0.3 * edge.mean[0] + 0.59 * edge.mean[1] + 0.11 * edge.mean[2] > 128, max(edge.stddev) < 9
        col = tuple(map(round, edge.mean)) if calm else (246, 246, 248) if light else (38, 39, 44)
        ink, hair = (0, 0, 0) if light else (255, 255, 255), 150 if light else 80
        shade = lambda t: tuple(round(a + (b - a) * t) for a, b in zip(col, ink))
        whole = Image.new("RGB", (w, s.height + bar), col)
        whole.paste(s, (0, bar))
        if system == "mac":
            size = round(14 * u)
            for n in range(3):
                dot = _dot(n, light, size)
                whole.paste(dot, (round((20 + 23 * n) * u - size / 2), round(bar / 2 - size / 2)), dot)
        else:
            k, q = 4, 5.5 * u * 4
            signs = Image.new("L", (round(150 * u) * k, bar * k))
            d, pen = ImageDraw.Draw(signs), round(1.25 * u * k)
            x, y, z = (signs.width - v * u * k for v in (115, 69, 23))
            m = signs.height / 2
            d.line((x - q, m, x + q, m), fill=255, width=pen)
            d.rounded_rectangle((y - q, m - q, y + q, m + q), q * 0.25, outline=255, width=pen)
            d.line((z - q, m - q, z + q, m + q), fill=255, width=pen)
            d.line((z - q, m + q, z + q, m - q), fill=255, width=pen)
            signs = signs.reduce(k)
            whole.paste(shade(0.85), (w - signs.width, 0), signs)
        if not calm:
            ImageDraw.Draw(whole).line((0, bar - 1, w, bar - 1), fill=shade(0.14), width=max(1, round(u)))
        s = whole
    out = Image.new("RGBA", (w + 4, s.height + 4))
    out.paste((255, 255, 255, hair), (0, 0), _mask(out.size, r + 2))
    out.paste(s, (2, 2), _mask(s.size, r))
    return out, bar


def draw(shot, which, w, tone="natural", colour=(70, 90, 160)):
    """(the device with this screen on it, w pixels wide, see-through round it; where the screen is in that picture:
    left, top, right, bottom, 0 to 1). tone: its metal. colour: of the desktop behind a small window."""
    if which.endswith("+"):       # a phone on its side
        im, (a, b, c, d) = _phone(shot.rotate(-90, expand=True), round(w * shot.height / shot.width * 1.02), which[:-1], tone)
        return im.rotate(90, expand=True), (b, 1 - c, d, 1 - a)
    if which in PHONES:
        return _phone(shot, w, which, tone)
    if which in ("macbook", "laptop"):
        return _laptop(shot, w, which == "macbook", tone, colour)
    return _monitor(shot, w, tone, colour) if which == "display" else _tablet(shot, w, tone)


def short_of(shot, scr):
    """How far down a device's picture (0 to 1) its screen is the app's own, None if all of it is. One cut out of an advert can
    lack its lower part (cutout.screen): our picture has to end before that. scr: where the screen is, as draw gives it."""
    share = cutout.real(shot)
    return scr[1] + (scr[3] - scr[1]) * share if share < 1 else None
