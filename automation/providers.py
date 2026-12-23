"""AI providers for the automation: any number of providers, up to MAX_KEYS keys each, work spread across all.

Each call goes to the key that has used the smallest part of its daily allowance. One that is rate limited
rests (as long as it asks for, else an hour) and the next takes over; one that fails is skipped for that
article, as is a whole provider that answers unusably. Keys are GitHub Actions secrets (admin -> Automation):
NAME, NAME_2 ... NAME_10. `limit` (requests a day, per key) only shares the load; change it in the admin.
The same list is in static/admin/ai.js (names, secrets, default models and limits): keep them alike.
"""
import base64
import json
import os
import re
import time
import urllib.error

# id: (name, base URL, secret, default model, models to look for when it is gone, requests a day)
# providers whose models can look at pictures (the automation checks lead images for watermarks)
SEES = {"gemini"}

CATALOG = {
    "gemini": ("Google Gemini", None, "GEMINI_API_KEY", "gemini-2.5-flash", ("flash",), 200),
    "groq": ("Groq", "https://api.groq.com/openai/v1", "GROQ_API_KEY", "openai/gpt-oss-120b", ("gpt-oss-120b", "llama-3.3-70b", "70b", "llama"), 500),
    "cerebras": ("Cerebras", "https://api.cerebras.ai/v1", "CEREBRAS_API_KEY", "gpt-oss-120b", ("gpt-oss-120b", "qwen", "llama"), 100),
    "mistral": ("Mistral", "https://api.mistral.ai/v1", "MISTRAL_API_KEY", "mistral-small-latest", ("mistral-small", "open-mistral"), 200),
    "openrouter": ("OpenRouter", "https://openrouter.ai/api/v1", "OPENROUTER_API_KEY", "google/gemma-4-31b-it:free", (":free",), 50),
    "cloudflare": ("Cloudflare Workers AI", "https://api.cloudflare.com/client/v4/accounts/{account}/ai/v1", "CLOUDFLARE_AI_KEY", "@cf/meta/llama-3.3-70b-instruct-fp8-fast", (), 50),
    "cohere": ("Cohere", "https://api.cohere.ai/compatibility/v1", "COHERE_API_KEY", "command-r-08-2024", ("command-r", "command-a", "command"), 30),
    "sambanova": ("SambaNova", "https://api.sambanova.ai/v1", "SAMBANOVA_API_KEY", "Meta-Llama-3.3-70B-Instruct", ("70B", "Llama", "gpt-oss"), 40),
    "openai": ("OpenAI", "https://api.openai.com/v1", "OPENAI_API_KEY", "gpt-5-mini", ("mini",), 20),
    "deepseek": ("DeepSeek", "https://api.deepseek.com", "DEEPSEEK_API_KEY", "deepseek-v4-flash", ("flash", "deepseek"), 20),
    "claude": ("Claude (Anthropic)", "https://api.anthropic.com/v1", "ANTHROPIC_API_KEY", "claude-haiku-5-5", (), 20),
    "custom": ("Other (OpenAI-compatible)", "", "AI_API_KEY", "", (), 50),
}
MAX_KEYS = 10


class RateLimited(Exception):
    def __init__(self, msg, wait=None):
        super().__init__(msg)
        self.wait = wait


class NoProvider(Exception):
    """No provider could take the article now; try again on the next run."""


class Unusable(Exception):
    """Providers answered, but none with a usable article."""


def keys(pid):
    """{slot: key}, slot 1 is the secret without a number."""
    names = {n: CATALOG[pid][2] + ("" if n == 1 else "_%d" % n) for n in range(1, MAX_KEYS + 1)}
    found = {n: (os.environ.get(name) or "").strip() for n, name in names.items()}
    return {n: k for n, k in found.items() if k}


def unit(pid, slot):
    """What a key is called in the usage counts and test results: gemini, gemini#2 ..."""
    return pid if slot == 1 else "%s#%d" % (pid, slot)


