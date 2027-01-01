"""Open-source apps straight from GitHub: the main source of the "apps" posts (used by run.py).

GitHub's own Trending page is no use here, nearly everything on it is for programmers. So GitHub's
search is asked, topic by topic (config.json "github"), for new projects and for little-known older
ones, and a project becomes a story only if an ordinary reader can install it and trust it:
  - it has a ready-made installer for a phone or computer our readers use, or an official store page
  - it is really open source, still worked on, and described in English
  - it is in an official store, or at least two months old with signs of real use. Stars alone prove
    nothing, they can be bought: of 548 projects found on 1 January 2027, 69 had over 300 stars and
    not one fork, nearly all of them made on two days in December and named after paid music programs
Then the AI picks the ones worth a post, as it does with the stories from the feeds.
"""
import html
import json
import re
import urllib.error
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

URL = "https://github.com/search"   # stands for this source wherever a feed's address is kept
DEFAULTS = {
    "on": True, "min_stars": 200, "min_age_days": 60, "platforms": ["android", "windows", "browser"],
    "topics": ["topic:android-app", "topic:windows-app", "topic:fdroid", "topic:desktop-app", "language:Kotlin",
               "topic:offline", "topic:flutter", "topic:windows", "topic:privacy", "topic:tauri", "topic:android",
               "topic:text-to-speech", "topic:material-you", "topic:electron", "topic:browser-extension",
               "topic:speech-to-text", "topic:local-first", "topic:windows-11", "topic:local-ai", "topic:productivity"]}
NEW_DAYS = 240        # "new" projects are younger than this; the older ones are searched separately
OLD_STARS = 500       # an older project needs this many stars to be worth a look
QUIET_DAYS = 90       # no change for longer than this: given up
RELEASE_DAYS = 365    # the installer is not older than this
TOPICS_PER_RUN = 3    # each asked twice (new, older): 6 of the 30 searches a minute GitHub allows
FOUND_DAYS = 60       # a good app nobody has written about yet stays good this long
FEW = 100             # users or downloads in a store: with fewer, being in the store proves nothing
VOTES = 50            # an average of fewer ratings says little (Anx Reader: 2.5 of 5 in the App Store, from ten people)
ENOUGH = 60           # good apps waiting for their turn (two weeks of posts): with that many only FEW_NEW are read each time
FEW_NEW = 10
KEEP = 100            # good apps kept waiting at most, the best ones
KIND_REST = 14        # days before another app of the same kind goes to the front of the line again

# an in-app purchase that is only a present for the makers ("LocalSend Donation")
GIFT = re.compile(r"(?i)\b(?:donat(?:e|ions?)|tips?|coffee)\b")
# and one that is the app itself: free to download, but it stops without it (Anx Reader: after seven days)
WHOLE = re.compile(r"(?i)\b(?:full (?:access|version|app|unlock)|unlock (?:the )?app|activation)\b")
# file names of ready-made installers
INSTALLERS = (("android", re.compile(r"(?i)\.apk$")),
              ("windows", re.compile(r"(?i)\.(?:exe|msi|msix|msixbundle|appinstaller)$|\bwin(?:dows|32|64)?\b.*\.zip$")),
              ("browser", re.compile(r"(?i)\.(?:crx|xpi)$")),
              ("mac", re.compile(r"(?i)\.(?:dmg|pkg)$")),
              ("linux", re.compile(r"(?i)\.(?:appimage|deb|rpm|flatpak|snap)$")))
NOT_THIS = re.compile(r"(?:^|[-. ])(?:cli|server|debug|symbols?|pdb|headless|daemon|unsigned|wear(?:os)?|watch|tv|automotive|"
                      r"test|androidtest|source|src|updater?|sdk|nightly|canary)(?:[-. ]|$)")
PLATFORM_NAMES = {"android": "Android", "windows": "Windows", "browser": "Browser", "mac": "Mac", "linux": "Linux",
                  "iphone": "iPhone"}
# official stores: address, name, the platform it is for. Best for our readers first.
STORES = (("play.google.com/store/apps/details", "Google Play", "android"),
          ("apps.microsoft.com/", "Microsoft Store", "windows"),
          ("f-droid.org/", "F-Droid", "android"),
          ("chromewebstore.google.com/", "Chrome Web Store", "browser"),
          ("addons.mozilla.org/", "Firefox Add-ons", "browser"),
          ("?mt=12", "Mac App Store", "mac"),       # so Apple itself marks the address of an app that is for Macs only (own_stores)
          ("apps.apple.com/", "App Store", "iphone"),
          ("flathub.org/", "Flathub", "linux"))
STORE_LINK = re.compile(r"""(?i)https?://(?:play\.google\.com/store/apps/details\?id=[\w.]+|"""
                        r"""apps\.microsoft\.com/(?:store/)?detail/[\w/-]+|f-droid\.org/(?:[a-z]{2}(?:[_-][a-z]+)?/)?packages/[\w.]+|"""
                        r"""chromewebstore\.google\.com/detail/[\w/%-]+|addons\.mozilla\.org/[\w/%-]*addon/[\w%-]+|"""
                        r"""apps\.apple\.com/[\w/%-]*/id\d+|flathub\.org/(?:[a-z]{2}/)?apps/[\w.-]+)""")
# Microsoft's older addresses of the same store page, turned into the present one
OLD_MS = re.compile(r"(?i)(?:https?://(?:www\.)?microsoft\.com/(?:[a-z]{2}-[a-z]{2}/)?(?:store/)?(?:p/[\w%-]+|apps(?:/[\w%-]+)?|productid)/|"
                    r"ms-windows-store://pdp/?\?productid=|https?://get\.microsoft\.com/installer/download/)(9[a-z0-9]{11}|xp[a-z0-9]{12})\b")
