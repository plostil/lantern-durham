"""Make the Word copies of the documents here. Needs pandoc and python-docx:  python docs/present/build.py"""
import subprocess
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

HERE = Path(__file__).parent
INK, PLUM = RGBColor(0x24, 0x1A, 0x29), RGBColor(0x7B, 0x3F, 0x89)
NAMES = {"presenting": "Presenting Lantern Durham", "dpia-draft": "Draft data protection impact assessment", "equality-draft": "Draft equality impact assessment"}


def font(style, size, colour=INK, bold=None):
    f = style.font
    f.name, f.size, f.color.rgb = "Calibri", Pt(size), colour
    if bold is not None:
        f.bold = bold
    fonts = style.element.get_or_add_rPr().get_or_add_rFonts()
    for k in list(fonts.attrib):
        if "Theme" in k:
            del fonts.attrib[k]
    for k in ("ascii", "hAnsi", "cs", "eastAsia"):
        fonts.set(qn(f"w:{k}"), "Calibri")


def shade(cell, fill):
    s = OxmlElement("w:shd")
    for k, v in (("val", "clear"), ("color", "auto"), ("fill", fill)):
        s.set(qn(f"w:{k}"), v)
    cell._tc.get_or_add_tcPr().append(s)


def table(t, width):
    t.style, t.alignment, t.autofit = None, WD_TABLE_ALIGNMENT.LEFT, False
    pr = t._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        b = OxmlElement(f"w:{side}")
        for k, v in (("val", "single"), ("sz", "4"), ("space", "0"), ("color", "BDB4C1")):
            b.set(qn(f"w:{k}"), v)
        borders.append(b)
    pr.append(borders)
    # Columns share the page by how much they hold, with room for the longest word.
    text = [[c.text for c in r.cells] for r in t.rows]
    share = [max(max((len(w) for w in " ".join(col).split()), default=4) * 1.5, (sum(map(len, col)) / len(col)) ** 0.75, 7) for col in zip(*text)]
    wide = [int(width * s / sum(share)) for s in share]
    for g, w in zip(t._tbl.tblGrid.findall(qn("w:gridCol")), wide):
        g.set(qn("w:w"), str(int(w / 635)))
    for i, row in enumerate(t.rows):
        rp = row._tr.get_or_add_trPr()
        rp.append(OxmlElement("w:cantSplit"))
        if i == 0 and rp.find(qn("w:tblHeader")) is None:
            rp.append(OxmlElement("w:tblHeader"))
        for c, w in zip(row.cells, wide):
            c.width = w
            if i == 0:
                shade(c, "EFE6F1")
            for p in c.paragraphs:
                p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(3)
                for r in p.runs:
                    r.font.size = Pt(10)
                    r.font.bold = i == 0 or r.font.bold


for name, title in NAMES.items():
    out = HERE / f"{title}.docx"
    subprocess.run(["pandoc", HERE / f"{name}.md", "-f", "markdown-smart", "-o", out], check=True)
    d = Document(out)
    s = d.sections[0]
    s.page_width, s.page_height = Cm(21), Cm(29.7)
    s.left_margin = s.right_margin = Cm(2.2)
    s.top_margin = s.bottom_margin = Cm(2)
    st = {x.name.lower(): x for x in d.styles}  # pandoc and Word differ on capitals
    for n in ("Normal", "Body Text", "First Paragraph", "Compact"):
        font(st[n.lower()], 11)
    font(st["title"], 26, bold=True)
    font(st["subtitle"], 12, RGBColor(0x65, 0x5A, 0x69))
    for n, size, colour in (("Heading 1", 17, INK), ("Heading 2", 13, PLUM)):
        font(st[n.lower()], size, colour, True)
        st[n.lower()].paragraph_format.space_before, st[n.lower()].paragraph_format.space_after = Pt(18 if size > 13 else 12), Pt(4)
        st[n.lower()].paragraph_format.keep_with_next = True
    for n in ("Title", "Subtitle"):
        st[n.lower()].paragraph_format.alignment = 0
    for p in d.paragraphs:
        if p.style.name.lower().startswith("heading") or p.text.startswith(("Show:", "Do:")):
            p.paragraph_format.keep_with_next = True
        if p.style.name.lower() == "block text":
            p.paragraph_format.left_indent = Cm(0.8)
            pb = OxmlElement("w:pBdr")
            left = OxmlElement("w:left")
            for k, v in (("val", "single"), ("sz", "18"), ("space", "10"), ("color", "7B3F89")):
                left.set(qn(f"w:{k}"), v)
            pb.append(left)
            p._p.get_or_add_pPr().append(pb)
    font(st["block text"], 11.5)
    for t in d.tables:
        table(t, s.page_width - s.left_margin - s.right_margin)
    foot = s.footer.paragraphs[0]
    foot.text = "Lantern Durham. Independent project, not a Durham Constabulary service." + (" Draft, not approved." if "Draft" in title else "")
    foot.runs[0].font.size = Pt(9)
    d.core_properties.title, d.core_properties.author = title, "Lantern Durham"
    d.save(out)
    print(out.name)
