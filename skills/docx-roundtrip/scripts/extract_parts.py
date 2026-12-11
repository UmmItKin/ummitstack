#!/usr/bin/env python3
"""Usage: extract_parts.py original.docx out-dir
"""
import json, re, sys, zipfile, pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import layout as lay


def P(out, name):
    """The path of a logical file of the run folder (see layout.py)."""
    return pathlib.Path(lay.at(str(out), name))
import inventory

DF_TAGS = ("rFonts", "color", "sz", "szCs", "highlight", "shd", "caps", "smallCaps", "spacing", "kern", "position")
DP_TAGS = ("jc", "ind", "spacing", "keepNext", "keepLines", "pageBreakBefore", "pBdr", "shd", "tabs", "contextualSpacing", "textDirection")
CELL_TAGS = ("tcW", "tcBorders", "shd", "noWrap", "tcMar", "textDirection", "tcFitText", "vAlign", "hideMark")
TOKEN = re.compile(r"<(/?)w:(tbl|sdt|p)(?=[\s>/])[^>]*?(/?)>")
KEEP = re.compile(r"<w:t(?: [^>]*)?>[^<]*\S|<w:drawing|<w:pict|<w:br\b|<w:sectPr|<w:fldChar|<w:fldSimple|<w:object|<w:instrText")


def tag_re(tags):
    return r"<w:(?P<t>%s)\b(?:[^>]*?/>|[^>]*?>.*?</w:(?P=t)>)" % "|".join(tags)


def declare(block, doc):
    root = re.search(r"<w:document\b[^>]*>", doc).group()
    known = dict(re.findall(r'xmlns:(\w+)="([^"]+)"', root))
    used = set(re.findall(r"</?(\w+):", block)) | set(re.findall(r"\s(\w+):\w+=", block))
    extra = "".join(f' xmlns:{p}="{known[p]}"' for p in sorted(used) if p in known)
    return re.sub(r"^<w:(sdt|p)\b", lambda m: m.group() + extra, block, count=1)


def toc_block(s):
    k = s.find('w:docPartGallery w:val="Table of Contents"')
    if k < 0:
        return None
    start = s.rfind("<w:sdt>", 0, k)
    if start < 0:
        start = s.rfind("<w:sdt ", 0, k)
    depth = 0
    for m in re.finditer(r"<w:sdt[ >]|</w:sdt>", s[start:]):
        depth += -1 if m.group().startswith("</") else 1
        if depth == 0:
            return declare(s[start:start + m.end()], s)
    return None


def style_maps(styles):
    names, default_p, default_c = {}, "Normal", None
    for m in re.finditer(r'<w:style [^>]*w:styleId="([^"]+)"[^>]*>.*?</w:style>', styles, re.S):
        n = re.search(r'<w:name w:val="([^"]*)"', m.group())
        names[m.group(1)] = n.group(1) if n else m.group(1)
        head = m.group().split(">", 1)[0]
        if 'w:type="paragraph"' in head and 'w:default="1"' in head:
            default_p = m.group(1)
    if "DefaultParagraphFont" in names:
        default_c = "DefaultParagraphFont"
    return names, default_p, default_c


def direct_run_styles(doc, default_c):
    registry = {}

    def run(m):
        r = m.group(0)
        pr = re.search(r"<w:rPr>(.*?)</w:rPr>", r, re.S)
        if "<w:t" not in r or not pr:
            return r
        inner = pr.group(1)
        props = [x.group(0) for x in re.finditer(tag_re(DF_TAGS), inner)]
        if not props:
            return r
        rs = re.search(r'<w:rStyle w:val="([^"]*)"\s*/>', inner)
        sid = registry.setdefault((rs.group(1) if rs else default_c, tuple(props)), f"DF{len(registry) + 1}")
        rest = re.sub(r'<w:rStyle w:val="[^"]*"\s*/>', "", re.sub(tag_re(DF_TAGS), "", inner))
        return r.replace(pr.group(0), f'<w:rPr><w:rStyle w:val="{sid}"/>{rest}</w:rPr>', 1)

    doc = re.sub(r"<w:r(?= |>)[^>]*>.*?</w:r>", run, doc, flags=re.S)
    defs = []
    for (base, props), sid in registry.items():
        based = f'<w:basedOn w:val="{base}"/>' if base else ""
        defs.append(f'<w:style w:type="character" w:customStyle="1" w:styleId="{sid}"><w:name w:val="{sid}"/>{based}<w:rPr>{"".join(props)}</w:rPr></w:style>')
    return doc, defs


