"""Places drawn for the background of our own pictures: a kitchen in the evening, a market, a desk at the window. places.py puts
them out of focus and gives them a light layer of colour, app_art.py and story_art.py stand phones and computers in front.

Our writing AI says where it is (read_place), an image model draws it ROUND times, and an AI that can look at pictures sees them as
they will stand behind a phone and chooses the best one (choose_question; places.best when none can look). As nobody sees more than
soft shapes and lights, small mistakes of the model do not matter.

The model is FLUX.2 [klein] 4B on Cloudflare Workers AI. Its free plan gives 10,000 "neurons" a day; a picture of SIZE takes
104 of them, an article 625. DAY_MAX keeps a day well below the free amount, so this never costs anything. The key is made
at dash.cloudflare.com -> Workers AI -> Use REST API and kept in two GitHub secrets (KEYS; admin -> Automation -> AI providers -> Cloudflare Workers AI);
a Cloudflare key under AI providers works as well. Without one, or if Cloudflare does not answer, the pictures get one of the
patterns of app_art.py behind them."""
import base64
import json
import os
import re
import time
import urllib.error
import uuid
from concurrent.futures import ThreadPoolExecutor

KEYS = ("CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_AI_TOKEN")
MODEL = "@cf/black-forest-labs/flux-2-klein-4b"
URL = "https://api.cloudflare.com/client/v4/accounts/%s/ai/run/%s"
SIZE = (1216, 688)
ROUND = 6           # drawn for one article, the best one is used
AT_ONCE = 3         # of them at the same time
DAY_MAX = 60        # pictures a day, about 6,300 neurons

# An image model draws what it reads, also after a "no" (the maker's own advice, docs.bfl.ml/guides). So a prompt says only what
# is there, and the parts of a place that name one of these are left out (_things). A camera and a lens by name look more like a
# photograph than the word "photo" (the same advice). Everything in it is sharp, because places.py puts it out of focus, and bright,
# because a dark drawing leaves nothing to see beside the phone: "cinematic" is a word for dark pictures.
STYLE = ("Shot on Sony A7 IV, 50mm lens, f/8, sharp from near to far, high dynamic range, bright exposure, soft light from one side. "
         "Lights near the left and the right edge, things near and far between them. Real, slightly worn materials, rich natural colours. "
         "A quiet, deserted moment, only things and lights.")
# A street drawn without a word about its houses gets shop signs. This is only for a place that is a street itself (_itself), or else
# there are houses painted like toys outside the window of a room.
FRONTS = " Doors, house fronts and stalls are old brick, plaster, wood and cloth in soft, weathered colours."
STREET = re.compile(r"(?i)\b(?:street|lane|alley|market|bazaar|arcade)\b")
NOT_DRAWN = re.compile(r"(?i)\b(?:no|not|nobody|never|none|without|people|persons?|m[ae]n|wom[ae]n|child|children|kids?|famil(?:y|ies)|crowds?|somebody|someone|vendors?|sellers?|"
                       r"shoppers?|customers?|passengers?|commuters?|neighbou?rs (?:who|sit|stand|talk)\w*|screens?|monitors?|laptops?|tablets?|smartphones?|phones?|computers?|"
                       r"televisions?|tvs?|sign(?:s|boards?)?|posters?|billboards?|labels?|letters|writing|words|text|logos?)\b")
