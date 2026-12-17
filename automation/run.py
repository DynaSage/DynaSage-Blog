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
import email.utils
import html
import json
import os
import random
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


def parse_date(s):
    """A feed item's date as an aware datetime, or None. Handles RFC822 (RSS) and ISO8601 (Atom)."""
    s = (s or "").strip()
    if not s:
        return None
    try:
        d = email.utils.parsedate_to_datetime(s)
        if d:
            return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        pass
    try:
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def ascii_punct(s):
    """House style (see the prompt): straight quotes, no smart punctuation, no en/em dashes,
    and none of the invisible/exotic spaces that mark text as machine-generated. Enforced here
    because the model does not always obey; accented letters in names are kept."""
    if not s:
        return s
    for ch in "‘’‚‛′":  # single smart quotes, prime
        s = s.replace(ch, "'")
    for ch in "“”„‟″":  # double smart quotes, double prime
        s = s.replace(ch, '"')
    s = s.replace("…", "...")                # ellipsis
    s = re.sub(r"\s*[—―]\s*", " - ", s)  # em dash / bar -> spaced hyphen
    s = s.replace("–", "-")                    # en dash -> hyphen
    for ch in "​‌‍⁠﻿­":  # zero-width space/joiners, BOM, soft hyphen -> drop
        s = s.replace(ch, "")
    for ch in "               　":
        s = s.replace(ch, " ")                      # every exotic/ideographic space -> normal space
    return s


# Opener clichés that read as machine-written. These end with "that" and the clause follows directly.
_AI_THAT = [
    r"it(?:'s| is) (?:worth|important) (?:to note|noting) that",
    r"it should be noted that",
]
# These are followed by a comma; removing the comma-led opener is grammatically safe.
_AI_COMMA = [
    r"in today's (?:fast[- ]paced|ever[- ]changing|digital|modern|rapidly evolving) world",
    r"in (?:the )?(?:ever[- ]evolving|ever[- ]changing|fast[- ]paced|rapidly changing) (?:world|landscape)(?: of [^,.<]{1,40})?",
    r"needless to say", r"at the end of the day", r"when all is said and done",
    r"in (?:conclusion|summary|short)", r"to (?:sum up|summari[sz]e)", r"all in all",
    r"(?:that|with that) being said", r"rest assured", r"without a doubt", r"make no mistake",
    r"look no further", r"moreover", r"furthermore", r"additionally", r"notably",
    r"importantly", r"essentially", r"ultimately", r"indeed",
]
_AI_LEAD = re.compile(
    r"(?i)(^|[.!?:]\s+|>\s*)"
    r"(?:(?:" + "|".join(_AI_THAT) + r")\s+"
    r"|(?:" + "|".join(_AI_COMMA) + r")\s*,\s+)"
    r"([A-Za-z][\w'-]*)")
# Brands that keep their own casing even when they start a sentence.
_KEEP_CASE = {"iPhone", "iPad", "iPod", "iMac", "iOS", "iPadOS", "watchOS", "tvOS", "macOS",
              "iCloud", "iTunes", "iMessage", "eBay", "AirPods", "AirTag"}


def _fix_lead(m):
    word = m.group(2)
    if word in _KEEP_CASE or re.match(r"[a-z][A-Z]", word):  # leave iPhone/iOS/eBay as written
        return m.group(1) + word
    return m.group(1) + word[0].upper() + word[1:]


def scrub_ai(s):
    """Delete opener clichés and filler transitions that read as machine-written, re-capitalising
    the word that then starts the sentence (brand casing like iPhone/iOS is kept)."""
    if not s:
        return s
    prev = None
    while prev != s:  # peel stacked openers, e.g. "Furthermore, at the end of the day, X"
        prev = s
        s = _AI_LEAD.sub(_fix_lead, s)
    return s


# Small, common words that do not help tell two headlines apart.
STOP = {"the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "with", "at", "by", "is",
        "are", "be", "as", "its", "it", "this", "that", "new", "now", "how", "why", "what",
        "from", "your", "you", "will", "can", "has", "have", "no", "not", "but", "out", "up"}


def title_tokens(title):
    """The significant words of a headline, for spotting two stories that are really the same."""
    return {w for w in re.findall(r"[a-z0-9]+", (title or "").lower()) if len(w) >= 3 and w not in STOP}


def similar(a, b):
    """Jaccard overlap of two token sets, 0..1."""
    return len(a & b) / len(a | b) if a and b else 0.0


