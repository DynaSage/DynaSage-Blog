#!/usr/bin/env python3
"""Share new posts on Threads, X, Facebook and Instagram through Buffer (replaces Make.com).

.github/workflows/social.yml runs this after every deploy (and so every hour, for retries).
Settings: "social" in automation/config.json (admin -> Automation -> Social posts).
Record:   automation/social.json (accounts, what was sent, failures, views).

One Buffer account per network, each with its own key, saved as a GitHub secret:
  BUFFER_THREADS, BUFFER_X, BUFFER_FACEBOOK, BUFFER_INSTAGRAM

Nothing is sent twice: before every post, Buffer is asked what it already sent to that account
since the article came out (whoever sent it, Make included). If that cannot be read, nothing goes out.
Only articles published after a network was switched on (`since`) and less than MAX_AGE old are sent.

SOCIAL_ACTION: run (default) | check (read the accounts) | draft (save the newest post as a draft in
Buffer, nothing is published) | retry (SOCIAL_POST, SOCIAL_NETWORK: try a failed one again).

social.json and the logs are public: a key or an email address never gets into them.
"""
import base64
import glob
import json
import os
import re
import socket
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

AUTO = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(AUTO)
API = "https://api.buffer.com"
UPLOADS = "https://uploads.buffer.com/uploads"
UA = "Mozilla/5.0 (compatible; DynaSageBlog/1.0; +https://blog.dynasage.com/)"
#        name, secret, Buffer's name for it, longest text
NETS = {"threads": ("Threads", "BUFFER_THREADS", "threads", 500),
        "x": ("X", "BUFFER_X", "twitter", 280),
        "facebook": ("Facebook", "BUFFER_FACEBOOK", "facebook", 5000),
        "instagram": ("Instagram", "BUFFER_INSTAGRAM", "instagram", 2200)}
MAX_AGE = timedelta(hours=24)     # an older article is no longer news: never sent
PAUSE = timedelta(minutes=10)     # between two tries
SETTLE = 20                       # seconds before asking Buffer whether the posts went out
KEEP = 60                         # articles kept in the record
PER_RUN = 5                       # articles in one run
STATS_EVERY = timedelta(hours=20)  # Buffer itself reads the numbers once a day


class SocialError(Exception):
    """A failure whose words are safe to show."""


class Unsure(SocialError):
    """Buffer did not answer: the post may have gone out."""


def now():
    return datetime.now(timezone.utc)