# The light is what makes two places look different at a glance, so an article takes one the last ones did not have:
# (for the image model, when it suits, the two colours laid over the picture)
LIGHTS = {
    "morning": ("fresh morning sun coming in low, long soft shadows, pale blue and peach", "a new start, good news, a tip", ((70, 150, 255), (255, 160, 110))),
    "noon": ("bright midday sun, clear fresh colours, glints on metal and glass", "errands, people on their way", ((30, 140, 255), (255, 190, 70))),
    "golden": ("golden late afternoon sun, warm orange light and soft teal shadows", "calm, home, family, travel", ((20, 160, 190), (255, 140, 50))),
    "dusk": ("blue hour just after sunset, violet sky, many warm lit windows and lamps", "something is about to happen", ((90, 80, 255), (255, 110, 90))),
    "night": ("night, warm lamps near and many small lights far away, soft blue shadows", "a scam, a threat, somebody alone", ((40, 80, 255), (255, 60, 120))),
    "rain": ("rainy evening, street lamps and car lights with long reflections on wet ground and glass", "trouble, a loss, a failure", ((40, 110, 220), (150, 80, 230))),
    "lanterns": ("evening with strings of small warm lights and paper lanterns", "festivals, gifts, shopping, money", ((255, 130, 40), (225, 50, 150))),
    "pastel": ("bright airy room with large windows, cream, mint and pink", "health, order, help, learning", ((80, 210, 190), (255, 140, 180))),
    "neon": ("city evening with many small lights in pink, cyan and amber, their reflections on the ground", "apps, games, music, the internet", ((255, 50, 170), (30, 190, 255))),
    "green": ("sun falling through leaves, fresh greens, spots of light on the ground", "privacy, freedom, nature, maps", ((40, 180, 90), (255, 205, 80))),
}
REST_LIGHT, REST_PLACE = 4, 12      # a light and a place come back after this many pictures of our own


class DrawError(Exception):
    """Why there is no picture, in words for the admin: never the key or the account."""


def conf():
    """(account ID, token), or ("", "")."""
    account, token = (os.environ.get(n, "").strip() for n in KEYS)
    if not (account and token):
        account, _, token = os.environ.get("CLOUDFLARE_AI_KEY", "").strip().partition(":")   # as providers.py keeps it
    return (account, token) if account and token else ("", "")


def ready():
    return all(conf())


def _reason(e):
    """(Cloudflare's own error number, a short reason) from a failed answer."""
    try:
        err = (json.loads(e.read().decode("utf-8", "replace")).get("errors") or [{}])[0]
    except Exception:
        err = {}
    code, text = err.get("code"), re.sub(r"\s+", " ", str(err.get("message") or ""))
    if code == 3036:
        return code, "today's free pictures are used up"
    if code == 3040:
        return code, "Cloudflare is busy"
    if e.code in (401, 403) or code in (7003, 9109, 10000):
        return code, "Cloudflare does not accept the key or the account ID"
    return code, ("Cloudflare answered %d: %s" % (e.code, text[:120])).rstrip(": ")


def draw(http, prompt, size=SIZE, seed=1, wait=5):
    """One picture, as the bytes Cloudflare sends. Busy: tried twice more. Raises DrawError."""
    account, token = conf()
    if not token:
        raise DrawError("no Cloudflare key")
    edge = uuid.uuid4().hex
    body = "".join('--%s\r\nContent-Disposition: form-data; name="%s"\r\n\r\n%s\r\n' % (edge, k, v) for k, v in
                   (("prompt", prompt), ("width", size[0]), ("height", size[1]), ("seed", seed))) + "--%s--\r\n" % edge
    for n in range(3):
        try:
            raw = http(URL % (account, MODEL), data=body.encode("utf-8"), timeout=45, headers={
                "Authorization": "Bearer " + token, "Content-Type": "multipart/form-data; boundary=" + edge})
            return base64.b64decode(json.loads(raw)["result"]["image"])
        except urllib.error.HTTPError as e:
            code, why = _reason(e)
            if code != 3040 or n == 2:
                raise DrawError(why) from None
        except Exception as e:   # only its type: a message could hold the address with the account ID
            if n == 2:
                raise DrawError("no answer from Cloudflare (%s)" % type(e).__name__) from None
        time.sleep(wait)


def draw_round(http, prompt, seed):
    """ROUND pictures of one place: the bytes of those that came, at least one. Raises DrawError."""
    failed = []

    def one(n):
        if len(failed) >= AT_ONCE:      # Cloudflare is down: each of the others would only cost two more minutes
            return failed[0]
        try:
            return draw(http, prompt, SIZE, seed + n)
        except DrawError as e:
            failed.append(e)
            return e
    with ThreadPoolExecutor(AT_ONCE) as ex:
        got = list(ex.map(one, range(ROUND)))
    pics = [g for g in got if isinstance(g, bytes)]
    if not pics:
        raise got[0]
    return pics


