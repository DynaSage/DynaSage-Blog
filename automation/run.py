#!/usr/bin/env python3
"""RSS -> AI rewrite -> Hugo post. Replaces the Make.com scenario.

Runs in GitHub Actions (.github/workflows/automation.yml) every 15 minutes, but posts only at the
posting times in config.json (post_times, IST). At the look_times it does steps 1 to 3 and posts
nothing: stories that would leave their feed before the next posting time are found and remembered.
Standard library (+ Pillow for the artwork).
  1. Read automation/config.json (editable from the admin panel)
  2. Fetch enabled feeds, skip items already in automation/state.json (dedupe by link/guid).
     A feed that cannot be read is only noted (skipped_feeds); the run fails if none can be.
     Open-source apps come straight from GitHub, each one checked first (finds.py)
  3. Pillar mode (config "pillars"): the AI sorts the new stories into the pillars (open-source apps,
     free AI tools, phone tips, security alerts); the pillar furthest behind its share gets the slot.
     A good story that gets no slot is remembered for max_age_days, also after it left its feed.
     Open-source projects are checked on GitHub (stars, license, activity) before writing.
  4. Rewrite with the AI providers that are on, sharing the work between them (providers.py)
  5. Write content/posts/YYYY/MM/<slug>.html with a "Written by DynaSage" line and a visible, nofollow source credit
     (draft in "review" mode, published in "publish" mode), honouring the daily cap. The lead
     image is linked from the source (never stored); a post without a good on-topic image is skipped.
  6. Append a run record to automation/runs.json; exit non-zero on total failure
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
import zlib
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import blogger  # noqa: E402
import drawings  # noqa: E402
import finds  # noqa: E402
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
    for ch in "\u200b\u200c\u2060\ufeff\u00ad":  # zero-width space/non-joiner, BOM, soft hyphen -> drop
        s = s.replace(ch, "")
    # zero-width joiner: dropped, except inside an emoji sequence, where it holds 🕵️‍♂️ or 👨‍💻 together
    s = re.sub("(?<![\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F])\u200d|\u200d(?![\U0001F000-\U0001FAFF\u2600-\u27BF])", "", s)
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
                      "text": strip_tags(body), "html": body, "image": find_image(it, body, link),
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
                      "html": body, "image": find_image(e, body, link),
                      "published": parse_date(e.findtext("a:published", namespaces=ns) or e.findtext("a:updated", namespaces=ns)),
                      "author": strip_tags(e.findtext("a:author/a:name", namespaces=ns) or ""), "categories": []})
    return items


# ----------------------------------------------------------------------------- schedule
def due_slot(cfg, now, state, name="post_times"):
    """The posting time (IST "HH:MM" from config post_times) that is due now and not done yet
    today, or None. A slot stays due for 150 minutes, so a late or failed check still posts;
    after that it is let go (no burst of catch-up posts in the evening). Without post_times the
    old behaviour stays: a run every 3 hours. The same for look_times, the times to look for
    stories without posting (none = off; only with pillars, the old news mode remembers nothing)."""
    times = [t for t in cfg.get(name) or [] if re.fullmatch(r"\d{1,2}:\d{2}", str(t))]
    if name == "look_times" and not pillars(cfg):
        return None
    nowi = now.astimezone(IST)
    if not times:
        return "legacy" if name == "post_times" and nowi.hour % 3 == 0 and nowi.minute < 15 else None
    done = state.get("slots", {}).get(nowi.date().isoformat(), [])
    for t in sorted(times, key=lambda x: [int(n) for n in x.split(":")], reverse=True):
        h, m = (int(n) for n in t.split(":"))
        slot = nowi.replace(hour=h, minute=m, second=0, microsecond=0)
        if slot <= nowi and nowi - slot <= timedelta(minutes=150):
            return None if t in done else t
    return None


def mark_slot(state, now, slot):
    nowi = now.astimezone(IST)
    slots = state.setdefault("slots", {})
    slots.setdefault(nowi.date().isoformat(), []).append(slot)
    keep = (nowi.date() - timedelta(days=3)).isoformat()
    for day in [d for d in slots if d < keep]:
        del slots[day]


# ----------------------------------------------------------------------------- pillars
MAX_TRIES = 4  # rewrite calls per posting time at most (the AI may skip stories it finds unfit)
MAX_PICTURES = 8  # stories whose pictures are checked per posting time at most
LOOK_BATCHES = 4  # AI calls (of screen_max stories each) to sort what a look finds, at most
PILLAR_NAMES = {"apps": "Open-source apps", "ai": "Free AI tools", "tools": "Phone tips and other free tools",
                "alerts": "Security alerts"}
APP_PILLARS = ("apps", "ai", "tools")   # posts that send readers to an app or tool


def pillars(cfg):
    """{id: settings} of the pillars switched on (share > 0), or {} for the old news mode."""
    return {p: v for p, v in (cfg.get("pillars") or {}).items() if float(v.get("share", 0) or 0) > 0}


def feed_pillars(cfg, feed):
    """The pillars a feed's stories may go to (no list = all of them)."""
    on = pillars(cfg)
    return [p for p in (feed.get("pillars") or list(on)) if p in on]


def pillar_order(cfg, state, today):
    """Pillars to try for this slot, most behind its share first (over the last 20 posts). A pillar
    that already has its max_per_day today is left out, or with "fill" tried last: better one app more
    than an empty slot, but never a second alert."""
    on = pillars(cfg)
    made = [v for v in state["processed"].values() if v.get("file") and v.get("pillar")]
    hist = [v["pillar"] for v in made][-20:]
    total = sum(float(v["share"]) for v in on.values())
    out, last = [], []
    for p, v in on.items():
        cap = v.get("max_per_day")
        if cap is not None and sum(1 for x in made if x["pillar"] == p and x.get("day") == today) >= int(cap):
            last += [p] * bool(v.get("fill"))
            continue
        out.append((float(v["share"]) / total * (len(hist) + 1) - hist.count(p), p))
    return [p for _, p in sorted(out, reverse=True)] + last


def screen(cfg, state, cands, recent):
    """One AI call that reads the candidate stories and says which pillar each fits, with a 1-10
    score for how likely people are to save or share a post about it, the exact thing the story is
    about (the picture search looks for that) and, for an app, what kind of app it is.
    cands: [(key, feed, item, allowed_pillars)]. Returns {key: (pillar or None, score, why, subject, kind)}."""
    lines = []
    for i, (key, feed, item, allowed) in enumerate(cands):
        lines.append("%d. [%s] (%s) %s :: %s" % (i, "/".join(allowed), feed["name"], item["title"],
                                                  item.get("_brief") or re.sub(r"\s+", " ", item["text"])[:280]))
    prompt = "%s\n\nPILLARS:\n%s\n\nALREADY POSTED (never pick the same tool or story again):\n%s\n\nCANDIDATES (id. [allowed pillars] (source) title :: summary):\n%s" % (
        cfg.get("screen_prompt", ""),
        "\n".join("- %s: %s" % (p, v.get("brief", PILLAR_NAMES.get(p, p))) for p, v in pillars(cfg).items()),
        "\n".join("- " + t for t in recent[-40:]) or "- (nothing yet)",
        "\n".join(lines))

    def accept(text):
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
        data = json.loads(raw, strict=False)
        picks = data.get("picks") if isinstance(data, dict) else data
        if not isinstance(picks, list):
            raise ValueError("no picks list")
        return picks

    picks = providers.run(http, cfg, state, prompt, accept, day=datetime.now(IST).date().isoformat())[0]
    out = {key: (None, 0, "off-topic", "", "") for key, *_ in cands}
    for p in picks:
        try:
            i, pil, score = int(p.get("id")), str(p.get("pillar") or ""), int(p.get("score") or 0)
        except (TypeError, ValueError, AttributeError):
            continue
        if 0 <= i < len(cands) and pil in cands[i][3]:
            out[cands[i][0]] = (pil, score, str(p.get("why") or "")[:120], clip_words(str(p.get("subject") or ""), 60),
                                clip_words(str(p.get("kind") or "").lower(), 30))
    return out


def story_copy(feed, item, kind=""):
    """What is remembered of a good story, because some feeds let a story go within 10 hours. Never
    its text: that is read from the article when its turn comes."""
    d = item.get("published")
    out = {"feed": feed["url"], "title": item["title"], "image": item.get("image") or "",
           "published": d.isoformat() if d else "", "categories": item.get("categories", [])}
    if kind:
        out["kind"] = kind
    if item.get("_stores"):   # in an official store
        out["stores"] = item["_stores"]
    return out


def is_find(entry):
    """Is this sorted story an app from GitHub?"""
    return len(entry) > 4 and entry[4].get("feed") == finds.URL


def story_ends(entry, cfg, now):
    """Is this sorted story too old to be used? One from the news after max_age_days, an app from GitHub
    after finds.FOUND_DAYS (it is no news, and checked again before it is written about)."""
    days = finds.FOUND_DAYS if is_find(entry) else int(cfg.get("max_age_days", 7))
    return entry[2] < (now - timedelta(days=days)).date().isoformat()


def rank(entry, rested):
    """A story's place in the line: its score; an app in an official store goes a little ahead, and one of
    a kind (`rested`) that was posted in the last days waits, so the week does not become five note apps."""
    c = entry[4] if len(entry) > 4 else {}
    return entry[1] + (0.5 if c.get("stores") else 0) - (2 if c.get("kind") and c["kind"] in rested else 0)


def remembered(cfg, state, here):
    """[(feed, item)] of the good stories from earlier posting times that are no longer in their feed
    (`here`: the stories that are), newest first. Stories of a feed switched off since stay out."""
    feeds = {f["url"]: f for f in cfg.get("feeds", []) + [finds.feed(cfg, pillars(cfg))] if f and f.get("enabled")}
    out = []
    for key, v in reversed(list(state.get("screen", {}).items())):
        c = v[4] if len(v) > 4 else {}
        if key in here or not key.startswith("http") or c.get("feed") not in feeds:
            continue
        out.append((feeds[c["feed"]], {"id": key, "link": key, "title": c["title"], "text": "", "html": "",
                                       "image": c["image"], "published": parse_date(c["published"]), "author": "",
                                       "categories": c["categories"], "_kept": v[2]}))
    return out