def _clean(msg):
    """Error texts end up in the repository: no key may be in them."""
    msg = str(msg)
    for pid in CATALOG:
        for key in keys(pid).values():
            for part in [key] + key.split(":"):
                if len(part) > 5:
                    msg = msg.replace(part, "***")
    return re.sub(r"\b(sk-|gsk_|csk-|AIza|sk-or-)[\w*-]+", r"\1***", msg)


def _endpoint(pid, cfg, key):
    """(base URL, key). Cloudflare's secret is "account id:token"."""
    if pid == "cloudflare":
        account, _, token = key.partition(":")
        return CATALOG[pid][1].format(account=account), token
    return (cfg.get("base_url") if pid == "custom" else CATALOG[pid][1]).rstrip("/"), key


def _post(http, url, body, headers):
    try:
        return json.loads(http(url, json.dumps(body).encode(), dict({"Content-Type": "application/json"}, **headers), 120))
    except urllib.error.HTTPError as e:
        text = e.read().decode("utf-8", "replace") if e.fp else ""
        if e.code in (429, 500, 502, 503, 529):
            wait = (e.headers.get("Retry-After") or "") if e.headers else ""
            raise RateLimited("HTTP %d" % e.code, int(float(wait)) if re.fullmatch(r"\d+(\.\d+)?", wait) else (None if e.code == 429 else 300))
        err = RuntimeError("HTTP %d: %s" % (e.code, _clean(text)[:300]))
        err.code = e.code
        raise err


