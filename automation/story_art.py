"""The lead picture of an article that is not about an app: the moment the story is about, as people know it from their own
phone. A phone shows it (screens.py), the one thing that matters stands next to it, large and marked with a pen, with a short
line from us. Behind them is the place where it happens, out of focus (places.py).

Our writing AI says what stands on the screen (question), this file checks it and draws it (draw), and an AI that can see
looks at the finished picture (check_question). run.story_picture puts the three together."""
import functools
import json
import math
import random
import re

import app_art
import devices
import drawings
import places
import screens
from PIL import Image, ImageChops, ImageDraw, ImageFilter

WIDE, TALL = (1600, 900), (1080, 1000)      # the blog picture and the upper part of the 3:4 social image
TALL_END = 0.68                             # where the messages end in the second one: the headline comes below
LAYOUTS = {
    "right": "the phone on the right, the card on the left",
    "left": "the phone on the left",
    "over": "the phone in the middle, the card across it",
    "stack": "no phone: the messages themselves, large, one below the other",
}
BETWEEN = 26                                # from the card to our line below it

QUESTION = """You design the picture on top of an article on a tech blog. It shows the moment the story is about, the way people see it
on their own phone. Next to the phone, the one thing that matters stands again, large and marked with a pen, with a short comment
from us. Our program draws all of it. You only write what stands on it.

HEADLINE: %s
SUBJECT: %s
STORY: %s

"kind" is the screen that shows this story best, and it decides what goes into "title", "note" and "rows":
- "message": a chat. "title": the sender as the phone shows it ("Unknown number", "Electricity office", "Mum"). "note": a few
  words below it ("Not in your contacts"). "rows": 2 to 4 messages in their order, each with a "type": "in" (it came in), "me"
  (the reader wrote it), "file" (the text is its name: "New-Year-Card.apk") or "link" (the text is a web address).
- "call": a call. "title": who seems to call ("Police officer"). "note": "Unknown number" or the like. "look": "officer", "agent" or
  "person" for a video call, "" for a normal one. "rows": 1 or 2 sentences the caller says.
- "payment": a payment. "title": how it went ("Payment failed"). "amount": "\u20b9500". "note": who it was for ("to Tea Stall"). "rows": 2
  or 3 steps with the "type" "ok", "wait" or "bad". "button": what to tap next ("Check status").
- "notice": notifications on the lock screen, for a warning, a breach, an outage, a new rule or a date. "rows": 1 to 3 of them, each
  with "from" ("Your bank"), "text" (its headline) and "sub" (one short sentence).
- "setting": a page of the phone's settings. "title": the page ("Privacy"). "rows": 3 to 5 settings with "text", "sub" (a few words)
  and "type": "on", "off" or "" (no switch). The one that matters is the way the reader should have it.
- "install": an app that asks to be installed. "title": its name ("New Year Card"). "rows": 2 or 3 things it wants ("Read your SMS
  messages").
- "web": a web page with boxes to fill in. "address": where it is ("your-bank.kyc-check.example"). "title": its headline. "rows": 1 to
  3 boxes with "text" ("ATM PIN") and "sub" ("4 digits"). "button": "Submit".
- "ai": a chat with an AI assistant. "rows": 2 or 3 turns with the "type" "me" (what the reader asks) or "in" (its answer).

For every kind:
- "show": the number of the row that stands large next to the phone, 0 for the first one. (For "web" it is the address.)
- "mark": one to four words copied exactly from that row (for "web" from the address): what gives the trick away, or what matters
  most (".apk", "digital arrest", "got nothing").
- "line": our comment in 2 to 5 words, at most 24 letters: "An app, not a card", "Police never do this", "Do not pay again yet". It
  says something new, in the tone of a friend who knows about it, and it is true by the story.
- "tone": "warning" for a danger, "advice" for a thing to do or to know, "good" for good news or a helpful tool.
%s
The rules:
- Everything on the screen is an example we make up. Never the name of a real company, bank, app, shop or person: write "Your bank",
  "Parcel service", "Customer care". Never a phone number. Web addresses end in ".example".
- It shows what the story says: the same trick, the same promise, the same step. Nothing the story does not say, no better and no
  worse than it is.
- As short as on a real phone: titles up to 22 letters, messages up to 75, everything else up to 30. Simple English that a
  14-year-old understands. No emojis, no exclamation marks. In a story from India, rupees (\u20b9) and everyday life there.

"photo": true only if readers want to see the real thing itself and an example would disappoint them: a new phone, a car, a gadget,
a place, the new look of a real app. Otherwise false. Fill in the rest in both cases.

Answer with JSON only, like this: {"photo": false, "kind": "message", "title": "Unknown number", "note": "Not in your contacts", "rows":
[{"type": "in", "text": "Happy New Year 2027"}, {"type": "file", "text": "New-Year-Card.apk"}, {"type": "in", "text": "Install it to see
your name on the card"}], "show": 1, "mark": ".apk", "line": "An app, not a card", "tone": "warning", %s}%s"""
KINDS_LATELY = """

The last pictures on the blog had these kinds: %s. If two kinds show this story equally well, take the one that is not among them."""
AGAIN = "\n\nYour last answer could not be used: %s. Answer again, with that put right."