# ----------------------------------------------------------------------------- GitHub
def gh_api(path):
    head = {"Accept": "application/vnd.github+json"}
    if os.environ.get("GITHUB_TOKEN"):
        head["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    return json.loads(http("https://api.github.com" + path, headers=head, timeout=20))


def gh_readme(repo):
    """A project's README as HTML: from the API, which knows us, or without a token (a try-out on a Mac)
    from the project's page. An error if it cannot be read, "" if there is none."""
    if not os.environ.get("GITHUB_TOKEN"):
        page = fetch_page("https://github.com/" + repo)
        if not page:
            raise OSError("its page did not open")
        m = re.search(r"(?is)<article\b.*</article>", page)
        return m.group(0) if m else ""
    try:
        return http("https://api.github.com/repos/%s/readme" % repo, timeout=25, headers={
            "Accept": "application/vnd.github.html+json", "Authorization": "Bearer " + os.environ["GITHUB_TOKEN"]}).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return ""
        raise


def posted_projects(state):
    """GitHub projects that already had a post ("owner/name", lower case): the ones on record, and those
    linked in the automation's posts of the last 12 months."""
    out = {r.lower() for r in state.get("posted_repos", [])}
    d = datetime.now(IST).date().replace(day=1)
    for _ in range(12):
        folder = os.path.join(ROOT, "content", "posts", d.strftime("%Y"), d.strftime("%m"))
        for name in os.listdir(folder) if os.path.isdir(folder) else ():
            if name.endswith(".html"):
                with open(os.path.join(folder, name), encoding="utf-8", errors="replace") as f:
                    post = f.read()
                if "\nautomation: true" in post:
                    out |= {("%s/%s" % r).lower().removesuffix(".git") for r in REPO_RE.findall(post)}
        d = (d - timedelta(days=1)).replace(day=1)
    return out


def main_repo(repos, item):
    """The repository the article is about: one whose name is in the title, else the most-linked."""
    words = set(re.findall(r"[a-z0-9]+", item["title"].lower()))
    for r in repos:
        name = r.split("/")[1].lower()
        if name in words or re.sub(r"[^a-z0-9]", "", name) in words:
            return r
    return repos[0] if repos else None


def name_app(cfg, state, item):
    """The app or tool a story is about, for the picture search and the official links. The story picker
    sees only the headline and a short summary, which often hide the name or give only the rival's ("this
    app is a Google Maps frontend" is about Vela Maps), so the whole article is always read. Only a name
    that is really in the article counts; else ""."""
    full = max(item["text"], article_text(fetch_page(item.get("link"))), key=len)   # a feed may cut it short
    text = re.sub(r"\s+", " ", item["title"] + ". " + full)
    prompt = ("Which ONE app, tool, website or feature does this article tell readers to use? Give its exact name as the "
              "article writes it (for example \"KeePassDX\"), not a description, and "
              "not the company unless that is the product's name. Never the better-known product it replaces, copies, "
              "works with or gets its data from: an article headlined \"This app is a YouTube frontend\" is about the "
              "frontend, so read on for its name. "
              "If it is a list of several, or no name is given, "
              "answer with an empty name.\nAnswer with JSON only: {\"name\": \"KeePassDX\"}\n\nARTICLE:\n" + text[:12000])

    def accept(answer):
        data = json.loads(re.sub(r"^```(?:json)?\s*|\s*```$", "", answer.strip()), strict=False)
        if not isinstance(data, dict) or not isinstance(data.get("name"), str):
            raise ValueError("no name")
        return data["name"].strip()
    name = providers.run(http, cfg, state, prompt, accept, day=datetime.now(IST).date().isoformat())[0]
    return name if 2 <= len(name) <= 60 and name.lower() in text.lower() else ""


def repo_of_app(item):
    """The GitHub project named exactly like the app ("PaperKnife+" is PaperKnifePlus), for an article
    that calls it open source without linking it. A little-known namesake is not trusted."""
    flat = lambda t: re.sub(r"[^a-z0-9]", "", t.lower().replace("+", "plus"))
    name = item.get("_subject") or ""
    if len(flat(name)) < 4 or not re.search(r"(?i)open[- ]source|github|f-droid", item["text"]):
        return None
    try:
        res = gh_api("/search/repositories?q=%s+in:name&sort=stars&per_page=10"
                     % urllib.parse.quote(re.sub(r"[^\w -]", "", name.replace("+", "Plus"))))
    except Exception:
        return None
    return next((r["full_name"] for r in res.get("items", [])
                 if flat(r.get("name", "")) == flat(name) and r.get("stargazers_count", 0) >= 50), None)


def repo_by_name(item):
    """When the article doesn't link the project: its distinctive name from the headline (a
    CamelCase word like ReFra or KeePassDX) looked up on GitHub, exact repository name only."""
    for w in re.findall(r"\b[A-Za-z][a-z0-9]+[A-Z][A-Za-z0-9]*\b", item["title"]):
        if w.lower() in ("iphone", "ipad", "macos", "ios", "youtube", "chatgpt", "whatsapp", "github", "linkedin", "tiktok", "playstation"):
            continue
        try:
            res = gh_api("/search/repositories?q=%s+in:name&sort=stars&per_page=10" % urllib.parse.quote(w))
        except Exception:
            return None
        for r in res.get("items", []):
            if r.get("name", "").lower() == w.lower():
                return r["full_name"]
    return None


def check_repo(cfg, repo, stores, now):
    """(ok, facts, reason) for the pillar rules: not archived, under max_stars unless on the
    allowlist, an open-source license, a commit in the last 90 days, and a release in the last
    365 days (or, with no releases at all, a store page to install from)."""
    try:
        r = gh_api("/repos/" + repo)
    except Exception as e:
        return False, {}, "GitHub lookup failed (%s)" % str(e)[:60]
    full = r.get("full_name") or repo
    facts = {"repo": full, "url": r.get("html_url"), "stars": r.get("stargazers_count", 0),
             "license": (r.get("license") or {}).get("spdx_id"), "homepage": r.get("homepage") or ""}
    allow = {a.strip().lower() for a in cfg.get("tool_allowlist", []) if a.strip()}
    if r.get("archived"):
        return False, facts, "archived"
    if facts["stars"] > int(cfg.get("max_stars", 10000)) and full.lower() not in allow:
        return False, facts, "%d stars, over the limit (add it to the allowlist to allow it)" % facts["stars"]
    if not facts["license"]:
        return False, facts, "no license"
    pushed = parse_date(r.get("pushed_at"))
    if not pushed or now - pushed > timedelta(days=90):
        return False, facts, "no commit in 3 months"
    try:
        rel = gh_api("/repos/%s/releases/latest" % full)
        facts["release"] = (rel.get("published_at") or "")[:10]
        when = parse_date(rel.get("published_at"))
        if not when or now - when > timedelta(days=365):
            return False, facts, "no release in 12 months"
    except urllib.error.HTTPError as e:
        if e.code != 404 or not stores:
            return False, facts, "no releases and no store page"
    return True, facts, ""


# ----------------------------------------------------------------------------- captions
GENERIC_TAGS = {"tech", "technews", "news", "technology", "update", "updates", "trending", "viral", "latest"}


def tag_word(text):
    """'Smart Home' -> 'SmartHome', 'open-source' -> 'OpenSource', 'opensource' stays."""
    words = re.findall(r"[^\W_]+", text)
    if len(words) == 1:
        return words[0]
    return "".join(w[:1].upper() + w[1:] for w in words)


def fix_hashtags(line, limit=5):
    """A clean hashtag line: words after each # joined (no spaces), generic tags and repeats
    dropped, at most `limit`."""
    out = []
    for part in line.split("#")[1:]:
        t = tag_word(part.strip())
        if t and t.lower() not in GENERIC_TAGS and t.lower() not in [x.lower() for x in out]:
            out.append(t)
    return " ".join("#" + t for t in out[:limit])


def label_tags(labels, n):
    return " ".join("#" + tag_word(l) for l in labels[:n] if tag_word(l).lower() not in GENERIC_TAGS)


def social_text(raw, labels, limit=240):
    """Threads/X caption: plain text, exactly one hashtag at the end (added from the first label if
    the model left it out), at most `limit` characters, shortened in the text, never in the tag."""
    text = scrub_ai(ascii_punct(strip_tags(raw or ""))).strip()
    tags = re.findall(r"#[^\W_]+", text)
    text = re.sub(r"\s*#[^\W_]+", "", text).strip()
    tag = ("#" + tags[0][1:]) if tags and tags[0][1:].lower() not in GENERIC_TAGS else (label_tags(labels, 1) or "")
    room = limit - (len(tag) + 1 if tag else 0)
    if len(text) > room:
        text = clip_words(text, room - 3).rstrip(".,;:") + "..."
    return (text + " " + tag).strip()


def threads_text(raw, labels, app=""):
    """The Threads post: one line that says what it is, then two to four short facts under each other, and
    exactly one hashtag, a normal word of the first line ("a free #Android app"). The link is added when
    it is sent (social.py), and the name of an app that the first line leaves out (app, see riddle). "" when the model
    gave nothing of that shape: then the short caption is used."""
    lines = [scrub_ai(ascii_punct(strip_tags(ln))).strip() for ln in str(raw or "").replace("\r", "").split("\n")]
    lines = [re.sub(r"^(?:[-*\u2022\u00b7\u25aa\u25cf>]|\d[.)])\s*", "", ln) for ln in lines if ln]
    lines = [ln for ln in lines if ln and not re.search(r"https?://|(?i:link in bio|^how to get it\W*$)", ln)]
    if len(lines) < 3 or not 30 <= len(lines[0]) <= 200:
        return ""
    first, facts = unnamed(lines[0], app) if app else lines[0], [clip_words(ln, 90).rstrip(".") for ln in lines[1:5]]
    tags = [t for t in re.findall(r"#([^\W_]+)", " ".join(lines)) if t.lower() not in GENERIC_TAGS and t.lower() != re.sub(r"\W", "", app).lower()]
    first, facts = re.sub(r"#(?=\w)", "", first), [re.sub(r"\s*#\w+", "", ln).strip() for ln in facts]

    def two_words(m):       # "OpenSource" is a tag, but not a word: in a sentence it becomes two, and the tag goes to the end
        before = first[:m.start()].rstrip()
        new = not before or before[-1] in ".!?"
        return m.group(0) if before and new and not first[m.end():].strip() else ("Open" if new else "open") + " source"
    first = re.sub(r"(?i)\bopensource\b", two_words, first)
    for word in tags[:1] + [w for w in labels if " " not in w]:   # on the word itself where the line has it
        if re.search(r"\b%s\b" % re.escape(word), first):
            first = re.sub(r"\b%s\b" % re.escape(word), "#" + word, first, count=1)
            break
    else:
        first = (first + " " + ("#" + tags[0] if tags else label_tags(labels, 1))).strip()
    return first + "\n\n" + "\n".join("\u2022 " + ln for ln in facts if ln)


def instagram_text(raw, fallback, labels):
    """Instagram caption: the model's lines cleaned one by one, "Link in bio" above a clean line
    of 3-5 hashtags (taken from labels when the model gave none)."""
    lines = [scrub_ai(ascii_punct(strip_tags(ln))).strip() for ln in str(raw or "").replace("\r", "").split("\n")]
    lines = [ln for ln in lines if not re.fullmatch(r"(?i)link in (the )?bio\W*", ln)]
    tag_line = ""
    for i in range(len(lines) - 1, -1, -1):
        if lines[i]:
            if lines[i].count("#") >= 2 or lines[i].startswith("#"):
                tag_line = lines.pop(i)
            break
    body = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()[:2000] or fallback
    body = re.sub(r"\s*#[^\W_]+\s*$", "", body).strip()
    tags = fix_hashtags(tag_line) or label_tags(labels, 3)
    return body + "\n\nLink in bio \U0001F517" + ("\n\n" + tags if tags else "")


# ----------------------------------------------------------------------------- AI
SLIDES_PROMPT = """

INSTAGRAM CAROUSEL: on Instagram this post is a carousel. First comes the image with the hook, then real screens of the app, each
under one line of yours, and at the end where to get it. The screens to choose from:
%s
So the JSON gets one more key: "slides": {"lines": [{"screen": 2, "line": "Paid games go free. | Then time runs out."}], "know": "..."}
- "lines": the 2 to 4 screens that tell the story best, in the order that tells it: what people get first. Leave out a screen that
  adds nothing.
- "line": what the reader gets or can do with what this screen shows, said as you would say it to a friend. Two halves with " | "
  between them, each 2 to 5 words and at most 28 characters, together at most 45. It must fit what the screen shows, and be true by the source. No app
  name, no emoji, no hashtag, not the hook again, no two lines that start alike. Good ones: "Pick only | the stores you use.",
  "Type two letters. | Find anything.", "See the rain | before it comes."
- "know": the one thing to know before installing it: what it needs, what it costs, what it cannot do. One sentence of 30 to 80
  characters, such as "You still claim each game yourself in the store." Empty ("") if there is nothing."""


RIDDLE = """

WHICH APP IS IT? Hardly anybody who scrolls past this post knows the app yet, so its name says nothing to them. The image shows its
icon, and people should wonder which app that is. So for this post:
- The hook never names the app. It says what the reader gets or can do with it, in concrete words, as you would tell a friend. Speak
  to the reader ("your", "you"). Do not start with "This free app": a label on the image says that already. Good ones: "Your
  Windows PC can have a Dynamic Island too", "Control your phone from any browser on your PC", "Type with your voice, even with no
  internet".
- Line 1 of "threads_caption" does not name it either, for example "A free #Android app that plays every video and song on your
  phone, even in rare formats." The pipeline adds the name at the end.
- "title", "meta_description", "social_caption", "instagram_caption" and "html" do name it."""


def riddle(cfg, facts):
    """The app's name if the social image shows its icon and leaves the name out (admin -> Automation -> Lead picture), else "":
    an app that 50 million people have from Google Play needs no riddle, its name is why they stop."""
    if not facts or not facts.get("readme") or not cfg.get("app_icon", True):
        return ""
    known = finds.amount(((facts.get("shop") or {}).get("Google Play") or {}).get("downloads") or "0")
    return facts["name"] if known < 50_000_000 else ""


DOES = ("can|will|now|also|never|won't|doesn't|(?:add|ask|answer|back|block|bring|change|check|clean|connect|control|convert|copie|count|create|cut|"
        "delete|do|download|draw|edit|fill|find|fixe|free|get|give|guide|ha|help|hide|identifie|keep|let|lock|make|map|measure|mirror|"
        "monitor|move|need|open|organi[sz]e|pin|play|print|protect|put|read|recogni[sz]e|record|remind|remove|replace|run|save|scan|"
        "search|send|set|share|show|shrink|sort|speak|speed|start|stop|store|stream|summari[sz]e|switche|sync|take|tell|tidie|track|"
        "transfer|translate|turn|type|unlock|update|use|wake|warn|watche|work|write)s")


def unnamed(line, name):
    """A line without the app's name, for when the AI put it there all the same. It knows the ways such lines are built; any
    other line stays as it is."""
    first = name.split()[0]
    own = [name] + ([first] if first != name and re.search(r"[a-z][A-Z]|\d", first) else [])     # "VoxSherpa" of "VoxSherpa TTS"
    n = r"#?(?:%s)(?![\w'])" % "|".join(re.escape(x) for x in own + [re.sub(r"\s+", "", name)])
    for form, new in (
            (n + r"(?: app)? is an? (.+?) (?:that|which) (.+)", r"This \1 \2"),               # X is a free app that reads ...
            (n + r"(?: app)? is (an? .+)", r"This is \1"),
            (n + r"(?: app)? ((?:%s)\b .+)" % DOES, r"This free app \1"),                       # X reads ...
            (r"(?:with|using) " + n + r",? (.+)", r"\1"),                                       # With X, you read ...
            (r"(?:use|try|get|install|open) " + n + r" (?:to|and) (.+)", r"\1"),                # Use X to read ...
            (r"(?:meet|this is) " + n + r"[,:] (.+)", r"\1"),
            (r"(.+?),? (?:with|using|in|on|by|via|through|thanks to) (?:the )?" + n + r"(?: app)?[.!]?", r"\1")):    # Read ... with X
        m = re.fullmatch("(?i)" + form, line)
        if m:
            out = m.expand(new)
            out = re.sub(r"(?i)^this free app (.*\bfree\b)", r"This app \1", out)
            return out[0].upper() + out[1:] if len(out) >= 20 else line
    return line


def rewrite(cfg, item, feed, state, pillar=None, facts=None, links=()):
    # The story may have been picked days ago (remembered): has the same thing been posted since?
    posted = [v["title"] for v in state["processed"].values() if v.get("file") and v.get("title")][-40:] if pillar else []
    done = ("\n\nALREADY POSTED. If the source tells the same story as one of these, or is about the same small tool, "
            'answer ONLY {"skip": "already posted"}. Another tip or feature of a big app (WhatsApp, Google Photos, '
            "Windows...) is fine.\n" + "\n".join("- " + t for t in posted)) if posted else ""
    prompt = "%s%s\n\nSOURCE: %s\nSOURCE TITLE: %s\nSOURCE TEXT:\n%s" % (
        cfg["prompt"], done, feed["name"], item["title"], item["text"][:12000])
    if pillar:
        pv = pillars(cfg).get(pillar, {})
        prompt += "\n\nPILLAR: %s (%s)\n%s" % (pillar, PILLAR_NAMES.get(pillar, pillar), pv.get("instructions", ""))
        if facts and facts.get("readme"):   # checked by finds.py
            prompt += "\n\nPROJECT FACTS (checked just now):\n" + finds.tell(facts)
        elif facts:
            prompt += ("\n\nPROJECT FACTS (checked on GitHub just now): %s, %s GitHub stars, license %s%s."
                       % (facts.get("repo"), facts.get("stars"), facts.get("license"),
                          ", latest release " + facts["release"] if facts.get("release") else ""))
        if item.get("_screen") and item["_screen"][2]:
            prompt += ("\n\nTHE SOCIAL IMAGE shows a real screen of the app under the hook: %s. Write a hook that fits it; a number "
                       "on it may be used." % item["_screen"][2].rstrip("."))
        if riddle(cfg, facts):
            prompt += RIDDLE
        if item.get("_others"):
            prompt += SLIDES_PROMPT % "\n".join("%d: %s" % (n, o[2].rstrip(".")) for n, o in enumerate(item["_others"], 1))
        prompt += ("\n\nOFFICIAL LINKS (the only URLs you may link to in the html; "
                   + ("link to the first one where you say how to get or open it" if item.get("_app") else "link where it helps")
                   + "):\n" + "\n".join("- " + u for u in links)
                   if links else "\n\nOFFICIAL LINKS: none. Do not add any link.")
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
        if pillar and data.get("skip"):
            return data  # the model judged the story unfit for the pillar: the caller drops it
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
# The slides of carousels: a branch of their own in the media repo, where only the last days are
# kept (Buffer has them within minutes). Read from there by social.py.
SLIDES_OUT = os.path.join(ROOT, ".slides-out")
SLIDES_URL = "https://raw.githubusercontent.com/%s/slides/"


_PAGES = {}


def fetch_page(link):
    """The article page's HTML (first 1.5 MB), fetched once per run; "" if it cannot be read."""
    if not link:
        return ""
    if link not in _PAGES:
        try:
            _PAGES[link] = http(link, timeout=25)[:1500000].decode("utf-8", "replace")
        except Exception:
            _PAGES[link] = ""
    return _PAGES[link]


def page_image(link):
    """The article page's own share image (og:image / twitter:image), or ""."""
    page = fetch_page(link)
    for tag in re.findall(r"(?is)<meta\b[^>]*>", page):
        if re.search(r"""(?i)\b(?:property|name)\s*=\s*["'](?:og:image(?::secure_url)?|twitter:image(?::src)?)["']""", tag):
            m = re.search(r"""(?i)\bcontent\s*=\s*["']([^"']+)["']""", tag)
            if m:
                return norm_img(html.unescape(m.group(1)), link)
    return ""


def page_body(page):
    """The article part of a page: <article> if there is one, else the whole page, without
    scripts, styles, navigation, asides and comments."""
    blocks = re.findall(r"(?is)<article\b.*?</article>", page)
    body = max(blocks, key=len) if blocks and len(max(blocks, key=len)) > len(page) // 20 else page
    return re.sub(r"(?is)<(script|style|noscript|nav|aside|footer|header|form)\b.*?</\1>", " ", body)


def article_text(page):
    """Readable text of the article (paragraphs, headings, list items), for feeds that only
    carry a short summary."""
    def grab(src):
        return "\n".join(t for t in (strip_tags(m[1]) for m in re.findall(r"(?is)<(p|h2|h3|li)\b[^>]*>(.*?)</\1>", src)) if len(t) > 40)
    text = grab(page_body(page))
    return text if len(text) >= 600 else max(text, grab(re.sub(r"(?is)<(script|style|noscript)\b.*?</\1>", " ", page)), key=len)


def page_images(page, link):
    """Large images inside the article (largest srcset candidate, or a declared width), best first."""
    out = []
    for tag in re.findall(r"(?is)<img\b[^>]*>", page_body(page)):
        best, bw = "", 0
        ss = re.search(r"""(?i)\bsrcset\s*=\s*["']([^"']*)""", tag)
        for u, w in re.findall(r"([^\s,]+)\s+(\d+)w", html.unescape(ss.group(1)) if ss else ""):
            if int(w) > bw:
                best, bw = u, int(w)
        if not best:
            m = re.search(r"""(?i)\bsrc\s*=\s*["']([^"']+)["']""", tag)
            wm = re.search(r"""(?i)\bwidth\s*=\s*["']?(\d+)""", tag)
            if m and wm:
                best, bw = m.group(1), int(wm.group(1))
        if best and bw >= 1000:
            out.append((bw, norm_img(html.unescape(best), link)))
    return [u for _, u in sorted(out, key=lambda x: -x[0])][:4]


REPO_RE = re.compile(r"https?://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)")
NOT_REPO = {"sponsors", "topics", "orgs", "apps", "features", "about", "login", "marketplace", "collections",
            "settings", "site", "enterprise", "pricing", "security", "readme"}
STORE_RE = re.compile(r"""https?://(?:f-droid\.org/(?:[a-z]{2}(?:[_-][A-Za-z]+)?/)?packages/[\w.]+|play\.google\.com/store/apps/details\?id=[\w.]+|apps\.apple\.com/[^\s"'<>]+|flathub\.org/(?:en/)?apps/[\w.-]+|apps\.microsoft\.com/[^\s"'<>]+|snapcraft\.io/[\w-]+)""")


def page_links(item):
    """(GitHub repos 'owner/name', most-linked first; store links) found in the article."""
    raw = html.unescape(page_body(fetch_page(item.get("link"))) + " " + (item.get("html") or ""))
    count = {}
    for o, n in REPO_RE.findall(raw):
        n = re.sub(r"\.git$", "", n)
        if o.lower() in NOT_REPO or n.lower() in ("issues", "pulls", "releases", "wiki"):
            continue
        k = "%s/%s" % (o, n)
        count[k] = count.get(k, 0) + 1
    for o, n in re.findall(r"(?i)https?://([a-z0-9-]+)\.github\.io/([\w.-]+)", raw):   # a project's own pages
        if not re.search(r"(?i)\.(?:html?|xml|png|jpe?g|svg|css|js)$", n):
            k = next((c for c in count if c.lower() == ("%s/%s" % (o, n)).lower()), "%s/%s" % (o, n))
            count[k] = count.get(k, 0) + 1
    stores = []
    for u in STORE_RE.findall(raw):
        u = u.rstrip(").,;")
        if u not in stores:
            stores.append(u)
    return sorted(count, key=lambda k: -count[k]), stores[:6]


# Image addresses that point at stock-agency previews, which carry the agency's watermark or a
# photographer credit. Those photos are never used: the post falls back to a free stock photo.
WATERMARKED = re.compile(
    r"(?i)(gettyimages\.|istockphoto\.|shutterstock\.|alamy\.|dreamstime\.|depositphotos\.|123rf\.|"
    r"bigstockphoto\.|ftcdn\.net|stock\.adobe\.|canstockphoto\.|agefotostock\.|"
    r"[/_.-]watermark(ed)?[/_.-]|[/_-]comp[/_.-])")


def watermarked(url):
    return bool(url and WATERMARKED.search(url))


def good_image(b, min_width):
    """A photo that can lead a post: decodes, landscape, at least min_width pixels wide, not see-through
    (a transparent logo loses its black or white parts on the site's dark or light background)."""
    import io
    import brandart
    from PIL import Image
    if not brandart.usable(b):
        return False
    im = Image.open(io.BytesIO(b))
    w, h = im.size
    if w < min_width or w < 1.25 * h:
        return False
    if "A" not in im.getbands() and "transparency" not in im.info:
        return True
    clear = sum(im.convert("RGBA").getchannel("A").histogram()[:250])
    return clear <= 0.01 * w * h


GENERIC_IMG = re.compile(r"(?i)(?:^|[/_.-])(?:default|placeholder|fallback|og[-_]?default|share[-_]?default)(?:[-_.]|$)")


def site_image(link):
    """The share image of the site's front page ("" if none). Cached with the page."""
    p = urllib.parse.urlsplit(link or "")
    return page_image("%s://%s/" % (p.scheme, p.netloc)) if p.netloc else ""


def generic_image(img, page):
    """True if img is a site's generic share image (the same on every page, or named
    default/placeholder) rather than one made for this page. A site's own front page keeps its
    image: for a tool's own website that image is the tool's."""
    if GENERIC_IMG.search(urllib.parse.urlsplit(img).path):
        return True
    p = urllib.parse.urlsplit(page or "")
    if not p.netloc or p.path in ("", "/"):
        return False
    return img == site_image(page)


def find_photo(cfg, item, extra=()):
    """(photo_bytes, photo_url): the first image about the post's own subject that meets the
    quality bar (config image_min_width, landscape). Tried in order: the feed's image, the article
    page's share image, large images inside the article, then `extra` (the project's own website
    image). Watermarked agency previews and a site's generic share image are skipped. No generic stock photos: without a good
    on-topic image the post is skipped. (None, "") if nothing qualifies."""
    if item.get("_photo"):  # already found before the AI call (make_pillar_post)
        return item["_photo"]
    min_w = int(cfg.get("image_min_width", 1200))
    link = item.get("link")
    tried = set()
    for url in [item.get("image"), page_image(link)] + page_images(fetch_page(link), link) + list(extra):
        url = html.unescape(url or "").strip()  # pages write & as &amp; or &#038; in attributes
        if not url or url in tried or watermarked(url):
            continue
        tried.add(url)
        if url not in extra and generic_image(url, link):  # extra was checked against its own page
            continue
        try:
            b = http(url, timeout=30)
        except Exception:
            continue
        if good_image(b, min_w):
            return b, url
    return None, ""


# ----------------------------------------------------------------------------- lead picture
# The blog post's lead picture: high quality, exactly about the story, and never with a watermark.
# Pictures are gathered from the source article, the same story in the other feeds, the official
# website and, if a Brave Search key is set, the same story elsewhere on the web. Each one that is
# large enough is shown to a model that can see (Gemini), which says whether it has a watermark,
# how exactly it shows the story and how good it would look; the best clean one is used.
VALNET_WM = re.compile(r"(?i)/wp-content/uploads/wm/")   # XDA, Android Police, How-To Geek...: stamped copies
LOOK_PROMPT = """You choose the lead picture for a blog post. Look at each picture (in order, id 0 to %d).

STORY: %s
SUBJECT (what the story is about): %s
SUMMARY: %s

The best picture is a sharp, high-quality photo of exactly this subject. Clean logo or app-icon artwork of the
subject (on a plain, gradient or themed background, no other text) and official product renders are also good.

For each picture answer:
- "shows": a few words on what the picture actually shows, naming the product, app, device or company if you can tell.
- "same_subject": true only if it shows this story's exact subject: its own device, app, interface, logo, official art,
  or (for a story about a whole company or service) that company's own logo or product. A different product of the same
  company (for example Notepad or Paint for a story about another Microsoft tool), a competitor, or a generic stock
  scene is false.
- "watermark": true if ANY watermark, site name or logo, photographer or agency credit, or stock-photo mark is stamped
  on the picture (in a corner, across it or along an edge). A product's own logo that is part of what the picture shows
  is not a watermark.
- "name_seen": true only if you can actually read the subject's own name, or see its own logo or icon, in the picture.
  Never assume it: an app or website of the same kind (another PDF editor, another chat app) is not this subject.
- "text": "large" if any headline, title, tagline, caption, sentence or banner text is written on the picture, or text
  fills a big part of it (a document, form, article or web page full of writing counts, also inside a screenshot);
  "small" if the only text is a short word or number that is part of a logo or icon (for
  example "27.4" inside an iOS icon, or the product's own name in its logo), or small interface text inside a
  screenshot; "none" if there is no readable text. Blocks or bars drawn where text would be are not text.
- "on_topic": 0-10 (10: unmistakably this exact subject; 8: this subject, less clearly; 5 or less: same company but
  another product, related or generic; 0: unrelated).
- "quality": 0-10, how good it would look as a large blog header (10: crisp, professional photo or render; low:
  blurry, small details, busy collage).
- "kind": one of photo, render, logo_art, screenshot, illustration, text_card, collage, other. A logo drawn with guide
  lines, a grid, measurements or clear-space marks (a page from a brand's design guide), or shown several times or in
  several versions, is "other", never logo_art.
- "focus_x": 0 to 1, where the main subject's centre is across the picture (0 left edge, 0.5 middle, 1 right edge),
  so a narrow crop keeps it in view.
- "bottom_y": 0 to 1, how far down the main subject reaches (0 top edge, 1 bottom edge; 1 if it is cut off by the
  bottom edge), so text placed below does not cover it.

Answer with JSON only: {"images": [{"id": 0, "shows": "...", "same_subject": true, "watermark": false, "name_seen": true, "text": "none", "on_topic": 9, "quality": 8, "kind": "photo", "focus_x": 0.5, "bottom_y": 0.8}]}"""
# How each kind of picture ranks once it passes: a real photo first, clean logo art and renders next.
KIND_BONUS = {"photo": 3, "render": 2, "logo_art": 2, "illustration": 0, "screenshot": -1}
LOOK_MAX = 6          # pictures per look (one AI call)
SEARCH_URL = "https://api.search.brave.com/res/v1/%s/search?%s"


def host(url):
    return urllib.parse.urlsplit(url or "").netloc.lower().removeprefix("www.")


def related_items(item, pool):
    """The same story in the other feeds of this run (another site, a similar headline)."""
    mine, h = title_tokens(item["title"]), host(item.get("link"))
    return [o for o in pool if host(o.get("link")) != h and similar(mine, title_tokens(o.get("title"))) >= 0.5][:3]


def look_copy(b):
    """A copy small enough to send for a look (1024px wide JPEG): small watermarks stay visible. Of a screen cut out of an
    advert only what is real."""
    import io
    import cutout
    from PIL import Image
    im = Image.open(io.BytesIO(b)).convert("RGB")
    im = im.crop((0, 0, im.width, round(im.height * cutout.real(im))))
    im.thumbnail((1024, 1024))
    out = io.BytesIO()
    im.save(out, "JPEG", quality=82)
    return out.getvalue()


def look(cfg, state, item, pics):
    """One AI look at up to LOOK_MAX pictures. Returns the best clean, on-topic one with where its
    subject is, (bytes, image_url, page_url, origin, focus_x, bottom_y or None), or None.
    pics: [(bytes, image_url, page_url, origin)]."""
    prompt = LOOK_PROMPT % (len(pics) - 1, item["title"], item.get("_subject") or "(see the story)",
                            re.sub(r"\s+", " ", item.get("text", ""))[:400])

    def accept(text):
        data = json.loads(re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip()), strict=False)
        rows = data.get("images") if isinstance(data, dict) else data
        if not isinstance(rows, list):
            raise ValueError("no images list")
        return rows

    rows = providers.run(http, cfg, state, prompt, accept, day=datetime.now(IST).date().isoformat(),
                         images=[look_copy(p[0]) for p in pics])[0]
    for r in rows if isinstance(rows, list) else []:
        if isinstance(r, dict):
            print("look %s: %s | same=%s wm=%s name=%s text=%s on=%s q=%s %s" % (
                r.get("id"), str(r.get("shows", ""))[:60], r.get("same_subject"), r.get("watermark"), r.get("name_seen"),
                r.get("text"), r.get("on_topic"), r.get("quality"), r.get("kind")))
    min_on, min_q = int(cfg.get("image_min_on_topic", 8)), int(cfg.get("image_min_quality", 6))
    best, best_score = None, -1
    for r in rows:
        try:
            i, on, q, kind = int(r.get("id")), int(r.get("on_topic", 0)), int(r.get("quality", 0)), str(r.get("kind", ""))
        except (TypeError, ValueError, AttributeError):
            continue
        text = str(r.get("text", "large")).lower()
        if (not 0 <= i < len(pics) or r.get("watermark") is not False or r.get("same_subject") is not True
                or text == "large" or kind not in KIND_BONUS or on < min_on or q < min_q):
            continue
        # An app looks much like its rivals: a screenshot, or for a story about an app any picture found
        # by searching the web, has to show its name or logo (or come from its official page).
        if (r.get("name_seen") is not True and pics[i][3] != "official"
                and (kind == "screenshot" or (item.get("_app") and pics[i][3] == "web"))):
            continue
        score = 2 * on + q + KIND_BONUS[kind] - (1 if text == "small" and kind == "screenshot" else 0)
        if score > best_score:
            try:
                fx = min(1.0, max(0.0, float(r.get("focus_x", 0.5))))
            except (TypeError, ValueError):
                fx = 0.5
            try:
                low = float(r.get("bottom_y"))
                low = low if 0.2 <= low <= 1 else None
            except (TypeError, ValueError):
                low = None      # the social image keeps its normal fade
            best, best_score = pics[i] + (fx, low), score
    return best


