"""What stands behind the phones and computers of our own pictures: a real place, as a good camera would have taken it. drawings.py
draws the place. Here it gets what a photographer, a lens, a film and a film laboratory add to it, in this order:

  cut     of many ways to cut the drawing out the one that shows its lamps and windows beside the phone, not behind it.
  lens    out of focus: in linear light every bright spot becomes a disc (bokeh), so lamps and windows stay the nicest part. Never
          so strong that the place cannot be told any more: then it would be a plain gradient again.
  light   a dark place is exposed longer, until it can be seen everywhere, and its lamps still do not turn into white patches. A
          sunny one keeps its white windows, and the rest of it gets deeper.
  glow    the light that spreads round lamps and windows, close to them with the red edge of film (halation).
  look    the colour grade: coloured shadows, coloured lights, and the other hues pulled towards the line between the two, as in
          the cinema. There is one look for every light of drawings.LIGHTS.
  shade   darker in the corners, below, and where a white card will stand.
  grain   the clumps of film."""
import functools
import itertools
import math
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageMath, ImageStat

BLUR = 13           # radius of the discs in a picture 800 wide
BRIGHT = 108        # how light a place gets on average, of 255: the same white card stands out in a market at noon and at night
GRAIN = 7.5         # how far the middle tones move, of 255
# light: (colour of the shadows, colour of the lights, contrast, how light black is, strength of the colours, what is left of the other hues)
LOOKS = {
    "morning": ((40, 82, 116), (255, 204, 160), 0.70, 0.030, 1.14, 0.78),
    "noon": ((14, 88, 108), (255, 212, 140), 0.70, 0.030, 1.15, 0.70),
    "golden": ((10, 76, 92), (255, 182, 96), 0.65, 0.030, 1.08, 0.55),
    "dusk": ((34, 58, 116), (255, 168, 126), 0.60, 0.040, 0.95, 0.90),
    "night": ((12, 50, 98), (255, 190, 116), 0.65, 0.030, 1.00, 0.60),
    "rain": ((14, 66, 88), (255, 172, 96), 0.70, 0.030, 0.95, 0.50),
    "lanterns": ((20, 56, 74), (255, 164, 92), 0.60, 0.040, 1.05, 0.75),
    "pastel": ((70, 122, 126), (255, 214, 200), 0.48, 0.055, 1.08, 0.86),
    "neon": ((36, 36, 118), (255, 132, 170), 0.65, 0.040, 1.05, 0.95),
    "green": ((12, 70, 64), (252, 220, 138), 0.60, 0.035, 1.05, 0.75),
}


def _each(f, **bands):
    """A calculation with whole pictures of floating point numbers."""
    return ImageMath.lambda_eval(f, **bands)


def lens(im, r=BLUR, boost=7.0, knee=0.5):
    """The picture out of focus: the mean of itself, moved to every point of a disc of radius r. Lights brighter than `knee`
    count up to `boost` times as much, as they do in front of a real lens, where no picture has cut them off at white."""
    w, h = im.size
    grey = ImageStat.Stat(im.convert("L").resize((32, 18), Image.BOX)).mean[0]
    boost *= max(0.12, min(1, 1.35 - grey / 105))                   # a bright day has no lamps to bring out
    big = im.resize((w + 2 * r, h + 2 * r), Image.BICUBIC).filter(ImageFilter.GaussianBlur(2))      # something to fold in at the edges
    big.paste(im, (r, r))
    n = round(2 * r * r)                # like the seeds of a sunflower: even everywhere. Rings or rows would be seen in a lamp
    points = [(r * math.sqrt((i + 0.5) / n) * math.cos(2.399963 * i), r * math.sqrt((i + 0.5) / n) * math.sin(2.399963 * i)) for i in range(n)]
    out = []
    for band in big.split():
        light = _each(lambda a: (a["v"] / 255.0) ** 2.2, v=band.convert("F"))
        light = _each(lambda a: a["v"] + (a["v"] > knee) * (a["v"] - knee) * boost, v=light)
        total = None
        for x, y in points:
            one = ImageChops.offset(light, round(x), round(y))
            total = one if total is None else _each(lambda a: a["t"] + a["o"], t=total, o=one)
        out.append(_each(lambda a: a["min"](a["max"](a["t"] / n, 0.0), 1.0) ** (1 / 2.2) * 255.0, t=total).convert("L"))
    return Image.merge("RGB", out).filter(ImageFilter.GaussianBlur(0.9)).crop((r, r, r + w, r + h))


