"""DynaSage artwork for automated posts.

Both images use the source photo in full colour (slightly richer, so it holds up in a busy
feed) with a fine film grain. Only the portrait gets a faint brand-green light leak top-right:

  landscape 1200x675  - kept for older callers; new posts lead with the source photo itself,
                        linked from where it lives and never stored.
  portrait  1080x1440 - the 3:4 image Buffer posts to Threads, X, Facebook and
                        Instagram: the photo fades into an ink panel with the tag (the
                        pillar: FREE APP, AI TIP, SCAM ALERT), the hook line and the logo
                        (drawn after the grain, so the text stays crisp). For an app from
                        GitHub the photo is a real screen of the app (screen_art).

The automation never calls this without a good on-topic photo (it skips the post instead). Pillow only; the font (Poppins Bold, OFL) and logo live in automation/assets/.
"""
import colorsys
import io
import itertools
import math
import os
import random
import re

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps, ImageStat

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
FONT = os.path.join(ASSETS, "Poppins-Bold.ttf")
LOGO = os.path.join(ASSETS, "logo.png")
MARK = os.path.join(ASSETS, "mark.png")      # round DS emblem

GREEN = (25, 188, 156)      # #19BC9C, the brand green
INK = (22, 22, 23)          # #161617
PAPER = (254, 254, 254)     # #fefefe
SITE = "blog.dynasage.com"
ICON = 0.56                             # our own artwork: the icon's height, as a share of the picture's
ICON_BOTTOM = 0.5 + ICON / 2            # where that icon ends (portrait: `bottom`)


def _font(size):
    return ImageFont.truetype(FONT, size)


def _picture(photo, w, h, focus=0.5, as_is=False):
    """Colour photo, cropped to fill, contrast stretched (hues kept), a little more saturation.
    focus: where the main subject is across the photo (0 left, 0.5 middle, 1 right); the crop
    keeps it in view. as_is: its colours stay as they are (a screen of an app)."""
    if photo is None:
        return _glow(w, h)
    if as_is:
        return ImageOps.fit(photo.convert("RGB"), (w, h), Image.LANCZOS)
    g = ImageOps.fit(photo.convert("RGB"), (w, h), Image.LANCZOS, centering=(min(1.0, max(0.0, focus)), 0.4))
    g = ImageOps.autocontrast(g, cutoff=1, preserve_tone=True)
    g = ImageEnhance.Color(g).enhance(1.2)
    return ImageEnhance.Contrast(g).enhance(1.05)


def _glow(w, h):
    """Stand-in for a missing photo: a soft brand-green glow towards the top right."""
    g = Image.new("L", (w, h))
    px = g.load()
    for y in range(h):
        for x in range(w):
            f = 1 - min(1.0, math.hypot(x - w * 0.8, y - h * 0.2) / (max(w, h) * 0.8))
            px[x, y] = int(150 * f ** 2)
    return ImageOps.colorize(g, black=INK, white=GREEN)


