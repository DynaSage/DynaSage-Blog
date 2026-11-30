#!/usr/bin/env python3
"""Replace the Blogger-era labels (3,000+, mostly source-author names, feed tags and one-offs)
with a small set of proper category labels.

Each post gets 1-3 categories, chosen from its old labels, its title and the site it was sourced
from (MacRumors -> Apple, Kotaku/IGN -> Gaming, Hackaday -> DIY Hacks, ...). Old label URLs keep
working: /search/label/<old>/ redirects (static/label-redirects.json, read by the 404 page) to
the category most of its posts moved to.

    python3 tools/relabel.py            # dry run: report only
    python3 tools/relabel.py --apply    # rewrite posts, label pages and label data
"""
import collections
import hashlib
import json
import os
import re
import shutil
import sys
import unicodedata
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
MAX = 3
FALLBACK = "Tech News"

# (category, regex over old labels, regex over the title or None). Order = priority for ties.
RULES = [
    ("iPhone", r"\biphone", r"\biphone"),
    ("iPad", r"\bipad", r"\bipad"),
    ("Mac", r"\bmac\b|macbook|\bimac|macos|mac mini|mac studio|mac pro", r"\bmac\b|macbook|\bimac\b|macos|mac mini|mac studio|mac pro"),
    ("Apple Watch", r"apple watch|watchos", r"apple watch|watchos"),
    ("Apple", r"\bapple\b|\bios\b|\bios \d|ipados|airpods|airtag|vision pro|visionos|\bsiri\b|app store|apple tv|homepod|wwdc|tim cook|icloud|apple pay|carplay|macrumors",
     r"\bapple\b|\bios \d|\bios\b|airpods|airtag|vision pro|visionos|\bsiri\b|app store|apple tv|homepod|wwdc|tim cook|icloud|apple pay|carplay"),
    ("Samsung", r"samsung|\bgalaxy\b", r"samsung|\bgalaxy (s|z|a|tab|watch|buds|ring)"),
    ("Google", r"\bgoogle\b|\bpixel\b|\bchrome(book)?\b|\bgemini\b|youtube|gmail|wear os", r"\bgoogle\b|\bpixel\b|\bchrome(book)?\b|\bgemini\b|youtube|gmail|wear os"),
    ("Android", r"\bandroid\b|oneplus|motorola|xiaomi|\bhonor\b|\boppo\b|\bvivo\b|realme|nothing phone|\bpixel\b|\bgalaxy\b",
     r"\bandroid\b|oneplus|motorola|xiaomi|\bhonor\b|\boppo\b|\bvivo\b|realme|nothing phone|\bpixel \d|\bgalaxy (s|z|a)\d"),
    ("Windows", r"\bwindows (1[01]|os|update|pc|laptop)|^windows$|\bwindows\b(?!\s*games)", r"\bwindows\b"),
    ("Microsoft", r"microsoft|\bcopilot\b|\bbing\b|\bazure\b|satya nadella", r"microsoft|\bcopilot\b|\bbing\b|\bazure\b"),
    ("Linux", r"\blinux\b|ubuntu|debian", r"\blinux\b|ubuntu|debian"),
    ("Artificial Intelligence", r"\bai\b|artificial intelligence|chatgpt|openai|\bgemini\b|anthropic|\bclaude\b|\bllms?\b|machine learning|deepseek|\bgrok\b|apple intelligence|copilot",
     r"\bai\b|artificial intelligence|chatgpt|openai|anthropic|\bclaude\b|\bllms?\b|machine learning|deepseek|\bgrok\b|apple intelligence|copilot|\bgpt"),
    ("Gaming", r"\bgam(e|es|ing|er|ers)\b|video game|xbox|playstation|\bps[45]\b|nintendo|switch 2|\bsteam\b|pok[eé]mon|fortnite|minecraft|\bgta\b|grand theft|\brpg\b|esports|console|elden ring|call of duty|\bhalo\b|zelda|mario|kotaku|morning checkpoint|backlog|\bign\b",
     r"\bgam(e|es|ing|er|ers)\b|xbox|playstation|\bps[45]\b|nintendo|switch 2|\bsteam\b|pok[eé]mon|fortnite|minecraft|\bgta\b|grand theft|elden ring|call of duty|zelda|\bmario\b"),
    ("Deals", r"\bdeals?\b|black friday|cyber monday|prime day|discount|\bsale\b|coupon",
     r"\bdeals?\b|black friday|cyber monday|prime day|discount|\d+% off|\bsale\b|save \$|\$\d+ off|lowest price|best price|record low|price drop|coupon|for just \$|is \$\d+"),
    ("Space", r"\bspace\b(?! marine)|nasa|spacex|rocket|satellite|\bmoon\b|\bmars\b|orbit|astronom|exoplanet|telescope",
     r"\bspace\b(?! marine)|nasa|spacex|rocket|satellite|\bmoon\b|\bmars\b|orbit|astronom|exoplanet|telescope"),
    ("Science", r"\bscience\b|scientist|physics|chemistry|biolog|quantum|medical hacks|green hacks|climate",
     r"\bscience\b|scientist|physics|chemistry|biolog|quantum|climate|researchers"),
    ("3D Printing", r"3d print", r"3d[- ]print"),
    ("Raspberry Pi", r"raspberry pi|\bpi pico\b", r"raspberry pi|\bpi pico\b"),
    ("Electronics", r"microcontroller|arduino|fpga|\bpcb\b|\bled hacks|esp32|solder|circuit|^parts$|high voltage|radio hacks|oscilloscope|transistor|battery hacks|laser hacks|clock hacks",
     r"microcontroller|arduino|fpga|\bpcb\b|esp32|solder|circuit|oscilloscope|transistor|\bled\b"),
    ("Retro Computing", r"retro ?comput|retrotechtacular|classic hacks|vintage|commodore|\bamiga\b", r"retro ?comput|vintage|commodore|\bamiga\b|\bdos\b"),
    ("Security", r"security|malware|ransomware|vulnerab|exploit|breach|phishing|privacy|spyware|cyber|zero-day|\bscams?\b",
     r"security|malware|ransomware|vulnerab|exploit|breach|phishing|privacy|spyware|cyber|zero-day|\bscams?\b|\bhacked\b|hackers"),
    ("Social Media", r"social media|facebook|instagram|tiktok|whatsapp|\bthreads\b|twitter|\bmeta\b|snapchat|reddit|bluesky",
     r"social media|facebook|instagram|tiktok|whatsapp|\bthreads\b|twitter|\bmeta\b|snapchat|reddit|bluesky"),
    ("Automotive", r"electric vehicle|\bevs?\b|tesla|rivian|car hacks|transportation", r"electric vehicle|\bevs?\b|tesla|rivian|\bcars?\b"),
    ("Entertainment", r"entertainment|movie|\bfilm\b|netflix|disney|\bhulu\b|apple tv plus|apple tv\+|\bhbo\b|streaming|apple music|spotify|\banime\b|tv show",
     r"movie|\bfilm\b|netflix|disney|\bhulu\b|apple tv\+|\bhbo\b|streaming|spotify|\banime\b|trailer|season \d"),
    ("Wearables", r"wearable|smartwatch|galaxy watch|pixel watch|fitbit|smart ring|\boura\b|garmin", r"wearable|smartwatch|galaxy watch|pixel watch|fitbit|smart ring|\boura\b|garmin"),
    ("Audio", r"headphone|earbud|airpods|speaker|\baudio\b|soundbar|hi-?fi|musical hacks", r"headphone|earbud|airpods|speaker|soundbar"),
    ("Smart Home", r"smart home|homekit|alexa|\becho\b|\bnest\b|robot vacuum|home hacks|homepod", r"smart home|homekit|alexa|\becho\b|\bnest\b|robot vacuum|smart (bulb|plug|lock|display)"),
    ("Robotics", r"robot(?! vacuum)|drone", r"robot(?! vacuum)|drone"),
    ("Business", r"startup|funding|venture|\bipo\b|acquisition|layoffs|earnings|tariffs|antitrust|lawsuit",
     r"startup|raises \$|funding|venture|\bipo\b|acquir|layoffs|earnings|tariff|antitrust|lawsuit|valuation"),
    ("Apps", r"\bapps?\b|software|browser|parallels|pdrunner|taskbarx", r"\bapps?\b|\bapp\b|browser|software"),
    ("Tutorials", r"how-to|tutorial|\bguide\b|tips|lifehacks", r"^how to\b|\bhow to\b|tutorial|step[- ]by[- ]step|\bguide\b"),
    ("DIY Hacks", r"\bhacks?\b|hackaday|\bdiy\b|^cons$|contests|teardown|reverse engineering|tool hacks|repair",
     r"\bdiy\b|homebrew|teardown|\bbuilds?\b|\bhack\b"),
]
ORDER = [r[0] for r in RULES]
SOURCE_DEFAULT = {"macrumors": "Apple", "kotaku": "Gaming", "ign": "Gaming", "hackaday": "DIY Hacks",
                  "androidheadlines": "Android", "techcrunch": "Business", "mashable": None}
