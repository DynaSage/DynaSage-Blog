"""Store a post's lead picture on a Blogger blog and return its full-size link.

Blogger's API cannot upload pictures; its one official automatic way is posting by email
(Blogger -> Settings -> Email -> Post using email -> Publish email immediately). The picture is
emailed to that private address, then read back from the blog's public feed. The link ends in
=s0, which serves the stored file at full size (without it Blogger serves a smaller copy), and the
picture is checked against ours before it is used.

GitHub secrets (admin -> Automation -> Content rules -> Picture storage):
  BLOGGER_EMAIL       the blog's private posting address
  BLOGGER_BLOG        the blog's public address
  GMAIL_USER          the Gmail address that sends the emails
  GMAIL_APP_PASSWORD  an app password of that account (not its normal password)

runs.json and the logs are public: errors carry fixed words only, never an address.
"""
import imaplib
import io
import json
import os
import re
import secrets
import smtplib
import time
import urllib.parse
from email import message_from_bytes
from email.mime.image import MIMEImage
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import parseaddr

NAMES = ("BLOGGER_EMAIL", "BLOGGER_BLOG", "GMAIL_USER", "GMAIL_APP_PASSWORD")
MAX_BYTES = 15 * 1024 * 1024   # Gmail takes 25 MB, and an attachment grows by a third
WAIT = 150                     # seconds for the post to appear (usually well under a minute)
STEP = 6
MAX_DIFF = 3.0                 # mean difference (of 255) that still counts as the same picture


class BloggerError(Exception):
    pass


def conf():
    return {n: os.environ.get(n, "").strip() for n in NAMES}


def ready():
    return all(conf().values())


def _prepare(b):
    """(bytes, subtype): JPEG and PNG go unchanged; other formats become a high-quality JPEG."""
    from PIL import Image
    im = Image.open(io.BytesIO(b))
    if im.format not in ("JPEG", "PNG"):
        out = io.BytesIO()
        im.convert("RGB").save(out, "JPEG", quality=95, subsampling=0)
        return out.getvalue(), "jpeg"
    return b, im.format.lower()


def _send(c, token, b, kind, stem):
    # The same shape as a Gmail message with the picture in its text, which Blogger is known to take.
    msg = MIMEMultipart("related")
    msg["Subject"], msg["From"], msg["To"] = token, c["GMAIL_USER"], c["BLOGGER_EMAIL"]
    alt = MIMEMultipart("alternative")
    alt.attach(MIMEText("#end\n", "plain", "utf-8"))
    alt.attach(MIMEText('<div dir="ltr"><img src="cid:%s" alt=""><div>#end</div></div>' % token, "html", "utf-8"))
    msg.attach(alt)
    pic = MIMEImage(b, kind)
    pic.add_header("Content-ID", "<%s>" % token)
    pic.add_header("Content-Disposition", "inline", filename="%s.%s" % (stem, "png" if kind == "png" else "jpg"))
    msg.attach(pic)
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=60) as s:
            s.login(c["GMAIL_USER"], c["GMAIL_APP_PASSWORD"].replace(" ", ""))
            s.sendmail(c["GMAIL_USER"], [c["BLOGGER_EMAIL"]], msg.as_bytes())
    except smtplib.SMTPAuthenticationError:
        raise BloggerError("Gmail refused the sign-in (check the address and the app password)") from None
    except (smtplib.SMTPException, OSError, ValueError) as e:
        raise BloggerError("the email could not be sent (%s)" % type(e).__name__) from None


