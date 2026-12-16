"""DS emblem: geometry, SVG masters and a preview sheet.

The round DS emblem used across blog.dynasage.com and www.dynasage.com, rebuilt from the original
artwork (Dec 2026). Units are the pixels of the original 180px app icon.

Design rules (keep them when changing anything here):
- D = one half-circle, S = two half-circles, the D's twice the S's; one stroke weight everywhere,
  horizontals 5% thinner, the S's round top overshoots the D's flat top slightly.
- D and S are 0.6 of a stroke apart; the D's tail reaches as far left as the S reaches right.
- Both visible stroke ends are cut on the triangle's 60-degree angle.
- Ring = 1.5x the stroke weight (every ring around the mark), as on the original logo; disc gradient = the original's (PROFILE); no green.
- The mark is centred on its visual weight (area centroid), not on the triangle or the letters.
- Ringed emblem: triangle side = 57% of the disc, mark 1 unit above the visual centre.
- Ringless round icons: triangle side = 64% of the disc, mark 1.5 units above the visual centre.
- 32px and below use the small cut: no ring, bigger mark, 2px strokes on whole pixels (1px at 16).
- Lock-up: emblem diameter = 2x the wordmark's cap height, centred on it; gap = 1/3 cap height;
  clear space = 1/2 cap height.

Needs: pip install shapely pillow numpy; Google Chrome for the preview sheet.
Run:   python3 tools/brand/emblem.py      -> tools/brand/out/ (SVG masters + DS-LOGO-SHEET.png)
"""
import math
import os
import subprocess
import sys

from shapely.geometry import LineString, Point, Polygon          # noqa: E402
from shapely.ops import unary_union                               # noqa: E402
from PIL import Image                                             # noqa: E402


HERE = os.path.dirname(os.path.abspath(__file__))
BLOG = os.path.dirname(os.path.dirname(HERE))
SITE = os.path.join(os.path.dirname(BLOG), ".github")
OUT = os.path.join(HERE, "out")
FONT = os.path.join(BLOG, "automation", "assets", "Poppins-Bold.ttf")
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
# Disc gradient, sampled from the original logo-round.png along 45 degrees (dark bottom-left ->
# light top-right): (offset 0..1 across the inner disc, grey level)
PROFILE = [(0, 12), (.05, 14), (.15, 17), (.25, 21.5), (.35, 25.5), (.45, 30.2), (.55, 34.1),
           (.65, 38.5), (.75, 42.8), (.85, 46.9), (.95, 49.5), (1, 51)]


def uri(path, mime):
    import base64
    with open(path, "rb") as f:
        return "data:%s;base64,%s" % (mime, base64.b64encode(f.read()).decode())


def shoot(html, name, w, h):
    os.makedirs(OUT, exist_ok=True)
    page = os.path.join(OUT, name + ".html")
    with open(page, "w") as f:
        f.write(html)
    shot = os.path.join(OUT, name + ".png")
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
                    "--window-size=%d,%d" % (w, h), "--screenshot=" + shot, "file://" + page],
                   check=True, capture_output=True, timeout=60)
    os.remove(page)
    return shot

TAN30 = math.tan(math.radians(30))
SQ3 = math.sqrt(3)
CX = 90.0
WORDMARK = os.path.join(SITE, "images", "logo.png")   # wordmark source (unchanged part)

# Large cut (48px and up)
LARGE = dict(T=6.6, side=100.0, top=50.0, cap=71.5, mid=90.5, base=109.5,
             d_x=86.57, s_l=97.13, s_r=127.38,
             contrast=0.05,        # horizontals 5% thinner, curves blend between
             overshoot=0.8,        # the S's round top rises 0.8 above the D's flat top
             r_tri=2.6, r_all=1.2)

# Small cut (32px and below), drawn on the 32px grid: k = px per unit. Strokes are exactly 2px
# (1px at 16), every horizontal edge lands on a whole pixel, the triangle is larger relative to
# the letters so its inner V stays open, and there is no ring.
K32 = 4 / 19
SMALL = dict(T=2 / K32, side=106.0, top=50.0,
             cap=50 + 2 / K32 + 2 / K32 + 1 / K32,           # tri bar 2px, gap 2px, then letters
             d_x=CX - 1 / K32, s_l=CX + 2 / K32, s_r=CX + 8 / K32,
             contrast=0.0, overshoot=0.0, r_tri=1.5, r_all=0.8)