def _call(http, pid, cfg, key, model, prompt, images=None):
    if pid == "gemini":
        parts = [{"text": prompt}] + [{"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(b).decode()}} for b in images or []]
        out = _post(http, "https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent" % model,
                    {"contents": [{"parts": parts}], "generationConfig": {"temperature": 0.2 if images else 0.7, "responseMimeType": "application/json"}},
                    {"x-goog-api-key": key})
        return out["candidates"][0]["content"]["parts"][0]["text"]
    base, key = _endpoint(pid, cfg, key)
    body = {"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": 0.7, "response_format": {"type": "json_object"}}
    head = {"Authorization": "Bearer " + key}
    try:
        out = _post(http, base + "/chat/completions", body, head)
    except RuntimeError as e:
        if getattr(e, "code", 0) not in (400, 422):
            raise
        body.pop("response_format")  # not every model takes these two; the prompt asks for JSON anyway
        body.pop("temperature")
        out = _post(http, base + "/chat/completions", body, head)
    return out["choices"][0]["message"]["content"]


def _other_model(http, pid, cfg, key, tried):
    """The configured model is gone: take the first available one that fits."""
    try:
        if pid == "gemini":
            ids = [m["name"].split("/")[-1] for m in json.loads(http("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200", None, {"x-goog-api-key": key}, 30))["models"]
                   if "generateContent" in m.get("supportedGenerationMethods", [])]
        else:
            base, key = _endpoint(pid, cfg, key)
            ids = [m["id"] for m in json.loads(http(base + "/models", None, {"Authorization": "Bearer " + key}, 30))["data"]]
    except Exception:
        return None
    skip = re.compile(r"embed|whisper|tts|image|audio|vision|guard|moderation|rerank|realtime|transcribe|search|live|preview-tts", re.I)
    for want in CATALOG[pid][4]:
        for m in ids:
            if want.lower() in m.lower() and m != tried and not skip.search(m):
                return m
    return None


def ask(http, pid, cfg, key, prompt, images=None):
    """One answer from one key. Returns (text, model)."""
    model = cfg.get("model") or CATALOG[pid][3]
    try:
        return _call(http, pid, cfg, key, model, prompt, images), model
    except RuntimeError as e:
        if getattr(e, "code", 0) not in (400, 404) or not re.search(r"model|not found|decommission|deprecat", str(e), re.I):
            raise
        other = _other_model(http, pid, cfg, key, model)
        if not other:
            raise
        return _call(http, pid, cfg, key, other, prompt, images), other


def configured(cfg):
    """{id: settings}. Old configs have one provider."""
    conf = cfg.get("providers")
    if not conf:
        pid = "custom" if cfg.get("provider") == "openai" else "gemini"
        conf = {pid: {"enabled": True, "model": cfg.get("model"), "base_url": cfg.get("openai_compatible_base_url") if pid == "custom" else None}}
    return {pid: s for pid, s in conf.items() if pid in CATALOG and s.get("enabled")}


def settings(cfg):
    """The configured providers that can be used: they have a key (and an address)."""
    return {pid: s for pid, s in configured(cfg).items() if keys(pid) and (pid != "custom" or s.get("base_url"))}


def run(http, cfg, state, prompt, accept, now=time.time, day=None, images=None):
    """Ask the providers, least used first, until one gives an answer `accept` takes.
    With images (JPEG bytes), only providers that can look at pictures are asked (SEES)."""
    on = settings(cfg)
    if images:
        on = {pid: v for pid, v in on.items() if pid in SEES}
        if not on:
            raise NoProvider("no AI provider that can look at pictures (Google Gemini) is switched on with a key")
    if not on:
        raise NoProvider("no AI provider is switched on with a key (admin -> Automation)")
    usage = state.setdefault("usage", {})
    day = day or time.strftime("%Y-%m-%d", time.gmtime(now()))
    units = {unit(pid, n): (pid, key) for pid in on for n, key in keys(pid).items()}
    for name in units:
        if usage.get(name, {}).get("day") != day:
            usage[name] = {"day": day, "n": 0, "until": usage.get(name, {}).get("until", 0)}

    def load(name):
        pid = units[name][0]
        return usage[name]["n"] / max(1, int(on[pid].get("limit") or CATALOG[pid][5]))

    problems, unusable = [], set()
    for name in sorted(units, key=lambda x: (load(x), usage[x].get("last", 0))):
        (pid, key), u = units[name], usage[name]
        if pid in unusable:
            continue  # another key would get the same answer
        if u.get("until", 0) > now():
            problems.append("%s: resting" % name)
            continue
        if load(name) >= 1:
            problems.append("%s: daily share used" % name)
            continue
        u["n"] += 1
        u["last"] = now()
        try:
            text, model = ask(http, pid, on[pid], key, prompt, images)
            try:
                data = accept(text)
            except Exception as e:
                unusable.add(pid)
                problems.append("%s: unusable answer (%s)" % (name, _clean(e)[:120]))
                continue
            return data, pid, model
        except RateLimited as e:
            u["until"] = int(now() + min(max(e.wait or 3600, 60), 6 * 3600))
            problems.append("%s: %s" % (name, e))
        except (KeyError, IndexError, TypeError):  # no text in the answer (the article was refused)
            unusable.add(pid)
            problems.append("%s: empty answer" % name)
        except Exception as e:  # bad key, network: the next one takes the article
            problems.append("%s: %s" % (name, _clean(e)[:160]))
    if unusable:  # the article is the problem: the caller drops it instead of trying it forever
        raise Unusable("; ".join(problems))
    raise NoProvider("; ".join(problems))


def check(http, cfg):
    """A tiny request with every key of every provider that is on. {key: {ok, model, message}}"""
    out, on = {}, settings(cfg)
    for pid, s in configured(cfg).items():
        if pid not in on:
            out[pid] = {"ok": False, "message": "No address" if keys(pid) else "No key"}
            continue
        for n, key in keys(pid).items():
            try:
                text, model = ask(http, pid, s, key, 'Reply with exactly this JSON and nothing else: {"ok": true}')
                good = bool(text and "ok" in text.lower())
                out[unit(pid, n)] = {"ok": good, "model": model, "message": "Works" if good else "Answered, but not as asked"}
            except RateLimited as e:
                out[unit(pid, n)] = {"ok": False, "message": "Rate limited (%s)" % e}
            except Exception as e:
                out[unit(pid, n)] = {"ok": False, "message": _clean(e)[:200]}
    return out
