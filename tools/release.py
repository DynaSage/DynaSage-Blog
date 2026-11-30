#!/usr/bin/env python3
"""Staged release: set release status (published / noindex / hidden) on many posts at once.

  python tools/release.py --action hidden --from 2022-01-01T00:00:00+05:30 --to 2023-12-31T23:59:59+05:30
  python tools/release.py --action published --label "Apple" --limit 300
  python tools/release.py --action published --list automation/release-list.txt   (one old URL per line)
  add --dry-run to only print what would change.

published = built and indexed; noindex = built with <meta robots noindex>; hidden = not built
(and can be restored any time).
"""
import argparse
import os
import re
from datetime import datetime
from urllib.parse import urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POSTS = os.path.join(ROOT, "content", "posts")


def read_fm(text):
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    return m


def set_release(text, action):
    m = read_fm(text)
    head, body = m.group(1), text[m.end():]
    lines = head.split("\n")
    out, skip = [], False
    for line in lines:
        if skip and line.startswith(" "):
            continue
        skip = False
        if line.startswith("build:"):
            skip = True
            continue
        if line.startswith("release:"):
            continue
        out.append(line)
    out.append("release: " + action)
    if action == "hidden":
        out += ["build:", "  render: never", "  list: never"]
    return "---\n" + "\n".join(out) + "\n---\n" + body


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--action", required=True, choices=["published", "noindex", "hidden"])
    ap.add_argument("--from", dest="date_from", default="")
    ap.add_argument("--to", dest="date_to", default="")
    ap.add_argument("--label", default="")
    ap.add_argument("--list", default="")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    wanted = None
    if a.list:
        with open(os.path.join(ROOT, a.list), encoding="utf-8") as f:
            wanted = {urlparse(l.strip()).path.rstrip("/") for l in f if l.strip()}
    dfrom = datetime.fromisoformat(a.date_from) if a.date_from else None
    dto = datetime.fromisoformat(a.date_to) if a.date_to else None
    cands = []
    for dp, _, files in os.walk(POSTS):
        for fn in files:
            if not fn.endswith(".html") or fn.startswith("_"):
                continue
            path = os.path.join(dp, fn)
            with open(path, encoding="utf-8") as f:
                text = f.read()
            m = read_fm(text)
            if not m or re.search(r"^draft: true$", m.group(1), re.M):
                continue
            date = datetime.fromisoformat(re.search(r"^date: (.+)$", m.group(1), re.M).group(1).strip())
            url = re.search(r'^url: "(.+)"$', m.group(1), re.M).group(1)
            if dfrom and date < dfrom or dto and date > dto:
                continue
            if a.label and ('"%s"' % a.label) not in (re.search(r"^labels: (.*)$", m.group(1), re.M) or ["", ""])[1]:
                continue
            if wanted is not None and url not in wanted and url.rstrip("/") not in wanted:
                continue
            cur = (re.search(r"^release: (\w+)$", m.group(1), re.M) or [None, "published"])[1]
            if cur == a.action:
                continue
            cands.append((date, path, url, text))
    cands.sort(reverse=True)
    if a.limit:
        cands = cands[: a.limit]
    for date, path, url, text in cands:
        if not a.dry_run:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(set_release(text, a.action))
    print("%s %d post(s) -> %s" % ("Would change" if a.dry_run else "Changed", len(cands), a.action))
    for c in cands[:50]:
        print("  ", c[2])
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write("### Staged release\n%s **%d** post(s) to `%s`\n\n" % ("Would change" if a.dry_run else "Changed", len(cands), a.action))
            f.write("\n".join("- %s" % c[2] for c in cands[:200]) + "\n")


if __name__ == "__main__":
    main()
