#!/usr/bin/env python3
"""Usage: identity.py original.docx rebuilt.docx [--json out.json]
Strict numeric comparison. Prints one line per category with the number of differences, the share of each category that matches, and an overall
percentage, and exits 0 only when every count is 0 (IDENTICAL). It never normalises whitespace. The percentage of a category is the share of its units that
match (paragraphs, characters, cells, pictures and so on); the overall one is the mean over the categories that have something to compare. A percentage
reads 100.00 only when its count is 0 and is capped at 99.99 otherwise, so a rounded figure never hides a difference.
Text and formatting are compared per character and per effective value, so direct formatting
moved into a style still matches, and a lost line break or space does not.
"""
import difflib, hashlib, json, math, posixpath, sys, zipfile
import xml.etree.ElementTree as ET
from collections import Counter

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
WP = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}"
MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
PKG_SKIP = ("docProps/", "[Content_Types].xml", "_rels/.rels")
JC = {"start": "left", "end": "right", "both": "both", "distribute": "distribute"}


def attr(el, name, ns=W):
    return None if el is None else el.get(ns + name)


def on(el):
    """A toggle element counts as on unless its val is 0, false, off or none."""
    return el is not None and attr(el, "val") not in ("0", "false", "off", "none")


class Package:
    def __init__(self, path):
        self.z = zipfile.ZipFile(path)
        self.names = set(self.z.namelist())
        self.theme = self._theme()
        self.styles = ET.fromstring(self.z.read("word/styles.xml"))
        self.by_id = {s.get(W + "styleId"): s for s in self.styles.findall(W + "style")}
        dd = self.styles.find(W + "docDefaults")
        self.dd_r = dd.find(f"{W}rPrDefault/{W}rPr") if dd is not None else None
        self.dd_p = dd.find(f"{W}pPrDefault/{W}pPr") if dd is not None else None
        self.default_p = next((k for k, s in self.by_id.items() if s.get(W + "type") == "paragraph" and attr(s, "default") in ("1", "true")), None)
        self.rels = self._rels("word/document.xml")
        self.doc = ET.fromstring(self.z.read("word/document.xml"))

    def _theme(self):
        import re
        if "word/theme/theme1.xml" not in self.names:
            return {}
        t = self.z.read("word/theme/theme1.xml").decode("utf-8", "replace")
        pick = lambda k: (re.search(rf'<a:{k}Font>\s*<a:latin typeface="([^"]*)"', t) or [None, None])[1]
        return {"majorHAnsi": pick("major"), "minorHAnsi": pick("minor")}

    def _rels(self, part):
        d, base = posixpath.split(part)
        rel = posixpath.join(d, "_rels", base + ".rels")
        if rel not in self.names:
            return {}
        out = {}
        for r in ET.fromstring(self.z.read(rel)):
            target = r.get("Target")
            if r.get("TargetMode") == "External":
                continue
            out[r.get("Id")] = posixpath.normpath(posixpath.join(d, target)) if not target.startswith("/") else target[1:]
        return out

    def rel_targets_external(self):
        if not hasattr(self, "_ext"):
            rel = "word/_rels/document.xml.rels"
            self._ext = {r.get("Id"): r.get("Target") for r in ET.fromstring(self.z.read(rel))} if rel in self.names else {}
        return self._ext

    def chain(self, sid):
        """Style elements from the root ancestor down to sid."""
        order, seen = [], set()
        while sid and sid in self.by_id and sid not in seen:
            seen.add(sid)
            order.append(self.by_id[sid])
            based = self.by_id[sid].find(W + "basedOn")
            sid = attr(based, "val") if based is not None else None
        return list(reversed(order))


def rpr_values(el, pkg, out):
    if el is None:
        return out
    for child in el:
        tag = child.tag.replace(W, "")
        if tag == "rFonts":
            name = attr(child, "ascii") or attr(child, "hAnsi") or attr(child, "eastAsia") or attr(child, "cs")
            theme = attr(child, "asciiTheme") or attr(child, "hAnsiTheme")
            if theme:
                name = pkg.theme.get("majorHAnsi" if theme.startswith("major") else "minorHAnsi", theme)
            if name:
                out["font"] = name.lower()
        elif tag in ("b", "i", "caps", "smallCaps", "strike", "dstrike", "vanish"):
            out[tag] = on(child)
        elif tag == "sz":
            out["sz"] = attr(child, "val")
        elif tag == "u":
            out["u"] = attr(child, "val") or "single"
        elif tag == "color":
            out["color"] = (attr(child, "val") or "").lower() + "/" + (attr(child, "themeColor") or "")
        elif tag == "highlight":
            out["highlight"] = attr(child, "val")
        elif tag == "shd":
            out["shd"] = (attr(child, "fill") or "").lower()
        elif tag == "vertAlign":
            out["vertAlign"] = attr(child, "val")
        elif tag == "spacing":
            out["charspacing"] = attr(child, "val")
        elif tag == "w":
            out["scale"] = attr(child, "val")
        elif tag == "position":
            out["position"] = attr(child, "val")
    return out


