"""Generate every logo/icon file for the blog and www.dynasage.com from the emblem (emblem.py).

    python3 tools/brand/make_assets.py           # writes tools/brand/out/files/<repo>/<path> to review
    python3 tools/brand/make_assets.py --apply   # ...and copies them into both repos

Expects the www.dynasage.com repo (.github) checked out next to this one. Rasterised straight from
the geometry at 8x supersampling (exact coverage), so the small cut stays on whole pixels.
Each file keeps the style it always had: rounded square (static/brand/*), flat black circle
(static/brand/Optimised/*), ringed emblem (roundsmall.png, logo-round.png, ...), lock-up (logo.png)."""
import math
import os
import shutil
import sys

import numpy as np                                                   # noqa: E402
from PIL import Image, ImageDraw, ImageFilter                        # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import emblem as b4                                                  # noqa: E402

BLOG = b4.BLOG
SITE = b4.SITE
OUT = os.path.join(b4.OUT, "files")
SS = 8                                     # supersampling factor
WHITE = (255, 255, 255)


# ---------- background profiles, measured from the existing files ----------
# Grey level along the 45-degree diagonal of the original rounded-square icon
# (static/brand/apple-icon-180x180.png before Dec 2026): (position -1 bottom-left .. +1 top-right, grey)
SQUARE_PROFILE = [(-0.925, 12.0), (-0.875, 12.0), (-0.825, 12.0), (-0.775, 12.0), (-0.725, 12.0), (-0.675, 12.0), (-0.625, 12.0), (-0.575, 12.0), (-0.525, 12.0), (-0.475, 12.0), (-0.425, 12.0), (-0.375, 12.0), (-0.325, 12.0), (-0.275, 13.0), (-0.225, 15.0), (-0.175, 18.0), (-0.125, 20.0), (-0.075, 23.0), (-0.025, 25.0), (0.025, 28.0), (0.075, 31.0), (0.125, 34.0), (0.175, 37.0), (0.225, 40.0), (0.275, 43.0), (0.325, 46.0), (0.375, 49.0), (0.425, 52.0), (0.475, 55.0), (0.525, 58.0), (0.575, 61.0), (0.625, 64.0), (0.675, 67.0), (0.725, 70.0), (0.775, 72.0), (0.825, 75.0), (0.875, 78.0), (0.925, 79.0)]


SQ_P = np.array([p for p, _ in SQUARE_PROFILE])
SQ_V = np.array([v for _, v in SQUARE_PROFILE])
DISC_O = np.array([o for o, _ in b4.PROFILE])
DISC_V = np.array([v for _, v in b4.PROFILE])


def square_bg(W):
    yy, xx = np.mgrid[0:W, 0:W]
    p = ((xx + 0.5) - (yy + 0.5)) / W
    return np.interp(p, SQ_P, SQ_V)


def disc_bg(W, cx, cy, r_in):
    yy, xx = np.mgrid[0:W, 0:W]
    t = ((xx + 0.5 - cx) - (yy + 0.5 - cy)) / math.sqrt(2) / r_in      # along 45 degrees, -1..1
    return np.interp((t + 1) / 2, DISC_O, DISC_V)


# ---------- rasterising ----------
def poly_mask(geom, W, scale, ox, oy):
    """Coverage mask (0..255) of a shapely geometry at W px; unit -> px is x*scale+ox."""
    big = Image.new("L", (W * SS, W * SS), 0)
    for p in getattr(geom, "geoms", [geom]):
        layer = Image.new("L", big.size, 0)
        d = ImageDraw.Draw(layer)
        tr = lambda c: [((x * scale + ox) * SS, (y * scale + oy) * SS) for x, y in c]   # noqa: E731
        d.polygon(tr(p.exterior.coords), fill=255)
        for h in p.interiors:
            d.polygon(tr(h.coords), fill=0)
        big = Image.fromarray(np.maximum(np.asarray(big), np.asarray(layer)))
    return np.asarray(big.resize((W, W), Image.BOX)).astype(float) / 255


def shape_mask(W, kind, frac=1.0, radius=0.0):
    """Disc (kind='circle', diameter frac*W) or rounded square (radius in px)."""
    big = Image.new("L", (W * SS, W * SS), 0)
    d = ImageDraw.Draw(big)
    if kind == "circle":
        m = W * (1 - frac) / 2 * SS
        d.ellipse([m, m, W * SS - m, W * SS - m], fill=255)
    else:
        d.rounded_rectangle([0, 0, W * SS - 1, W * SS - 1], radius=radius * SS, fill=255)
    return np.asarray(big.resize((W, W), Image.BOX)).astype(float) / 255


