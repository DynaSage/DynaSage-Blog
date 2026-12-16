"""Home page carousel banners (static/blogfiles/carousel/1-4.jpg, 2048x720) in the brand style:
a black-and-white photo for the slide's subject on the right, fading into ink under the text,
green light leak top-right, film grain, Poppins Bold, the DS emblem bottom-right. Photos (CC0)
are in tools/brand/carousel/. Links stay in snippets/widget-HTML002.html.

  python3 tools/brand/carousel.py            -> tools/brand/out/carousel/ + CAROUSEL-SHEET.png
  python3 tools/brand/carousel.py --apply    ...and copy the four banners into static/blogfiles/carousel/

Safe area: the slider's arrows sit over the left/right edges and its dots at the bottom centre,
so text keeps 200px from the sides. On a phone the
banner is about 360px wide (1/5.7), so the smallest text is 34px here (6px there) and body text 46px (8px).
"""
import json
import os
import shutil
import sys

from PIL import Image, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
BLOG = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(BLOG, "automation"))
import emblem as E                                  # noqa: E402
import brandart as B                                # noqa: E402

W, H = 2048, 720
OUT = os.path.join(E.OUT, "carousel")
ICONS = json.load(open(os.path.join(BLOG, "tools", "icons.json"), encoding="utf8"))

SLIDES = [  # (label, headline, line, call to action, photo in tools/brand/carousel/, focus x 0..1[, shift px])
    ("Open source", "Projects you'll love", "Free tools and scripts by DynaSage.",
     "Visit us on GitHub", "code.jpg", 0.55),
    ("LockURL", "Password\u2011protect any link", "Lock a link without installing any extension.",
     "Try LockURL", "lock.jpg", 0.62),
    ("YouTube", "Byte by byte, story by story", "Watch DynaSage on YouTube.",
     "Subscribe", "mic.jpg", 0.5, 300),
    ("Stay connected", "Get more social with DynaSage", "Follow us, or write to us any time.",
     "Contact us", "social.jpg", 0.5),
]
PHOTOS = os.path.join(HERE, "carousel")      # CC0 photos, see CREDITS.md
PW, FADE = 1340, 640                         # photo panel width (right), fade into ink on its left


def page(label, head, line, cta, *_):
    arrow = ICONS["chevron_right"]
    return """<!doctype html><html><head><meta charset="utf-8"><style>
@font-face{font-family:P;src:url(%(font)s)}
html,body{margin:0;width:%(w)dpx;height:%(h)dpx;background:transparent;overflow:hidden}
body{font-family:P,sans-serif;color:#fefefe;position:relative}
.txt{position:absolute;left:200px;top:0;bottom:40px;width:1060px;display:flex;flex-direction:column;justify-content:center}
.pill{align-self:flex-start;background:#1abc9c;color:#161617;font-size:34px;letter-spacing:.06em;text-transform:uppercase;
  padding:10px 30px 6px;border-radius:999px;margin-bottom:34px}
h1{margin:0;font-size:104px;line-height:1.08;letter-spacing:-.01em;font-weight:700;text-wrap:balance}
p{margin:26px 0 0;font-size:46px;color:#b9b9bb;font-weight:700}
.cta{margin-top:40px;display:flex;align-items:center;gap:6px;font-size:46px;color:#1abc9c}
.cta svg{width:72px;height:72px;margin-top:-4px}
.mark{position:absolute;right:56px;bottom:52px}
</style></head><body>
<div class="txt"><div class="pill">%(label)s</div><h1>%(head)s</h1><p>%(line)s</p>
<div class="cta">%(cta)s<svg viewBox="0 -960 960 960"><path d="%(arrow)s" fill="#1abc9c"/></svg></div></div>
<div class="mark">%(mark)s</div></body></html>""" % dict(
        font=E.uri(E.FONT, "font/ttf"), w=W, h=H, label=label, head=head, line=line, cta=cta,
        arrow=arrow, mark=E.svg(84))


def background(photo, focus, shift=0):
    """The photo in black and white (as the post artwork) on the right, fading into ink under the
    text on the left; the green leak and grain go on top."""
    im = Image.new("RGB", (W, H), B.INK)
    pic = Image.open(os.path.join(PHOTOS, photo)).convert("RGB")
    pic = ImageOps.fit(pic, (PW, H), Image.LANCZOS, centering=(focus, 0.5))
    g = ImageOps.autocontrast(ImageOps.grayscale(pic), cutoff=1)
    pic = ImageOps.colorize(g, black=B.INK, white=(185, 185, 185))   # kept dim: text and mark stay on top
    m = Image.new("L", (PW, H), 255)
    for x in range(FADE):
        t = x / (FADE - 1)
        m.paste(int(round(255 * t * t * t * (t * (6 * t - 15) + 10))), (x, 0, x + 1, H))
    im.paste(pic, (W - PW + shift, 0), m)          # shift > 0 moves the subject right, clear of the fade
    # keep the text side readable over light photos: ink at 80% up to the end of the text column,
    # easing out over the next 360px
    scrim = Image.new("L", (W, H), 0)
    for x in range(W):
        t = min(1.0, max(0.0, (x - 1180) / 360))
        scrim.paste(int(round(205 * (1 - t * t * (3 - 2 * t)))), (x, 0, x + 1, H))
    im.paste(Image.new("RGB", (W, H), B.INK), (0, 0), scrim)
    return im


def main():
    os.makedirs(OUT, exist_ok=True)
    outs = []
    for i, s in enumerate(SLIDES, 1):
        bg = B._leak(background(*s[4:]), reach=0.55, strength=200)
        bg.save(os.path.join(OUT, "_bg.png"))
        html = page(*s).replace("background:transparent", "background:url(%s)" % E.uri(os.path.join(OUT, "_bg.png"), "image/png"))
        shot = E.shoot(html, "_slide%d" % i, W, H + 240)   # headless viewport is shorter than the window
        im = B._grain(Image.open(shot).convert("RGB").crop((0, 0, W, H)), amount=10)
        os.remove(shot)
        dst = os.path.join(OUT, "%d.jpg" % i)
        im.save(dst, quality=86, optimize=True, progressive=True, subsampling=0)
        outs.append(dst)
    os.remove(os.path.join(OUT, "_bg.png"))
    sheet = Image.new("RGB", (1200, 4 * 444 - 22), (233, 233, 234))
    for k, p in enumerate(outs):
        sheet.paste(Image.open(p).convert("RGB").resize((1200, 422), Image.LANCZOS), (0, k * 444))
    sheet.save(os.path.join(E.OUT, "CAROUSEL-SHEET.png"))
    print(os.path.join(E.OUT, "CAROUSEL-SHEET.png"))
    if "--apply" in sys.argv:
        for k, p in enumerate(outs, 1):
            shutil.copy(p, os.path.join(BLOG, "static", "blogfiles", "carousel", "%d.jpg" % k))
            print("copied", k)


if __name__ == "__main__":
    main()
