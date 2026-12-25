"""Backgrounds for our own icon artwork (brandart.icon_art), each one suiting a kind of story.

Everything is drawn here from scratch: no stock pictures, nobody else's artwork, no text. A scene
takes the icon's own hue, so the icon and the background belong together, and a random source, so
two posts with the same scene do not get the same picture. Pillow only.

SCENES maps each name to (what it suits, how it is drawn). "gradient" is the normal one; run.pick_scene
lets the AI choose another only for a story that plainly calls for it, and never one used lately.
"""
import colorsys
import math

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps


# ---------- helpers ----------
def _hsv(h, s, v):
    return tuple(round(c * 255) for c in colorsys.hsv_to_rgb(h % 1, min(1, s), min(1, v)))


def _blend(W, H, base, patches, blur=0.28):
    """A smooth blend: a base colour with large soft patches (x, y, radius, colour), 0..1."""
    w, h = W // 12, H // 12
    im = Image.new("RGB", (w, h), base)
    d = ImageDraw.Draw(im)
    for fx, fy, r, col in patches:
        R = r * h
        d.ellipse((fx * w - R * 1.6, fy * h - R, fx * w + R * 1.6, fy * h + R), fill=col)
    return im.filter(ImageFilter.GaussianBlur(h * blur)).resize((W, H), Image.BICUBIC)


def _deep(W, H, h):
    """A dark blend for the scenes drawn in light."""
    return _blend(W, H, _hsv(h, 0.85, 0.16), ((0.10, 0.05, 0.60, _hsv(h - 0.05, 0.80, 0.42)),
                                              (0.95, 1.00, 0.65, _hsv(h + 0.06, 0.80, 0.46)),
                                              (0.50, 0.50, 0.40, _hsv(h, 0.80, 0.30))))


def _mask(W, H, paint):
    """paint(draw, scale) on a mask twice the size, scaled down: smooth edges."""
    m = Image.new("L", (W * 2, H * 2))
    paint(ImageDraw.Draw(m), 2)
    return m.reduce(2)