def run_format(pkg, p_style, r_style, direct):
    out = {}
    rpr_values(pkg.dd_r, pkg, out)
    for s in pkg.chain(p_style):
        rpr_values(s.find(W + "rPr"), pkg, out)
    for s in pkg.chain(r_style):
        rpr_values(s.find(W + "rPr"), pkg, out)
    rpr_values(direct, pkg, out)
    return out


def ppr_values(el, out):
    if el is None:
        return out
    for child in el:
        tag = child.tag.replace(W, "")
        if tag == "jc":
            v = attr(child, "val")
            out["jc"] = JC.get(v, v)
        elif tag == "spacing":
            for k in ("before", "after", "line", "lineRule", "beforeAutospacing", "afterAutospacing"):
                if attr(child, k) is not None:
                    out[k] = attr(child, k)
        elif tag == "ind":
            for k, names in (("left", ("left", "start")), ("right", ("right", "end")), ("firstLine", ("firstLine",)), ("hanging", ("hanging",))):
                for n in names:
                    if attr(child, n) is not None:
                        out[k] = attr(child, n)
        elif tag in ("keepNext", "keepLines", "pageBreakBefore", "widowControl", "contextualSpacing"):
            out[tag] = on(child)
        elif tag == "numPr":
            out["numId"] = attr(attr_el(child, "numId"), "val")
            out["ilvl"] = attr(attr_el(child, "ilvl"), "val") or "0"
        elif tag == "tabs":
            out["tabs"] = sorted((attr(t, "pos"), attr(t, "val"), attr(t, "leader")) for t in child if t.tag == W + "tab")
        elif tag == "pBdr":
            out["pBdr"] = {side.tag.replace(W, ""): (attr(side, "val"), attr(side, "sz"), attr(side, "color"), attr(side, "space")) for side in child}
        elif tag == "shd":
            out["shd"] = (attr(child, "fill") or "").lower()
        elif tag == "outlineLvl":
            out["outlineLvl"] = attr(child, "val")
    return out


def attr_el(parent, name):
    return None if parent is None else parent.find(W + name)


def numbering(pkg, num_id, ilvl):
    """What a list level looks like (format, text, start, indent, run font), so Pandoc giving a list a new id does not count as a difference."""
    if "word/numbering.xml" not in pkg.names or num_id in (None, "0"):
        return None
    if not hasattr(pkg, "_num"):
        root = ET.fromstring(pkg.z.read("word/numbering.xml"))
        pkg._num = ({a.get(W + "abstractNumId"): a for a in root.findall(W + "abstractNum")},
                    {n.get(W + "numId"): n for n in root.findall(W + "num")})
    abstract, nums = pkg._num
    num = nums.get(num_id)
    link = attr(attr_el(num, "abstractNumId"), "val") if num is not None else None
    absn = abstract.get(link)
    if absn is None:
        return ("missing",)
    for lvl in absn.findall(W + "lvl"):
        if lvl.get(W + "ilvl") == ilvl:
            ind = lvl.find(f"{W}pPr/{W}ind")
            fmt = attr(attr_el(lvl, "numFmt"), "val")
            return (fmt, attr(attr_el(lvl, "lvlText"), "val"), None if fmt == "bullet" else attr(attr_el(lvl, "start"), "val"),
                    attr(ind, "left"), attr(ind, "hanging"), attr(ind, "firstLine"),
                    attr(lvl.find(f"{W}rPr/{W}rFonts"), "ascii"))
    return ("missing level",)


def para_format(pkg, p_style, direct):
    out = {}
    ppr_values(pkg.dd_p, out)
    for s in pkg.chain(p_style):
        ppr_values(s.find(W + "pPr"), out)
    ppr_values(direct, out)
    if out.get("numId") is not None:
        out["list"] = numbering(pkg, out.pop("numId"), out.pop("ilvl", "0"))
    return out