# Real names do not belong on an invented screen: it would look as if that company had written it.
REAL = re.compile(r"(?i)(?<![a-z])(whats ?app|telegram|instagram|facebook|messenger|snapchat|linkedin|twitter|you ?tube|google|gmail|gemini|"
                  r"microsoft|windows|outlook|office 365|copilot|apple|i ?cloud|iphone|siri|samsung|galaxy|xiaomi|redmi|realme|one ?plus|vivo|oppo|"
                  r"amazon|alexa|flipkart|meesho|myntra|swiggy|zomato|blinkit|zepto|uber|ola cabs|paytm|phone ?pe|g ?pay|google pay|bhim|cred|"
                  r"sbi|state bank|hdfc|icici|axis bank|kotak|pnb|punjab national|canara|bank of baroda|idfc|yes bank|rbi|npci|sebi|"
                  r"jio|airtel|vodafone|vi india|bsnl|tata|reliance|adani|netflix|hotstar|spotify|disney|prime video|"
                  r"open ?ai|chat ?gpt|claude|anthropic|perplexity|grok|deep ?seek|zoho|proton|mozilla|firefox|chrome|truecaller|digi ?locker|"
                  r"aadhaar|uidai|irctc|epfo|india post|fedex|dhl|blue ?dart|visa card|mastercard|rupay|paypal|binance)(?![a-z])")
FINE = re.compile("[^ -~\u00a3\u00b0\u00b7\u00d7\u00e0-\u00f6\u00f8-\u00ff\u20ac\u20b9]")     # what our letters do not have: emojis, other scripts
PLAIN = {"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-", "\u2011": "-", "\u2026": "...", "\u00a0": " ", "\u202f": " "}
MOST = {"message": 110, "call": 80, "payment": 28, "notice": 36, "setting": 26, "install": 34, "web": 24, "ai": 130}   # letters of a row
ROWS = {"message": (1, 4), "call": (1, 2), "payment": (2, 3), "notice": (1, 3), "setting": (2, 5), "install": (1, 3), "web": (1, 3), "ai": (2, 3)}


def _say(v, most=200):
    """A text the way our letters can show it, or "" if it is longer than `most`."""
    text = "".join(PLAIN.get(ch, ch) for ch in str(v if v is not None else ""))
    text = re.sub(r"([.?])?!+\.?", lambda m: m.group(1) or ".", re.sub(r"\s+", " ", FINE.sub("", text))).strip()
    return text if len(text) <= most else ""