def clip_words(s, n):
    """Trim to at most n characters, at a word boundary when possible."""
    s = (s or "").strip()
    if len(s) <= n:
        return s
    s = s[:n]
    return s[: s.rindex(" ")].rstrip() if " " in s else s


# Directories whose bytes actually ship to the published site. `.git` (history bloat) is NOT
# published and is deliberately excluded; measuring the whole repo would read as hundreds of MB
# of git objects that never reach GitHub Pages.
SHIP_DIRS = ("content", "static")


def shipping_size_mb():
    """Approximate size (MiB) of what gets published, as a fail-closed guard against silently
    overrunning GitHub Pages' ~1 GB limit. Source-side proxy: the built site is usually a bit
    larger, so the configured limit carries a safety margin. Never raises -- on any error it
    returns 0.0 so a stat glitch can never pause posting by accident."""
    total = 0
    try:
        for d in SHIP_DIRS:
            for root, _dirs, files in os.walk(os.path.join(ROOT, d)):
                for fn in files:
                    try:
                        total += os.path.getsize(os.path.join(root, fn))
                    except OSError:
                        pass
    except OSError:
        return 0.0
    return total / (1024 * 1024)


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
                      "published": parse_date(it.findtext("pubDate") or it.findtext("dc:date", namespaces=ns)),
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
                      "published": parse_date(e.findtext("a:published", namespaces=ns) or e.findtext("a:updated", namespaces=ns)),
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
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
        # Models sometimes emit a lone backslash (\', \(, 50\%, \$9) that is a legal escape
        # in JS/Python but not in JSON, so json.loads rejects the whole answer. Drop any
        # backslash that is not part of a valid JSON escape; the intended character (the one
        # after it) is kept, so the text stays clean. Valid escapes (\n \" \/ \uXXXX ...) and
        # already-doubled backslashes are matched whole and left untouched.
        raw = re.sub(r'\\(["\\/bfnrtu]|u[0-9a-fA-F]{4})|\\(.)',
                     lambda m: "\\" + m.group(1) if m.group(1) else m.group(2), raw, flags=re.S)
        data = json.loads(raw, strict=False)  # strict=False: tolerate raw newlines/tabs in strings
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


def hugo_param(key, default):
    """A top-level or [params] string value from hugo.toml (first match), else default."""
    try:
        with open(os.path.join(ROOT, "hugo.toml"), encoding="utf-8") as f:
            m = re.search(r'(?m)^\s*%s\s*=\s*"([^"]+)"' % re.escape(key), f.read())
        return m.group(1) if m else default
    except OSError:
        return default


# Artwork staged for the media repo (DynaSage/media, main branch). The automation workflow
# pushes this folder there before committing the posts; the site build then publishes it on
# the media site next to the search index. Never committed to this repo (.gitignore).
MEDIA_OUT = os.path.join(ROOT, ".media-out")


def page_image(link):
    """The article page's own share image (og:image / twitter:image), or ""."""
    if not link:
        return ""
    try:
        page = http(link, timeout=20)[:800000].decode("utf-8", "replace")
    except Exception:
        return ""
    for tag in re.findall(r"(?is)<meta\b[^>]*>", page):
        if re.search(r"""(?i)\b(?:property|name)\s*=\s*["'](?:og:image(?::secure_url)?|twitter:image(?::src)?)["']""", tag):
            m = re.search(r"""(?i)\bcontent\s*=\s*["']([^"']+)["']""", tag)
            if m:
                return norm_img(html.unescape(m.group(1)), link)
    return ""


# Backup stock-photo searches by label, used only if the AI cannot pick one. Generic on
# purpose: headline words mislead a stock search ("Galaxy S27" finds photos of space).
LABEL_QUERY = {
    "android": "smartphone", "samsung": "smartphone", "google": "smartphone", "iphone": "smartphone",
    "apple": "laptop desk", "mac": "laptop desk", "ipad": "tablet", "apple watch": "smartwatch",
    "wearables": "smartwatch", "audio": "headphones", "gaming": "video game controller",
    "entertainment": "cinema", "diy hacks": "electronics workbench", "electronics": "circuit board",
    "3d printing": "3d printer", "raspberry pi": "circuit board", "retro computing": "vintage computer",
    "robotics": "robot", "artificial intelligence": "computer code", "security": "computer code",
    "space": "rocket launch", "science": "laboratory", "automotive": "electric car",
    "smart home": "smart home", "social media": "phone social media", "apps": "smartphone apps",
    "windows": "laptop", "microsoft": "laptop", "linux": "computer code", "business": "office",
}


