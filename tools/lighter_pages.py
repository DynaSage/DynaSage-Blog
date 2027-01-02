#!/usr/bin/env python3
"""Make the built pages lighter without changing what readers get. The last step of the build (pages.yml).

About a third of every post page is markup that is the same on all ~9,600 of them (Listen and share buttons, the
share menu, the author box). Like the header, menu and footer (layouts/_partials/shared.html) these parts go into one
shared, cached file, and the page keeps a small <script>dsp(n)</script> that writes the part at exactly that spot and
removes itself: the page in the browser is the same as before. This is what keeps the blog under GitHub Pages' 1 GB.

- The parts travel in the file every page loads first anyway (shared/head-icons.*.js): not one request more.
- What differs per page (its address, title and picture in the share links) is filled in from the page's <head>.
- A part is only taken out when filling it in again gives back exactly the same text; if not, that page keeps it.
  A changed theme therefore can't break pages: at worst a part isn't found and the pages stay bigger.
- List pages lose the hidden data about each listed post (every post has it on its own page, where search engines
  use it), and posts the hidden notes that only the search index needs: it has been made by then.
- The home page is left as it is.

Usage: python3 tools/lighter_pages.py [folder]   (default: public). Run it after the search index.
"""
import collections
import hashlib
import html
import json
import os
import re
import sys
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# name, how the part begins, where it ends ("" = where its first <div> closes)
PARTS = [   # in the order they come in the page
    ("checks", "<meta content name=google-site-verification>", "<meta content='DynaSage.' name=copyright>"),   # only looked for on the home page
    ("site", '<script type=application/ld+json>{"@context":"https://schema.org","@type":"WebSite"', "<link href='/css/skin.css"),
    ("errors", "<script>document.addEventListener('error',function(e){", "<script async crossorigin=anonymous src='https://pagead2."),
    ("top", "<div class=progress-container>", "<div class=mainWrapper>"),                # progress bar, loading animation
    ("tools", "<div class='read-aloud notranslate'", "</div></div></div><div id=postTop>"),  # Listen, share, translate, text size
    ("share", "<div class=post-share ", ""),                                             # share buttons and menu
    ("author", "<div class=author-posts>", ""),                                          # author box
]
LOADER = re.compile(r"<script src=(/shared/head-icons\.[0-9a-f]+\.js)></script>")
NOTES = re.compile(r"<span data-pagefind-meta=(?:'[^']*'|\"[^\"]*\"|[^\s>]+) hidden(?:=hidden)?></span>")
LISTED = re.compile(r'<script type=application/ld\+json>\{"@context":"http://schema\.org","@type":"BlogPosting".*?</script>', re.S)
POST = re.compile(r"\d{4}/\d\d/(?!index\.html$)[^/]+\.html$")
# stand for: address and picture and title as written in a link, and the address itself
URL, IMG, TITLE, PLAIN = "\x01", "\x02", "\x03", "\x04"

SCRIPT = r"""
/* parts that are the same on all pages (tools/lighter_pages.py) */
(function (d) {
  var P = %s;
  function head(s, a) { var e = d.querySelector(s); return (e && e.getAttribute(a)) || ''; }
  function link(s) {
    return encodeURIComponent(s).replace(/[!'()*]/g, function (c) { return '%%' + c.charCodeAt(0).toString(16); }).replace(/%%[0-9A-F]{2}/g, function (c) { return c.toLowerCase(); });
  }
  window.dsp = function (n) {
    var me = d.currentScript, h = P[n], u;
    if (h.indexOf('\x04') > -1) {
      u = head('link[rel=canonical]', 'href');
      h = h.split('\x01').join(link(u)).split('\x02').join(link(head('link[rel=image_src]', 'href')))
        .split('\x03').join(link(head('meta[property="og:title"]', 'content'))).split('\x04').join(u);
    }
    d.write(h);
    if (me && me.parentNode) me.parentNode.removeChild(me);
  };
})(document);
"""


def link(s):
    """Text inside a link, written as Hugo writes it (and link() above)."""
    return re.sub("%[0-9A-F]{2}", lambda m: m.group().lower(), urllib.parse.quote(s, safe=""))


def attr(tag, name):
    m = re.search(r"\s%s=(?:'([^']*)'|\"([^\"]*)\"|([^\s>]+))" % name, tag)
    return html.unescape(next((g for g in m.groups() if g is not None), "")) if m else ""


def facts(t):
    """What the page's <head> says: what dsp() will read there."""
    head = t[:t.find("</head>")]
    def tag(rx):
        m = re.search(rx, head)
        return m.group() if m else ""
    plain = attr(tag(r"<link [^>]*rel=canonical>"), "href")
    return {URL: link(plain), IMG: link(attr(tag(r"<link [^>]*rel=image_src>"), "href")),
            TITLE: link(attr(tag(r"<meta (?:content=(?:'[^']*'|\"[^\"]*\"|[^\s>]+) )?property='og:title'>"), "content")), PLAIN: plain}