def _address(v):
    """A made-up web address, always under ".example" (kept free for examples, so it can never be somebody's)."""
    text = re.sub(r"(?i)^\s*(?:https?://)?(?:www\.)?|\s+", "", str(v or "")).lower()
    host, _, path = text.partition("/")
    parts = [p for p in re.sub(r"[^a-z0-9.-]", "", host).split(".") if p]
    if len(parts) > 1:      # the ending goes, also a double one (".co.in")
        parts = parts[:-1]
        parts = parts[:-1] if len(parts) > 1 and parts[-1] in ("co", "com", "org", "net", "gov", "ac") else parts
    path = re.sub(r"[^a-z0-9-]", "", path.split("/")[0])[:8]
    return ".".join(parts + ["example"]) + ("/" + path if path else "") if parts else ""


def read(answer):
    """What the picture shows, from the AI's answer: {"photo", "kind", "screen", "line", "place", "light", "short"}. Raises
    ValueError with the reason, in words the AI understands."""
    data = drawings.read_json(answer)
    kind = str(data.get("kind") or "").strip().lower()
    if kind not in screens.KINDS:
        raise ValueError('"kind" has to be one of: ' + ", ".join(screens.KINDS))
    given, rows = data.get("rows") if isinstance(data.get("rows"), list) else [], []
    try:
        show = int(data.get("show") or 0)
    except (TypeError, ValueError):
        show = 0
    shown = None
    for n, r in enumerate(given):
        r = r if isinstance(r, dict) else {"text": r}
        what = str(r.get("type") or "").strip().lower()
        text = _address(r.get("text")) if kind == "message" and what == "link" else _say(r.get("text"), MOST[kind])
        if text and len(rows) < ROWS[kind][1] and (n == show or shown is not None or len(rows) + 1 < ROWS[kind][1]):
            row = {"text": text, "sub": _say(r.get("sub"), 62 if kind == "notice" else 32), "from": _say(r.get("from"), 24), "icon": "",
                   "kind": what if what in ("me", "file", "link") else "", "state": what if what in ("ok", "wait", "bad", "on", "off") else ""}
            row["icon"] = screens.sign(row["from"] or row["text"], {"notice": "notifications", "install": "check"}.get(kind, "settings"))
            rows.append(row)
            shown = row if n == show else shown
    if len(rows) < ROWS[kind][0] or (shown is None and kind != "web"):
        raise ValueError('"rows" needs %d to %d texts of at most %d letters, and "show" the number of one of them' % (*ROWS[kind], MOST[kind]))
    tone = str(data.get("tone") or "").strip().lower()
    c = {"title": _say(data.get("title"), 26), "note": _say(data.get("note"), 30), "rows": rows, "tone": tone if tone in screens.TONES else "advice",
         "look": data.get("look") if data.get("look") in ("officer", "agent", "person") else "", "amount": _say(data.get("amount"), 10),
         "button": _say(data.get("button"), 18), "address": _address(data.get("address")), "state": "", "page": "", "day": "", "big": shown, "icon": ""}
    if kind == "web":
        c["title"] = _say(data.get("title"), 44)
        if not 8 <= len(c["address"]) <= 36:
            raise ValueError('"address" has to be a short made-up web address')
    if not c["title"] and kind not in ("notice", "ai"):
        raise ValueError('"title" is missing or too long')
    c["icon"] = screens.sign(" ".join((c["title"], c["address"].replace("-", " ").replace(".", " "))) if kind == "web" else c["title"],
                             {"web": "language", "install": "apps"}.get(kind, "person"))
    if kind == "payment":
        c["amount"] = c["amount"] or next((m.group(0) for r in rows for m in [re.search(r"\u20b9\s?[\d,]+", r["text"])] if m), "")
        states = [r["state"] for r in rows]
        c["state"] = "bad" if "bad" in states else "wait" if "wait" in states else "ok"
        if not c["amount"]:
            raise ValueError('"amount" is missing')
    source = c["address"] if kind == "web" else shown["text"]
    mark = _say(data.get("mark"), 40).strip(" \"'")
    at = source.lower().find(mark.lower()) if mark else -1
    if at < 0 and kind == "notice" and mark and mark.lower() in shown["sub"].lower():
        source, at = shown["sub"], shown["sub"].lower().find(mark.lower())
    if at >= 0 and len(mark) >= 2:
        mark = source[at:at + len(mark)]
    elif kind == "setting" and shown["state"] in ("on", "off"):
        mark = ""           # the switch itself is marked
    else:
        raise ValueError('"mark" has to be copied exactly from the row that "show" names')
    c["mark"] = mark
    line = _say(data.get("line"), 30).rstrip(". ")
    if not 4 <= len(line) or not 2 <= len(line.split()) <= 7:
        raise ValueError('"line" has to be 2 to 5 words, at most 24 letters')
    texts = " | ".join([c["title"], c["note"], c["address"], c["button"]] + [r[k] for r in rows for k in ("text", "sub", "from")])
    real = REAL.search(texts)
    if real:
        raise ValueError('"%s" is a real name and must not be on the screen' % real.group(0))
    if any(len(set(re.sub(r"\D", "", n))) > 2 for n in re.findall(r"(?<![\u20b9\d,])(?:\+?\d[ -]?){8,}", texts)):     # not 0000 0000
        raise ValueError("there must be no phone number on the screen")
    place, light, short = drawings.read_place(data)
    return {"photo": data.get("photo") is True, "kind": kind, "screen": c, "line": line, "place": place, "light": light, "short": short}


