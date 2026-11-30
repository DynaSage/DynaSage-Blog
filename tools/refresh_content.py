#!/usr/bin/env python3
"""Keep the generated lists in step with the posts. Run before Hugo (the deploy workflow does).

- data/labels.json, data/labelnames.json: every label in use, with its number of published posts
- content/search/label/<id>/_index.md: a page for each label (a new label used in the admin or by
  the automation gets its page with the next build; a label without posts loses it)
- content/archive/YYYY, YYYY/MM: a page for each year and month with posts

Only writes files whose content changes. Usage: python3 tools/refresh_content.py
"""
import collections
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import urllib.parse

MONTHS = ("January February March April May June July August September October November December").split()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def P(*a):
    return os.path.join(ROOT, *a)


def write(path, text):
    try:
        if open(path, encoding="utf-8").read() == text:
            return
    except OSError:
        pass
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("updated", os.path.relpath(path, ROOT))


def label_page(name):
    return P("content", "search", "label", hashlib.md5(name.encode("utf-8")).hexdigest()[:12])


def main():
    labels, months = collections.Counter(), set()
    now = dt.datetime.now(dt.timezone.utc)
    for dp, _, files in os.walk(P("content", "posts")):
        for fn in files:
            if not fn.endswith(".html") or fn.startswith("_index"):
                continue
            with open(os.path.join(dp, fn), encoding="utf-8") as f:
                m = re.match(r"---\n(.*?)\n---\n", f.read(16384), re.S)
            if not m or re.search(r"^(draft|trashed): true|render: never", m.group(1), re.M):
                continue
            d = re.search(r'^date: "?([^"\n]+)', m.group(1), re.M)
            if not d:
                continue
            try:
                when = dt.datetime.fromisoformat(d.group(1).strip().replace("Z", "+00:00"))
            except ValueError:
                continue
            if when.tzinfo and when > now:
                continue  # scheduled
            months.add((f"{when.year:04d}", f"{when.month:02d}"))
            lm = re.search(r"^labels: (\[.*\])$", m.group(1), re.M)
            if lm:
                labels.update({l for l in json.loads(lm.group(1)) if l.strip()})
    if not labels or not months:
        raise SystemExit("::error::no published posts found; nothing refreshed")

    # labels
    old = {}
    try:
        old = json.load(open(P("data", "labels.json"), encoding="utf-8"))
    except OSError:
        pass
    order = [l for l in old if l in labels] + sorted((l for l in labels if l not in old), key=str.casefold)
    write(P("data", "labels.json"), json.dumps(
        {l: {"u": urllib.parse.quote("/search/label/%s/" % l, safe="/"), "c": labels[l]} for l in order},
        ensure_ascii=False, separators=(",", ":")))
    write(P("data", "labelnames.json"), json.dumps(sorted(labels, key=str.casefold), ensure_ascii=False))
    for l in labels:
        q = json.dumps(l, ensure_ascii=False)
        write(os.path.join(label_page(l), "_index.md"),
              "---\ntitle: %s\nlabel: %s\nurl: %s\ntype: label\nlayout: label\n---\n"
              % (q, q, json.dumps("/search/label/%s/" % l, ensure_ascii=False)))
    keep = {os.path.basename(label_page(l)) for l in labels}
    base = P("content", "search", "label")
    for d in os.listdir(base):
        if os.path.isdir(os.path.join(base, d)) and d not in keep:
            shutil.rmtree(os.path.join(base, d))
            print("removed label page", d)

    # archive
    for y in {y for y, _ in months}:
        write(P("content", "archive", y, "_index.md"),
              f'---\ntitle: "{y}"\nurl: "/{y}/"\nlayout: "archive"\nyear: "{y}"\n---\n')
    for y, mo in months:
        write(P("content", "archive", y, mo, "_index.md"),
              f'---\ntitle: "{MONTHS[int(mo) - 1]} {y}"\nurl: "/{y}/{mo}/"\nlayout: "archive"\nyear: "{y}"\nmonth: "{mo}"\n---\n')


if __name__ == "__main__":
    main()
