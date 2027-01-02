#!/usr/bin/env python3
"""Share new posts on Threads, X, Facebook and Instagram through Buffer (replaces Make.com).

.github/workflows/social.yml runs this after every deploy, and between the posting times if something is left to do (todo).
Settings: "social" in automation/config.json (admin -> Automation -> Social posts).
Record:   automation/social.json (accounts, what was sent, failures, views).

One Buffer account per network. Each is connected once in admin ("Allow" on Buffer's page) to our Buffer
app (its ID is "app" in the settings, its secret BUFFER_APP_SECRET). That gives BUFFER_LOGIN_THREADS,
_X, _FACEBOOK and _INSTAGRAM: a one-time code this script trades for a login that renews itself, see Logins. A yearly Buffer key
(BUFFER_THREADS, BUFFER_X, ...) works too, for a network without a login.

Nothing is sent twice: before every post, Buffer is asked what it already sent to that account
since the article came out (whoever sent it, Make included). If that cannot be read, nothing goes out.
Only articles published after a network was switched on (`since`) and less than MAX_AGE old are sent.

SOCIAL_ACTION: run (default) | check (read the accounts) | draft (save the newest post as a draft in
Buffer, nothing is published) | retry (SOCIAL_POST, SOCIAL_NETWORK: try a failed one again).

social.json and the logs are public: a key or an email address never gets into them.
"""
import base64
import glob
import hashlib
import hmac
import json
import os
import re
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

AUTO = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(AUTO)
API = "https://api.buffer.com"
UPLOADS = "https://uploads.buffer.com/uploads"
LOGIN = "https://auth.buffer.com/token"
BRANCH = "social-login"           # holds only the encrypted logins, always as a single commit
RENEW_AFTER = 3 * 86400           # an unused login is renewed this often, so it never lapses
UA = "Mozilla/5.0 (compatible; DynaSageBlog/1.0; +https://blog.dynasage.com/)"
#        name, secret, Buffer's name for it, longest text
NETS = {"threads": ("Threads", "BUFFER_THREADS", "threads", 500),
        "x": ("TwitterX", "BUFFER_X", "twitter", 280),
        "facebook": ("Facebook", "BUFFER_FACEBOOK", "facebook", 5000),
        "instagram": ("Instagram", "BUFFER_INSTAGRAM", "instagram", 2200)}
# networks that can show a carousel, and how many pictures it needs there: X lets readers swipe only from five on, fewer
# stand in a grid that cuts them off
CAROUSELS = {"instagram": 2, "threads": 2, "x": 5}
MAX_AGE = timedelta(hours=24)     # an older article is no longer news: never sent
PAUSES = [timedelta(minutes=m) for m in (10, 60, 240)]     # before the next try, longer each time: an outage can last
MISSED = timedelta(hours=1)       # an article that is not online this long after its time: a build is started (todo)
SETTLE = 20                       # seconds before asking Buffer whether the posts went out
KEEP = 90                         # articles kept in the record: two weeks can be compared
PER_RUN = 5                       # articles in one run
STATS_EVERY = timedelta(hours=20)  # Buffer itself reads the numbers once a day
# what the link under a caption with short facts leads to, for each kind of post
LEAD = {"apps": "How to get it: ", "ai": "How to use it: ", "tools": "Full guide: ", "alerts": "What to do: "}


class SocialError(Exception):
    """A failure whose words are safe to show."""


class Unsure(SocialError):
    """Buffer did not answer: the post may have gone out."""


class LoginLost(SocialError):
    """Buffer ended this login: only connecting it again in admin helps."""


def now():
    return datetime.now(timezone.utc)


def stamp(t=None):
    return (t or now()).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")   # articles carry India time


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


def seed(net):
    """What admin saved when the network was connected: {"code", "verifier", "uri"}, or None."""
    try:
        s = json.loads(os.environ.get(NETS[net][1].replace("BUFFER_", "BUFFER_LOGIN_"), ""))
        return s if s.get("code") else None
    except (ValueError, AttributeError):
        return None


def ready(net):
    return bool(seed(net) or key(net))


def clean(text):
    """Someone else's error text, made safe for a public file."""
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    private = [key(n) for n in NETS] + [os.environ.get("BUFFER_APP_SECRET", "").strip()]
    for rec in [seed(n) or {} for n in NETS] + list((LOGINS.data or {}).values()):
        private += [rec.get(k) for k in ("access", "refresh", "code", "verifier")]
    for p in private:
        if p:
            text = text.replace(p, "(key)")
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


