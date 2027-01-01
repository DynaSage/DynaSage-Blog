"""Places drawn for the background of our own pictures: a kitchen in the evening, a market, a desk at the window. places.py puts
them out of focus and gives them a light layer of colour, app_art.py and story_art.py stand phones and computers in front.

Our writing AI says where it is (read_place), an image model draws it ROUND times at once, and places.best takes the one that
makes the best background. As nobody sees more than soft shapes and lights, small mistakes of the model do not matter.

The model is FLUX.2 [klein] 4B on Cloudflare Workers AI. Its free plan gives 10,000 "neurons" a day; a picture of SIZE takes
about 90 of them, an article 270. DAY_MAX keeps a day well below the free amount, so this never costs anything. The key is made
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
ROUND = 3           # drawn for one article at the same time, the best one is used
DAY_MAX = 60        # pictures a day, about 5,400 neurons

# An image model draws what it reads, also after a "no" (the maker's own advice, docs.bfl.ml/guides). So a prompt says only what
# is there, and the parts of a place that name one of these are left out (_things). A camera and a lens by name look more like a
# photograph than the word "photo" (the same advice).
STYLE = ("Shot on Canon 5D Mark IV, 85mm lens, f/4, cinematic light, real materials, rich natural colours, clear depth from near to far. "
         "A quiet, deserted moment, only things and lights.")
FRONTS = " The shop fronts are plain, each painted in one colour."
NOT_DRAWN = re.compile(r"(?i)\b(?:no|not|nobody|never|none|without|people|persons?|m[ae]n|wom[ae]n|child|children|kids?|famil(?:y|ies)|crowds?|somebody|someone|vendors?|sellers?|"
                       r"shoppers?|customers?|passengers?|commuters?|neighbou?rs (?:who|sit|stand|talk)\w*|screens?|monitors?|laptops?|tablets?|smartphones?|phones?|computers?|"
                       r"televisions?|tvs?|sign(?:s|boards?)?|posters?|billboards?|labels?|letters|writing|words|text|logos?)\b")
# The light is what makes two places look different at a glance, so an article takes one the last ones did not have:
# (for the image model, when it suits, the two colours laid over the picture)
LIGHTS = {
    "morning": ("fresh morning sun coming in low, long soft shadows, pale blue and peach", "a new start, good news, a tip", ((70, 150, 255), (255, 160, 110))),
    "noon": ("bright midday sun, strong cheerful colours, glints on metal and glass", "streets, markets, people on their way", ((30, 140, 255), (255, 190, 70))),
    "golden": ("golden late afternoon sun, warm orange light against teal shadows", "calm, home, family, travel", ((20, 160, 190), (255, 140, 50))),
    "dusk": ("blue hour just after sunset, violet sky, many warm lit windows and lamps", "something is about to happen", ((90, 80, 255), (255, 110, 90))),
    "night": ("night, two warm lamps near and many small lights far away, deep blue shadows", "a scam, a threat, somebody alone", ((40, 80, 255), (255, 60, 120))),
    "rain": ("rainy evening, wet ground with long reflections of street lamps and car lights", "trouble, a loss, a failure", ((40, 110, 220), (150, 80, 230))),
    "lanterns": ("evening with strings of small warm lights and paper lanterns", "festivals, gifts, shopping, money", ((255, 130, 40), (225, 50, 150))),
    "pastel": ("bright airy room with large windows, cream, mint and pink", "health, order, help, learning", ((80, 210, 190), (255, 140, 180))),
    "neon": ("city evening full of colourful shop lights, pink and cyan reflections", "apps, games, music, the internet", ((255, 50, 170), (30, 190, 255))),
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
    """ROUND pictures of one place at the same time: the bytes of those that came, at least one. Raises DrawError."""
    def one(n):
        try:
            return draw(http, prompt, SIZE, seed + n)
        except DrawError as e:
            return e
    with ThreadPoolExecutor(ROUND) as ex:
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
PLACE = """- "place": the place behind the phone, out of focus: %s. 15 to 35 words of plain English for an image model: one real
  place with things near and far and at least two lamps, windows or other lights in it, such as "a small kitchen with steel pots on a
  shelf, a lamp over the table and the lit windows of the neighbours outside". Never people, screens, signs or writing.
- "light": the one of these that suits it:
%s
- "short": the place in 2 to 5 words.
"""
LATELY = "  The last places on the blog were: %s. Take another one.\n"
EXAMPLE = '"place": "...", "light": "%s", "short": "..."'
ASK = """A picture on a blog shows the app %s, and behind it, out of focus, a place where people use it.
WHAT THE APP DOES: %s

%s
Answer with JSON only: {%s}"""


def place_words(lately, where="where this happens to people, in everyday life"):
    """(the part of a question that asks for the place, the same part of the example answer). lately: what the front matter
    says about the last pictures of our own (run.recent_art), newest first."""
    rest = [a["light"] for a in lately if a.get("light")][:REST_LIGHT]
    lights = {k: v for k, v in LIGHTS.items() if k not in rest}
    seen = list(dict.fromkeys(a["place"] for a in lately if a.get("place")))[:REST_PLACE]
    return (PLACE % (where, "\n".join("  %s: %s (%s)" % (k, v[0], v[1]) for k, v in lights.items())) + (LATELY % "; ".join(seen) if seen else ""),
            EXAMPLE % next(iter(lights)))


def read_place(data):
    """(place, light, short) from an AI's answer. Raises ValueError with the reason."""
    place = re.sub(r"\s+", " ", str(data.get("place") or "")).strip()
    if not 8 <= len(place.split()) <= 70:
        raise ValueError('"place" has to be 15 to 35 words')
    light = str(data.get("light") or "").strip().lower()
    short = re.sub(r"[^\w ,'-]", "", str(data.get("short") or "")).strip()
    return place, light if light in LIGHTS else "dusk", " ".join((short or place).split()[:6])


def place_question(name, about, lately):
    """(the question where an app is used, what takes its answer: (place, light, short))."""
    words, example = place_words(lately, "a place where people use this app, in everyday life")
    return ASK % (name, re.sub(r"\s+", " ", about or "")[:500], words, example), lambda answer: read_place(read_json(answer))


def _things(place):
    """The place without the parts that name somebody, a screen or writing. What it is ("a family kitchen") stays."""
    parts = re.split(r"(,\s*(?:and\s+|with\s+)?|;\s*|\.\s+|\s+(?:and|with|while|where)\s+)", place.rstrip(". "))
    out = re.sub(r"(?i)\b(?:crowded|busy|bustling|packed)\b", "quiet", parts[0])
    for join, part in zip(parts[1::2], parts[2::2]):
        if not NOT_DRAWN.search(part):
            out += join + part
    return out


def prompt(place, light):
    """What the image model is asked for."""
    place = _things(place)
    shops = re.search(r"(?i)\b(?:shop|store|market|street|lane|alley|bazaar|stall|caf[e\u00e9])", place)
    return "%s. %s. %s%s" % (place[:1].upper() + place[1:], LIGHTS[light][0].capitalize(), STYLE, FRONTS if shops else "")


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
