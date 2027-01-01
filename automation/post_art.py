"""Lead and social images for posts written in the admin (.github/workflows/post-art.yml).

Every new post gets the same pair of images as an automated post:
  image         1200x675 (16:9) for the blog: the chosen photo cropped as-is (lead_style "crop",
                the default) with the round DS mark (config.json picture_mark), or DynaSage branded
                artwork (lead_style "branded", which has the mark already)
  social_image  1080x1440 (3:4) branded portrait for the social mirror (RSS -> Make -> Buffer)

The photo is front matter `lead_source` (set by the admin: the image picked with right-click,
else the first image in the post), falling back to `image`. Once made, `art_source`/`art_style`
record what the images were made from, so a post is only redone when its photo or style changes.

Only posts dated on/after ART_SINCE are touched (older posts keep their images), never
automated posts (automation/run.py makes theirs) and never drafts.

  python3 automation/post_art.py         # prints the posts it changed
Images go to .media-out/uploads/auto/YYYY/MM/ when MEDIA_UPLOAD is set (the workflow pushes them
to the media repo), else to static/images/auto/YYYY/MM/ on this site."""
import glob
import hashlib
import io
import json
import os
import re
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import brandart                                           # noqa: E402
from PIL import Image, ImageOps                           # noqa: E402

ART_SINCE = "2026-12-16"
MEDIA_OUT = os.path.join(ROOT, ".media-out")
UA = "Mozilla/5.0 (compatible; DynaSageBlog/1.0; +https://blog.dynasage.com/)"


def hugo_param(key, default):
    try:
        with open(os.path.join(ROOT, "hugo.toml"), encoding="utf-8") as f:
            for line in f:
                m = re.match(r'\s*%s\s*=\s*"([^"]*)"' % re.escape(key), line)
                if m:
                    return m.group(1)
    except OSError:
        pass
    return default


def mark_on():
    """Do lead pictures get the round DS mark? (admin -> Automation -> Lead picture)"""
    with open(os.path.join(HERE, "config.json"), encoding="utf-8") as f:
        return json.load(f).get("picture_mark", True)


def split(text):
    m = re.match(r"---\n(.*?)\n---\n?", text, re.S)
    return (m.group(1), text[m.end():]) if m else (None, text)


def get(fm, key):
    m = re.search(r'(?m)^%s:\s*(.*)$' % re.escape(key), fm)
    if not m:
        return ""
    v = m.group(1).strip()
    if len(v) >= 2 and v[0] == v[-1] == '"':
        v = v[1:-1].replace('\\"', '"').replace("\\\\", "\\")
    return v


def put(fm, key, value):
    line = '%s: "%s"' % (key, value.replace("\\", "\\\\").replace('"', '\\"'))
    if re.search(r'(?m)^%s:' % re.escape(key), fm):
        return re.sub(r'(?m)^%s:.*$' % re.escape(key), lambda _: line, fm, count=1)
    # keep the media keys together, after `image` and any of them already there
    lines = fm.split("\n")
    at = [i for i, l in enumerate(lines) if re.match(r"(image|social_image|lead_source|lead_style|art_source|art_style):", l)]
    if at:
        lines.insert(at[-1] + 1, line)
        return "\n".join(lines)
    return fm + "\n" + line


def labels(fm):
    m = re.search(r'(?m)^labels:\s*\[(.*)\]', fm)
    return re.findall(r'"([^"]+)"', m.group(1)) if m else []


def fetch(url):
    if url.startswith("/"):
        url = hugo_param("baseURL", "https://blog.dynasage.com/").rstrip("/") + url
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "image/*,*/*;q=0.5"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read(25 * 1024 * 1024)


def open_photo(data):
    try:
        im = Image.open(io.BytesIO(data))
        im.load()
        return ImageOps.exif_transpose(im).convert("RGB")
    except Exception:
        return None


def make(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    fm, body = split(text)
    if fm is None or re.search(r"(?m)^automation:\s*true", fm) or re.search(r"(?m)^draft:\s*true", fm):
        return None
    date = get(fm, "date")
    if date[:10] < ART_SINCE:
        return None
    src = get(fm, "lead_source") or get(fm, "image")
    style = get(fm, "lead_style") or "crop"
    if style not in ("crop", "branded"):
        style = "crop"
    if not src or src.startswith("data:") or re.search(r"/(uploads|images)/auto/", src):
        return None                                        # nothing to use, or our own artwork
    if get(fm, "art_source") == src and get(fm, "art_style") == style and get(fm, "social_image"):
        return None                                        # already done

    data = fetch(src)
    photo = open_photo(data)
    if photo is None:
        raise ValueError("not an image: " + src)
    title = get(fm, "title") or "DynaSage"
    label = (labels(fm) + [""])[0]
    if style == "branded":
        land = brandart.jpeg(brandart.landscape(brandart._open(data) or photo))
    else:
        land = brandart.cropped(data, min_side=1)
        if not land:
            land = brandart.jpeg(brandart.landscape(photo))
        elif mark_on():
            land = brandart.sealed(land)
    port = brandart.jpeg(brandart.portrait(brandart._open(data) or photo, title, label))

    url = get(fm, "url") or os.path.basename(path)
    slug = re.sub(r"[^a-z0-9-]+", "-", os.path.splitext(os.path.basename(url))[0].lower()).strip("-") or "post"
    # a new name whenever the photo or style changes, so caches never show the old picture
    stem = "%s-%s" % (slug[:60], hashlib.sha1((src + "|" + style).encode()).hexdigest()[:6])
    sub = date[:4] + "/" + date[5:7]
    if os.environ.get("MEDIA_UPLOAD"):
        folder = os.path.join(MEDIA_OUT, "uploads", "auto", sub)
        base = hugo_param("mediaBase", "https://dynasage.github.io/media/").rstrip("/") + "/uploads/auto/"
    else:
        folder = os.path.join(ROOT, "static", "images", "auto", sub)
        base = hugo_param("baseURL", "https://blog.dynasage.com/").rstrip("/") + "/images/auto/"
    os.makedirs(folder, exist_ok=True)
    for name, blob in ((stem + ".jpg", land), (stem + "-social.jpg", port)):
        with open(os.path.join(folder, name), "wb") as f:
            f.write(blob)
    link = base + sub + "/" + stem
    if not get(fm, "lead_source"):
        fm = put(fm, "lead_source", src)
    fm = put(fm, "image", link + ".jpg")
    fm = put(fm, "social_image", link + "-social.jpg")
    fm = put(fm, "art_source", src)
    fm = put(fm, "art_style", style)
    with open(path, "w", encoding="utf-8") as f:
        f.write("---\n" + fm + "\n---\n" + body)
    return style


def main():
    changed, failed = 0, 0
    for path in sorted(glob.glob(os.path.join(ROOT, "content", "posts", "*", "*", "*.html"))):
        try:
            style = make(path)
        except Exception as e:                             # one bad photo must not stop the rest
            failed += 1
            print("::warning::%s: %s" % (os.path.relpath(path, ROOT), e))
            continue
        if style:
            changed += 1
            print("%s (%s)" % (os.path.relpath(path, ROOT), style))
    print("post art: %d made, %d failed" % (changed, failed), file=sys.stderr)


if __name__ == "__main__":
    main()