# ----------------------------------------------------------------------------- logins
def git(*args, given=None):
    try:
        r = subprocess.run(("git",) + args, cwd=ROOT, input=given, capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        r = None
    if r is None or r.returncode:
        raise Unsure("the saved logins could not be reached on GitHub")
    return r.stdout


def box(data, shut):
    """Encrypt (shut) or decrypt with SOCIAL_BOX_KEY: AES-256, then an HMAC over the result."""
    env = dict(os.environ, SOCIAL_BOX_KEY=os.environ.get("SOCIAL_BOX_KEY", "").strip())
    if len(env["SOCIAL_BOX_KEY"]) < 32:
        raise SocialError("the logins cannot be opened: connect the networks again in admin")
    mac = hashlib.sha256(b"mac:" + env["SOCIAL_BOX_KEY"].encode()).digest()
    if not shut:
        data, sign = data[32:], data[:32]
        if not hmac.compare_digest(sign, hmac.new(mac, data, hashlib.sha256).digest()):
            return None
    r = subprocess.run(["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-salt", "-pass", "env:SOCIAL_BOX_KEY"]
                       + ([] if shut else ["-d"]), input=data, capture_output=True, env=env, timeout=30)
    if r.returncode:
        raise SocialError("the logins could not be encrypted")
    return hmac.new(mac, r.stdout, hashlib.sha256).digest() + r.stdout if shut else r.stdout


class Logins:
    """The logins that renew themselves. Buffer replaces both halves of a login at every renewal and
    cancels it if an old half is ever used again, so the new one is stored before anything else happens.
    They live encrypted on their own branch, rewritten each time: no history, nothing to conflict with."""

    def __init__(self):
        self.data, self.unsaved = None, False

    def load(self):
        if self.data is None:
            data = {}
            if git("ls-remote", "--heads", "origin", "refs/heads/" + BRANCH).strip():
                git("fetch", "-q", "--depth", "1", "origin", "refs/heads/" + BRANCH)
                opened = box(base64.b64decode(git("show", "FETCH_HEAD:logins")), False)
                data = json.loads(opened) if opened else {}   # made with an older box key: of no use
            self.data = data
        return self.data

    def save(self, tries=6):
        self.unsaved = True
        for i in range(tries):
            try:
                blob = git("hash-object", "-w", "--stdin",
                           given=base64.b64encode(box(json.dumps(self.data).encode(), True))).decode().strip()
                tree = git("mktree", given=("100644 blob %s\tlogins\n" % blob).encode()).decode().strip()
                commit = git("commit-tree", tree, "-m", "initial commit").decode().strip()
                git("push", "-q", "--force", "origin", commit + ":refs/heads/" + BRANCH)
                self.unsaved = False
                return
            except Unsure:
                time.sleep(WAIT * (i + 1))
        print("::warning::A renewed Buffer login could not be saved yet")

    def token(self, net, renew=False):
        """A working access token for the network."""
        start = seed(net)
        if not start:
            return key(net)
        mark, data = hashlib.sha256(start["code"].encode()).hexdigest()[:16], self.load()
        rec = data.get(net) or {}
        if rec.get("mark") != mark:       # connected (again) in admin since
            rec = {}
        lost = LoginLost(("Buffer ended the login for %s: connect it again in admin" if rec else
                          "connecting %s was not finished in time: press Connect again in admin") % NETS[net][0])
        if rec.get("dead"):
            raise LoginLost(rec.get("why") or str(lost))
        if rec and not renew and rec["until"] > time.time() + 120:
            return rec["access"]
        give = ({"grant_type": "refresh_token", "refresh_token": rec["refresh"]} if rec else
                {"grant_type": "authorization_code", "code": start["code"], "redirect_uri": start.get("uri", ""),
                 "code_verifier": start.get("verifier", "")})
        status, body = http(LOGIN, urllib.parse.urlencode(dict(give, client_id=APP["id"],
            client_secret=os.environ.get("BUFFER_APP_SECRET", "").strip())).encode(),
            {"Content-Type": "application/x-www-form-urlencoded"})
        try:
            got = json.loads(body)
        except ValueError:
            got = {}
        if status == 200 and got.get("access_token") and got.get("refresh_token"):
            data[net] = {"mark": mark, "refresh": got["refresh_token"], "access": got["access_token"],
                         "until": time.time() + int(got.get("expires_in") or 3600), "at": time.time()}
            self.save()
            return data[net]["access"]
        if got.get("error") == "invalid_grant" or status == 200:
            data[net] = {"mark": mark, "dead": True, "why": str(lost)}
            self.save()
            raise lost
        if got.get("error") in ("invalid_client", "unauthorized_client"):
            raise SocialError("Buffer refused the app: check its ID and secret in admin")
        raise Unsure("Buffer's login service had a problem (HTTP %d)" % status)

    def start(self):
        """Trade new codes for logins before anything else: a code lives for about a minute."""
        for net in NETS:
            for _ in range(3):
                try:
                    if seed(net):
                        self.token(net)
                    break
                except Unsure:
                    time.sleep(WAIT / 2)
                except SocialError as e:
                    print("%s: %s" % (NETS[net][0], e))
                    break

    def keep(self):
        """Renew a login nothing has used for a while."""
        for net in NETS:
            try:
                if seed(net):
                    self.token(net)
                    if time.time() - self.data[net].get("at", 0) > RENEW_AFTER:
                        self.token(net, renew=True)
            except SocialError as e:
                print("%s: %s" % (NETS[net][0], e))


WAIT = 5                          # seconds, growing, between two tries to save a login
APP = {"id": ""}
LOGINS = Logins()


def ask(net, query, variables=None, again=True):
    status, body = http(API, json.dumps({"query": query, "variables": variables or {}}).encode(),
                        {"Content-Type": "application/json", "Authorization": "Bearer " + LOGINS.token(net)})
    try:
        answer = json.loads(body)
    except ValueError:
        answer = {}
    errors = answer.get("errors") if isinstance(answer, dict) else None
    if errors:
        first = errors[0] if isinstance(errors, list) and errors and isinstance(errors[0], dict) else {}
        code = (first.get("extensions") or {}).get("code")
        if code == "UNAUTHORIZED" or status == 401:
            if seed(net) and again:     # refused, so nothing was done: renew the login and ask again
                LOGINS.token(net, renew=True)
                return ask(net, query, variables, False)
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


def upload(net, acc, picture, name, again=True):
    meta = ",".join("%s %s" % (k, base64.b64encode(v.encode()).decode())
                    for k, v in (("filename", name), ("organizationId", acc["org"])))
    status, body = http(UPLOADS, picture, {
        "Authorization": "Bearer " + LOGINS.token(net), "Tus-Resumable": "1.0.0", "Upload-Length": str(len(picture)),
        "Content-Type": "application/offset+octet-stream", "Upload-Metadata": meta}, 90)
    try:
        answer = json.loads(body)
    except ValueError:
        answer = {}
    if status == 401 and seed(net) and again:
        LOGINS.token(net, renew=True)
        return upload(net, acc, picture, name, False)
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


def create(net, acc, text, pictures, delay=0, draft=False, reply=""):
    """Hand the post to Buffer. Returns (its id, due time or None). pictures: the ids of its uploaded pictures,
    several for a carousel. reply: what goes out as the first reply under it (X)."""
    due = now() + timedelta(minutes=delay) if delay and not draft else None
    post = {"channelId": acc["id"], "text": text, "assets": [{"image": {"id": i}} for i in pictures],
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
    if reply:    # a thread of two: Buffer publishes what stands in "thread", the first one again included
        post["metadata"] = {NETS[net][2]: {"thread": [{"text": text, "assets": post["assets"]}, {"text": reply}]}}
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


def slide_list(text):
    """The addresses of a carousel's slides, as run.py wrote them: two to ten, or none."""
    try:
        got = json.loads(text or "[]")
    except ValueError:
        got = []
    return got if isinstance(got, list) and 2 <= len(got) <= 10 and all(str(u).startswith("https://") for u in got) else []


def read_post(path, base, bare=False):
    """A published article with its social image, or None. bare: also one without that image."""
    with open(path, encoding="utf-8") as f:
        m = re.match(r"(?s)---\r?\n(.*?)\r?\n---", f.read(20000))
    fm = m.group(1) if m else ""
    date, image = parse(field(fm, "date")), field(fm, "social_image")
    if (not date or date > now() or not (image or bare) or "true" in (field(fm, "draft"), field(fm, "trashed"))
            or field(fm, "release") not in ("", "published", "noindex")):
        return None
    rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
    url = field(fm, "url") or "/" + rel.split("content/posts/", 1)[1]
    return {"file": rel, "date": date, "title": field(fm, "title"), "url": base + url,
            "image": base + image if image.startswith("/") else image, "auto": field(fm, "automation") == "true",
            "short": field(fm, "social_caption"), "long": field(fm, "instagram_caption"),
            "points": field(fm, "threads_caption"), "pillar": field(fm, "pillar"), "app": field(fm, "app_name"),
            "slides": slide_list(field(fm, "social_slides"))}


def recent_posts(bare=False):
    """This month's and last month's articles, newest first."""
    t, base = now() + timedelta(hours=6), base_url()   # the folders follow India time
    out = []
    for d in {t.strftime("%Y/%m"), (t.replace(day=1) - timedelta(days=1)).strftime("%Y/%m")}:
        out += [read_post(p, base, bare) for p in glob.glob(os.path.join(ROOT, "content/posts", d, "*"))
                if p.endswith((".html", ".md"))]
    return sorted((p for p in out if p), key=lambda p: p["date"], reverse=True)


def size(net, text):
    """Length as the network counts it: on X a link is 23 and an emoji 2."""
    if net != "x":
        return len(text)
    return sum(2 if ord(c) > 0x10FF else 1 for c in re.sub(r"https?://\S+", "x" * 23, text))


def lead(post):
    return LEAD.get(post.get("pillar"), "Read more: ")


def caption(net, opts, post):
    """The words of the post: "short" (with a question), "points" (what it is, then short facts) or "long".
    An article without the chosen one, such as one written by hand, gets the short one. An app that the picture and
    the facts do not name (run.py: riddle) is named at the end."""
    kind = opts.get("caption")
    long, points = kind == "long" and post["long"], kind == "points" and post.get("points")
    text, link = (long or points or post["short"] or post["title"]).strip(), opts.get("link") and not opts.get("reply")
    if opts.get("link") and long:   # the real link is there: no "Link in bio"
        text = re.sub(r"\n{3,}", "\n\n", re.sub(r"(?im)^.*\blink in bio\b.*$", "", text)).strip()
    name = "It's called %s. " % post["app"] if points and post.get("app") and post["app"].lower() not in text.lower() else ""
    end, limit = name + ((lead(post) if points else "") + post["url"] if link else ""), NETS[net][3]
    end = "\n\n" + end.strip() if end else ""
    while points and size(net, text + end) > limit and text.count("\n\u2022 ") > 1:   # a fact less, not half a fact
        text = text.rsplit("\n", 1)[0]
    if size(net, text + end) > limit:
        while text and size(net, text + "…" + end) > limit:
            cut = re.sub(r"\s*\S+$", "", text)
            text = cut if cut != text else text[:-1]
        text += "…"
    return text + end


# ----------------------------------------------------------------------------- one run
def options(conf, net):
    d = {"on": False, "caption": {"instagram": "long", "threads": "points"}.get(net, "short"),
         "link": net != "instagram", "image": True}
    d.update((conf.get("networks") or {}).get(net) or {})
    if net == "instagram":
        d["image"] = True     # Instagram has no posts without one
    d["reply"] = net == "x" and d["link"] and bool(d.get("reply"))    # the link in the first reply: only on X
    return d


def due_networks(conf, state, post, t, able=None):
    """The networks this article still has to go to. able(net): is it connected?"""
    since, out = parse(conf.get("since")), []
    if not since or post["date"] < since or t - post["date"] > MAX_AGE:
        return out
    if conf.get("posts") == "auto" and not post["auto"]:
        return out
    for net in NETS:
        o = options(conf, net)
        start = parse(o.get("since"))
        if not o["on"] or not (able or ready)(net) or not start or post["date"] < start:
            continue
        r = ((state.get("posts") or {}).get(post["file"]) or {}).get(net) or {}
        pause = PAUSES[min(max(r.get("tries", 1), 1), len(PAUSES)) - 1]
        if not r or (r.get("status") == "failed" and r.get("tries", 1) <= int(conf.get("retries", 3))
                     and t - (parse(r.get("at")) or t - pause) >= pause):
            out.append(net)
    return out


def reply_text(opts, post):
    return lead(post) + post["url"] if opts["reply"] else ""


def read_picture(url, what):
    """A picture of ours. From the media repo itself: its website shows a new one only once it has been built, up to two minutes
    later, and a post that was looked for before that failed on every network. GitHub limits how often an unknown caller may
    ask: then once more with the run's own token. The website comes last."""
    repo = re.sub(r"^https://([\w-]+)\.github\.io/([\w.-]+)/", r"https://raw.githubusercontent.com/\1/\2/HEAD/", url)
    ways, silent = [(repo, {})], set()
    if os.environ.get("GITHUB_TOKEN") and repo.startswith("https://raw.githubusercontent.com/"):
        ways.append((repo, {"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"]}))
    if repo != url:
        ways.append((url, {}))
    for address, login in ways:
        if address in silent:      # no answer: a login would not change that, and the whole run has ten minutes
            continue
        try:
            status, b = http(address, headers=login, timeout=20)
            why = "HTTP %d" % status
            if status == 200 and (b[:3] == b"\xff\xd8\xff" or b[:4] == b"\x89PNG"):
                return b
        except Unsure as e:
            why = str(e)
            silent.add(address)
    raise SocialError("%s could not be read (%s)" % (what, why))


def carousel(net, opts, post):
    """The addresses of the slides if this network gets the post as a carousel, else none: the single picture.
    opts["carousel"] "half": only every second day, to compare them with the single pictures of the days between."""
    got = post.get("slides") or []
    if len(got) < CAROUSELS.get(net, 99) or not opts.get("carousel"):
        return []
    if opts["carousel"] == "half" and (post["date"] + timedelta(hours=5.5)).toordinal() % 2:
        return []
    return got


def upload_all(net, acc, opts, post, picture, single=False):
    """The pictures of a post, uploaded: all slides of its carousel if this network gets it, else its one picture.
    single: only that one, because the carousel did not get through before."""
    name = os.path.basename(post["file"]).rsplit(".", 1)[0]
    if not opts["image"]:
        return []
    urls = [] if single else carousel(net, opts, post)
    if urls:
        try:
            slides = [read_picture(u, "a slide") for u in urls]
            return [upload(net, acc, b, "%s-%d.jpg" % (name, i)) for i, b in enumerate(slides, 1)]
        except LoginLost:
            raise
        except SocialError as e:    # the post matters more than its slides
            print("%s: single picture instead of a carousel (%s)" % (NETS[net][0], e))
    return [upload(net, acc, picture(), name + ".jpg")]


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
            if old.get("slides") or old.get("single"):
                rec["single"] = True
            pictures = upload_all(net, acc, opts, post, picture, rec.get("single"))
            if len(pictures) > 1:
                rec["slides"] = len(pictures)
            rec["id"], due = create(net, acc, text, pictures, int(conf.get("delay_min") or 0), reply=reply_text(opts, post))
            rec["status"] = "sending"
            if due:
                rec["due"] = stamp(due)
    except SocialError as e:
        rec["error"] = str(e)
        if isinstance(e, LoginLost):    # not the post's fault: it goes out once the network is connected again
            rec["tries"] = old.get("tries", 0)
        if isinstance(e, LoginLost) or str(e) == refused(401):    # read the account again next time
            state.setdefault("accounts", {}).setdefault(net, {}).update(ok=False, message=str(e))
    row[net] = rec
    print("%s -> %s: %s%s" % (post["title"][:60], NETS[net][0], rec["status"],
                              " (%s)" % rec["error"] if rec.get("error") else ""))


def settle(state):
    """Ask Buffer what became of the posts it was given."""
    for row in state.get("posts", {}).values():
        for net in NETS:
            r = row.get(net) or {}
            if r.get("status") != "sending" or not r.get("id") or not ready(net):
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
    """Views, likes and replies of the posts on record, once a day. Buffer gives them only to a personal
    key, never to an app's login."""
    for net in NETS:
        acc = (state.get("accounts") or {}).get(net) or {}
        last = parse(acc.get("stats"))
        ids = {row[net]["id"]: row[net] for row in state.get("posts", {}).values()
               if (row.get(net) or {}).get("status") == "sent" and row[net].get("id")}
        if not ids or not acc.get("ok") or seed(net) or not key(net) or (last and now() - last < STATS_EVERY):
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
            box.append(read_picture(post["image"], "the social image"))
        return box[0]
    return get


def live(url):
    try:
        return http(url, timeout=20)[0] == 200
    except SocialError:
        return False


def missing(url):
    """Is this page not online? No answer at all is no proof. Asked with an ending of its own, so that no "not found" is
    remembered for the address itself."""
    try:
        return http(url + "?" + stamp(), timeout=20)[0] == 404
    except SocialError:
        return False


def todo(state, conf):
    """What the check every quarter of an hour (automation.yml) has to start. "build": an article's time came within the last hour and
    it is not online (a scheduled one, or the build failed). "share": a network still has to get an article, or Buffer has not
    confirmed one yet. The site's hourly build was to do this, but GitHub starts it just 3 to 5 times a day."""
    t = now()
    if any(missing(p["url"]) for p in recent_posts(bare=True) if t - p["date"] < MISSED):
        return "build"
    if not conf.get("on"):
        return ""

    def able(net):      # the logins are not at hand here, but what the last run found out is
        return ((state.get("accounts") or {}).get(net) or {}).get("ok")
    if any(due_networks(conf, state, p, t, able) for p in recent_posts()):
        return "share"
    for row in state.get("posts", {}).values():
        for r in (row.get(n) or {} for n in NETS):
            if r.get("status") == "sending" and r.get("id") and not (r.get("due") and parse(r["due"]) + timedelta(minutes=1) > t):
                return "share"
    return ""


def check(state, conf):
    for net in NETS:
        if not ready(net):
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
        if not ready(net):
            continue
        try:
            if not post:
                raise SocialError("no article with a social image yet")
            opts = options(conf, net)
            acc = account(state, net, opts, fresh=True)
            create(net, acc, caption(net, opts, post), upload_all(net, acc, opts, post, fetch_picture(post)), draft=True,
                   reply=reply_text(opts, post))
            done = {"ok": True}
        except SocialError as e:
            done = {"ok": False, "message": str(e)}
        state["accounts"].setdefault(net, {"ok": False})["draft"] = dict(done, at=stamp())
        print("%s: %s" % (NETS[net][0], "draft saved" if done["ok"] else done["message"]))


def retry(state, conf, name, net):
    """"Try again" in admin: this network, and the others this article is still to be tried on. GitHub keeps only one run waiting
    and drops the rest, so of four quick clicks two would be lost. What has been given up waits for its own click."""
    row = state.get("posts", {}).get(name) or {}
    post = next((p for p in recent_posts() if p["file"] == name), None)
    if net not in NETS or not row.get(net) or not post:
        raise SystemExit("nothing to try again")
    if row[net].get("status") != "failed":       # an earlier click has done it
        print("%s: nothing left to try again" % NETS[net][0])
        return
    if not ready(net):
        raise SystemExit(NETS[net][0] + " is not connected")
    row[net]["tries"] = 0
    others = [n for n in NETS if n != net and (row.get(n) or {}).get("status") == "failed" and options(conf, n)["on"]
              and row[n].get("tries", 1) <= int(conf.get("retries", 3)) and ready(n)]
    get = fetch_picture(post)
    for n in [net] + others:
        share(state, conf, post, n, get)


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


def finish(state, conf):
    """Save what is still unsaved, and tell the workflow which networks must be connected again."""
    if LOGINS.unsaved:
        LOGINS.save()
    lost = [NETS[n][0] for n in NETS if seed(n) and (LOGINS.data or {}).get(n, {}).get("dead") and options(conf, n)["on"]]
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write("reconnect=%s\n" % ", ".join(lost))
    return 1 if LOGINS.unsaved else 0


def main():
    conf = load("config.json", {}).get("social") or {}
    if "--todo" in sys.argv:    # only a look, for the other workflow
        print(todo(load("social.json", {}), conf))
        return 0
    APP["id"] = str(conf.get("app") or "").strip()
    state, action = load("social.json", {}), os.environ.get("SOCIAL_ACTION") or "run"
    before, sent = json.dumps(state, sort_keys=True), 0
    LOGINS.start()
    if action == "check":
        check(state, conf)
    elif action == "draft":
        drafts(state, conf)
    elif action == "retry":
        retry(state, conf, os.environ.get("SOCIAL_POST", ""), os.environ.get("SOCIAL_NETWORK", ""))
        sent = 1
    elif not conf.get("on"):
        print("Social posts are off")
        LOGINS.keep()
        return finish(state, conf)
    else:
        sent = run(state, conf)
        LOGINS.keep()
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
    return finish(state, conf)


if __name__ == "__main__":
    sys.exit(main())