def paragraph_chars(pkg, p):
    """Text and the effective run format of each character, skipping nested text boxes and the VML fallback."""
    ppr = p.find(W + "pPr")
    ps = attr(attr_el(ppr, "pStyle"), "val") if ppr is not None else None
    if ps is None:
        ps = pkg.default_p
    chars, fmts = [], []
    cache = {}

    def walk(el, rstyle_direct):
        for child in el:
            if child.tag in (MC + "Fallback", W + "txbxContent", W + "pPr", W + "sectPr"):
                continue
            if child.tag == W + "r":
                rpr = child.find(W + "rPr")
                rs = attr(attr_el(rpr, "rStyle"), "val")
                key = (rs, id(rpr))
                if key not in cache:
                    cache[key] = run_format(pkg, ps, rs, rpr)
                f = tuple(sorted(cache[key].items(), key=lambda kv: kv[0]))
                for piece in child:
                    text = {W + "t": lambda e: e.text or "", W + "tab": lambda e: "\t", W + "cr": lambda e: "\n",
                            W + "noBreakHyphen": lambda e: "\u2011", W + "softHyphen": lambda e: "\u00ad"}.get(piece.tag)
                    if piece.tag == W + "br":
                        text = (lambda e: "\f") if attr(piece, "type") == "page" else (lambda e: "\n")
                    if text is None:
                        continue
                    s = text(piece)
                    chars.extend(s)
                    fmts.extend([f] * len(s))
            elif child.tag in (W + "hyperlink", W + "ins", W + "smartTag", W + "sdt", W + "sdtContent", W + "fldSimple"):
                walk(child, rstyle_direct)
            elif child.tag in (W + "drawing", W + "pict", MC + "AlternateContent"):
                continue

    walk(p, None)
    return "".join(chars), fmts, para_format(pkg, ps, ppr), ps


def paragraphs(pkg):
    out = []

    def visit(el):
        for child in el:
            if child.tag in (MC + "Fallback",):
                continue
            if child.tag == W + "p":
                out.append(paragraph_chars(pkg, child))
            visit(child)
    visit(pkg.doc)
    return out


def tbl_props(el, pkg):
    if el is None:
        return {}
    out = {}
    for child in el:
        tag = child.tag.replace(W, "")
        if tag in ("tblW", "tcW"):
            out[tag] = (attr(child, "w"), attr(child, "type"))
        elif tag == "gridSpan":
            out["gridSpan"] = attr(child, "val")
        elif tag == "vMerge":
            out["vMerge"] = attr(child, "val") or "continue"
        elif tag in ("tblBorders", "tcBorders"):
            out[tag] = {side.tag.replace(W, ""): (attr(side, "val"), attr(side, "sz"), attr(side, "color")) for side in child}
        elif tag == "shd":
            out["shd"] = (attr(child, "fill") or "").lower()
        elif tag == "vAlign":
            out["vAlign"] = attr(child, "val")
        elif tag == "jc":
            out["jc"] = attr(child, "val")
        elif tag == "tblInd":
            out["tblInd"] = (attr(child, "w"), attr(child, "type"))
        elif tag in ("tblCellMar", "tcMar"):
            out[tag] = {side.tag.replace(W, ""): (attr(side, "w"), attr(side, "type")) for side in child}
        elif tag == "tblLayout":
            out["tblLayout"] = attr(child, "type")
        elif tag == "tblLook":
            out["tblLook"] = sorted(child.attrib.items())
        elif tag == "trHeight":
            out["trHeight"] = (attr(child, "val"), attr(child, "hRule"))
        elif tag in ("cantSplit", "tblHeader"):
            out[tag] = on(child)
    return out


def tables(pkg):
    out = []
    for tbl in pkg.doc.iter(W + "tbl"):
        tpr = tbl.find(W + "tblPr")
        style = attr(attr_el(tpr, "tblStyle"), "val")
        grid = [attr(g, "w") for g in tbl.findall(f"{W}tblGrid/{W}gridCol")]
        rows = []
        for tr in tbl.findall(W + "tr"):
            trpr = tr.find(W + "trPr")
            cells = []
            for tc in tr.findall(W + "tc"):
                cells.append(tbl_props(tc.find(W + "tcPr"), pkg))
            rows.append({"trPr": tbl_props(trpr, pkg), "cells": cells})
        out.append({"style": style, "tblPr": tbl_props(tpr, pkg), "grid": grid, "rows": rows})
    return out