def stamp(t=None):
    return (t or now()).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse(s):
    try:
        t = datetime.fromisoformat(str(s).strip().replace("Z", "+00:00"))
        return t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def load(name, default):
    try:
        with open(os.path.join(AUTO, name), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def key(net):
    return os.environ.get(NETS[net][1], "").strip()


def clean(text):
    """Someone else's error text, made safe for a public file."""
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    for net in NETS:
        if key(net):
            text = text.replace(key(net), "(key)")
    return re.sub(r"[^\s@]+@[^\s@]+\.\w+", "(address)", text)[:180] or "no reason given"


# ----------------------------------------------------------------------------- Buffer
def http(url, data=None, headers=None, timeout=45):
    """(status, body). Raises Unsure when no answer came."""
    req = urllib.request.Request(url, data=data, headers=dict({"User-Agent": UA}, **(headers or {})))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(30 * 1024 * 1024)
    except urllib.error.HTTPError as e:
        return e.code, e.read(100000)
    except (urllib.error.URLError, socket.timeout, OSError) as e:
        raise Unsure("no answer (%s)" % type(e).__name__) from None


def refused(status):
    return {401: "Buffer refused the key: add it again in admin", 403: "the Buffer key has no permission for this",
            429: "Buffer's request limit is reached, trying again later"}.get(status)


def ask(net, query, variables=None):
    status, body = http(API, json.dumps({"query": query, "variables": variables or {}}).encode(),
                        {"Content-Type": "application/json", "Authorization": "Bearer " + key(net)})
    try:
        answer = json.loads(body)
    except ValueError:
        answer = {}
    errors = answer.get("errors") if isinstance(answer, dict) else None
    if errors:
        first = errors[0] if isinstance(errors, list) and errors and isinstance(errors[0], dict) else {}
        code = (first.get("extensions") or {}).get("code")
        if code == "UNAUTHORIZED":
            raise SocialError(refused(401))
        if code == "UNEXPECTED" or status >= 500:
            raise Unsure("Buffer had a problem: " + clean(first.get("message")))
        raise SocialError(refused(status) or "Buffer: " + clean(first.get("message")))
    if status >= 500:
        raise Unsure("Buffer had a problem (HTTP %d)" % status)
    if status != 200 or not isinstance(answer.get("data"), dict):
        raise SocialError(refused(status) or "Buffer answered HTTP %d" % status)
    return answer["data"]


def read_account(net, want=""):
    """The network's account in Buffer: {org, id, name, type, choices}."""
    service, found = NETS[net][2], []
    for org in (ask(net, "query { account { organizations { id } } }").get("account") or {}).get("organizations") or []:
        got = ask(net, "query Q($o: OrganizationId!) { channels(input: {organizationId: $o}) "
                       "{ id name displayName service type isDisconnected isLocked isQueuePaused } }", {"o": org["id"]})
        found += [dict(c, org=org["id"]) for c in got.get("channels") or [] if c.get("service") == service]
    if not found:
        raise SocialError("this Buffer account has no %s connected" % NETS[net][0])
    choices = [{"id": c["id"], "name": c.get("displayName") or c.get("name") or c["id"]} for c in found]
    pick = next((c for c in found if c["id"] == want), found[0] if len(found) == 1 else None)
    if not pick:
        e = SocialError("choose which account to post to")
        e.choices = choices
        raise e
    if pick.get("isDisconnected") or pick.get("isLocked"):
        raise SocialError("%s is disconnected in Buffer: connect it again there" % NETS[net][0])
    return {"org": pick["org"], "id": pick["id"], "name": pick.get("displayName") or pick.get("name") or "",
            "type": pick.get("type") or "", "paused": bool(pick.get("isQueuePaused")), "choices": choices}


def account(state, net, opts, fresh=False):
    """The account to post to: the one on record, else read from Buffer."""
    accounts, want = state.setdefault("accounts", {}), opts.get("channel") or ""
    known = accounts.get(net) or {}
    if not fresh and known.get("ok") and known.get("id") and (not want or want == known["id"]):
        return known
    kept = {k: known[k] for k in ("draft", "stats") if k in known}
    try:
        accounts[net] = dict(kept, ok=True, at=stamp(), **read_account(net, want))
    except SocialError as e:
        accounts[net] = dict(kept, ok=False, at=stamp(), message=str(e))
        if getattr(e, "choices", None):
            accounts[net]["choices"] = e.choices
        raise
    return accounts[net]


def upload(net, acc, picture, name):
    meta = ",".join("%s %s" % (k, base64.b64encode(v.encode()).decode())
                    for k, v in (("filename", name), ("organizationId", acc["org"])))
    status, body = http(UPLOADS, picture, {
        "Authorization": "Bearer " + key(net), "Tus-Resumable": "1.0.0", "Upload-Length": str(len(picture)),
        "Content-Type": "application/offset+octet-stream", "Upload-Metadata": meta}, 90)
    try:
        answer = json.loads(body)
    except ValueError:
        answer = {}
    if status not in (200, 201) or not answer.get("id"):
        raise SocialError("picture upload: " + (refused(status) or clean(answer.get("error") or "HTTP %d" % status)))
    return answer["id"]


def words(text):
    """A caption without its links and spacing, to recognise it again."""
    return re.sub(r"\W+", " ", re.sub(r"https?://\S+", "", text or "")).strip().lower()[:90]


def already_there(net, acc, post, text):
    """The Buffer post that already shares this article, or None."""
    got = ask(net, "query Q($i: PostsInput!) { posts(first: 40, input: $i) { edges { node "
                   "{ id text status externalLink } } } }",
              {"i": {"organizationId": acc["org"], "sort": [{"field": "createdAt", "direction": "desc"}],
                     "filter": {"channelIds": [acc["id"]], "status": ["sent", "sending", "scheduled"],
                                "createdAt": {"start": stamp(post["date"] - timedelta(hours=1))}}}})
    if not isinstance(got.get("posts"), dict):
        raise SocialError("could not read what Buffer already sent")
    mine = words(text)
    for e in got["posts"].get("edges") or []:
        n = e["node"]
        if post["url"] in (n.get("text") or "") or (mine and words(n.get("text")) == mine):
            return n
    return None


def create(net, acc, text, asset, delay=0, draft=False):
    """Hand the post to Buffer. Returns (its id, due time or None)."""
    due = now() + timedelta(minutes=delay) if delay and not draft else None
    post = {"channelId": acc["id"], "text": text, "assets": [{"image": {"id": asset}}] if asset else [],
            # Buffer cannot publish to a personal Instagram profile, only remind its owner
            "schedulingType": "notification" if net == "instagram" and acc.get("type") == "profile" else "automatic",
            "mode": "addToQueue" if draft else "customScheduled" if due else "shareNow"}
    if due:
        post["dueAt"] = stamp(due)
    if draft:
        post["saveToDraft"] = True
    if net == "facebook":
        post["metadata"] = {"facebook": {"type": "post"}}
    if net == "instagram":
        post["metadata"] = {"instagram": {"type": "post", "shouldShareToFeed": True}}
    got = ask(net, "mutation M($i: CreatePostInput!) { createPost(input: $i) { __typename "
                   "... on PostActionSuccess { post { id } } ... on MutationError { message } } }", {"i": post})
    got = got.get("createPost") or {}
    if not (got.get("post") or {}).get("id"):
        kind = Unsure if got.get("__typename") in ("UnexpectedError", "RestProxyError") else SocialError
        raise kind("Buffer: " + clean(got.get("message")))
    return got["post"]["id"], due


# ----------------------------------------------------------------------------- the articles
def base_url():
    with open(os.path.join(ROOT, "hugo.toml"), encoding="utf-8") as f:
        m = re.search(r'(?m)^baseURL\s*=\s*"([^"]+)"', f.read())
    return (m.group(1) if m else "https://blog.dynasage.com/").rstrip("/")


def field(fm, name):
    m = re.search(r"(?m)^%s:[ \t]*(.*)$" % re.escape(name), fm)
    v = m.group(1).strip() if m else ""
    if v[:1] == '"':
        try:
            return str(json.loads(v, strict=False))
        except ValueError:
            return v.strip('"')
    return v[1:-1].replace("''", "'") if len(v) > 1 and v[0] == v[-1] == "'" else v


def read_post(path, base):
    """A published article with its social image, or None."""
    with open(path, encoding="utf-8") as f:
        m = re.match(r"(?s)---\r?\n(.*?)\r?\n---", f.read(20000))
    fm = m.group(1) if m else ""
    date, image = parse(field(fm, "date")), field(fm, "social_image")
    if (not date or date > now() or not image or "true" in (field(fm, "draft"), field(fm, "trashed"))
            or field(fm, "release") not in ("", "published", "noindex")):
        return None
    rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
    url = field(fm, "url") or "/" + rel.split("content/posts/", 1)[1]
    return {"file": rel, "date": date, "title": field(fm, "title"), "url": base + url,
            "image": base + image if image.startswith("/") else image, "auto": field(fm, "automation") == "true",
            "short": field(fm, "social_caption"), "long": field(fm, "instagram_caption")}


def recent_posts():
    """This month's and last month's articles, newest first."""
    t, base = now() + timedelta(hours=6), base_url()   # the folders follow India time
    out = []
    for d in {t.strftime("%Y/%m"), (t.replace(day=1) - timedelta(days=1)).strftime("%Y/%m")}:
        out += [read_post(p, base) for p in glob.glob(os.path.join(ROOT, "content/posts", d, "*"))
                if p.endswith((".html", ".md"))]
    return sorted((p for p in out if p), key=lambda p: p["date"], reverse=True)


def size(net, text):
    """Length as the network counts it: on X a link is 23 and an emoji 2."""
    if net != "x":
        return len(text)
    return sum(2 if ord(c) > 0x10FF else 1 for c in re.sub(r"https?://\S+", "x" * 23, text))


def caption(net, opts, post):
    long = opts.get("caption") == "long" and post["long"]
    text, link = (post["long"] if long else post["short"] or post["title"]).strip(), opts.get("link")
    if link and long:   # the real link is there: no "Link in bio"
        text = re.sub(r"\n{3,}", "\n\n", re.sub(r"(?im)^.*\blink in bio\b.*$", "", text)).strip()
    end, limit = "\n\n" + post["url"] if link else "", NETS[net][3]
    if size(net, text + end) > limit:
        while text and size(net, text + "…" + end) > limit:
            cut = re.sub(r"\s*\S+$", "", text)
            text = cut if cut != text else text[:-1]
        text += "…"
    return text + end


# ----------------------------------------------------------------------------- one run
def options(conf, net):
    d = {"on": False, "caption": "long" if net == "instagram" else "short", "link": net != "instagram", "image": True}
    d.update((conf.get("networks") or {}).get(net) or {})
    if net == "instagram":
        d["image"] = True     # Instagram has no posts without one
    return d


def due_networks(conf, state, post, t):
    """The networks this article still has to go to."""
    since, out = parse(conf.get("since")), []
    if not since or post["date"] < since or t - post["date"] > MAX_AGE:
        return out
    if conf.get("posts") == "auto" and not post["auto"]:
        return out
    for net in NETS:
        o = options(conf, net)
        start = parse(o.get("since"))
        if not o["on"] or not key(net) or not start or post["date"] < start:
            continue
        r = ((state.get("posts") or {}).get(post["file"]) or {}).get(net) or {}
        if not r or (r.get("status") == "failed" and r.get("tries", 1) <= int(conf.get("retries", 3))
                     and t - (parse(r.get("at")) or t - PAUSE) >= PAUSE):
            out.append(net)
    return out


def share(state, conf, post, net, picture):
    """One article to one network. Every outcome is recorded."""
    row = state.setdefault("posts", {}).setdefault(post["file"], {"title": post["title"], "url": post["url"],
                                                                 "at": stamp(post["date"])})
    old, opts = row.get(net) or {}, options(conf, net)
    rec = {"status": "failed", "tries": old.get("tries", 0) + 1, "at": stamp()}
    try:
        acc = account(state, net, opts)
        text = caption(net, opts, post)
        there = already_there(net, acc, post, text)
        if there:
            rec.update(status="sent" if there.get("status") == "sent" else "sending", id=there["id"])
            if there.get("externalLink"):
                rec["link"] = there["externalLink"]
        else:
            asset = None
            if opts["image"]:
                asset = upload(net, acc, picture(), os.path.basename(post["file"]).rsplit(".", 1)[0] + ".jpg")
            rec["id"], due = create(net, acc, text, asset, int(conf.get("delay_min") or 0))
            rec["status"] = "sending"
            if due:
                rec["due"] = stamp(due)
    except SocialError as e:
        rec["error"] = str(e)
        if str(e) == refused(401):      # the key changed or was removed: read the account again next time
            state["accounts"].get(net, {})["ok"] = False
    row[net] = rec
    print("%s -> %s: %s%s" % (post["title"][:60], NETS[net][0], rec["status"],
                              " (%s)" % rec["error"] if rec.get("error") else ""))


def settle(state):
    """Ask Buffer what became of the posts it was given."""
    for row in state.get("posts", {}).values():
        for net in NETS:
            r = row.get(net) or {}
            if r.get("status") != "sending" or not r.get("id") or not key(net):
                continue
            if r.get("due") and parse(r["due"]) + timedelta(minutes=1) > now():
                continue
            try:
                got = ask(net, "query Q($i: PostInput!) { post(input: $i) { status externalLink error { message } } }",
                          {"i": {"id": r["id"]}}).get("post") or {}
            except SocialError as e:
                print("%s: status not read (%s)" % (NETS[net][0], e))
                got = {}
            if got.get("status") == "sent":
                r["status"] = "sent"
                if got.get("externalLink"):
                    r["link"] = got["externalLink"]
            elif got.get("status") == "error":
                r.update(status="failed", at=stamp(), error=clean((got.get("error") or {}).get("message")))
                r.pop("id")
            elif now() - parse(r["at"]) > MAX_AGE:
                r.update(status="failed", tries=99, error="Buffer never confirmed it: look in Buffer")


def stats(state, conf):
    """Views, likes and replies of the posts on record, once a day."""
    for net in NETS:
        acc = (state.get("accounts") or {}).get(net) or {}
        last = parse(acc.get("stats"))
        ids = {row[net]["id"]: row[net] for row in state.get("posts", {}).values()
               if (row.get(net) or {}).get("status") == "sent" and row[net].get("id")}
        if not ids or not acc.get("ok") or not key(net) or (last and now() - last < STATS_EVERY):
            continue
        acc["stats"] = stamp()
        try:
            got = ask(net, "query Q($i: PostsInput!) { posts(first: 60, input: $i) { edges { node "
                           "{ id metrics { type value } } } } }",
                      {"i": {"organizationId": acc["org"], "sort": [{"field": "createdAt", "direction": "desc"}],
                             "filter": {"channelIds": [acc["id"]], "status": ["sent"]}}})
        except SocialError as e:
            print("%s: numbers not read (%s)" % (NETS[net][0], e))
            continue
        for e in (got.get("posts") or {}).get("edges") or []:
            m = {x["type"]: int(x["value"] or 0) for x in e["node"].get("metrics") or []}
            if e["node"]["id"] in ids and m:
                ids[e["node"]["id"]]["n"] = {
                    "views": m.get("views") or m.get("impressions") or m.get("reach") or 0,
                    "likes": m.get("reactions") or m.get("likes") or 0, "replies": m.get("comments", 0),
                    "shares": m.get("reposts", 0) + m.get("shares", 0)}


def fetch_picture(post):
    """The article's social image, downloaded once however many networks need it."""
    box = []

    def get():
        if not box:
            status, b = http(post["image"])
            if status != 200 or b[:3] != b"\xff\xd8\xff" and b[:4] != b"\x89PNG":
                raise SocialError("the social image could not be read (HTTP %d)" % status)
            box.append(b)
        return box[0]
    return get


def live(url):
    try:
        return http(url, timeout=20)[0] == 200
    except SocialError:
        return False


def check(state, conf):
    for net in NETS:
        if not key(net):
            state.setdefault("accounts", {}).pop(net, None)
            continue
        try:
            print("%s: posts to %s" % (NETS[net][0], account(state, net, options(conf, net), fresh=True)["name"]))
        except SocialError as e:
            print("%s: %s" % (NETS[net][0], e))


def drafts(state, conf):
    """The newest article as a draft in every Buffer account: shows the real thing, publishes nothing."""
    post = next(iter(recent_posts()), None)
    for net in NETS:
        if not key(net):
            continue
        try:
            if not post:
                raise SocialError("no article with a social image yet")
            opts = options(conf, net)
            acc = account(state, net, opts, fresh=True)
            asset = upload(net, acc, fetch_picture(post)(), "test.jpg") if opts["image"] else None
            create(net, acc, caption(net, opts, post), asset, draft=True)
            done = {"ok": True}
        except SocialError as e:
            done = {"ok": False, "message": str(e)}
        state["accounts"].setdefault(net, {"ok": False})["draft"] = dict(done, at=stamp())
        print("%s: %s" % (NETS[net][0], "draft saved" if done["ok"] else done["message"]))


def retry(state, conf, name, net):
    row = state.get("posts", {}).get(name) or {}
    post = next((p for p in recent_posts() if p["file"] == name), None)
    if net not in NETS or (row.get(net) or {}).get("status") != "failed" or not post:
        raise SystemExit("nothing to try again")
    if not key(net):
        raise SystemExit("no Buffer key for " + NETS[net][0])
    row[net]["tries"] = 0
    share(state, conf, post, net, fetch_picture(post))


def run(state, conf):
    t, sent = now(), 0
    settle(state)
    todo = [(p, due_networks(conf, state, p, t)) for p in reversed(recent_posts())]
    for post, nets in [x for x in todo if x[1]][:PER_RUN]:
        if not live(post["url"]):
            print("Not online yet: " + post["url"])
            continue
        get = fetch_picture(post)
        for net in nets:
            share(state, conf, post, net, get)
            sent += 1
    return sent


def main():
    conf = load("config.json", {}).get("social") or {}
    state, action = load("social.json", {}), os.environ.get("SOCIAL_ACTION") or "run"
    before, sent = json.dumps(state, sort_keys=True), 0
    if action == "check":
        check(state, conf)
    elif action == "draft":
        drafts(state, conf)
    elif action == "retry":
        retry(state, conf, os.environ.get("SOCIAL_POST", ""), os.environ.get("SOCIAL_NETWORK", ""))
        sent = 1
    elif not conf.get("on"):
        print("Social posts are off")
        return
    else:
        sent = run(state, conf)
    if sent:
        time.sleep(SETTLE)
        settle(state)
    if action == "run":
        stats(state, conf)
    if action in ("check", "draft"):
        state["checked"] = stamp()
    rows = sorted(state.get("posts", {}).items(), key=lambda x: x[1].get("at", ""), reverse=True)[:KEEP]
    if rows:
        state["posts"] = dict(rows)
    if json.dumps(state, sort_keys=True) != before:
        with open(os.path.join(AUTO, "social.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(state, f, ensure_ascii=False, indent=1)
            f.write("\n")


if __name__ == "__main__":
    sys.exit(main())