def _leak(im, reach=0.7, strength=170):
    """Green light leak from the top-right corner. Two parts, so it shows on any photo:
    a green tint (visible on light areas) and added green light (visible on dark ones)."""
    w, h = im.size
    small = Image.new("L", (w // 4, h // 4))
    px = small.load()
    sw, sh = small.size
    for y in range(sh):
        for x in range(sw):
            f = max(0.0, 1 - math.hypot((sw - x) / sw, y / sh) / reach)
            px[x, y] = int(strength * f ** 1.7)
    mask = small.resize((w, h), Image.BILINEAR)
    tint = ImageChops.multiply(im, Image.new("RGB", (w, h), (130, 255, 228)))
    light = ImageChops.screen(tint, Image.new("RGB", (w, h), tuple(int(c * 0.55) for c in GREEN)))
    return Image.composite(light, im, mask)


def _grain(im, amount=9):
    """Fine monochrome film grain (overlay blend: mid-tones only, blacks and whites kept)."""
    w, h = im.size
    n = Image.effect_noise((w, h), 64).point(lambda v: 128 + (v - 128) * amount // 64)
    n = n.filter(ImageFilter.GaussianBlur(0.45)).convert("RGB")
    return ImageChops.overlay(im, n)


def _words(text):
    """The words of a title; a number and its unit ("229 MB", "2 lakh") count as one, so no line ends between them."""
    unit = r"(?<=\d) (?=(?:[KMGT]B|[MG]bps|[MG]Hz|fps|km|cm|mm|kg|mAh|lakh|crore|million|billion)\b)"
    return [w.replace("\0", " ") for w in re.sub(unit, "\0", text).split()]


def _wrap(d, text, font, maxw):
    lines, cur = [], ""
    for word in _words(text):
        t = (cur + " " + word).strip()
        if d.textlength(t, font=font) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def _split(d, words, font, n, maxw):
    """The words over exactly n lines, as even as possible (the widest line as narrow as it
    can be), never leaving one word alone on the last line when there is a choice."""
    best = None
    for cut in itertools.combinations(range(1, len(words)), n - 1):
        b = (0,) + cut + (len(words),)
        lines = [" ".join(words[b[i]:b[i + 1]]) for i in range(n)]
        w = max(d.textlength(ln, font=font) for ln in lines)
        if w > maxw:
            continue
        if len(words) > n and b[-1] - b[-2] == 1:
            w += maxw * 0.2
        if best is None or w < best[0]:
            best = (w, lines)
    return best and best[1]


def _fit(d, text, maxw, max_lines, sizes, min_lines=1):
    """Largest size that fits in max_lines, then the narrowest width that keeps that line
    count, so lines come out even (no single word left alone on the last line). A short title
    is spread over at least min_lines lines (as many as it has words) at the same size."""
    for s in sizes:
        f = _font(s)
        lines = _wrap(d, text, f, maxw)
        if len(lines) <= max_lines:
            words = _words(text)
            want = max(len(lines), min(min_lines, max_lines, len(words)))
            return f, _split(d, words, f, want, maxw) or lines
    return f, lines[:max_lines]


def _logo(height):
    lg = Image.open(LOGO).convert("RGBA")
    return lg.resize((round(lg.width * height / lg.height), height), Image.LANCZOS)


def _fade(w, h):
    """Vertical fade mask: clear at the top, opaque at the bottom. Smootherstep curve, so it
    starts and ends with zero slope and never shows a line where it meets the solid panel."""
    m = Image.new("L", (w, h))
    for k in range(h):
        t = k / (h - 1)
        m.paste(int(round(255 * t * t * t * (t * (6 * t - 15) + 10))), (0, k, w, k + 1))
    return m


def _vignette(w, h):
    """Ink shading towards the bottom-left corner, where the emblem sits."""
    m = Image.new("L", (w, h))
    px = m.load()
    for y in range(h):
        for x in range(w):
            f = max(0.0, 1 - math.hypot(x / w, (h - y) / h) / 0.9)
            px[x, y] = int(220 * f ** 1.6)
    return m


def landscape(photo):
    """Blog lead image: no text. Full-bleed colour photo (no light leak), film grain,
    the round DS emblem bottom-left. The post title sits right above it on the page."""
    W, H = 1200, 675
    im = _picture(photo, W, H)
    im.paste(Image.new("RGB", (W, H), INK), (0, 0), _vignette(W, H))
    im = _grain(im)   # no light leak: the photo's own colours, the emblem marks it as ours
    im = im.convert("RGBA")
    mark = Image.open(MARK).convert("RGBA").resize((60, 60), Image.LANCZOS)
    im.alpha_composite(mark, (36, H - 36 - mark.height))
    return im.convert("RGB")


def _fade_top(photo, bottom, W, ph, text):
    """Where the fade on a social image starts (it always ends at ph). Normally 560 px up. If the
    picture's main subject ends lower than that fade leaves clear, it starts later, so the subject stays
    clear: at most 300 px up, and never so late that the headline (its top at `text`) loses its dark
    background. The closer the subject runs to the picture's lower end, where no fade could keep it
    clear, the closer to the normal one again.
    bottom: where the subject ends in the photo (0 top, 1 bottom), None if not known."""
    long, short = ph - 560, ph - 300
    if photo is None or not bottom:
        return long
    k = max(W / photo.width, ph / photo.height)                    # the crop _picture makes
    end = bottom * photo.height * k - (photo.height * k - ph) * 0.4
    free = 0.25                      # the first quarter of the fade is barely visible (up to 10%)
    top = (end - free * ph) / (1 - free)
    if top > short:
        low = free * ph + (1 - free) * short                       # as low as the short fade can keep clear
        top = short - (short - long) * min(1.0, (end - low) / (ph - low))
    return round(max(long, min(top, (text - 0.8 * ph) / 0.2)))     # 94% dark behind the headline


def _star(d, x, y, r, fill):
    """A five-pointed star with softly rounded points, its middle at (x, y)."""
    pts = [(x + (r if i % 2 == 0 else r * 0.45) * math.sin(i * math.pi / 5),
            y - (r if i % 2 == 0 else r * 0.45) * math.cos(i * math.pi / 5)) for i in range(10)]
    d.polygon(pts, fill=fill)
    d.line(pts + pts[:2], fill=fill, width=max(1, round(r * 0.22)), joint="curve")


def _note(im, x, y, stars, text):
    """Next to the label: how many people starred the project on GitHub ("" = not shown), and a word or two."""
    k, r = 4, 13                                     # drawn larger and scaled down: smooth edges
    d, f = ImageDraw.Draw(im), _font(26)
    if stars:
        big = Image.new("L", (2 * (r + 3) * k,) * 2)
        _star(ImageDraw.Draw(big), (r + 3) * k, (r + 4) * k, r * k, 255)
        im.paste((255, 196, 61), (round(x), y - r - 3), big.resize((2 * (r + 3),) * 2, Image.LANCZOS))
        d.text((x + 2 * r + 14, y), stars, font=f, fill=PAPER, anchor="lm")
        x += 2 * r + 14 + d.textlength(stars, font=f) + 24
    d.text((x, y), text, font=f, fill=(176, 178, 184), anchor="lm")


def portrait(photo, title, label, focus=0.5, bottom=None, note=None, as_is=False):
    """The 3:4 social image. note: (stars, words) shown next to the label, for an open-source project."""
    W, H, ph = 1080, 1440, 1000             # photo runs under the panel
    im = Image.new("RGB", (W, H), INK)
    m = 72
    f, lines = _fit(ImageDraw.Draw(im), title, W - 2 * m, 4, range(84, 50, -2), min_lines=3)
    lh = int(f.size * 1.14)
    # Equal space (G) above and below the headline, measured optically: from the label pill to
    # the capitals' top, and from the last line's baseline to the logo row (descenders hang into it)
    G = 44
    lg = _logo(56)
    ink_top = lg.getchannel("A").getbbox()[1]          # the logo's own transparent margin
    last = H - 72 - lg.height + ink_top - G            # baseline of the last line
    first = last - lh * (len(lines) - 1)
    cap = -f.getbbox("H", anchor="ls")[1]              # cap height in pixels
    im.paste(_picture(photo, W, ph, focus, as_is), (0, 0))
    top = _fade_top(photo, bottom, W, ph, first - cap)
    if note:    # the words next to the label need the dark behind them as well: at least 90%
        top = max(ph - 560, min(top, round((first - cap - G - 22 - 0.75 * ph) / 0.25)))
    im.paste(Image.new("RGB", (W, ph - top), INK), (0, top), _fade(W, ph - top))
    im = _grain(_leak(im, reach=0.5, strength=90))   # a faint hint of brand green for the feed
    d = ImageDraw.Draw(im)
    if label:
        lf = _font(24)
        tw = d.textlength(label.upper(), font=lf)
        bot = first - cap - G
        d.rounded_rectangle((m, bot - 44, m + tw + 34, bot), 22, fill=GREEN)
        d.text((m + 17, bot - 22), label.upper(), font=lf, fill=INK, anchor="lm")
        if note:
            _note(im, m + tw + 34 + 26, bot - 22, *note)
    for i, ln in enumerate(lines):
        d.text((m, first + i * lh), ln, font=f, fill=PAPER, anchor="ls")
    im.paste(lg, (m, H - 72 - lg.height), lg)
    d.text((W - m, H - 72 - lg.height // 2), SITE, font=_font(24), fill=GREEN, anchor="rm")
    return im


def _squircle(side, n=5.0, scale=4):
    """Mask of the iOS app icon shape: a superellipse |x|^n + |y|^n <= 1 (Apple's continuous
    corners), drawn 4x larger and scaled down for smooth edges."""
    big = side * scale
    r = big / 2
    pts = []
    for k in range(720):
        t = 2 * math.pi * k / 720
        c, s_ = math.cos(t), math.sin(t)
        pts.append((r + r * math.copysign(abs(c) ** (2 / n), c), r + r * math.copysign(abs(s_) ** (2 / n), s_)))
    m = Image.new("L", (big, big), 0)
    ImageDraw.Draw(m).polygon(pts, fill=255)
    return m.resize((side, side), Image.LANCZOS)


def _reach(side, n=5.0):
    """How far out each pixel of one quarter lies, in the icon's own shape: 0 middle, 1 its edge."""
    half = side / 2
    p = [((half - i - 0.5) / half) ** n for i in range((side + 1) // 2)]
    return [[(a + b) ** (1 / n) for a in p] for b in p]


def _edge_light(icon):
    """True if a light border is painted into the artwork itself, as in newer App Store icons (glass):
    lighter along the rounded corner than both just inside it and outside it."""
    side, g = icon.width, icon.convert("L")

    def tone(at, sx, sy):   # mean along the corner's curve, at this distance from the middle
        v = []
        for k in range(-4, 5):
            t = math.pi / 4 + k * 0.045
            c, s = math.cos(t), math.sin(t)
            r = at / (c ** 5 + s ** 5) ** 0.2
            v.append(g.getpixel((min(side - 1, max(0, round(side / 2 * (1 + sx * r * c)))),
                                 min(side - 1, max(0, round(side / 2 * (1 + sy * r * s)))))))
        return sum(v) / len(v)
    return any(tone(1.015, sx, sy) - max(tone(0.93, sx, sy), tone(1.10, sx, sy)) > 15
               for sx, sy in ((-1, -1), (1, 1), (1, -1), (-1, 1)))


def _fill_edge(icon, start):
    """The artwork carried outwards from just inside its edge (`start`, 0..1): takes away a painted
    border, and fills the see-through corners of an icon that comes already rounded."""
    side = icon.width
    src, out = icon.convert("RGB").load(), icon.convert("RGB")
    px, half = out.load(), side / 2
    for y, row in enumerate(_reach(side)):
        for x, far in enumerate(row):
            if far > start:
                k = start / far
                a, b = int(half - (half - x - 0.5) * k), int(half - (half - y - 0.5) * k)
                for X, A in ((x, a), (side - 1 - x, side - 1 - a)):
                    px[X, y] = src[A, b]
                    px[X, side - 1 - y] = src[A, side - 1 - b]
    return out.convert("RGBA")


def _glass(icon):
    """The glass of an iOS app icon: a thin, even line of light along the edge, as from a lamp at the
    top left (brightest there, softer at the bottom right, gone at the other two corners), a glow just
    inside it, a faint sheen over the top and a little shade inside the lower edge."""
    side, n = icon.width, 5.0
    half, q, wide = side / 2, (side + 1) // 2, side * 0.055
    light, shade = Image.new("L", (side, side)), Image.new("L", (side, side))
    lp, sp = light.load(), shade.load()
    at = [(half - i - 0.5) / half for i in range(q)]
    for y in range(q):
        for x in range(q):
            a, b = at[x], at[y]
            f = (a ** n + b ** n) ** (1 / n)
            if f < 0.85:
                continue
            gx, gy = (a / f) ** (n - 1), (b / f) ** (n - 1)
            g = math.hypot(gx, gy)
            d = (1 - f) / g * half                     # px in from the edge
            if not -2 < d < wide:
                continue
            gx, gy = gx / g, gy / g                    # which way the edge faces here
            t = max(0.0, d) / side
            line = 0.52 * min(1.0, max(0.0, 1.5 - t / 0.0055)) + 0.40 * math.exp(-t / 0.013)
            dark = 0.15 * math.exp(-t / 0.020)
            for X, Y, face in ((x, y, (gx + gy) * 0.7071), (side - 1 - x, y, (gy - gx) * 0.7071),
                               (x, side - 1 - y, (gx - gy) * 0.7071), (side - 1 - x, side - 1 - y, -(gx + gy) * 0.7071)):
                lp[X, Y] = round(255 * line * abs(face) ** 1.5 * (1.0 if face > 0 else 0.62))
                low = gy if Y > half else 0.0
                sp[X, Y] = round(255 * dark * low)
    sheen = Image.linear_gradient("L").resize((side, side)).point([max(0, 22 - v * 44 // 255) for v in range(256)])
    out = icon.convert("RGB")
    out.paste((0, 0, 0), mask=shade)
    out.paste((255, 255, 255), mask=sheen)
    out.paste((255, 255, 255), mask=light)
    return out.convert("RGBA")


def _raised(tile, mark, xy):
    """A logo on an app tile, slightly raised like the layers of an iOS icon: a soft shadow under it
    and light along its upper left edges."""
    side, a = tile.width, mark.getchannel("A")
    sh = Image.new("L", tile.size)
    sh.paste(a.point([v * 70 // 255 for v in range(256)]), (xy[0], xy[1] + round(side * 0.012)))
    tile.paste((10, 10, 40), mask=sh.filter(ImageFilter.GaussianBlur(side * 0.016)))
    w = max(1, round(side * 0.004))
    edge = ImageChops.subtract(a, ImageChops.offset(a, w, w)).filter(ImageFilter.GaussianBlur(w * 0.5))
    mark = mark.copy()
    lit = Image.composite(Image.new("RGB", mark.size, (255, 255, 255)), mark.convert("RGB"), edge.point([v * 130 // 255 for v in range(256)]))
    lit.putalpha(a)
    tile.alpha_composite(lit, xy)


def _hue(im, least=0):
    """A picture's own colour (0..1), from its most colourful visible pixels; None if it is grey, white or
    has many colours, or if less than `least` (0..1) of it is colourful at all."""
    px = [p for p in im.convert("RGBA").resize((64, 64)).getdata() if p[3] > 200]
    px.sort(key=lambda p: max(p[:3]) - min(p[:3]), reverse=True)
    top = [p for p in px[: max(1, len(px) // 4)] if max(p[:3]) - min(p[:3]) > 40]
    hues = [colorsys.rgb_to_hsv(*(v / 255 for v in p[:3]))[0] * 2 * math.pi for p in top]
    cx, sx = sum(map(math.cos, hues)), sum(map(math.sin, hues))
    spread = 1 - math.hypot(cx, sx) / max(1, len(hues))
    return (math.atan2(sx, cx) / (2 * math.pi)) % 1 if len(hues) > least * len(px) and spread <= 0.35 else None


def _rounded(size, r):
    """Mask of a rectangle with round corners, smooth edges."""
    m = Image.new("L", (size[0] * 3, size[1] * 3))
    ImageDraw.Draw(m).rounded_rectangle((0, 0, size[0] * 3 - 1, size[1] * 3 - 1), r * 3, fill=255)
    return m.resize(size, Image.LANCZOS)


def _phone(shot, w):
    """The screenshot on a plain dark phone, w pixels wide."""
    b, r = round(w * 0.028), round(w * 0.135)
    s = shot.convert("RGB").resize((w - 2 * b, round(shot.height * (w - 2 * b) / shot.width)), Image.LANCZOS)
    size = (w, s.height + 2 * b)
    out = Image.new("RGBA", size)
    out.paste((74, 76, 84, 255), (0, 0), _rounded(size, r))
    out.paste((8, 8, 10, 255), (2, 2), _rounded((w - 4, size[1] - 4), r - 2))
    out.paste(s, (b, b), _rounded(s.size, r - b))
    return out


def _window(shot, w):
    """The screenshot as a window: softly rounded corners and a hairline round the edge."""
    s = shot.convert("RGB").resize((w, round(shot.height * w / shot.width)), Image.LANCZOS)
    r = max(12, round(w * 0.016))
    out = Image.new("RGBA", (w + 4, s.height + 4))
    out.paste((255, 255, 255, 70), (0, 0), _rounded(out.size, r + 2))
    out.paste(s, (2, 2), _rounded(s.size, r))
    return out


def screen_art(shot, kind, W=1080, H=1000, icon=None, seed=1):
    """(picture, where the screen ends in it, 0 top to 1 bottom): a real screen of an app, large, on a background
    in the app's own colour, on a phone or as a window ("window") for a computer program. As the upper part of
    the social image (1080x1000) the phone runs on under the text; wider, as a blog picture, all of it is in
    view. No text, no second screen."""
    import scenes
    wide = W > 1.3 * H
    if kind == "phone":
        w = round(min(0.42 * W, (H * 0.9 - 32) * shot.width / shot.height)) if wide else 500
        thing = _phone(shot, w)
    else:
        w = round(min((W * 0.84), H * 0.84 * shot.width / shot.height, shot.width * 1.25)) if wide else W - 2 * 56
        thing = _window(shot, w)
    x = (W - thing.width) // 2
    y = (H - thing.height) // 2 if wide else 70 if kind == "phone" else max(60, (880 - thing.height) // 2)
    h = _hue(icon) if icon else None
    h = _hue(shot, 0.015) if h is None else h     # not from one little green dot on a black screen
    im = _grain(scenes.draw("gradient", W, H, 0.62 if h is None else h, random.Random(seed)), 4).convert("RGBA")
    sh = Image.new("L", (W, H))
    sh.paste(thing.getchannel("A").point(lambda v: 255 * (v > 128) * 150 // 255), (x, y + 22))
    dark = Image.new("RGBA", (W, H), (4, 6, 20, 0))
    dark.putalpha(sh.filter(ImageFilter.GaussianBlur(34)))
    im.alpha_composite(dark)
    layer = Image.new("RGBA", (W, H))
    layer.paste(thing, (x, y))
    im.alpha_composite(layer)
    return im.convert("RGB"), 0.8 if kind == "phone" and not wide else min(1.0, (y + thing.height) / H)


def icon_art(icon, W=2400, H=1350, scene="gradient", seed=1):
    """Blog lead artwork from an app's or project's official icon, used only when no good picture
    of the subject could be found to link to. Like the artwork on Apple news sites: the icon large
    in the middle (a square, solid icon gets an app tile's rounded corners) with a soft shadow, on a
    background in the icon's own colour that suits the story (`scene`, see scenes.py). No text."""
    import scenes   # only needed here: the social images never depend on it
    icon = icon.convert("RGBA")
    side = round(H * ICON)
    clear = 1 - ImageStat.Stat(icon.getchannel("A")).mean[0] / 255
    if clear > 0.12:
        # a see-through logo: on an app tile (white, or dark for a light logo) so it stands out
        vis = [p for p in icon.resize((64, 64)).getdata() if p[3] > 128]
        light = vis and sum(sum(p[:3]) for p in vis) / (3 * len(vis)) > 200
        top, low = ((48, 48, 52), (20, 20, 22)) if light else ((255, 255, 255), (236, 236, 241))
        tile = Image.composite(Image.new("RGB", (side, side), low), Image.new("RGB", (side, side), top),
                               Image.linear_gradient("L").resize((side, side))).convert("RGBA")
        # its own empty margin goes first, so every logo fills the tile alike
        icon = icon.crop(icon.getchannel("A").point(lambda v: 255 * (v > 8)).getbbox())
        mark = ImageOps.contain(icon, (round(side * 0.64), round(side * 0.64)), Image.LANCZOS)
        _raised(tile, mark, ((side - mark.width) // 2, (side - mark.height) // 2))
        icon = tile
    icon = ImageOps.fit(icon, (side, side), Image.LANCZOS)
    if icon.getchannel("A").getextrema()[0] < 250:   # an app icon that comes with its corners cut
        icon = _fill_edge(icon, 0.88)
    elif _edge_light(icon):
        icon = _fill_edge(icon, 0.94)
    # the iOS app icon: its glass and its shape (continuous-corner squircle)
    icon = _glass(icon)
    icon.putalpha(_squircle(side))
    alpha = icon.getchannel("A")
    # one clear colour: shades around it; grey, white or many colours: blue to violet to pink
    h = _hue(icon)
    h = 0.70 if h is None else h

    # a little grain: no banding in the smooth parts
    im = _grain(scenes.draw(scene, W, H, h, random.Random(seed)), 4).convert("RGBA")
    x0, y0 = (W - icon.width) // 2, (H - icon.height) // 2
    sh = Image.new("L", (W, H), 0)
    sh.paste(alpha.point(lambda v: v * 120 // 255), (x0, y0 + round(H * 0.025)))
    shadow = Image.new("RGBA", (W, H), (10, 6, 30, 0))
    shadow.putalpha(sh.filter(ImageFilter.GaussianBlur(H * 0.04)))
    im.alpha_composite(shadow)
    im.alpha_composite(icon, (x0, y0))
    return im.convert("RGB")


def jpeg(im, quality=82):
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=quality, optimize=True, progressive=True)
    return buf.getvalue()


def _open(photo_bytes):
    """Decoded photo, or None if missing, not an image, or too small to use."""
    if not photo_bytes:
        return None
    try:
        photo = Image.open(io.BytesIO(photo_bytes))
        photo.load()
        return photo if min(photo.size) >= 400 else None
    except Exception:
        return None


def usable(photo_bytes):
    return _open(photo_bytes) is not None


def cropped(photo_bytes, min_side=200):
    """The photo itself, untouched apart from a 16:9 crop to 1200x675 (admin posts' default lead
    image). None if it isn't a usable image."""
    try:
        photo = Image.open(io.BytesIO(photo_bytes))
        photo.load()
    except Exception:
        return None
    if min(photo.size) < min_side:
        return None
    photo = ImageOps.exif_transpose(photo).convert("RGB")
    return jpeg(ImageOps.fit(photo, (1200, 675), Image.LANCZOS, centering=(0.5, 0.4)), quality=85)


def render(photo_bytes, title, label):
    """(landscape_jpeg, portrait_jpeg). photo_bytes may be None/unusable -> plain background."""
    photo = _open(photo_bytes)
    return jpeg(landscape(photo)), jpeg(portrait(photo, title, label))