def search(cfg, state, kind, params):
    """Brave Search (news, images or web), within the daily cap. [] without a key or over the cap."""
    key = os.environ.get("BRAVE_API_KEY", "").strip()
    if not key:
        return []
    today = datetime.now(IST).date().isoformat()
    use = state.setdefault("search", {})
    if use.get("day") != today:
        use.clear()
        use.update(day=today, n=0)
    if use["n"] >= int(cfg.get("search_daily_max", 25)):
        return []
    use["n"] += 1
    try:
        data = json.loads(http(SEARCH_URL % (kind, urllib.parse.urlencode(params)), None,
                               {"Accept": "application/json", "X-Subscription-Token": key}, 30))
        return ((data.get("web") or {}) if kind == "web" else data).get("results") or []
    except Exception as e:
        print("search %s failed: %s" % (kind, str(e)[:160]))
        return []


def search_words(item, facts):
    """What to search for: the story's subject (named when the story was picked), else the
    project's name, else the headline's main words."""
    if item.get("_subject"):
        return item["_subject"]
    if facts and facts.get("repo"):
        return facts["repo"].split("/")[-1].replace("-", " ")
    words = re.findall(r"[A-Za-z0-9][\w.+-]*", item["title"])
    return " ".join(words[:12])


def about_subject(item, *texts):
    """Is a search result (its title, description, address) about this story's subject? Most of the
    subject's words must be in it, so a page about another product of the same company is left out
    (a picture from it would show the wrong thing). Without a subject: a headline much like ours."""
    have = title_tokens(" ".join(re.sub(r"[-_/.]+", " ", t or "") for t in texts))
    want = title_tokens(item.get("_subject") or "")
    if want:
        return len(want & have) >= max(1, -(-len(want) * 3 // 5))
    if item.get("_app"):
        return False    # an app nobody could name: nothing found could be known to be it
    return similar(title_tokens(item["title"]), have) >= 0.2


def choose_picture(cfg, state, item, links, pool, facts):
    """(bytes, image_url or None for our own, page_url, focus_x, scene, bottom_y) of the post's lead picture, or None.
    One of our own comes first (admin -> Automation -> Lead picture): the app's real screens, or the moment the story is
    about on a phone. Then a photo, or the other way round. Artwork with the official icon is only the last resort."""
    first = cfg.get("own_pictures", True)
    return (first and own_picture(cfg, state, item, facts) or best_photo(cfg, state, item, links, pool, facts)
            or own_picture(cfg, state, item, facts, no_photo=True) or icon_art(cfg, state, item, links, facts))


def best_photo(cfg, state, item, links, pool, facts):
    """The best clean, on-topic, high-quality photo, as choose_picture gives it, or None. Cheapest sources first; a search
    is made only when they have nothing good enough."""
    min_w = int(cfg.get("image_min_width", 1600))
    link = item.get("link")
    seen = set()

    def fetch(url, page):
        url = html.unescape(url or "").strip()
        if not url.startswith("http") or url in seen or watermarked(url) or VALNET_WM.search(url):
            return None
        seen.add(url)
        if generic_image(url, page):
            return None
        try:
            b = http(url, timeout=30)
        except Exception:
            return None
        return (b, url) if good_image(b, min_w) else None

    def stage(cands):
        pics = []
        for url, page, origin in cands:
            got = fetch(url, page)
            if got:
                pics.append((got[0], got[1], page, origin))
            if len(pics) >= LOOK_MAX:
                break
        return look(cfg, state, item, pics) if pics else None

    def own():
        yield item.get("image"), link, "source"
        yield page_image(link), link, "source"
        for u in page_images(fetch_page(link), link):
            yield u, link, "source"
        for o in related_items(item, pool):
            yield o.get("image"), o["link"], "feed"
            yield page_image(o["link"]), o["link"], "feed"
        for u in links:
            if u and "github.com" not in u and not STORE_RE.match(u) and "cybercrime.gov.in" not in u:
                yield page_image(u), u, "official"

    def news():
        q = search_words(item, None)
        for r in search(cfg, state, "news", {"q": q, "count": 10, "freshness": "pw", "safesearch": "strict"}):
            page = r.get("url") or ""
            if host(page) == host(link) or not about_subject(item, r.get("title"), r.get("description"), page):
                continue
            yield (r.get("thumbnail") or {}).get("original") or page_image(page), page, "web"

    def images():
        q = search_words(item, facts)
        for r in search(cfg, state, "images", {"q": q, "count": 30, "safesearch": "strict"}):
            p = r.get("properties") or {}
            if p.get("width") and int(p["width"]) < min_w:
                continue
            if not about_subject(item, r.get("title"), r.get("url"), p.get("url")):
                continue
            yield p.get("url"), r.get("url") or "", "web"

    # A little-known app from GitHub has namesakes: only its own pages are asked, never a search by name.
    for cands in (own(),) if item.get("_find") else (own(), news(), images()):
        best = stage(cands)
        if best:
            return best[0], best[1], best[2], best[4], "", best[5]
    return None


def own_picture(cfg, state, item, facts, no_photo=False):
    """A lead picture of our own, as choose_picture gives it, or None. no_photo: a photo was looked for, there is none."""
    if facts:       # an app from GitHub: its own screens or nothing (then icon_art), never an invented one
        return app_screens(cfg, state, item, facts)
    return story_picture(cfg, state, item, no_photo)


def recent_art(days=45):
    """What the front matter of the posts of the last `days` days says about our own pictures, newest first: the layout, the
    place behind it and its light, the kind of screen and the phone of a story, the pattern or scene without a place."""
    today, out = datetime.now(IST).date(), []
    first = (today - timedelta(days=days)).isoformat()
    for month in {(today - timedelta(days=n)).strftime("%Y/%m") for n in range(days + 1)}:
        folder = os.path.join(ROOT, "content", "posts", *month.split("/"))
        for name in os.listdir(folder) if os.path.isdir(folder) else ():
            if not name.endswith(".html"):
                continue
            with open(os.path.join(folder, name), encoding="utf-8", errors="replace") as f:
                head = f.read(6000)
            day = re.search(r"(?m)^date: [\"']?(\d{4}-\d\d-\d\d\S*)", head)
            art = dict(re.findall(r'(?m)^art_(\w+): "([^"\n]*)"', head.split("\n---", 1)[0]))
            if art and day and day.group(1) >= first:
                out.append((day.group(1), art))
    return [art for _, art in sorted(out, key=lambda x: x[0], reverse=True)]


def rested(names, key, art, seed):
    """The one of `names` not seen on the blog for the longest time. key: what the front matter calls it (art_<key>)."""
    last = [a[key] for a in art if a.get(key)]
    return max(names, key=lambda k: (last.index(k) if k in last else 99, zlib.crc32(b"%d" % seed + k.encode())))


def draws(cfg):
    """May a model draw the places behind our pictures? (admin -> Automation -> AI providers -> Cloudflare Workers AI)"""
    return cfg.get("drawn_places", True) and drawings.ready()


def best_place(cfg, state, place, light, drawn):
    """The one of these drawings (bytes) that makes the best background, or None. An AI looks at them as readers will see them
    (places.sample, drawings.choose_question). When none can look now, places.py goes by light, colours and contrast."""
    import brandart
    import places
    pics = [p for p in map(brandart._open, drawn) if p]
    marks = [places.worth(p) for p in pics]
    print("place (%s): %s | worth %s" % (light, place[:90], ", ".join("%d" % m for m in marks)))
    fit = [p for p, m in zip(pics, marks) if m >= places.WORTH]      # a wall, a sky or fog is not even looked at
    if not fit:
        return None
    try:
        good, shows, no = providers.run(http, cfg, state, *drawings.choose_question(place, light, len(fit)), day=datetime.now(IST).date().isoformat(),
                                        images=[brandart.jpeg(places.sample(p, light)) for p in fit])[0]
        print("drawings: %s | not good: %s" % ("taken: " + shows[good[0]] if good else "none can be used", "; ".join(no.values()) or "none"))
        return fit[good[0]] if good else None
    except Exception as e:       # whatever it was, they are drawn already
        print("drawings not looked at: %s" % str(e)[:120])
        return fit[places.best(fit)]


def drawn_place(cfg, state, item, place, light):
    """The place behind a picture of ours as the image model draws it (drawings.py), or None: no key, the day's share is
    used up, or nothing good came. Then a pattern stands there."""
    today, drawn = datetime.now(IST).date().isoformat(), state.setdefault("drawn", {})
    if drawn.get("day") != today:
        drawn.update(day=today, n=0)
    try:
        if drawn["n"] + drawings.ROUND > drawings.DAY_MAX:
            raise drawings.DrawError("%d drawn today, that is the most we make" % drawn["n"])
        drawn["n"] += drawings.ROUND
        pics = drawings.draw_round(http, drawings.prompt(place, light), zlib.crc32(item["link"].encode("utf-8")) % 10 ** 9)
        pic = best_place(cfg, state, place, light, pics)
        if pic:
            pic = pic.convert("RGB")
            pic.info["light"] = light       # places.py gives it the colours of this light
            return pic
    except drawings.DrawError as e:
        item["_problem"] = "no place drawn: %s" % e
    except Exception as e:
        print("place: %s" % str(e)[:160])
    return None


def app_place(cfg, state, item, facts):
    """A place where people use this app, drawn for the background: kept with the story, asked for once."""
    if "_place" not in item:
        item["_place"] = None
        if draws(cfg):
            try:
                place, light, short = providers.run(http, cfg, state, *drawings.place_question(
                    facts["name"], facts["about"] or facts["text"], recent_art()), day=datetime.now(IST).date().isoformat())[0]
                item["_place"] = drawn_place(cfg, state, item, place, light)
                item["_where"] = {"place": short, "light": light} if item["_place"] else {}
            except Exception as e:
                print("place: %s" % str(e)[:160])
    return item["_place"]


def app_look(item, shots):
    """(layout, pattern, mood) of an app's picture (app_art.py): each the one not seen on the blog for the longest time."""
    import app_art
    seed, art = zlib.crc32(item["link"].encode("utf-8")), recent_art()
    pattern = rested(app_art.PATTERNS, "pattern", art, seed)
    return rested(app_art.layouts(shots), "layout", art, seed), pattern, rested(app_art.moods(shots[0][0], pattern), "mood", art, seed)


def app_screens(cfg, state, item, facts):
    """The lead picture of an app we have good screens of (choose_screens): app_art.py shows them on the devices it runs on."""
    if not item.get("_screen"):
        return None
    import app_art
    import brandart
    shots = [(brandart._open(b), kind, part) for b, kind, _, part, *_ in [item["_screen"]] + item.get("_more", [])]
    place = app_place(cfg, state, item, facts)
    layout, pattern, mood = app_look(item, shots)
    item["_art"] = dict({"layout": layout}, **(item["_where"] if place else {"pattern": pattern, "mood": mood}))
    item["_credit"] = "Screenshots" if len(shots) > 1 else "Screenshot"
    art = app_art.draw(shots, own_icon(item), layout, zlib.crc32(item["link"].encode("utf-8")), facts["platforms"], pattern, mood, place)
    return brandart.jpeg(art, 95), None, item["_screen"][4], 0.5, "", None


def story_picture(cfg, state, item, no_photo=False):
    """The moment the story is about, on a phone (story_art.py), as choose_picture gives it, or None: no usable idea, or
    readers want to see the real thing (then a photo goes first, unless there is none)."""
    import brandart
    import story_art
    seed, art = zlib.crc32(item["link"].encode("utf-8")), recent_art()

    def ask(question, accept, **k):
        return providers.run(http, cfg, state, question, accept, day=datetime.now(IST).date().isoformat(), **k)[0]
    try:
        if "_idea" not in item:
            item["_idea"] = None
            question, accept = story_art.question(item["title"], item.get("_subject"), item.get("text", ""), art)
            try:
                item["_idea"] = ask(question, accept)
            except providers.Unusable as e:     # once more, with the reason
                item["_idea"] = ask(question + story_art.AGAIN % re.sub(r"^.*unusable answer \((.*)\).*$", r"\1", str(e))[:160], accept)
        idea = item["_idea"]
        if not idea or idea["photo"] and not no_photo:
            return None
        now = datetime.now(IST)
        idea["screen"]["day"] = "%s, %d %s" % (now.strftime("%A"), now.day, now.strftime("%B"))     # on the lock screen
        if "_place" not in item:
            item["_place"] = drawn_place(cfg, state, item, idea["place"], idea["light"]) if draws(cfg) else None
            item["_where"] = {"place": idea["short"], "light": idea["light"]} if item["_place"] else {}
        which, left = story_art.device(item["title"], item.get("text", ""), art), story_art.layouts(idea)
        for n in range(2):      # a picture with something wrong gets one more chance, built another way
            layout = rested(left, "layout", art, seed + n)
            left = [k for k in left if k != layout]
            wide, tall = (story_art.draw(idea, layout, seed + n, item["_place"], which, size) for size in (story_art.WIDE, story_art.TALL))
            try:
                why = ask(*story_art.check_question(item["title"], item.get("text", ""), 2), images=[look_copy(brandart.jpeg(p[0], 90)) for p in (wide, tall)])
            except (providers.NoProvider, providers.Unusable) as e:     # nobody to look at it: its words were checked before
                print("story picture not looked at: %s" % str(e)[:120])
                why = ["", ""]
            print("story picture (%s, %s): %s" % (idea["kind"], layout, " / ".join(why).strip(" /") or "good"))
            if not any(why):
                item["_art"] = dict({"kind": idea["kind"], "layout": layout, "device": which}, **item["_where"])
                item["_credit"], item["_tall"], item["_alt"] = "Illustration", tall, story_art.alt(idea)
                return brandart.jpeg(wide[0], 95), None, "", 0.5, "", wide[1]
        item["_idea"] = None    # not good twice: it is not asked for again when there is no photo either
    except Exception as e:   # then a photo, if there is a good one
        print("story picture: %s" % str(e)[:200])
    return None


ICON_MIN = 400  # px: a smaller icon looks soft drawn large


def site_icons(link):
    """A website's own app icons (apple-touch-icon, the web app manifest's icons, large <link
    rel=icon>), largest first. SVG is left out (cannot be drawn here)."""
    page = fetch_page(link)
    out = []
    for tag in re.findall(r"(?is)<link\b[^>]*>", page):
        rel = (re.search(r"""(?i)\brel\s*=\s*["']([^"']+)["']""", tag) or [None, ""])[1].lower()
        href = (re.search(r"""(?i)\bhref\s*=\s*["']([^"']+)["']""", tag) or [None, ""])[1]
        if not href:
            continue
        href = urllib.parse.urljoin(link, html.unescape(href))
        if rel == "manifest":
            try:
                man = json.loads(http(href, timeout=15))
                for ic in man.get("icons") or []:
                    size = max([int(n) for n in re.findall(r"\d+", str(ic.get("sizes") or "0"))] or [0])
                    if ic.get("src") and not str(ic["src"]).lower().endswith(".svg"):
                        out.append((size, urllib.parse.urljoin(href, ic["src"])))
            except Exception:
                pass
        elif "apple-touch-icon" in rel or rel in ("icon", "shortcut icon"):
            size = max([int(n) for n in re.findall(r"\d+", (re.search(r"""(?i)\bsizes\s*=\s*["']([^"']+)["']""", tag) or [None, "0"])[1])] or [0])
            if not href.lower().split("?")[0].endswith((".svg", ".ico")):
                out.append((size or (180 if "apple" in rel else 0), href))
    return [u for size, u in sorted(out, reverse=True) if size == 0 or size >= ICON_MIN // 2]


# No apps themselves: what a search for them finds is somebody else's app.
NOT_APPS = re.compile(r"(?i)((android|iphone|ipad|i(pad)?os|mac(os)?|windows|linux)( phones?| \d+)?|(smart)?phones?|upi|sms|sim( cards?)?|e-?mails?|"
                      r"wi-?fi|bluetooth|battery|camera|keyboard|browser|settings|files|clipboard|notifications|pass(word|key)s?|ai|"
                      r"maps|photos|messages|notes|calendar|clock|weather|contacts|calculator)$")
MAKERS = {"google", "microsoft", "apple", "samsung", "meta", "amazon", "adobe", "proton", "zoho", "jio", "tata", "xiaomi", "mozilla"}


def same_name(subject, name):
    """Is an App Store name the subject's own app, and not another one of its company ("Zoho Mail" for Zoho, "WhatsApp
    Business" for WhatsApp)? What follows the name ("Google Photos: Backup & Edit", "Claude by Anthropic") does not
    count, and the maker's name or a feature's may be missing ("Google Chrome" for Chrome, "WhatsApp" for WhatsApp Channels)."""
    def words(text):
        return [w for w in re.findall(r"[^\W_]+", (text or "").lower()) if w not in ("app", "messenger", "mobile", "official", "online", "shopping")]
    want, main = words(subject), words(re.split(r"\s*[:|(,]|\s[-\u2013\u2014]\s|\sby\s", name or "")[0])
    return bool(want and main) and (set(want) == set(main) or main[1:] == want or want[1:] == main
                                    or want[:-1] == main and (len(main) > 1 or main[0] not in MAKERS))


def app_store_icons(item, links):
    """The subject's App Store icon (1024px): from an App Store link in the story, else by name: an app of exactly
    that name which many people have rated, since famous apps have copies with the same name."""
    found = []
    ids = [m for u in links for m in re.findall(r"apps\.apple\.com/.*?/id(\d+)", u or "")]
    queries = (["lookup?" + urllib.parse.urlencode({"id": ",".join(ids)})] if ids else [])
    if item.get("_subject") and not item.get("_find") and not NOT_APPS.match(item["_subject"].strip()):   # a namesake's icon would be wrong
        queries += ["search?" + urllib.parse.urlencode({"term": item["_subject"], "entity": e, "limit": 5, "country": "us"})
                    for e in ("software", "macSoftware")]
    for q in queries:
        try:
            data = json.loads(http("https://itunes.apple.com/" + q, timeout=20))
        except Exception:
            continue
        for r in data.get("results") or []:
            art = r.get("artworkUrl512") or ""
            if art and (q.startswith("lookup") or same_name(item["_subject"], r.get("trackName")) and (r.get("userRatingCount") or 0) >= 1000):
                found.append((re.sub(r"/\d+x\d+bb\.\w+$", "/1024x1024bb.png", art), (r.get("trackViewUrl") or "").split("?")[0]))
    return found


SCENE_PROMPT = """The header picture of a blog post shows the app's or product's own icon on a background. Choose the background.

STORY: %s
SUBJECT: %s
SUMMARY: %s

Backgrounds:
%s

"gradient" is the right answer for about nine stories in ten. Choose another one only when the subject itself plainly
calls for it, so that a reader sees the link at once: stars for an AI model called Astra, payment cards for a
pay-later service. If the link needs explaining, or is only about one feature of the product, answer "gradient".

Answer with JSON only: {"scene": "gradient"}"""


def pick_scene(cfg, state, item):
    """The background for our own artwork (scenes.py): the gradient, unless the story plainly calls for
    a themed one that no post has used in the last art_scene_rest_days days (0: always the gradient)."""
    import scenes
    rest = int(cfg.get("art_scene_rest_days", 90))
    if rest <= 0:
        return "gradient"
    used = {a.get("scene") for a in recent_art(rest)}
    free = {k: v[0] for k, v in scenes.SCENES.items() if k == "gradient" or k not in used}
    if len(free) < 2:
        return "gradient"

    def accept(text):
        name = json.loads(re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip()), strict=False)["scene"]
        if name not in free:
            raise ValueError("not one of the backgrounds")
        return name
    prompt = SCENE_PROMPT % (item["title"], item.get("_subject") or "(see the story)",
                             re.sub(r"\s+", " ", item.get("text", ""))[:400],
                             "\n".join("- %s: %s" % kv for kv in free.items()))
    try:
        return providers.run(http, cfg, state, prompt, accept, day=datetime.now(IST).date().isoformat())[0]
    except Exception as e:  # a background is never worth losing the post over
        print("background: %s" % str(e)[:160])
        return "gradient"


def find_icons(item, links, facts, least, most):
    """[(the app's official icon as a picture, page it came from)], at least `least` pixels large, the best sources first."""
    import io
    from PIL import Image
    cands = item.get("_icons", []) + app_store_icons(item, links)
    for u in links:
        if u and not STORE_RE.match(u) and "github.com" not in u and "cybercrime.gov.in" not in u:
            cands += [(i, u) for i in site_icons(u)]
    if facts and facts.get("repo"):
        # the icon Android projects keep for F-Droid
        cands.append(("https://raw.githubusercontent.com/%s/HEAD/fastlane/metadata/android/en-US/images/icon.png"
                      % facts["repo"], "https://github.com/" + facts["repo"]))
        owner = facts["repo"].split("/")[0]
        if about_subject(item, owner):  # an organisation named after the project: its logo
            cands.append(("https://github.com/%s.png?size=600" % owner, "https://github.com/" + facts["repo"]))
    icons, seen = [], set()
    for url, page in cands:
        if url in seen:
            continue
        seen.add(url)
        try:
            ic = Image.open(io.BytesIO(http(url, timeout=20)))
            ic.load()
        except Exception:
            continue
        if min(ic.size) < least or not 0.8 <= ic.width / ic.height <= 1.25:
            continue
        icons.append((ic, page))
        if len(icons) >= most:
            break
    return icons


def own_icon(item):
    """The icon of an app we have the facts of, at least 192 px large, or None. Looked for once."""
    if "_icon" not in item:
        item["_icon"] = next((ic for ic, _ in find_icons(item, [], item.get("_facts"), 192, 1)), None)
    return item["_icon"]


def icon_art(cfg, state, item, links, facts):
    """Our own lead artwork from the subject's official icon, for when no good picture could be found
    to link to: (jpeg bytes, None, page the icon came from, 0.5, background, where
    the icon ends), or None. The icon has to be the subject's own (the same AI look as the pictures, on
    the finished artwork). Behind it is a drawn place (background ""), else one of the scenes of scenes.py."""
    import brandart
    icons = find_icons(item, links, facts, ICON_MIN, 3)
    if not icons:
        return None
    seed = zlib.crc32(item["link"].encode("utf-8"))   # the same background never looks the same twice
    place = app_place(cfg, state, item, facts) if facts else item.get("_place")

    def backgrounds():      # one after the other, when the one before was rejected; the plain one last
        if place:
            yield ""
        yield from dict.fromkeys((pick_scene(cfg, state, item), "gradient"))
    for scene in backgrounds():
        arts = [(brandart.jpeg(brandart.icon_art(ic, scene=scene, seed=seed, place=None if scene else place), 90), None, page, "icon") for ic, page in icons]
        best = look(cfg, state, item, arts)
        if best:
            item["_icon"] = next(ic for (ic, _), art in zip(icons, arts) if art[0] is best[0])   # for the carousel's last slide
            if scene:
                item["_place"] = None
            else:       # the social image gets its own one: sharp, with the same colours and the same fine grain
                item["_art"] = item["_where"]
                item["_tall"] = brandart.icon_art(item["_icon"], (1080, 1000), seed=seed, place=place), brandart.ICON_BOTTOM
            return best[0], None, best[2], 0.5, scene, brandart.ICON_BOTTOM
    return None


SCREEN_PROMPT = """You choose the screenshot for a social media post about an app. People see it for a second while
scrolling and should understand what the app does. Look at each picture (in order, id 0 to %d).

APP: %s
WHAT IT DOES: %s

For each picture answer:
- "shows": what the picture shows, in 5-25 words, with a number on it that tells what the app did (such as "a video that
  went from 229 MB to 14 MB").
- "plain": true only if the whole picture is one screenshot of this app itself, edge to edge, on a phone, computer or
  in a browser, or a photo before and after this app improved it. False if a phone, laptop or frame is drawn around it, if a headline, slogan or advert text was added,
  if several screens are put together, if it is a logo, banner, drawing, diagram or photo, or shows another product.
- "on": "computer" if it is a window or page on a computer (buttons to close it, a taskbar, a mouse pointer), else "phone".
- "english": true if the words on the screen are English, or there are hardly any.
- "private": true if it shows what looks like a real person's own things: their face, phone number, email address,
  private chat, account or home address.
- "tells": 0-10, how well a stranger sees at a glance what the app does (10: unmistakable and interesting; low: a
  settings page, an empty list, a login or permission page).
- "looks": 0-10, how good it looks large in a feed (10: colourful, clear, full of life; low: blurry, bare, crowded
  with tiny text).

Answer with JSON only: {"images": [{"id": 0, "shows": "...", "plain": true, "on": "phone", "english": true, "private": false, "tells": 8, "looks": 7}]}"""
SCREEN_TRIES = 20      # pictures downloaded at most to find a good screen
SCREEN_LOOKS = 2       # AI looks (of LOOK_MAX pictures each) at most; one more at each kind if they found too little
# asked as well about screens cut out of adverts
SCREEN_CUT = """

These pictures were cut out of adverts for the app, where each screen stood on a drawn phone or in a window. So "plain" is
also false if a piece of that phone, of a headline or of anything that stood over the screen is still to be seen, or if it is
only a part of a screen: a dialog, a menu, a card."""
# asked as well when the post may become a carousel
SCREEN_MORE = """

Good screens also become slides of an Instagram carousel, each with a line of text over it. So answer for each picture too:
- "part": [top, left, bottom, right], each 0 to 1000: the box round the part that tells the most, with all that belongs to it
  (a chart with its title and numbers, a card with its buttons, the line of a list that stands out with its neighbours).
- "same_as": the id of an earlier picture%s that shows the same page of the app, also in another size, colour or
  language, or scrolled a little; null if there is none.
- "inside": true only for a picture from a computer that shows nothing but the inside of a window or web page. False if you see
  any of this: the buttons to close the window (three dots on the left, or - \u25a1 \u00d7 on the right), a browser's tabs or address,
  a taskbar, a menu bar, a desktop round it. False for every picture from a phone."""
SLIDES_FEW, SLIDES_MANY = 2, 4   # screens between the first and the last slide


def screen_shape(b):
    """"phone" or "window" for a picture that has the shape and size of such a screen, else ""."""
    import io
    from PIL import Image
    try:
        im = Image.open(io.BytesIO(b))
        w, h = im.size
        if "A" in im.getbands() or "transparency" in im.info:   # see-through round the edges: a drawn frame
            a = im.convert("RGBA").getchannel("A")
            if sum(a.histogram()[:250]) > 0.01 * w * h:
                return ""
        im.convert("RGB").load()
    except Exception:
        return ""
    if w >= 480 and 1.6 <= h / w <= 2.5:
        return "phone"
    return "window" if w >= 1000 and 1.2 <= w / h <= 2.4 else ""


def unlike(pics):
    """Every screen once, the sharpest copy of it: projects show the same ones in several places. Small ones go last.
    pics: [(bytes, kind)]."""
    import io
    from PIL import Image, ImageOps
    out = []
    for b, kind in pics:
        im = Image.open(io.BytesIO(b))
        tiny = ImageOps.autocontrast(im.convert("L").resize((24, 48) if kind == "phone" else (48, 30), Image.BOX)).tobytes()
        twin = next((o for o in out if o[1] == kind and sum(abs(x - y) for x, y in zip(o[3], tiny)) < 3 * len(tiny)), None)
        if twin is None:
            out.append([b, kind, im.width, tiny])
        elif im.width > twin[2]:
            twin[0], twin[2] = b, im.width
    return [(b, kind) for b, kind, w, _ in sorted(out, key=lambda o: o[2] < 700)]


def box(v):
    """The AI's [top, left, bottom, right] (0 to 1000) as (left, top, right, bottom), 0 to 1; the upper half if it makes no sense."""
    try:
        top, left, bottom, right = (min(1.0, max(0.0, float(x) / 1000)) for x in v)
        return (left, top, right, bottom) if right - left > 0.05 and bottom - top > 0.02 else (0, 0, 1, 0.5)
    except (TypeError, ValueError):
        return 0, 0, 1, 0.5


def choose_screens(cfg, state, item, facts, slides=False):
    """Real screens of the app, chosen by an AI that can see: (the one for the social image, [more for the lead picture and
    a carousel]). Each is (bytes, "phone" or "window", what it shows, the part that tells the most, the page it is from,
    whether it is only the inside of a computer's window).
    Many apps show hardly more than adverts in the stores: if there are too few plain screens, the ones on the phones and in
    the windows drawn there are cut out (cutout.py). Without a good one (None, []): then the social image shows the lead
    picture, as for other posts. More are only looked for with `slides`."""
    import io
    import cutout
    from PIL import Image
    mark, on = zlib.crc32, set(facts["platforms"])
    shapes = ("phone",) * bool(on & {"android", "iphone"}) + ("window",) * bool(on - {"android", "iphone"})
    phone, wide, odd, pages, cuts, seen = [], [], [], {}, {}, 0      # cuts: the screens in a picture that shows a device
    for url, page in finds.screens(facts, fetch_page):
        if seen >= SCREEN_TRIES:
            break
        if watermarked(url):
            continue
        seen += 1
        try:
            b = http(url, timeout=25)
            if mark(b) in pages:
                continue
            pages[mark(b)], cuts[mark(b)] = page, []
            kind = screen_shape(b)
            if kind == "phone" and on and not on & {"android", "iphone", "browser"}:
                kind = ""           # a program's tall window: on a phone it would be wrong, on a computer there is no room for it
            (phone if kind == "phone" else wide if kind else odd).append((b, kind))
            cuts[mark(b)] = cutout.cut(b, shapes)
        except Exception:
            continue
        for c, _ in cuts[mark(b)]:
            pages.setdefault(mark(c), page)         # the same one in two stores: the first counts, as for whole pictures
    pics = phone + wide if "android" in facts["platforms"][:1] else wide + phone
    if slides:
        pics = unlike(pics)
    pics.sort(key=lambda p: any(k == "phone" for _, k in cuts[mark(p[0])]))         # a phone in it: hardly a plain screen, last
    good, plain = [], set()     # good: [points, fit for the social image, screen]; plain: pictures that are screens themselves

    def enough(n):
        return len(good) >= n and any(g[1] for g in good)

    def judge(part, more=""):
        """One look at up to LOOK_MAX pictures. False if it brought no answer: a screen is worth having, never worth losing the post over."""
        ask, answer = (SCREEN_PROMPT % (len(part) - 1, facts["name"], (facts["about"] or item["title"])[:300])).rsplit("\n\nAnswer with", 1)
        ask += more
        if slides:
            before = "; ".join("%s: %s" % (chr(65 + i), g[2][2][:80]) for i, g in enumerate(good))
            ask += SCREEN_MORE % (" or the letter of one of these from before (%s)" % before if before else "")
            answer = answer.replace('"looks": 7', '"looks": 7, "part": [120, 40, 560, 960], "same_as": null, "inside": false')

        def accept(text):
            data = json.loads(re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip()), strict=False)
            rows = data.get("images") if isinstance(data, dict) else data
            if not isinstance(rows, list):
                raise ValueError("no images list")
            return rows
        try:
            rows = providers.run(http, cfg, state, ask + "\n\nAnswer with" + answer, accept, day=datetime.now(IST).date().isoformat(),
                                 images=[look_copy(b) for b, _ in part])[0]
        except Exception as e:
            print("screens: %s" % str(e)[:160])
            return False
        here = {chr(65 + i) for i in range(len(good))}   # the pictures a later one can be the same as
        for r in rows:
            try:
                i, tells, looks = int(r.get("id")), int(r.get("tells", 0)), int(r.get("looks", 0))
            except (TypeError, ValueError, AttributeError):
                continue
            print("screen %s%s: %s | plain=%s on=%s english=%s private=%s tells=%s looks=%s%s" % (
                i, " cut out" if more else "", str(r.get("shows", ""))[:60], r.get("plain"), r.get("on"), r.get("english"), r.get("private"), tells, looks,
                " same_as=%s part=%s inside=%s" % (r.get("same_as"), r.get("part"), r.get("inside")) if slides else ""))
            if not 0 <= i < len(part):
                continue
            b, kind = part[i]
            if r.get("plain") is not False:
                plain.add(mark(b))
            if (r.get("plain") is True and r.get("english") is True and r.get("private") is False
                    and not (kind == "phone" and r.get("on") == "computer" and shapes != ("phone",))    # a tall window is no phone's screen
                    and min(tells, looks) >= (5 if slides else 6) and str(r.get("same_as")) not in here):
                here.add(str(i))
                page, share = pages[mark(b)], cutout.real(Image.open(io.BytesIO(b)))
                x0, y0, x1, y1 = box(r.get("part"))
                # an iPhone is what we draw then: its own screens first; one that is not all there only if the others tell less
                points = 2 * tells + looks + 3 * ("apps.apple.com" in page and kind == "phone") - 2 * (share < 1)
                good.append((points, min(tells, looks) >= 6, (b, kind, re.sub(r"\s+", " ", str(r.get("shows") or "")).strip()[:200],
                                                              (x0, y0 * share, x1, y1 * share), page, kind == "window" and r.get("inside") is True)))
        return True
    some, many = (SLIDES_FEW + 1, SLIDES_MANY + 1) if slides else (1, 1)
    last = SCREEN_LOOKS * LOOK_MAX
    answered = True
    for n in range(0, min(len(pics), last + LOOK_MAX), LOOK_MAX):
        if enough(many if n < last else some) or not answered:
            break
        answered = judge(pics[n:n + LOOK_MAX])
    if answered and not enough(some):
        out = unlike([c for b, _ in pics + odd if mark(b) not in plain for c in cuts[mark(b)]])
        for n in range(0, min(len(out), last), LOOK_MAX):
            if enough(some) or not judge(out[n:n + LOOK_MAX], SCREEN_CUT):
                break
    best = max((g for g in good if g[1]), key=lambda g: g[0], default=None)
    if not best:
        return None, []
    more = [g[2] for g in sorted(good, key=lambda g: -g[0]) if g is not best][:SLIDES_MANY + 1]
    return best[2], more if slides else []


def make_artwork(cfg, item, headline, label, stem, d, extra=()):
    """Images for a post. Returns (image_url, social_url).

    The lead image is our own artwork or the source photo, with the blog's round mark on it (brandart.seal), which
    needs a copy of our own: Blogger gets it (store_on_blogger), the one written here stays only if that fails. A photo
    we keep no copy of is linked from where it lives, unchanged. The 3:4 social image (automation/brandart.py: a real
    screen of an app, the story drawn in its own shape, or the lead picture without the mark; the pillar tag and the
    hook) is stored; prune_media.py deletes it after 30 days. Stored in the media repo when the workflow can push
    there (MEDIA_UPLOAD set), otherwise in static/images/auto/ on this site."""
    import brandart  # needs Pillow; imported here so a missing Pillow only disables artwork
    photo, photo_url = find_photo(cfg, item, extra)
    if not photo:
        raise NoImage("no on-topic image of at least %spx" % cfg.get("image_min_width", 1200))
    top, focus, low = brandart._open(photo), item.get("_focus", 0.5), item.get("_bottom")
    ours, icon = not photo_url, None
    if item.get("_tall"):    # drawn for this story a second time, in the shape the social image needs
        top, low = item["_tall"]
    elif item.get("_screen"):
        shot, kind = brandart._open(item["_screen"][0]), item["_screen"][1]
        look = item.get("_art") or {}
        look = (look["pattern"], look["mood"]) if look.get("pattern") else app_look(item, [(shot, kind, None)])[1:]
        icon = own_icon(item)
        top, low = brandart.screen_art(shot, kind, icon, zlib.crc32(item["link"].encode("utf-8")),
                                       (item.get("_facts") or {}).get("platforms", ()), look, item.get("_place"))
    as_is = bool(item.get("_tall") or item.get("_screen"))
    icon = (icon, item["_screen"][3]) if icon and cfg.get("app_icon", True) else None      # on the device: which app is this?
    social = lambda **k: brandart.portrait(top, headline, label, 0.5 if as_is else focus, low, note=item.get("_note"), as_is=as_is, icon=icon, **k)
    por = brandart.jpeg(social())
    if item.get("_others"):     # the first slide of its carousel: the same picture, only "Swipe" in the corner
        item["_cover"] = social(swipe=True)
    sub = "%04d/%02d" % (d.year, d.month)
    if os.environ.get("MEDIA_UPLOAD"):
        folder = os.path.join(MEDIA_OUT, "uploads", "auto", sub)
        base = hugo_param("mediaBase", "https://dynasage.github.io/media/").rstrip("/") + "/uploads/auto/"
    else:
        folder = os.path.join(ROOT, "static", "images", "auto", sub)
        base = hugo_param("baseURL", "https://blog.dynasage.com/").rstrip("/") + "/images/auto/"
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, stem + "-social.jpg"), "wb") as f:
        f.write(por)
    if item.get("_photo") and cfg.get("picture_mark", True) and (not photo_url or keeps_copies(cfg)):
        photo = item["_lead"] = brandart.sealed(photo)   # only now: every look at the picture needs it clean
        photo_url = None
    if ours and item.get("_place"):
        photo = item["_lead"] = brandart.ai_made(photo)
    if not photo_url:  # our own artwork, or a photo with our mark: stored for good next to it, never pruned
        with open(os.path.join(folder, stem + ".jpg"), "wb") as f:
            f.write(photo)
        photo_url = base + sub + "/" + stem + ".jpg"
    return photo_url, base + sub + "/" + stem + "-social.jpg"