def _light(im, mask, col, glow=0):
    """Add light of a colour through a mask, with a soft glow around it (px)."""
    def tint(m):
        return Image.merge("RGB", [m.point([v * c // 255 for v in range(256)]) for c in col])
    if glow:
        im = ImageChops.screen(im, tint(mask.filter(ImageFilter.GaussianBlur(glow))))
    return ImageChops.screen(im, tint(mask))


def _noise(rnd, w, h, first=3, octaves=5):
    """Soft cloudy noise (L)."""
    out = Image.new("L", (w, h), 128)
    for k in range(octaves):
        n = first * 2 ** k
        small = Image.new("L", (n * 16 // 9, n))
        small.putdata([rnd.randrange(256) for _ in range(small.width * small.height)])
        out = Image.blend(out, small.resize((w, h), Image.BICUBIC), 0.5 if k == 0 else 0.42 / k)
    return ImageOps.autocontrast(out, cutoff=2)


def _shadowed(im, card, xy, u, dark=(8, 6, 24), strength=110, drop=16, blur=26):
    """Paste an RGBA card on the picture with a soft shadow under it."""
    sh = Image.new("L", im.size)
    sh.paste(card.getchannel("A").point([v * strength // 255 for v in range(256)]), (xy[0], xy[1] + round(drop * u)))
    im.paste(dark, mask=sh.filter(ImageFilter.GaussianBlur(blur * u)))
    im.paste(card.convert("RGB"), xy, card.getchannel("A"))


# ---------- scenes: (W, H, hue, random) -> RGB picture ----------
def gradient(W, H, h, rnd):
    """A bright, smooth blend of shades of the icon's colour."""
    return _blend(W, H, _hsv(h + 0.02, 0.85, 0.42), (
        (0.12, 0.10, 0.55, _hsv(h - 0.04, 0.70, 0.95)),    # light, top left
        (0.92, 0.95, 0.60, _hsv(h + 0.05, 0.85, 0.62)),    # neighbour shade, bottom right
        (0.85, 0.12, 0.40, _hsv(h + 0.03, 0.50, 0.98)),    # bright, top right
        (0.18, 0.95, 0.45, _hsv(h - 0.02, 0.90, 0.50))))   # deep, bottom left


def space(W, H, h, rnd):
    """A galaxy: a slanted band of glowing dust, thick with stars, on a near-black sky."""
    def band(x):  # height of the band's middle at x (0..1): rises to the right, slightly bent
        return 0.86 - 0.72 * x + 0.10 * math.sin(math.pi * x)
    w, ht, u = W // 4, H // 4, H / 1350

    def strip(width, blur):
        m = Image.new("L", (w, ht))
        ImageDraw.Draw(m).line([(x / 40 * w, band(x / 40) * ht) for x in range(-4, 45)],
                               fill=255, width=round(width * ht), joint="curve")
        return m.filter(ImageFilter.GaussianBlur(blur * ht))
    sky = Image.new("RGB", (w, ht), _hsv(h - 0.04, 0.80, 0.07))
    for m, col in ((strip(0.62, 0.20), _hsv(h - 0.06, 0.85, 0.50)),     # wide, deep
                   (strip(0.34, 0.12), _hsv(h + 0.02, 0.70, 0.80)),     # the band itself
                   (strip(0.10, 0.06), _hsv(h + 0.10, 0.38, 1.00))):    # its bright heart
        dust = _noise(rnd, w, ht).point([min(255, round((v / 255) ** 1.5 * 300)) for v in range(256)])
        sky = _light(sky, ImageChops.multiply(m, dust), col)
    im = sky.resize((W, H), Image.BICUBIC)
    stars, halo = Image.new("RGB", (W, H)), Image.new("RGB", (W, H))
    d, dh = ImageDraw.Draw(stars), ImageDraw.Draw(halo)
    for i in range(5200):
        x = rnd.random()
        y = rnd.gauss(band(x), 0.13) if i % 4 else rnd.random()    # three in four lie in the band
        b = rnd.random() ** 3
        r = (0.6 + 1.5 * b) * u
        c = tuple(round(v * (0.35 + 0.65 * b)) for v in rnd.choice(((255, 255, 255), (205, 220, 255), (255, 232, 214))))
        d.ellipse((x * W - r, y * H - r, x * W + r, y * H + r), fill=c)
        if b > 0.90:  # the brightest few glow
            R = r * 5
            dh.ellipse((x * W - R, y * H - R, x * W + R, y * H + R), fill=tuple(v // 2 for v in c))
    im = ImageChops.screen(im, halo.filter(ImageFilter.GaussianBlur(7 * u)))
    return ImageChops.screen(im, stars.filter(ImageFilter.GaussianBlur(0.6 * u)))


def network(W, H, h, rnd):
    """Points of light joined by lines."""
    im, u = _deep(W, H, h), H / 1350
    for near in (False, True):
        gap, reach = (190, 330) if near else (130, 215)
        pts = []
        for _ in range(4000):
            x, y = rnd.uniform(-0.04, 1.04) * W, rnd.uniform(-0.06, 1.06) * H
            if all(math.hypot(x - a, y - b) > gap * u for a, b, _ in pts):
                pts.append((x, y, rnd.random()))
        lines = sorted((1 - math.hypot(a[0] - b[0], a[1] - b[1]) / (reach * u), a, b)
                       for i, a in enumerate(pts) for b in pts[:i]
                       if math.hypot(a[0] - b[0], a[1] - b[1]) < reach * u)

        def links(d, s):
            for k, a, b in lines:
                d.line((a[0] * s, a[1] * s, b[0] * s, b[1] * s), fill=round(40 + 170 * k), width=round((2.6 if near else 1.6) * u * s))

        def dots(d, s):
            for x, y, b in pts:
                r = (4 + 9 * b * b) * u * (1 if near else 0.6)
                d.ellipse(((x - r) * s, (y - r) * s, (x + r) * s, (y + r) * s), fill=255)
        lm, dm = _mask(W, H, links), _mask(W, H, dots)
        if not near:   # further away: soft and faint
            lm, dm = (m.filter(ImageFilter.GaussianBlur(3 * u)).point([v * 45 // 100 for v in range(256)]) for m in (lm, dm))
        im = _light(im, lm, _hsv(h - 0.03, 0.60, 0.80))
        im = _light(im, dm, _hsv(h - 0.02, 0.25, 1.0), 14 * u if near else 0)
    return im


def circuit(W, H, h, rnd):
    """A circuit board with the icon as its chip: tracks run out from its four sides."""
    im, u = _deep(W, H, h), H / 1350
    half, n, pitch = 0.23 * H, 9, 54 * u
    tracks = []
    for side in range(4):
        room = (W if side < 2 else H) / 2
        spread = (128 if side < 2 else 118) * u
        for i in range(n):
            k = i - (n - 1) / 2
            a = half * 0.6 + 26 * u + (n / 2 - abs(k)) * 40 * u             # where it bends: outer ones first
            a = max(a, half)
            b = a + abs(k) * (spread - pitch)
            end = room * (1.05 if rnd.random() < 0.55 else rnd.uniform(0.72, 0.94))
            end = max(end, b + 30 * u)
            pts = [(half * 0.9, k * pitch), (a, k * pitch), (b, k * spread), (end, k * spread)]
            if side == 0:
                pts = [(W / 2 + x, H / 2 + y) for x, y in pts]
            elif side == 1:
                pts = [(W / 2 - x, H / 2 - y) for x, y in pts]
            elif side == 2:
                pts = [(W / 2 - y, H / 2 + x) for x, y in pts]
            else:
                pts = [(W / 2 + y, H / 2 - x) for x, y in pts]
            tracks.append((pts, end < room))
    live = set(rnd.sample(range(len(tracks)), 13))

    def draw(which):
        def paint(d, s):
            for i, (pts, via) in enumerate(tracks):
                if (i in live) != which:
                    continue
                d.line([(x * s, y * s) for x, y in pts], fill=255, width=round(5 * u * s), joint="curve")
                if via:
                    x, y = pts[-1]
                    r, q = 14 * u, 6 * u
                    d.ellipse(((x - r) * s, (y - r) * s, (x + r) * s, (y + r) * s), fill=255)
                    d.ellipse(((x - q) * s, (y - q) * s, (x + q) * s, (y + q) * s), fill=0)
        return paint

    def pads(d, s):    # a faint grid of solder points
        g = 64 * u
        for a in range(int(W / g) + 1):
            for b in range(int(H / g) + 1):
                x, y, r = (a + 0.5) * g, (b + 0.5) * g, 2.4 * u
                d.ellipse(((x - r) * s, (y - r) * s, (x + r) * s, (y + r) * s), fill=70)
    im = _light(im, _mask(W, H, pads), _hsv(h, 0.40, 1.0))
    im = _light(im, _mask(W, H, draw(False)).point([v * 42 // 100 for v in range(256)]), _hsv(h, 0.70, 0.95))
    return _light(im, _mask(W, H, draw(True)), _hsv(h - 0.04, 0.38, 1.0), 16 * u)


def shield(W, H, h, rnd):
    """A protective mesh of hexagons, some of them lit."""
    im, u = _deep(W, H, h), H / 1350
    R = 92 * u
    cells = []
    for row in range(-1, int(H / (R * 1.5)) + 2):
        for col in range(-1, int(W / (R * math.sqrt(3))) + 2):
            x = (col + 0.5 * (row % 2)) * R * math.sqrt(3)
            y = row * R * 1.5
            near = max(0, 1 - math.hypot(x - W / 2, y - H / 2) / (W * 0.62))
            cells.append((x, y, near, rnd.random()))

    def hexagon(x, y, r, s):
        return [((x + r * math.sin(math.pi / 3 * i)) * s, (y + r * math.cos(math.pi / 3 * i)) * s) for i in range(6)]

    def faces(d, s):
        for x, y, near, v in cells:
            d.polygon(hexagon(x, y, R * 0.93, s), fill=round(18 + 70 * near * v + (95 * near if v > 0.86 else 0)))

    def rims(d, s):
        for x, y, near, v in cells:
            p = hexagon(x, y, R * 0.93, s)
            d.line(p + p[:2], fill=round(38 + 130 * near * (0.4 + 0.6 * v)), width=round(3 * u * s), joint="curve")
    im = _light(im, _mask(W, H, faces), _hsv(h, 0.62, 1.0))
    return _light(im, _mask(W, H, rims), _hsv(h - 0.03, 0.45, 1.0), 9 * u)


def sound(W, H, h, rnd):
    """The bars of a sound wave."""
    im, u = _deep(W, H, h), H / 1350
    step, n = 40 * u, int(W / (40 * u)) + 1
    ph = [rnd.uniform(0, 6.3) for _ in range(4)]
    bars = []
    for i in range(n):
        x = i / (n - 1)
        wave = abs(math.sin(9 * x + ph[0]) * 0.55 + math.sin(23 * x + ph[1]) * 0.30 + math.sin(51 * x + ph[2]) * 0.22)
        bars.append(((i + 0.5) * step, (0.05 + 0.36 * wave * (0.62 + 0.38 * math.sin(math.pi * x)) + rnd.uniform(0, 0.03)) * H))
    for part, dh in ((0, -0.08), (1, -0.02), (2, 0.05), (3, 0.11)):   # the colour drifts across
        def paint(d, s):
            for i, (x, a) in enumerate(bars):
                if min(3, i * 4 // n) == part:
                    r = 11 * u
                    d.rounded_rectangle(((x - r) * s, (H / 2 - a) * s, (x + r) * s, (H / 2 + a) * s), r * s, fill=225)
        im = _light(im, _mask(W, H, paint), _hsv(h + dh, 0.58, 1.0), 20 * u)
    return im


def code(W, H, h, rnd):
    """Lines of code as coloured blocks (no letters), slightly tilted."""
    im, u = _deep(W, H, h), H / 1350
    cols = [_hsv(h, 0.45, 1.0), _hsv(h + 0.12, 0.50, 1.0), _hsv(h + 0.45, 0.45, 0.95), (225, 228, 245), _hsv(h - 0.12, 0.50, 1.0)]
    w, ht = round(W * 1.3), round(H * 1.5)
    page = Image.new("RGBA", (w, ht), (0, 0, 0, 0))
    d = ImageDraw.Draw(page)
    row, y, depth = 64 * u, 0, 0
    while y < ht:
        depth = min(4, max(0, depth + rnd.choice((-1, 0, 0, 1))))
        if rnd.random() < 0.10:      # an empty line now and then
            y += row
            continue
        x, stop = (60 + depth * 84) * u, w * rnd.uniform(0.45, 1.05)
        while x < stop:
            b = rnd.choice((60, 90, 120, 170, 230, 300)) * u
            d.rounded_rectangle((x, y, x + b, y + 26 * u), 13 * u, fill=rnd.choice(cols) + (rnd.randrange(120, 215),))
            x += b + 26 * u
        y += row
    page = page.rotate(8, Image.BICUBIC).crop(((w - W) // 2, (ht - H) // 2, (w - W) // 2 + W, (ht - H) // 2 + H))
    # softer towards the edges, like a screen seen close up
    far = page.filter(ImageFilter.GaussianBlur(7 * u))
    focus = Image.new("L", (W // 8, H // 8))
    ImageDraw.Draw(focus).rectangle((0, H // 8 * 0.24, W // 8, H // 8 * 0.76), fill=255)
    page = Image.composite(page, far, focus.filter(ImageFilter.GaussianBlur(H / 8 * 0.12)).resize((W, H), Image.BICUBIC))
    im.paste(page.convert("RGB"), mask=page.getchannel("A").point([v * 72 // 100 for v in range(256)]))
    return im


def lights(W, H, h, rnd):
    """Soft discs of light, like a camera out of focus."""
    im, u = _deep(W, H, h), H / 1350
    for size, count, blur in ((190, 16, 15), (120, 26, 7), (64, 30, 3)):     # large and soft, then small and sharp
        for dh in (-0.08, 0.0, 0.08, 0.16):
            spots = [(rnd.random() * W, rnd.random() * H, rnd.uniform(0.6, 1.15) * size * u, rnd.randrange(34, 118))
                     for _ in range(count // 4)]

            def paint(d, s):
                for x, y, r, v in sorted(spots, key=lambda p: p[3]):
                    d.ellipse(((x - r) * s, (y - r) * s, (x + r) * s, (y + r) * s), fill=min(255, round(v * 1.45)))
                    q = r - 5 * u
                    d.ellipse(((x - q) * s, (y - q) * s, (x + q) * s, (y + q) * s), fill=v)
            im = _light(im, _mask(W, H, paint).filter(ImageFilter.GaussianBlur(blur * u)), _hsv(h + dh, 0.52, 1.0))
    return im


def _sheet(w, h, s, rnd, paper, ink):
    """A sheet of paper with lines for its text and maybe a picture (all blocks, no letters)."""
    im = Image.new("RGBA", (w * s, h * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w * s - 1, h * s - 1), w * s * 0.05, fill=paper + (255,))
    m, t = w * 0.12, h * 0.055
    d.rounded_rectangle((m * s, m * s, w * rnd.uniform(0.5, 0.75) * s, (m + t * 0.62) * s), t * 0.3 * s, fill=ink + (235,))
    y = m + t * 1.7
    if rnd.random() < 0.6:
        d.rounded_rectangle((m * s, y * s, (w - m) * s, (y + h * 0.26) * s), w * 0.03 * s, fill=ink + (90,))
        y += h * 0.26 + t * 0.9
    while y < h - m:
        d.rounded_rectangle((m * s, y * s, (w - m) * rnd.choice((1, 1, 0.94, 0.7)) * s, (y + t * 0.34) * s), t * 0.17 * s, fill=ink + (120,))
        y += t
    return im


def paper(W, H, h, rnd):
    """Sheets of paper lying around the icon."""
    im, u = gradient(W, H, h, rnd), H / 1350
    spots = [(0.06, 0.20), (0.25, 0.02), (0.76, 0.05), (0.96, 0.26), (0.03, 0.82), (0.24, 0.96), (0.50, 1.04),
             (0.77, 0.94), (0.98, 0.80), (0.50, -0.06), (0.19, 0.52), (0.82, 0.52)]
    for fx, fy in spots:
        w, ht = round(330 * u), round(440 * u)
        card = _sheet(w, ht, 2, rnd, _hsv(h, rnd.uniform(0.02, 0.10), 1.0), _hsv(h, 0.55, 0.72))
        card = card.rotate(rnd.uniform(-24, 24), Image.BICUBIC, expand=True)
        card = card.resize((card.width // 2, card.height // 2), Image.LANCZOS)
        _shadowed(im, card, (round((fx + rnd.uniform(-0.015, 0.015)) * W - card.width / 2),
                             round((fy + rnd.uniform(-0.02, 0.02)) * H - card.height / 2)), u)
    return im


def _card(w, h, s, col, col2):
    """A blank payment card: a chip, contactless waves, blocks where the numbers would be."""
    W, H = w * s, h * s
    ramp = Image.linear_gradient("L").rotate(90).resize((W, H))
    face = Image.composite(Image.new("RGB", (W, H), col2), Image.new("RGB", (W, H), col), ramp)
    d = ImageDraw.Draw(face, "RGBA")   # on an RGB picture: see-through colours blend
    d.ellipse((W * 0.45, -H * 0.9, W * 1.35, H * 0.75), fill=(255, 255, 255, 20))
    d.ellipse((W * 0.62, -H * 0.6, W * 1.55, H * 1.0), fill=(255, 255, 255, 18))
    x, y, cw, ch = W * 0.09, H * 0.30, W * 0.14, H * 0.18
    d.rounded_rectangle((x, y, x + cw, y + ch), ch * 0.18, fill=(238, 214, 150, 255))
    for a, b in (((x, y + ch * 0.35), (x + cw * 0.34, y + ch * 0.35)), ((x, y + ch * 0.65), (x + cw * 0.34, y + ch * 0.65)),
                 ((x + cw * 0.66, y + ch * 0.35), (x + cw, y + ch * 0.35)), ((x + cw * 0.66, y + ch * 0.65), (x + cw, y + ch * 0.65))):
        d.line(a + b, fill=(150, 120, 60, 255), width=max(1, round(H * 0.007)))
    d.rounded_rectangle((x + cw * 0.34, y + ch * 0.18, x + cw * 0.66, y + ch * 0.82), ch * 0.1, outline=(150, 120, 60, 255), width=max(1, round(H * 0.007)))
    for i in range(3):
        r = H * (0.045 + 0.038 * i)
        cx, cy = x + cw * 1.28, y + ch / 2
        d.arc((cx - r, cy - r, cx + r, cy + r), -48, 48, fill=(255, 255, 255, 200), width=max(2, round(H * 0.013)))
    for g in range(4):
        gx = W * (0.09 + 0.205 * g)
        d.rounded_rectangle((gx, H * 0.60, gx + W * 0.165, H * 0.655), H * 0.027, fill=(255, 255, 255, 170))
    d.rounded_rectangle((W * 0.09, H * 0.80, W * 0.42, H * 0.845), H * 0.022, fill=(255, 255, 255, 120))
    d.rounded_rectangle((W * 0.74, H * 0.80, W * 0.90, H * 0.845), H * 0.022, fill=(255, 255, 255, 120))
    shape = Image.new("L", (W, H))
    ImageDraw.Draw(shape).rounded_rectangle((0, 0, W - 1, H - 1), H * 0.085, fill=255)
    face.putalpha(shape)
    return face


def cards(W, H, h, rnd):
    """Blank payment cards floating around the icon."""
    im, u = gradient(W, H, h, rnd), H / 1350
    for i, (fx, fy, tilt) in enumerate(((0.13, 0.16, -14), (0.88, 0.14, 12), (0.10, 0.80, 11), (0.90, 0.82, -13),
                                        (0.50, -0.02, 5), (0.50, 1.03, -5))):
        w, ht = round(640 * u), round(404 * u)
        dh = rnd.choice((-0.10, -0.05, 0.05, 0.10))
        dark = rnd.random() < 0.3
        card = _card(w, ht, 2, _hsv(h + dh, 0.75, 0.22 if dark else 0.72), _hsv(h + dh * 1.6, 0.70, 0.36 if dark else 0.95))
        card = card.rotate(tilt + rnd.uniform(-6, 6), Image.BICUBIC, expand=True)
        card = card.resize((card.width // 2, card.height // 2), Image.LANCZOS)
        _shadowed(im, card, (round((fx + rnd.uniform(-0.02, 0.02)) * W - card.width / 2), round(fy * H - card.height / 2)), u,
                  strength=130, drop=22, blur=30)
    return im


def windows(W, H, h, rnd):
    """Glass app windows floating around the icon."""
    im, u = gradient(W, H, h, rnd), H / 1350
    for fx, fy, fw, fh in ((0.17, 0.26, 0.36, 0.44), (0.84, 0.24, 0.34, 0.40), (0.14, 0.80, 0.34, 0.42), (0.86, 0.78, 0.38, 0.46)):
        w, ht, s = round(fw * W), round(fh * H), 2
        x0, y0 = round((fx + rnd.uniform(-0.02, 0.02)) * W - w / 2), round((fy + rnd.uniform(-0.02, 0.02)) * H - ht / 2)
        shape = Image.new("L", (w * s, ht * s))
        ImageDraw.Draw(shape).rounded_rectangle((0, 0, w * s - 1, ht * s - 1), 30 * u * s, fill=255)
        shape = shape.reduce(s)
        sh = Image.new("L", (W, H))
        sh.paste(shape.point([v * 90 // 255 for v in range(256)]), (x0, y0 + round(20 * u)))
        im.paste((8, 6, 24), mask=sh.filter(ImageFilter.GaussianBlur(34 * u)))
        # frosted glass: what is behind it, blurred and lighter
        glass = im.crop((x0, y0, x0 + w, y0 + ht)).filter(ImageFilter.GaussianBlur(30 * u))
        glass = Image.blend(glass, Image.new("RGB", (w, ht), (255, 255, 255)), 0.24)
        top = Image.new("RGBA", (w * s, ht * s), (255, 255, 255, 0))
        d = ImageDraw.Draw(top)

        def bar(x, y, bw, bh, a):
            d.rounded_rectangle((x * s, y * s, (x + bw) * s, (y + bh) * s), min(bh / 2, 16 * u) * s, fill=(255, 255, 255, a))
        for i in range(3):
            d.ellipse(((30 + 34 * i) * u * s, 28 * u * s, (52 + 34 * i) * u * s, 50 * u * s), fill=(255, 255, 255, 210))
        side = w * 0.27
        y = 92 * u
        while y < ht - 40 * u:           # a list down the side
            bar(30 * u, y, side * rnd.uniform(0.5, 0.78), 18 * u, 120)
            y += 46 * u
        bar(side + 24 * u, 88 * u, w - side - 54 * u, ht * 0.34, 78)
        y = 88 * u + ht * 0.34 + 30 * u
        while y < ht - 40 * u:
            bar(side + 24 * u, y, (w - side - 54 * u) * rnd.uniform(0.45, 1), 18 * u, 120)
            y += 46 * u
        d.rounded_rectangle((1, 1, w * s - 2, ht * s - 2), 30 * u * s, outline=(255, 255, 255, 120), width=round(2 * u * s))
        top = top.resize((w, ht), Image.LANCZOS)
        glass.paste((255, 255, 255), mask=top.getchannel("A"))
        im.paste(glass, (x0, y0), shape)
    return im


def terrain(W, H, h, rnd):
    """The height lines of a map."""
    im, u = _deep(W, H, h), H / 1350
    cw, ch = 192, 108
    hills = [(rnd.uniform(-0.1, 1.1) * cw, rnd.uniform(-0.1, 1.1) * ch, rnd.uniform(9, 26), rnd.choice((1, 1, -0.7)) * rnd.uniform(0.5, 1))
             for _ in range(26)]
    z = [[sum(a * math.exp(-((x - hx) ** 2 + (y - hy) ** 2) / (2 * r * r)) for hx, hy, r, a in hills)
          for x in range(cw + 1)] for y in range(ch + 1)]
    lo, hi = min(map(min, z)), max(map(max, z))
    sx, sy, levels = W / cw, H / ch, 21

    def lines(heavy):
        def paint(d, s):
            for n in range(1, levels):
                if (n % 5 == 0) != heavy:
                    continue
                v = lo + (hi - lo) * n / levels
                for y in range(ch):
                    for x in range(cw):
                        c = ((x, y, z[y][x]), (x + 1, y, z[y][x + 1]), (x + 1, y + 1, z[y + 1][x + 1]), (x, y + 1, z[y + 1][x]))
                        cut = []
                        for a, b in zip(c, c[1:] + c[:1]):
                            if (a[2] < v) != (b[2] < v):
                                t = (v - a[2]) / (b[2] - a[2])
                                cut.append(((a[0] + (b[0] - a[0]) * t) * sx * s, (a[1] + (b[1] - a[1]) * t) * sy * s))
                        for i in range(0, len(cut) - 1, 2):
                            d.line(cut[i] + cut[i + 1], fill=255, width=round((4.4 if heavy else 2.4) * u * s))
        return paint
    im = _light(im, _mask(W, H, lines(False)).point([v * 50 // 100 for v in range(256)]), _hsv(h, 0.50, 1.0))
    return _light(im, _mask(W, H, lines(True)), _hsv(h - 0.03, 0.35, 1.0), 12 * u)


# The gradient is the house look. The others are for the odd story whose subject plainly calls for one.
SCENES = {
    "gradient": ("the normal choice: a plain blend of the icon's own colour", gradient),
    "space": ("space and astronomy, or a product named after a star, planet, galaxy or the sky", space),
    "network": ("Wi-Fi, routers, VPNs, mesh networks, sending files between devices", network),
    "circuit": ("chips, processors, computer hardware, AI that runs on your own computer", circuit),
    "shield": ("password managers, encryption, antivirus, firewalls, data breaches", shield),
    "sound": ("music players, podcasts, radio, voice recording, audio editing", sound),
    "code": ("programming, code editors, terminals", code),
    "lights": ("photography, cameras, photo libraries, film making", lights),
    "paper": ("PDF tools, documents, note taking, e-books, translating documents", paper),
    "cards": ("payments, bank cards, wallets, shopping checkout, payment fraud", cards),
    "windows": ("window managers, desktop launchers, screenshots, clipboard tools", windows),
    "terrain": ("maps, navigation, hiking, cycling and the outdoors", terrain),
}


def draw(name, W, H, h, rnd):
    """The named scene (an unknown name: the gradient)."""
    return SCENES.get(name, SCENES["gradient"])[1](W, H, h, rnd)