def top_level_paragraphs(s):
    spans, depth, start = [], 0, None
    for m in TOKEN.finditer(s, s.find("<w:body")):
        closing, name, selfclose = m.group(1) == "/", m.group(2), m.group(3) == "/"
        if name in ("tbl", "sdt"):
            depth += -1 if closing else (0 if selfclose else 1)
        elif not depth:
            if selfclose and not closing:
                spans.append((m.start(), m.end()))
            elif not closing:
                start = m.start()
            else:
                spans.append((start, m.end()))
    return spans


def cell_paragraphs(s):
    """Paragraphs inside table cells that are followed by another paragraph in the same cell. Pandoc drops the empty ones; the last one is written back by Pandoc itself."""
    spans = []
    for tc in re.finditer(r"<w:tc>(?:(?!<w:tbl>|</w:tc>).)*</w:tc>", s, re.S):
        ps = [(tc.start() + m.start(), tc.start() + m.end()) for m in re.finditer(r"<w:p(?: [^>]*)?/>|<w:p(?: [^>]*)?>.*?</w:p>", tc.group(), re.S)]
        spans.extend(ps[:-1])
    return spans


def empty_paragraphs(doc):
    kept = []
    for a, b in sorted(top_level_paragraphs(doc) + cell_paragraphs(doc), reverse=True):
        p = doc[a:b]
        if not KEEP.search(p):
            kept.append((a, b, declare(re.sub(r"\s+", " ", p), doc)))
    kept.reverse()
    for n, (a, b, _) in reversed(list(enumerate(kept, 1))):
        doc = doc[:a] + f"<w:p><w:r><w:t>EMPTYPARAMARK{n}END</w:t></w:r></w:p>" + doc[b:]
    return doc, [x[2] for x in kept]


def direct_paragraph_styles(doc, names, default_p, styles):
    registry = {}
    for a, b in reversed(top_level_paragraphs(doc)):
        p = doc[a:b]
        pr = re.search(r"<w:pPr>(.*?)</w:pPr>", p, re.S)
        if not pr or "<w:numPr>" in pr.group(1) or "<w:sectPr" in pr.group(1):
            continue
        mark = re.search(r"<w:rPr>.*?</w:rPr>", pr.group(1), re.S)
        inner = pr.group(1).replace(mark.group(0), "") if mark else pr.group(1)
        st = re.search(r'<w:pStyle w:val="([^"]*)"', inner)
        sid = st.group(1) if st else default_p
        label = names.get(sid, sid).lower()
        if label.startswith(("heading", "title", "subtitle", "toc")):
            continue
        props = [x.group(0) for x in re.finditer(tag_re(DP_TAGS), inner)]
        if not props and label != "caption":
            continue
        base = f"@caption:{sid}" if label == "caption" else sid
        new = registry.setdefault((base, tuple(props)), f"DP{len(registry) + 1}")
        rest = re.sub(r'<w:pStyle w:val="[^"]*"\s*/>', "", re.sub(tag_re(DP_TAGS), "", inner))
        newp = p.replace(pr.group(0), f'<w:pPr><w:pStyle w:val="{new}"/>{rest}{mark.group(0) if mark else ""}</w:pPr>', 1)
        doc = doc[:a] + newp + doc[b:]
    defs = []
    for (base, props), sid in registry.items():
        ppr, rpr, parent = "", "", base
        if base.startswith("@caption:"):
            parent = default_p
            src = re.search(r'<w:style [^>]*w:styleId="%s".*?</w:style>' % re.escape(base.split(":", 1)[1]), styles, re.S).group()
            ppr = (re.search(r"<w:pPr>(.*?)</w:pPr>", src, re.S) or [None, ""])[1]
            rpr = (re.search(r"<w:rPr>(.*?)</w:rPr>", src, re.S) or [None, ""])[1]
            for tag in re.findall(r"<w:(\w+)\b", "".join(props)):
                ppr = re.sub(tag_re((tag,)), "", ppr)
        defs.append(f'<w:style w:type="paragraph" w:customStyle="1" w:styleId="{sid}"><w:name w:val="{sid}"/><w:basedOn w:val="{parent}"/><w:qFormat/>'
                    f'<w:pPr>{ppr}{"".join(props)}</w:pPr>{f"<w:rPr>{rpr}</w:rPr>" if rpr else ""}</w:style>')
    return doc, defs


