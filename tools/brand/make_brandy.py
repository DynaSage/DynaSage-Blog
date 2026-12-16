"""YouTube / profile brand files (Brandyx/) redrawn with the current DS emblem.

  python3 tools/brand/make_brandy.py   -> Brandyx/new/ (the originals in Brandyx/ are left as they are)

- LogoTransparent.png      ringed emblem, 500px, transparent outside the ring
- DP-Full.jpg              profile picture: emblem gradient square, mark sized for the circle crop
                           (ringless rule: triangle side 64% of the circle, 1.5 units high)
- logo.png                 lock-up (emblem + wordmark), same lock-up rules as the site
- Corner.png               video watermark tab: only the mark inside it is replaced
- DynaSage-ChannelArt.png  channel banner: only the emblem in the centre lock-up is replaced
- dynasage_logo_transparent.png has no emblem (wordmark only): copied unchanged
"""
import os
import shutil

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import make_assets as M

b4 = M.b4
SRC = os.path.join(b4.BLOG, "Brandyx")
OUT = os.path.join(SRC, "new")


def paint_emblem(im, cx, cy, dia):
    """Ringed emblem over an old one at (cx, cy); dia a few px larger than the old ring hides it."""
    big = M.emblem(int(round(dia * 4)))
    layer = Image.new("RGBA", (im.size[0] * 4, im.size[1] * 4), (0, 0, 0, 0))
    layer.alpha_composite(big, (int(round((cx - dia / 2) * 4)), int(round((cy - dia / 2) * 4))))
    out = im.convert("RGBA")
    out.alpha_composite(layer.resize(im.size, Image.LANCZOS))
    return out


def profile(W):
    """Square, full-bleed emblem gradient; the mark is placed for the circular crop."""
    bg = M.disc_bg(W, W / 2, W / 2, W / 2)
    k = 0.64 * W / b4.LARGE["side"]
    ox, oy = W / 2 - b4.CX * k, W / 2 - (b4.L_CY + 1.5) * k
    full = np.ones((W, W))
    return M.compose(bg, full, [(M.poly_mask(b4.L_MARK, W, k, ox, oy), 255)]).convert("RGB")


def corner(src):
    """Swap the mark inside the watermark tab. The old mark is found as the white pixels not
    connected to the tab's white border; it is filled with a plane fitted to the tab's dark
    background, then the new mark goes in at the same width, centred on the old mark's centroid."""
    im = Image.open(src).convert("RGBA")
    a = np.asarray(im).astype(float)
    wh = ((a[..., :3].mean(-1) > 140) & (a[..., 3] > 200)).astype(np.uint8) * 255
    m = Image.fromarray(wh).copy()
    ImageDraw.floodfill(m, (775, 40), 128, thresh=0)            # the tab's white border
    mark = np.array(m) == 255
    ys, xs = np.nonzero(mark)
    x0, x1, cx, cy = xs.min(), xs.max() + 1, xs.mean(), ys.mean()
    hole = np.array(Image.fromarray(mark.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(9))) > 0
    dark = (a[..., 3] > 250) & (a[..., :3].mean(-1) < 90) & ~hole
    yy, xx = np.nonzero(dark)
    A = np.c_[xx, yy, np.ones_like(xx)]
    fill = a.copy()
    for ch in range(3):
        coef = np.linalg.lstsq(A, a[yy, xx, ch], rcond=None)[0]
        hy, hx = np.nonzero(hole)
        fill[hy, hx, ch] = coef[0] * hx + coef[1] * hy + coef[2]
    out = Image.fromarray(np.clip(fill, 0, 255).astype(np.uint8))
    gx0, gy0, gx1, gy1 = b4.L_MARK.bounds
    k = (x1 - x0) / (gx1 - gx0)
    c = b4.L_MARK.centroid
    W = im.size[0]
    mask = M.poly_mask(b4.L_MARK, W, k, cx - c.x * k, cy - c.y * k)
    white = Image.new("RGBA", im.size, (255, 255, 255, 255))
    white.putalpha(Image.fromarray((mask * 255).astype(np.uint8)))
    out.alpha_composite(white)
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    p = lambda n: os.path.join(SRC, n)
    q = lambda n: os.path.join(OUT, n)
    M.emblem(500).save(q("LogoTransparent.png"), optimize=True)
    profile(2289).save(q("DP-Full.jpg"), quality=95)
    M.lockup(p("logo.png"))[0].save(q("logo.png"), optimize=True)
    corner(p("Corner.png")).save(q("Corner.png"), optimize=True)
    # channel art: old emblem measured at x 934-1124, y 625-814 (ring 190px across)
    paint_emblem(Image.open(p("DynaSage-ChannelArt.png")), 1029.0, 719.5, 194).save(q("DynaSage-ChannelArt.png"), optimize=True)
    shutil.copy(p("dynasage_logo_transparent.png"), q("dynasage_logo_transparent.png"))
    print(OUT)


if __name__ == "__main__":
    main()
