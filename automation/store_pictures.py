#!/usr/bin/env python3
"""Give existing posts a new lead picture, stored on the Blogger blog.

Put a small text file in automation/new-pictures/, named like the post's file (<post>.json), and push.
It says where the picture comes from, so no picture is ever kept in this repository:
  {"icon": "https://.../icon.png"}       our artwork, drawn from the app's icon ("scene", "seed" optional)
  {"picture": "https://.../photo.jpg"}   that picture as it is
.github/workflows/store-pictures.yml then runs this: each picture is uploaded with the admin's
Picture storage details (automation/blogger.py), the post's old picture link is replaced by the new
one, and the file is removed from the folder. A picture that fails stays there, its post unchanged,
and is tried again on the next run.

The log is public: only fixed words are printed, never an address.
"""
import glob
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import blogger  # noqa: E402
from run import http  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def find_post(stem):
    """The one post whose file has this name. ValueError if there is none, or more than one."""
    found = glob.glob(os.path.join(ROOT, "content", "posts", "*", "*", glob.escape(stem) + ".html"))
    if len(found) != 1:
        raise ValueError("%d posts have this name" % len(found))
    return found[0]


def old_link(text):
    m = re.search(r'(?m)^image: ("(?:[^"\\]|\\.)*")\s*$', text.split("\n---", 1)[0])
    link = json.loads(m.group(1)) if m else ""
    if not link.startswith("http") or '<img src="%s"' % link not in text:
        raise ValueError("the post's present picture was not found")
    return link


def picture(path):
    """The picture a request file asks for, as bytes."""
    with open(path, encoding="utf-8") as f:
        want = json.load(f)
    if want.get("picture"):
        return http(want["picture"], timeout=40)
    if not want.get("icon"):
        raise ValueError("the file names no icon or picture")
    import brandart
    from PIL import Image
    icon = Image.open(io.BytesIO(http(want["icon"], timeout=40)))
    return brandart.jpeg(brandart.icon_art(icon, scene=want.get("scene", "gradient"), seed=int(want.get("seed", 1))), 90)


def store(path):
    stem = os.path.splitext(os.path.basename(path))[0]
    post = find_post(stem)
    with open(post, encoding="utf-8", newline="") as f:
        text = f.read()
    old = old_link(text)          # checked before the upload, so a wrong name uploads nothing
    new = blogger.upload(http, picture(path), stem)
    with open(post, "w", encoding="utf-8", newline="") as f:
        # source_image is what to go back to: the old picture's address no longer fits
        f.write(re.sub(r"(?m)^source_image: .*$", lambda m: "source_image: " + json.dumps(new), text.replace(old, new), count=1))
    os.remove(path)


def main():
    folder = os.path.join(ROOT, "automation", "new-pictures")
    pics = sorted(glob.glob(os.path.join(folder, "*.json")))
    failed = 0
    for p in pics:
        name = os.path.basename(p)
        try:
            store(p)
            print("Stored: " + name)
        except (blogger.BloggerError, ValueError) as e:
            failed += 1
            print("::error::%s: %s" % (name, e))
        except Exception as e:   # the type only: a message could carry a private address
            failed += 1
            print("::error::%s: %s" % (name, type(e).__name__))
    print("%d of %d pictures stored" % (len(pics) - failed, len(pics)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