def question(title, subject, text, lately=()):
    """(the question for the writing AI, what takes its answer). lately: what the front matter says about the last pictures
    of our own, newest first (run.recent_art)."""
    words, example = drawings.place_words(lately)
    kinds = list(dict.fromkeys(a["kind"] for a in lately if a.get("kind")))[:3]
    return QUESTION % (title, subject or "(see the story)", re.sub(r"\s+", " ", text or "")[:1800], words, example,
                       KINDS_LATELY % ", ".join(kinds) if kinds else ""), read


def layouts(idea):
    """The layouts that work for this screen."""
    many = len(idea["screen"]["rows"]) > 1 and sum(len(r["text"]) for r in idea["screen"]["rows"][:3]) <= 170
    return [k for k in LAYOUTS if k != "stack" or (idea["kind"] in ("message", "notice", "ai") and many)]


def device(title, text, lately=()):
    """The phone that suits the story, else the one the last picture did not have."""
    words = " %s %s " % (title, (text or "")[:600])
    for name, those in (("galaxy", r"\.?apk|android|galaxy|play store|sideload\w*"), ("iphone", r"iphone|ios \d*|ipad|app store")):
        if re.search(r"(?i)(?<!\w)(?:%s)(?!\w)" % those, words):
            return name
    return "iphone" if next((a["device"] for a in lately if a.get("device")), "") == "galaxy" else "galaxy"


def alt(idea):
    """What the picture shows, for people who cannot see it and for search engines."""
    c, kind = idea["screen"], idea["kind"]
    text = c["big"]["text"].rstrip(".") if c["big"] else ""
    return {"message": 'Example of a chat on a phone. %s: "%s"' % (c["title"], text),
            "call": 'Example of a call on a phone. %s: "%s"' % (c["title"], text),
            "payment": "Example of a payment on a phone: %s, %s. %s" % (c["title"], c["amount"], text),
            "notice": 'Example of a notification on a phone. %s: "%s"' % (c["big"]["from"] or "An app" if c["big"] else "", text),
            "setting": 'The phone setting "%s"%s' % (text, {"on": ", switched on", "off": ", switched off"}.get(c["big"]["state"] if c["big"] else "", "")),
            "install": 'Example of an app on a phone. "%s" wants to: %s' % (c["title"], text[:1].lower() + text[1:]),
            "web": "Example of a web page on a phone: " + c["address"],
            "ai": 'Example of a chat with an AI: "%s"' % text}[kind] + ". Our note: %s." % idea["line"]


