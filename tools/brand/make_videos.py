"""YouTube intro and end screen (Brandyx/intro.MP4, Brandyx/End-Screen-New.MOV) with the current DS mark.

  python3 tools/brand/make_videos.py     -> Brandyx/new/intro.MP4, Brandyx/new/End-Screen-New.MOV

The original animation, caption and audio are kept. Only the DS mark is swapped: on every frame
that shows the full mark, each colour channel's old mark is found (its bounding box and
brightness), erased, and the new mark is drawn fitted to the same box in that channel. That
keeps the RGB-split glitch, the scale motion and the fades frame-exact. The tumbling triangle
before the reveal is the same plain triangle in both logos and is left as it is.
Needs ffmpeg (brew install ffmpeg).
"""
import glob
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageFilter
from shapely import affinity

import make_assets as M

b4 = M.b4
SRC = os.path.join(b4.BLOG, "Brandyx")
OUT = os.path.join(SRC, "new")
GX0, GY0, GX1, GY1 = b4.L_MARK.bounds
_cache = {}


def mark_mask(size, x0, y0, w, h):
    """New mark coverage (0..1) in a size x size tile, fitted to the box (x0, y0, w, h). Width and
    height are fitted separately: the glitch squashes its colour copies (the old and new marks have
    the same proportions, so steady frames are not distorted)."""
    key = (size, round(x0 * 2), round(y0 * 2), round(w * 2), round(h * 2))
    if key not in _cache:
        kx, ky = w / (GX1 - GX0), h / (GY1 - GY0)
        geom = affinity.scale(b4.L_MARK, xfact=kx / ky, yfact=1, origin=(GX0, GY0))
        _cache[key] = M.poly_mask(geom, size, ky, x0 - GX0 * ky, y0 - GY0 * ky)
    return _cache[key]


def fix_frame(path, box, is_mark, square_check=False):
    """box = (x, y, size): square region holding the mark. is_mark(bbox) says whether what is
    there is the mark (not the caption)."""
    im = Image.open(path).convert("RGB")
    x, y, s = box
    a = np.asarray(im).astype(float)
    reg = a[y:y + s, x:x + s].copy()
    lit = reg.max(-1) > 40
    if not lit.any():
        return False
    ys, xs = np.nonzero(lit)
    if not is_mark((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)):
        return False
    dim = reg.max(-1)
    if square_check and ((dim > 4) & (dim < 30)).sum() > 0.02 * s * s:
        return False                     # the tumble's dark square is still there: triangle only
    # background without the old mark: keeps any haze or glow the frame has (no black box)
    hole = np.asarray(Image.fromarray((reg.max(-1) > 40).astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(9))) > 0
    out = reg.copy()
    out[hole] = np.median(reg[~hole], axis=0) if (~hole).any() else 0
    for ch in range(3):
        c = reg[..., ch]
        on = c > 110
        if not on.any():
            continue
        # during the glitch each channel holds an offset copy; overlaps with the other copies show
        # as white, so measure the copy from the pixels lit in this channel only when there are
        # enough of them
        others = np.delete(reg, ch, axis=-1).max(-1) < 60
        pure = on & others
        cy, cx = np.nonzero(pure if pure.sum() > 0.15 * on.sum() else on)
        bx0, by0, bx1, by1 = cx.min(), cy.min(), cx.max() + 1, cy.max() + 1
        level = np.percentile(c[on], 95)
        out[..., ch] = np.maximum(out[..., ch], mark_mask(s, bx0, by0, bx1 - bx0, by1 - by0) * level)
    grid = block_grid(reg.max(-1))
    if grid:                             # the pixel dissolve at the end: same blocks, same grid
        out = pixelate(out, grid)
    a[y:y + s, x:x + s] = out
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(path)
    return True


def _grid(grey, axis):
    """(block size, phase) along one axis from where the edges fall, or None if not pixelated."""
    g = np.abs(np.diff(grey, axis=axis)).sum(axis=1 - axis)
    if g.max() <= 0:
        return None
    edges = np.nonzero(g > 0.25 * g.max())[0] + 1
    if len(edges) < 3 or g[edges - 1].sum() < 0.8 * g.sum():
        return None
    steps = np.diff(edges)
    steps = steps[steps > 2]
    if not len(steps):
        return None
    b = int(np.median(steps))
    return (b, int(edges[0] % b)) if b >= 4 else None


def block_grid(grey):
    """((bx, px), (by, py)) of the end's pixel dissolve, or None."""
    if (grey > 40).sum() < 50:
        return None
    gx, gy = _grid(grey, 1), _grid(grey, 0)
    return (gx, gy) if gx and gy else None


def pixelate(img, grid):
    """Mean over the same blocks, on the same grid."""
    (bx, px), (by, py) = grid
    out = img.copy()
    h, w = img.shape[:2]
    xs = list(range(px - bx if px else 0, w, bx))
    ys = list(range(py - by if py else 0, h, by))
    for y0 in ys:
        for x0 in xs:
            sl = (slice(max(y0, 0), min(y0 + by, h)), slice(max(x0, 0), min(x0 + bx, w)))
            if out[sl].size:
                out[sl] = img[sl].mean(axis=(0, 1))
    return out


def run(*cmd):
    subprocess.run(cmd, check=True)


def remake(name, out_name, first_frame, box, is_mark, codec, square_check=False):
    tmp = tempfile.mkdtemp(prefix="dsvid-")
    src = os.path.join(SRC, name)
    rate = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                           "stream=r_frame_rate", "-of", "csv=p=0", src],
                          capture_output=True, text=True, check=True).stdout.strip()
    run("ffmpeg", "-v", "error", "-i", src, os.path.join(tmp, "%04d.png"))
    frames = sorted(glob.glob(os.path.join(tmp, "*.png")))
    n = 0
    for i, f in enumerate(frames):
        if i >= first_frame and fix_frame(f, box, is_mark, square_check):
            n += 1
    print(name, "frames:", len(frames), "mark replaced on", n)
    dst = os.path.join(OUT, out_name)
    run("ffmpeg", "-v", "error", "-y", "-framerate", rate, "-i", os.path.join(tmp, "%04d.png"),
        "-i", src, "-map", "0:v", "-map", "1:a", "-c:a", "copy", *codec, "-pix_fmt", "yuv420p",
        dst)                                   # full video length (the audio may end a little earlier)
    shutil.rmtree(tmp)
    return dst


def main():
    os.makedirs(OUT, exist_ok=True)
    # intro: the glitch starts at frame 149 (2.48 s), the letters a little later; the caption sits far below
    remake("intro.MP4", "intro.MP4", 149, (1300, 500, 1200), lambda b: True,
           ["-c:v", "libx264", "-crf", "14", "-preset", "slow", "-movflags", "+faststart"], square_check=True)
    # end screen: the spaced caption and the mark share the centre line; the mark is the narrow one
    remake("End-Screen-New.MOV", "End-Screen-New.MOV", 0, (1320, 485, 1200),
           lambda b: (b[2] - b[0]) < 300,
           ["-c:v", "libx265", "-crf", "16", "-tag:v", "hvc1"])
    print(OUT)


if __name__ == "__main__":
    sys.exit(main())