OLD_CHROME = re.compile(r"(?i)https?://chrome\.google\.com/webstore/detail/(?:[\w%-]+/)?([a-p]{32})\b")
MOZILLA = re.compile(r"addons\.mozilla\.org/(?:[\w%-]+/)*?addon/([\w%-]+)")
# Made for programmers or tinkerers, whatever the rest of the description says
NOT_READERS = re.compile(
    r"(?i)\b(sdks?|librar(?:y|ies)|framework|boilerplate|starter[- ]?(?:kit|template)|templates?|code ?gen\w*|compiler|"
    r"mcp|cli|command[- ]line|terminal|tui|ssh client|devtools?|devops|kubernetes|k8s|docker(?:-compose)?|self[- ]?hosted|"
    r"agentic|(?:coding|ai|claude|codex) agents?|agent skills?|claude code|codex|cursor|copilot|vscode|neovim|jetbrains|"
    r"xcode|gradle|npm|homebrew|api client|sql|database client|debugger|decompil\w*|reverse[- ]engineer\w*|pentest\w*|"
    r"awesome[- ]\w+|curated list|tutorials?|leetcode|benchmark|dataset|firmware|esp32|arduino|homelab|"
    r"home ?assistant|magisk|kernelsu|xposed|lsposed|root(?:ed)? (?:android|device|access|only)|requires root|"
    r"trollstore|jailbr\w+|sideload\w*|recompilation|emulator|v2ray|clash|mihomo|xray|proxy client)\b")
# Changed copies of other companies' apps, and ways to get paid things for nothing: never, open source or not
COPIES = re.compile(
    r"(?i)\b(patched|modded|modified (?:apk|version|client|instagram|whatsapp|spotify|youtube)|(?:re)?vanced|crack(?:ed|s)?|"
    r"pirac\w+|pirated?|warez|torrents?|iptv|m3u8?|unlock\w* (?:all |the )*(?:premium|pro|paid)|"
    r"bypass\w* (?:the )?(?:paywalls?|drm|licen[cs]\w+|subscriptions?)|"
    r"(?:watch|stream|streaming|download|read)\w* (?:\w+ ){0,3}(?:movies|tv shows|anime|series|manga|episodes))\b")
PATCHED = re.compile(r"(?i)\b(?:patch(?:es|ed|ing)?|modif(?:y|ies|ied)|repackag\w+)\b[^.\n]{0,60}\b(?:official|original|stock|instagram|whatsapp|youtube|"
                     r"spotify|facebook|tiktok|twitter|snapchat|telegram)\b[^.\n]{0,40}\b(?:app|apk|client)\b")
ADULT = re.compile(r"(?i)\b(nsfw|e?-?hentai|nhentai|porn\w*|doujin\w*|jm ?comic\w*|xxx|erotic\w*|onlyfans|rule ?34)\b")
VERY_ADULT = re.compile(r"(?i)\b(hentai|nhentai|porn(?:hub)?|doujin\w*)\b")   # also counts when only the page says it
# A page that tells people to switch their protection off is not recommended to anyone
UNSAFE = re.compile(
    r"(?i)(?:disable|turn(?:ing)? off|switch off|deactivate|pause)\s+(?:your |the |any |windows |microsoft )*"
    r"(?:anti-?virus|defender|play protect|real-?time protection|smartscreen)|"
    r"add (?:it |the \w+ )?to (?:your |the )?(?:anti-?virus|defender)\w* (?:exclusions?|exceptions?|whitelist)|"
    r"(?:archive|zip|rar) password\s*[:=]")
# Words of nearly every English sentence and hardly any other language. Of 96 project pages the English ones had
# at least 7 of them in 100 words, the others 1 ("for" is Danish too, "to" Polish: so three different ones)
ENGLISH = re.compile(r"(?i)\b(?:the|and|to|for|with|your|you|this|that|from|can|by|are|it|when|all)\b")
# Names of projects that say nothing: "stratumauth/app" is known by its owner
NO_NAME = {"app", "apps", "android", "androidapp", "application", "client", "desktop", "mobile", "web", "website", "main", "windows",
           "extension", "browser", "browserextension", "software", "project", "code", "source", "release"}
BADGE = re.compile(r"(?i)badge|shields\.io|contrib\.rocks|star-history|trendshift|weblate|crowdin|liberapay|ko-?fi|buymeacoffee|"
                   r"paypal|donat|sponsor|get[- _]?it[- _]?on|google[- _]?play|play[- _]?store|f-?droid\.(?:png|svg)|app[- _]?store|producthunt|"
                   r"\.svg(?:$|\?)|\.gif(?:$|\?)|avatars\.githubusercontent|flagcdn|visitor|hits\.")


def settings(cfg):
    """config.json "github" over the defaults."""
    return dict(DEFAULTS, **{k: v for k, v in (cfg.get("github") or {}).items() if v not in (None, "")})


def feed(cfg, pillars):
    """This source as a feed like the others, or None when it is off (or no kind of post uses it)."""
    use = [p for p in ("apps", "ai") if p in pillars]
    if not settings(cfg)["on"] or not use:
        return None
    return {"name": "GitHub", "url": URL, "enabled": True, "reuse_allowed": True, "labels": ["Open Source"], "pillars": use}


