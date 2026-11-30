#!/usr/bin/env python3
"""Migrate the Blogger Takeout export into Hugo content.

Reads  legacy/blogger/Blogs/DynaSage_/feed.atom (Google Takeout)
Writes content/posts/YYYY/MM/<slug>.html   one file per post (raw Blogger HTML body)
       content/p/<slug>.html               static pages
       content/search/label/<id>/_index.md one list page per label (exact Blogger URL)
       data/labels.json, data/comments.json, data/blog.json
       url-map.csv, migration-report.json

Re-running is safe: files are regenerated from the Takeout, downloaded images are cached.
Usage: python tools/migrate.py [--no-images]
"""
import csv
import hashlib
import html
import json
import os
import re
import sys
import unicodedata
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FEED = os.path.join(ROOT, "legacy", "blogger", "Blogs", "DynaSage_", "feed.atom")
NS = {"a": "http://www.w3.org/2005/Atom", "b": "http://schemas.google.com/blogger/2018"}
IST = timezone(timedelta(hours=5, minutes=30))
SITE = "https://blog.dynasage.com"

# URLs deliberately not migrated (none: everything in the Takeout that was live is restored).
EXCLUDED = set()
# Characters that cannot appear in a file/directory name on every platform.
UNSAFE_PATH_CHARS = set('/?#%:*"<>|\\')


def p(*parts):
    return os.path.join(ROOT, *parts)


def text_of(body):
    """Plain text of a post body, close to Blogger's snippet source."""
    t = re.sub(r"(?is)<(script|style|noscript)\b.*?</\1\s*>", " ", body)
    t = re.sub(r"(?is)<!--.*?-->", " ", t)
    t = re.sub(r"(?i)<br\s*/?>|</(p|div|h[1-6]|li|tr)>", " ", t)
    t = re.sub(r"(?s)<[^>]*>", "", t)
    t = html.unescape(t).replace("\xa0", " ")
    return re.sub(r"\s+", " ", t).strip()


def blogger_snippet(text, length):
    """snippet(..., {length: N}) -> first N-1 chars + ellipsis when truncated."""
    if len(text) <= length:
        return text
    return text[: length - 3].rstrip() + "…"


def first_image(body):
    m = re.search(r"""<img\b[^>]*?\ssrc\s*=\s*["']([^"']+)["']""", body, re.I)
    if m:
        return html.unescape(m.group(1))
    m = re.search(r"youtube(?:-nocookie)?\.com/(?:embed|v)/([A-Za-z0-9_-]{6,})", body)
    if m:
        return "https://img.youtube.com/vi/%s/hqdefault.jpg" % m.group(1)
    return ""


def iso(ts):
    if not ts:
        return ""
    d = datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(IST)
    return d.replace(microsecond=0).isoformat()


def yq(s):
    """YAML double-quoted scalar (JSON strings are valid YAML)."""
    return json.dumps(s, ensure_ascii=False)


def label_path(name):
    """Exact Blogger label URL, or a safe fallback for names that cannot be paths."""
    if any(c in UNSAFE_PATH_CHARS for c in name) or name.endswith((".", " ")) or name in ("", ".", "..") or len(name.encode("utf-8")) > 120:
        return "/search/label/_/%s/" % hashlib.md5(name.encode("utf-8")).hexdigest()[:12], False
    return "/search/label/%s/" % name, True


def blogger_label_url(name):
    return "/search/label/" + urllib.parse.quote(name, safe="")


def slugify(title):
    s = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return s[:60].strip("-") or "untitled"


# --------------------------------------------------------------------------- images
IMG_DIR = p("static", "images", "blogger")


def localize_images(body, cache, failures, enabled):
    """Download images hosted on the (suspended) Blogger account and rewrite references."""

    def repl(m):
        url = html.unescape(m.group(0))
        if url in cache:
            return cache[url]
        if not enabled:
            return m.group(0)
        name = hashlib.sha1(url.encode()).hexdigest()[:16]
        existing = [f for f in os.listdir(IMG_DIR) if f.startswith(name)] if os.path.isdir(IMG_DIR) else []
        if existing:
            cache[url] = "/images/blogger/" + existing[0]
            return cache[url]
        try:
            req = urllib.request.Request(url if url.startswith("http") else "https:" + url,
                                         headers={"User-Agent": "Mozilla/5.0 (blog-migration)"})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = r.read()
                ctype = r.headers.get("Content-Type", "")
            ext = {"image/png": ".png", "image/gif": ".gif", "image/webp": ".webp",
                   "image/svg+xml": ".svg"}.get(ctype.split(";")[0], ".jpg")
            os.makedirs(IMG_DIR, exist_ok=True)
            with open(os.path.join(IMG_DIR, name + ext), "wb") as f:
                f.write(data)
            cache[url] = "/images/blogger/" + name + ext
        except Exception as e:  # keep the original reference on failure
            failures.append({"url": url, "error": str(e)})
            cache[url] = m.group(0)
        return cache[url]

    pat = r"(?:https?:)?//(?:blogger\.googleusercontent\.com/img/[^\s\"'<>)]+|\d\.bp\.blogspot\.com/[^\s\"'<>)]+)"
    return re.sub(pat, repl, body)


