#!/usr/bin/env python3
"""Request every old Blogger URL in url-map.csv against a deployed site and report problems.

  python tools/verify_urls.py https://blog.dynasage.com          (after the DNS switch)
  python tools/verify_urls.py http://localhost:8080              (local test, see tools/serve.py)
Options: --variants  also test .html-less, trailing-slash and ?m=1 forms of a sample of posts
         --limit N   only check the first N rows   --workers N (default 16)
         --types T   only rows of these types, e.g. --types label,excluded

A URL passes when it returns 200, or a redirect to the expected path. Rows marked
"404->js-redirect" (labels whose names cannot be file paths) pass when the 404 page loads and
/label-redirects.json maps the label (browsers follow it; crawlers see a 404).
"""
import argparse
import csv
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


opener = urllib.request.build_opener(NoRedirect)


def fetch(url, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "dynasage-url-verifier"}, method="GET")
            with opener.open(req, timeout=30) as r:
                body = r.read().decode("utf-8", "ignore")
                return r.status, r.headers.get("Location", ""), body
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503) and i < tries - 1:
                time.sleep(2 ** i)
                continue
            return e.code, e.headers.get("Location", ""), e.read().decode("utf-8", "ignore")
        except Exception as e:
            if i == tries - 1:
                return 0, "", str(e)
            time.sleep(1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("base")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--variants", action="store_true")
    ap.add_argument("--types", default="", help="comma-separated row types to check (post,page,label,archive,excluded)")
    a = ap.parse_args()
    base = a.base.rstrip("/")
    with open(os.path.join(ROOT, "url-map.csv"), encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if a.types:
        rows = [r for r in rows if r["type"] in a.types.split(",")]
    if a.limit:
        rows = rows[: a.limit]
    label_map = None
    if any(r["expected"] == "404->js-redirect" for r in rows):
        s, _, body = fetch(base + "/label-redirects.json")
        label_map = json.loads(urllib.request.urlopen(base + "/label-redirects.json").read()) if s == 200 else {}
    checks = []
    for r in rows:
        old = urllib.parse.urlsplit(r["old_url"])
        checks.append((old.path, r["new_path"], r["expected"], r["type"]))
    if a.variants:
        posts = [c for c in checks if c[3] == "post"]
        for p in random.Random(1).sample(posts, min(200, len(posts))):
            checks.append((p[0][:-5], p[1], "200", "variant-no-html"))      # GitHub Pages serves x.html for /x
            checks.append((p[0] + "?m=1", p[1], "200", "variant-mobile"))
            checks.append((p[0] + "/", p[1], "404->js-redirect", "variant-slash"))

    def check(c):
        path, new, expected, kind = c
        status, loc, body = fetch(base + path)
        ok = False
        if expected == "200":
            ok = status == 200 or (status in (301, 302) and urllib.parse.unquote(urllib.parse.urlsplit(loc).path) in (new, urllib.parse.unquote(new)))
        elif expected == "redirect":
            ok = (status == 200 and re.search(r"http-equiv=[\"']?refresh", body, re.I) is not None) or status in (301, 302)
        elif expected == "404->js-redirect":
            if kind == "label":
                name = urllib.parse.unquote(path.split("/search/label/", 1)[1].rstrip("/"))
                ok = status == 404 and "redirects.js" in body and label_map is not None and name in label_map
            else:
                ok = status == 404 and "redirects.js" in body
        return {"path": path, "type": kind, "status": status, "location": loc, "ok": ok}

    t0 = time.time()
    with ThreadPoolExecutor(a.workers) as ex:
        results = list(ex.map(check, checks))
    bad = [r for r in results if not r["ok"]]
    by_type = {}
    for r in results:
        t = by_type.setdefault(r["type"], [0, 0])
        t[0] += 1
        t[1] += 0 if r["ok"] else 1
    report = {"base": base, "checked": len(results), "failed": len(bad), "seconds": round(time.time() - t0),
              "by_type": {k: {"checked": v[0], "failed": v[1]} for k, v in by_type.items()}, "failures": bad[:2000]}
    with open(os.path.join(ROOT, "url-verification.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: report[k] for k in ("base", "checked", "failed", "seconds", "by_type")}, indent=1))
    for r in bad[:25]:
        print("FAIL", r["status"], r["path"], r["location"])
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