def when(s):
    try:
        return datetime.fromisoformat((s or "").replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError:
        return None


def flat(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower().replace("+", "plus"))


def known(state, key, today):
    """Judged before? A project that was only too new (or not finished) is looked at again when its day comes."""
    old = state["processed"].get(key)
    if old and old.get("again") and old["again"] <= today:
        del state["processed"][key]
        return False
    return bool(old) or key in state.get("screen", {})


# ----------------------------------------------------------------------------- finding
def search(cfg, state, now, api):
    """Projects from the next few topics, new and older ones mixed. Every search moves on to the next page
    once all topics have had their turn, so the same first hundred does not come back for ever."""
    s, turn = settings(cfg), state.setdefault("finds", {}).get("turn", 0)
    topics = [str(t).strip() for t in s["topics"] if str(t).strip()]
    if not topics:
        return [], []

    def day(n):
        return (now - timedelta(days=n)).date().isoformat()
    lists, errors = [], []
    for k in range(min(TOPICS_PER_RUN, len(topics))):
        topic, page = topics[(turn + k) % len(topics)], (turn + k) // len(topics)
        for age, least, pages in (("created:>=" + day(NEW_DAYS), int(s["min_stars"]), 3),
                                  ("created:<" + day(NEW_DAYS), max(OLD_STARS, int(s["min_stars"])), 10)):
            q = "%s %s stars:%d..%d pushed:>=%s archived:false" % (topic, age, least, int(cfg.get("max_stars", 10000)), day(QUIET_DAYS))
            try:
                got = api("/search/repositories?per_page=100&sort=stars&order=desc&page=%d&q=%s"
                          % (page % pages + 1, urllib.parse.quote(q)))
                lists.append(got.get("items") or [])
            except Exception as e:
                errors.append("GitHub, %s: %s" % (topic, str(e)[:80]))
    state["finds"]["turn"] = (turn + TOPICS_PER_RUN) % (len(topics) * 30)
    out, seen = [], set()
    for i in range(max((len(x) for x in lists), default=0)):
        for x in lists:
            if i < len(x) and x[i]["full_name"] not in seen:
                seen.add(x[i]["full_name"])
                out.append(x[i])
    return out, errors


def first_look(r, cfg, now, blocked):
    """"" if the search result alone gives no reason to leave the project out, else the reason.
    blocked(text): the never-post pattern it matches, or ""."""
    s, stars = settings(cfg), r.get("stargazers_count") or 0
    allow = {a.strip().lower() for a in cfg.get("tool_allowlist", []) if a.strip()}
    big = r["full_name"].lower() in allow
    words = "%s %s %s" % (r["name"].replace("-", " ").replace("_", " "), r.get("description") or "", " ".join(r.get("topics") or []).replace("-", " "))
    if r.get("archived") or r.get("disabled") or r.get("fork") or r.get("is_template"):
        return "archived, a copy or a template"
    if (r.get("license") or {}).get("spdx_id") in (None, "", "NOASSERTION"):
        return "no open-source license"
    if stars < int(s["min_stars"]) or (stars > int(cfg.get("max_stars", 10000)) and not big):
        return "%d stars" % stars
    if not when(r.get("pushed_at")) or now - when(r["pushed_at"]) > timedelta(days=QUIET_DAYS):
        return "no commit in 3 months"
    if (r.get("forks_count") or 0) < max(3, stars / 100):
        return "%d stars but %d forks: the stars look bought" % (stars, r.get("forks_count") or 0)
    text = r.get("description") or ""
    letters = re.findall(r"[^\W\d_]", text)
    if len(letters) < 12 or sum(c > "\u024f" for c in letters) > 0.2 * len(letters):
        return "no English description"
    hit = blocked(words)
    if hit:
        return "never: " + hit
    for pattern, why in ((ADULT, "for adults"), (COPIES, "a changed copy or piracy"), (NOT_READERS, "for programmers")):
        m = pattern.search(words)
        if m:
            return "%s: %s" % (why, m.group(0).lower())
    return ""


# ----------------------------------------------------------------------------- checking
def readable(readme):
    """A README's words, line by line, without its commands, pictures and badges. Short headings and the
    rows of tables stay: in a README that is often where the features are."""
    s = re.sub(r"(?is)<(pre|svg|script|style|math)\b.*?</\1>", " ", readme)
    s = re.sub(r"(?i)</t[dh]>", " \x1f", s)
    s = re.sub(r"(?i)</?(?:p|h\d|li|tr|div|br|table|ul|ol|blockquote|details|summary|hr)\b[^>]*>", "\n", s)
    s = html.unescape(re.sub(r"(?s)<[^>]+>", "", s))
    lines = (re.sub(r"\s+", " ", x.replace("\x1f", " | ")).strip(" |") for x in s.split("\n"))
    return "\n".join(x for x in lines if len(re.findall(r"\w", x)) > 1)


def installers(files, name=""):
    """{platform: the file an ordinary reader should take} of a release that has many: the normal installer of
    the app itself (`name`) for the usual phone, PC or Mac (since 2020 those with Apple's own chip), never the command-line
    version or a test build."""
    out = {}
    for kind, pattern in INSTALLERS:
        best = None
        for file in files:
            n = file.replace("_", "-").lower()
            if not pattern.search(n) or NOT_THIS.search(n) or re.search(r"(?:msvc|gnu)\.zip$", n):   # a programmer's build
                continue
            old = bool(re.search(r"x86(?!-64)|i[36]86|ia32|win32|armeabi|armhf|armv[67]|v7a", n))
            other = bool(re.search(r"arm64|aarch64", n)) if kind == "windows" else bool(re.search(r"x86|x64", n)) if kind == "android" else False
            points = (4 * bool(re.search(r"setup|install", n)) + 3 * ("universal" in n) - 4 * old - 5 * other
                      - 3 * n.endswith(".zip") - 2 * ("portable" in n) + 6 * bool(name and flat(name) in flat(file))
                      + (kind == "android" and "arm64" in n) + 2 * (kind == "mac" and bool(re.search(r"arm64|aarch64|apple|silicon", n))), -len(file))
            if best is None or points > best[0]:
                best = (points, file)
        if best:
            out[kind] = best[1]
    return out


def store_of(url):
    return next(((n, p) for a, n, p in STORES if a in url), None)


def page_title(body):
    m = re.search(r"(?is)<title[^>]*>(.*?)</title>", body or "")
    return re.sub(r"\s+", " ", html.unescape(m.group(1))).strip() if m else ""


def called(repo):
    """The project's own name, or its owner's if the project is only called "app"."""
    owner, name = repo.split("/")
    return owner if flat(name) in NO_NAME else name


def store_page(url, page):
    """(what the store says about the app, the app's title there). Apple and Mozilla have an interface for programs like
    this one; the other stores are read as pages."""
    d = apple(url, page) if "apps.apple.com" in url else {}
    if d:
        return json.dumps(d), d.get("trackName") or ""
    m = MOZILLA.search(url)
    if not m:
        body = page(url)
        return body, page_title(body)
    body = page("https://addons.mozilla.org/api/v5/addons/addon/%s/" % m.group(1))
    try:
        return body, said(json.loads(body)["name"])
    except (ValueError, KeyError, TypeError):
        return "", ""


def said(x):
    """A text of Mozilla's in English, or in the language it has."""
    return (x.get("en-US") or next((v for k, v in x.items() if v and k != "_default"), "")) if isinstance(x, dict) else x or ""


def own_stores(text, names, page):
    """[(address, title)] of the project's own pages in official stores, best first. A README also links other
    people's apps, so the page has to exist and carry this app's name, in its address or its title."""
    out = []
    text = OLD_CHROME.sub(r"https://chromewebstore.google.com/detail/\1", OLD_MS.sub(r"https://apps.microsoft.com/detail/\1 ", text))
    for u in dict.fromkeys(html.unescape(u).rstrip(".") for u in STORE_LINK.findall(text)):
        u += "?mt=12" if "apps.apple.com" in u and apple(u, page).get("kind") == "mac-software" else ""
        name = store_of(u)
        if not name or any(name[0] == store_of(o)[0] for o, _ in out):
            continue
        body, title = store_page(u, page)
        t = flat(re.split(r"\s[-|]\s|\u2013|\u2014", title)[0])
        ident = flat(re.split(r"details\?id=|/(?:detail|packages|addon|app|apps)/", u)[-1])   # not "store/apps", the same for all
        if body and any(n in ident or (t and (n in t or (len(t) >= 4 and t in n))) for n in names if len(n) >= 3):
            out.append((u, title))
    order = [a for a, _, _ in STORES]
    return sorted(out, key=lambda x: next(i for i, a in enumerate(order) if a in x[0]))


def own_pages(site, readme, own):
    """The pages for phones and for downloads on the app's own website that its README or its first page links to, at most 3."""
    host = re.sub(r"(?i)^https?://(?:www\.)?|[/?#:].*$", "", site).lower()
    if not host or "github.com" in host or store_of(site):
        return []
    there = r"(?:[\w-]+/)?(?:ios|iphone|android|mobile|downloads?|get|install)/?"
    found = re.findall(r"(?i)https?://(?:www\.)?%s/%s(?=[\s\"')\]>?#]|$)" % (re.escape(host), there), readme + "\n" + own)
    found += ["https://%s/%s" % (host, x) for x in re.findall(r"""(?i)href=["']/(%s)["'?#]""" % there, own)]
    return list({u.rstrip("/").lower(): u for u in reversed(found)}.values())[::-1][:3]


def amount(s):
    """"10K+", "1,234" -> 10000, 1234"""
    m = re.match(r"([\d.,]+)([KMB]?)", s or "")
    return int(float(m.group(1).replace(",", "")) * {"": 1, "K": 1e3, "M": 1e6, "B": 1e9}[m.group(2)]) if m else 0


def rated(stars, votes):
    """What people in a store think of the app, and how many they are. Nothing if they are too few."""
    return {"rating": "%.1f" % float(stars or 0), "votes": "{:,}".format(amount(votes))} if amount(votes) >= VOTES else {}


def sold(body):
    """What an app sells inside itself, as its page in the App Store lists it: ["Permanent Full Access Rs 499"], [] for nothing,
    None if this is no such page."""
    if '"$kind":"Annotation"' not in body:
        return None
    m, things = re.search(r'"title":"In-App Purchases","summary":"[^"]*","items":', body), {}
    if not m:
        return []
    try:
        for x in json.JSONDecoder().raw_decode(body, m.end())[0]:
            name, price = (re.sub(r"\s+", " ", (x.get(k) or "").replace("\u20b9", "Rs ")).strip() for k in ("leadingText", "trailingText"))
            if name and price:
                things.setdefault(name, []).append(price)
    except (ValueError, AttributeError, TypeError):
        pass
    return ["%s %s" % (name, " or ".join(dict.fromkeys(p))) for name, p in things.items()] or ["something without a name"]


def shop_facts(url, page):
    """store_facts of a store page. What an app in the App Store sells inside itself stands only on the page for people
    (Anx Reader, 1 January 2027: free to download, full access Rs 499), first as readers in India see it."""
    out = store_facts(url, store_page(url, page)[0])
    m = re.search(r"apps\.apple\.com/.*?/id(\d+)", url)
    if m:
        sells = sold(page("https://apps.apple.com/in/app/id%s%s" % (m.group(1), "?mt=12" if url.endswith("?mt=12") else "")))
        sells = sold(page(url)) if sells is None else sells
        out.update(buys=None if sells is None else bool(sells), sold=sells or [], whole=any(WHOLE.search(x) for x in sells or []))
    return out


def store_facts(url, body):
    """What an official store's own page says about the app: {"paid", "ads", "buys", "downloads", "rating", "votes", "text"},
    only what is really there. A GitHub project can be free there and cost money in a store."""
    out, words = {}, ""
    if "play.google.com" in url:
        price = re.search(r"""itemprop="price" content="([^"]*)\"""", body)
        out.update(paid=bool(price and re.search(r"[1-9]", price.group(1))), ads=">Contains ads<" in body, buys=">In-app purchases<" in body)
        m = re.search(r">([\d.,]+[KMB]?\+)</div><div[^>]*>Downloads", body)
        if m:
            out["downloads"] = m.group(1)
        # with the number of reviews: an app without a rating of its own has the ones of similar apps further down its page
        m = re.search(r"(?s)Rated (\d\.\d) stars out of five(?:(?!Rated \d).){0,300}?>([\d.,]+[KMB]?) reviews?<", body)
        out.update(rated(*m.groups()) if m else {})
        m = re.search(r"""(?is)data-g-id="description"[^>]*>(.*?)</div>""", body)
        words = m.group(1) if m else ""
    elif "apps.microsoft.com" in url:
        price = re.search(r"""\"@type":\s*"Offer",\s*"price":\s*"?([\d.]+)""", body) or re.search(r"""\"price":\s*"?([\d.]+)""", body)
        out.update(paid=bool(price and float(price.group(1)) > 0), buys=bool(re.search(r"""\"hasInAppPurchases":\s*true""", body)))
        m = re.search(r"""\"description":("(?:[^"\\]|\\.){80,}")""", body)
        try:
            words = json.loads(m.group(1)) if m else ""
        except ValueError:
            pass
    elif "chromewebstore.google.com" in url:
        out["buys"] = bool(re.search(r"(?i)>\s*(?:offers )?in-app purchases\s*<", body))
        m = re.search(r">([\d,.]+[KM]?\+?)\s*(?:</span>\s*<span[^>]*>)?\s*users<", body)
        if m:
            out["users"] = m.group(1)
        m, n = re.search(r"Average rating (\d\.\d) out of 5", body), re.search(r">([\d,.]+K?) ratings?<", body)
        out.update(rated(m.group(1), n.group(1)) if m and n else {})
        m = re.search(r"(?s)>Overview(?=<)(.*?)</section>", body)
        words = m.group(1) if m else ""
    elif "addons.mozilla.org" in url:
        try:
            d = json.loads(body)
        except ValueError:
            d = {}
        out.update(paid=bool(d.get("requires_payment")), users="{:,}".format(d.get("average_daily_users") or 0))
        out.update(rated((d.get("ratings") or {}).get("average"), str((d.get("ratings") or {}).get("count") or 0)))
        words = said(d.get("description")) or said(d.get("summary"))
    elif "apps.apple.com" in url:
        try:
            d = json.loads(body)
        except ValueError:      # Apple's interface did not answer: what its page says of the price is not sure
            d = {}
        if "price" in d:
            out["paid"] = bool(d["price"])
        out.update(rated(d.get("averageUserRating"), str(d.get("userRatingCount") or 0)))
        words = html.escape(d.get("description") or "")
    elif "f-droid.org" in url:
        m = re.search(r"""(?is)<div class="package-description"[^>]*>(.*?)</div>""", body)
        words = m.group(1) if m else ""
        if m:       # F-Droid marks the apps that show ads or follow what people do, and says how: "Promote paid version on Google Play."
            block = re.search(r"""(?s)class="package-anti-features".*?</ul>""", body)
            marks = dict(re.findall(r"""(?s)Anti-Features/#(\w+)".*?class="anti-feature-text">(.*?)</div>""", block.group(0) if block else ""))
            out.update(ads="Ads" in marks, tracks="Tracking" in marks)
            if out["ads"] or out["tracks"]:
                notes = [[x.strip() for x in readable(marks[k]).split("\n") if x.strip()] for k in ("Ads", "Tracking") if k in marks]
                out["how"] = " ".join(": ".join(x) for x in notes)
    out["text"] = readable(re.sub(r"\n", "<br>", words))[:4000]
    return out


def file_names(files):
    """The app's name as its installers carry it: "LocalSR-v0.8.3-Windows.exe" -> LocalSR, never a word like "app"."""
    out = [re.split(r"(?i)[-_ .]v?\d|[-_ .](?:setup|installer|windows|win|macos|linux|android|x64|arm64)\b|\.\w+$", f)[0] for f in files]
    return [t for t in out if re.search(r"[A-Z]", t) and flat(t) not in NO_NAME]


def name_of(repo_name, titles, head, files, text):
    """The app's name as people write it. From its store pages or the README's heading: first the one that is the
    project's name, then one that contains it ("Text Grab Extension") or is part of it ("LICENSE" or a slogan is
    neither). A different name counts if the store page and the heading agree on it, or if the installer carries it
    and the page keeps using it (local-upscale is called LocalSR)."""
    def clean(t):
        t = re.split(r"\s[-|·]\s|:\s|\u2013|\u2014|\s\(", t or "")[0]
        t = re.sub(r"(?i)\s+(?:for|on) (?:android|windows|mac|macos|linux|desktop)$", "", re.sub(r"[^\w\s.+&'!-]", "", t).strip())
        return t if 2 <= len(t) <= 30 and t.isascii() and "_" not in t and flat(t) else ""
    base, shop, head = flat(repo_name), [t for t in map(clean, titles) if t], clean(head)
    good = shop + [head] * bool(head)
    name = next((t for t in good if flat(t) == base), "") or next((t for t in good if flat(t) in base or base in flat(t)), "")
    if not name and head:
        name = next((t for t in shop if flat(t) in flat(head) or flat(head) in flat(t)), "")
    if not name:
        def said(t):
            return len(re.findall(r"(?<!\w)%s(?!\w)" % re.escape(t), text))
        name = next((t for t in file_names(files) if said(t) >= 5 and said(t) > said(repo_name)), "")
    repo_name = name or re.sub(r"[-_]+", " ", repo_name).strip()
    if repo_name.islower():   # "waypoint" in the address, "Waypoint" in every sentence
        seen = [w for w in re.findall(r"(?i)\b%s\b" % re.escape(repo_name), text) if not w.islower() and not w.isupper()]
        if seen:
            repo_name = max(set(seen), key=seen.count)
    return repo_name


def vet(r, cfg, now, api, readme_of, page):
    """(facts, "", "") for a project a reader can install and trust, else (None, reason, day to look again or "").
    r: the project as GitHub's search or /repos gives it; readme_of(repo): its README as HTML; page(url): a
    web page's HTML ("" if it cannot be read)."""
    s, repo = settings(cfg), r["full_name"]

    def again(n):
        return (now + timedelta(days=n)).date().isoformat()
    readme = readme_of(repo)
    text = readable(readme)
    words = re.findall(r"\w+", text)
    sure = [w.lower() for w in ENGLISH.findall(" ".join(words[:600]))]
    if len(words) > 40 and (len(sure) < 0.04 * min(600, len(words)) or len(set(sure)) < 3):
        return None, "its page is not in English", ""
    h = re.search(r"(?is)<h1\b[^>]*>(.*?)</h1>", readme)
    head = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(h.group(1)))).strip() if h else ""
    try:
        rel = [x for x in api("/repos/%s/releases?per_page=10" % repo) if not x.get("draft")]
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        rel = []
    done = [x for x in rel if not x.get("prerelease")]
    last = done[0] if done else None
    ready = installers([a.get("name") or "" for a in (last or {}).get("assets") or []], called(repo))
    names = {flat(t) for t in file_names(ready.values())} | {flat(called(repo)), flat(re.split(r"\s[-:|]\s|:\s|\u2013|\u2014", head)[0])} - {""}
    site = r.get("homepage") or ""   # the app's own website often has the store link its README lacks
    own = page(site) if site.startswith("http") and "github.com/" not in site and not store_of(site) else ""
    for u in own_pages(site, readme, own):   # "Also on iOS" often leads to a page of its own with the store link (Amical)
        own += "\n" + page(u)
    stores = own_stores(" ".join((readme, site, own)), names, page)
    shop = {store_of(u)[0]: shop_facts(u, page) for u, _ in stores}
    for where in list(shop)[:2]:   # what the app does, in the words made for people who install it
        said = shop[where].get("text") or ""
        if len(said) > 200 and said[:120] not in text:
            text += "\n\nFrom its page in %s:\n%s" % (where, said)
    if len(text) < int(cfg.get("min_source_chars", 900)):
        return None, "its page says too little", again(30)
    for pattern, why in ((UNSAFE, "asks people to switch their protection off"), (VERY_ADULT, "for adults"),
                         (PATCHED, "a changed copy of another company's app")):
        if pattern.search(text):
            return None, why, ""
    on = set(ready) | {store_of(u)[1] for u, _ in stores}
    if not on & set(s["platforms"]):
        return None, "nothing to install on " + ", ".join(PLATFORM_NAMES.get(p, p) for p in s["platforms"]), again(30)
    if last and now - when(last["published_at"]) > timedelta(days=RELEASE_DAYS):
        return None, "no release in 12 months", ""
    started = when(r.get("created_at")) or now
    used = sum(a.get("download_count") or 0 for x in rel for a in x.get("assets") or []
               if any(p.search((a.get("name") or "").replace("_", "-")) for _, p in INSTALLERS))
    # an official store has looked at the app, and people use it. A store page with a handful of users proves
    # nothing (Hikaku: 395 stars, 5 users), like none at all: then time and use have to speak for the app
    trusted = {store_of(u)[1] for u, _ in stores
               if amount(shop[store_of(u)[0]].get("downloads") or shop[store_of(u)[0]].get("users") or "100") >= FEW}
    if not trusted & set(s["platforms"]):
        why = "few people have it from a store" if {store_of(u)[1] for u, _ in stores} & set(s["platforms"]) else "in no official store"
        stars = r.get("stargazers_count") or 0
        ready_on = started + timedelta(days=int(s["min_age_days"]))
        if ready_on > now:
            return None, "too new, and " + why, ready_on.date().isoformat()
        if len(done) < 2:
            return None, "one finished version so far, and " + why, again(30)
        if used < max(1000, stars / 2) or (r.get("forks_count") or 0) < stars / 50:
            return None, "%d downloads, %d stars, %d forks: too little sign of real use, and %s" % (
                used, stars, r.get("forks_count") or 0, why), again(30)
    order = list(s["platforms"]) + [p for p in PLATFORM_NAMES if p not in s["platforms"]]
    return {"repo": repo, "url": r.get("html_url") or "https://github.com/" + repo, "stars": r.get("stargazers_count") or 0,
            "license": (r.get("license") or {}).get("spdx_id"), "homepage": r.get("homepage") or "",
            "release": (last or {}).get("published_at", "")[:10], "started": started.date().isoformat(),
            "platforms": sorted(on, key=order.index), "installers": ready, "stores": [u for u, _ in stores], "shop": shop,
            "downloads": used, "text": text, "readme": readme,
            "name": name_of(called(repo), [t for _, t in stores], head, list(ready.values()), text),
            "about": re.sub(r"\s+", " ", r.get("description") or "").strip()}, "", ""