def carousels(cfg):
    """Does a network get carousels? (admin -> Automation -> Social posts -> Instagram, Threads, TwitterX; social.py then decides
    for each post; they need the media repo's key.)"""
    s = cfg.get("social") or {}
    nets = [(s.get("networks") or {}).get(n) or {} for n in ("instagram", "threads", "x")]
    return bool(s.get("on") and any(o.get("on") and o.get("carousel") for o in nets) and os.environ.get("MEDIA_UPLOAD"))


def where_to_get(facts):
    """The last slide's words, by the checked facts: ("Get Trail Sense", "free on Google Play")."""
    names = {n: "the " + n for n in ("Microsoft Store", "Chrome Web Store", "App Store", "Mac App Store")}
    ours = [u for u in finds.free_stores(facts) if finds.store_of(u)[1] in ("android", "windows", "browser")]
    place = (finds.store_of(ours[0])[0] if ours else "GitHub" if finds.only_there(facts) or not facts["stores"] else
             finds.store_of((finds.free_stores(facts) or facts["stores"])[0])[0])
    free = place == "GitHub" or finds.free_stores(facts)
    # the app is shown on an iPhone then (devices.pick); only if Apple says that it costs nothing there
    both = (place == "Google Play" and ((facts.get("shop") or {}).get("App Store") or {}).get("paid") is False
            and "App Store" in [finds.store_of(u)[0] for u in finds.free_stores(facts)])
    return "Get " + facts["name"], ("free on " if free else "on ") + names.get(place, place) + (" and the App Store" if both else "")


