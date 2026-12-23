"""DynaSage artwork for automated posts.

Both images use the source photo in full colour (slightly richer, so it holds up in a busy
feed) with a fine film grain. Only the portrait gets a faint brand-green light leak top-right:

  landscape 1200x675  - kept for older callers; new posts lead with the source photo itself,
                        linked from where it lives and never stored.
  portrait  1080x1440 - the 3:4 image Make/Buffer posts to Threads, X, Facebook and
                        Instagram: the photo fades into an ink panel with the tag (the
                        pillar: FREE TOOL, AI TIP, SCAM ALERT), the hook line and the logo
                        (drawn after the grain, so the text stays crisp).

The automation never calls this without a good on-topic photo (it skips the post instead). Pillow only; the font (Poppins Bold, OFL) and logo live in automation/assets/.
"""
import io
import itertools
import math
import os

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
FONT = os.path.join(ASSETS, "Poppins-Bold.ttf")
LOGO = os.path.join(ASSETS, "logo.png")
MARK = os.path.join(ASSETS, "mark.png")      # round DS emblem

GREEN = (25, 188, 156)      # #19BC9C, the brand green
INK = (22, 22, 23)          # #161617
PAPER = (254, 254, 254)     # #fefefe
SITE = "blog.dynasage.com"


def _font(size):
    return ImageFont.truetype(FONT, size)


def _picture(photo, w, h, focus=0.5):
    """Colour photo, cropped to fill, contrast stretched (hues kept), a little more saturation.
    focus: where the main subject is across the photo (0 left, 0.5 middle, 1 right); the crop
    keeps it in view."""
    if photo is None:
        return _glow(w, h)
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


def _wrap(d, text, font, maxw):
    lines, cur = [], ""
    for word in text.split():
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
            want = max(len(lines), min(min_lines, max_lines, len(text.split())))
            return f, _split(d, text.split(), f, want, maxw) or lines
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


def portrait(photo, title, label, focus=0.5):
    W, H, ph, fh = 1080, 1440, 1000, 560    # photo runs under the panel; fade is fh tall
    im = Image.new("RGB", (W, H), INK)
    im.paste(_picture(photo, W, ph, focus), (0, 0))
    im.paste(Image.new("RGB", (W, fh), INK), (0, ph - fh), _fade(W, fh))
    im = _grain(_leak(im, reach=0.5, strength=90))   # a faint hint of brand green for the feed
    d = ImageDraw.Draw(im)
    m = 72
    f, lines = _fit(d, title, W - 2 * m, 4, range(84, 50, -2), min_lines=3)
    lh = int(f.size * 1.14)
    # Equal space (G) above and below the headline, measured optically: from the label pill to
    # the capitals' top, and from the last line's baseline to the logo row (descenders hang into it)
    G = 44
    lg = _logo(56)
    ink_top = lg.getchannel("A").getbbox()[1]          # the logo's own transparent margin
    last = H - 72 - lg.height + ink_top - G            # baseline of the last line
    first = last - lh * (len(lines) - 1)
    cap = -f.getbbox("H", anchor="ls")[1]              # cap height in pixels
    if label:
        lf = _font(24)
        tw = d.textlength(label.upper(), font=lf)
        bot = first - cap - G
        d.rounded_rectangle((m, bot - 44, m + tw + 34, bot), 22, fill=GREEN)
        d.text((m + 17, bot - 22), label.upper(), font=lf, fill=INK, anchor="lm")
    for i, ln in enumerate(lines):
        d.text((m, first + i * lh), ln, font=f, fill=PAPER, anchor="ls")
    im.paste(lg, (m, H - 72 - lg.height), lg)
    d.text((W - m, H - 72 - lg.height // 2), SITE, font=_font(24), fill=GREEN, anchor="rm")
    return im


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
