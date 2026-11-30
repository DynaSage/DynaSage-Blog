#!/usr/bin/env python3
"""Translate the original Blogger theme pieces (tools/theme-pieces, made by theme_extract.py)
into Hugo partials under layouts/_partials/blogger/.

Every Blogger construct must have an explicit translation below; anything unmapped aborts
the build so nothing from the original theme is silently dropped.

Inline <script>/<style> blocks are copied byte-for-byte into snippets/ and inserted with
readFile, so Go's html/template never re-parses the theme's JavaScript.

Template context passed to every generated partial:  dict "p" <page> "v" <view>
  v.single v.multi v.home v.post v.page v.archive  (bools, like data:view.*)
  v.permalink (canonical URL of the current view)   v.older v.newer (pager URLs)
"""
import hashlib
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PIECES = os.path.join(ROOT, "tools", "theme-pieces")
OUT = os.path.join(ROOT, "layouts", "_partials", "blogger")
RAW = os.path.join(ROOT, "snippets")

AUTHOR_PROFILE = "https://www.blogger.com/profile/03218979949364483809"
PROFILE_PHOTO = "/images/profile.png"
DATEFMT = '"January 02, 2006"'
ISOFMT = '"2006-01-02T15:04:05-07:00"'

# ---------------------------------------------------------------- conditions
COND = {
    "data:view.isSingleItem": "$v.single",
    "data:view.isMultipleItems": "$v.multi",
    "data:view.isHomepage": "$v.home",
    "data:view.isPost": "$v.post",
    "!data:view.isPage": "not $v.page",
    "data:view.isArchive": "$v.archive",
    "data:post.numberOfComments > 0": "gt (int $p.Params.comment_count) 0",
    "data:post.allowNewComments": "false",  # Blogger's comment form iframe cannot work off Blogger; new comments use Disqus
    "data:this.showFreqNumbers": "true",
    "data:num == 0": "eq $num 0",
    "data:num == 1": "eq $num 1",
    'data:view.url == data:blog.homepageUrl and !data:olderPageUrl': "and $v.home (not $v.older)",
    "data:this.messages.blogComment != \"\"": "false",
    "data:this.allBylineItems.timestamp": "true",
    "data:this.allBylineItems.author": "true",
    "data:showCmtPopup": "false",
    'data:post.title != ""': "$p.Title",
    "data:post.link or (data:post.url and data:view.url != data:post.url)": "$v.multi",
    "data:post.lastUpdated and !data:view.isMultipleItems": "not $v.multi",
    "data:post.labels": "$p.Params.labels",
    "data:post.featuredImage": "$p.Params.image",
    "data:post.author.profileUrl": "true",
    "data:post.author.name == data:cb.level.author": "eq $cb.author $p.Params.author",
    # showCommentLink=false in the Blog widget settings, so the comments byline item is absent
    "data:post.allowComments and data:this.allBylineItems.comments and data:post.numberOfComments > 0": "false",
    'data:commentL2.size != "2" and data:post.allowNewComments': "false",
    'data:commentL2.size != "0"': "gt (len $commentL2) 0",
    'data:cb.level.authorAvatarSrc != "//resources.blogblog.com/img/blank.gif"': "false",
    'data:cb.level.author != "Anonymous"': 'ne $cb.author "Anonymous"',
    "data:view.isSingleItem and data:view.isPost": "$v.post",
    'data:aboutme != ""': "true",
    "data:post.author.aboutMe and data:view.isPost": "$v.post",
    "data:view.isPost and !data:view.isPreview": "$v.post",
    "data:view.isPost and !data:view.isPreview and data:this.allBylineItems.labels and !data:post.labels.empty": "and $v.post $p.Params.labels",
    "data:view.isPost and !data:view.isPreview and data:post.shareUrl": "$v.post",
    "data:view.isPost and !data:view.isPreview and data:post.allowComments": "and $v.post $p.Params.comments",
    "data:olderPageUrl": "$v.older",
    "data:newerPageUrl": "$v.newer",
    "data:view.url != data:blog.homepageUrl": "not $v.home",
    # PopularPosts widget settings: showThumbnails=false, showSnippets=true
    "data:this.postDisplay.showFeaturedImage and data:post.featuredImage": "false",
    "data:this.postDisplay.showTitle": "true",
    "data:this.postDisplay.showSnippet": "true",
    "data:post.allowComments": "false",
    "data:authorPhoto.image": "true",
    "data:team": "false",
    "data:view.isMultipleItems and data:post.labels": "and $v.multi $p.Params.labels",
}