def slide_lines(cfg, data, count):
    """([(screen, white half, coloured half)], the one thing to know) from the writer's answer. A line of another shape
    than asked for is left out. count: how many screens there were to choose from."""
    def tidy(text):
        text = scrub_ai(ascii_punct(strip_tags(str(text or ""))))
        return re.sub(r"\s+", " ", re.sub(r"[^ -~\u00a0-\u024f\u20ac\u20b9]", "", text)).strip()
    got, out, used = data.get("slides"), [], set()
    got = got if isinstance(got, dict) else {}
    for ln in got.get("lines") if isinstance(got.get("lines"), list) else []:
        text = tidy(ln.get("line")) if isinstance(ln, dict) else ""
        halves, n = [h.strip() for h in text.split("|")], str(ln.get("screen")) if isinstance(ln, dict) else ""
        if (len(halves) == 2 and all(3 <= len(h) <= 34 for h in halves) and n.isdigit() and 0 < int(n) <= count and n not in used
                and not re.search(r"#\w|https?:", text) and not never_hit(cfg, text)):
            used.add(n)
            out.append((int(n) - 1, halves[0], halves[1]))
        else:
            print("slides: line left out: %s" % str(ln)[:120])
    know = tidy(got.get("know"))
    return out[:SLIDES_MANY], know if 15 <= len(know) <= 100 and not never_hit(cfg, know) else ""