# ----------------------------------------------------------------------------- the pen and our line
def _ring(size, box, seed, thick, colour):
    """A circle drawn by hand with a marker round `box`."""
    r, m = random.Random(seed), Image.new("L", (size[0] * 2, size[1] * 2))
    d = ImageDraw.Draw(m)
    cx, cy, a, b = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2, (box[2] - box[0]) / 2, (box[3] - box[1]) / 2
    p = [r.uniform(0, 6.28) for _ in range(3)]
    for i in range(900):
        t = i / 900
        g = math.radians(-118 + 402 * t)
        k = (1 + 0.030 * math.sin(2 * g + p[0]) + 0.018 * math.sin(3 * g + p[1])) * (1.07 - 0.16 * t)
        x, y = 2 * (cx + a * math.cos(g) * k), 2 * (cy + b * math.sin(g) * k)
        w = thick * (0.62 + 0.38 * math.sin(math.pi * min(1, t * 1.15 + 0.12))) * (0.9 + 0.1 * math.sin(9 * t + p[2]))
        d.ellipse((x - w, y - w, x + w, y + w), fill=245)
    out = Image.new("RGBA", size, tuple(colour) + (0,))
    out.putalpha(m.reduce(2))
    return out


def _under(size, boxes, seed, thick, colour):
    """A line drawn by hand under each of `boxes`. Under small letters everything about it is smaller: it would run through them, and
    what we advise would look crossed out."""
    m = Image.new("L", (size[0] * 2, size[1] * 2))
    d, r = ImageDraw.Draw(m), random.Random(seed)
    for left, up, right, low in boxes:
        bow, p, s = r.uniform(6, 11), r.uniform(0, 1), min(1, (low - up) / 100)
        for i in range(700):
            t = i / 700
            x, y = 2 * (left - 8 + (right - left + 16) * t), 2 * (low + 0.27 * (low - up) - s * (bow * math.sin(math.pi * t) - 5 * math.sin(5 * t + p)))
            w = thick * s ** 0.5 * (0.55 + 0.45 * math.sin(math.pi * min(1, t * 0.9 + 0.16)))
            d.ellipse((x - w, y - w, x + w, y + w), fill=245)
    out = Image.new("RGBA", size, tuple(colour) + (0,))
    out.putalpha(m.reduce(2))
    return out


PILLS = {"warning": (226, 32, 48), "advice": (44, 80, 230), "good": (16, 138, 84)}


def _pill(line, tone, size=86):
    """Our own line, as a label. Drawn twice as large, like the card, and never wider than the social image."""
    while screens.long(line, size, 700) > 1750:
        size -= 2
    s = screens.Sheet(screens.long(line, size, 700) + 1.5 * size, size * 1.92, 1.0)
    s.box(0, 0, s.w, s.h, s.h / 2, PILLS[tone])
    s.text(s.w / 2, size * 1.31, line, size, 700, at="m", fill=screens.PAPER)
    return s.im