def sections(pkg):
    out = []
    for sp in pkg.doc.iter(W + "sectPr"):
        pg = sp.find(W + "pgSz")
        mar = sp.find(W + "pgMar")
        cols = sp.find(W + "cols")
        item = {"pgSz": sorted(pg.attrib.items()) if pg is not None else None,
                "pgMar": sorted(mar.attrib.items()) if mar is not None else None,
                "cols": sorted(cols.attrib.items()) if cols is not None else None,
                "titlePg": on(sp.find(W + "titlePg")), "headers": [], "footers": []}
        for ref in sp:
            if ref.tag in (W + "headerReference", W + "footerReference"):
                kind = "headers" if ref.tag == W + "headerReference" else "footers"
                part = pkg.rels.get(ref.get(R + "id"))
                text = header_text(pkg, part)
                item[kind].append((attr(ref, "type"), text))
        out.append(item)
    return out


def header_text(pkg, part):
    if not part or part not in pkg.names:
        return None
    root = ET.fromstring(pkg.z.read(part))
    lines = []
    for p in root.iter(W + "p"):
        lines.append("".join(t.text or "" for t in p.iter(W + "t")))
    return lines


DRAWING_TAGS = {WP + t for t in ("extent", "effectExtent", "simplePos", "positionH", "positionV", "posOffset", "align", "docPr",
                                 "wrapNone", "wrapSquare", "wrapTight", "wrapThrough", "wrapTopAndBottom")} | {A + "off", A + "ext", A + "srcRect", A + "blip"}


def images(pkg):
    """One entry per picture: how it is placed (inline or anchored, its distances, position, wrap, size, crop), its alt text and a hash of its bytes."""
    out = []
    for d in pkg.doc.iter(W + "drawing"):
        form = []
        for el in d.iter():
            if el.tag in (WP + "inline", WP + "anchor"):
                form.append([el.tag.replace(WP, "wp:")] + sorted((k, v) for k, v in el.attrib.items() if "{" not in k))
            elif el.tag in DRAWING_TAGS:
                if el.tag == A + "blip":
                    part = pkg.rels.get(el.get(R + "embed"))
                    data = pkg.z.read(part) if part in pkg.names else b""
                    form.append(["blip", hashlib.sha256(data).hexdigest()[:16], len(data)])
                else:
                    keep = [(k, v) for k, v in el.attrib.items() if k != "id"]
                    form.append([el.tag.split("}")[1]] + sorted(keep) + ([(el.text or "").strip()] if el.tag in (WP + "posOffset", WP + "align") else []))
        out.append(form)
    return out


def fields(pkg):
    """Field instructions in order (SEQ numbers, TOC, PAGEREF), complex and simple."""
    out = []
    for el in pkg.doc.iter():
        if el.tag == W + "instrText":
            out.append(" ".join((el.text or "").split()))
        elif el.tag == W + "fldSimple":
            out.append(" ".join((attr(el, "instr") or "").split()))
    return out


def links(pkg):
    """Bookmark names, and each hyperlink's target and shown text."""
    marks, hyper = [], []
    for el in pkg.doc.iter():
        if el.tag == W + "bookmarkStart":
            marks.append(attr(el, "name"))
        elif el.tag == W + "hyperlink":
            target = attr(el, "anchor") or pkg.rel_targets_external().get(el.get(R + "id"))
            hyper.append((target, "".join(t.text or "" for t in el.iter(W + "t"))))
    return sorted(m for m in marks if m), hyper


def properties(pkg):
    """The document properties a reader sees: title, author, dates and the like."""
    if "docProps/core.xml" not in pkg.names:
        return {}
    return {e.tag.split("}")[1]: (e.text or "").strip() for e in ET.fromstring(pkg.z.read("docProps/core.xml"))}


