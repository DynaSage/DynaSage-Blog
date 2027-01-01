"""What stands behind the phones and computers of our own pictures: a real place, as a good camera would have taken it. drawings.py
draws the place. Here it gets what a lens, a film and a film laboratory add to it, in this order:

  lens    out of focus: in linear light every bright spot becomes a disc (bokeh), so lamps and windows stay the nicest part. Never
          so strong that the place cannot be told any more: then it would be a plain gradient again.
  glow    the light that spreads round lamps and windows, close to them with the red edge of film (halation).
  look    the colour grade: coloured shadows, coloured lights, and the other hues pulled towards the line between the two, as in
          the cinema. There is one look for every light of drawings.LIGHTS.
  shade   darker in the corners, below, and where a white card will stand.
  grain   the clumps of film."""
import functools
import math
import random

from PIL import Image, ImageChops, ImageEnhance, ImageFilter, ImageMath, ImageStat

BLUR = 9            # radius of the discs in a picture 800 wide
GRAIN = 7.5         # how far the middle tones move, of 255
# light: (colour of the shadows, colour of the lights, contrast, how light black is, strength of the colours, what is left of the other hues)
LOOKS = {
    "morning": ((40, 82, 116), (255, 204, 160), 0.50, 0.045, 1.00, 0.70),
    "noon": ((14, 88, 108), (255, 212, 140), 0.70, 0.030, 1.15, 0.70),
    "golden": ((10, 76, 92), (255, 182, 96), 0.65, 0.030, 1.08, 0.55),
    "dusk": ((34, 58, 116), (255, 168, 126), 0.60, 0.040, 0.95, 0.90),
    "night": ((12, 50, 98), (255, 190, 116), 0.65, 0.030, 1.00, 0.60),
    "rain": ((14, 66, 88), (255, 172, 96), 0.70, 0.030, 0.95, 0.50),
    "lanterns": ((20, 56, 74), (255, 164, 92), 0.60, 0.040, 1.05, 0.75),
    "pastel": ((70, 122, 126), (255, 214, 200), 0.30, 0.070, 0.95, 0.80),
    "neon": ((36, 36, 118), (255, 132, 170), 0.65, 0.040, 1.05, 0.95),
    "green": ((12, 70, 64), (252, 220, 138), 0.60, 0.035, 1.05, 0.75),
}


def _each(f, **bands):
    """A calculation with whole pictures of floating point numbers."""
    return ImageMath.lambda_eval(f, **bands)


def lens(im, r=BLUR, boost=5.0, knee=0.5):
    """The picture out of focus: the mean of itself, moved to every point of a disc of radius r. Lights brighter than `knee`
    count up to `boost` times as much, as they do in front of a real lens, where no picture has cut them off at white."""
    w, h = im.size
    grey = ImageStat.Stat(im.convert("L").resize((32, 18), Image.BOX)).mean[0]
    boost *= max(0.12, min(1, 1.35 - grey / 105))                   # a bright day has no lamps to bring out
    big = im.resize((w + 2 * r, h + 2 * r), Image.BICUBIC).filter(ImageFilter.GaussianBlur(2))      # something to fold in at the edges
    big.paste(im, (r, r))
    rings = max(3, round(r / 1.7))
    points = [(0, 0)] + [(r * k / rings * math.cos(math.pi * i / (3 * k)), r * k / rings * math.sin(math.pi * i / (3 * k)))
                         for k in range(1, rings + 1) for i in range(6 * k)]
    out = []
    for band in big.split():
        light = _each(lambda a: (a["v"] / 255.0) ** 2.2, v=band.convert("F"))
        light = _each(lambda a: a["v"] + (a["v"] > knee) * (a["v"] - knee) * boost, v=light)
        total = None
        for x, y in points:
            one = ImageChops.offset(light, round(x), round(y))
            total = one if total is None else _each(lambda a: a["t"] + a["o"], t=total, o=one)
        out.append(_each(lambda a: a["min"](a["max"](a["t"] / len(points), 0.0), 1.0) ** (1 / 2.2) * 255.0, t=total).convert("L"))
    return Image.merge("RGB", out).filter(ImageFilter.GaussianBlur(1.3)).crop((r, r, r + w, r + h))


def cover(im, size, zoom=1.0, x=0.5, y=0.5):
    """The picture filling `size`; x and y say which part stays when something has to go (0 left or top, 1 right or bottom)."""
    w, h = size
    k = max(w / im.width, h / im.height) * zoom
    im = im.resize((math.ceil(im.width * k), math.ceil(im.height * k)), Image.LANCZOS)
    left, top = round((im.width - w) * x), round((im.height - h) * y)
    return im.crop((left, top, left + w, top + h))


def slope(size, angle):
    """Grey from 0 to 255 in one direction: 0 degrees from left to right, 90 from top to bottom."""
    w, h = 64, 36
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    v = [(x / (w - 1) - 0.5) * c * size[0] / size[1] + (y / (h - 1) - 0.5) * s for y in range(h) for x in range(w)]
    low, high = min(v), max(v)
    m = Image.new("L", (w, h))
    m.putdata([round(255 * (q - low) / (high - low)) for q in v])
    return m.resize(size, Image.BICUBIC)