def shop_words(facts):
    """[(store, what its page says about money and use)], e.g. ("Google Play", "10K+ downloads, rated 4.8 of 5 by 654 people")."""
    out = []
    for u in facts["stores"]:
        name = store_of(u)[0]
        f = (facts.get("shop") or {}).get(name) or {}
        out.append((name, ", ".join(x for x in (
            "costs money there" if f.get("paid") else "", f["downloads"] + " downloads" if f.get("downloads") else "",
            f["users"] + " users" if f.get("users") else "",
            "rated %s of 5 by %s people" % (f["rating"], f["votes"]) if f.get("rating") else "",
            "warning: " + f["how"] if f.get("how") else "shows ads" if f.get("ads") else "",
            "has in-app purchases" + (": " + ", ".join(f["sold"][:3]) + " and more" * (len(f["sold"]) > 3) if f.get("sold") else "")
            if f.get("buys") else "") if x)))
    return out


def free_stores(facts):
    """The app's store pages where it costs nothing, neither to download nor to go on using it."""
    shop = facts.get("shop") or {}
    return [u for u in facts["stores"] if not any((shop.get(store_of(u)[0]) or {}).get(k) for k in ("paid", "whole"))]


def free_on(facts):
    """The systems on which people can have the app for nothing, from a store or as a file from its page on GitHub."""
    have = {store_of(u)[1] for u in free_stores(facts)} | set(facts["installers"])
    return [p for p in facts["platforms"] if p in have]