SHAPE_RE = r"<mc:AlternateContent\b[^>]*>(?:(?!<mc:AlternateContent\b).)*?</mc:AlternateContent>"
TXBX_RE = r"(<w:txbxContent\b[^>]*>)(.*?)(</w:txbxContent>)"


def lift_shapes(doc):
    """Swap each floating shape (mc:AlternateContent) for a SHPMKnSHPMK marker. A text box's paragraphs (from mc:Choice) move to just
    after the paragraph that anchors the shape, between TXBXBEGINnEND and TXBXENDnEND marker paragraphs, so they are edited in the .md;
    every txbxContent copy in the saved shape (Choice and Fallback) becomes <!--TXBX--> and postprocess.py fills it back.
    ponytail: a shape nested in another shape's text box stays unhandled (coverage.py flags it); none seen so far."""
    shapes, lifted = [], {}

    def mark(m):
        x, n = m.group(), len(shapes) + 1
        boxes = re.findall(TXBX_RE, x, re.S)
        if boxes:
            lifted[n] = boxes[0][1]
            x = re.sub(TXBX_RE, r"\1<!--TXBX-->\3", x, flags=re.S)
        shapes.append(x)
        return f"<w:t>SHPMK{n}SHPMK</w:t>"

    doc = re.sub(SHAPE_RE, mark, doc, flags=re.S)
    for n in sorted(lifted, reverse=True):
        at = doc.find("</w:p>", doc.find(f"SHPMK{n}SHPMK")) + len("</w:p>")
        doc = doc[:at] + f"<w:p><w:r><w:t>TXBXBEGIN{n}END</w:t></w:r></w:p>{lifted[n]}<w:p><w:r><w:t>TXBXEND{n}END</w:t></w:r></w:p>" + doc[at:]
    return doc, shapes


def keep_shapes(doc, out):
    """Floating shapes leave as raw XML in template/shapes/N.xml and postprocess.py puts them back; text-box text stays editable in the .md."""
    doc, shapes = lift_shapes(doc)
    if shapes:
        P(out, "shapes").mkdir(parents=True, exist_ok=True)
        for n, x in enumerate(shapes, 1):
            (P(out, "shapes") / f"{n}.xml").write_text(x, encoding="utf-8")
    return doc


RUN = re.compile(r"<w:r(?: [^>]*)?>.*?</w:r>", re.S)
FORMATTED = re.compile(r"<w:rPr>(?:(?!</w:rPr>).)*<w:(?:b|i|u|strike|caps|smallCaps|color|sz|rFonts|shd|highlight|spacing|vertAlign|rStyle)\b", re.S)


def run_props(r):
    m = re.search(r"<w:rPr>.*?</w:rPr>", r, re.S)
    return m.group() if m else ""


def edge_spaces(doc):
    """Pandoc drops a single space at the end of a paragraph or before a line break, and moves one at the edge of a styled run out of its span, where it loses
    the formatting. Mark such a space as SPMK1SPMK, which reverse.lua writes back as a raw run with the formatting of its span."""
    def para(p):
        text = p.group()
        runs = list(RUN.finditer(text))
        out, last = [], 0
        for k, r in enumerate(runs):
            body = r.group()
            m = re.search(r"(<w:t(?: [^>]*)?>)([^<]*)(</w:t>)", body)
            if not m or len(re.findall(r"<w:t[ >]", body)) != 1:
                continue
            t, props, formatted = m.group(2), run_props(body), bool(FORMATTED.search(body))
            nxt = runs[k + 1].group() if k + 1 < len(runs) else None
            prv = runs[k - 1].group() if k else None
            starts_with_break = lambda x: x is not None and re.match(r"<w:r(?: [^>]*)?>(?:<w:rPr>.*?</w:rPr>)?\s*<w:br\b", x, re.S) is not None
            ends_with_break = lambda x: x is not None and re.search(r"<w:br\b[^>]*/>\s*</w:r>$", x) is not None
            new = t
            br_after = re.search(r"</w:t>\s*<w:br\b", body) is not None
            br_before = re.search(r"<w:br\b[^>]*/>\s*<w:t[ >]", body) is not None
            if re.search(r"\S $", t) and (br_after or nxt is None or starts_with_break(nxt) or (formatted and run_props(nxt) != props)):
                new = new[:-1] + "SPMK1SPMK"
            if re.match(r"^ \S", t) and (br_before or prv is None or ends_with_break(prv) or (formatted and run_props(prv) != props)):
                new = "SPMK1SPMK" + new[1:]
            if new != t:
                out.append(text[last:r.start()] + body.replace(m.group(0), m.group(1) + new + m.group(3), 1))
                last = r.end()
        return "".join(out) + text[last:]

    return re.sub(r"<w:p(?: [^>]*)?>.*?</w:p>", para, doc, flags=re.S)