SLIDES_CHECK = """These are the finished slides of an Instagram carousel about the app %s, in order, id 0 to %d. Id 0 is the cover, the last one
says where to get the app, and each one between them shows a real screen of it under a line of text. They go out as they are now, so
look at each with the eye of a careful editor. Do not judge taste, only say what a reader would notice as wrong.

WHAT THE APP DOES: %s

For each slide answer:
- "fits": false if the line says something else than what the screen under it shows, or something that is not true of the app.
  For the cover and the last slide always true.
- "clean": false if words of the slide's own text are cut off, cover each other or cannot be read, or if the screen is empty, broken or badly
  blurred. A screen that runs off the lower edge, comes out of the dark at its top, or is only an enlarged part of a window (with
  words in it cut off at its sides), is meant to be like that.
- "private": true if it shows what looks like a real person's own things: their face, phone number, email address, private
  chat, account or home address. Made-up example people are fine.
- "icon": only for the last slide: false if the large picture is not this app's own icon but an empty tile, a placeholder, or the
  logo of something else (another product, or the tool the app was built with: Flutter, Electron, Tauri, Android).
- "wrong": what is wrong in a few words, "" if nothing is.

Answer with JSON only: {"slides": [{"id": 0, "fits": true, "clean": true, "private": false, "icon": true, "wrong": ""}]}"""


def check_slides(cfg, state, item, pics, about):
    """The slides with something wrong, by an AI that looks at them as they will go out: {number: what}."""
    import brandart

    def accept(text):
        rows = json.loads(re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip()), strict=False)
        rows = {int(r["id"]): r for r in (rows.get("slides") if isinstance(rows, dict) else rows)}
        if set(rows) != set(range(len(pics))):
            raise ValueError("not every slide was looked at")
        return rows
    rows = providers.run(http, cfg, state, SLIDES_CHECK % (item["_get"][0][4:], len(pics) - 1, about[:400]), accept,
                         day=datetime.now(IST).date().isoformat(), images=[look_copy(brandart.jpeg(p)) for p in pics])[0]
    bad = {}
    for i, r in rows.items():
        if (r.get("fits") is False or r.get("clean") is False or r.get("private") is True
                or i == len(pics) - 1 and r.get("icon") is False):
            bad[i] = str(r.get("wrong") or "something")[:100]
            print("slide %d: %s" % (i, bad[i]))
    return bad


def make_slides(cfg, state, item, data, stem, d):
    """The slides of the post's carousel (slides.py), stored for social.py: their addresses in order, or [] if it gets
    none: too few screens with a good line, or something wrong with the finished slides. Then every network gets the
    single picture. Whatever happens here, the post goes out."""
    try:
        import brandart
        import slides
        others = item["_others"]
        lines, know = slide_lines(cfg, data, len(others))
        lines = [ln for ln in lines if slides.fits(*ln[1:])]
        icon = own_icon(item)
        if not icon:
            print("slides: no icon")
            return []
        cover = {"picture": item["_cover"], "shot": item["_screen"][0], "platforms": item["_facts"]["platforms"]}
        pics = []
        while len(lines) >= SLIDES_FEW:
            pics = slides.draw(item["_facts"]["name"], icon, cover, [others[n][:2] + others[n][5:] for n, _, _ in lines],
                               [(a, b, others[n][3]) for n, a, b in lines], item["_get"], know,
                               seed=zlib.crc32(item["link"].encode("utf-8")), place=item.get("_place"))
            bad = check_slides(cfg, state, item, pics, item["_facts"]["about"] or item["title"]) if pics else {0: "a text does not fit"}
            if not bad:
                break
            pics = []
            if 0 in bad or len(lines) + 1 in bad:
                lines = []       # the cover or the last slide: nothing to leave out
            lines = [ln for i, ln in enumerate(lines, 1) if i not in bad]
        if not pics:
            print("slides: too few for a carousel")
            return []
        folder = os.path.join(SLIDES_OUT, d.date().isoformat())
        os.makedirs(folder, exist_ok=True)
        out = []
        for i, pic in enumerate(pics, 1):
            name = "%s-%d.jpg" % (stem, i)
            with open(os.path.join(folder, name), "wb") as f:
                f.write(brandart.jpeg(pic, 88))
            out.append(SLIDES_URL % (os.environ.get("MEDIA_REPO") or "DynaSage/media") + d.date().isoformat() + "/" + name)
        return out
    except Exception as e:
        print("slides: %s" % str(e)[:200])
        return []


def drop_copy(url):
    """Take our own artwork out of what this run will push to GitHub (make_artwork put it there in case
    Blogger failed). Social images are never touched."""
    for mark, folder in (("/uploads/auto/", os.path.join(MEDIA_OUT, "uploads", "auto")),
                         ("/images/auto/", os.path.join(ROOT, "static", "images", "auto"))):
        if mark in url and not url.endswith("-social.jpg"):
            path = os.path.join(folder, *url.split(mark, 1)[1].split("/"))
            if os.path.isfile(path):
                os.remove(path)


def keeps_copies(cfg):
    """Is every lead picture stored on the Blogger blog, photos from other sites too?"""
    return cfg.get("blogger_pictures", "own") == "all" and blogger.ready()


def store_on_blogger(cfg, item, stem):
    """(link or "", warning or None): the lead picture stored on the Blogger blog, as config.json
    blogger_pictures says: "own" = only artwork we made, "all" = every lead picture, "off". When it
    fails the post keeps the picture it has (the media repo's copy, or the link to the source)."""
    mode, pic = cfg.get("blogger_pictures", "own"), item.get("_photo")
    if not pic or mode not in ("own", "all") or (pic[1] and mode != "all") or not blogger.ready():
        return "", None
    try:
        return blogger.upload(http, item.get("_lead") or pic[0], stem), None
    except blogger.BloggerError as e:
        return "", "picture not stored on Blogger: %s" % e
    except Exception as e:  # the type only: a message could carry a private address
        return "", "picture not stored on Blogger: %s" % type(e).__name__


def photo_extra(links):
    """The project's own website share image, a last choice after the article's images."""
    out = []
    for u in links:
        if u and "github.com" not in u and not STORE_RE.match(u):
            img = page_image(u)
            if img and not generic_image(img, u):
                out.append(img)
    return out[:1]


class NoImage(Exception):
    """No good on-topic image: the post is skipped (never a generic stock photo)."""


class ArtworkError(Exception):
    pass


LINK_NAMES = (("play.google.com", "Google Play"), ("apps.apple.com", "App Store"), ("github.com", "GitHub"),
              ("f-droid.org", "F-Droid"), ("flathub.org", "Flathub"), ("apps.microsoft.com", "Microsoft Store"),
              ("snapcraft.io", "Snap Store"), ("chromewebstore.google.com", "Chrome Web Store"),
              ("addons.mozilla.org", "Firefox Add-ons"))
NOT_OFFICIAL = re.compile(r"(?i)(^|\.)(x\.com|t\.co|t\.me|youtu\.be|(facebook|twitter|instagram|threads|reddit|youtube|linkedin|pinterest|flipboard|"
                          r"bsky|amazon|amzn|wikipedia|medium|softonic|uptodown|apkpure|apkmirror|apkcombo|"
                          r"malavida|filehippo|cnet|softpedia|alternativeto|producthunt)\.[a-z.]+)$")


def names_app(item, url, words):
    """Does this address belong to the story's app: is the app's name in the address or in the page's own
    title (`words`, from the article or the search, when the page has none to read)? Keeps out the page
    of the product it replaces or is compared with."""
    flat = lambda t: re.sub(r"[^a-z0-9]", "", (t or "").lower().replace("+", "plus"))
    name = flat(item.get("_subject"))
    if name and name in flat(urllib.parse.unquote(url)):
        return True
    m = re.search(r"(?is)<title[^>]*>(.*?)</title>", fetch_page(url))
    title = html.unescape(m.group(1)).strip() if m else ""
    return bool(name) and (name in flat(title or words) or about_subject(item, title or words, url))