SMALL["mid"] = SMALL["cap"] + 4 / K32
SMALL["base"] = SMALL["mid"] + 4 / K32


def vstroke(pts, T, contrast):
    """Stroke with flat ends whose width depends on direction: horizontal runs are `contrast`
    thinner, verticals full weight, everything in between blends (cos^2)."""
    clean = [pts[0]]
    for p in pts[1:]:
        if math.hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) > 1e-6:
            clean.append(p)
    pts = clean
    parts = []
    hw = []
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        L = math.hypot(x1 - x0, y1 - y0)
        ux, uy = (x1 - x0) / L, (y1 - y0) / L
        h = T / 2 * (1 - contrast * ux * ux)
        nx, ny = -uy * h, ux * h
        parts.append(Polygon([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)]))
        hw.append(h)
    for i, p in enumerate(pts[1:-1]):
        if i + 1 < len(hw):
            parts.append(Point(p).buffer(min(hw[i], hw[i + 1]), 24))
    return unary_union(parts)


def arc(cx, cy, r, a0, a1, n=64):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def end_cut(x_mid, y_mid, T, side):
    y0, y1 = y_mid - T / 2 - 0.5, y_mid + T / 2 + 0.5

    def x(y):
        return x_mid + (y_mid - y) * TAN30
    if side == "left":
        return Polygon([(x_mid - 40, y0), (x(y0), y0), (x(y1), y1), (x_mid - 40, y1)])
    return Polygon([(x(y0), y0), (x_mid + 12, y0), (x_mid + 12, y1), (x(y1), y1)])


def build(g):
    T, c = g["T"], g["contrast"]
    side, top = g["side"], g["top"]
    t_top = T * (1 - c)                       # triangle's top bar, thinned like every horizontal
    t_side = T * (1 - c / 4)                  # its 60-degree sides (cos^2 60 = 1/4)
    outer = Polygon([(CX - side / 2, top), (CX + side / 2, top), (CX, top + side * SQ3 / 2)])
    sh = 2 / SQ3 * t_side                     # horizontal shift of a 60-degree edge moved in by t_side
    il = lambda y: CX - side / 2 + sh + (y - top) * TAN30              # noqa: E731
    apex_in = top + (side / 2 - sh) / TAN30
    inner = Polygon([(il(top + t_top), top + t_top), (2 * CX - il(top + t_top), top + t_top), (CX, apex_in)])
    tri = outer.difference(inner).buffer(-g["r_tri"], join_style=1).buffer(g["r_tri"], join_style=1)

    # centre-line of the triangle's sides, where the letters' hidden ends stop
    lx = lambda y: CX - side / 2 + sh / 2 + (y - top) * TAN30          # noqa: E731
    rx = lambda y: 2 * CX - lx(y)                                      # noqa: E731

    cap, mid, base = g["cap"], g["mid"], g["base"]
    r_d = (base - cap) / 2
    s_r = g["s_r"]
    reach = 2 * CX - (s_r + T / 2)            # D's tail tip mirrors the S's outermost point
    dc = g["d_x"] - r_d
    d = vstroke([(lx(cap), cap), (dc, cap)] + arc(dc, mid, r_d, -90, 90)[1:] + [(reach - 10, base)], T, c)
    d = d.union(vstroke([(dc, base), (lx(base), base)], T, c))
    d = d.difference(end_cut(reach + T / 2 * TAN30, base, T, "left"))

    o = g["overshoot"]
    r_u = (mid - cap + o) / 2                 # upper bowl rises `o` above the cap line
    r_l = (mid - cap) / 2
    cu, cl = g["s_l"] + r_u, s_r - r_l
    s = vstroke([(cu + 10, cap - o)] + arc(cu, cap - o + r_u, r_u, 270, 90) + [(cl, mid)]
                + arc(cl, mid + r_l, r_l, -90, 90)[1:] + [(rx(base), base)], T, c)
    s = s.difference(end_cut(cu + T * 0.15, cap - o, T, "right"))

    m = unary_union([tri, d, s])
    r = g["r_all"]
    m = m.buffer(r, join_style=1).buffer(-r, join_style=1)
    m = m.buffer(-r, join_style=1).buffer(r, join_style=1)
    polys = getattr(m, "geoms", [m])
    return unary_union([Polygon(p.exterior, [h for h in p.interiors if Polygon(h).area > 6]) for p in polys])