def only_there(facts):
    """The systems of our readers for which the app is not free in an official store, but on its GitHub page."""
    have = {store_of(u)[1] for u in free_stores(facts)}
    return [p for p in ("android", "windows", "browser") if p in facts["installers"] and p not in have]


def story(facts, topics=()):
    """A checked project as a story for the picker, like one from a feed."""
    where = ["%s (%s)" % x if x[1] else x[0] for x in shop_words(facts)]
    brief = "%s app%s, %s GitHub stars, started %s. %s" % (
        "/".join(PLATFORM_NAMES[p] for p in facts["platforms"][:3]), " in " + " and ".join(where[:2]) if where else " (on GitHub only)",
        "{:,}".format(facts["stars"]), facts["started"][:7], re.sub(r"\s+", " ", facts["text"])[:420])
    return {"id": facts["url"], "link": facts["url"], "title": ("%s: %s" % (facts["name"], facts["about"]))[:200],
            "text": facts["text"], "html": "", "image": "", "published": None, "author": facts["repo"].split("/")[0],
            "categories": [t.replace("-", " ") for t in topics], "_brief": brief, "_stores": len(facts["stores"])}


def look(cfg, state, now, today, api, readme_of, page, blocked, posted, limit):
    """New stories from GitHub: ([story], note, problems). A project that fails the checks is marked in state,
    so it is not read again. posted: the projects already written about ("owner/name", lower case)."""
    found, errors = search(cfg, state, now, api)
    todo = [r for r in found if r["full_name"].lower() not in posted and not known(state, r.get("html_url") or "", today)
            and not first_look(r, cfg, now, blocked)][:limit]

    def one(r):
        try:
            return r, vet(r, cfg, now, api, readme_of, page), None
        except Exception as e:   # GitHub did not answer: looked at again when the search brings it back
            return r, None, e
    out, bad = [], []
    with ThreadPoolExecutor(6) as ex:
        for r, got, err in ex.map(one, todo):
            if err:
                bad.append("%s (%s)" % (r["full_name"], str(err)[:60]))
            elif got[0]:
                out.append(story(got[0], r.get("topics") or []))
            else:
                state["processed"][r["html_url"]] = dict({"day": today, "skipped": "github: " + got[1]},
                                                         **({"again": got[2]} if got[2] else {}))
    if bad:
        errors.append("GitHub: %d projects could not be read, such as %s" % (len(bad), bad[0]))
    return out, "GitHub: %d projects read, %d can be recommended" % (len(todo) - len(bad), len(out)), errors


