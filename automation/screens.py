"""The screens of the pictures that tell a story (story_art.py): a scam message, a call, a payment that failed, a warning, a
switch in the settings, an app that wants to be installed, a false web page, a chat with an AI. Drawn here, so that the words on
them are right and no real company's app or logo is shown. Each comes twice: as the whole screen of a phone, and its one
important piece as a large card.

Sizes are in dp, as on a phone 360 wide; a Sheet draws them z times as large."""
import functools
import os
import re

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
FONTS = {400: "GoogleSans-Regular.ttf", 600: "GoogleSans-SemiBold.ttf", 700: "GoogleSans-Bold.ttf"}
# Material Symbols Rounded, filled (Google, Apache 2.0): the signs in assets/Icons.ttf
ICONS = dict((n, chr(int(c, 16))) for n, c in (x.split(":") for x in """
account_balance:e84f add_call:e0e8 admin_panel_settings:ef3d android:e859 apartment:ea40 apps:e5c3 arrow_back:e5c4 auto_awesome:e65f
backup:e864 battery_saver:efde bedtime:ef44 block:e14b bluetooth:e1a7 bolt:ea0b bug_report:e868 calendar_month:ebcc call:e0b0
call_end:e0b1 camera_alt:e3b0 campaign:ef49 cancel:e5c9 celebration:ea65 chat:e0b7 check:e5ca check_circle:e86c checklist:e6b1
chevron_right:e409 close:e14c cloud:e2bd contacts:e0ba credit_card:e870 currency_rupee:eaf7 data_usage:e1af delete:e872 description:e873
dialpad:e0bc directions_car:e531 do_not_disturb_on:e644 download:e171 edit:e3c9 electric_bolt:ec1c error:e000 explore:e87a
fingerprint:e90d flag:e153 flight:e539 folder:e2c7 gavel:e90e group:e7ef headphones:f01f health_and_safety:e1d5 help:e887 history:e28e
home:e88a image:e3f4 info:e88e install_mobile:eb72 key:e73c keyboard_arrow_down:e313 language:e894 light_mode:e518 link:e157
local_police:ef56 local_shipping:e558 location_on:e0c8 lock:e897 lock_open:e898 mail:e158 map:e55b mark_email_unread:f18a memory:e322
menu_book:ea19 mic:e029 mic_off:e02b more_vert:e5d4 movie:e02c music_note:e3a1 notifications:e7f4 notifications_off:e7f6 package_2:f569
password:f042 pause:e034 payments:ef63 person:e7fd phishing:ead7 photo_camera:e3b0 play_arrow:e037 policy:ea17 public:e80b qr_code_2:e00a
receipt_long:ef6e redeem:e8b1 restaurant:e56c router:e328 savings:e2eb schedule:e8b5 school:e80c screen_share:e0e2 search:e8b6 send:e163
settings:e8b8 share:e80d shield:e9e0 shopping_cart:e8cc sim_card:e32b smart_toy:f06c smartphone:e32c sms:e625 speed:e9e4
sports_esports:ea28 star:e838 storage:e1db storefront:ea12 support_agent:f0e2 sync:e627 thumb_up:e8dc translate:e8e2 trending_up:e8e5
tune:e429 tv:e333 update:e923 verified_user:e8e8 videocam:e04b videocam_off:e04c visibility:e8f4 visibility_off:e8f5 volume_up:e050
warning:e002 wifi:e63e wifi_off:e648 work:e8f9
""".split()))
# which sign goes with which words; the first line that fits counts, a * stands for any ending
SIGNS = tuple(x.split(": ") for x in """
local_police: police*|officer|cbi|cyber cell|customs|narcotics|inspector
gavel: court|judge|lawyer|legal|arrest
bolt: electric*|power|bijli|meter
qr_code_2: qr
visibility_off: read receipt|last seen|hidden|hide|private|privacy|incognito
directions_car: traffic|car|vehicle|driving|taxi|toll|fastag|challan
school: school|college|exam|student|university|teacher
work: job|work|hr|recruit*|employer|salary
local_shipping: parcel|courier|deliver*|post office|package|shipment
account_balance: bank*|kyc|account|loan|insurance
receipt_long: tax|refund|bill|invoice|receipt|fine|fee
password: otp|one-time|pin|passcode|verification|login code|code
credit_card: card number|credit|debit|cvv|atm|card expir*
payments: upi|pay*|money|cash|wallet|rupee|autopay
key: password|passkey|sign-?in|login|log in
fingerprint: finger*|face|biometric*|app lock|screen lock
sms: sms|message|text|chat
contacts: contact|phone book|friend
call: call|phone number|dial*
mic: mic|microphone|record*|voice|listen|audio
photo_camera: camera|selfie
image: photo|picture|gallery|image
videocam: video
location_on: location|gps|map|address
notifications: notif*|alert|remind*
apps: other app|on top|over app|all app|app list
folder: file|folder|document
install_mobile: unknown app|unknown source|install*|sideload*|outside the
download: download|apk
update: update|upgrade|version|patch
backup: back-?up|restore|sync*
cloud: cloud|server|online storage
battery_saver: battery|charg*
wifi: wi-?fi|hotspot|router|internet|network|broadband
bluetooth: bluetooth|nearby|pair*
sim_card: sim|e-?sim|telecom*|recharge|mobile data|operator
shield: secur*|protect*|safe*|virus|malware|scan*|spam
redeem: gift|prize|reward|lottery|winner|card|greeting|coupon|offer|voucher
shopping_cart: shopping|order|cart|sale
storefront: shop|store|seller|stall|merchant|market
health_and_safety: hospital|health*|doctor|clinic|medical
flight: flight|travel|visa|trip|airline|hotel
home: home|rent|landlord|house
group: group|family|community
trending_up: invest*|stock|trading|share market|profit|crypto*
support_agent: support|help ?desk|customer care|agent|assistant
smart_toy: robot|bot|ai
translate: translat*|language
music_note: music|song
movie: movie|film|series|stream*
sports_esports: game|gaming
mail: mail|e-mail|inbox
lock: lock*|encrypt*
admin_panel_settings: admin*|control|permission|accessibility
calendar_month: date|calendar|deadline|day
storage: space|memory|storage|gb
speed: speed|fast*|slow*
search: search|find
tune: option|setting|feature
language: web*|site|link|browser
apartment: office|company
""".strip().split("\n"))
INK, GREY, PAPER, LINE = (20, 23, 31), (98, 107, 124), (255, 255, 255), (226, 230, 239)
RED, GREEN, BLUE, AMBER = (214, 32, 46), (22, 158, 82), (52, 92, 240), (240, 150, 20)
FIELD = (236, 239, 246)                                     # the light ground of most screens
TONES = {"warning": RED, "advice": BLUE, "good": GREEN}     # the marked words and the pen