def compare(orig, reb):
    res = {}
    ta, tb = [t for t, _, _, _ in orig], [t for t, _, _, _ in reb]
    sm = difflib.SequenceMatcher(None, ta, tb, autojunk=False)
    char_fmt, para_rows, kinds, char_kinds = 0, 0, Counter(), Counter()
    removed = added = changed = 0
    text_chars = 0
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            for k in range(i2 - i1):
                ca, fa, pa, _ = orig[i1 + k]
                cb, fb, pb, _ = reb[j1 + k]
                diffs = sum(1 for x, y in zip(fa, fb) if x != y) + abs(len(fa) - len(fb))
                char_fmt += diffs
                for x, y in zip(fa, fb):
                    if x != y:
                        dx, dy = dict(x), dict(y)
                        for key in sorted(set(dx) | set(dy)):
                            if dx.get(key) != dy.get(key):
                                char_kinds[f"{key} {dx.get(key)}>{dy.get(key)}"] += 1
                if pa != pb:
                    para_rows += 1
                    for key in sorted(set(pa) | set(pb), key=str):
                        if pa.get(key) != pb.get(key):
                            kinds[f"{key}"] += 1
        elif op == "delete":
            removed += i2 - i1
        elif op == "insert":
            added += j2 - j1
        else:
            n = max(i2 - i1, j2 - j1)
            changed += n
            pairs = min(i2 - i1, j2 - j1)
            for k in range(pairs):
                text_chars += sum(max(i2_ - i1_, j2_ - j1_) for _, i1_, i2_, j1_, j2_ in difflib.SequenceMatcher(None, ta[i1 + k], tb[j1 + k], autojunk=False).get_opcodes() if _ != "equal")
            removed += (i2 - i1) - pairs
            added += (j2 - j1) - pairs
    res["text"] = {"original": len(ta), "rebuilt": len(tb), "removed": removed, "added": added, "changed": changed, "changed_characters": text_chars}
    res["character format"] = {"characters": char_fmt, "kinds": dict(char_kinds.most_common(8))}
    res["paragraph format"] = {"paragraphs": para_rows, "kinds": dict(kinds.most_common(12))}
    return res


def table_diff(a, b):
    out = {"tables": (len(a), len(b)), "differing_tables": 0, "differing_cells": 0, "differing_rows": 0, "kinds": Counter()}
    if len(a) != len(b):
        out["differing_tables"] += abs(len(a) - len(b))
    for ta, tb in zip(a, b):
        bad = False
        for key in ("style", "tblPr", "grid"):
            if ta[key] != tb[key]:
                out["kinds"][f"table {key}"] += 1
                bad = True
        if len(ta["rows"]) != len(tb["rows"]):
            out["differing_rows"] += abs(len(ta["rows"]) - len(tb["rows"]))
            bad = True
        for ra, rb in zip(ta["rows"], tb["rows"]):
            if ra["trPr"] != rb["trPr"]:
                out["differing_rows"] += 1
                bad = True
            if len(ra["cells"]) != len(rb["cells"]):
                out["differing_cells"] += abs(len(ra["cells"]) - len(rb["cells"]))
                bad = True
            for ca, cb in zip(ra["cells"], rb["cells"]):
                if ca != cb:
                    out["differing_cells"] += 1
                    bad = True
                    for key in sorted(set(ca) | set(cb)):
                        if ca.get(key) != cb.get(key):
                            out["kinds"][f"cell {key}"] += 1
        if bad:
            out["differing_tables"] += 1
    out["kinds"] = dict(out["kinds"])
    return out


def percent(diff, units):
    """The share of units that match. 100.00 only when nothing differs; 99.99 at most otherwise."""
    if units <= 0 or diff <= 0:
        return 100.0
    return min(99.99, math.floor(max(0.0, 1 - diff / units) * 10000) / 100)