# ---------------------------------------------------------------- expr: attributes
LABEL_URL = '{{ partial "labelurl" $label }}'
EXPR = {
    "data:blog.homepageUrl": "{{ site.Home.Permalink }}",
    "data:blog.homepageUrl.canonical": "{{ site.Home.Permalink }}",
    "data:label.url": LABEL_URL,
    "data:label.url.canonical": LABEL_URL,
    "data:title": "{{ site.Title }}",
    "data:label.name": "{{ $label }}",
    "data:commentLevel1.id": "{{ $c1.id }}",
    "data:num+2": "{{ add $num 2 }}",
    "data:blog.url": "{{ $v.permalink }}",
    "data:post.title": "{{ $p.Title }}",
    "data:messages.home": "Home",
    "data:messages.deleteComment": "Delete Comment",
    "data:cb.level.author": "{{ $cb.author }}",
    '"post-body-" + data:post.id': '{{ printf "post-body-%s" (strings.TrimPrefix "post-" $p.Params.blogger_id) }}',
    '"off-" + data:commentLevel1.id': '{{ printf "off-%s" (strings.TrimPrefix "post-" $c1.id) }}',
    '"c" + data:commentLevel1.id': '{{ printf "c%s" (strings.TrimPrefix "post-" $c1.id) }}',
    '"c" + data:commentLevel2.id': '{{ printf "c%s" (strings.TrimPrefix "post-" $c2.id) }}',
    '"c" + data:commentLevel1.id + "-rt"': '{{ printf "c%s-rt" (strings.TrimPrefix "post-" $c1.id) }}',
    '"#c" + data:cb.level.id': '{{ printf "#c%s" (strings.TrimPrefix "post-" $cb.id) }}',
    "data:post.url": "{{ $p.Permalink }}",
    "data:post.link ?: data:post.url": "{{ $p.Permalink }}",
    "data:olderPageUrl": "{{ $v.older }}",
    "data:newerPageUrl": "{{ $v.newer }}",
    "data:blog.searchUrl": "{{ site.Home.Permalink }}search",
    '"https://twitter.com/share?url=" + data:blog.url.canonical': "https://twitter.com/share?url={{ $v.permalink }}",
    '"https://www.facebook.com/sharer.php?u=" + data:blog.url.canonical': "https://www.facebook.com/sharer.php?u={{ $v.permalink }}",
    '"https://api.whatsapp.com/send?text=" + data:blog.url.canonical': "https://api.whatsapp.com/send?text={{ $v.permalink }}",
    '"https://t.me/share/url?url=" + data:blog.url.canonical': "https://t.me/share/url?url={{ $v.permalink }}",
    '"https://pinterest.com/pin/create/button/?url=" + data:blog.url.canonical + "&media=" + data:blog.postImageUrl': "https://pinterest.com/pin/create/button/?url={{ $v.permalink }}&media={{ $p.Params.image }}",
    '"https://www.linkedin.com/sharing/share-offsite/?url=" + data:blog.url.canonical': "https://www.linkedin.com/sharing/share-offsite/?url={{ $v.permalink }}",
    '"https://www.tumblr.com/share/link?url=" + data:blog.url.canonical': "https://www.tumblr.com/share/link?url={{ $v.permalink }}",
    '"https://timeline.line.me/social-plugin/share?url=" + data:blog.url.canonical': "https://timeline.line.me/social-plugin/share?url={{ $v.permalink }}",
    '"mailto:?subject=" + data:post.title + "&body=" + data:blog.url.canonical': "mailto:?subject={{ $p.Title }}&body={{ $v.permalink }}",
    "data:post.date.iso8601": "{{ $p.Date.Format " + ISOFMT + " }}",
    "data:this.allBylineItems.timestamp.label": "On",
    "data:this.allBylineItems.author.label": "By",
    "data:messages.postedBy": "Posted by",
    'resizeImage(data:post.featuredImage, 400, "17:9")': "{{ $p.Params.image }}",
    'resizeImage(data:post.author.authorPhoto.image,100,"1:1")': PROFILE_PHOTO,
    "data:messages.showMore": "Show more",
    "data:messages.showLess": "Show less",
    "data:messages.share": "Share",
    "data:post.numberOfComments": "{{ $p.Params.comment_count }}",
    "data:post.embedCommentForm": "true",
    "data:post.author.profileUrl": AUTHOR_PROFILE,
    "data:post.author.name": "{{ $p.Params.author }}",
    "data:authorPhoto.image": PROFILE_PHOTO,
    "data:display-name": "Utsanjan Maity",
    "data:userUrl": AUTHOR_PROFILE,
    'resizeImage(data:cb.level.authorAvatarSrc, 100, "1:1")': "",
    "data:cb.level.deleteUrl": "",
    '"item-control " + data:cb.level.adminClass': "item-control",
    'data:post.commentFormIframeSrc appendParams {skin: "contempo"}': "",
}