def image_query(cfg, state, item, title, label):
    """1-3 plain words to search a stock photo that fits the article. Asked of the AI in a tiny
    extra call (only made when no photo was found); a generic search for the label if that fails."""
    if state is not None:
        prompt = ("Give a stock photo search query, 1 to 3 common English words, for a picture that fits this "
                  "news article. Describe a generic object or scene a stock photo site would have (for example: "
                  "smartphone, gaming controller, circuit board, server room, electric car). No brand, product, "
                  "company or person names. Answer with JSON only: {\"query\": \"...\"}\n\nTITLE: %s\nTEXT: %s"
                  % (title, item.get("text", "")[:1500]))

        def accept(text):
            raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
            q = re.sub(r"[^A-Za-z0-9 \-]", " ", str(json.loads(raw, strict=False)["query"]))
            q = re.sub(r"\s+", " ", q).strip()
            if not q or len(q) > 60:
                raise ValueError("bad query")
            return q
        try:
            return providers.run(http, cfg, state, prompt, accept, day=datetime.now(IST).date().isoformat())[0]
        except Exception:
            pass
    return LABEL_QUERY.get((label or "").casefold(), "technology")


def stock_photos(query):
    """Candidate free-to-use stock photos for the query, best first: [(image_url, credit)].

    Openverse public-domain images first (CC0 / public domain mark only; no key needed; linked
    straight from their host, so nothing is stored), then Pixabay when the PIXABAY_API_KEY secret
    is set (Pixabay Content License: free use, no attribution required; its API asks that images
    be downloaded rather than hotlinked, so a Pixabay photo is stored unchanged).
    Tries the whole query, then its last word. Several candidates, so one failed download does
    not lose the stock photo."""
    key = os.environ.get("PIXABAY_API_KEY", "").strip()
    words = query.split()
    for q in [query] + ([words[-1]] if len(words) > 1 else []):
        qs, found = urllib.parse.quote(q), []
        try:
            res = json.loads(http("https://api.openverse.org/v1/images/?q=%s&license=cc0,pdm&size=large"
                                  "&aspect_ratio=wide&page_size=8" % qs, timeout=20))
            photos = [r for r in res.get("results", []) if (r.get("width") or 0) >= 1200 and r.get("url")][:3]
            random.shuffle(photos)
            found += [(r["url"], "Public domain (%s) via Openverse, %s" % (
                (r.get("license") or "").upper(), r.get("foreign_landing_url") or r["url"])) for r in photos]
        except Exception:
            pass
        if key:
            try:
                res = json.loads(http("https://pixabay.com/api/?key=%s&q=%s&image_type=photo&orientation=horizontal"
                                      "&safesearch=true&min_width=1200&per_page=10" % (urllib.parse.quote(key), qs),
                                      timeout=20))
                hits = [h for h in res.get("hits", []) if h.get("largeImageURL")][:4]
                random.shuffle(hits)
                found += [(h["largeImageURL"], "Image: %s on Pixabay, %s" % (h.get("user", ""), h.get("pageURL", "")))
                          for h in hits]
            except Exception:
                pass
        if found:
            return found
    return []


# Image addresses that point at stock-agency previews, which carry the agency's watermark or a
# photographer credit. Those photos are never used: the post falls back to a free stock photo.
WATERMARKED = re.compile(
    r"(?i)(gettyimages\.|istockphoto\.|shutterstock\.|alamy\.|dreamstime\.|depositphotos\.|123rf\.|"
    r"bigstockphoto\.|ftcdn\.net|stock\.adobe\.|canstockphoto\.|agefotostock\.|"
    r"[/_.-]watermark(ed)?[/_.-]|[/_-]comp[/_.-])")


def watermarked(url):
    return bool(url and WATERMARKED.search(url))


def find_photo(cfg, state, item, title, label):
    """(photo_bytes, photo_url, credit, hotlink) for the post, trying in order: the feed's image,
    the article page's share image (both skipped when watermarked, see WATERMARKED), then a free
    stock photo that fits the article. hotlink is False only for Pixabay, whose API asks that
    images be downloaded rather than hotlinked. (None, "", "", False) if nothing usable turns up."""
    import brandart

    def get(url):
        if not url or watermarked(url):
            return None
        try:
            b = http(url, timeout=30)
            return b if brandart.usable(b) else None
        except Exception:
            return None

    for url in (item.get("image"), "page"):
        if url == "page":
            url = page_image(item.get("link"))
            if url == item.get("image"):
                continue
        b = get(url)
        if b:
            return b, url, "", True
    for url, credit in stock_photos(image_query(cfg, state, item, title, label))[:5]:
        b = get(url)
        if b:
            return b, url, credit, "pixabay.com" not in url
    return None, "", "", False