def path_d(geom):
    out = []
    for p in getattr(geom, "geoms", [geom]):
        for ring in [p.exterior] + list(p.interiors):
            out.append("M" + " L".join("%.2f %.2f" % xy for xy in list(ring.coords)[:-1]) + "Z")
    return " ".join(out)


def gradient(cx, cy, r_in):
    k = r_in * math.sqrt(0.5)
    stops = "".join('<stop offset="%.2f" stop-color="#%02x%02x%02x"/>' % ((o,) + (round(v),) * 3)
                    for o, v in PROFILE)
    return ('<linearGradient id="dsg" gradientUnits="userSpaceOnUse" x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f">%s'
            '</linearGradient>' % (cx - k, cy + k, cx + k, cy - k, stops))


L_MARK = build(LARGE)
L_CY = L_MARK.centroid.y
# ringed emblem: triangle side = 57% of the disc, disc centre 1 unit below the visual centre (so the
# mark sits 1 unit high) - the wide crescent above the triangle's flat top otherwise reads as blank
L_DIAM = LARGE["side"] / 0.57
L_RING_CY = L_CY + 1.0
L_RING = 1.5 * LARGE["T"]           # ring = 1.5x the stroke, as the original logo (measured 1.5-1.6x)

S_MARK = build(SMALL)
# small cut: centre on visual weight, then snap so the triangle's top edge sits on a whole pixel
_row = 2 * round((16 - (S_MARK.centroid.y - SMALL["top"]) * K32) / 2)   # even, so 16px (half) snaps too
S_Y0 = SMALL["top"] - _row / K32
S_X0 = CX - 16 / K32
S_DIAM = 32 / K32


def svg(size=512, fg="#ffffff"):
    """Full emblem (48px and up)."""
    r = L_DIAM / 2
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="%.2f %.2f %.2f %.2f" width="%d" height="%d">'
            '<defs>%s</defs><circle cx="%.2f" cy="%.2f" r="%.2f" fill="url(#dsg)"/>'
            '<circle cx="%.2f" cy="%.2f" r="%.2f" fill="none" stroke="#ffffff" stroke-width="%.2f"/>'
            '<path d="%s" fill="%s" fill-rule="evenodd"/></svg>'
            % (CX - r, L_RING_CY - r, L_DIAM, L_DIAM, size, size, gradient(CX, L_RING_CY, r - L_RING), CX, L_RING_CY, r,
               CX, L_RING_CY, r - L_RING / 2, L_RING, path_d(L_MARK), fg))


def svg_small(size=32, fg="#ffffff"):
    """Small cut (32px and below): no ring, bigger mark, 2px strokes on the 32px grid."""
    r = S_DIAM / 2
    cx, cy = S_X0 + r, S_Y0 + r
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="%.3f %.3f %.3f %.3f" width="%d" height="%d" '
            'shape-rendering="geometricPrecision"><defs>%s</defs>'
            '<circle cx="%.3f" cy="%.3f" r="%.3f" fill="url(#dsg)"/><path d="%s" fill="%s" fill-rule="evenodd"/></svg>'
            % (S_X0, S_Y0, S_DIAM, S_DIAM, size, size, gradient(cx, cy, r), cx, cy, r, path_d(S_MARK), fg))


def emblem(px):
    return svg_small(px) if px <= 32 else svg(px)


def render_png(svg_text, px, out):
    """Exact-size PNG via headless Chrome (rendered inside a larger page, then cropped)."""
    os.makedirs(OUT, exist_ok=True)
    page = os.path.join(OUT, "_png.html")
    with open(page, "w") as f:
        f.write('<html><body style="margin:0;background:transparent">%s</body></html>' % svg_text)
    shot = os.path.join(OUT, "_png.png")
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
                    "--default-background-color=00000000", "--window-size=400,400", "--screenshot=" + shot,
                    "file://" + page], check=True, capture_output=True, timeout=60)
    Image.open(shot).crop((0, 0, px, px)).save(out)
    return out


# ---- lock-up rules (formalised from the current logo.png: emblem 116 / cap 59 / gap 20) ----
# emblem diameter = 2 x the wordmark's cap height; emblem centred on the cap height;
# gap = 1/3 cap height; clear space on every side = 1/2 cap height (= 1/4 emblem).
WM_BOX = (145, 40, 536, 150)      # wordmark crop from logo.png (unchanged)
WM_CAP_TOP, WM_CAP_BOT, WM_LEFT = 56, 115, 151     # measured: D stem rows 56-114, D starts x=151