def write_md(path, fm):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    lines = ["---"]
    for k, v in fm.items():
        if k == "build":
            lines += ["build:", "  render: never", "  list: never"]
        else:
            lines.append("%s: %s" % (k, yq(v)))
    lines.append("---")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


def copy_assets():
    """Theme assets that the live blog loaded from this repository's old GitHub Pages site."""
    import shutil
    legacy = p("legacy")
    pairs = [
        (os.path.join(legacy, "blogger", "Albums", "Blog Files", "carousel"), p("static", "blogfiles", "carousel")),
    ]
    for src, dst in pairs:
        os.makedirs(dst, exist_ok=True)
        for f in os.listdir(src):
            if f.lower().endswith((".png", ".jpg", ".gif", ".webp")):
                shutil.copy2(os.path.join(src, f), os.path.join(dst, f))
    shutil.copy2(os.path.join(legacy, "blogger", "Albums", "Blog Files", "googleapis.js"), p("static", "blogfiles", "googleapis.js"))
    for f in ("manifest.json", "serviceworker.js"):
        shutil.copy2(os.path.join(legacy, f), p("static", f))
    os.makedirs(p("static", "js"), exist_ok=True)
    shutil.copy2(os.path.join(legacy, "js", "cookienotice.js"), p("static", "js", "cookienotice.js"))
    shutil.copy2(os.path.join(legacy, "blogger", "Blogs", "DynaSage_", "favicon.ico"), p("static", "favicon.ico"))


def download_profile_photo():
    dst = p("static", "images", "profile.png")
    if os.path.exists(dst):
        return True
    with open(os.path.join(ROOT, "legacy", "blogger", "Profile", "profile.csv"), encoding="utf-8") as f:
        row = next(csv.DictReader(f))
    try:
        req = urllib.request.Request(row["profile_photo_url"], headers={"User-Agent": "Mozilla/5.0 (blog-migration)"})
        with urllib.request.urlopen(req, timeout=30) as r, open(dst, "wb") as out:
            out.write(r.read())
        return True
    except Exception as e:
        print("profile photo download failed:", e)
        return False