def make_artwork(cfg, state, item, title, label, stem, d):
    """Images for a post. Returns (image_url, social_url, photo_url, credit).

    The lead image is the source photo itself, unchanged and linked straight from where it lives
    (the feed's or article's own image, or an Openverse public-domain photo), so nothing is stored
    for it. Only a Pixabay photo is downloaded and stored, byte for byte, as Pixabay asks.
    The 3:4 social image for the mirror (automation/brandart.py) is stored; prune_media.py deletes
    it after 30 days. Stored in the media repo when the workflow can push there (MEDIA_UPLOAD
    set), otherwise in static/images/auto/ on this site."""
    import brandart  # needs Pillow; imported here so a missing Pillow only disables artwork
    photo, photo_url, credit, hotlink = find_photo(cfg, state, item, title, label)
    if not photo:
        raise ValueError("no usable photo found")
    por = brandart.jpeg(brandart.portrait(brandart._open(photo), title, label))
    sub = "%04d/%02d" % (d.year, d.month)
    if os.environ.get("MEDIA_UPLOAD"):
        folder = os.path.join(MEDIA_OUT, "uploads", "auto", sub)
        base = hugo_param("mediaBase", "https://dynasage.github.io/media/").rstrip("/") + "/uploads/auto/"
    else:
        folder = os.path.join(ROOT, "static", "images", "auto", sub)
        base = hugo_param("baseURL", "https://blog.dynasage.com/").rstrip("/") + "/images/auto/"
    os.makedirs(folder, exist_ok=True)
    files = [(stem + "-social.jpg", por)]
    if not hotlink:
        files.append((stem + ".jpg", photo))
    for name, blob in files:
        with open(os.path.join(folder, name), "wb") as f:
            f.write(blob)
    url = base + sub + "/" + stem
    return (photo_url if hotlink else url + ".jpg"), url + "-social.jpg", photo_url, credit


class ArtworkError(Exception):
    pass