# ----------------------------------------------------------------------------- writing
def links(facts):
    """Where readers get the app, best first: the store pages where it is free (up to two), the page with the
    installers if the app for a phone or PC is only free there, its browser add-on, Apple's stores, then a store
    that charges for it, the project and its own website."""
    main, free, rest = ("android", "windows"), free_stores(facts), only_there(facts)
    get = [facts["url"] + "/releases/latest"]
    out = [u for u in free if store_of(u)[1] in main][:2]
    out += get if set(rest) & set(main) else []
    out += [u for u in free if store_of(u)[1] == "browser"][:1]
    out += get if rest and not set(rest) & set(main) else []
    out += [u for u in facts["stores"] if store_of(u)[1] in ("iphone", "mac")]        # also if it costs money there: the article says so
    out = out or free[:2]
    out += [u for u in facts["stores"] if u not in free and store_of(u)[1] in main][:1]
    out.append(facts["url"])
    site = facts["homepage"]
    if site.startswith("https://") and "github.com" not in site and not store_of(site) and flat(facts["name"]) in flat(site):
        out.append(site)
    return out


def costs(facts):
    """What the writer has to know about money and ads, store by store."""
    shop = {store_of(u)[0]: (facts.get("shop") or {}).get(store_of(u)[0]) or {} for u in facts["stores"]}

    def those(key, value=True):
        return [n for n in shop if shop[n].get(key, 0) is value]
    paid, rest, nothing = those("paid"), only_there(facts), [store_of(u)[0] for u in free_stores(facts)]
    free = ["in " + " and ".join(nothing)] * bool(nothing) + ["from the project's page on GitHub"] * bool(rest)
    whole = [n for n in those("whole") if n not in paid]
    gifts = [n for n in those("buys") if shop[n].get("sold") and all(GIFT.search(x) for x in shop[n]["sold"])]
    buys, hidden = [n for n in those("buys") if n not in gifts + whole], [n for n in those("buys", None) if n not in paid]
    return [x for x in (
        "It costs money in the %s, but the same app is free %s: say both, and call it free only there." % (
            " and the ".join(paid), " and ".join(free)) if paid and free else
        "It costs money in the %s: say so, and do not call the app free." % " and the ".join(paid) if paid else "",
        "In the %s only the download is free, to go on using the app people have to buy it (the price stands above). Say so wherever "
        "you name this store or its system, with the price, and call the app free only %s." % (
            " and the ".join(whole), " and ".join(free) if free else "to download") if whole else "",
        "It sells something inside itself in the %s: tell the reader what, with the price if it stands above, and never call "
        "the app completely free." % " and the ".join(buys) if buys else "",
        "In the %s it only takes donations, nothing in it has to be paid for." % " and the ".join(gifts) if gifts else "",
        "Whether it sells something inside itself in the %s could not be read: call it free to download there, not completely free."
        % " and the ".join(hidden) if hidden else "",
        "It shows ads in the %s: tell the reader." % " and the ".join(n for n in those("ads") if n != "F-Droid") if set(those("ads")) - {"F-Droid"} else
        "" if those("ads") else
        "No ads, by its page in the %s." % " and the ".join(those("ads", False)) if those("ads", False) else "",
        "F-Droid warns of it: \"%s\" Tell the reader what that means." % shop["F-Droid"]["how"] if those("tracks") or "F-Droid" in those("ads") else "",
        "Write \"no ads\", \"no account\" or \"completely free\" only if the source or a line here says so.") if x]