# ---------------------------------------------------------------- <data:.../>
DATA = {
    "data:label.name": "{{ $label }}",
    "data:title": "{{ site.Title }}",
    "data:post.title": "{{ $p.Title }}",
    "data:post.author.name": "{{ $p.Params.author }}",
    "data:messages.postAComment": "Post a Comment",
    "data:post.numberOfComments": "{{ $p.Params.comment_count }}",
    "data:post.lastUpdated": "{{ $p.Lastmod.Format " + DATEFMT + " }}",
    "data:post.date": "{{ $p.Date.Format " + DATEFMT + " }}",
    "data:post.body": "{{ $p.RawContent | safeHTML }}",
    "data:messages.oldest": "Oldest",
    "data:messages.newest": "Newest",
    "data:messages.morePosts": "More posts",
    "data:messages.home": "Home",
    "data:cb.level.timestamp": '{{ (time.AsTime $cb.date).Format "January 2, 2006 at 3:04 PM" }}',
    "data:cb.level.author": "{{ $cb.author }}",
    "data:post.noNewCommentsText": "",
    "data:displayname": "Utsanjan Maity",
    "data:display-name": "Utsanjan Maity",
    "data:this.messages.blogComment": "",
    "data:byline.label": "",
}

# ---------------------------------------------------------------- whole-tag specials
SPECIAL = {
    # label loops: Blogger lists a post's labels alphabetically
    "<b:loop index='num' values='data:post.labels' var='label'>": '{{ range $num, $label := partial "sortedlabels" $p }}',
    "<b:loop index='i' values='data:post.labels' var='label'>": '{{ range $i, $label := partial "sortedlabels" $p }}',
    "<b:if cond='data:label.isLast != \"true\"'/>": "",
    # comments
    "<b:loop values='data:post.comments where (c => not c.inReplyTo)' var='commentLevel1'>":
        '{{ $comments := index hugo.Data.comments $p.Params.blogger_id }}{{ range $c1 := where $comments "reply_to" "" }}',
    "<b:with value='data:post.comments where (c => c.inReplyTo == data:commentLevel1.id)' var='commentL2'>":
        '{{ $commentL2 := where $comments "reply_to" $c1.id }}',
    "</b:with>": "",
    "<b:loop values='data:commentL2' var='commentLevel2'>": "{{ range $c2 := $commentL2 }}",
    "<b:include data='{level: data:commentLevel1,d: true}' name='commentblock'/>": "{{ $cb := $c1 }}[[include:commentblock]]",
    "<b:include data='{level: data:commentLevel2,d: true}' name='commentblock'/>": "{{ $cb := $c2 }}[[include:commentblock]]",
    "<li class='comment' expr:id='\"c\" + data:commentLevel1.id'>\n                              <b:class cond='data:post.adminClass' name='author-comment'/>\n                              <b:class cond='not data:post.adminClass' name='user-comment'/>":
        "<li class='comment {{ if eq $c1.author $p.Params.author }}author-comment{{ else }}user-comment{{ end }}' id='{{ printf \"c%s\" (strings.TrimPrefix \"post-\" $c1.id) }}'>",
    "<li class='comment' expr:id='\"c\" + data:commentLevel2.id'>\n                                            <b:class cond='data:post.adminClass' name='author-comment'/>\n                                            <b:class cond='not data:post.adminClass' name='user-comment'/>":
        "<li class='comment {{ if eq $c2.author $p.Params.author }}author-comment{{ else }}user-comment{{ end }}' id='{{ printf \"c%s\" (strings.TrimPrefix \"post-\" $c2.id) }}'>",
    # Search index (Pagefind) covers post bodies only; the attribute is invisible.
    "<div class='post-body' id='post-body'>": "<div class='post-body' id='post-body'{{ if $v.post }} data-pagefind-body=''{{ end }}>",
    "<b:loop values='data:post' var='post'>": "",
    "</b:if></b:loop></span></label>": "</b:if></span></label>",
    "<b:message name='messages.numberOfComments'>\n                          <b:param expr:value='data:post.numberOfComments' name='numComments'/>\n                        </b:message>":
        '{{ $p.Params.comment_count }} {{ if eq (int $p.Params.comment_count) 1 }}comment{{ else }}comments{{ end }}',
    "<b:eval expr='data:cb.level.body snippet { links: false }'/>": "{{ $cb.body | plainify }}",
    "<b:eval expr='snippet(data:post.snippets.long, {length: 90, links: false, linebreaks: false})'/>": "{{ $p.Params.snippet }}",
    # article classes
    "<article class='hentry'>\n                      <b:class cond='data:view.isMultipleItems and !data:post.featuredImage' name='noThumbnail'/>\n                      <b:class cond='data:view.isSingleItem' name='post'/>":
        "<article class='hentry{{ if and $v.multi (not $p.Params.image) }} noThumbnail{{ end }}{{ if $v.single }} post{{ end }}'>",
    # popular posts
    "<b:loop values='data:posts filter (p => p.id != data:view.postId)' var='post'>":
        '{{ range $p := where (partialCached "popular" . "popular") "Permalink" "ne" $v.permalink }}',
    "<article class='post'>\n                        <b:class cond='!data:this.postDisplay.showFeaturedImage' name='no-thumbnail'/>":
        "<article class='post no-thumbnail'>",
}

