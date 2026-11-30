#!/usr/bin/env python3
"""Fetch traffic numbers from GoatCounter and write them as JSON for Admin -> Stats.

Runs in the deploy workflow (every push and every hour) with the API key from the
GOATCOUNTER_API_KEY GitHub secret, so the key never reaches the browser or the repo:

    GOATCOUNTER_API_KEY=... python3 tools/goatcounter_stats.py public/admin/stats.json

The GoatCounter site code is read from hugo.toml ([params] goatcounter); the dates use the
site's timeZone. Without a key, or if GoatCounter is unreachable, it prints a notice and
exits 0 so the deploy is never blocked by analytics.
"""
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

RANGES = (7, 30, 90)
ROWS = 10        # rows kept per card
DETAILS = 5      # rows per card that get a drill-down (browser versions, regions, ...)
EXTRA_SECONDS = 90  # stop asking for drill-downs after this long
PAGES = ("browsers", "systems", "sizes", "locations", "languages", "campaigns")
SIZES = {"phone": "Phones", "tablet": "Tablets and small laptops", "desktop": "Computer monitors",
         "desktophd": "Computer monitors larger than HD", "unknown": ""}
SINCE = "2026-11-01"  # GoatCounter counting started in November 2026
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def site_settings():
    toml = open(os.path.join(ROOT, "hugo.toml"), encoding="utf-8").read()
    code = re.search(r'^\s*goatcounter\s*=\s*"([^"]*)"', toml, re.M)
    tz = re.search(r'^\s*timeZone\s*=\s*"([^"]*)"', toml, re.M)
    return (code.group(1) if code else ""), (tz.group(1) if tz else "UTC")


def api(site, key, path, params, tries=6):
    url = f"https://{site}.goatcounter.com/api/v0{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={
        "Authorization": "Bearer " + key,
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "dynasage-blog-stats",
    })
    for attempt in range(tries):  # GoatCounter allows about 4 requests per second
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                body = r.read().decode("utf-8")
            try:
                return json.loads(body)
            except ValueError:
                pass  # an HTML error page now and then; retry
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise SystemExit(f"::warning::GoatCounter rejected the API key ({e.code}); check the GOATCOUNTER_API_KEY secret.")
            if e.code not in (429, 500, 502, 503, 504):
                raise
        except urllib.error.URLError:
            pass
        time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"GoatCounter did not answer {path}")


def extra(site, key, path, params):
    """Like api(), but returns {} instead of failing: one missing card must not lose the others."""
    time.sleep(0.26)
    try:
        return api(site, key, path, params, tries=3) or {}
    except (Exception, SystemExit) as e:
        print(f"::notice::GoatCounter {path}: {e}")
        return {}


def rows(stats):
    return [{"id": str(s.get("id") or ""), "name": s.get("name") or "", "count": int(s.get("count") or 0)}
            for s in stats or [] if s.get("count")]


def gc_timezone(site, key):
    """The time zone of the GoatCounter account: days and hours are counted in it."""
    try:
        tz = extra(site, key, "/me", {})["user"]["settings"]["timezone"]
        return tz.split(".")[-1] if isinstance(tz, str) else ""
    except (KeyError, TypeError):
        return ""


