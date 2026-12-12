#!/usr/bin/env python3
"""RSS -> AI rewrite -> Hugo post. Replaces the Make.com scenario.

Runs in GitHub Actions (.github/workflows/automation.yml). Standard library only.
  1. Read automation/config.json (editable from the admin panel)
  2. Fetch enabled feeds, skip items already in automation/state.json (dedupe by link/guid)
  3. Rewrite with the AI providers that are on, sharing the work between them (providers.py)
  4. Write content/posts/YYYY/MM/<slug>.html with a visible, nofollow source credit
     (draft in "review" mode, published in "publish" mode), honouring the daily cap
  5. Append a run record to automation/runs.json; exit non-zero on total failure
Keys are GitHub Actions secrets, never in the repo (see providers.py).
"""
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import providers  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTO = os.path.join(ROOT, "automation")
IST = timezone(timedelta(hours=5, minutes=30))
UA = "Mozilla/5.0 (compatible; DynaSageBlogBot/1.0; +https://blog.dynasage.com/p/contacts.html)"


def load(name, default):
    try:
        with open(os.path.join(AUTO, name), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def save(name, data):
    with open(os.path.join(AUTO, name), "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")


def http(url, data=None, headers=None, timeout=60):
    req = urllib.request.Request(url, data=data, headers=dict({"User-Agent": UA}, **(headers or {})))
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def strip_tags(s):
    s = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", s or "")
    s = re.sub(r"(?s)<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


MRSS = "http://search.yahoo.com/mrss/"
ATOM = "http://www.w3.org/2005/Atom"


def norm_img(u, link):
    """Absolutise an image URL and force https (http would be blocked as mixed content)."""
    u = (u or "").strip()
    if not u:
        return ""
    if u.startswith("//"):
        u = "https:" + u
    elif not u.startswith(("http://", "https://")):
        u = urllib.parse.urljoin(link or "", u)
    if u.startswith("http://"):
        u = "https://" + u[len("http://"):]
    return u


def find_image(el, raw_body, link):
    """Lead image for an <item>/<entry>: Media RSS, enclosure, then first <img> in the body."""
    for tag in ("content", "thumbnail"):
        for m in el.iter("{%s}%s" % (MRSS, tag)):
            u, t, med = m.get("url"), (m.get("type") or "").lower(), (m.get("medium") or "").lower()
            if u and (tag == "thumbnail" or med == "image" or t.startswith("image/") or not t):
                return norm_img(u, link)
    for enc in el.iter("enclosure"):
        if (enc.get("type") or "").lower().startswith("image/") and enc.get("url"):
            return norm_img(enc.get("url"), link)
    for a in el.iter("{%s}link" % ATOM):
        if a.get("rel") == "enclosure" and (a.get("type") or "").lower().startswith("image/"):
            return norm_img(a.get("href"), link)
    m = re.search(r"(?i)<img[^>]+\bsrc\s*=\s*['\"]([^'\"]+)['\"]", raw_body or "")
    return norm_img(m.group(1), link) if m else ""


# ----------------------------------------------------------------------------- feeds
def parse_feed(raw):
    """RSS 2.0 and Atom. Returns [{id, link, title, text, author, categories}]."""
    root = ET.fromstring(raw)
    ns = {"a": "http://www.w3.org/2005/Atom", "content": "http://purl.org/rss/1.0/modules/content/",
          "dc": "http://purl.org/dc/elements/1.1/"}
    items = []
    for it in root.iter("item"):
        link = (it.findtext("link") or "").strip()
        body = it.findtext("content:encoded", namespaces=ns) or it.findtext("description") or ""
        items.append({"id": (it.findtext("guid") or link).strip(), "link": link, "title": strip_tags(it.findtext("title")),
                      "text": strip_tags(body), "image": find_image(it, body, link),
                      "author": strip_tags(it.findtext("dc:creator", namespaces=ns) or ""),
                      "categories": [strip_tags(c.text) for c in it.findall("category") if c.text]})
    for e in root.findall("a:entry", ns):
        link = ""
        for l in e.findall("a:link", ns):
            if l.get("rel", "alternate") == "alternate":
                link = l.get("href", "")
        body = e.findtext("a:content", namespaces=ns) or e.findtext("a:summary", namespaces=ns) or ""
        items.append({"id": e.findtext("a:id", namespaces=ns) or link, "link": link,
                      "title": strip_tags(e.findtext("a:title", namespaces=ns)), "text": strip_tags(body),
                      "image": find_image(e, body, link),
                      "author": strip_tags(e.findtext("a:author/a:name", namespaces=ns) or ""), "categories": []})
    return items


# ----------------------------------------------------------------------------- AI
def rewrite(cfg, item, feed, state):
    prompt = "%s\n\nSOURCE: %s\nSOURCE TITLE: %s\nSOURCE TEXT:\n%s" % (
        cfg["prompt"], feed["name"], item["title"], item["text"][:12000])
    if not feed.get("reuse_allowed"):
        prompt += "\n\nThe source does NOT allow republishing: keep the summary brief (max 120 words) and make the commentary the main part."
    if cfg.get("labels_allowed"):
        prompt += "\n\nFor labels, choose ONLY from this list (exact spelling): " + json.dumps(cfg["labels_allowed"], ensure_ascii=False)

    def accept(text):
        data = json.loads(re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip()))
        if not data.get("title") or len(strip_tags(data.get("html", ""))) < 300:
            raise ValueError("AI response too short or missing title")
        return data

    return providers.run(http, cfg, state, prompt, accept, day=datetime.now(IST).date().isoformat())


# ----------------------------------------------------------------------------- output
def blog_slug(title):
    s = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    if len(s) > 40:
        s = s[:40]
        if "-" in s:
            s = s[: s.rindex("-")]
    return s or "post"


def sanitize(body):
    body = re.sub(r"(?is)<(script|style|iframe|object|embed|form|img)\b.*?(</\1>|/?>)", "", body)
    body = re.sub(r"(?i)\son\w+\s*=\s*(['\"]).*?\1", "", body)
    return body.strip()


def pick_labels(cfg, feed, suggested):
    """Labels for an automated post, from a fixed vocabulary only.

    Every new label adds label pages to the site (which must stay under GitHub Pages' 1 GB
    limit), so automation never creates labels: AI suggestions are kept only when they match
    `labels_allowed` (case-insensitive, stored with the list's spelling); the feed's own
    `labels` and `labels_default` are always added first. At most `max_labels` (default 3).
    """
    allowed = {l.casefold(): l for l in cfg.get("labels_allowed", [])}
    fixed = list(feed.get("labels", [])) + list(cfg.get("labels_default", []))
    out = []
    for l in fixed + [allowed.get(x.strip().casefold()) for x in (suggested or []) if isinstance(x, str)]:
        if l and l not in out:
            out.append(l)
    return sorted(out[: int(cfg.get("max_labels", 3))], key=str.casefold)


def write_post(cfg, item, feed, data, now):
    publish = cfg.get("mode") == "publish"
    d = now.astimezone(IST)
    title = data["title"].strip()[:120]
    slug = blog_slug(title)
    rel = "content/posts/%04d/%02d/%s.html" % (d.year, d.month, slug)
    n = 1
    while os.path.exists(os.path.join(ROOT, rel)):
        n += 1
        rel = "content/posts/%04d/%02d/%s_%d.html" % (d.year, d.month, slug, n)
    url = "/" + rel.split("content/posts/", 1)[1]
    src = html.escape(item["link"], quote=True)
    # Lead image, hotlinked from the source and floated right, the way the older posts did it.
    # referrerpolicy=no-referrer keeps the blog URL out of the request so hotlink protection is less likely to block it.
    img = ""
    if item.get("image"):
        img = ("<img src=\"%s\" alt=\"%s\" class=\"wp-post-image\" "
               "style=\"float:right; margin:0 0 10px 10px; max-width:360px; height:auto;\" "
               "loading=\"lazy\" referrerpolicy=\"no-referrer\" />\n"
               % (html.escape(item["image"], quote=True), html.escape(title, quote=True)))
    # Source credit, same visible format the blog always used, plus rel=nofollow.
    body = img + sanitize(data["html"]) + (
        "\n<div class='source-credit'><br>\nfrom <a href=\"%s\" rel=\"nofollow noopener\" target=\"_blank\">%s</a>"
        "<br>\n-via <a href=\"https://blog.dynasage.com\">DynaSage</a></div>\n" % (src, html.escape(feed["name"])))
    text = strip_tags(body)
    labels = pick_labels(cfg, feed, data.get("labels"))
    iso = d.replace(microsecond=0).isoformat()
    fm = [
        "---",
        "title: " + json.dumps(title, ensure_ascii=False),
        "date: " + iso,
        "lastmod: " + iso,
        "url: " + json.dumps(url),
        "labels: " + json.dumps(labels, ensure_ascii=False),
        "author: " + json.dumps(cfg.get("author", "Utsanjan Maity")),
        "image: " + json.dumps(item.get("image") or "", ensure_ascii=False),
        "snippet: " + json.dumps(text if len(text) <= 90 else text[:87].rstrip() + "…", ensure_ascii=False),
        "summary_text: " + json.dumps(text[:140] + ("..." if len(text) > 140 else ""), ensure_ascii=False),
        "description: " + json.dumps((data.get("meta_description") or "")[:160], ensure_ascii=False),
        "comments: true",
        "comment_count: 0",
        "release: published",
        "automation: true",
        "source_url: " + json.dumps(item["link"]),
        "source_name: " + json.dumps(feed["name"]),
    ]
    if not publish:
        fm.append("draft: true")
    fm.append("---")
    path = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(fm) + "\n" + body)
    return rel


