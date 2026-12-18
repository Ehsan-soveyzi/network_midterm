from html import escape
from pathlib import Path
import sys

from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph
from pypdf import PdfReader, PdfWriter
from pypdf.generic import ByteStringObject

STAGE = Path(__file__).with_name("wireshark_review")
NAME = "RUDP_Project_Report_Final_Wireshark"
ORIGINAL = Path(__file__).resolve().parents[2] / "document" / "RUDP_Project_Report_Final.pdf"


def markup(paragraph):
    parts = []
    for run in paragraph.runs:
        rtl = run._r.rPr.find(qn("w:rtl"))
        text = escape(run.text)
        parts.append(f'<bdi dir="ltr">{text}</bdi>' if rtl.get(qn("w:val")) == "0" else text)
    return "".join(parts)


def write_html():
    doc = Document(STAGE / f"{NAME}.docx")
    output = []
    started = False
    for item in doc.element.body:
        if item.tag == qn("w:p"):
            p = Paragraph(item, doc)
            if p.text.startswith("تحلیل دو سناریوی خطادار"):
                started = True
            if not started:
                continue
            color = str(p.runs[0].font.color.rgb)
            font_size = p.runs[0].font.size.pt
            tag = "h1" if font_size == 16 else "h2" if font_size == 12.5 else "p"
            is_code = p.runs[0].font.name == "Consolas"
            class_name = ' class="filter"' if is_code else ""
            weight = "font-weight:bold;" if p.runs[0].bold else ""
            output.append(f'<{tag}{class_name} style="color:#{color};font-size:{font_size}pt;{weight}">{markup(p)}</{tag}>')
        elif started and item.tag == qn("w:tbl"):
            table = Table(item, doc)
            output.append('<table><colgroup><col style="width:9%"><col style="width:15%"><col style="width:24%"><col></colgroup>')
            for index, row in enumerate(table.rows):
                tag = "td" if index else "th"
                output.append("<tr>" + "".join(f"<{tag}>{markup(cell.paragraphs[0])}</{tag}>" for cell in row.cells) + "</tr>")
            output.append("</table>")
    html = """<!doctype html>
<html lang="fa" dir="rtl">
<meta charset="utf-8">
<style>
@page { size: 595.32pt 841.92pt; margin: 0; }
* { box-sizing: border-box; }
body { margin: 0; font: 10pt/1.48 Tahoma, sans-serif; color: #26323a; }
header, footer { position: absolute; color: #5f6976; font-size: 8pt; }
header { top: 18.4pt; right: 51pt; }
footer { bottom: 18.4pt; width: 100%; text-align: center; }
main { margin: 48pt 51pt 45pt; }
h1 { margin: 0 0 9pt; }
h2 { margin: 9pt 0 3pt; }
p { margin: 0 0 6pt; }
.filter { text-align: center; font-family: Consolas, monospace; }
table { border-collapse: collapse; width: 100%; margin: 0 0 6pt; break-inside: avoid; font-size: 8.5pt; }
th, td { padding: 3pt 5pt; border: 0.5pt solid #536777; text-align: center; }
th { background: #1f4e79; color: white; }
td:last-child { text-align: right; }
tr:nth-child(even) td { background: #f4f7fa; }
</style>
<header>گزارش پروژه میان‌ترم شبکه &nbsp; | &nbsp; <bdi dir="ltr">Reliable UDP</bdi></header>
<footer>صفحه <bdi dir="ltr">16</bdi></footer>
<main>""" + "\n".join(output) + "</main></html>"
    (STAGE / "case_page.html").write_text(html, encoding="utf-8")


def assemble_pdf():
    writer = PdfWriter(clone_from=ORIGINAL)
    toc = writer.pages[1]
    stream = toc.get_contents()
    font_map = toc["/Resources"]["/Font"]["/C2_0"]["/ToUnicode"].get_data()
    assert b"<030B> <06F5>" in font_map and b"<030C> <06F6>" in font_map
    matches = [
        i + 1 for i, (args, op) in enumerate(stream.operations)
        if op == b"Tm" and tuple(map(float, args[-2:])) == (61.8, 632.16)
    ]
    assert len(matches) == 1
    target = matches[0]
    args, operator = stream.operations[target]
    assert operator == b"Tj" and args[0].original_bytes == bytes.fromhex("02FA030B")
    stream.operations[target] = ([ByteStringObject(bytes.fromhex("02FA030C"))], operator)
    toc.replace_contents(stream)
    appendix = PdfReader(STAGE / "case_page.pdf")
    assert len(appendix.pages) == 1, "The added material must fit on page 16."
    writer.add_page(appendix.pages[0])
    output = STAGE / f"{NAME}.pdf"
    writer.write(output)
    result = PdfReader(output)
    assert len(result.pages) == 16
    assert "F0A9" in result.pages[-1].extract_text()
    print(output)


if __name__ == "__main__":
    {"html": write_html, "pdf": assemble_pdf}[sys.argv[1]]()