def tell(facts):
    """The checked facts for the writer, in words."""
    rest = only_there(facts)
    files = ", ".join("%s: %s" % (PLATFORM_NAMES[p], facts["installers"][p]) for p in rest)
    shops = [(store_of(u)[1], x) for u, x in zip(facts["stores"], shop_words(facts))]
    where = "; ".join("%s for %s%s" % (n, "browsers" if p == "browser" else PLATFORM_NAMES[p], " (%s)" % w if w else "") for p, (n, w) in shops)
    other = [PLATFORM_NAMES[p] for p in ("windows", "mac", "linux") if p in facts["platforms"] and p not in rest
             and p not in {p for p, _ in shops}]
    paid = [n for n, w in shop_words(facts) if "costs money" in w]
    return "\n".join(x for x in (
        "Name: %s. Open source (%s license), %s GitHub stars, started in %s%s." % (
            facts["name"], facts["license"], "{:,}".format(facts["stars"]), when(facts["started"] + "T00:00:00Z").strftime("%B %Y"),
            ", newest version from " + when(facts["release"] + "T00:00:00Z").strftime("%B %Y") if facts["release"] else ""),
        "Runs on: %s." % ", ".join(PLATFORM_NAMES[p] for p in facts["platforms"]),
        "Official store pages: %s." % where if where else
        "We found no page for it in an official store. Do not write that it is in no store, only where people get it.",
        "No store page found for %s: name no store there, people get it from the app's website or its page on GitHub."
        % " and ".join(other) if where and other else "",
        *costs(facts),
        "For %s people download it %sfrom the project's page on GitHub (newest files: %s). Say so, name the file for "
        "each system, and say that %s may show a warning because it does not come from a store, so it should only be "
        "taken from that page." % (" and ".join(PLATFORM_NAMES[p] for p in rest), "for free " if paid else "", files,
                                   " or ".join(PLATFORM_NAMES[p] for p in rest)) if rest else
        "" if facts["stores"] else "People download it from the project's releases page on GitHub.",
        "If the app, or the part of it the hook is about, needs something people have to bring or pay for (an own AI key, a "
        "subscription, a second device), the article says so, and so do one of the lines 2 to 4 of \"threads_caption\" and one line "
        "of \"instagram_caption\", in plain words such as \"The AI needs your own key\".") if x)


def pictures(facts):
    """The addresses of the README's own pictures (no badges, buttons or animations), in their order."""
    out = []
    for tag in re.findall(r"(?is)<img\b[^>]*>", facts["readme"]):
        m = re.search(r"""(?i)\bsrc\s*=\s*["']([^"']+)["']""", tag)
        real = re.search(r"""(?i)\bdata-canonical-src\s*=\s*["']([^"']+)["']""", tag)
        src = html.unescape((real or m).group(1)) if m else ""
        if not src or BADGE.search(src) or BADGE.search(re.sub(r"""(?is)\b(?:src|style|data-[\w-]+)\s*=\s*["'][^"']*["']""", "", tag)):
            continue
        if src.startswith("/"):
            src = "https://github.com" + src
        elif not src.startswith("http"):   # as the API gives it
            src = "https://github.com/%s/raw/HEAD/%s" % (facts["repo"], urllib.parse.quote(src.lstrip("./"), safe="/%"))
        out.append(re.sub(r"^(https://github\.com/[^/]+/[^/]+)/blob/", r"\1/raw/", src))
    return list(dict.fromkeys(out))