def _soft(low, high, x):
    """0 below low, 1 above high, a soft step between them."""
    t = min(1.0, max(0.0, (x - low) / (high - low)))
    return t * t * (3 - 2 * t)


def _light(c):
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def glow(im, much=0.30):
    """The light that spreads round lamps and windows: a wide soft one and, close to them, the red one of film."""
    small = (im.width // 4, im.height // 4)
    far = im.resize(small, Image.BOX).filter(ImageFilter.GaussianBlur(small[0] * 0.035)).resize(im.size, Image.BICUBIC)
    hot = im.convert("L").point([round(255 * _soft(150, 245, v)) for v in range(256)]).resize(small, Image.BOX)
    hot = hot.filter(ImageFilter.GaussianBlur(small[0] * 0.013)).resize(im.size, Image.BICUBIC)
    red = Image.merge("RGB", [hot.point([round(v * much * c) for v in range(256)]) for c in (1.0, 0.36, 0.14)])
    return ImageChops.screen(Image.blend(im, ImageChops.screen(im, far), much * 0.55), red)


@functools.lru_cache(maxsize=None)
def look(light):
    """The colour grade of a light, as the table a film laboratory uses (3D LUT). Use: im.filter(look("dusk"))."""
    dark, lit, contrast, black, strong, others = LOOKS[light]
    dark, lit = ([v / 255 for v in c] for c in (dark, lit))
    dark, lit = ([v - _light(c) for v in c] for c in (dark, lit))       # only their colour, without their light
    n = math.hypot(lit[2], lit[0])
    ax, ay = lit[2] / n, lit[0] / n         # from the colour of the lights to its opposite, in the plane (blue - light, red - light)

    def one(r, g, b):
        r, g, b = ((x + contrast * (x * x * (3 - 2 * x) - x)) ** 0.9 for x in (r, g, b))
        y = _light((r, g, b))
        u, v = b - y, r - y
        k = u * ax + v * ay
        u, v = k * ax + others * (u - k * ax), k * ay + others * (v - k * ay)
        m = 1.16 * strong / (1 + 0.85 * math.hypot(u, v))               # film never gets as strong a colour as a screen
        low = (1 - y) ** 2 * (0.30 + 0.70 * min(1, y / 0.18)) * 0.62    # black itself stays nearly black
        high = _soft(0.30, 1.0, y) * 0.42
        u, v = u * m + dark[2] * low + lit[2] * high, v * m + dark[0] * low + lit[0] * high
        y *= 1 - 0.16 * min(1, 1.6 * math.hypot(u, v))                  # strong colours are dense on film, not bright
        r, b = y + v, y + u
        return tuple(min(1.0, max(0.0, black + (0.965 - black) * x)) for x in (r, (y - 0.2126 * r - 0.0722 * b) / 0.7152, b))
    return ImageFilter.Color3DLUT.generate(25, one)


def shade(im, side="", beside=0.28, low=0.14, corners=0.34):
    """Darker in the corners, towards the lower edge, and on the side where a white card stands ("left" or "right")."""
    n = 64
    k = Image.new("L", (n, n))
    k.putdata([round(255 * (1 - corners * (2 * ((x / (n - 1) - 0.5) ** 2 + (y / (n - 1) - 0.5) ** 2)) ** 1.35)) for y in range(n) for x in range(n)])
    k = ImageChops.multiply(k.resize(im.size, Image.BICUBIC), slope(im.size, 90).point([round(255 - 255 * low * (v / 255) ** 2) for v in range(256)]))
    if side:
        m = slope(im.size, 0 if side == "right" else 180)
        k = ImageChops.multiply(k, m.point([round(255 - 255 * beside * (v / 255) ** 1.4) for v in range(256)]))
    return ImageChops.multiply(im, Image.merge("RGB", (k, k, k)))


def grain(im, much=GRAIN):
    """Grain as fine as that of a good camera in the evening: two sizes, strongest in the middle tones, a little different in every
    colour."""
    size = max(0.8, im.width / 1600)

    def noise(r):
        n = Image.effect_noise(im.size, 72).filter(ImageFilter.GaussianBlur(r * size))
        return n.convert("F"), ImageStat.Stat(n.resize((im.width, im.height // 4), Image.NEAREST)).stddev[0]
    (fine, a), (coarse, b), (own, c) = noise(0.34), noise(0.70), noise(0.42)
    both = _each(lambda q: (q["s"] - 128.0) * (0.92 / a) + (q["l"] - 128.0) * (0.28 / b), s=fine, l=coarse)
    weight = [round(255 * min(1, 0.34 + 2.7 * t * (1 - t) if t < 0.5 else 0.16 + 3.4 * t * (1 - t))) for t in (v / 255 for v in range(256))]
    out = []
    for i, band in enumerate(im.split()):
        out.append(_each(lambda q: q["min"](q["max"](q["v"] + (q["n"] + (q["o"] - 128.0) * (0.30 / c)) * q["w"] * (much / 255.0), 0), 255),
                         v=band.convert("F"), n=both, o=ImageChops.offset(own, 211 * i, 97 * i), w=band.point(weight).convert("F")).convert("L"))
    return Image.merge("RGB", out)


def _border(g):
    """How many rows at the top of a grey picture are not the place but paper or a black bar: one flat colour that ends within a
    few rows, or with the soft shadow of a print. 0 if there is none. A sky changes slowly and a dark wall is never quite flat:
    they stay."""
    def row(y):
        line = g.crop((0, y, g.width, y + 1))
        s = ImageStat.Stat(line)
        return s.mean[0], s.stddev[0], line
    paper, rough, _ = row(0)
    if rough > 6:
        return 0
    like, end, sure = [255 * (abs(v - paper) <= 12) for v in range(256)], 0, True
    for y in range(g.height * 45 // 100):
        mean, rough, _ = row(y)
        if rough > 6 or abs(mean - paper) > 12:
            end = y
            break
        sure = sure and rough <= 1.5 and abs(mean - paper) <= 2
    if not end:
        return 0
    cut = end if sure and end >= g.height * 0.02 else 0        # nothing in a real place is that flat
    for y in range(end, min(g.height, end + max(3, g.height * 8 // 100))):
        mean, rough, line = row(y)
        if rough >= 16 and ImageStat.Stat(line.point(like)).mean[0] < 64:       # hardly any paper left: the place begins
            return y
        if abs(mean - paper) > 40:
            cut = cut or y
    return cut


def _inside(im):
    """(left, top, right, bottom) of the place itself. Some models leave a thin edge round it, and now and then one draws it like
    a print with a white border or a film with black bars."""
    g, trim, more = im.convert("L"), round(min(im.size) * 0.012), round(min(im.size) * 0.015)
    cut = lambda g: [n + trim + more * (n > 0) for n in (_border(g), _border(g.transpose(Image.FLIP_TOP_BOTTOM)))]
    top, low = cut(g)
    if top + low >= g.height:
        return 0, 0, 0, 0
    left, right = cut(g.crop((0, top, g.width, g.height - low)).transpose(Image.TRANSPOSE))
    return (left, top, im.width - right, im.height - low) if left + right < im.width else (0, 0, 0, 0)


def _plain(pic):
    """A drawing without what is not the place."""
    im = pic.convert("RGB")
    box = _inside(im)
    return im.crop(box) if box[2] else im


def worth(pic):
    """How much a drawn place has to offer out of focus: light and dark, colours, things to tell apart. 0 for a plain wall, and
    when less than half of it is the place. One without a border goes before one that had to lose it."""
    left, top, right, low = _inside(pic)
    part = (right - left) * (low - top) / (pic.width * pic.height)
    if part < 0.5:
        return 0.0
    im = cover(_plain(pic), (160, 90)).filter(ImageFilter.GaussianBlur(2.2))
    light = ImageStat.Stat(im.convert("L"))
    edges = ImageStat.Stat(im.convert("L").filter(ImageFilter.FIND_EDGES).crop((2, 2, 158, 88))).mean[0]
    colour = ImageStat.Stat(im.convert("HSV").split()[1]).mean[0]
    washed = max(0, light.mean[0] - 165) + max(0, 32 - light.mean[0])       # nearly white or nearly black
    return max(0.0, light.stddev[0] + 4 * edges + 0.12 * colour - 1.5 * washed) * (1 if part > 0.9 else 0.8)


WORTH = 30          # less than that is a wall, a sky or fog: the patterns of app_art.py are better then


def best(pics):
    """The number of the drawing that makes the best background, or None if there is no good one."""
    marks = [(worth(p), -i) for i, p in enumerate(pics) if p]
    top = max(marks, default=(0, 0))
    return -top[1] if top[0] >= WORTH else None


def behind(pic, size, seed=1, side="", light="", bright=92, zoom=1.06):
    """The place as a background of `size`. side: where the white card will stand. light: which look it gets (LOOKS), or the one it
    was drawn in (run.drawn_place notes it). bright: how light it is on average (0 to 255), so that the same white card stands out
    in a market at noon and at night."""
    rnd = random.Random(seed)
    small = (size[0] // 2, size[1] // 2)
    im = cover(_plain(pic), small, zoom, rnd.uniform(0.3, 0.7), rnd.uniform(0.15, 0.5))
    im = lens(im, max(4, round(BLUR * max(small) / 800)))
    now = ImageStat.Stat(im.convert("L")).mean[0]
    im = ImageEnhance.Brightness(im).enhance(max(0.75, min(1.45, (bright / max(1, now)) ** 0.55)))
    light = light or pic.info.get("light", "")
    im = glow(im).filter(look(light if light in LOOKS else "dusk"))
    return grain(shade(im, side).resize(size, Image.BICUBIC))