def main():
    args = sys.argv[1:]
    out_json = None
    if "--json" in args:
        k = args.index("--json")
        out_json = args[k + 1]
        args = args[:k] + args[k + 2:]
    if len(args) != 2:
        sys.exit(__doc__)
    a, b = Package(args[0]), Package(args[1])
    pa, pb = paragraphs(a), paragraphs(b)
    chars_total = sum(len(p[0]) for p in pa)
    paras_total = len(pa)
    cmp = compare(pa, pb)
    tdiff = table_diff(tables(a), tables(b))
    sa, sb = sections(a), sections(b)
    sec_diff = sum(1 for x, y in zip(sa, sb) if x != y) + abs(len(sa) - len(sb))
    ia, ib = images(a), images(b)
    img_diff = sum(1 for x, y in zip(ia, ib) if x != y) + abs(len(ia) - len(ib))
    missing = sorted(n for n in a.names - b.names if not n.startswith(PKG_SKIP))
    fa, fb = fields(a), fields(b)
    field_diff = sum(max(i2 - i1, j2 - j1) for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, fa, fb, autojunk=False).get_opcodes() if op != "equal")
    ma, ha = links(a)
    mb, hb = links(b)
    mark_diff = sum((Counter(ma) - Counter(mb)).values()) + sum((Counter(mb) - Counter(ma)).values())
    link_diff = sum(max(i2 - i1, j2 - j1) for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, ha, hb, autojunk=False).get_opcodes() if op != "equal")
    pa_props, pb_props = properties(a), properties(b)
    prop_diff = sum(1 for k in set(pa_props) | set(pb_props) if pa_props.get(k) != pb_props.get(k))
    counts = {
        "text": cmp["text"]["removed"] + cmp["text"]["added"] + cmp["text"]["changed"],
        "character format": cmp["character format"]["characters"],
        "paragraph format": cmp["paragraph format"]["paragraphs"],
        "tables": tdiff["differing_tables"],
        "sections": sec_diff,
        "images": img_diff,
        "fields": field_diff,
        "bookmarks": mark_diff,
        "hyperlinks": link_diff,
        "properties": prop_diff,
        "parts": len(missing),
    }
    lines = [
        f"text       {cmp['text']['original']} paragraphs vs {cmp['text']['rebuilt']}: {cmp['text']['removed']} removed, {cmp['text']['added']} added, {cmp['text']['changed']} changed ({cmp['text']['changed_characters']} characters differ)",
        f"character format  {counts['character format']} characters differ" + (f" ({', '.join(f'{k} x{v}' for k, v in cmp['character format']['kinds'].items())})" if cmp["character format"]["kinds"] else ""),
        f"paragraph format  {counts['paragraph format']} paragraphs differ" + (f" ({', '.join(f'{k} {v}' for k, v in cmp['paragraph format']['kinds'].items())})" if cmp["paragraph format"]["kinds"] else ""),
        f"tables     {tdiff['tables'][0]} vs {tdiff['tables'][1]}: {tdiff['differing_tables']} tables, {tdiff['differing_rows']} rows, {tdiff['differing_cells']} cells differ" + (f" ({', '.join(f'{k} {v}' for k, v in tdiff['kinds'].items())})" if tdiff["kinds"] else ""),
        f"sections   {sec_diff} differ",
        f"images     {len(ia)} vs {len(ib)} pictures, {img_diff} differ",
        f"fields     {len(fa)} vs {len(fb)}: {field_diff} differ",
        f"bookmarks  {len(ma)} vs {len(mb)}: {mark_diff} differ",
        f"hyperlinks {len(ha)} vs {len(hb)}: {link_diff} differ",
        f"properties {prop_diff} differ" + (f" ({', '.join(sorted(k for k in set(pa_props) | set(pb_props) if pa_props.get(k) != pb_props.get(k)))})" if prop_diff else ""),
        f"parts      {len(missing)} missing from the rebuild" + (f": {', '.join(missing[:6])}" if missing else ""),
    ]
    ta_ = tables(a)
    units = {
        "text": max(cmp["text"]["original"], cmp["text"]["rebuilt"]),
        "character format": chars_total,
        "paragraph format": paras_total,
        "tables": len(ta_) + sum(len(t["rows"]) + sum(len(r["cells"]) for r in t["rows"]) for t in ta_),
        "sections": max(len(sa), len(sb)),
        "images": max(len(ia), len(ib)),
        "fields": max(len(fa), len(fb)),
        "bookmarks": max(len(ma), len(mb)),
        "hyperlinks": max(len(ha), len(hb)),
        "properties": len(set(pa_props) | set(pb_props)),
        "parts": len([n for n in a.names if not n.startswith(PKG_SKIP)]),
    }
    diffs = dict(counts)
    diffs["tables"] = tdiff["differing_tables"] + tdiff["differing_rows"] + tdiff["differing_cells"]
    pct = {c: percent(diffs[c], units[c]) for c in counts if units[c] > 0}
    overall = round(sum(pct.values()) / len(pct), 2) if pct else 100.0
    total = sum(counts.values())
    if total and overall >= 100.0:
        overall = 99.99
    verdict = "IDENTICAL" if total == 0 else f"NOT IDENTICAL ({total} differences)"
    lines.append("same       " + ", ".join(f"{c} {v:.2f}%" for c, v in pct.items()))
    lines.append(f"overall    {overall:.2f}% the same (the mean of {len(pct)} categories; 100.00% only when every count is 0)")
    lines.append(f"verdict    {verdict}")
    print("\n".join(lines))
    if out_json:
        json.dump({"counts": counts, "percent": pct, "overall": overall, "verdict": verdict, "text": cmp["text"], "tables": tdiff, "missing_parts": missing},
                  open(out_json, "w", encoding="utf-8"), indent=1, default=str)
    sys.exit(0 if total == 0 else 1)


if __name__ == "__main__":
    main()