def _tidy(c):
    """Move our own picture emails from Gmail's Sent folder to its Trash (Gmail empties that after 30
    days). Only emails this file sent: to the posting address, titled exactly like a token. The
    pictures stay: Blogger keeps its own copies. A failure here never matters to the post."""
    try:
        with imaplib.IMAP4_SSL("imap.gmail.com", timeout=30) as m:
            m.login(c["GMAIL_USER"], c["GMAIL_APP_PASSWORD"].replace(" ", ""))
            box = {}
            for row in m.list()[1]:      # the folders' names depend on the account's language
                hit = re.match(rb'\((.*?)\) "[^"]*" (.+)$', row or b"")
                for flag in (b"\\Sent", b"\\Trash"):
                    if hit and flag in hit.group(1).split():
                        box[flag] = hit.group(2).decode("ascii")
            sent, trash = box[b"\\Sent"], box[b"\\Trash"]
            if m.select(sent)[0] != "OK":
                raise ValueError
            ours = []
            for uid in m.uid("SEARCH", "SUBJECT", '"ds-"', "TO", '"%s"' % c["BLOGGER_EMAIL"])[1][0].split():
                data = m.uid("FETCH", uid, "(BODY.PEEK[HEADER.FIELDS (SUBJECT TO)])")[1]
                head = message_from_bytes(data[0][1])
                if (re.fullmatch(r"ds-[0-9a-f]{16}", (head["Subject"] or "").strip())
                        and parseaddr(head["To"] or "")[1].lower() == c["BLOGGER_EMAIL"].lower()):
                    ours.append(uid)
            imaplib.Commands.setdefault("MOVE", ("SELECTED",))   # not known to every Python version
            if ours and m.uid("MOVE", b",".join(ours).decode(), trash)[0] != "OK":
                raise ValueError
            print("Sent folder: %d picture emails moved to Trash" % len(ours))
    except Exception as e:   # the type only: a message could carry a private address
        print("Sent folder not tidied (%s)" % type(e).__name__)


def _find(http, c, token):
    """The picture link of the post titled `token`, "" while it is not there."""
    p = urllib.parse.urlsplit(c["BLOGGER_BLOG"] if "//" in c["BLOGGER_BLOG"] else "https://" + c["BLOGGER_BLOG"])
    raw = http("https://%s/feeds/posts/default?alt=json&max-results=10&nocache=%d" % (p.netloc, time.time()), timeout=20)
    for e in json.loads(raw)["feed"].get("entry", []):
        if token in e.get("title", {}).get("$t", ""):
            body = e.get("content", {}).get("$t", "")
            m = re.search(r'src="(https://blogger\.googleusercontent\.com/img/[^"]+)"', body)
            return full_size(m.group(1)) if m else ""
    return ""


def full_size(url):
    """Blogger's link to the stored file itself, whatever size the given link asks for."""
    if "/img/a/" in url:
        return url.split("=")[0] + "=s0"
    return re.sub(r"/(?:s\d+|w\d+-h\d+)[^/]*/(?=[^/]+$)", "/s0/", url)


def _same(a, b):
    from PIL import Image, ImageChops, ImageStat
    a, b = (Image.open(io.BytesIO(x)).convert("RGB") for x in (a, b))
    return a.size == b.size and max(ImageStat.Stat(ImageChops.difference(a, b)).mean) <= MAX_DIFF


def upload(http, b, stem):
    """The full-size link of picture `b`, once Blogger serves it unshrunk. BloggerError if not."""
    c = conf()
    if not all(c.values()):
        raise BloggerError("not set up")
    try:
        b, kind = _prepare(b)
    except Exception:
        raise BloggerError("the picture could not be read") from None
    if len(b) > MAX_BYTES:
        raise BloggerError("the picture is too large to email")
    token = "ds-" + secrets.token_hex(8)   # the post's title, so exactly this upload is found again
    _send(c, token, b, kind, re.sub(r"[^A-Za-z0-9-]+", "-", stem)[:80] or "picture")
    end, why = time.monotonic() + WAIT, "the post did not appear on the blog"
    while time.monotonic() < end:
        time.sleep(STEP)
        try:
            url = _find(http, c, token)
        except Exception:
            why = "the blog's public feed could not be read"
            continue
        if not url:
            why = "the post did not appear on the blog"
            continue
        try:
            got = http(url, timeout=30)
        except Exception:
            why = "the picture could not be loaded back"
            continue
        try:
            same = _same(b, got)
        except Exception:
            same = False
        if same:
            _tidy(c)
            return url
        raise BloggerError("Blogger changed the picture's size or quality")
    raise BloggerError(why)


def check(http):
    """Admin -> Test: a real upload of a small picture. {ok, message}, or None when nothing is set up."""
    c = conf()
    if not any(c.values()):
        return None
    missing = [n for n in NAMES if not c[n]]
    if missing:
        return {"ok": False, "message": "Missing: " + ", ".join(missing)}
    try:
        from PIL import Image
        out = io.BytesIO()
        Image.linear_gradient("L").resize((1800, 1012)).convert("RGB").save(out, "JPEG", quality=90)
        upload(http, out.getvalue(), "connection-test")
        return {"ok": True, "message": "Works"}
    except BloggerError as e:
        return {"ok": False, "message": str(e)}
    except Exception as e:
        return {"ok": False, "message": type(e).__name__}