RUN_X = r"<w:r(?: [^>]*)?>(?:(?!</w:r>).)*</w:r>"
COMPLEX_FIELD = re.compile(r'<w:r(?: [^>]*)?>(?:(?!</w:r>).)*?w:fldCharType="begin"(?:(?!</w:r>).)*</w:r>(?:(?!w:fldCharType="begin").)*?w:fldCharType="end"(?:(?!</w:r>).)*</w:r>', re.S)


def raw_inlines(doc):
    """Bookmarks and SEQ caption fields (the number is a live field in Word) cannot be written in Markdown. Cut each out as raw XML, leave a marker, and keep the XML in raw-inlines.json."""
    items = []

    def keep(xml):
        items.append(xml)
        return f"<w:r><w:t>RAWMK{len(items)}RAWMK</w:t></w:r>"

    def para(p):
        s = p.group()
        s = COMPLEX_FIELD.sub(lambda m: keep(m.group()) if re.search(r"<w:instrText[^>]*>\s*SEQ\b", m.group()) else m.group(), s)
        s = re.sub(r'<w:fldSimple\b[^>]*w:instr="[^"]*\bSEQ\b[^"]*"[^>]*>.*?</w:fldSimple>', lambda m: keep(m.group()), s, flags=re.S)
        return re.sub(r"<w:bookmark(?:Start|End)\b[^>]*/>", lambda m: keep(m.group()), s)

    return re.sub(r"<w:p(?: [^>]*)?>.*?</w:p>", para, doc, flags=re.S), items


def break_props(doc):
    """The run properties of every line break, in document order, one line each (empty when the run has none), so build.lua can give each break back its own formatting."""
    props = []
    for m in re.finditer(r"<w:r(?: [^>]*)?>((?:(?!</w:r>).)*)</w:r>", doc, re.S):
        pr = re.search(r"<w:rPr>(.*?)</w:rPr>", m.group(1), re.S)
        props += [re.sub(r"\s+", " ", pr.group(1)) if pr else ""] * len(re.findall(r"<w:br\b[^>]*/>", m.group(1)))
    return props


def reading_copy(src, out):
    z = zipfile.ZipFile(src)
    doc = z.read("word/document.xml").decode("utf-8")
    styles = z.read("word/styles.xml").decode("utf-8")
    names, default_p, default_c = style_maps(styles)
    toc = toc_block(doc)
    # the original with text boxes lifted the same way, so postprocess.py can match their paragraphs by text
    P(out, "original-flat.xml").write_text(lift_shapes(doc)[0], encoding="utf-8")
    doc = re.sub(r'<w:br\b[^>]*w:type="page"[^>]*/>', "<w:t>PGBRMK1PGBRMK</w:t>", doc)
    # no spaces around the marker: they would come back as real spaces beside the tab
    doc = re.sub(r"<w:tab\s*/>", "<w:t>TABMK1TABMK</w:t>", doc)
    doc = keep_shapes(doc, out)
    doc, raw = raw_inlines(doc)
    P(out, "raw-inlines.json").write_text(json.dumps(raw), encoding="utf-8")
    P(out, "breaks.txt").write_text("".join(p + "\n" for p in break_props(doc)), encoding="utf-8")
    # Markdown folds a run of spaces into one, and Pandoc moves a space-only run out of its span; carry the count as SPMKnSPMK and reverse.lua writes it back as a raw run
    doc = re.sub(r"(<w:t(?: [^>]*)?>)([^<]*)(</w:t>)", lambda m: m.group(1) + re.sub(r" {2,}|^ +$", lambda s: f"SPMK{len(s.group())}SPMK", m.group(2)) + m.group(3), doc)
    doc = edge_spaces(doc)
    doc = re.sub(r'<w:fldSimple\b[^>]*w:instr="[^"]*SEQ[^"]*"[^>]*>(.*?)</w:fldSimple>', r"\1", doc, flags=re.S)
    doc, run_defs = direct_run_styles(doc, default_c)
    doc, empties = empty_paragraphs(doc)
    doc, para_defs = direct_paragraph_styles(doc, names, default_p, styles)
    extra = "".join(run_defs + para_defs)
    with zipfile.ZipFile(out / "data" / "source.docx", "w", zipfile.ZIP_DEFLATED) as zout:
        for item in z.infolist():
            data = z.read(item.filename)
            if item.filename == "word/document.xml":
                data = doc.encode("utf-8")
            elif item.filename == "word/styles.xml":
                data = styles.replace("</w:styles>", extra + "</w:styles>").encode("utf-8")
            zout.writestr(item, data)
    P(out, "extra-styles.xml").write_text(extra, encoding="utf-8")
    P(out, "empty-paragraphs.txt").write_text("".join(e + "\n" for e in empties), encoding="utf-8")
    return toc, len(run_defs), len(para_defs), len(empties)