def read_json(text):
    """An AI's answer: JSON, also between the marks of a code block or with a few words around it."""
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    first, last = text.find("{"), text.rfind("}")
    return json.loads(text if text.startswith(("{", "[")) or not 0 <= first < last else text[first:last + 1], strict=False)


# ----------------------------------------------------------------------------- where it is
# The moment comes first. Asked only for a place, an AI takes our example for it, or one that is special but has nothing to do with the
# story: an app that sends files stood in front of a funfair, then of a fruit market. "Why just there" ties the place to the story, and
# what most people do keeps it ordinary: without the one an app for notes stood in a laundromat, without the other somebody used a photo
# app to find a stolen bike.
PLACE = """- "moment": two short sentences. First %s. Then one ordinary person %s right now:
  who it is, where they are (at home, at work, on the way or on a trip), and why just there. Nothing far-fetched.%s
- "short": the place of this moment in 2 to 5 words. A reader should think: of course, there.
- "light": the one of these that suits the place and the moment:
%s
- "place": this place for an image model, in 20 to 40 words of plain English: first what it is, then what shines on the left and what
  on the right, because a phone covers its middle. One real, well lit place with things near and far that belong there, everything in
  focus. Never people, screens, signs or writing.
"""
LATELY = "\n  The last pictures on the blog showed: %s. Take a moment at another kind of place, not at one of these in another light."
EXAMPLE = '"moment": "...", "short": "...", "light": "%s", "place": "..."'
ASK = """A picture on a blog shows the app %s, and behind it, out of focus, a place where people use it.
WHAT THE APP DOES: %s

%s
Answer with JSON only: {%s}"""


def place_words(lately, moment=("how this happens to most people", "it happens to")):
    """(the part of a question that asks for the place, the same part of the example answer). lately: what the front matter
    says about the last pictures of our own (run.recent_art), newest first. moment: what fills the two gaps in its first line."""
    rest = [a["light"] for a in lately if a.get("light")][:REST_LIGHT]
    lights = {k: v for k, v in LIGHTS.items() if k not in rest}
    seen = list(dict.fromkeys(a["place"] for a in lately if a.get("place")))[:REST_PLACE]
    return (PLACE % (*moment, LATELY % "; ".join(seen) if seen else "", "\n".join("  %s: %s (%s)" % (k, v[0], v[1]) for k, v in lights.items())),
            EXAMPLE % next(iter(lights)))


def _words(text):
    return {w.rstrip("s") for w in re.findall(r"[^\W\d_]{3,}", text.lower())} - {"the", "and", "with"}


def read_place(data):
    """(place, light, short) from an AI's answer. Raises ValueError with the reason."""
    place = re.sub(r"\s+", " ", str(data.get("place") or "")).strip()
    if not 8 <= len(place.split()) <= 70:
        raise ValueError('"place" has to be 20 to 40 words')
    light = str(data.get("light") or "").strip().lower()
    short = " ".join(re.sub(r"[^\w ,'-]", "", str(data.get("short") or "")).split()[:6])
    if not _words(short) <= _words(re.split(r"[.;]", place)[0]):    # "On the left, a brass lamp": what is it? The image model has to know
        place = "%s. %s" % (short, place)
    return place, light if light in LIGHTS else "dusk", short or " ".join(place.split()[:6])


def place_question(name, about, lately):
    """(the question where an app is used, what takes its answer: (place, light, short))."""
    words, example = place_words(lately, ("what most people use this app for", "who needs it for that"))
    return ASK % (name, re.sub(r"\s+", " ", about or "")[:500], words, example), lambda answer: read_place(read_json(answer))


def _things(place):
    """The place without the parts that name somebody, a screen or writing. What it is ("a family kitchen") stays."""
    place = re.sub(r"(?i)\b(?:crowded|busy|bustling|packed(?! with))\b", "quiet", place.rstrip(",. "))
    parts = re.split(r"(,\s*(?:and\s+|with\s+)?|;\s*|\.\s+|\s+(?:and|with|while|where)\s+)", place)
    out = parts[0]
    for join, part in zip(parts[1::2], parts[2::2]):
        if not NOT_DRAWN.search(part):
            out += join + part
    return out