def official_links(cfg, state, item, known):
    """Where readers get or open the app the story is about: up to 3 addresses, best first, or [].
    Candidates are the project and store pages already found (`known`), the links in the article and a
    web search. The AI only chooses among them (rivals, namesakes and download sites are left out), so
    an address can never be made up, and each one it chooses must carry the app's name (names_app)."""
    name = item.get("_subject") or ""
    if not name:
        return []
    cands = {}

    def add(url, about):
        url = re.sub(r"[?&](?:utm_\w+|ref|referrer)=[^&#]*", "", html.unescape(url or "").strip())
        h = host(url)
        if (url.startswith("http") and h and h != host(item.get("link")) and not NOT_OFFICIAL.search(h)
                and not re.search(r"(?i)\.(?:jpe?g|png|webp|gif|svg)$", url.split("?")[0]) and len(cands) < 30):
            cands.setdefault(url, re.sub(r"\s+", " ", strip_tags(about or ""))[:160])
    for u in known:
        add(u, "linked from the article or found on GitHub")
    for u, words in re.findall(r"""(?is)<a\b[^>]*?href\s*=\s*["'](https?://[^"']+)["'][^>]*>(.*?)</a>""",
                               page_body(fetch_page(item.get("link"))) + (item.get("html") or "")):
        add(u, "link in the article: " + strip_tags(words))
    for r in search(cfg, state, "web", {"q": name + " official download", "count": 10, "safesearch": "strict"}):
        add(r.get("url"), "%s: %s" % (r.get("title") or "", r.get("description") or ""))
    if not cands:
        return []
    urls = list(cands)
    prompt = ("A blog post tells readers about %s. From the numbered addresses below choose where they can officially "
              "download, install or open exactly this product: its own website, its own project page or its page in an "
              "app store. Best for an ordinary reader first, at most 3, no two for the same place. Leave out rivals, "
              "another product or another developer's app with a similar name (check against the article), news, "
              "reviews, help pages, forums and third-party download sites. If you are not sure about an address, leave "
              "it out; an empty list is fine.\nAnswer with JSON only: {\"ids\": [3, 0]}\n\nADDRESSES:\n%s\n\nARTICLE:\n%s"
              % (name, "\n".join("%d. %s (%s)" % (i, u, cands[u]) for i, u in enumerate(urls)), item["text"][:6000]))

    def accept(answer):
        data = json.loads(re.sub(r"^```(?:json)?\s*|\s*```$", "", answer.strip()), strict=False)
        if not isinstance(data, dict) or not isinstance(data.get("ids"), list):
            raise ValueError("no ids")
        return data["ids"]
    ids = providers.run(http, cfg, state, prompt, accept, day=datetime.now(IST).date().isoformat())[0]
    picked = list(dict.fromkeys(urls[i] for i in ids if type(i) is int and 0 <= i < len(urls)))[:5]
    return [u for u in picked if names_app(item, u, cands[u])][:3]


def add_app_link(main, name, links):
    """Every post about an app links to it: if the text has none of its official links, a line with
    them goes at the end."""
    if not name or not links or any('"%s"' % html.escape(u, quote=True) in main or '"%s"' % u in main
                                    or "'%s'" % u in main for u in links):
        return main
    parts, used = [], set()
    for u in links:
        label = (finds.store_of(u) or [next((n for h, n in LINK_NAMES if host(u) == h), "Official website")])[0]
        if label not in used:
            used.add(label)
            parts.append('<a href="%s">%s</a>' % (html.escape(u, quote=True), label))
    return main + "\n<p><strong>Get %s:</strong> %s</p>" % (html.escape(name), ", ".join(parts))


def keep_links(body, allowed):
    """Unwrap every <a> whose address is not one of `allowed` (the official links handed to the
    model): the words stay, an invented or copied URL does not."""
    ok = {u.rstrip("/") for u in allowed}

    def fix(m):
        href = re.search(r"""(?i)href\s*=\s*["']([^"']+)""", m.group(1))
        return m.group(0) if href and html.unescape(href.group(1)).rstrip("/") in ok else m.group(2)
    return re.sub(r"(?is)<a\b([^>]*)>(.*?)</a>", fix, body)


def link_stores(body, links):
    """Where the text names a store the app is in ("the Microsoft Store") without a link, the first mention gets the one to
    the app's page there. Headings stay plain, and the "Mac App Store" is another shop than the one for phones."""
    for u in links:
        name = (finds.store_of(u) or ("",))[0]
        if not name or html.escape(u, quote=True) in body or u in body:
            continue
        inside, parts = 0, re.split(r"(<[^>]+>)", body)
        for n, p in enumerate(parts):
            if p.startswith("<"):
                if re.match(r"(?i)</?(?:a|h\d)\b", p):
                    inside += -1 if p.startswith("</") else 1
                continue
            m = None if inside else re.search(r"(?<!Mac )(?<![\w-])%s(?![\w-])" % re.escape(name), p)
            if m:
                parts[n] = '%s<a href="%s">%s</a>%s' % (p[:m.start()], html.escape(u, quote=True), name, p[m.end():])
                body = "".join(parts)
                break
    return body