SOURCES = ["macrumors", "androidheadlines", "hackaday", "kotaku", "ign.com", "techcrunch", "mashable"]
# implied parents
PARENT = {"iPhone": "Apple", "iPad": "Apple", "Mac": "Apple", "Apple Watch": "Apple", "Windows": "Microsoft",
          "Raspberry Pi": "Electronics", "3D Printing": "DIY Hacks"}

COMPILED = [(c, re.compile(l, re.I), re.compile(t, re.I) if t else None) for c, l, t in RULES]
FM_RE = re.compile(r"^(---\n)(.*?)(\n---\n)", re.S)


def clean(s):
    return unicodedata.normalize("NFKC", s.replace("\xa0", " ")).strip()


def source_of(text):
    low = text.lower()
    tail = low[-4000:]
    for k in SOURCES:
        base = k.split(".")[0]
        if re.search(r"appeared on[^<]{0,40}" + base, low) or re.search(r'href="https?://(www\.)?[a-z.]*' + re.escape(k), tail):
            return base
    for k in SOURCES:
        if k in low:
            return k.split(".")[0]
    return None


GENERIC = re.compile(r"^(all the latest android & tech news|techupdate|updates?|tech news|news|technology|tech|featured( \(sticky\))?|top stories|special features|newsletter.*|morning checkpoint|commentary|industry news|blurb|rumors|culture|internet culture|human interest)$", re.I)