def _itself(place):
    """What the place is, without what stands there and what can be seen from there: "a window over a quiet street" is a window."""
    return re.split(r"(?i)[,;.]|\b(?:with|and|where|while|overlooking|above|over|facing|opposite|near|beside|behind|by|off|next to|outside|looking|seen)\b", place)[0]


def prompt(place, light):
    """What the image model is asked for."""
    place = _things(re.sub(r"(?i)\s*\b(?:blurred|blurry|blurring|unfocused|out[ -]of[ -]focus|(?:all )?in (?:soft|sharp) focus)\b,?", "", place).strip())     # places.py does that
    return "%s. %s. %s%s" % (place[:1].upper() + place[1:], LIGHTS[light][0].capitalize(), STYLE, FRONTS if STREET.search(_itself(place)) else "")


# ----------------------------------------------------------------------------- which drawing is the best
CHOOSE = """These %d pictures (in order, id 0 to %d) are backgrounds for one picture on a blog, out of focus on purpose, as behind a portrait.
The black shape is where the phone will stand.

THE PLACE: %s
ITS LIGHT: %s

For each picture answer:
- "shows": what can be told on the left of the phone and what on its right, in 5 to 15 words.
- "person": true if a person or an animal can still be recognised.
- "writing": true if letters, numbers or a logo can still be made out.
- "odd": what would look wrong to a reader, in a few words, such as houses in the colours of toys. "" if nothing does.

Then put them in order, the best background first. This is what counts, the first thing most:
1. Lamps, windows or other bright spots can be seen both on the left and on the right of the phone.
2. It is rich: near and far things, warm and cold colours. No large part is nearly black, a bare wall or an empty surface.
3. It looks like a photograph taken with an expensive camera, and one can still tell what place it is.
4. It is this place in this light.

Answer with JSON only: {"images": [{"id": 0, "shows": "...", "person": false, "writing": false, "odd": ""}], "order": [2, 0, 1]}"""
NOTHING = ("", "none", "no", "nothing", "n/a", "false", "null")     # an AI's words for an empty answer


def choose_question(place, light, count):
    """(the question which of `count` drawings makes the best background, what takes its answer: (the numbers of those that can be
    used, the best one first; what it saw in each; {number: what is wrong with it})). One in which somebody or writing can still be
    recognised is never used. One with something odd goes behind all the others: it still looks better than a pattern."""
    def accept(answer):
        data = read_json(answer)
        rows, order = {int(r["id"]): r for r in data["images"]}, list(dict.fromkeys(int(n) for n in data["order"]))
        if set(rows) != set(range(count)) or not set(order) <= set(rows):
            raise ValueError("not every picture was looked at")
        never, odd = {}, {}
        for n, r in rows.items():
            strange = re.sub(r"\s+", " ", str(r.get("odd") or "")).strip(" .")
            if r.get("person") is not False or r.get("writing") is not False:
                never[n] = "somebody is in it" if r.get("person") is not False else "writing"
            elif strange.lower() not in NOTHING:
                odd[n] = strange[:80]
        shows = {n: re.sub(r"\s+", " ", str(r.get("shows") or ""))[:120] for n, r in rows.items()}
        left = [n for n in order + sorted(set(rows) - set(order)) if n not in never]
        return sorted(left, key=lambda n: n in odd), shows, {**never, **odd}
    return CHOOSE % (count, count - 1, place, LIGHTS[light][0]), accept


def check(http):
    """Admin -> Test: one real picture. {ok, message}, or None when nothing is set up."""
    if not ready():
        missing = [n for n in KEYS if not os.environ.get(n, "").strip()]
        return {"ok": False, "message": "Missing: " + missing[0]} if len(missing) == 1 else None
    try:
        from PIL import Image
        import io
        im = Image.open(io.BytesIO(draw(http, "A quiet street with lamps. " + STYLE, (512, 512))))
        im.load()
        return {"ok": True, "message": "Works"}
    except DrawError as e:
        return {"ok": False, "message": str(e)}
    except Exception as e:
        return {"ok": False, "message": type(e).__name__}
