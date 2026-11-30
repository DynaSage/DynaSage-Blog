#!/usr/bin/env python3
"""Extract the original Blogger theme (theme-layouts.xml) into reusable pieces.

Outputs (all generated, do not edit by hand -- edit this script and re-run):
  static/css/skin.css          b:skin CSS with Blogger <Variable> values resolved
  static/css/theme-extra.css   anti-adblock / translate / social-button styles from <head>
  tools/theme-pieces/*.html    raw HTML of each theme region (Blogger syntax kept), used as the
                               reference the Hugo partials in layouts/ were ported from
  static/js/*.js               theme scripts, byte-identical to what Blogger served
"""
import os
import re
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
THEME = os.path.join(ROOT, "legacy", "blogger", "Blogs", "DynaSage_", "theme-layouts.xml")
NSMAP = {
    "http://www.google.com/2005/gml/b": "b",
    "http://www.google.com/2005/gml/data": "data",
    "http://www.google.com/2005/gml/expr": "expr",
    "http://www.w3.org/1999/xhtml": "",
    "http://ogp.me/ns/fb#": "fb",
    "http://www.w3.org/2000/svg": "",
}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr", "include"}
RAW_TEXT = {"script", "style"}


def qname(tag):
    if tag.startswith("{"):
        ns, local = tag[1:].split("}", 1)
        prefix = NSMAP.get(ns, ns)
        return f"{prefix}:{local}" if prefix else local
    return tag


def esc_text(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def esc_attr(s):
    return s.replace("&", "&amp;").replace("'", "&#39;")


SVG_NS = "{http://www.w3.org/2000/svg}"


def serialize(el, raw=False, in_svg=False):
    """HTML serialisation as Blogger would emit it (attributes single-quoted)."""
    if el.tag is ET.Comment:
        return "<!--" + (el.text or "") + "-->" + (el.tail or "" if raw else esc_text(el.tail or ""))
    name = qname(el.tag)
    attrs = "".join(f" {qname(k)}='{esc_attr(v)}'" for k, v in el.attrib.items())
    is_svg = el.tag.startswith(SVG_NS)
    if is_svg and not in_svg:
        attrs += " xmlns='http://www.w3.org/2000/svg'"
    child_raw = raw or name in RAW_TEXT or name == "b:widget-setting"
    inner = (el.text or "") if child_raw else esc_text(el.text or "")
    inner += "".join(serialize(c, child_raw, in_svg or is_svg) for c in el)
    if (name in VOID or name.split(":")[0] in ("b", "data")) and not inner:
        out = f"<{name}{attrs}/>"
    else:
        out = f"<{name}{attrs}>{inner}</{name}>"
    tail = el.tail or ""
    return out + (tail if raw else esc_text(tail))


def resolve_skin(css):
    """Resolve Blogger skin variables: $(name) -> value attribute of <Variable name=...>."""
    vars_ = {}
    for m in re.finditer(r"<Variable\s+([^>]*?)/>", css, re.S):
        attrs = dict(re.findall(r'(\w[\w.]*)="([^"]*)"', m.group(1)))
        name = attrs.get("name")
        if not name:
            continue
        val = attrs.get("value", attrs.get("default", ""))
        if "color" in attrs:
            val = val.replace("$(color)", attrs["color"])
        vars_[name] = val.replace("&#39;", "'").replace("&quot;", '"')

    def sub(s, depth=0):
        if depth > 10:
            return s
        return re.sub(r"\$\(([\w.]+)\)", lambda m: sub(vars_.get(m.group(1), m.group(0)), depth + 1), s)

    # Blogger keeps the variable definitions inside the leading comment and substitutes the rest.
    head, sep, rest = css.partition("</b:template-skin>") if "</b:template-skin>" in css else ("", "", css)
    return sub(css), vars_


def main():
    with open(THEME, encoding="utf-8") as f:
        src = f.read()
    # The theme uses an undeclared fb: prefix (Facebook comments); declare it so it parses.
    src = src.replace("xmlns:b=", "xmlns:fb='http://ogp.me/ns/fb#' xmlns:b=", 1)
    parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
    root = ET.fromstring(src, parser=parser)
    out_pieces = os.path.join(ROOT, "tools", "theme-pieces")
    os.makedirs(out_pieces, exist_ok=True)
    os.makedirs(os.path.join(ROOT, "static", "css"), exist_ok=True)
    os.makedirs(os.path.join(ROOT, "static", "js"), exist_ok=True)

    def write(rel, text):
        path = os.path.join(ROOT, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)

    # ---- skin
    skin = root.find(".//{http://www.google.com/2005/gml/b}skin")
    css, vars_ = resolve_skin(skin.text)
    unresolved = sorted(set(re.findall(r"\$\([\w.]+\)", css)))
    write("static/css/skin.css", css)
    print("skin.css", len(css), "bytes; variables:", len(vars_), "unresolved:", unresolved)

    # ---- every element with an id, plus every b:includable / b:widget, as raw pieces
    def walk(el, path=""):
        for c in el:
            if c.tag is ET.Comment:
                continue
            name = qname(c.tag)
            ident = c.get("id")
            if ident and name in ("b:includable", "b:widget", "b:section", "header", "div", "ul", "footer", "section"):
                parent_widget = path
                fname = (parent_widget + "--" if name == "b:includable" and parent_widget else "") + ident
                fname = re.sub(r"[^A-Za-z0-9_.-]", "_", fname)
                write(f"tools/theme-pieces/{fname}.html", serialize(c).rsplit(">", 0)[0])
            walk(c, ident if name in ("b:widget", "b:defaultmarkup") and ident else (c.get("type") if name == "b:defaultmarkup" else path))

    walk(root)

    # ---- head-level <style>/<script> blocks in document order
    head = root.find("{http://www.w3.org/1999/xhtml}head") or root
    blocks = []
    for el in root.iter():
        n = qname(el.tag) if el.tag is not ET.Comment else ""
        if n in ("style", "script"):
            blocks.append((n, el))
    for i, (n, el) in enumerate(blocks):
        txt = el.text or ""
        src = el.get("src", "")
        write(f"tools/theme-pieces/_{i:02d}_{n}{'_src' if src else ''}.txt", (src + "\n" if src else "") + txt)
    print("style/script blocks:", len(blocks))


if __name__ == "__main__":
    main()