def write_post(cfg, item, feed, data, now, state=None, pillar=None, links=()):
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
    # The social image carries the hook (a short line made for the feed) and the pillar's tag
    # (FREE TOOL / AI TIP / SCAM ALERT); old news mode: the title and the first label.
    hook = clip_words(scrub_ai(ascii_punct(strip_tags(data.get("hook") or ""))), 80) if pillar else ""
    hook = re.sub(r"(?<!\.)\.$", "", hook.strip())     # a headline has no full stop
    app = riddle(cfg, item.get("_facts"))
    hook = unnamed(hook, app) if app else hook
    if len(hook) < (20 if app else 30):
        hook = ""   # too short to fill the image (asked for 35-55): the headline says the same, longer, but it names the app
    if pillar:
        pv = pillars(cfg).get(pillar, {})
        label = pv.get("label", "")
        if pillar == "alerts" and data.get("alert_kind") == "breach":
            label = pv.get("label_breach") or label
        elif item.get("_find"):   # an AI app from GitHub is more than a tip
            label = pv.get("label_app") or label
    else:
        label = (list(feed.get("labels") or []) + labels + [""])[0]
    warn = None
    try:
        image, social_image = make_artwork(cfg, item, hook or title, label, os.path.basename(rel)[:-5], d,
                                           photo_extra(links))
    except NoImage:
        raise
    except Exception as e:
        raise ArtworkError("artwork: %s (will retry next run)" % e)
    slides = make_slides(cfg, state, item, data, os.path.basename(rel)[:-5], d) if item.get("_others") else []
    source = (item.get("_photo") or (None, ""))[1]   # a photo from another site: where it lives
    stored, warn = store_on_blogger(cfg, item, os.path.basename(rel)[:-5])
    if stored:
        if image != source:   # it is on Blogger now: no copy on GitHub
            drop_copy(image)
        image = stored
    first = source or image
    img = ""
    if image:
        img = ("<img src=\"%s\" alt=\"%s\" class=\"wp-post-image\" "
               "style=\"display:block; width:100%%; height:auto; margin:0 0 16px;\" "
               "loading=\"lazy\" referrerpolicy=\"no-referrer\" />\n"
               % (html.escape(image, quote=True), html.escape(item.get("_alt") or title, quote=True)))
    main = sanitize(scrub_ai(ascii_punct(data["html"])))
    if pillar:
        main = link_stores(keep_links(main, links), links)
        if item.get("_app"):
            main = add_app_link(main, item.get("_subject"), links)
    # Credits, one to a line in smaller type (.source-credit in m3.css): DynaSage wrote it, then the
    # source article (rel=nofollow), then a picture from another site than the article. (Older posts
    # keep the old "from ... -via DynaSage" line; they are never rewritten.)
    pic_page = item.get("_photo_page") or ""
    own_art = bool(item.get("_photo")) and not item["_photo"][1]  # our artwork: the official icon, screens, or a story on a phone
    kind = item.get("_credit") if own_art and item.get("_credit") else "Logo" if own_art else "Image"
    pic_credit = ("<br>\nIllustration: DynaSage" if kind == "Illustration" else
                  "<br>\n%s: <a href=\"%s\" rel=\"nofollow noopener\" target=\"_blank\">%s</a>"
                  % (kind, html.escape(pic_page, quote=True), html.escape(host(pic_page)))
                  if pic_page and (kind == "Logo" or host(pic_page) != host(item["link"])) else "")
    body = img + main + (
        "\n<div class='source-credit'><br>\nWritten by <a href=\"https://blog.dynasage.com\">DynaSage</a><br>\n"
        "Source: <a href=\"%s\" rel=\"nofollow noopener\" target=\"_blank\">%s</a>%s</div>\n"
        % (src, html.escape(feed["name"]), pic_credit))
    text = strip_tags(body)
    # Social caption for the Facebook/Threads/X mirror, generated in the same AI call and exposed in
    # the RSS feed for Make: one hashtag, at most 240 characters so an X post stays within 280 once
    # Buffer appends the link; the title if the model left it out.
    caption = social_text(data.get("social_caption"), labels) or title
    # Instagram's own caption (links do not work there, so "Link in bio" goes above the hashtags).
    ig_caption = instagram_text(data.get("instagram_caption"), caption, labels)
    threads = threads_text(data.get("threads_caption"), labels, app)   # the one with short facts, for Threads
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
        # where the lead photo came from (our own artwork: where it is stored): what to go
        # back to if the Blogger copy ever disappears (not shown on the page)
        "source_image: " + json.dumps(first, ensure_ascii=False),
    ] + [
        # what our own picture looks like, so that the next ones look different (recent_art)
        "art_%s: %s" % (k, json.dumps(v, ensure_ascii=False)) for k, v in dict(
            item.get("_art") or {}, scene=item.get("_scene") if item.get("_scene") != "gradient" else "").items() if v
    ] + [
        "snippet: " + json.dumps(text if len(text) <= 90 else text[:87].rstrip() + "…", ensure_ascii=False),
        "summary_text: " + json.dumps(text[:140] + ("..." if len(text) > 140 else ""), ensure_ascii=False),
        "description: " + json.dumps(scrub_ai(ascii_punct(data.get("meta_description") or ""))[:160], ensure_ascii=False),
        "social_caption: " + json.dumps(caption, ensure_ascii=False),
        "instagram_caption: " + json.dumps(ig_caption, ensure_ascii=False),
    ] + ([
        "threads_caption: " + json.dumps(threads, ensure_ascii=False),
    ] if threads else []) + ([
        "social_slides: " + json.dumps(slides),   # the slides of the carousel (social.py)
    ] if slides else []) + ([
        "pillar: " + json.dumps(pillar),
    ] if pillar else []) + ([
        "app_name: " + json.dumps(app, ensure_ascii=False),      # left out on the social image: social.py says it at the end
    ] if app else []) + ([
        "hook: " + json.dumps(hook or title, ensure_ascii=False),
    ] if pillar else []) + [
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


def image_note(facts, kind=""):
    """What stands next to the label on the social image of an open-source app: (stars, words). Stars only from
    1,000 up (1571 -> "1.6K", as GitHub writes it), a small number says little to someone scrolling by. The words name
    two systems it runs on, those of the device it is shown on first (kind: "phone" or "window"). They stand next to "Free App",
    so a system on which it costs money is not one of them."""
    n = facts["stars"]
    stars = "" if n < 1000 else ("%.1fK" % (n / 1000)).replace(".0K", "K") if n < 99950 else "%dK" % round(n / 1000)
    order = ("windows", "mac", "browser", "android", "iphone") if kind == "window" else ("android", "iphone", "windows", "browser", "mac")
    there = finds.free_on(facts) if facts.get("stores") else facts.get("platforms", [])
    ours = [finds.PLATFORM_NAMES[p] for p in order if p in there][:2]
    return stars, "Open source" + (" \u00b7 " + " & ".join(ours) if ours else "")


def never_hit(cfg, text):
    """The never-post pattern (config "never_patterns") this text matches, or ""."""
    for p in cfg.get("never_patterns", []):
        try:
            if re.search(p, text, re.I):
                return p
        except re.error:
            pass  # reported once per run, where main() reads the list
    return ""


def check_project(cfg, repo, now):
    """(facts, "", "") for a project on GitHub that readers can install and trust, else (None, reason, day to
    look again or ""): the checks of finds.py, made again just before the post is written."""
    try:
        r = gh_api("/repos/" + repo)
        why = finds.first_look(r, cfg, now, lambda text: never_hit(cfg, text))
        return (None, why, "") if why else finds.vet(r, cfg, now, gh_api, gh_readme, fetch_page)
    except Exception as e:   # the project is not at fault: tried again next time
        raise ArtworkError("GitHub did not answer (%s), will retry next run" % str(e)[:60])


def make_pillar_post(cfg, state, run, feed, item, key, pillar, now, today, pool=()):
    """Write one post for a pillar. Returns the file path, or None after marking the item skipped."""
    def skip(why, again=""):
        state["processed"][key] = {"day": today, "skipped": why, "pillar": pillar}
        if again:
            state["processed"][key]["again"] = again
        return None
    find = feed["url"] == finds.URL   # an app straight from GitHub: its own page is the source
    min_chars = int(cfg.get("min_source_chars", 400))
    if not find and len(item["text"]) < min_chars:  # most feeds carry a summary only: read the article itself
        full = article_text(fetch_page(item["link"]))
        if len(full) > len(item["text"]):
            item = dict(item, text=full)
    if not find and len(item["text"]) < min_chars:
        return skip("too short")
    repos, stores = ([], []) if find else page_links(item)
    facts, links, repo = None, [], ""
    if find:
        repo = item["link"].split("github.com/", 1)[-1]
        if repo.lower() in posted_projects(state):
            return skip("already posted: " + repo)
    elif pillar in APP_PILLARS:
        item = dict(item, _app=True, _subject=name_app(cfg, state, item))
        repo = main_repo(repos, item) or repo_by_name(item) or repo_of_app(item)
    if find or pillar == "apps":
        # A post that says "open source" and sends people to an installer: every check, whoever wrote about it
        if not repo:
            return skip("no open-source project found for it")
        if repo.lower() in [r.lower() for r in state.get("posted_repos", [])]:
            return skip("already posted: " + repo)
        facts, why, again = check_project(cfg, repo, now)
        if not facts:
            return skip("github %s: %s" % (repo, why), again if find else "")
        links = finds.links(facts)
        item = dict(item, _app=True, _icons=finds.icons(facts, fetch_page) + finds.repo_icons(facts, gh_api))
        if find:
            said = finds.flat(item.get("_subject"))   # the picker's name for it, if it is the project's
            item.update(_find=True, text=facts["text"],
                        _subject=item["_subject"] if said and (said in finds.flat(facts["name"] + facts["repo"])
                                                               or finds.flat(facts["name"]) in said) else facts["name"])
    elif item.get("_app"):
        if repo:
            if repo.lower() in [r.lower() for r in state.get("posted_repos", [])]:
                return skip("already posted: " + repo)
            ok, facts, why = check_repo(cfg, repo, stores, now)
            if not ok:
                return skip("github %s: %s" % (repo, why))
            links.append(facts["url"])
            if facts.get("homepage", "").startswith("http"):
                links.append(facts["homepage"])
        links += [u for u in stores if u not in links]
        links = official_links(cfg, state, item, links)
        if facts and facts["url"] not in links:   # checked above: the project itself
            links.append(facts["url"])
    else:
        links = list(stores)
    if pillar == "alerts":
        links.append("https://cybercrime.gov.in")
    # The picture comes first: a story without a clean, on-topic, high-quality picture is skipped
    # before the rewrite. write_post reuses the picture found here.
    run["pictures"] = run.get("pictures", 0) + 1
    item = dict(item)
    try:
        if facts and facts.get("readme"):   # the lead picture and the social image show real screens of the app
            slides = carousels(cfg)
            best, more = choose_screens(cfg, state, item, facts, slides or cfg.get("own_pictures", True))
            item.update(_screen=best, _more=more, _others=more if slides and len(more) >= SLIDES_FEW else [], _facts=facts,
                        _get=where_to_get(facts))
        pic = choose_picture(cfg, state, item, links, pool, facts)
        if item.get("_problem"):
            run["errors"].append("%s: %s" % (item["title"][:60], item["_problem"]))
    except ImportError as e:  # Pillow missing: try again next slot
        raise ArtworkError("artwork: %s" % e)
    if not pic:
        return skip("no clean, on-topic picture of at least %spx" % cfg.get("image_min_width", 1600))
    item = dict(item, _photo=(pic[0], pic[1]), _photo_page=pic[2], _focus=pic[3],
                _scene=pic[4], _bottom=pic[5],
                _note=image_note(facts, (item.get("_screen") or ("", ""))[1]) if facts and facts.get("license") else None)
    run["tries"] = run.get("tries", 0) + 1
    data, pid, model = rewrite(cfg, item, feed, state, pillar, facts, links)
    if data.get("skip"):
        return skip("ai: " + str(data["skip"])[:150])
    # A source headline can hide what an app does, so the finished headline and picture line go
    # through the never-post list as well, before anything is stored. Not for alerts: a warning
    # may have to name the very thing the list keeps out.
    hit = item.get("_app") and never_hit(cfg, "%s\n%s" % (data["title"], data.get("hook") or ""))
    if hit:
        return skip("never: " + hit)
    try:
        rel, warn = write_post(cfg, item, feed, data, now, state, pillar, links)
    except NoImage as e:
        return skip(str(e))
    if warn:
        run["errors"].append("%s: %s" % (item["title"][:60], warn))
    if item.get("_app") and not links:
        run["errors"].append("%s: no official link found for the app" % item["title"][:60])
    if facts:
        state.setdefault("posted_repos", []).append(facts["repo"])
    state["processed"][key] = {"day": today, "file": rel, "ai": pid, "title": item["title"], "pillar": pillar}
    if item.get("_kind"):   # the next app of this kind waits a while (rank)
        state["processed"][key]["kind"] = item["_kind"]
    run.setdefault("ai", {})[pid] = run.get("ai", {}).get(pid, 0) + 1
    run.setdefault("pillars", {})[pillar] = run.get("pillars", {}).get(pillar, 0) + 1
    return rel


def main():
    cfg = load("config.json", {})
    state = load("state.json", {"processed": {}})
    now = datetime.now(timezone.utc)
    run_now = os.environ.get("RUN_NOW") == "true"
    if "--due" in sys.argv:
        # Cheap check for the workflow, which runs every 15 minutes: is a posting time due?
        due = bool(cfg.get("enabled")) and bool(due_slot(cfg, now, state) or due_slot(cfg, now, state, "look_times"))
        out = os.environ.get("GITHUB_OUTPUT")
        if out:
            with open(out, "a") as f:
                f.write("due=%s\n" % str(due).lower())
        print("due" if due else "not due")
        return
    runs = load("runs.json", [])
    run = {"started": now.isoformat(), "result": "ok", "created": 0, "files": [], "errors": [], "skipped_feeds": []}
    if os.environ.get("TEST_PROVIDERS") == "true":
        save("providers.json", {"checked": now.isoformat(), "results": providers.check(http, cfg),
                                "blogger": blogger.check(http) if cfg.get("blogger_pictures", "own") != "off" else None,
                                "drawings": drawings.check(http) if cfg.get("drawn_places", True) else None})
        return
    force = os.environ.get("FORCE_RUN") == "true"
    slot = None if run_now or force else due_slot(cfg, now, state)
    look = not (run_now or force or slot) and due_slot(cfg, now, state, "look_times")  # read and sort, post nothing
    slot = slot or look or None
    if not (run_now or force or slot):
        print("No posting time is due")
        return
    if slot:
        run["slot"] = slot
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
    stalled = False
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
        on = pillars(cfg)
        done_today = sum(1 for v in state["processed"].values() if v.get("day") == today and v.get("file"))
        budget = min(int(cfg.get("daily_cap", 5)) - done_today, 1 if on else int(cfg.get("max_per_run", 2)))
        if look:  # nothing is posted, so the day's maximum does not matter
            budget = 1
        cutoff = now - timedelta(days=int(cfg.get("max_age_days", 7)))
        dup_thresh = float(cfg.get("dup_similarity", 0.5))
        recent_cut = (now.astimezone(IST).date() - timedelta(days=int(cfg.get("dup_window_days", 3)))).isoformat()
        seen_titles = [title_tokens(v["title"]) for v in state["processed"].values()
                       if v.get("file") and v.get("title") and v.get("day", "") >= recent_cut]
        # Adverts and shopping deals (skip_patterns), and topics the blog never posts about
        # (never_patterns: abuse tools, piracy, crypto...): matched, case-insensitive, against the
        # item's title and its feed categories. Both lists are in config.json (admin).
        skip_res = []
        for name in ("skip_patterns", "never_patterns"):
            for p in cfg.get(name, []):
                try:
                    skip_res.append((name, re.compile(p, re.I)))
                except re.error as e:
                    run["errors"].append("bad pattern %r: %s" % (p, e))
        # Fetch every enabled feed, then round-robin across them (1st item of each feed, then
        # 2nd of each, and so on) so no single feed -- e.g. the first in the list -- fills every
        # slot before the others get a turn. Items keep their newest-first order within a feed.
        feeds_items = []
        if budget <= 0:
            run["note"] = "daily cap reached (%s posts today)" % done_today
        if budget > 0:
            for feed in cfg.get("feeds", []):
                if not feed.get("enabled") or (on and not feed_pillars(cfg, feed)):
                    continue
                try:
                    feeds_items.append((feed, parse_feed(http(feed["url"], timeout=30))))
                except Exception as e:  # one site not answering is no failed run: the others have stories
                    run["skipped_feeds"].append("%s: %s" % (feed["name"], e))
            if run["skipped_feeds"] and not feeds_items:
                run["errors"].append("no feed could be read")
        # Open-source apps straight from GitHub, checked before the AI ever sees them (finds.py)
        source, looked, turn = finds.feed(cfg, on) if budget > 0 and on else None, "", state.get("finds", {}).get("turn", 0)
        if source:
            waiting = sum(1 for k, v in state.get("screen", {}).items() if is_find(v) and k not in state["processed"])
            stories, looked, problems = finds.look(cfg, state, now, today, gh_api, gh_readme, fetch_page,
                                                   lambda text: never_hit(cfg, text), posted_projects(state),
                                                   int(cfg.get("screen_max", 40)) if waiting < finds.ENOUGH else finds.FEW_NEW)
            feeds_items.append((source, stories))
            run["skipped_feeds"] += problems
        queue = []
        for i in range(max((len(items) for _, items in feeds_items), default=0)):
            for feed, items in feeds_items:
                if i < len(items):
                    queue.append((feed, items[i]))
        for key in cfg.get("skip_stories") or []:   # taken out by hand (admin, Activity: Up next), for good
            state["processed"].setdefault(key, {"day": today, "skipped": "by hand"}).pop("again", None)
            state.get("screen", {}).pop(key, None)
        if budget > 0 and on:  # after the feeds' own: of two stories with the same score the newer one goes first
            cache = state.setdefault("screen", {})
            for k in [k for k, v in cache.items() if story_ends(v, cfg, now)]:
                del cache[k]
            queue += remembered(cfg, state, {it["link"] or it["id"] for _, it in queue})
        pool = [it for _, it in queue]  # every story of this run: the same story elsewhere may have a better picture
        cands = []
        for feed, item in queue:
            key = item["link"] or item["id"]
            if not key or key in state["processed"] or any(key == c[0] for c in cands):
                continue
            if item.get("published") and item["published"] < cutoff:
                continue  # too old; it may still be fresh via another feed
            hit = next((("promo: " if n == "skip_patterns" else "never: ") + r.pattern for n, r in skip_res
                        if r.search(item["title"]) or any(r.search(c) for c in item.get("categories", []))), None)
            if hit:
                state["processed"][key] = {"day": today, "skipped": hit}
                continue
            if not on and len(item["text"]) < int(cfg.get("min_source_chars", 400)):
                state["processed"][key] = {"day": today, "skipped": "too short"}
                continue
            tokens = title_tokens(item["title"])   # (two projects are told apart by their address)
            if feed["url"] != finds.URL and any(similar(tokens, t) >= dup_thresh for t in seen_titles):
                state["processed"][key] = {"day": today, "skipped": "duplicate"}
                continue
            cands.append((key, feed, item, feed_pillars(cfg, feed) if on else []))
        if budget > 0 and on:
            # Pillar mode: the AI sorts the new stories into pillars (cached for later slots; the apps from
            # GitHub in a call of their own, so they and the news never crowd each other out), then the
            # pillar most behind its share gets this slot, best story first.
            size, min_score = max(1, int(cfg.get("screen_max", 40))), int(cfg.get("min_score", 6))
            fresh = [c for c in cands if c[0] not in cache]
            found = [c for c in fresh if c[1]["url"] == finds.URL][:size]
            news = [c for c in fresh if c[1]["url"] != finds.URL][:size * (LOOK_BATCHES if look else 1)]
            fresh = news + found
            recent = [v["title"] for v in state["processed"].values() if v.get("file") and v.get("title")]
            rest = (now.astimezone(IST).date() - timedelta(days=finds.KIND_REST)).isoformat()
            rested = {v["kind"] for v in state["processed"].values() if v.get("kind") and v.get("day", "") >= rest}
            try:
                for part in [news[n:n + size] for n in range(0, len(news), size)] + [found] * bool(found):
                    told = {c[0]: c for c in part}
                    for k, (pil, score, why, subject, kind) in screen(cfg, state, part, recent).items():
                        if pil and score >= min_score:   # remembered from now on, until it is used or too old
                            cache[k] = [pil, score, today, subject, story_copy(told[k][1], told[k][2], kind)]
                        elif part is found:   # an app of little use may have become a better one by then
                            state["processed"][k] = {"day": today, "skipped": "score %d" % score if pil else "off-topic",
                                                     "again": (now + timedelta(days=finds.FOUND_DAYS)).date().isoformat()}
                        elif pil:
                            cache[k] = [pil, score, today, subject]
                        else:
                            state["processed"][k] = {"day": today, "skipped": "off-topic"}
                waiting = sorted((k for k, v in cache.items() if is_find(v) and k not in state["processed"]),
                                 key=lambda k: rank(cache[k], ()))   # the weakest first
                for k in waiting[:max(0, len(waiting) - finds.KEEP)]:
                    del cache[k]
                    state["processed"][k] = {"day": today, "skipped": "better apps are waiting",
                                             "again": (now + timedelta(days=finds.FOUND_DAYS)).date().isoformat()}
                for pillar in [] if look else pillar_order(cfg, state, today):
                    picks = sorted([c for c in cands if c[0] in cache and cache[c[0]][0] == pillar
                                    and cache[c[0]][1] >= min_score and c[0] not in state["processed"]],
                                   key=lambda c: -rank(cache[c[0]], rested))
                    for key, feed, item, _ in picks:
                        if run.get("tries", 0) >= MAX_TRIES or run.get("pictures", 0) >= MAX_PICTURES:
                            break
                        subject = cache[key][3] if len(cache[key]) > 3 else ""
                        kind = cache[key][4].get("kind", "") if len(cache[key]) > 4 else ""
                        try:
                            rel = make_pillar_post(cfg, state, run, feed, dict(item, _subject=subject, _kind=kind), key, pillar, now, today, pool)
                        except ArtworkError as e:  # not marked processed: tried again next slot
                            run["errors"].append("%s: %s" % (item["title"][:60], e))
                            continue
                        except providers.NoProvider:
                            raise
                        except Exception as e:
                            run["errors"].append("%s: %s" % (item["title"][:60], e))
                            state["processed"][key] = {"day": today, "error": str(e)[:200], "pillar": pillar}
                            continue
                        cache.pop(key, None)
                        if rel:
                            run["files"].append(rel)
                            run["created"] += 1
                            budget -= 1
                            if item.get("_kept"):
                                run["note"] = ("an app found on GitHub on %s" if feed["url"] == finds.URL else
                                               "a good story remembered from %s") % (
                                    datetime.fromisoformat(item["_kept"]).strftime("%d %b").lstrip("0"))
                            break
                    if budget <= 0 or run.get("tries", 0) >= MAX_TRIES or run.get("pictures", 0) >= MAX_PICTURES:
                        break
                if look:
                    good = sum(1 for c in fresh if cache.get(c[0], ["", 0])[1] >= min_score)
                    run["note"] = "looked for stories only: %d new, %d good enough to keep" % (len(fresh), good)
                elif not run["created"]:
                    run["note"] = "nothing good enough for this slot"
            except providers.NoProvider as e:  # stories stay queued; the slot is tried again
                run["errors"].append("no AI provider available, stopping: %s" % e)
                stalled = True
                if source:   # the same searches again next time: what they found was not sorted
                    state["finds"]["turn"] = turn
            for k, feed, item, _ in cands:  # sorted before stories were remembered: remembered from now on
                if len(cache.get(k, [])) == 4 and cache[k][1] >= min_score:
                    cache[k].append(story_copy(feed, item))
        for key, feed, item, _ in (cands if budget > 0 and not on else []):
            if budget <= 0:
                break
            try:
                data, pid, model = rewrite(cfg, item, feed, state)
                rel, warn = write_post(cfg, item, feed, data, now, state)
                if warn:
                    run["errors"].append("%s: %s" % (item["title"][:60], warn))
                state["processed"][key] = {"day": today, "file": rel, "ai": pid, "title": item["title"]}
                seen_titles.append(title_tokens(item["title"]))
                run.setdefault("ai", {})[pid] = run.get("ai", {}).get(pid, 0) + 1
                run["files"].append(rel)
                run["created"] += 1
                budget -= 1
            except (ArtworkError, NoImage) as e:  # not marked processed: tried again next run
                run["errors"].append("%s: %s" % (item["title"][:60], e))
            except providers.NoProvider as e:  # the article stays in the queue for the next run
                run["errors"].append("no AI provider available, stopping: %s" % e)
                stalled = True
                break
            except Exception as e:
                run["errors"].append("%s: %s" % (item["title"][:60], e))
                state["processed"][key] = {"day": today, "error": str(e)[:200]}
        if looked:
            run["note"] = "; ".join(x for x in (run.get("note"), looked) if x)
        if run["errors"] and not run["created"]:
            # Keys all resting/over-share is a transient stall, not a failure: do not red the workflow.
            run["result"] = "stalled" if stalled else "failed"
        elif run["errors"]:
            run["result"] = "partial"
    if slot and slot != "legacy" and not stalled:
        mark_slot(state, now, slot)
    # keep the dedupe list bounded: the last 5,000 stories, and longer than those the ones that became posts
    if len(state["processed"]) > 5000:
        known = list(state["processed"].items())
        state["processed"] = dict([x for x in known[:-5000] if x[1].get("file")][-1000:] + known[-5000:])
    run["finished"] = datetime.now(timezone.utc).isoformat()
    save("state.json", state)
    save("runs.json", ([run] + runs)[:200])
    print(json.dumps(run, indent=1))
    if run["result"] == "failed":
        sys.exit(1)


if __name__ == "__main__":
    main()