@functools.lru_cache(maxsize=256)
def font(size, weight=400):
    return ImageFont.truetype(os.path.join(ASSETS, FONTS[weight]), size)


@functools.lru_cache(maxsize=64)
def _signs(size):
    return ImageFont.truetype(os.path.join(ASSETS, "Icons.ttf"), size)


@functools.lru_cache(maxsize=None)
def _middle(name):
    """Where the middle of a sign is, seen from its foot on the left, for a size of 1. Measured on the sign itself: the font leaves
    more room above it than below, and some signs stand a little to one side."""
    im = Image.new("L", (480, 480))
    ImageDraw.Draw(im).text((120, 360), ICONS[name], font=_signs(240), fill=255, anchor="ls")
    left, top, right, bottom = im.point([255 * (v > 127) for v in range(256)]).getbbox()
    lean = -0.05 if name == "play_arrow" else 0                 # a triangle looks right a little further to the right
    return ((left + right) / 2 - 120) / 240 + lean, ((top + bottom) / 2 - 360) / 240


@functools.lru_cache(maxsize=256)
def _round(w, h, r, corners=(True,) * 4):
    """Mask of a box with round corners (top left, top right, bottom right, bottom left), smooth edges."""
    k = 4
    m = Image.new("L", (w * k, h * k))
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w * k - 1, h * k - 1), min(r, w / 2, h / 2) * k, fill=255, corners=corners)
    return m.resize((w, h), Image.LANCZOS)


def long(text, size, weight=400):
    return font(size, weight).getlength(text)


KEEP = re.compile(r"(?i)\b(?:day|step|part|no\.|rs\.?|version|page|android|ios|windows|gate|flat) (?=\d)|"
                  r"(?<=\d) (?=(?:am|pm|[kmgt]b|lakh|crore|million|days?|hours?|minutes?|january|february|march|april|may|june|july|august|"
                  r"september|october|november|december)\b)")


def flow(text, size, width, weight=400, mark="", strong=700):
    """The text in lines no wider than `width`: [[(words, marked?)]]. The lines are about the same length, so no word stands
    alone in the last one. mark: a part of the text that is set apart, on one line if it fits."""
    at = text.lower().find(mark.lower()) if mark else -1
    end = at + len(mark) if at >= 0 else -1
    if at >= 0:
        first, last = text.rfind(" ", 0, at) + 1, (text + " ").find(" ", end)
        if long(text[first:last], size, strong) <= width:
            text = text[:first] + text[first:last].replace(" ", "\0") + text[last:]
    text = KEEP.sub(lambda m: m.group(0).replace(" ", "\0"), text)
    words, pos = [], 0
    for w in text.split(" "):           # a word can be half marked: New-Year-Card.apk
        cuts = sorted({0, len(w)} | {min(max(at - pos, 0), len(w)), min(max(end - pos, 0), len(w))}) if at >= 0 else [0, len(w)]
        words.append([(w[a:b].replace("\0", " "), at >= 0 and pos + a >= at and pos + b <= end) for a, b in zip(cuts, cuts[1:])])
        pos += len(w) + 1
    of = lambda runs: sum(long(t, size, strong if m else weight) for t, m in runs)
    gap = long(" ", size, weight)

    def lines(most):
        out, now, have = [], [], 0
        for w in words:
            n = of(w)
            if now and have + gap + n > most:
                out.append(now)
                now, have = [], 0
            have += (gap if now else 0) + n
            now.append(w)
        return out + [now], max([sum(of(w) for w in ln) + gap * (len(ln) - 1) for ln in out + [now]])
    best, widest = lines(width)
    low, high = 0, width
    while high - low > 2 and len(best) > 1:     # as narrow as it gets with the same number of lines
        mid = (low + high) / 2
        got, w = lines(mid)
        if len(got) == len(best) and w <= mid:
            best, high = got, mid
        else:
            low = mid
    out = []
    for ln in best:
        runs = []
        for i, w in enumerate(ln):
            for j, (t, m) in enumerate(w):
                if i and not j:
                    if m and not runs[-1][1]:                 # the gap before the mark is not marked
                        runs[-1][0] += " "
                    else:
                        t = " " + t
                if runs and runs[-1][1] == m:
                    runs[-1][0] += t
                else:
                    runs.append([t, m])
        out.append([tuple(r) for r in runs])
    return out