def write_post(cfg, item, feed, data, now, state=None):
    """Write the post. Returns (path, warning or None)."""
    publish = cfg.get("mode") == "publish"
    d = now.astimezone(IST)
    title = clip_words(scrub_ai(ascii_punct(data["title"])), 90)
    slug = blog_slug(title)
    rel = "content/posts/%04d/%02d/%s.html" % (d.year, d.month, slug)
    n = 1
    while os.path.exists(os.path.join(ROOT, rel)):
        n += 1
        rel = "content/posts/%04d/%02d/%s_%d.html" % (d.year, d.month, slug, n)
    url = "/" + rel.split("content/posts/", 1)[1]
    src = html.escape(item["link"], quote=True)
    labels = pick_labels(cfg, feed, data.get("labels"))
    # Lead image: the source photo as it is, linked from where it lives (see make_artwork), plus
    # a stored 3:4 portrait for the social mirror. Without a usable photo the post is not written:
    # the item stays in the queue and is tried again next run.
    warn = None
    try:
        label = (list(feed.get("labels") or []) + labels + [""])[0]
        image, social_image, photo_url, credit = make_artwork(
            cfg, state, item, title, label, os.path.basename(rel)[:-5], d)
    except Exception as e:
        raise ArtworkError("artwork: %s (will retry next run)" % e)
    img = ""
    if image:
        img = ("<img src=\"%s\" alt=\"%s\" class=\"wp-post-image\" "
               "style=\"display:block; width:100%%; height:auto; margin:0 0 16px;\" "
               "loading=\"lazy\" referrerpolicy=\"no-referrer\" />\n"
               % (html.escape(image, quote=True), html.escape(title, quote=True)))
    # Source credit, same visible format the blog always used, plus rel=nofollow.
    body = img + sanitize(scrub_ai(ascii_punct(data["html"]))) + (
        "\n<div class='source-credit'><br>\nfrom <a href=\"%s\" rel=\"nofollow noopener\" target=\"_blank\">%s</a>"
        "<br>\n-via <a href=\"https://blog.dynasage.com\">DynaSage</a></div>\n" % (src, html.escape(feed["name"])))
    text = strip_tags(body)
    # Social caption for the Facebook/Threads/X mirror, generated in the same AI call. Exposed in
    # the RSS feed so Make reads it directly (its Gemini module is gone). Plain text, capped at 240
    # so an X post stays within 280 once Buffer appends the shortened link; fall back to the title
    # if the model omitted it so the field is never empty.
    caption = scrub_ai(ascii_punct(strip_tags(data.get("social_caption") or ""))).strip()
    if len(caption) > 240:
        caption = caption[:237].rstrip() + "..."
    if not caption:
        caption = title
    iso = d.replace(microsecond=0).isoformat()
    # Unique Blogger-format post id. The RSS feed builds each item's <guid> as
    # "...blog-<id>.{{ .Params.blogger_id }}"; without this every automation post
    # shared the identical guid "...<id>." (empty suffix), so RSS readers and Make's
    # "Watch" trigger (which dedups on guid) saw them all as one item. A 19-digit
    # numeric id matches real Blogger ids, keeps guids unique, and gives a uniformly
    # random last digit that the Make-side throttle filter keys on.
    blogger_id = "post-%d" % random.randint(10 ** 18, 10 ** 19 - 1)
    fm = [
        "---",
        "title: " + json.dumps(title, ensure_ascii=False),
        "date: " + iso,
        "lastmod: " + iso,
        "url: " + json.dumps(url),
        "blogger_id: " + json.dumps(blogger_id),
        "labels: " + json.dumps(labels, ensure_ascii=False),
        "author: " + json.dumps(cfg.get("author", "Utsanjan Maity")),
        "image: " + json.dumps(image, ensure_ascii=False),
        "social_image: " + json.dumps(social_image, ensure_ascii=False),
        # where the lead photo came from (feed, article page or stock) and, for a stock photo,
        # its credit; kept for the record, not shown on the page
        "source_image: " + json.dumps(photo_url, ensure_ascii=False),
    ] + (["image_credit: " + json.dumps(credit, ensure_ascii=False)] if credit else []) + [
        "snippet: " + json.dumps(text if len(text) <= 90 else text[:87].rstrip() + "…", ensure_ascii=False),
        "summary_text: " + json.dumps(text[:140] + ("..." if len(text) > 140 else ""), ensure_ascii=False),
        "description: " + json.dumps(scrub_ai(ascii_punct(data.get("meta_description") or ""))[:160], ensure_ascii=False),
        "social_caption: " + json.dumps(caption, ensure_ascii=False),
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
    return rel, warn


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
    # Two fail-closed storage guards, so automation can never silently overrun GitHub Pages'
    # ~1 GB limit. The real limit is on the *deployed* site, so the deployed size -- written to
    # automation/deployed.json by the deploy workflow (pages.yml) after each build -- is the
    # primary guard. The source size (content+static) is a cheaper fallback for when that file
    # is absent or stale; its threshold is much lower because a post renders far larger than its
    # markdown (theme chrome). Neither guard alters a post -- they only withhold new ones, and
    # the existing site keeps serving. A halt is surfaced in admin via the runs.json result.
    deploy_limit = float(cfg.get("deploy_limit_mb", 0) or 0)
    deployed_mb = load("deployed.json", {}).get("mb")
    size_limit = float(cfg.get("size_limit_mb", 0) or 0)
    size_mb = shipping_size_mb()
    over_deploy = bool(deploy_limit) and isinstance(deployed_mb, (int, float)) and deployed_mb >= deploy_limit
    over_source = bool(size_limit) and size_mb >= size_limit
    run["size_mb"] = round(size_mb, 1)
    if isinstance(deployed_mb, (int, float)):
        run["deployed_mb"] = round(float(deployed_mb), 1)
    if not cfg.get("enabled") and not force:
        run["result"] = "disabled"
        print("Automation is disabled in automation/config.json")
    elif (over_deploy or over_source) and not force:
        run["result"] = "halted"
        why = ("deployed site is %.0f MB, at or over the %.0f MB limit" % (deployed_mb, deploy_limit)
               if over_deploy else
               "content+static is %.0f MB, at or over the %.0f MB limit" % (size_mb, size_limit))
        run["errors"].append("halted: " + why)
        print("Size limit reached (%s): skipping this run" % why)
    else:
        today = now.astimezone(IST).date().isoformat()
        done_today = sum(1 for v in state["processed"].values() if v.get("day") == today and v.get("file"))
        budget = min(int(cfg.get("daily_cap", 5)) - done_today, int(cfg.get("max_per_run", 2)))
        cutoff = now - timedelta(days=int(cfg.get("max_age_days", 7)))
        dup_thresh = float(cfg.get("dup_similarity", 0.5))
        recent_cut = (now.astimezone(IST).date() - timedelta(days=int(cfg.get("dup_window_days", 3)))).isoformat()
        seen_titles = [title_tokens(v["title"]) for v in state["processed"].values()
                       if v.get("file") and v.get("title") and v.get("day", "") >= recent_cut]
        # Adverts, sponsored posts and shopping deals: matched (case-insensitive) against the
        # item's title and its feed categories. Edit the list in config.json -> skip_patterns.
        skip_res = []
        for p in cfg.get("skip_patterns", []):
            try:
                skip_res.append(re.compile(p, re.I))
            except re.error as e:
                run["errors"].append("bad skip pattern %r: %s" % (p, e))
        # Fetch every enabled feed, then round-robin across them (1st item of each feed, then
        # 2nd of each, and so on) so no single feed -- e.g. the first in the list -- fills every
        # slot before the others get a turn. Items keep their newest-first order within a feed.
        feeds_items = []
        if budget > 0:
            for feed in cfg.get("feeds", []):
                if not feed.get("enabled"):
                    continue
                try:
                    feeds_items.append((feed, parse_feed(http(feed["url"], timeout=30))))
                except Exception as e:
                    run["errors"].append("%s: feed error: %s" % (feed["name"], e))
        queue = []
        for i in range(max((len(items) for _, items in feeds_items), default=0)):
            for feed, items in feeds_items:
                if i < len(items):
                    queue.append((feed, items[i]))
        for feed, item in queue:
            if budget <= 0:
                break
            key = item["link"] or item["id"]
            if not key or key in state["processed"]:
                continue
            if item.get("published") and item["published"] < cutoff:
                continue  # too old to post as news; it may still be fresh via another feed
            promo = next((r.pattern for r in skip_res
                          if r.search(item["title"]) or any(r.search(c) for c in item.get("categories", []))), None)
            if promo:
                state["processed"][key] = {"day": today, "skipped": "promo: " + promo}
                continue
            if len(item["text"]) < int(cfg.get("min_source_chars", 400)):
                state["processed"][key] = {"day": today, "skipped": "too short"}
                continue
            tokens = title_tokens(item["title"])
            if any(similar(tokens, t) >= dup_thresh for t in seen_titles):
                state["processed"][key] = {"day": today, "skipped": "duplicate"}
                continue
            try:
                data, pid, model = rewrite(cfg, item, feed, state)
                rel, warn = write_post(cfg, item, feed, data, now, state)
                if warn:
                    run["errors"].append("%s: %s" % (item["title"][:60], warn))
                state["processed"][key] = {"day": today, "file": rel, "ai": pid, "title": item["title"]}
                seen_titles.append(tokens)
                run.setdefault("ai", {})[pid] = run.get("ai", {}).get(pid, 0) + 1
                run["files"].append(rel)
                run["created"] += 1
                budget -= 1
            except ArtworkError as e:  # not marked processed: tried again next run
                run["errors"].append("%s: %s" % (item["title"][:60], e))
            except providers.NoProvider as e:  # the article stays in the queue for the next run
                run["errors"].append("no AI provider available, stopping: %s" % e)
                break
            except Exception as e:
                run["errors"].append("%s: %s" % (item["title"][:60], e))
                state["processed"][key] = {"day": today, "error": str(e)[:200]}
        if run["errors"] and not run["created"]:
            # Keys all resting/over-share is a transient stall, not a failure: do not red the workflow.
            run["result"] = "stalled" if any("no AI provider" in e for e in run["errors"]) else "failed"
        elif run["errors"]:
            run["result"] = "partial"
    # keep the dedupe list bounded (last 5,000 items)
    if len(state["processed"]) > 5000:
        state["processed"] = dict(list(state["processed"].items())[-5000:])
    run["finished"] = datetime.now(timezone.utc).isoformat()
    save("state.json", state)
    save("runs.json", ([run] + runs)[:200])
    print(json.dumps(run, indent=1))
    if run["result"] == "failed":
        sys.exit(1)


if __name__ == "__main__":
    main()