def table_styles(doc):
    out = []
    for m in re.finditer(r"<w:tbl>.*?</w:tbl>", doc, re.S):
        s = re.search(r'<w:tblStyle w:val="([^"]*)"', m.group(0))
        out.append(s.group(1) if s else "")
    return out


def table_props(doc):
    out = []
    for t in re.finditer(r"<w:tbl>.*?</w:tbl>", doc, re.S):
        pr = re.search(r"<w:tblPr>(.*?)</w:tblPr>", t.group(0), re.S)
        extra = pr.group(1) if pr else ""
        rows = []
        for r in re.finditer(r"<w:tr\b.*?</w:tr>", t.group(0), re.S):
            trpr = re.search(r"<w:trPr>(.*?)</w:trPr>", r.group(0), re.S)
            cells = []
            for c in re.finditer(r"<w:tc>.*?</w:tc>", r.group(0), re.S):
                tcpr = re.search(r"<w:tcPr>(.*?)</w:tcPr>", c.group(0), re.S)
                cells.append("".join(m.group(0) for m in re.finditer(tag_re(CELL_TAGS), tcpr.group(1))) if tcpr else "")
            rows.append({"trPr": trpr.group(1) if trpr else "", "cells": cells})
        out.append({"extra": extra, "rows": rows})
    return out


def cell_alignment(doc):
    lines = []
    for t in re.finditer(r"<w:tbl>.*?</w:tbl>", doc, re.S):
        for row in re.finditer(r"<w:tr\b.*?</w:tr>", t.group(0), re.S):
            vals = []
            for cell in re.finditer(r"<w:tc>.*?</w:tc>", row.group(0), re.S):
                j = re.search(r'<w:jc w:val="([^"]*)"', cell.group(0))
                vals.append(j.group(1) if j else "-")
            empty = not re.search(r"<w:t(?: [^>]*)?>[^<]*\S|<w:drawing", row.group(0))
            lines.append(("E " if empty else "R ") + " ".join(vals))
        lines.append("---")
    return lines


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    src, out = sys.argv[1], pathlib.Path(sys.argv[2])
    lay.make_dirs(str(out))
    tables = inventory.summarise(src)["tables"]
    P(out, "table-widths.txt").write_text("".join(" ".join(map(str, t)) + "\n" for t in tables), encoding="utf-8")
    P(out, "table-styles.txt").write_text("".join(s + "\n" for s in table_styles(zipfile.ZipFile(src).read("word/document.xml").decode("utf-8"))), encoding="utf-8")
    P(out, "table-props.json").write_text(json.dumps(table_props(zipfile.ZipFile(src).read("word/document.xml").decode("utf-8")), ensure_ascii=False), encoding="utf-8")
    P(out, "table-cells.txt").write_text("".join(l + "\n" for l in cell_alignment(zipfile.ZipFile(src).read("word/document.xml").decode("utf-8"))), encoding="utf-8")
    toc, runs, paras, empties = reading_copy(src, out)
    if toc:
        P(out, "toc.xml").write_text(toc, encoding="utf-8")
    print(f"tables: {len(tables)}, table of contents: {'yes' if toc else 'no'}, run styles: {runs}, paragraph styles: {paras}, empty paragraphs kept: {empties}")


if __name__ == "__main__":
    main()