def find(t, begin, end, start=0):
    i = t.find(begin, start)
    if i < 0:
        return None
    if end:
        j = t.find(end, i)
        return (i, j) if j > 0 else None
    depth = 0
    for m in re.compile(r"<(/?)div\b").finditer(t, i):
        depth += -1 if m.group(1) else 1
        if not depth:
            return i, t.index(">", m.end()) + 1
    return None


def blank(part, f):
    """The part with this page's own values taken out. None: it can't be given back exactly."""
    out = part
    if f[PLAIN] and f[PLAIN] in part or f[URL] and f[URL] in part:
        m = re.search(r"&media=([^']*)'", out)   # the picture first: it can hold the address
        if m and m.group(1) == f[IMG]:
            out = out[:m.start(1)] + IMG + out[m.end(1):]
        m = re.search(r"\?subject=([^'&]*)&", out)
        if m and m.group(1) == f[TITLE]:
            out = out[:m.start(1)] + TITLE + out[m.end(1):]
        out = out.replace(f[URL], URL).replace("value=%s " % f[PLAIN], "value=%s " % PLAIN)
    return out if fill(out, f) == part else None


def fill(part, f):
    return part.replace(URL, f[URL]).replace(IMG, f[IMG]).replace(TITLE, f[TITLE]).replace(PLAIN, f[PLAIN]) if PLAIN in part else part


def pages(root):
    for dp, dn, fs in os.walk(root):
        dn.sort()
        rel = os.path.relpath(dp, root)
        if rel == ".":
            dn[:] = [d for d in dn if d not in ("admin", "shared", "pagefind")]
            continue   # the home page, 404 and offline pages stay as they are
        for f in sorted(fs):
            if f.endswith(".html"):
                yield os.path.join(rel, f)


def read(p):
    with open(p, encoding="utf-8", newline="") as f:
        return f.read()


def write(p, t):
    with open(p + ".new", "w", encoding="utf-8", newline="") as f:
        f.write(t)
    os.replace(p + ".new", p)


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "public")
    todo = list(pages(root))

    # the parts as they look on most pages (a sample is enough: each page is checked below)
    seen, loaders = [collections.Counter() for _ in PARTS], collections.Counter()
    for p in todo[::max(1, len(todo) // 700)]:
        t = read(os.path.join(root, p))
        m, f = LOADER.search(t), facts(t)
        if not m:
            continue
        loaders[m.group(1)] += 1
        for k, (_, begin, end) in enumerate(PARTS):
            at = find(t, begin, end)
            part = at and blank(t[at[0]:at[1]], f)
            if part and "<script src" not in part and "</body" not in part:
                seen[k][part] += 1
    use, n = [], sum(loaders.values())
    for (name, _, _), c in zip(PARTS, seen):
        best = [part for part, times in c.most_common(3) if times >= max(3, n * .02)]
        print("%-7s %s" % (name, ", ".join("%d bytes" % len(x.encode()) for x in best) or "not found: nothing is taken out for it"))
        use.append([(len(use) * 3 + i, x) for i, x in enumerate(best)])
    if not loaders:
        print("::warning::lighter_pages: the pages don't load shared/head-icons any more; nothing changed")
        return 0
    old = loaders.most_common(1)[0][0]
    if "window.dsp" in read(root + old):
        print("already done: nothing changed")
        return 0

    # the shared file: what every page loads first, plus the parts
    texts = [""] * (3 * len(PARTS))
    for group in use:
        for i, x in group:
            texts[i] = x
    code = json.dumps(texts, ensure_ascii=False).replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    js = read(root + old) + SCRIPT % code
    new = "/shared/head-icons.%s.js" % hashlib.md5(js.encode("utf-8")).hexdigest()[:10]
    write(root + new, js)

    count, before, after, kept = collections.Counter(), 0, 0, 0
    for p in todo:
        path = os.path.join(root, p)
        t = orig = read(path)
        before += len(orig.encode("utf-8"))
        if "<script src=%s></script>" % old in t:
            f, out, pos = facts(t), [], 0
            for k, (name, begin, end) in enumerate(PARTS):
                at = find(t, begin, end, pos)
                if not at:
                    continue
                part, was = blank(t[at[0]:at[1]], f), count[name]
                for i, x in use[k]:
                    if part == x:
                        out += [t[pos:at[0]], "<script>dsp(%d)</script>" % i]
                        pos = at[1]
                        count[name] += 1
                        break
                kept += count[name] == was
            t = "".join(out) + t[pos:]
            t = t.replace("<script src=%s></script>" % old, "<script src=%s></script>" % new, 1)
        if POST.match(p.replace(os.sep, "/")):
            t = NOTES.sub("", t)
        elif "<article class=hentry" in t:
            t = LISTED.sub("", t)
        if t != orig:
            write(path, t)
            count["pages"] += 1
        after += len(t.encode("utf-8"))
    print("%d of %d pages lighter: %.0f MB -> %.0f MB; parts taken out: %s%s" % (
        count.pop("pages", 0), len(todo), before / 1e6, after / 1e6, ", ".join("%s %d" % x for x in count.items()) or "none",
        "; left in place: %d" % kept if kept else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
