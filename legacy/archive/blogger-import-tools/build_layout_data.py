#!/usr/bin/env python3
"""Create data/layout.json (the Admin -> Layout page's data) from the original Blogger theme.

Lists every section of the theme in order with its gadgets: id, type, title, visible, locked
and the gadget settings, exactly as Blogger stored them in theme-layouts.xml. The content of
HTML/JavaScript gadgets lives in snippets/widget-<ID>.html (the files the blog's templates
insert verbatim); missing ones are created from the theme.

Run once (or to reset the layout to the original theme):
    python3 tools/build_layout_data.py [path/to/theme-layouts.xml]
Existing snippets/widget-*.html files are never overwritten (they may have been optimised
or edited in the admin).
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_THEME = os.path.join(ROOT, "legacy", "blogfiles", "theme-layouts.xml")

# Blogger's default gadget names, shown in the layout editor when a gadget has no title
TYPE_NAMES = {
    "Header": "Page Header", "HTML": "HTML/JavaScript", "FeaturedPost": "Featured Post",
    "Blog": "Blog Posts", "Profile": "Profile", "PopularPosts": "Popular Posts",
    "Label": "Labels", "Translate": "Translate", "BlogSearch": "Blog Search",
    "BlogArchive": "Blog Archive", "Image": "Image", "LinkList": "Link List", "Text": "Text",
    "TextList": "List", "PageList": "Pages", "Stats": "Blog's stats", "ContactForm": "Contact Form",
    "Followers": "Followers", "Feed": "Feed", "Subscribe": "Subscription Links",
    "Attribution": "Attribution", "ReportAbuse": "Report Abuse", "Wikipedia": "Wikipedia",
    "BlogList": "Blog List", "AdSense": "AdSense",
}


def attrs(s):
    return dict(re.findall(r"([\w:-]+)='([^']*)'", s))


def unxml(s):
    return (s.replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')
             .replace("&apos;", "'").replace("&amp;", "&"))


def value(v):
    v = v.strip()
    m = re.match(r"^<!\[CDATA\[(.*)\]\]>$", v, re.S)
    if m:
        return m.group(1)
    v = unxml(v)
    if v in ("true", "false"):
        return v == "true"
    if re.fullmatch(r"-?\d+", v) and len(v) < 10:
        return int(v)
    return v


def main():
    theme = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_THEME
    xml = open(theme, encoding="utf-8").read()
    sections = []
    for m in re.finditer(r"<b:section\b([^>]*)>(.*?)</b:section>", xml, re.S):
        a = attrs(m.group(1))
        sec = {"id": a["id"], "showaddelement": a.get("showaddelement", "true") != "false",
               "maxwidgets": int(a["maxwidgets"]) if a.get("maxwidgets") else None, "widgets": []}
        for w in re.finditer(r"<b:widget\b([^>]*)>(.*?)</b:widget>", m.group(2), re.S):
            wa = attrs(w.group(1))
            settings = {}
            s = re.search(r"<b:widget-settings>(.*?)</b:widget-settings>", w.group(2), re.S)
            if s:
                for k, v in re.findall(r"<b:widget-setting name='([^']*)'>(.*?)</b:widget-setting>", s.group(1), re.S):
                    settings[k] = value(v)
            content = settings.pop("content", None)
            wid, wtype = wa["id"], wa.get("type", "")
            sec["widgets"].append({
                "id": wid, "type": wtype, "title": unxml(wa.get("title", "")),
                "visible": wa.get("visible", "true") != "false", "locked": wa.get("locked", "false") == "true",
                "settings": settings,
            })
            if wtype == "HTML" and content is not None:
                raw = os.path.join(ROOT, "snippets", f"widget-{wid}.html")
                if not os.path.exists(raw):
                    with open(raw, "w", encoding="utf-8") as f:
                        f.write(content)
        sections.append(sec)
    out = {"_comment": "Gadget arrangement, edited in Admin -> Layout. HTML/JavaScript gadget content: snippets/widget-<id>.html",
           "typeNames": TYPE_NAMES, "sections": sections}
    with open(os.path.join(ROOT, "data", "layout.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("data/layout.json:", ", ".join(f"{s['id']}({len(s['widgets'])})" for s in sections))


if __name__ == "__main__":
    main()