def categorize(labels, title, source):
    parts = [clean(x) for l in labels for x in re.split(r",\s*", l.replace("\xa0", " ")) if clean(x)]
    parts = [x for x in parts if not GENERIC.match(x)]
    joined = " | ".join(parts)
    score = collections.Counter()
    for cat, lre, tre in COMPILED:
        if any(lre.search(p) for p in parts):
            score[cat] += 3
        if tre and tre.search(title):
            score[cat] += 2
    # the source site decides only when the post has no topic of its own (MacRumors is always Apple)
    src = SOURCE_DEFAULT.get(source)
    if src and (source == "macrumors" or not +score):
        score[src] += 2
    # "DIY Hacks" from Hackaday's own tags only when the post is from Hackaday or has no better topic
    for child, parent in PARENT.items():
        if score[child] and parent in ("Apple",):
            score[parent] = max(score[parent], 2)
    chosen = sorted((c for c in score if score[c] > 0), key=lambda c: (-score[c], ORDER.index(c)))[:MAX]
    if not chosen:
        chosen = [FALLBACK]
    return sorted(chosen, key=str.casefold), joined


def label_url(name):
    return "/search/label/%s/" % name


def main():
    apply = "--apply" in sys.argv
    posts = []
    for dp, _, fs in os.walk(P("content", "posts")):
        for fn in fs:
            if not fn.endswith(".html") or fn.startswith("_index"):
                continue
            path = os.path.join(dp, fn)
            text = open(path, encoding="utf-8").read()
            m = FM_RE.match(text)
            fm = m.group(2)
            lm = re.search(r"^labels: (\[.*\])$", fm, re.M)
            old = json.loads(lm.group(1)) if lm else []
            tm = re.search(r"^title: (.*)$", fm, re.M)
            title = json.loads(tm.group(1)) if tm and tm.group(1).startswith('"') else (tm.group(1) if tm else "")
            new, _ = categorize(old, title, source_of(text))
            posts.append((path, text, m, old, new, title))

    newc = collections.Counter(l for p in posts for l in p[4])
    print("posts:", len(posts), "| old labels:", len({l for p in posts for l in p[3]}), "| new labels:", len(newc))
    for k, v in sorted(newc.items(), key=lambda kv: -kv[1]):
        print(f"  {k:24s} {v}")
    print("labels per post:", collections.Counter(len(p[4]) for p in posts))
    if "--samples" in sys.argv:
        import random
        random.seed(7)
        for p in random.sample(posts, 40):
            print(f"- {p[5][:90]}\n    old: {', '.join(p[3])[:120]}\n    new: {', '.join(p[4])}")
    if not apply:
        return

    # 1. posts
    for path, text, m, old, new, _ in posts:
        fm = m.group(2)
        line = "labels: " + json.dumps(new, ensure_ascii=False)
        fm = re.sub(r"^labels: \[.*\]$", line, fm, flags=re.M) if re.search(r"^labels: ", fm, re.M) else fm.replace("\nauthor:", "\n" + line + "\nauthor:", 1)
        out = m.group(1) + fm + m.group(3) + text[m.end():]
        if out != text:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(out)

    # 2. label pages: one per category
    base = P("content", "search", "label")
    for d in os.listdir(base):
        if d != "_index.md":
            shutil.rmtree(os.path.join(base, d))
    for name in newc:
        d = os.path.join(base, hashlib.md5(name.encode("utf-8")).hexdigest()[:12])
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "_index.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write("---\ntitle: %s\nlabel: %s\nurl: %s\ntype: label\nlayout: label\n---\n"
                    % (json.dumps(name), json.dumps(name), json.dumps(label_url(name))))

    # 3. label data
    with open(P("data", "labels.json"), "w", encoding="utf-8") as f:
        json.dump({k: {"u": urllib.parse.quote(label_url(k), safe="/"), "c": v} for k, v in newc.items()}, f, ensure_ascii=False, separators=(",", ":"))
    with open(P("data", "labelnames.json"), "w", encoding="utf-8") as f:
        json.dump(sorted(newc, key=str.casefold), f, ensure_ascii=False)

    # 4. old label -> best new category page (the 404 page redirects there)
    moved = collections.defaultdict(collections.Counter)
    for _, _, _, old, new, _ in posts:
        for o in old:
            moved[o].update(new)
    redir = {}
    for o, cnt in moved.items():
        if o in newc:
            continue
        target = cnt.most_common(1)[0][0] if cnt else FALLBACK
        # generic tags (TechUpdate, News, Featured...) covered every topic: send them to the home page
        redir[o] = "/" if all(GENERIC.match(clean(x)) for x in re.split(r",\s*", o.replace("\xa0", " ")) if clean(x)) else urllib.parse.quote(label_url(target), safe="/")
        if o.strip() != o:
            redir.setdefault(o.strip(), redir[o])
    with open(P("static", "label-redirects.json"), "w", encoding="utf-8") as f:
        json.dump(redir, f, ensure_ascii=False, separators=(",", ":"))

    # 5. url-map.csv: old label URLs now redirect
    rows = open(P("url-map.csv"), encoding="utf-8").read().splitlines()
    out = []
    for r in rows:
        if r.endswith(",label"):
            continue
        out.append(r)
    import csv, io
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    for o in sorted(moved):
        old_url = "https://blog.dynasage.com/search/label/" + urllib.parse.quote(o, safe="")
        if o in newc:
            w.writerow([old_url, urllib.parse.quote(label_url(o), safe="/"), "200", "label"])
        else:
            w.writerow([old_url, redir[o], "404->js-redirect", "label"])
    with open(P("url-map.csv"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n" + buf.getvalue())
    print("applied:", len(posts), "posts,", len(newc), "label pages,", len(redir), "old-label redirects")


if __name__ == "__main__":
    main()