def lockup_html(scale=1.0, guides=False):
    cap = (WM_CAP_BOT - WM_CAP_TOP) * scale
    dia = 2 * cap
    gap = cap / 3
    clear = cap / 2
    cap_top = clear + (dia - cap) / 2                  # emblem top sits at `clear`
    wm_x = clear + dia + gap - (WM_LEFT - WM_BOX[0]) * scale
    wm_y = cap_top - (WM_CAP_TOP - WM_BOX[1]) * scale
    wm_w = (WM_BOX[2] - WM_BOX[0]) * scale
    wm_h = (WM_BOX[3] - WM_BOX[1]) * scale
    width = clear + dia + gap + (WM_BOX[2] - WM_LEFT) * scale + clear
    height = clear + dia + clear
    crop = Image.open(WORDMARK).crop(WM_BOX)
    os.makedirs(OUT, exist_ok=True)
    tmp = os.path.join(OUT, "_wordmark.png")
    crop.save(tmp)
    g = ""
    if guides:
        line = '<div style="position:absolute;%s;background:%s"></div>'
        g += line % ("left:0;right:0;top:%.1fpx;height:1px" % cap_top, "#1ABC9C")
        g += line % ("left:0;right:0;top:%.1fpx;height:1px" % (cap_top + cap), "#1ABC9C")
        g += line % ("left:0;right:0;top:%.1fpx;height:1px;opacity:.6" % (cap_top + cap / 2), "#e0b341")
        g += ('<div style="position:absolute;left:%.1fpx;top:%.1fpx;width:%.1fpx;height:%.1fpx;'
              'background:rgba(255,80,80,.35)"></div>' % (clear + dia, cap_top, gap, cap))
        g += ('<div style="position:absolute;left:0;top:0;right:0;bottom:0;border:%.1fpx solid rgba(90,140,255,.28)">'
              '</div>' % clear)
    return ('<div style="position:relative;width:%.1fpx;height:%.1fpx;background:#161617">'
            '<div style="position:absolute;left:%.1fpx;top:%.1fpx">%s</div>'
            '<img src="%s" style="position:absolute;left:%.1fpx;top:%.1fpx;width:%.1fpx;height:%.1fpx">%s</div>'
            % (width, height, clear, clear, svg(round(dia)), uri(tmp, "image/png"), wm_x, wm_y, wm_w, wm_h, g))


def main():
    os.makedirs(OUT, exist_ok=True)
    masters = {"ds-emblem.svg": svg(), "ds-emblem-small.svg": svg_small()}
    for name, text in masters.items():
        with open(os.path.join(OUT, name), "w") as f:
            f.write(text)
    sizes = "".join('<div class="sz">%s<span>%dpx</span></div>' % (emblem(p), p) for p in (128, 64, 48, 32, 16))
    html = """<!doctype html><html><head><meta charset="utf-8"><style>
@font-face{font-family:P;src:url(%(font)s)}
body{margin:0;background:#e9e9ea;font-family:P,sans-serif;color:#161617;width:1400px}
.wrap{padding:32px 40px}.row{display:flex;gap:24px;align-items:flex-start;margin-bottom:22px;flex-wrap:wrap}
.card{background:#161617;color:#fefefe;border-radius:18px;padding:20px;display:flex;flex-direction:column;align-items:center;gap:12px}
.cap{font-size:14px;color:#aaa}.sz{display:inline-flex;flex-direction:column;align-items:center;gap:6px;margin:0 10px}
.sz span{font-size:12px;color:#888}
</style></head><body><div class="wrap"><h1>DS emblem</h1>
<div class="row"><div class="card">%(big)s<div class="cap">400px</div></div>
<div class="card" style="flex-direction:row">%(sizes)s</div></div>
<div class="row"><div class="card">%(lock_g)s<div class="cap">Lock-up with guides</div></div>
<div class="card">%(lock)s<div class="cap">Lock-up</div></div></div>
</div></body></html>""" % dict(font=uri(FONT, "font/ttf"), big=svg(400), sizes=sizes,
                               lock_g=lockup_html(1.0, True), lock=lockup_html(1.0, False))
    print(shoot(html, "DS-LOGO-SHEET", 1400, 1100))
    for f in ("_png.html", "_png.png", "_wordmark.png"):
        try:
            os.remove(os.path.join(OUT, f))
        except FileNotFoundError:
            pass


if __name__ == "__main__":
    main()