# includables that are rendered by hand-written partials or are empty
INCLUDE_PARTIAL = {
    "postMetadataJSON": '{{ partial "blogger/postMetadataJSON" (dict "p" $p "v" $v) }}',
    "widget-title": "",
    "postJumpLink": "",
    "snippetedPostThumbnail": "",
    "post-iklanTerkait": "",
}

raw_count = 0


def raw_block(text):
    """Store a verbatim block (script/style) and return a template action inserting it."""
    global raw_count
    h = hashlib.sha1(text.encode()).hexdigest()[:10]
    os.makedirs(RAW, exist_ok=True)
    with open(os.path.join(RAW, h + ".html"), "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    raw_count += 1
    return '{{ partialCached "raw" "%s" "%s" }}' % (h, h)


def piece(name):
    with open(os.path.join(PIECES, name + ".html"), encoding="utf-8") as f:
        s = f.read().strip()
    m = re.match(r"(?s)^<b:includable[^>]*?(/>|>(.*)</b:includable>)$", s)
    return (m.group(2) or "") if m else s


def translate(s, widget, depth=0):
    if depth > 12:
        raise RuntimeError("include depth")
    for k, v in SPECIAL.items():
        s = s.replace(k, v)
    # protect comments and raw script/style blocks
    s = re.sub(r"(?s)<!--.*?-->", "", s)  # html/template strips comments anyway
    s = re.sub(r"(?s)<b:comment>.*?</b:comment>", "", s)
    s = re.sub(r"(?s)<(script|style)\b[^>]*>.*?</\1>", lambda m: raw_block(m.group(0)), s)

    # includes
    def inc(m):
        attrs = dict(re.findall(r"(\w+)='([^']*)'", m.group(1)))
        name = attrs["name"]
        if name in INCLUDE_PARTIAL:
            body = INCLUDE_PARTIAL[name]
        else:
            for cand in (f"{widget}--{name}", f"Common--{name}"):
                if os.path.exists(os.path.join(PIECES, cand + ".html")):
                    body = translate(piece(cand), widget, depth + 1)
                    break
            else:
                raise KeyError(f"include {name!r} not found for widget {widget}")
        cond = attrs.get("cond")
        if cond:
            cond = cond.replace("&quot;", '"').replace("&gt;", ">").replace("&lt;", "<")
            if cond not in COND:
                raise KeyError(f"cond {cond!r}")
            body = "{{ if %s }}%s{{ end }}" % (COND[cond], body)
        return body

    s = re.sub(r"<b:include\s+([^>]*?)/>", inc, s)
    s = re.sub(r"\[\[include:(\w+)\]\]", lambda m: translate(piece(f"{widget}--{m.group(1)}"), widget, depth + 1), s)

    def cond_of(c):
        c = c.replace("&quot;", '"').replace("&gt;", ">").replace("&lt;", "<")
        if c not in COND:
            raise KeyError(f"cond {c!r}")
        return COND[c]

    s = re.sub(r"<b:if cond='([^']*)'>", lambda m: "{{ if %s }}" % cond_of(m.group(1)), s)
    s = re.sub(r"<b:elseif cond='([^']*)'/>", lambda m: "{{ else if %s }}" % cond_of(m.group(1)), s)
    s = s.replace("<b:else/>", "{{ else }}").replace("</b:if>", "{{ end }}").replace("</b:loop>", "{{ end }}")

    def ex(m):
        v = m.group(2).replace("&quot;", '"').replace("&amp;", "&").replace("&gt;", ">").replace("&lt;", "<")
        if v not in EXPR:
            raise KeyError(f"expr {v!r}")
        return "%s='%s'" % (m.group(1), EXPR[v])

    s = re.sub(r"expr:([\w-]+)='([^']*)'", ex, s)

    def da(m):
        if m.group(1) not in DATA:
            raise KeyError(f"data {m.group(1)!r}")
        return DATA[m.group(1)]

    s = re.sub(r"<(data:[\w.-]+)/>", da, s)
    left = re.findall(r"<b:[^>]*>|expr:[\w-]+=|<data:[^>]*>", s)
    if left:
        raise KeyError(f"untranslated in {widget}: {left[:5]}")
    return s


SPRITE = {}   # symbol id -> inner SVG markup


def spriteify(body):
    """Move repeated icon path data into one cached /icons.svg file.

    <svg class=.. viewBox=..>PATHS</svg>  ->  <svg class=.. viewBox=..><use href='/icons.svg?v=..#id'/></svg>
    The outer <svg> (class, size, viewBox, fill) is unchanged, so CSS and rendering are the same;
    a <symbol> without its own viewBox draws in the outer SVG's coordinate system, but clipped to
    the positive quadrant, so icons whose viewBox starts at a negative x or y (Material Symbols,
    "0 -960 960 960") would render blank and stay inline. Icons whose inner elements are styled by
    class (dark-mode toggle .svg-1/.svg-2, two-tone .svg-c) stay inline too.
    """
    def rep(m):
        attrs, inner = m.group(1), m.group(2)
        vb = re.search(r"viewBox=['\"]\s*(-?[\d.]+)[\s,]+(-?[\d.]+)", attrs)
        if vb and (float(vb.group(1)) < 0 or float(vb.group(2)) < 0):
            return m.group(0)
        if len(inner) < 120 or "class=" in inner or "{{" in inner or "id=" in inner or "style=" in inner:
            return m.group(0)
        sid = "i" + hashlib.sha1(inner.encode()).hexdigest()[:8]
        SPRITE[sid] = inner
        return "<svg%s><use href='/icons.svg?v=__ICONVER__#%s'></use></svg>" % (attrs, sid)
    return re.sub(r"(?s)<svg\b([^>]*)>(.*?)</svg>", rep, body)


def write_sprite():
    # The sprite is a standalone XML file: unlike inline SVG in HTML, a single markup error
    # makes the browser reject the whole file and every icon disappears. The theme has
    # "<path .../></path>" (HTML ignores the stray end tag); drop such end tags and refuse to
    # write a sprite that is not well-formed.
    import xml.etree.ElementTree as ET
    for k in SPRITE:
        SPRITE[k] = re.sub(r"(<(path|rect|circle|ellipse|line|polyline|polygon|stop|use)\b[^>]*/>)\s*</\2>", r"\1", SPRITE[k])
        try:
            ET.fromstring("<svg xmlns='http://www.w3.org/2000/svg'>" + SPRITE[k] + "</svg>")
        except ET.ParseError as e:
            raise SystemExit("icons.svg: symbol %s is not well-formed XML (%s): %s" % (k, e, SPRITE[k][:200]))
    svg = "<svg xmlns='http://www.w3.org/2000/svg'>" + "".join(
        "<symbol id='%s'>%s</symbol>" % (k, SPRITE[k]) for k in sorted(SPRITE)) + "</svg>\n"
    with open(os.path.join(ROOT, "static", "icons.svg"), "w", encoding="utf-8", newline="\n") as f:
        f.write(svg)
    ver = hashlib.sha1(svg.encode()).hexdigest()[:8]
    for path in [os.path.join(d, fn) for d in (OUT, RAW) for fn in os.listdir(d)]:
        with open(path, encoding="utf-8") as f:
            s = f.read()
        if "__ICONVER__" in s:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(s.replace("__ICONVER__", ver))
    print("icons.svg:", len(SPRITE), "symbols,", len(svg), "bytes")


def emit(name, body, header="{{ $p := .p }}{{ $v := .v }}"):
    os.makedirs(OUT, exist_ok=True)
    body = spriteify(body)
    body = re.sub(r"\n\s*\n+", "\n", body)
    body = re.sub(r"\n[ \t]+", "\n", body)   # template indentation (insignificant whitespace in HTML)
    body = re.sub(r"[ \t]+\n", "\n", body)
    with open(os.path.join(OUT, name + ".html"), "w", encoding="utf-8", newline="\n") as f:
        f.write(header + body.strip() + "\n")
    print("wrote", name, len(body))


def cut(s, start, end):
    """Replace the region starting with `start` through the first `end` after it."""
    i = s.index(start)
    j = s.index(end, i) + len(end)
    return s[:i], s[i:j], s[j:]


def externalize_blocks(content, wid):
    """Serve a widget's large inline <script>/<style> blocks (>= 900 chars) as cached files.

    The code is byte-identical; a parser-blocking <script src> runs at the same point as the
    inline original. Small blocks (ad loaders that use document.write) stay inline.
    """
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    n = [0]

    def rep(m):
        tag, attrs, code = m.group(1), m.group(2), m.group(3)
        if len(code) < 900 or "src=" in attrs:
            return m.group(0)
        n[0] += 1
        name = "w-%s-%d" % (wid.lower(), n[0])
        ver = hashlib.sha1(code.encode()).hexdigest()[:8]
        if tag == "script":
            d = os.path.join(root, "static", "js", "theme")
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, name + ".js"), "w", encoding="utf-8", newline="\n") as f:
                f.write(code)
            return "<script src='/js/theme/%s.js?v=%s'></script>" % (name, ver)
        with open(os.path.join(root, "static", "css", name + ".css"), "w", encoding="utf-8", newline="\n") as f:
            f.write(code)
        return "<link href='/css/%s.css?v=%s' rel='stylesheet' type='text/css'/>" % (name, ver)

    return re.sub(r"(?s)<(script|style)\b([^>]*)>(.*?)</\1>", rep, content)