def _light(im, thing, cx, cy, angle, colour, much=0.30):
    """The light of a phone's screen on what is behind it."""
    k, room = 8, 420
    a = thing.getchannel("A").resize((thing.width // (2 * k), thing.height // (2 * k)))
    m = Image.new("L", (a.width + 2 * room // k, a.height + 2 * room // k))
    m.paste(a, (room // k, room // k))
    m = m.rotate(angle, Image.BICUBIC, expand=True).filter(ImageFilter.GaussianBlur(88 / k))
    full = Image.new("L", (im.width // k, im.height // k))
    full.paste(m, (round(cx / k - m.width / 2), round(cy / k - m.height / 2)))
    full = full.resize(im.size, Image.BICUBIC).point([round(v * much) for v in range(256)])
    top = max(max(colour), 1)
    glow = Image.new("RGB", im.size)
    glow.paste(tuple(round(v * 235 / top) for v in colour), mask=full)
    im.paste(ImageChops.screen(im, glow))


def _turned(x, y, angle):
    """Where a point (x, y) from the middle of a thing is after turning it."""
    a = math.radians(-angle)
    return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)


def _pieces(idea, most, tall):
    """(the card, where its marked words stand, how they are marked, its scale, our line, how high the card is, and the line), the
    card at most `most` x `tall` in the picture."""
    c = idea["screen"]
    card, marks, how = screens.card(idea["kind"], c, 2 * most, 2 * tall)
    k = min(1.0, 2 * most / (card.width - 2 * screens.ROOM), 2 * tall / (card.height - 2 * screens.ROOM))
    if k < 1:
        card = card.resize((round(card.width * k), round(card.height * k)), Image.LANCZOS)
        marks = [tuple(v * k for v in b) for b in marks]
    pill = _pill(idea["line"], c["tone"])
    return card, marks, how, k, pill, card.height / 2 - screens.ROOM * k, pill.height / 2


def _group(im, idea, pieces, cx, cy, angle, seed, side):
    """The card with its pen mark and our line under it, as one group with its middle at (cx, cy). side: to which side the line is
    moved, -1 to 1. Returns where the group ends."""
    card, marks, how, k, pill, high, low = pieces
    y = cy - (BETWEEN + low) / 2
    app_art._put(im, card, cx, y, angle, 0.60, 24, 26)
    if marks:
        app_art._put(im, _pen(card.size, marks, how, seed, idea["screen"], k), cx, y, angle, 0)
    wide, half = card.width / 2 - screens.ROOM * k, pill.width / 4
    dx, dy = _turned(side * max(0, wide / 2 - half + 30), high / 2 + BETWEEN + low / 2, angle)
    app_art._put(im, pill, min(max(cx + dx, half + 24), im.width - half - 24), y + dy, angle, 0.45, 13, 15)
    return y + dy + low / 2


def _room(b):
    """The ring round the marked words stands clear of them."""
    w, h = b[2] - b[0], b[3] - b[1]
    return b[0] - 0.09 * w - 8, b[1] - 0.36 * h, b[2] + 0.16 * w + 18, b[3] + 0.40 * h


def _pen(size, marks, how, seed, c, k=1.0):
    if how == "ring":
        return _ring(size, _room(marks[0]), seed, 19 * k, screens.paint(c))
    return _under(size, marks, seed, 20 * k, screens.paint(c))


def _stack(im, idea, seed, flip, end):
    """The messages themselves, large, one below the other, the important one marked. end: where the last one ends."""
    c, kind, rnd, room = idea["screen"], idea["kind"], random.Random(seed), screens.ROOM
    rows = c["rows"][:3] if c["big"] in c["rows"][:3] else [c["big"]]
    most, pill = (1020 if im.width > 1200 else 900), _pill(idea["line"], c["tone"])
    for px in (104, 96, 88, 80, 72, 66):            # letters of one size for all, as large as there is room
        things = [(r, *screens.card(kind, c, 2 * most, 9999, r, px, 2 * 700 if kind == "notice" else 0)) for r in rows]
        tall = sum(t[1].height / 2 - room + 20 for t in things) + pill.height / 2
        if tall <= end - 90:
            break
    y, edge = max(40, (end - tall) / 2 + 6), (im.width - min(im.width - 100, 1240)) / 2
    if not any(r["kind"] == "me" for r in rows):        # nobody answers from the right: the messages stand in the middle
        edge = max(edge, (im.width - max(t[1].width / 2 - room for t in things)) / 2)
    for r, card, marks, how in things:
        w, h = card.width / 2 - room, card.height / 2 - room
        mine, turn = r["kind"] == "me", rnd.uniform(-1.7, 1.7) if kind == "notice" else 0
        x = im.width - edge - w / 2 if mine else edge + w / 2
        if kind == "notice":
            x = im.width / 2 + rnd.uniform(-60, 60)
        app_art._put(im, card, x, y + h / 2, turn, 0.55, 20, 24)
        y += h + 20
        if r is c["big"]:
            if marks:
                app_art._put(im, _pen(card.size, marks, how, seed, c), x, y - 20 - h / 2, turn, 0)
            q = pill.width / 4
            at = (min(im.width - q - 30, max(q + 30, x + (-1 if mine else 1) * (w / 2 - 0.55 * q))), y + pill.height / 4 - 4)
            y += pill.height / 2 + 14
    app_art._put(im, pill, *at, 2 * flip, 0.45, 13, 15)
    return y


@functools.lru_cache(maxsize=None)
def _phone(which, wide):
    """(how high a phone of this width is, where its screen begins, how large a dp on it is), in the picture."""
    phone, box = devices.draw(Image.new("RGB", (1080, 2340), (40, 44, 60)), which, 2 * wide)
    return phone.height / 2, phone.height / 2 * box[1], phone.height / 2 * (box[3] - box[1]) / screens.H


def _stand(im, screen, which, wide, x, top, turn, tone, colour):
    """A phone with this screen in the picture, its upper edge at `top` before it is turned."""
    phone, _ = devices.draw(screen, which, 2 * wide, tone, colour)
    y = top + phone.height / 4
    _light(im, phone, x, y, turn, screen.resize((1, 1), Image.BOX).getpixel((0, 0)))
    app_art._put(im, phone, x, y, turn, 0.60, 32, 36)


def _over(im, idea, which, flip, tone, colour, dark, seed):
    """The phone in the middle, the card across it. Nothing stands half behind the card: the phone leaves a gap for it, and of
    what comes before it, as much is shown as there is room for. Returns where the group ends."""
    w, h = im.size
    c, kind, low, wide, air = idea["screen"], idea["kind"], h * (0.94 if im.size == WIDE else 0.77), 560, 30
    high, first, dp = _phone(which, wide)
    top = {"install": (h if im.size == WIDE else h * 0.80) - 24 - high,             # its question is at the lower end of the screen
           "call": 10, "payment": -130 if im.size == WIDE else -156, "notice": 30}.get(kind, 70 if im.size == WIDE else 84)
    show = lambda **k: screens.KINDS[kind](dict(c, day="", **k), dark)
    most, tall = (980, 330) if im.size == WIDE else (900, 300)
    if kind in ("call", "payment"):             # the face, the amount and who got it stay free
        begin = top + first + {"call": 138, "payment": 347}[kind] * dp + 12
        pieces = _pieces(idea, most, min(tall, low - begin - BETWEEN - 89) if kind == "payment" else 250 if im.size == WIDE else 200)
        screen = show(rows=[])[0]
        begin = begin if kind == "payment" else low - pieces[5] - BETWEEN - pieces[6]
    else:
        at = next((n for n, r in enumerate(c["rows"]) if r is c["big"]), 0)
        begin = 0 if kind == "install" else top + first + (show(rows=c["rows"][at:], gap=2)[1] - 1) * dp
        pieces = _pieces(idea, most, min(tall, low - begin - 2 * air - BETWEEN - 89))
        gap = (pieces[5] + BETWEEN + pieces[6] + 2 * air) / dp
        for n in range(at + 1):
            screen, spot = show(rows=c["rows"][n:], gap=gap)
            begin = top + first + (spot - gap / 2) * dp + air
            if begin + pieces[5] + BETWEEN + pieces[6] <= low:
                break
    _stand(im, screen, which, wide, w / 2 + 45 * flip, top, -4 * flip, tone, colour)
    return _group(im, idea, pieces, w / 2 - 25 * flip, begin + (pieces[5] + BETWEEN + pieces[6]) / 2, 2.5 * flip, seed, 0.9 * flip)


def draw(idea, layout="right", seed=1, place=None, which="galaxy", size=WIDE):
    """(the finished picture, where the important things end in it, 0 top to 1 bottom). place: the drawn place behind it
    (drawings.py), or None: then one of app_art's patterns. In the social image the phone always stands in the middle."""
    rnd = random.Random(seed)
    w, h = size
    c, kind = idea["screen"], idea["kind"]
    layout = layout if layout in layouts(idea) else "right"
    layout = "over" if size != WIDE and layout != "stack" else layout
    flip = -1 if layout == "left" or (layout in ("over", "stack") and rnd.random() < 0.5) else 1
    colours = drawings.LIGHTS[idea["light"]][2]
    if not place:
        im = app_art.ground(app_art.palette(Image.new("RGB", (64, 64), colours[0]), (), "deep"), rnd, rnd.choice(("silk", "glass", "hills", "aurora", "soft")), size)
    dark, tone = kind in ("message", "setting", "ai") and rnd.random() < 0.3, rnd.choice(("natural", "silver", "graphite"))
    middle = h * (0.51 + rnd.uniform(-0.02, 0.02))

    def on(im):
        """Everything in front of the background. Returns where it ends."""
        if layout == "stack":
            return _stack(im, idea, seed, flip, h if size == WIDE else h * TALL_END)
        if layout == "over":
            return _over(im, idea, which, flip, tone, colours[0], dark, seed)
        _stand(im, screens.KINDS[kind](c, dark)[0], which, 505, w / 2 + 430 * flip, h - 24 - _phone(which, 505)[0] if kind == "install" else 112, -6 * flip, tone, colours[0])
        return _group(im, idea, _pieces(idea, 860, 420), w / 2 - 300 * flip, middle, 3 * flip, seed, 0.75 * flip)
    if place:
        seen = places.free(on, size, 1.0 if size == WIDE else 0.85)
        im = places.behind(place, size, seed, {"right": "left", "left": "right"}.get(layout, ""), idea["light"], seen=seen)
    return im, on(im) / h


# ----------------------------------------------------------------------------- the last look
CHECK = """These %d pictures were made for an article on a tech blog (in order, id 0 to %d). They show the story the way people see it on their
phone. The names, messages and addresses on them are examples we made up on purpose, next to them is a short comment from us.
Look at them like a careful editor, just before they are published. Do not judge taste.

HEADLINE: %s
STORY: %s

For each picture answer:
- "shows": what it shows, in 5 to 15 words.
- "clean": false if large words are cut off, covered by something, or cannot be read. Small things on the phone do not matter, nor
  does a phone that runs off the edge of the picture.
- "tells": 0 to 10, how well somebody who sees only the headline and this picture gets what the article is about.
- "wrong": what on it says something else than the story, is bad advice, or makes no sense, in a few words. An example the story does
  not mention is fine as long as it fits. "" if nothing is wrong.
- "real": the name of a real company, bank, app or person whose name or logo is on it, "" if there is none.

Answer with JSON only: {"images": [{"id": 0, "shows": "...", "clean": true, "tells": 9, "wrong": "", "real": ""}]}"""
MIN_TELLS = 6


def check_question(title, text, count):
    """(the question for the AI that looks at the finished pictures, what takes its answer: [why not, or ""])."""
    def accept(answer):
        data = drawings.read_json(answer)
        rows = {int(r["id"]): r for r in (data.get("images") if isinstance(data, dict) else data)}
        if set(rows) != set(range(count)):
            raise ValueError("not every picture was looked at")
        out = []
        for i in range(count):
            r = rows[i]
            wrong, real = (str(r.get(k) or "").strip(" .").strip() for k in ("wrong", "real"))
            try:
                tells = float(r.get("tells"))
            except (TypeError, ValueError):
                tells = 0
            out.append("words covered or cut off" if r.get("clean") is not True else wrong if wrong.lower() not in drawings.NOTHING else
                       "a real name: " + real if real.lower() not in drawings.NOTHING else "does not tell the story" if tells < MIN_TELLS else "")
        return out
    return CHECK % (count, count - 1, title, re.sub(r"\s+", " ", text or "")[:900]), accept
