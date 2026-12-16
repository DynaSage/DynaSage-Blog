#!/usr/bin/env python3
"""List automation (and post_art.py) social images that are no longer needed, for deletion.

Each automated post gets a 3:4 social image (front matter `social_image`) that Make/Buffer
posts to Threads, X and Facebook within minutes of publishing. After that nothing uses it:
the blog shows the landscape `image`, and the RSS feed stops pointing at a social image once a
post is 28 days old (layouts/home.rssfeed.xml). So social images of posts older than
KEEP_DAYS are deleted to save space (.github/workflows/automation.yml); the blog images are
never touched.

  python3 automation/prune_media.py media   -> paths in the media repo (uploads/auto/...)
  python3 automation/prune_media.py static  -> paths in this repo (static/images/auto/...),
                                               used when the media repo was not available

Only files matching the automation's own naming (.../YYYY/MM/<name>-social.jpg) are ever
listed. A post's age is its newest of date/lastmod; drafts are skipped (not posted yet).
"""
import glob
import os
import re
import sys
from datetime import datetime, timedelta, timezone

KEEP_DAYS = 30
ROOT = os.environ.get("BLOG_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOCIAL_RE = re.compile(r"^\d{4}/\d{2}/[A-Za-z0-9._-]+-social\.jpg$")


def hugo_param(key, default):
    try:
        with open(os.path.join(ROOT, "hugo.toml"), encoding="utf-8") as f:
            m = re.search(r'(?m)^\s*%s\s*=\s*"([^"]+)"' % re.escape(key), f.read())
        return m.group(1) if m else default
    except OSError:
        return default


def front_matter(path):
    with open(path, encoding="utf-8") as f:
        head = f.read(6000)
    m = re.match(r"(?s)---\n(.*?)\n---", head)
    return m.group(1) if m else ""


def value(fm, key):
    m = re.search(r'(?m)^%s:\s*"?([^"\n]*)"?\s*$' % re.escape(key), fm)
    return m.group(1).strip() if m else ""


def when(fm):
    best = None
    for key in ("date", "lastmod"):
        try:
            t = datetime.fromisoformat(value(fm, key))
            t = t if t.tzinfo else t.replace(tzinfo=timezone.utc)
            best = t if best is None or t > best else best
        except ValueError:
            pass
    return best


def stale(kind):
    media = hugo_param("mediaBase", "https://dynasage.github.io/media/").rstrip("/") + "/uploads/auto/"
    site = hugo_param("baseURL", "https://blog.dynasage.com/").rstrip("/") + "/images/auto/"
    prefix, out_dir = (media, "uploads/auto/") if kind == "media" else (site, "static/images/auto/")
    cutoff = datetime.now(timezone.utc) - timedelta(days=KEEP_DAYS)
    out = []
    for path in glob.glob(os.path.join(ROOT, "content", "posts", "**", "*.html"), recursive=True):
        fm = front_matter(path)
        # automated posts, and admin posts given artwork by automation/post_art.py (art_source)
        if ("automation: true" not in fm and not value(fm, "art_source")) or re.search(r"(?m)^draft:\s*true", fm):
            continue
        social = value(fm, "social_image")
        t = when(fm)
        if not social.startswith(prefix) or t is None or t >= cutoff:
            continue
        rest = social[len(prefix):]
        if SOCIAL_RE.match(rest):
            out.append(out_dir + rest)
    return sorted(out)


if __name__ == "__main__":
    kind = (sys.argv[1:] or ["media"])[0]
    if kind not in ("media", "static"):
        sys.exit("usage: prune_media.py media|static")
    for p in stale(kind):
        print(p)