def apple(url, page):
    """What Apple tells programs about an app in the App Store, {} if nothing."""
    m = re.search(r"/id(\d+)", url)
    try:
        return json.loads(page("https://itunes.apple.com/lookup?id=" + m.group(1)))["results"][0]
    except (AttributeError, ValueError, KeyError, IndexError, TypeError):
        return {}


def store_pictures(facts, page):
    """(screens, icons) from the app's store pages, each [(address, page it is on)]."""
    screens, icons = [], []
    for u in facts["stores"]:
        if "apps.apple.com" in u:   # asked for larger than any screen, a picture comes in the size it was uploaded in
            d, full = apple(u, page), lambda x, size: re.sub(r"/\d+x\d+\w*\.\w+$", "/%dx%dbb.png" % (size, size), x)
            icons += [(full(d["artworkUrl512"], 1024), u)] if d.get("artworkUrl512") else []
            screens += [(full(x, 3000), u) for x in d.get("screenshotUrls") or d.get("ipadScreenshotUrls") or []]
            continue
        body = store_page(u, page)[0]
        if "f-droid.org" in u:
            screens += [(x, u) for x in re.findall(r"""https://f-droid\.org/repo/[^"' ]+/phoneScreenshots/[^"' ]+""", body)]
            icons += [(x, u) for x in re.findall(r"""<img class="package-icon" src="(https://[^"]+)""", body)]
        elif "play.google.com" in u:   # =s0 is the size it was uploaded in
            icons += [(x + "=s0", u) for x in re.findall(r"(https://play-lh\.googleusercontent\.com/[\w-]+)=w240-h480", body)][:1]
            screens += [(x + "=s0", u) for x in re.findall(r"(https://play-lh\.googleusercontent\.com/[\w-]+)=w526-h296", body)]
        elif "apps.microsoft.com" in u:
            found = re.findall(r"""https?://store-images\.s-microsoft\.com/image/(?!global\.)[\w.-]+""", body.replace("\\/", "/"))
            screens += [(x, u) for x in dict.fromkeys(found)]
            icons += [(x, u) for x in dict.fromkeys(found)][:2]
        elif "chromewebstore.google.com" in u:
            icons += [(x + "=s0", u) for x in re.findall(r"""property="og:image" content="(https://lh3\.googleusercontent\.com/[\w-]+)""", body)]
            screens += [(x + "=s0", u) for x in re.findall(r"""data-media-url="(https://lh3\.googleusercontent\.com/[\w-]+)" data-is-video="false\"""", body)]
        elif "addons.mozilla.org" in u and body.startswith("{"):
            d = json.loads(body)
            icons += [(x, u) for x in [(d.get("icons") or {}).get("128") or d.get("icon_url")] if x]
            screens += [(x["image_url"], u) for x in d.get("previews") or [] if x.get("image_url")]
    return list(dict.fromkeys(screens)), list(dict.fromkeys(icons))


def screens(facts, page):
    """Pictures that may show the app at work. An app that runs on an iPhone is shown on one (devices.py), so its pictures
    in the App Store come first. Then plain ones: F-Droid's are the app's screens as they are, those on Google Play often
    come with a headline and a drawn phone."""
    shop, _ = store_pictures(facts, page)
    ours = [x for x in shop if "apps.apple.com" in x[1]]
    last = [x for x in shop if "play-lh." in x[0]]
    return ours + [x for x in shop if x not in ours + last] + [(u, facts["url"]) for u in pictures(facts)] + last


def icons(facts, page):
    """The app's own icon: from its store pages, then a picture in the README called icon or logo."""
    _, shop = store_pictures(facts, page)
    return shop + [(u, facts["url"]) for u in pictures(facts) if re.search(r"(?i)icon|logo", u.rsplit("/", 1)[-1])]


NOT_ICONS = re.compile(r"(?i)tray|template|status|menu|mono|tinted|dark|light|outline|foreground|background|favicon|notif|toolbar|"
                       r"taskbar|badge|small|wide|lockscreen|splash|unplated|poster|banner|before|after|setup|installer|social|"
                       r"(?:^|/)(?:tests?|examples?|samples?|demos?|screenshots?|vendor|third[-_]?party|node_modules|integrations?|plugins?)/")


def icon_files(paths, names):
    """The files of a project that look like its app icon in a large size, best first: "src-tauri/icons/icon.png",
    "build/icon.png", "assets/icon-1024x1024.png". names: the app's and the project's name."""
    out, own = [], {flat(n) for n in names if len(flat(n)) >= 3}
    for p in paths:
        folder, _, file = p.rpartition("/")
        m = re.fullmatch(r"(?i)(.+)\.(png|webp|icns)", file)
        if not m or NOT_ICONS.search(p):
            continue
        stem = m.group(1)
        size = re.search(r"(\d{2,4})(?:x\d{2,4})?", stem)   # "128x128@2x" is 256 large, "Square150x150Logo.scale-400" 600
        times = re.search(r"@(\d)x|scale-(\d{3})", stem)
        big = int(size.group(1)) * (1 if not times else int(times.group(1)) if times.group(1) else int(times.group(2)) / 100) if size else 0
        if size and big < 400:
            continue
        word = flat(re.sub(r"(?i)@\dx|scale-\d+|\d+(?:x\d+)?", "", stem))
        if word in ("icon", "appicon") or word in {n + "icon" for n in own}:
            points = 6
        elif word in own or word in ("logo", "applogo", "squarelogo", "maskable", "iconlogo") or word in {n + "logo" for n in own}:
            points = 5
        elif not word and re.search(r"(?i)(?:^|/)(?:app)?icons?(?:\.\w+)?$", folder):   # icons/512x512.png
            points = 4
        else:
            continue
        points += 2 * (big >= 500) - 2 * file.lower().endswith("icns") - max(0, p.count("/") - 4)
        out.append((-points, len(p), p))
    return [p for _, _, p in sorted(out)]


def repo_icons(facts, api):
    """[(address, page)] of the app's icon among the project's own files: Windows apps keep a large one there, the
    Microsoft Store shows a small one. Nothing if GitHub does not answer: a post does not depend on it."""
    try:
        files = api("/repos/%s/git/trees/HEAD?recursive=1" % facts["repo"]).get("tree") or []
    except Exception:
        return []
    names = (facts["name"], called(facts["repo"]))
    return [("https://raw.githubusercontent.com/%s/HEAD/%s" % (facts["repo"], urllib.parse.quote(p)), facts["url"])
            for p in icon_files([f.get("path") or "" for f in files if f.get("type") == "blob"], names)[:5]]