def main():
    # Header: everything except the header widget, which is hand-written (title logic).
    h = piece("header")
    a, _, b = cut(h, "<b:section id='header-widget'", "</b:section>")
    h = a + '{{ partial "header-widget" (dict "p" $p "v" $v) }}' + b
    h = h.replace("<b:if cond='data:view.isSingleItem'>", "<b:if cond='data:view.isSingleItem'>", 1)
    emit("header", translate(h, "Header00"))

    # Navigation menu (Menu Navigasi). The "Tsunami Bomber" entry is removed (harassment tool).
    n = piece("HTML00--main")
    emit("nav", translate(n, "HTML00"))

    # Post (list item and single item)
    emit("post", translate(piece("Blog00--postCommentsAndAd"), "Blog00"))
    emit("pager", translate(piece("Blog00--postPagination"), "Blog00"))

    # Profile widget body (Profile00 -> content -> userProfile)
    emit("profile", translate(piece("Profile00--userProfile"), "Profile00"))

    # Popular posts list
    emit("popular", translate(piece("PopularPosts00--snippetedPosts"), "PopularPosts00"))

    # Raw HTML widget contents (CDATA settings) and their wrapper scripts
    for wid in ("HTML002", "HTML2", "HTML3", "HTML4", "HTML5"):
        with open(os.path.join(PIECES, wid + ".html"), encoding="utf-8") as f:
            w = f.read()
        content = re.search(r"(?s)<b:widget-setting name='content'>(.*?)</b:widget-setting>", w).group(1)
        # Carousel images were served from this repo's old GitHub Pages site; serve them locally.
        content = content.replace("https://dynasage.github.io/DynaSage-Blog/blogfiles/", "/blogfiles/")
        content = externalize_blocks(content, wid)
        content = spriteify(content)
        os.makedirs(RAW, exist_ok=True)
        with open(os.path.join(RAW, f"widget-{wid}.html"), "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
        main_ = piece(f"{wid}--main").replace("<data:content/>", '{{ partialCached "raw" "widget-%s" "widget-%s" }}' % (wid, wid))
        emit(f"widget-{wid}", translate(main_, wid), header="")

    # Label widget (list display, alphabetical, with counts). Blogger rendered all labels into
    # the page; with 3,263 labels that is ~1 MB per page, so labels after the 4th are filled
    # into the same markup from /labels.json when the page loads (js/labels.js).
    SPECIAL.update({
        "<b:loop index='tags' values='data:labels' var='label'>": "{{ range $tags, $label := first 5 (partialCached \"orderedlabels\" . \"orderedlabels\") }}",
        "<b:loop index='alltags' values='data:labels' var='label'>": "{{ range $alltags, $label := slice }}",
        "<b:eval expr='\"+\" + (data:labels.length - 4) + \" more\"'/>": "+{{ sub (len (partialCached \"orderedlabels\" . \"orderedlabels\")) 4 }} more",
        "<div class='widget-content'>\n                    <b:class expr:name='data:this.display + \"-label\"'/>": "<div class='widget-content list-label'>",
        "<b:include cond='data:this.display == \"cloud\"' name='cloud'/>": "",
        "<b:include cond='data:this.display == \"list\"' name='list'/>": "[[include:list]]",
    })
    COND.update({"data:tags <= 3": "le $tags 3", "data:tags == 4": "eq $tags 4", "data:alltags >= 4": "true"})
    DATA.update({"data:label.count": "{{ (index hugo.Data.labels $label).c }}"})
    emit("labels", translate(piece("Label00--content"), "Label00"), header="")

    # Script/style blocks of <head> and the end of <body>, in theme order (byte-identical bodies).
    def blk(n, kind="script"):
        with open(os.path.join(PIECES, "_%02d_%s.txt" % (n, kind)), encoding="utf-8") as f:
            return f.read()

    def raw(name, text):
        with open(os.path.join(RAW, name + ".html"), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)

    # Large blocks are served as external files (identical code; a parser-blocking
    # <script src> runs at the same point in the page as the inline original). This keeps
    # 18,000 pages under GitHub Pages' 1 GB limit and lets browsers cache the theme code.
    jsdir = os.path.join(ROOT, "static", "js", "theme")
    os.makedirs(jsdir, exist_ok=True)

    def ext_js(name, code):
        with open(os.path.join(jsdir, name + ".js"), "w", encoding="utf-8", newline="\n") as f:
            f.write(code)
        ver = hashlib.sha1(code.encode()).hexdigest()[:8]
        return "<script src='/js/theme/%s.js?v=%s'></script>\n" % (name, ver)

    def ext_css(name, css):
        with open(os.path.join(ROOT, "static", "css", name + ".css"), "w", encoding="utf-8", newline="\n") as f:
            f.write(css)
        ver = hashlib.sha1(css.encode()).hexdigest()[:8]
        return "<link href='/css/%s.css?v=%s' rel='stylesheet' type='text/css'/>\n" % (name, ver)

    raw("head-1", ext_js("defer", blk(7)))                                            # defer.js
    raw("head-single", ext_js("toc", blk(8)))                                         # medianTOC()
    raw("head-2", ext_css("theme-extra", blk(9, "style")))                            # anti-adblock, translate, social buttons
    raw("head-3",
        "<script>" + blk(13) + "\n</script><script async='async' src='https://cdn.onesignal.com/sdks/OneSignalSDK.js'>\n</script>"
        "<style>" + blk(15, "style") + "</style>\n"
        "<script>" + blk(16) + "</script>\n<script>" + blk(17) + "</script>\n")
    raw("body-dark", "<script>" + blk(18) + "</script>\n")
    raw("foot-common",
        ext_js("main", blk(37)) +
        "<script crossorigin='anonymous' integrity='sha384-b5kHyXgcpbZJO/tY9Ul7kGkf1S0CWuKcCD38l8YkeH8z8QjE0GmW1gYU5S9FOnJ0' src='https://cdn.jsdelivr.net/npm/bootstrap@5.0.0-beta2/dist/js/bootstrap.bundle.min.js'>\n</script>\n"
        "<script src='https://ajax.googleapis.com/ajax/libs/jquery/1.8.3/jquery.min.js' type='text/javascript'></script>\n"
        "<script type='text/javascript'>" + blk(41) + "</script>\n"
        "<div id='fb-root'></div>\n<div class='fb-customerchat' id='fb-customer-chat'>\n</div>\n" +
        ext_js("fb-chat", blk(42) + "\n" + blk(43)) +
        "<amp-install-serviceworker data-iframe-src='/offline.html' layout='nodisplay' src='/serviceworker.js'></amp-install-serviceworker>\n"
        "<script type='text/javascript'>" + blk(44) + "</script>\n"
        "<script type='text/javascript'>" + blk(45) + "</script>\n" +
        ext_js("translate", blk(46) + "\n" + blk(47)) +
        ext_js("progress-install", blk(48)) +
        "<script src='https://code.responsivevoice.org/responsivevoice.js?key=b4nRIxVi'></script>\n" +
        ext_js("cookies", blk(50)))
    raw("foot-multi", ext_js("infinite", blk(5)))                                     # infinite scroll (Load more)
    raw("foot-single", ext_js("precopy", blk(51)))                                    # <pre> copy

    # Translate widget body
    emit("translate", translate(piece("Translate1--content"), "Translate1"), header="")
    write_sprite()
    print("raw blocks:", raw_count)


if __name__ == "__main__":
    try:
        main()
    except KeyError as e:
        print("UNMAPPED:", e)
        sys.exit(1)
