#!/usr/bin/env python3
"""Lightweight posts index for the admin panel (written to public/admin/posts-index.json).

The admin lists, filters and searches posts from this file instead of calling the GitHub API
for 9,000+ files (which would hit API rate limits). Includes drafts, scheduled and hidden posts.
Usage: python tools/build_index.py [output_dir]   (default: public)
"""
import json
import os
import re
import sys
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def front_matter(path):
    with open(path, encoding="utf-8") as f:
        text = f.read(8192)
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    fm = {}
    if not m:
        return fm
    for line in m.group(1).split("\n"):
        k, sep, v = line.partition(":")
        if not sep or line.startswith(" "):
            continue
        v = v.strip()
        try:
            fm[k.strip()] = json.loads(v)
        except Exception:
            fm[k.strip()] = v.strip('"')
    if "render: never" in m.group(1):
        fm["_hidden"] = True
    return fm


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "public")
    now = datetime.now(timezone.utc)
    items = []
    for section in ("posts", "p"):
        base = os.path.join(ROOT, "content", section)
        for dirpath, _, files in os.walk(base):
            for fn in files:
                if not fn.endswith((".html", ".md")) or fn.startswith("_index"):
                    continue
                path = os.path.join(dirpath, fn)
                fm = front_matter(path)
                date = str(fm.get("date", ""))
                status = "published"
                if fm.get("trashed") in (True, "true"):
                    status = "trash"
                elif fm.get("draft") in (True, "true"):
                    status = "draft"
                elif fm.get("_hidden") or fm.get("release") == "hidden":
                    status = "hidden"
                else:
                    try:
                        if datetime.fromisoformat(date) > now:
                            status = "scheduled"
                    except ValueError:
                        pass
                items.append({
                    "f": os.path.relpath(path, ROOT).replace(os.sep, "/"),
                    "t": fm.get("title", ""),
                    "u": fm.get("url", ""),
                    "d": date,
                    "l": fm.get("labels", []),
                    "s": status,
                    "r": fm.get("release", "published"),
                    "k": "page" if section == "p" else "post",
                    "a": bool(fm.get("automation")),
                    "i": fm.get("image", "") or "",
                    "c": int(fm.get("comment_count", 0) or 0),
                })
                if items[-1]["c"] and fm.get("blogger_id"):
                    items[-1]["b"] = fm["blogger_id"]
    items.sort(key=lambda x: x["d"], reverse=True)
    os.makedirs(os.path.join(out_dir, "admin"), exist_ok=True)
    with open(os.path.join(out_dir, "admin", "posts-index.json"), "w", encoding="utf-8") as f:
        json.dump({"generated": now.isoformat(), "items": items}, f, ensure_ascii=False, separators=(",", ":"))
    counts = {}
    for i in items:
        counts[i["s"]] = counts.get(i["s"], 0) + 1
    print("posts-index.json:", len(items), counts)


if __name__ == "__main__":
    main()