class Details:
    """Drill-downs, asked for once: the ranges are nested, so a row with the same count in a
    longer range has the same details."""

    def __init__(self, site, key):
        self.site, self.key, self.seen = site, key, {}
        self.until = time.monotonic() + EXTRA_SECONDS

    def get(self, path, field, row, q):
        k = (path, row["count"])
        if k not in self.seen:
            if time.monotonic() > self.until:
                return []
            res = extra(self.site, self.key, path, {**q, "limit": ROWS})
            self.seen[k] = [{"name": s["name"], "count": s["count"]} for s in rows(res.get(field))]
        return self.seen[k]

    def add(self, page, items, q):
        for r in items[:DETAILS]:
            if r["id"]:
                r["sub"] = self.get(f"/stats/{page}/{urllib.parse.quote(r['id'], safe='')}", "stats", r, q)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "public/admin/stats.json"
    key = os.environ.get("GOATCOUNTER_API_KEY", "").strip()
    site, tz = site_settings()
    if not key or not site:
        print("::notice::GOATCOUNTER_API_KEY or [params] goatcounter is not set; no traffic stats written.")
        return
    today = dt.datetime.now(ZoneInfo(tz)).date()
    data = {"site": site, "timeZone": tz, "updated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "ranges": {}}
    try:
        # A date means midnight UTC, so "until the end of today" is tomorrow's date.
        end = (today + dt.timedelta(days=1)).isoformat()
        # twice the longest range, to compare each range with the one before it
        first = today - dt.timedelta(days=2 * max(RANGES) - 1)
        total = api(site, key, "/stats/total", {"start": first.isoformat(), "end": end})
        days_ = [s for s in total.get("stats", []) if s["day"] <= today.isoformat()]
        daily = [{"day": s["day"], "n": s.get("daily", sum(s.get("hourly") or []))} for s in days_]
        hourly = {s["day"]: s["hourly"] for s in days_ if len(s.get("hourly") or []) == 24}
        data["hoursZone"] = gc_timezone(site, key)
        details = Details(site, key)
        for days in RANGES:
            start = today - dt.timedelta(days=days - 1)
            q = {"start": start.isoformat(), "end": end}
            hits = api(site, key, "/stats/hits", {**q, "limit": 100}).get("hits", [])
            refs = rows(api(site, key, "/stats/toprefs", {**q, "limit": 100}).get("stats"))
            part = [d for d in daily if d["day"] >= start.isoformat()]
            before = (start - dt.timedelta(days=days)).isoformat()
            r = {
                "total": sum(d["n"] for d in part),
                "previous": sum(d["n"] for d in daily if before <= d["day"] < start.isoformat()),
                "daily": part,
                "hours": [sum(hourly[d["day"]][h] for d in part if d["day"] in hourly) for h in range(24)] if hourly else [],
                "events": [{"name": h.get("title") or h.get("path", ""), "count": h.get("count", 0)} for h in hits if h.get("event")][:ROWS],
                "hits": [], "more": {},
            }
            for h in [h for h in hits if not h.get("event")][:ROWS]:
                hit = {"path": h.get("path", ""), "title": h.get("title", ""), "count": h.get("count", 0)}
                if h.get("path_id") and len(r["hits"]) < DETAILS:
                    hit["sub"] = details.get(f"/stats/hits/{h['path_id']}", "refs", hit, q)
                r["hits"].append(hit)
            details.add("toprefs", refs, q)
            for page in PAGES:
                found = rows(extra(site, key, "/stats/" + page, {**q, "limit": 100}).get("stats"))
                if page == "sizes":
                    for s in found:
                        s["name"] = SIZES.get(s["id"], s["name"])
                    found.sort(key=lambda s: -s["count"])
                if page != "languages":  # GoatCounter has no drill-down for languages
                    details.add(page, found, q)
                r[page] = found
            r["refs"], r["locs"] = refs, r.pop("locations")
            for k in ("refs", "locs", "browsers", "systems", "sizes", "languages", "campaigns"):
                r["more"][k] = sum(s["count"] for s in r[k][ROWS:])
                r[k] = [{x: s[x] for x in ("name", "count", "sub") if s.get(x) or x != "sub"} for s in r[k][:ROWS]]
            data["ranges"][str(days)] = r
        # per-page totals since counting started, for the view counts in Admin -> Posts
        views, exclude = {}, []
        for _ in range(20):
            q = {"start": SINCE, "end": end, "limit": 100}
            if exclude:
                q["exclude_paths"] = ",".join(str(i) for i in exclude)
            try:
                page = api(site, key, "/stats/hits", q)
            except Exception as e:  # pagination not accepted: keep what we have
                print(f"::notice::Stopped reading per-page views: {e}")
                break
            for h in page.get("hits", []):
                p = (h.get("path") or "").split("?")[0].split("#")[0]
                if p:
                    views[p] = views.get(p, 0) + int(h.get("count", 0) or 0)
                if h.get("path_id"):
                    exclude.append(h["path_id"])
            if not page.get("more") or not page.get("hits"):
                break
        data["views"] = views
    except SystemExit as e:
        print(e)
        return
    except Exception as e:  # never block the deploy because of analytics
        print(f"::warning::Could not fetch GoatCounter stats: {e}")
        return
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, separators=(",", ":"))
    print(f"Traffic stats written to {out}: {data['ranges']['30']['total']} visitors in the last 30 days")


if __name__ == "__main__":
    main()