def compose(bg_grey, bg_alpha, layers):
    """bg_grey: WxW grey levels; bg_alpha: coverage; layers: list of (coverage, grey) painted on top."""
    g = bg_grey.copy()
    a = bg_alpha.copy()
    for cov, val in layers:
        g = g * (1 - cov) + val * cov
        a = np.maximum(a, cov)
    rgb = np.clip(np.round(g), 0, 255).astype(np.uint8)
    return Image.fromarray(np.dstack([rgb, rgb, rgb, np.clip(np.round(a * 255), 0, 255).astype(np.uint8)]))


def placement(W, small, tri_ratio=None):
    """(geometry, scale, ox, oy) for a mark whose triangle is tri_ratio of W (large cut), or the
    pixel-fitted small cut on its 32px grid."""
    if small:
        k = b4.K32 * W / 32
        return b4.S_MARK, k, -b4.S_X0 * k, -b4.S_Y0 * k
    k = tri_ratio * W / b4.LARGE["side"]
    return b4.L_MARK, k, W / 2 - b4.CX * k, W / 2 - b4.L_CY * k


# ---------- the three icon styles + the ringed emblem ----------
def icon_square(W):
    """Rounded-square app icon (as static/brand/apple-icon-*.png): measured radius 11.7%%, triangle 55.6%%."""
    small = W <= 32
    geom, k, ox, oy = placement(W, small, 0.556)
    bgm = shape_mask(W, "square", radius=W * 21 / 180)
    return compose(square_bg(W), bgm, [(poly_mask(geom, W, k, ox, oy) * bgm, 255)])


def icon_circle(W):
    """Round icon (static/brand/Optimised/*): circle 96.5%%, triangle side = 64%% of the circle and
    1.5 units above the visual centre, on the emblem's own gradient (never flat black)."""
    small = W <= 32
    geom, k, ox, oy = placement(W, small, 0.64 * 0.965)
    if not small:
        oy -= 1.5 * k
    bgm = shape_mask(W, "circle", frac=0.965)
    bg = disc_bg(W, W / 2, W / 2, W * 0.965 / 2)
    return compose(bg, bgm, [(poly_mask(geom, W, k, ox, oy) * bgm, 255)])


def emblem(W):
    """The ringed emblem (roundsmall.png, logo-round.png, ...)."""
    k = W / b4.L_DIAM
    ox, oy = W / 2 - b4.CX * k, W / 2 - b4.L_RING_CY * k
    disc = shape_mask(W, "circle")
    ring_in = shape_mask(W, "circle", frac=1 - 2 * b4.L_RING / b4.L_DIAM)
    r_in_px = (b4.L_DIAM / 2 - b4.L_RING) * k
    bg = disc_bg(W, W / 2, W / 2, r_in_px)
    ring = np.clip(disc - ring_in, 0, 1)
    return compose(bg, disc, [(ring, 255), (poly_mask(b4.L_MARK, W, k, ox, oy) * ring_in, 255)])