# --------------------------------------------------------------------------- main
def main():
    download = "--no-images" not in sys.argv
    root = ET.parse(FEED).getroot()
    blog_title = root.findtext("a:title", namespaces=NS)

    posts, pages, comments, skipped = [], [], [], []
    for e in root.findall("a:entry", NS):
        kind = e.findtext("b:type", namespaces=NS)
        status = (e.findtext("b:status", namespaces=NS) or "").upper()
        rec = {
            "id": (e.findtext("a:id", namespaces=NS) or "").rsplit(".", 1)[-1],
            "kind": kind,
            "status": status,
            "title": e.findtext("a:title", namespaces=NS) or "",
            "body": e.findtext("a:content", namespaces=NS) or "",
            "published": e.findtext("a:published", namespaces=NS) or e.findtext("b:created", namespaces=NS),
            "updated": e.findtext("a:updated", namespaces=NS),
            "filename": e.findtext("b:filename", namespaces=NS) or "",
            "labels": [c.get("term") for c in e.findall("a:category", NS) if c.get("term")],
            "author": e.findtext("a:author/a:name", namespaces=NS) or "Utsanjan Maity",
            "meta": e.findtext("b:metaDescription", namespaces=NS) or "",
            "parent": (e.findtext("b:parent", namespaces=NS) or "").rsplit(".", 1)[-1],
            "reply_to": (e.findtext("b:inReplyTo", namespaces=NS) or "").rsplit(".", 1)[-1],
            "author_uri": e.findtext("a:author/a:uri", namespaces=NS) or "",
        }
        if kind == "COMMENT":
            comments.append(rec)
        elif status not in ("LIVE", "DRAFT"):
            skipped.append({"url": rec["filename"], "title": rec["title"], "reason": "status " + status})
        elif rec["filename"] in EXCLUDED:
            skipped.append({"url": rec["filename"], "title": rec["title"], "reason": "excluded: harassment tool"})
        elif kind == "POST":
            posts.append(rec)
        elif kind == "PAGE":
            pages.append(rec)

    # Comments grouped by post id
    by_post = {}
    for c in comments:
        if c["status"] != "LIVE":
            continue
        by_post.setdefault(c["parent"], []).append({
            "id": c["id"], "author": c["author"], "uri": c["author_uri"],
            "date": iso(c["published"]), "body": c["body"], "reply_to": c["reply_to"],
        })
    for v in by_post.values():
        v.sort(key=lambda x: x["date"])

    # Labels (counts from live posts, like Blogger's label widget)
    counts = {}
    for r in posts:
        if r["status"] == "LIVE":
            for l in r["labels"]:
                counts[l] = counts.get(l, 0) + 1
    labels = {}
    for name, n in counts.items():
        path, exact = label_path(name)
        labels[name] = {"u": path, "c": n, "exact": exact}

    # Clean generated directories
    import shutil
    for d in (p("content", "posts"), p("content", "p"), p("content", "search", "label")):
        shutil.rmtree(d, ignore_errors=True)

    # Section index files: /posts/ and /p/ are not pages on Blogger
    write_md(p("content", "posts", "_index.md"), {"title": "Posts", "build": None})
    write_md(p("content", "p", "_index.md"), {"title": "Pages", "build": None})

    img_cache, img_fail = {}, []
    os.makedirs(p("static", "images"), exist_ok=True)
    if download:
        download_profile_photo()
    url_rows = []
    used_draft_paths = set()

    for r in posts:
        draft = r["status"] == "DRAFT"
        url = r["filename"]
        if not url:
            d = datetime.fromisoformat(iso(r["published"]))
            url = "/%04d/%02d/%s.html" % (d.year, d.month, slugify(r["title"]))
            while url in used_draft_paths:
                url = url[:-5] + "-1.html"
        used_draft_paths.add(url)
        m = re.match(r"^/(\d{4})/(\d{2})/(.+)\.html$", url)
        year, month, slug = m.groups()
        body = localize_images(r["body"], img_cache, img_fail, download)
        text = text_of(body)
        n_comments = len(by_post.get(r["id"], []))
        fm = [
            "---",
            "title: " + yq(r["title"]),
            "date: " + iso(r["published"]),
            "lastmod: " + iso(r["updated"]),
            "url: " + yq(url),
            "labels: " + json.dumps(sorted(r["labels"], key=str.casefold), ensure_ascii=False),
            "author: " + yq(r["author"]),
            "image: " + yq(first_image(body)),
            "snippet: " + yq(blogger_snippet(text, 90)),
            "summary_text: " + yq(text[:140] + ("..." if len(text) > 140 else "")),
            "description: " + yq(r["meta"]),
            "blogger_id: " + yq(r["id"]),
            "comments: true",
            "comment_count: %d" % n_comments,
            "release: published",
        ]
        if draft:
            fm.append("draft: true")
        fm.append("---")
        out = p("content", "posts", year, month, slug + ".html")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(fm) + "\n" + body + "\n")
        if not draft:
            url_rows.append((SITE + url, url, "200", "post"))

    for r in pages:
        url = r["filename"]
        slug = re.match(r"^/p/(.+)\.html$", url).group(1)
        body = localize_images(r["body"], img_cache, img_fail, download)
        text = text_of(body)
        fm = ["---", "title: " + yq(r["title"]), "date: " + iso(r["published"]),
              "lastmod: " + iso(r["updated"]), "url: " + yq(url), "type: page",
              "author: " + yq(r["author"]), "image: " + yq(first_image(body)),
              "summary_text: " + yq(text[:140] + ("..." if len(text) > 140 else "")),
              "description: " + yq(r["meta"]), "blogger_id: " + yq(r["id"]), "comments: false",
              "draft: true" if r["status"] == "DRAFT" else "release: published", "---"]
        out = p("content", "p", slug + ".html")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(fm) + "\n" + body + "\n")
        url_rows.append((SITE + url, url, "200", "page"))

    # One list page per label, at the exact Blogger URL
    os.makedirs(p("content", "search", "label"), exist_ok=True)
    with open(p("content", "search", "label", "_index.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("---\ntitle: Labels\nbuild:\n  render: never\n  list: never\n---\n")
    for name, info in labels.items():
        d = p("content", "search", "label", hashlib.md5(name.encode("utf-8")).hexdigest()[:12])
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "_index.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write("---\ntitle: %s\nlabel: %s\nurl: %s\ntype: label\nlayout: label\n---\n"
                    % (yq(name), yq(name), yq(info["u"])))
        status = "200" if info["exact"] else "404->js-redirect"
        url_rows.append((SITE + blogger_label_url(name), info["u"], status, "label"))

    # Archive pages: /YYYY/ and /YYYY/MM/ (Blogger serves both)
    shutil.rmtree(p("content", "archive"), ignore_errors=True)
    months = sorted({datetime.fromisoformat(iso(r["published"])).strftime("%Y/%m") for r in posts if r["status"] == "LIVE"})
    write_md(p("content", "archive", "_index.md"), {"title": "Archive", "build": None})
    for y in sorted({m[:4] for m in months}):
        write_md(p("content", "archive", y, "_index.md"), {"title": y, "url": "/%s/" % y, "layout": "archive", "year": y})
        url_rows.append((SITE + "/%s/" % y, "/%s/" % y, "200", "archive"))
    for m in months:
        y, mo = m.split("/")
        name = datetime(int(y), int(mo), 1).strftime("%B %Y")
        write_md(p("content", "archive", y, mo, "_index.md"),
                 {"title": name, "url": "/%s/%s/" % (y, mo), "layout": "archive", "year": y, "month": mo})
        url_rows.append((SITE + "/%s/%s/" % (y, mo), "/%s/%s/" % (y, mo), "200", "archive"))

    copy_assets()

    for u in sorted(EXCLUDED):
        url_rows.append((SITE + u, "/", "redirect", "excluded"))

    # Data files
    os.makedirs(p("data"), exist_ok=True)
    with open(p("data", "labels.json"), "w", encoding="utf-8") as f:
        json.dump({k: {"u": urllib.parse.quote(v["u"], safe="/"), "c": v["c"]} for k, v in labels.items()}, f, ensure_ascii=False, separators=(",", ":"))
    with open(p("data", "comments.json"), "w", encoding="utf-8") as f:
        json.dump(by_post, f, ensure_ascii=False, indent=1)
    os.makedirs(p("static"), exist_ok=True)
    # Alphabetical by the visible name: ignore case, accents and leading (non-breaking) spaces,
    # which ~770 Blogger labels carry. /labels.json for the widget is generated by the build
    # (layouts/home.labels.json), featured labels first (data/featuredlabels.json).
    def label_sort_key(name):
        t = unicodedata.normalize("NFKD", name.replace(" ", " ").strip())
        return ("".join(c for c in t if not unicodedata.combining(c)).casefold(), name)
    ordered = sorted(labels.items(), key=lambda kv: label_sort_key(kv[0]))
    with open(p("data", "labelnames.json"), "w", encoding="utf-8") as f:
        json.dump([k for k, _ in ordered], f, ensure_ascii=False)
    # Map of Blogger label URLs that could not be reproduced exactly -> real path (used by 404.html)
    with open(p("static", "label-redirects.json"), "w", encoding="utf-8") as f:
        json.dump({k: urllib.parse.quote(v["u"], safe="/") for k, v in labels.items() if not v["exact"]}, f, ensure_ascii=False, separators=(",", ":"))

    with open(p("url-map.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["old_url", "new_path", "expected", "type"])
        w.writerows(url_rows)

    report = {
        "blog_title": blog_title,
        "found": {
            "posts_live": sum(1 for r in posts if r["status"] == "LIVE") + sum(1 for s in skipped if s["url"].startswith("/20") and "excluded" in s["reason"]),
            "posts_draft": sum(1 for r in posts if r["status"] == "DRAFT"),
            "pages": len(pages) + sum(1 for s in skipped if s["url"].startswith("/p/")),
            "comments": len(comments),
            "labels": len(labels),
        },
        "migrated": {
            "posts_live": sum(1 for r in posts if r["status"] == "LIVE"),
            "posts_draft": sum(1 for r in posts if r["status"] == "DRAFT"),
            "pages": len(pages),
            "comments": sum(len(v) for v in by_post.values()),
            "labels": len(labels),
            "labels_with_exact_url": sum(1 for v in labels.values() if v["exact"]),
            "blogger_images_localized": sum(1 for k, v in img_cache.items() if v.startswith("/images/")),
        },
        "skipped": skipped,
        "image_failures": img_fail,
    }
    with open(p("migration-report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps({k: report[k] for k in ("found", "migrated")}, indent=2))
    print("skipped:", len(skipped), "image failures:", len(img_fail))


if __name__ == "__main__":
    main()