class Sheet:
    """Something to draw a screen or a card on. Everything is given in dp and drawn z times as large."""

    def __init__(self, w, h, z=3.0, fill=None):
        self.w, self.h, self.z = w, h, z
        self.im = Image.new("RGBA", (round(w * z), round(h * z)), fill + (255,) if fill else (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)
        self.marks = []             # where the marked words stand: [(left, top, right, bottom)] in pixels
        self.last = True            # nothing stands behind them on their line

    def box(self, x, y, w, h, r=0, fill=PAPER, corners=(True,) * 4, see=255):
        size = (max(1, round(w * self.z)), max(1, round(h * self.z)))
        m = _round(*size, r * self.z, corners)
        layer = Image.new("RGBA", size, tuple(fill) + (0,))
        layer.putalpha(m.point([round(v * see / 255) for v in range(256)]) if see < 255 else m)
        self.im.alpha_composite(layer, (round(x * self.z), round(y * self.z))) if x >= 0 and y >= 0 else self.im.paste(layer, (round(x * self.z), round(y * self.z)), layer)

    def disc(self, x, y, r, fill=PAPER, see=255):
        self.box(x - r, y - r, 2 * r, 2 * r, r, fill, see=see)

    def text(self, x, y, words, size, weight=400, fill=INK, at="l", most=0):
        """Words on one line, y is the line they stand on, smaller if they are wider than `most`. Returns where they end."""
        while most and long(words, round(size * self.z), weight) > most * self.z:
            size *= 0.95
        f = font(round(size * self.z), weight)
        n = f.getlength(words)
        px = x * self.z - (n / 2 if at == "m" else n if at == "r" else 0)
        self.d.text((px, y * self.z), words, font=f, fill=tuple(fill), anchor="ls")
        return (px + n) / self.z

    def icon(self, x, y, name, size, fill=INK):
        """A sign with the middle of what is seen of it at (x, y), whatever room the font leaves round it."""
        s, (cx, cy) = round(size * self.z), _middle(name)
        self.d.text((x * self.z - cx * s, y * self.z - cy * s), ICONS[name], font=_signs(s), fill=tuple(fill), anchor="ls")

    def lines(self, x, y, flowed, size, lead, weight=400, fill=INK, colour=RED, strong=700):
        """Flowed text (sizes in pixels already fit). y: the first line. Marked words in their colour; their places are kept."""
        px = round(size * self.z)
        for i, ln in enumerate(flowed):
            at, base = x * self.z, (y + i * lead) * self.z
            for j, (t, m) in enumerate(ln):
                f = font(px, strong if m else weight)
                self.d.text((at, base), t, font=f, fill=tuple(colour if m else fill), anchor="ls")
                n = f.getlength(t)
                if m:
                    lead_in = n - f.getlength(t.lstrip())
                    self.marks.append((at + lead_in, base - px * 0.76, at + n, base + px * 0.06))
                    self.last = not "".join(r[0] for r in ln[j + 1:]).strip(" .,?")
                at += n


# ----------------------------------------------------------------------------- the whole screens
# Each one is given what stands on it (story_art.read) and gives (the picture, how far down the shown row is, in dp). With a "gap"
# so many dp stay free in the place of that row: the large card stands in front of the phone there (story_art._over).
W, H = 360, 780             # dp, a phone of today; drawn three times as large
DAY = {"field": FIELD, "paper": PAPER, "ink": INK, "grey": GREY, "line": LINE}
NIGHT = {"field": (14, 16, 24), "paper": (37, 41, 55), "ink": (241, 243, 249), "grey": (163, 171, 190), "line": (50, 55, 71)}


def _status(s, ink, clock="10:42"):
    s.text(25, 29, clock, 13.4, 600, ink)
    s.text(300, 28.6, "5G", 12, 600, ink, "r")
    s.icon(311.5, 24.4, "wifi", 15, ink)
    s.box(322, 18.6, 21, 11.4, 3.4, ink)
    s.box(323.3, 19.9, 18.4, 8.8, 2.3, s.ground)
    s.box(324.6, 21.2, 11.6, 6.2, 1.3, ink)
    s.box(343.6, 22.2, 1.7, 4.2, 0.8, ink)


def _glow(im, x, y, r, colour, power):
    """A soft light with its middle at (x, y), all in pixels."""
    far = [max(0.0, 1 - v / 180) for v in range(256)]                # Pillow's gradient has 181 at the edges of its square
    m = Image.radial_gradient("L").resize((round(r * 2),) * 2).point([round(power * f * f * (3 - 2 * f)) for f in far])
    im.paste(colour, (round(x - r), round(y - r)), m)


def _page(theme, clock="10:42"):
    s = Sheet(W, H, 3.0, theme["field"])
    s.ground = theme["field"]
    return s


def _home(s, ink):
    s.box(W / 2 - 52, H - 14, 104, 4, 2, ink, see=210)


def _bubble(s, x, y, text, theme, size=15.3, most=252, mine=False, mark="", colour=RED, right=W - 14):
    """A message. Returns where it ends."""
    z = s.z
    fl = flow(text, round(size * z), (most - 28) * z, 400, mark)
    wide = max(sum(long(t, round(size * z), 700 if m else 400) for t, m in ln) for ln in fl) / z + 28
    high = len(fl) * size * 1.35 + 20
    x = right - wide if mine else x
    s.box(x, y, wide, high, 15, BLUE if mine else theme["paper"], (True, True, not mine, mine))
    round_off = (x + wide - 15, y + high - 15, 15, 15) if mine else (x, y + high - 15, 15, 15)
    s.box(*round_off, 4, BLUE if mine else theme["paper"])
    s.lines(x + 14, y + 10 + size * 1.02, fl, size, size * 1.35, 400, PAPER if mine else theme["ink"], colour)
    return y + high


def _split(name):
    """A file's name without its ending, and the ending."""
    stem, dot, end = name.rpartition(".")
    return (stem, dot + end) if dot and len(end) <= 5 else (name, "")


def _file_wide(name):
    """How wide a file's card is, in dp."""
    return min(292, max(200, long(name, 153, 700) / 10 + 84))


def _file(s, x, y, name, size, theme, k=1.0, mark="", colour=RED):
    """A file in a chat, 63 dp high, k times as large."""
    u = lambda v: v * k
    text, end = _split(name)
    px, w = u(15.3), _file_wide(name)
    room = w - 76
    while long(name, round(px * s.z), 700) > u(room) * s.z:
        px *= 0.95
    s.box(x, y, u(w), u(63), u(15), theme["paper"], (True, True, True, False))
    s.box(x, y + u(48), u(15), u(15), u(4), theme["paper"])
    s.box(x + u(12), y + u(12), u(39), u(39), u(10), theme["line"])
    s.icon(x + u(31.5), y + u(31.5), "android" if end.lower() == ".apk" and mark else "description", u(24), (74, 100, 236))
    fl = flow(name, round(px * s.z), u(room) * s.z * 1.02, 600, mark or "", 700)
    s.lines(x + u(62), y + u(30.5), fl[:1], px, 0, 600, theme["ink"], colour)
    s.text(x + u(62), y + u(48.5), size, u(11.8), 400, theme["grey"])


def _link(s, x, y, address, theme, k=1.0, mark="", colour=RED, most=262):
    """A link in a chat. Returns (where it ends, how wide it is)."""
    u = lambda v: v * k
    px = u(14.6)
    while long(address, round(px * s.z), 600) > u(most - 52) * s.z:
        px *= 0.95
    fl = flow(address, round(px * s.z), 9e9, 600, mark, 700)
    wide = sum(long(t, round(px * s.z), 700 if m else 600) for t, m in fl[0]) / s.z + u(52)
    s.box(x, y, wide, u(42), u(15), theme["paper"], (True, True, True, False))
    s.box(x, y + u(27), u(15), u(15), u(4), theme["paper"])
    s.icon(x + u(23), y + u(21), "link", u(19), (74, 100, 236))
    s.lines(x + u(38), y + u(26.3), fl, px, 0, 600, (52, 84, 226), colour)
    return y + u(42), wide


def message(c, dark=False):
    """A chat. rows: what was written; kind "me" (the phone's owner), "file" or "link"."""
    t = NIGHT if dark else DAY
    s = _page(t)
    s.box(0, 0, W, 106, 0, t["paper"])
    s.box(0, 106, W, 0.8, 0, t["line"])
    s.ground = t["paper"]
    _status(s, t["ink"])
    s.icon(25, 74, "arrow_back", 23, t["ink"])
    s.disc(68, 74, 19.5, (186, 194, 211) if not dark else (88, 96, 118))
    s.icon(68, 74, c.get("icon") or "person", 25, PAPER)
    s.text(98, 71.5, c["title"], 16, 600, t["ink"], most=222)
    s.text(98, 88.5, c["note"], 11.7, 400, RED if c["tone"] == "warning" and not dark else (255, 120, 126) if c["tone"] == "warning" else t["grey"], most=222)
    s.icon(337, 74, "more_vert", 21, t["grey"])
    s.box(W / 2 - 28, 122, 56, 20.5, 10.2, t["line"])
    s.text(W / 2, 136.6, "Today", 11.3, 600, t["grey"], "m")
    spot, gap = 190, c.get("gap", 0)
    y = 157
    for r in c["rows"]:
        top = y
        if gap and r is c["big"]:
            y += gap + 8
        elif r["kind"] == "file":
            _file(s, 14, y, r["text"], r["sub"] or "4.8 MB", t, mark=_split(r["text"])[1] if r is c["big"] else "")
            y += 63 + 8
        elif r["kind"] == "link":
            y = _link(s, 14, y, r["text"], t)[0] + 8
        else:
            y = _bubble(s, 14, y, r["text"], t, mine=r["kind"] == "me") + 8
        spot = (top + y - 8) / 2 if r is c["big"] else spot
    if not gap:
        s.text(20 if c["rows"][-1]["kind"] != "me" else W - 20, y + 9, "10:41", 10.6, 400, t["grey"], "l" if c["rows"][-1]["kind"] != "me" else "r")
    s.box(14, H - 84, W - 78, 44, 22, t["paper"])
    s.text(34, H - 56.8, "Message", 14.7, 400, t["grey"])
    s.disc(W - 36, H - 62, 22, BLUE)
    s.icon(W - 35, H - 62, "send", 21, PAPER)
    _home(s, t["ink"])
    return s.im.convert("RGB"), spot


def _curve(*p, n=24):
    """Points of a smooth line through (start, pull, pull, end) pieces."""
    out = []
    for i in range(0, len(p) - 1, 3):
        a, b, c, d = p[i:i + 4]
        for k in range(n + 1):
            t = k / n
            u = 1 - t
            out.append(tuple(u ** 3 * a[j] + 3 * u * u * t * b[j] + 3 * u * t * t * c[j] + t ** 3 * d[j] for j in (0, 1)))
    return out


def _caller(size, look):
    """The dark outline of a caller in front of a bright window with blinds: nobody who could be recognised."""
    k = size[0] / 360
    w, h = size
    glow = Image.radial_gradient("L").resize((round(w * 2.1), round(w * 2.1)))
    g = Image.new("L", size, 255)
    g.paste(glow, (round(w * 0.58 - glow.width / 2), round(h * 0.36 - glow.height / 2)))
    steps = [(0, (118, 214, 255)), (60, (48, 148, 212)), (135, (15, 66, 112)), (255, (5, 20, 38))]
    lut = []
    for ch in range(3):
        for v in range(256):
            i = next(j for j in range(3) if v <= steps[j + 1][0])
            (a, p), (b, q) = steps[i], steps[i + 1]
            lut.append(round(p[ch] + (q[ch] - p[ch]) * (v - a) / (b - a)))
    im = Image.merge("RGB", [g] * 3).point(lut)
    bars = Image.new("L", size)
    d = ImageDraw.Draw(bars)
    for y in range(60, 480, 26):
        d.rectangle((0, y * k, w, (y + 8.5) * k), fill=52)
    im.paste((223, 245, 255), mask=bars.filter(ImageFilter.GaussianBlur(k)))
    man = Image.new("L", size)
    d = ImageDraw.Draw(man)
    P = lambda *q: d.polygon([(x * k, y * k) for x, y in q], fill=255)
    P(*_curve((-10, 612), (-4, 560), (82, 534), (140, 484), (154, 472), (152, 450), (150, 440)),            # shoulders and neck
      *_curve((210, 440), (208, 450), (206, 472), (220, 484), (278, 534), (364, 560), (370, 612)), (370, 800), (-10, 800))
    P(*_curve((120, 290), (116, 372), (142, 444), (180, 444), (218, 444), (244, 372), (240, 290)))         # the face
    P(*_curve((119, 338), (109, 332), (107, 342), (110, 357), (112, 371), (118, 381), (124, 379)))         # ears
    P(*_curve((241, 338), (251, 332), (253, 342), (250, 357), (248, 371), (242, 381), (236, 379)))
    if look == "officer":
        P(*_curve((66, 246), (62, 212), (116, 188), (180, 186), (244, 188), (298, 212), (294, 246), (292, 260), (274, 266), (256, 272)),
          *_curve((104, 272), (86, 266), (68, 260), (66, 246)))
        P((104, 266), (256, 266), (252, 306), (108, 306))
        P(*_curve((104, 300), (130, 292), (230, 292), (256, 300), (254, 320), (224, 336), (180, 336), (136, 336), (106, 320), (104, 300)))
    else:
        P(*_curve((116, 322), (104, 254), (136, 226), (182, 226), (230, 226), (256, 258), (244, 322)), (236, 296), (124, 296))     # hair
    if look == "agent":
        d.arc((106 * k, 214 * k, 254 * k, 372 * k), 180, 360, fill=255, width=round(9 * k))
        d.rounded_rectangle((98 * k, 300 * k, 120 * k, 352 * k), 9 * k, fill=255)
        d.rounded_rectangle((240 * k, 300 * k, 262 * k, 352 * k), 9 * k, fill=255)
        d.line([(x * k, y * k) for x, y in _curve((108, 346), (108, 398), (136, 412), (164, 408))], fill=255, width=round(6 * k))
    im.paste((5, 11, 20), mask=man.filter(ImageFilter.GaussianBlur(1.9 * k)))
    rim = Image.new("L", size)                          # the light of the window on one edge
    d = ImageDraw.Draw(rim)
    for line in ([_curve((240, 200), (276, 208), (296, 224), (294, 246)), _curve((240, 340), (238, 380), (224, 418), (204, 432))] if look == "officer"
                 else [_curve((214, 232), (240, 246), (252, 270), (246, 312)), _curve((241, 340), (238, 380), (224, 418), (204, 432))]):
        d.line([(x * k, y * k) for x, y in line], fill=170, width=round(2.6 * k))
    d.line([(x * k, y * k) for x, y in _curve((222, 486), (280, 534), (364, 560), (370, 612))], fill=150, width=round(2.6 * k))
    if look == "officer":
        d.ellipse((168 * k, 231 * k, 192 * k, 255 * k), fill=120)
    im.paste((190, 236, 255), mask=rim.filter(ImageFilter.GaussianBlur(1.5 * k)))
    return im


def call(c, dark=False):
    """A call. look: "officer", "agent" or "person" for a video call, "" for one without a picture. rows: what the caller says."""
    s = Sheet(W, H, 3.0, (9, 14, 30))
    if c["look"]:
        s.im.paste(_caller(s.im.size, c["look"]))
    else:
        for x, y, r, col in ((60, 120, 330, (62, 54, 190)), (330, 330, 300, (150, 42, 120)), (40, 700, 320, (18, 84, 150))):
            _glow(s.im, x * 3, y * 3, r * 3.3, col, 190)
    for top, high, a, b in ((0, 220, 225, 0), (H - 440, 440, 0, 250)):       # dark behind the words
        m = Image.linear_gradient("L").resize((s.im.width, round(high * 3))).point([round(a + (b - a) * min(1, v / (255 if a else 170))) for v in range(256)])
        s.im.paste((3, 9, 19), (0, round(top * 3)), m)
    s.ground = (3, 9, 19)
    _status(s, PAPER)
    s.text(W / 2, 77, c["title"], 23, 600, PAPER, "m", W - 40)
    s.text(W / 2, 97.5, "Video call \u00b7 27:14" if c["look"] else "Calling \u00b7 03:26", 13.2, 400, (205, 216, 232), "m")
    if c["note"]:
        n = long(c["note"], 36, 600) / 3 + 41
        s.box(W / 2 - n / 2, 110, n, 26, 13, (222, 58, 66) if c["tone"] == "warning" else (66, 76, 104))
        s.icon(W / 2 - n / 2 + 17, 123, "warning" if c["tone"] == "warning" else "info", 14.5, PAPER)
        s.text(W / 2 - n / 2 + 29, 127.3, c["note"], 12, 600, PAPER)
    if not c["look"]:
        s.disc(W / 2, 252, 66, (255, 255, 255), 34)
        s.disc(W / 2, 252, 54, (206, 214, 232))
        s.icon(W / 2, 252, c.get("icon") or "person", 70, (92, 102, 128))
    size, rows = 15.6, c["rows"][:3]
    tall = lambda r: len(flow(r["text"], round(size * 3), 244 * 3)) * size * 1.35 + 20
    y = H - 138 - sum(tall(r) + 9 for r in rows)
    spot = y
    for r in rows:
        spot = y + tall(r) / 2 if r is c["big"] else spot
        y = _bubble(s, 18, y, r["text"], DAY, size, 272, mark=c["mark"] if r is c["big"] else "") + 9
    for x, name, col, see in ((66, "mic", PAPER, 40), (142, "volume_up", PAPER, 40), (218, "videocam" if c["look"] else "dialpad", PAPER, 40), (294, "call_end", (226, 60, 66), 255)):
        s.disc(x, H - 76, 28, col, see)
        s.icon(x, H - 76, name, 27, PAPER)
    _home(s, PAPER)
    return s.im.convert("RGB"), spot


STATES = {"bad": ("close", RED), "ok": ("check", GREEN), "wait": ("schedule", AMBER), "ask": ("payments", BLUE)}


def _steps(s, x, y, wide, rows, theme, k=1.0, mark="", colour=RED, big=None):
    """What happened to a payment, step by step, on a card. Returns how high it is."""
    u = lambda v: v * k
    sub = k == 1.0
    step = u(58) if sub else u(46)
    high = u(20) + step * len(rows) + (0 if sub else u(6))
    s.box(x, y, wide, high, u(20), theme["paper"])
    for i, r in enumerate(rows):
        cy = y + u(10) + step * (i + 0.5) + (0 if sub else u(3))
        name, col = STATES[r["state"] if r["state"] in STATES else "ok"]
        if i + 1 < len(rows):
            for j in range(3):
                s.box(x + u(33), cy + u(19.5) + j * u(4.6), u(1.5), u(2.6), u(0.7), theme["line"] if theme is NIGHT else (196, 202, 216))
        s.disc(x + u(34), cy, u(15.5), col)
        s.icon(x + u(34), cy, name, u(20), PAPER)
        px = u(15.2)
        while long(r["text"], round(px * s.z), 700) > (wide - u(78)) * s.z:
            px *= 0.95
        fl = flow(r["text"], round(px * s.z), 9e9, 600, mark if r is big else "", 700)
        s.lines(x + u(61), cy + (u(5.4) if not (sub and r["sub"]) else -u(1.5)), fl, px, 0, 600, theme["ink"], colour)
        if sub and r["sub"]:
            s.text(x + u(61), cy + u(14), r["sub"], u(11.8), 400, theme["grey"], most=wide - u(78))
    return high


def payment(c, dark=False):
    """A payment: title says how it went, amount and note who got it, rows what happened step by step."""
    t = NIGHT if dark else DAY
    s = _page(t)
    _status(s, t["ink"])
    s.icon(25, 64, "arrow_back", 23, t["ink"])
    s.text(50, 69.5, c["page"] or "Payment", 17, 600, t["ink"])
    name, col = STATES[c["state"] if c["state"] in STATES else "bad"]
    s.disc(W / 2, 168, 53, col, 34)
    s.disc(W / 2, 168, 41, col)
    s.icon(W / 2, 168, name, 48, PAPER)
    s.text(W / 2, 252, c["title"], 20, 600, t["ink"], "m", W - 40)
    s.text(W / 2, 303, c["amount"], 44, 700, t["ink"], "m", W - 60)
    s.text(W / 2, 329, c["note"], 14, 400, t["grey"], "m", W - 40)
    if c["rows"]:
        _steps(s, 18, 362, W - 36, c["rows"][:3], t, mark=c["mark"], big=c["big"])
    s.box(18, H - 92, W - 36, 52, 26, BLUE)
    s.text(W / 2, H - 60.4, c["button"] or "Done", 16, 600, PAPER, "m")
    _home(s, t["ink"])
    return s.im.convert("RGB"), 372 + 58 * ((c["rows"].index(c["big"]) if c["big"] in c["rows"][:3] else 0) + 0.5)


def _notice(s, x, y, wide, r, k=1.0, mark="", colour=RED, dark=False, see=255, when="now"):
    """A notification. Returns how high it is."""
    u = lambda v: v * k
    t = NIGHT if dark else DAY
    a, b = round(u(15.6) * s.z), round(u(13.4) * s.z)
    head = flow(r["text"], a, (wide - u(32)) * s.z, 600, mark)[:2]
    body = flow(r["sub"], b, (wide - u(32)) * s.z, 400, mark)[:3] if r["sub"] else []
    high = u(50) + len(head) * u(20) + len(body) * u(18.5) + u(9)
    s.box(x, y, wide, high, u(22), (24, 27, 42) if dark else PAPER, see=see)
    s.box(x + u(16), y + u(14), u(23), u(23), u(7), c_of(r))
    s.icon(x + u(27.5), y + u(25.5), r["icon"] or "notifications", u(16), PAPER)
    s.text(x + u(47), y + u(30), r["from"] or "Notice", u(12.4), 600, t["grey"], most=wide - u(110))
    s.text(x + wide - u(17), y + u(30), when, u(11.6), 400, t["grey"], "r")
    s.lines(x + u(16), y + u(61), head, u(15.6), u(20), 600, t["ink"], colour)
    s.lines(x + u(16), y + u(61) + len(head) * u(20) - u(1.5), body, u(13.4), u(18.5), 400, t["grey"] if dark else (66, 74, 92), colour)
    return high


def sign(words, other="person"):
    """The sign that goes with a name or a line, by its words: "Electricity office" a flash, "Read your SMS messages" a message."""
    low = " %s " % words.lower()
    return next((name for name, those in SIGNS if re.search(r"(?<![a-z])(?:%s)s?(?![a-z])" % those.replace("*", "[a-z]*"), low)), other)


def c_of(r):
    """The colour of an app's small tile: red for a warning, else its own, always the same one."""
    if r["state"] == "bad":
        return (220, 50, 60)
    return ((52, 92, 240), (16, 150, 110), (132, 74, 226), (226, 120, 24), (20, 140, 190))[sum(map(ord, r["from"] or "x")) % 5]


def notice(c, dark=False):
    """The lock screen with up to three notifications. back: a picture of the place, out of focus."""
    s = Sheet(W, H, 3.0, (18, 22, 44))
    if c.get("back"):
        s.im.paste(c["back"].convert("RGB").resize(s.im.size, Image.BICUBIC))
        s.im.alpha_composite(Image.new("RGBA", s.im.size, (8, 10, 26, 104)))
    else:
        for x, y, r, col in ((40, 90, 360, (58, 70, 214)), (340, 420, 340, (186, 54, 140)), (60, 760, 330, (20, 120, 170))):
            _glow(s.im, x * 3, y * 3, r * 3.3, col, 210)
    s.ground = s.im.convert("RGB").crop((960, 50, 1040, 90)).resize((1, 1), Image.BOX).getpixel((0, 0))
    _status(s, PAPER, "")
    gap = c.get("gap", 0)
    if not gap:
        s.icon(W / 2, 76, "lock", 20, PAPER)
    s.text(W / 2, 122 if gap else 158, "10:42", 76, 600, PAPER, "m")
    s.text(W / 2, 184, c["day"], 15, 600, PAPER, "m")
    y = spot = 142 if gap else 226
    for i, r in enumerate(c["rows"][:3]):
        if gap and r is c["big"]:
            spot, y = y + gap / 2, y + gap
            continue
        high = _notice(s, 14, y, W - 28, r, mark=c["mark"] if r is c["big"] else "", see=240, when=("now", "2 min", "10:12")[i])
        spot = y + high / 2 if r is c["big"] else spot
        y += high + 9
    for x, name in ((52, "bolt"), (W - 52, "photo_camera")):
        s.disc(x, H - 74, 24, PAPER, 46)
        s.icon(x, H - 74, name, 24, PAPER)
    _home(s, PAPER)
    return s.im.convert("RGB"), spot


def _switch(s, x, y, on, k=1.0, theme=DAY):
    """A switch with its left end at x and its middle at y, 46 x 27 dp."""
    u = lambda v: v * k
    s.box(x, y - u(13.5), u(46), u(27), u(13.5), BLUE if on else ((196, 202, 216) if theme is DAY else (84, 91, 112)))
    s.disc(x + u(32.5 if on else 13.5), y, u(10.2), PAPER)


def _row(s, x, y, wide, r, theme, k=1.0, mark="", colour=RED, high=68):
    """One line of the settings: sign, words, switch."""
    u = lambda v: v * k
    cy, has = y + u(high / 2), r["state"] in ("on", "off")
    s.disc(x + u(33), cy, u(18.5), c_of(dict(r, **{"from": r["text"], "state": ""})))
    s.icon(x + u(33), cy, r["icon"] or "settings", u(22), PAPER)
    room = wide - u(64 + (62 if has else 18))
    px = u(15.8)
    while long(r["text"], round(px * s.z), 700) > room * s.z:
        px *= 0.95
    fl = flow(r["text"], round(px * s.z), 9e9, 600, mark, 700)
    s.lines(x + u(63), cy + (-u(1.5) if r["sub"] else u(5.5)), fl, px, 0, 600, theme["ink"], colour)
    if r["sub"]:
        small = u(12.2)
        while long(r["sub"], round(small * s.z)) > room * s.z:
            small *= 0.95
        s.text(x + u(63), cy + u(15.5), r["sub"], small, 400, theme["grey"])
    if has:
        _switch(s, x + wide - u(62), cy, r["state"] == "on", k, theme)
        q = s.z
        s.switch = ((x + wide - u(62)) * q, (cy - u(13.5)) * q, (x + wide - u(16)) * q, (cy + u(13.5)) * q)


def setting(c, dark=False):
    """A page of the settings. rows: its lines, with a switch where state is "on" or "off"."""
    t = NIGHT if dark else DAY
    s = _page(t)
    _status(s, t["ink"])
    s.icon(25, 64, "arrow_back", 23, t["ink"])
    s.icon(W - 27, 64, "search", 22, t["ink"])
    s.text(20, 128, c["title"], 28, 600, t["ink"], most=W - 40)
    if c["note"]:
        s.text(20, 150, c["note"], 13.4, 400, t["grey"], most=W - 40)
    rows, gap = c["rows"][:5], c.get("gap", 0)
    s.box(12, 170, W - 24, 68 * len(rows) + (gap - 68 if gap else 0) + 8, 24, t["paper"])
    y, spot = 174, 208
    for r in rows:
        high = gap if gap and r is c["big"] else 68
        if r is c["big"]:
            spot = y + high / 2
        if high == 68:
            if r is c["big"]:
                s.box(18, y + 2, W - 36, 64, 18, TONES[c["tone"]], see=26)
            _row(s, 14, y, W - 28, r, t)
        y += high
    _home(s, t["ink"])
    return s.im.convert("RGB"), spot


def _dialog(s, x, y, wide, c, k=1.0, mark="", colour=RED):
    """The question whether an app may be installed, and what it wants. Returns how high it is."""
    u = lambda v: v * k
    rows = [] if c.get("gap") else c["rows"][:3]
    high = u(98) + (u(c.get("gap", 0)) or len(rows) * u(40)) + u(76)
    s.box(x, y, wide, high, u(28), PAPER)
    s.box(x + u(20), y + u(20), u(52), u(52), u(15), (236, 74, 122))
    s.icon(x + u(46), y + u(46), c["icon"] or "redeem", u(33), PAPER)
    px = u(19)
    while long(c["title"], round(px * s.z), 700) > (wide - u(104)) * s.z:
        px *= 0.95
    s.text(x + u(84), y + u(43), c["title"], px, 700, INK)
    s.text(x + u(84), y + u(62), c["note"] or "This app wants to:", u(13.2), 400, GREY, most=wide - u(104))
    for i, r in enumerate(rows):
        cy = y + u(98) + u(40) * (i + 0.5)
        s.icon(x + u(36), cy, r["icon"] or "check", u(22), (74, 84, 106))
        px = u(15.4)
        while long(r["text"], round(px * s.z), 700) > (wide - u(80)) * s.z:
            px *= 0.95
        s.lines(x + u(60), cy + u(5.4), flow(r["text"], round(px * s.z), 9e9, 400, mark if r is c["big"] else "", 700), px, 0, 400, INK, colour)
    by = y + high - u(62)
    half = (wide - u(50)) / 2
    s.box(x + u(20), by, half, u(44), u(22), (232, 236, 245))
    s.text(x + u(20) + half / 2, by + u(27.4), "Cancel", u(14.8), 600, (62, 70, 90), "m")
    s.box(x + u(30) + half, by, half, u(44), u(22), BLUE)
    s.text(x + u(30) + half * 1.5, by + u(27.4), c["button"] or "Install", u(14.8), 600, PAPER, "m", half - u(16))
    return high


def install(c, dark=False):
    """An app that wants to be installed. rows: what it may do then."""
    s = Sheet(W, H, 3.0, (22, 27, 52))
    for x, y, r, col in ((50, 120, 340, (70, 82, 210)), (330, 380, 320, (160, 60, 150)), (60, 720, 320, (24, 110, 160))):
        _glow(s.im, x * 3, y * 3, r * 3.3, col, 200)
    names = ("call", "sms", "photo_camera", "mail", "map", "music_note", "calendar_month", "folder", "settings", "image", "cloud", "play_arrow")
    for i, n in enumerate(names):           # the apps behind the question
        x, y = 54 + 84 * (i % 4), 96 + 92 * (i // 4)
        s.box(x - 27, y - 27, 54, 54, 17, PAPER, see=52)
        s.icon(x, y, n, 29, (222, 228, 244))
    s.im.alpha_composite(Image.new("RGBA", s.im.size, (6, 8, 20, 120)))
    s.ground = (18, 22, 48)
    _status(s, PAPER)
    gap = c.get("gap", 0)
    high = 98 + (gap or 40 * len(c["rows"][:3])) + 76
    _dialog(s, 14, H - 34 - high, W - 28, c, mark=c["mark"])
    _home(s, PAPER)
    return s.im.convert("RGB"), H - 34 - high + 98 + (gap / 2 or 40 * ((c["rows"].index(c["big"]) if c["big"] in c["rows"][:3] else 0) + 0.5))


def _address(s, x, y, wide, c, k=1.0, mark="", colour=RED):
    """The address line of a browser, 44 dp high."""
    u = lambda v: v * k
    s.box(x, y, wide, u(44), u(22), PAPER)
    bad = c["tone"] == "warning"
    s.icon(x + u(24), y + u(22), "warning" if bad else "lock", u(19), RED if bad else (80, 90, 112))
    px = u(14.8)
    while long(c["address"], round(px * s.z), 700) > (wide - u(58)) * s.z:
        px *= 0.95
    s.lines(x + u(41), y + u(27.2), flow(c["address"], round(px * s.z), 9e9, 600, mark, 700), px, 0, 600, INK, colour)


def web(c, dark=False):
    """A web page. address: made up, title: its headline, rows: the boxes to fill in."""
    s = _page(DAY)
    s.box(0, 0, W, 102, 0, (224, 229, 240))
    s.ground = (224, 229, 240)
    _status(s, INK)
    gap = c.get("gap", 0)
    more = max(0, 46 + gap + 24 - 206) if gap else 0        # the page begins below the card then
    s.box(0, 102, W, 176 + more, 0, (36, 58, 150))
    for x, y, r, see in ((330, 130, 96, 26), (270, 270, 70, 20), (30, 262, 60, 18)):
        d = Sheet(W, 176 + more, 3.0)
        d.disc(x, y - 102 + more, r, PAPER, see)
        s.im.alpha_composite(d.im, (0, 306))
    if not gap:
        _address(s, 12, 46, W - 24, c, mark=c["mark"])
        s.disc(44, 148, 20, PAPER, 235)
        s.icon(44, 148, c["icon"] or "account_balance", 25, (36, 58, 150))
    fl = flow(c["title"], 66, (W - 48) * 3, 700)[:2]
    s.lines(24, 206 + more, fl, 22, 28, 700, PAPER)
    y = 300 + more
    for r in c["rows"][:3]:
        s.text(24, y + 12, r["text"], 13, 600, (70, 78, 98), most=W - 48)
        s.box(24, y + 20, W - 48, 46, 13, (206, 212, 226))
        s.box(25.2, y + 21.2, W - 50.4, 43.6, 12, PAPER)
        if r["sub"]:
            s.text(40, y + 48, r["sub"], 15, 400, (150, 158, 176), most=W - 80)
        y += 82
    s.box(24, y + 10, W - 48, 50, 14, (226, 60, 66) if c["tone"] == "warning" else BLUE)
    s.text(W / 2, y + 41, c["button"] or "Continue", 16, 700, PAPER, "m")
    _home(s, INK)
    return s.im.convert("RGB"), 46 + gap / 2 if gap else 68


def _spark(s, x, y, r):
    """The round sign of an AI."""
    d = round(2 * r * s.z)
    a = Image.linear_gradient("L").rotate(45).resize((d, d))
    s.im.paste(Image.composite(Image.new("RGB", (d, d), (230, 74, 150)), Image.new("RGB", (d, d), (84, 92, 246)), a),
               (round((x - r) * s.z), round((y - r) * s.z)), _round(d, d, d / 2))
    s.icon(x, y, "auto_awesome", r * 1.25, PAPER)


def chat(c, dark=False):
    """A chat with an AI. rows: kind "me" for the question, else the answer."""
    t = NIGHT if dark else DAY
    s = _page(t)
    if not dark:
        s.box(0, 0, W, H, 0, PAPER)
        s.ground = PAPER
        t = dict(DAY, paper=(238, 241, 249))
    _status(s, t["ink"])
    s.icon(25, 68, "arrow_back", 23, t["ink"])
    _spark(s, 62, 68, 15)
    s.text(86, 73.5, c["title"] or "AI assistant", 17, 600, t["ink"], most=W - 110)
    s.box(0, 96, W, 0.8, 0, t["line"])
    y = spot = 116
    gap = c.get("gap", 0)
    for r in c["rows"][:4]:
        top = y
        if gap and r is c["big"]:
            y += gap + 16
        elif r["kind"] == "me":
            y = _bubble(s, 14, y, r["text"], t, mine=True) + 16
        else:
            _spark(s, 27, y + 13, 11)
            fl = flow(r["text"], round(15.6 * 3), (W - 66) * 3, 400, c["mark"] if r is c["big"] else "")
            s.lines(48, y + 18.5, fl, 15.6, 22.5, 400, t["ink"], TONES[c["tone"]])
            y += len(fl) * 22.5 + 24
        spot = (top + y - 16) / 2 if r is c["big"] else spot
    s.box(14, H - 88, W - 28, 48, 24, t["paper"])
    s.text(34, H - 58.8, "Ask anything", 14.7, 400, t["grey"])
    s.disc(W - 40, H - 64, 18, BLUE)
    s.icon(W - 40, H - 64, "mic", 20, PAPER)
    _home(s, t["ink"])
    return s.im.convert("RGB"), spot


KINDS = {"message": message, "call": call, "payment": payment, "notice": notice, "setting": setting, "install": install, "web": web, "ai": chat}


# ----------------------------------------------------------------------------- the one piece, large
ROOM = 70       # pixels round a card, for the pen


def _bubble_card(text, mark, colour, most, tall, spark=False, mine=False, px=0):
    """A message as a card, in letters of `px`, or as large as fit. spark: an AI says it. mine: the phone's owner wrote it."""
    for px in (px,) if px else (132, 122, 112, 104, 96, 88, 82, 76):
        fl = flow(text, px, most - (2.85 if spark else 1.5) * px, 400, mark)
        lead = round(px * 1.3)
        if len(fl) * lead + px * 1.06 <= tall and (len(fl) <= 3 or px <= 88):
            break
    wide = max(sum(long(t, px, 700 if m else 400) for t, m in ln) for ln in fl) + 1.5 * px + (1.35 * px if spark else 0)
    s = Sheet(wide + 2 * ROOM, len(fl) * lead + px * 1.06 + 2 * ROOM, 1.0)
    w, h, r, fill = s.w - 2 * ROOM, s.h - 2 * ROOM, px * 0.74, BLUE if mine else PAPER
    s.box(ROOM, ROOM, w, h, r, fill, (True, True, not mine, mine or spark))
    if spark:
        _spark(s, ROOM + px * 1.1, ROOM + px * 1.14, px * 0.5)
    else:
        s.box(ROOM + w - r if mine else ROOM, ROOM + h - r, r, r, px * 0.17, fill)
    s.lines(ROOM + px * (2.1 if spark else 0.75), ROOM + px * 1.5, fl, px, lead, 400, PAPER if mine else INK, PAPER if mine else colour)
    return s


def paint(c):
    """The colour of the marked words and the pen: red for a warning or a step that went wrong."""
    return RED if c["big"] and c["big"]["state"] == "bad" else TONES[c["tone"]]


def card(kind, c, most=1700, tall=800, row=None, px=0, wide=0):
    """What tells the most on the screen (or this `row` of it), as a large card: (picture, where the marked words stand in it,
    "ring" or "line"). At most `most` x `tall` pixels, without the room round it. px: letters of this size. wide: as wide as that."""
    r, mark, col = row or c["big"], c["mark"] if row in (None, c["big"]) else "", paint(c)
    kind_of = r["kind"] if r else ""
    if kind == "message" and kind_of == "file":
        n = _file_wide(r["text"])
        k = min(px / 15.3 if px else 7.0, most / n)
        s = Sheet(n * k + 2 * ROOM, 63 * k + 2 * ROOM, 1.0)
        _file(s, ROOM, ROOM, r["text"], r["sub"] or "4.8 MB", DAY, k, mark, col)
    elif kind == "message" and kind_of == "link":
        k = px / 14.6 if px else 7.0
        s = Sheet(262 * k + 2 * ROOM, 42 * k + 2 * ROOM, 1.0)
        n = _link(s, ROOM, ROOM, r["text"], DAY, k, mark, col, min(240, most / k))[1]
        s.im = s.im.crop((0, 0, round(n + 2 * ROOM), s.im.height))
    elif kind in ("message", "call", "ai"):
        s = _bubble_card(r["text"], mark, col, most, tall, kind == "ai" and kind_of != "me", kind_of == "me", px)
    elif kind == "payment":
        k, rows = 5.6, c["rows"][:3]
        wide = min(most, max(long(x["text"], round(15.2 * k), 700) for x in rows) + 92 * k)
        s = Sheet(wide + 2 * ROOM, (26 + 46 * len(rows)) * k + 2 * ROOM, 1.0)
        _steps(s, ROOM, ROOM, wide, rows, DAY, k, mark, col, r)
    elif kind == "notice":
        k = 5.0 if wide else 6.0
        wide = wide or min(most, max(200 * k, long(r["text"], round(15.6 * k), 700) + 34 * k, 0.55 * long(r["sub"], round(13.4 * k)) + 34 * k))
        s = Sheet(wide + 2 * ROOM, 900 + 2 * ROOM, 1.0)
        high = _notice(s, ROOM, ROOM, wide, r, k, mark, col)
        s.im = s.im.crop((0, 0, s.im.width, round(high + 2 * ROOM)))
    elif kind == "setting":
        k = 5.4
        wide = min(most, max(long(r["text"], round(15.8 * k), 700), long(r["sub"], round(12.2 * k))) + (64 + 78) * k)
        s = Sheet(wide + 2 * ROOM, 74 * k + 2 * ROOM, 1.0)
        s.box(ROOM, ROOM, wide, 74 * k, 24 * k, PAPER)
        _row(s, ROOM, ROOM, wide, r, DAY, k, mark, col, 74)
        if not s.marks and r["state"] in ("on", "off"):
            a, b, c_, d = s.switch
            s.marks = [(a - 4, b - 2, c_ + 4, d + 2)]
            return s.im, s.marks, "ring"
    elif kind == "install":     # one of the things it wants
        k = 6.0
        wide = min(most, long(r["text"], round(15.8 * k), 700) + 82 * k)
        s = Sheet(wide + 2 * ROOM, 66 * k + 2 * ROOM, 1.0)
        s.box(ROOM, ROOM, wide, 66 * k, 22 * k, PAPER)
        _row(s, ROOM, ROOM, wide, dict(r, sub="", state="bad" if c["tone"] == "warning" else ""), DAY, k, mark, col, 66)
    else:
        k = 6.4
        wide = min(most, long(c["address"], round(14.8 * k), 700) + 70 * k)
        s = Sheet(wide + 2 * ROOM, 44 * k + 2 * ROOM, 1.0)
        _address(s, ROOM, ROOM, wide, c, k, mark, col)
    short = len(s.marks) == 1 and (s.marks[0][2] - s.marks[0][0]) < 3.4 * (s.marks[0][3] - s.marks[0][1])
    return s.im, s.marks, "ring" if short and s.last else "line"       # a ring would cut into the next word