def save_png(im, rel_repo, rel_path):
    path = os.path.join(OUT, rel_repo, rel_path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    im.save(path, optimize=True)
    return path


def save_ico(maker, sizes, rel_repo, rel_path):
    path = os.path.join(OUT, rel_repo, rel_path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    imgs = [maker(s) for s in sizes]
    big = imgs[-1]
    big.save(path, format="ICO", sizes=[(s, s) for s in sizes], append_images=imgs[:-1])
    return path


# ---------- lock-up (logo.png) ----------
def shadow(alpha, grow=3, sigma=2.6, strength=0.095):
    m = Image.fromarray((alpha * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(2 * grow + 1))
    m = m.filter(ImageFilter.GaussianBlur(sigma))
    return np.asarray(m).astype(float) / 255 * strength


def lockup(src):
    """New emblem + the existing wordmark, placed by the lock-up rules:
    diameter = 2x cap height, centred on the cap height, gap = 1/3 cap height."""
    old = Image.open(src).convert("RGBA")
    W, H = old.size
    a = np.asarray(old).astype(float)
    wh = (a[..., :3].mean(-1) > 200) & (a[..., 3] > 200)
    cols = np.nonzero(wh.any(0))[0]
    runs, s, p = [], cols[0], cols[0]
    for c in cols[1:]:
        if c != p + 1:
            runs.append((s, p))
            s = c
        p = c
    runs.append((s, p))
    wm_left = runs[1][0]                                   # first letter of the wordmark
    stem = np.nonzero(wh[:, wm_left:wm_left + 6].any(1))[0]
    cap_top, cap_bot = stem.min(), stem.max() + 1
    cap = cap_bot - cap_top
    dia = 2 * cap
    gap = cap / 3
    cx = wm_left - gap - dia / 2
    cy = cap_top + cap / 2
    keep_from = runs[0][1] + 9                              # old emblem + its shadow end here
    out = np.zeros_like(a)
    out[:, keep_from:] = a[:, keep_from:]
    # feather the cut through the wordmark's soft shadow so no hard edge shows on light backgrounds
    ramp = np.clip((np.arange(W) - keep_from) / 10.0, 0, 1)
    solid = a[..., 3] > 200                                   # never fade the letters themselves
    out[..., 3] = np.where(solid, out[..., 3], out[..., 3] * ramp[None, :])
    # render the emblem on a supersampled tile and place it at a sub-pixel position
    em = Image.new("RGBA", (W * 4, H * 4), (0, 0, 0, 0))
    big = emblem(int(round(dia * 4)))
    em.alpha_composite(big, (int(round((cx - dia / 2) * 4)), int(round((cy - dia / 2) * 4))))
    em = em.resize((W, H), Image.LANCZOS)
    ea = np.asarray(em).astype(float)
    sh = shadow(ea[..., 3] / 255)
    base = Image.fromarray(out.astype(np.uint8))
    sh_img = Image.fromarray(np.dstack([np.zeros((H, W, 3)), sh * 255]).astype(np.uint8))
    base.alpha_composite(sh_img)
    base.alpha_composite(em)
    return base, dict(cap=cap, dia=dia, gap=gap, cx=cx, cy=cy, wm_left=wm_left, keep_from=keep_from)


def og_patch(src):
    """Paint the emblem over the one baked into images/og.jpg (the original photo isn't kept).
    Position measured once from the old og.jpg: ring box (298, 246)-(436, 384); +3px covers its edge."""
    im = Image.open(src).convert("RGB")
    cx, cy, dia = 367.0, 315.0, 141
    big = emblem(int(round(dia * 4)))
    layer = Image.new("RGBA", (im.size[0] * 4, im.size[1] * 4), (0, 0, 0, 0))
    layer.alpha_composite(big, (int(round((cx - dia / 2) * 4)), int(round((cy - dia / 2) * 4))))
    layer = layer.resize(im.size, Image.LANCZOS)
    out = im.convert("RGBA")
    out.alpha_composite(layer)
    return out.convert("RGB"), dict(centre=(cx, cy), dia=dia)


def main():
    made = []
    B, S = "DynaSage-Blog", ".github"
    # blog: rounded-square set
    for n in (57, 60, 72, 76, 114, 120, 152, 180):
        made.append(save_png(icon_square(n), B, "static/brand/apple-icon-%dx%d.png" % (n, n)))
    made.append(save_png(icon_square(192), B, "static/brand/android-icon-192x192.png"))
    made.append(save_png(icon_square(144), B, "static/brand/ms-icon-144x144.png"))
    for n in (16, 32, 96):
        made.append(save_png(icon_square(n), B, "static/brand/favicon-%dx%d.png" % (n, n)))
    made.append(save_ico(icon_square, (16, 32, 48), B, "static/favicon.ico"))
    # blog: black-circle set
    for n in (57, 72, 76, 114, 120, 144, 152, 180):
        made.append(save_png(icon_circle(n), B, "static/brand/Optimised/icons/apple-icon-%dx%d.png" % (n, n)))
    for n in (32, 96):
        made.append(save_png(icon_circle(n), B, "static/brand/Optimised/icons/favicon-%dx%d.png" % (n, n)))
    made.append(save_png(icon_circle(310), B, "static/brand/Optimised/icons/ms-icon-310x310.png"))
    made.append(save_ico(icon_circle, (16, 32, 48, 64), B, "static/brand/Optimised/favicon-64X64.ico"))
    # blog: ringed emblem
    made.append(save_png(emblem(96), B, "static/brand/roundsmall.png"))
    made.append(save_png(emblem(96), B, "static/admin/logo.png"))
    made.append(save_png(emblem(240), B, "automation/assets/mark.png"))
    lk, info = lockup(os.path.join(SITE, "images/logo.png"))
    print("lock-up", {k: round(v, 1) if isinstance(v, float) else v for k, v in info.items()})
    made.append(save_png(lk, B, "automation/assets/logo.png"))
    # www.dynasage.com
    made.append(save_png(lk, S, "images/logo.png"))
    made.append(save_png(emblem(96), S, "images/logo-round.png"))
    made.append(save_png(icon_square(180), S, "images/apple-icon-180x180.png"))
    for n in (16, 32):
        made.append(save_png(icon_square(n), S, "images/favicon-%dx%d.png" % (n, n)))
    made.append(save_ico(icon_square, (16, 32, 48), S, "favicon.ico"))
    og, oinfo = og_patch(os.path.join(SITE, "images/og.jpg"))
    print("og", oinfo)
    path = os.path.join(OUT, S, "images/og.jpg")
    og.save(path, quality=88, optimize=True, progressive=True)
    made.append(path)
    apply = "--apply" in sys.argv
    for f in made:
        rel = os.path.relpath(f, OUT)
        repo, path = rel.split(os.sep, 1)
        dest = os.path.join(BLOG if repo == B else SITE, path)
        if apply:
            shutil.copyfile(f, dest)
        print(("copied  " if apply else "written ") + rel, os.path.getsize(f))


if __name__ == "__main__":
    main()
