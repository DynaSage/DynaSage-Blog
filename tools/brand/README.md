# Brand files

Everything with the round DS emblem on blog.dynasage.com and www.dynasage.com is generated
here from one geometry, so the files stay in step.

```
pip install shapely pillow numpy
python3 tools/brand/emblem.py              # SVG masters + preview sheet -> tools/brand/out/
python3 tools/brand/make_assets.py         # every icon/logo file -> tools/brand/out/files/ to review
python3 tools/brand/make_assets.py --apply # ...and copy them into this repo and ../.github
```

`make_assets.py` expects the www.dynasage.com repo (`.github`) checked out next to this one.
The design rules (stroke, ring, gradient, centring, small cut, lock-up) are at the top of
`emblem.py`; keep to them when changing anything.

| Style | Files |
|---|---|
| Rounded square, grey gradient | `static/brand/*.png` (apple, android, ms, favicons), `static/favicon.ico`, `.github/favicon.ico`, `.github/images/apple-icon-180x180.png`, `.github/images/favicon-*.png` |
| Round, emblem gradient (no ring) | `static/brand/Optimised/**` |
| Ringed emblem | `static/brand/roundsmall.png`, `static/admin/logo.png`, `automation/assets/mark.png`, `.github/images/logo-round.png` |
| Lock-up (emblem + wordmark) | `automation/assets/logo.png`, `.github/images/logo.png` |
| Share image | `.github/images/og.jpg` (emblem painted over the photo) |

32px and smaller use a separate pixel-fitted cut with no ring.