def main():
    cfg = load("config.json", {})
    state = load("state.json", {"processed": {}})
    runs = load("runs.json", [])
    now = datetime.now(timezone.utc)
    run = {"started": now.isoformat(), "result": "ok", "created": 0, "files": [], "errors": [], "skipped_feeds": []}
    if os.environ.get("TEST_PROVIDERS") == "true":
        save("providers.json", {"checked": now.isoformat(), "results": providers.check(http, cfg)})
        return
    force = os.environ.get("FORCE_RUN") == "true"
    if not cfg.get("enabled") and not force:
        run["result"] = "disabled"
        print("Automation is disabled in automation/config.json")
    else:
        today = now.astimezone(IST).date().isoformat()
        done_today = sum(1 for v in state["processed"].values() if v.get("day") == today and v.get("file"))
        budget = min(int(cfg.get("daily_cap", 5)) - done_today, int(cfg.get("max_per_run", 2)))
        for feed in cfg.get("feeds", []):
            if budget <= 0:
                break
            if not feed.get("enabled"):
                continue
            try:
                items = parse_feed(http(feed["url"], timeout=30))
            except Exception as e:
                run["errors"].append("%s: feed error: %s" % (feed["name"], e))
                continue
            for item in items:
                if budget <= 0:
                    break
                key = item["link"] or item["id"]
                if not key or key in state["processed"]:
                    continue
                if len(item["text"]) < int(cfg.get("min_source_chars", 400)):
                    state["processed"][key] = {"day": today, "skipped": "too short"}
                    continue
                try:
                    data, pid, model = rewrite(cfg, item, feed, state)
                    rel = write_post(cfg, item, feed, data, now)
                    state["processed"][key] = {"day": today, "file": rel, "ai": pid}
                    run.setdefault("ai", {})[pid] = run.get("ai", {}).get(pid, 0) + 1
                    run["files"].append(rel)
                    run["created"] += 1
                    budget -= 1
                except providers.NoProvider as e:  # the article stays in the queue for the next run
                    run["errors"].append("no AI provider available, stopping: %s" % e)
                    budget = 0
                except Exception as e:
                    run["errors"].append("%s: %s" % (item["title"][:60], e))
                    state["processed"][key] = {"day": today, "error": str(e)[:200]}
        if run["errors"] and not run["created"]:
            run["result"] = "failed"
        elif run["errors"]:
            run["result"] = "partial"
    # keep the dedupe list bounded (last 5,000 items)
    if len(state["processed"]) > 5000:
        state["processed"] = dict(list(state["processed"].items())[-5000:])
    save("state.json", state)
    save("runs.json", ([run] + runs)[:200])
    print(json.dumps(run, indent=1))
    if run["result"] == "failed":
        sys.exit(1)


if __name__ == "__main__":
    main()