def expose(im, bright=BRIGHT, seen=None):
    """The picture nearly as light as `bright` on average, measured where it can be seen (free). Dark parts are opened up from
    below, a dark corner more than the rest, as with a longer exposure on film: what is black becomes dark, and a lamp stays as
    bright as it was. In a light picture the middle tones get deeper, and a window stays white: grey, it would look dull."""
    small = (max(1, im.width // 8), max(1, im.height // 8))
    near = im.convert("L").resize(small, Image.BOX).filter(ImageFilter.GaussianBlur(0.09 * small[0])).resize(im.size, Image.BICUBIC)
    more = _each(lambda a: a["max"](bright / a["max"](a["m"], 10.0), 1.0) ** 0.4, m=near.convert("F"))
    im = Image.merge("RGB", [_each(lambda a: 255.0 * a["k"] * a["v"] / (255.0 + (a["k"] - 1.0) * a["v"]) + 0.5, k=more, v=band.convert("F")).convert("L")
                             for band in im.split()])
    grey = im.convert("L")
    count = grey.histogram(_open(seen).resize(im.size, Image.NEAREST)) if seen else grey.histogram()
    count = count if sum(count) else grey.histogram()
    mean = lambda k: sum(n * 255 * k * v / (255 + (k - 1) * v) for v, n in enumerate(count)) / sum(count)
    now = max(1, mean(1))
    want = now ** 0.25 * bright ** 0.75 if now < bright else (now * bright) ** 0.5
    low, high = 0.4, 4.0
    for _ in range(10):
        k = (low + high) / 2
        low, high = (k, high) if mean(k) < want else (low, k)
    return im.point([round(255 * low * v / (255 + (low - 1) * v)) for v in range(256)] * 3)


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
        high = _soft(0.30, 1.0, y) * (1 - 0.65 * _soft(0.70, 1.0, y)) * 0.42        # a white window does not get yellow
        u, v = u * m + dark[2] * low + lit[2] * high, v * m + dark[0] * low + lit[0] * high
        y *= 1 - 0.16 * min(1, 1.6 * math.hypot(u, v))                  # strong colours are dense on film, not bright
        r, b = y + v, y + u
        return tuple(min(1.0, max(0.0, black + (0.965 - black) * x)) for x in (r, (y - 0.2126 * r - 0.0722 * b) / 0.7152, b))
    return ImageFilter.Color3DLUT.generate(25, one)


def shade(im, side="", beside=0.18, low=0.08, corners=0.24):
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
    washed = max(0, light.mean[0] - 185) + max(0, 32 - light.mean[0])       # nearly white or nearly black. A sunny room is neither
    return max(0.0, light.stddev[0] + 4 * edges + 0.12 * colour - 1.5 * washed) * (1 if part > 0.9 else 0.8)


WORTH = 30          # less than that is a wall, a sky or fog: the patterns of app_art.py are better then


def best(pics):
    """The number of the drawing that makes the best background, or None if there is no good one."""
    marks = [(worth(p), -i) for i, p in enumerate(pics) if p]
    top = max(marks, default=(0, 0))
    return -top[1] if top[0] >= WORTH else None


def _open(seen):
    """The same, yes or no: 255 where more is seen than hidden."""
    return seen.point([255 * (v > 127) for v in range(256)])


def free(on, size, end=1.0):
    """Where a place can be seen once `on` has put its things on a picture of this size: a small grey picture, white where nothing
    is in front of it. end: below that (0 top to 1 bottom) there will be words. `on` is tried on stripes one point wide: the
    less of them is left at a spot, the more is in front of it there."""
    im = Image.frombytes("L", size, b"\0\xff" * (size[0] * size[1] // 2)).convert("RGB")
    on(im)
    g, half, small = im.convert("L"), (size[0] // 2, size[1]), (80, round(80 * size[1] / size[0]))
    white, black = (p.resize(half, Image.NEAREST).resize(small, Image.BOX) for p in (g, ImageChops.offset(g, 1, 0)))
    seen = ImageChops.subtract(white, black)
    return ImageChops.multiply(seen, slope(small, 90).point([round(255 * (1 - _soft(end - 0.25, end, v / 255))) for v in range(256)])) if end < 1 else seen


def _cut(pic, zoom, seen):
    """(the drawing, perhaps mirrored, zoom, x, y) for cover(): of many ways to cut it out the one that shows the most where it can be
    seen (free), on the left and on the right: lamps and windows first, then colours and things to tell apart, nothing black."""
    w, h = seen.size
    k = max(w / pic.width, h / pic.height) * 6          # as it will look. Made smaller before the lens, small lamps would be gone
    small = expose(lens(pic.resize((round(pic.width * k), round(pic.height * k)), Image.LANCZOS), round(BLUR * 6 * w / 800)).reduce(3))
    there = ImageChops.multiply(_open(seen), Image.new("L", (w - 4, h - 4), 255).crop((-2, -2, w - 2, h - 2)))
    sides = [ImageChops.multiply(there, _open(slope((w, h), angle))) for angle in (0, 180)]
    room = [ImageStat.Stat(s).sum[0] for s in sides]
    sides = [(s, (r / max(room)) ** 0.5) for s, r in zip(sides, room) if r]          # where there is more room the lights are seen better
    best = None
    for flip in (False, True):
        one = small.transpose(Image.FLIP_LEFT_RIGHT) if flip else small
        for z, x, y in itertools.product((zoom, 1.2 * zoom), (i / 8 for i in range(9)), (0.1, 0.3, 0.5)):
            part = cover(one, (w, h), z, x, y)
            g, (_, strong, light) = part.convert("L"), part.convert("HSV").split()
            lamps, black = g.point([round(255 * _soft(150, 215, v)) for v in range(256)]), g.point([255 * (v < 36) for v in range(256)])
            views = ((ImageChops.multiply(strong, light), 0.6), (g.filter(ImageFilter.FIND_EDGES), 1), (black, -60 / 255))
            mark = -1.5 * (z > zoom)
            for side, much in sides:            # the root: three small lamps are far better than none, a whole window is not much better than half of one
                mark += much * (110 * (ImageStat.Stat(lamps, side).mean[0] / 255) ** 0.5 + 0.2 * ImageStat.Stat(g, side).stddev[0]
                                + sum(n * ImageStat.Stat(v, side).mean[0] for v, n in views))
            if best is None or mark > best[0]:
                best = mark, flip, z, x, y
    return (pic.transpose(Image.FLIP_LEFT_RIGHT) if best[1] else pic,) + best[2:]


def sample(pic, light):
    """A drawing as readers will see it, small: out of focus, in its colours, a phone in front of its middle. An AI looks at
    these to choose one (run.best_place): a sign or a scooter in the distance is only a spot of light here, and a wall is a wall."""
    size, phone = (960, 540), (385, 50, 575, 465)
    im = behind(pic, size, light=light, seen=free(lambda im: im.paste(0, phone), size))
    ImageDraw.Draw(im).rounded_rectangle(phone, 28, fill=(0, 0, 0))
    return im


def behind(pic, size, seed=1, side="", light="", bright=BRIGHT, zoom=1.06, seen=None):
    """The place as a background of `size`. side: where the white card will stand. light: which look it gets (LOOKS), or the one it
    was drawn in (run.drawn_place notes it). bright: how light it is on average (0 to 255). seen: where nothing stands in front of it
    (free), to cut it out so that its lights are there; without it the cut is left to chance."""
    rnd = random.Random(seed)
    small = (size[0] // 2, size[1] // 2)
    im, cut = _plain(pic), (zoom, rnd.uniform(0.3, 0.7), rnd.uniform(0.15, 0.5))
    if seen is not None:
        im, *cut = _cut(im, zoom, seen)
    im = expose(lens(cover(im, small, *cut), max(4, round(BLUR * max(small) / 800))), bright, seen)
    light = light or pic.info.get("light", "")
    im = glow(im).filter(look(light if light in LOOKS else "dusk"))
    return grain(shade(im, side).resize(size, Image.BICUBIC))
