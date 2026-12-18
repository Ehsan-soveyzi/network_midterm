from __future__ import annotations

import re
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "document" / "RUDP_doc_completed.docx"
TARGET = ROOT / "document" / "RUDP_Project_Report_Final.docx"

with zipfile.ZipFile(SOURCE, "r") as source_zip:
    xml = source_zip.read("word/document.xml").decode("utf-8")

    page_paragraph = re.compile(
        r'<w:p(?=[ >])[^>]*>(?:(?!</w:p>).)*?<w:br w:type="page"/>'
        r'(?:(?!</w:p>).)*?</w:p>',
        flags=re.DOTALL,
    )
    page_spacer = (
        '<w:p><w:pPr><w:pageBreakBefore/>'
        '<w:spacing w:before="0" w:after="0" w:line="20" w:lineRule="exact"/>'
        '<w:rPr><w:sz w:val="2"/><w:szCs w:val="2"/></w:rPr>'
        '</w:pPr><w:r><w:rPr><w:sz w:val="2"/><w:szCs w:val="2"/></w:rPr>'
        '<w:t xml:space="preserve"> </w:t></w:r></w:p>'
    )
    xml, page_breaks = page_paragraph.subn(page_spacer, xml)

    xml = xml.replace("<w:lastRenderedPageBreak/>", "")
    xml = xml.replace(
        '<w:spacing w:after="180" w:line="360" w:lineRule="auto"/>',
        '<w:spacing w:before="180" w:after="180" w:line="360" w:lineRule="auto"/>',
    )

    page_headings_shifted = 0

    rpr_pattern = re.compile(r"<w:rPr>(.*?)</w:rPr>", flags=re.DOTALL)
    darkened = [0]

    def add_dark_color(match):
        properties = match.group(1)
        if "<w:color " in properties:
            return match.group(0)
        darkened[0] += 1
        return f'<w:rPr>{properties}<w:color w:val="26323A"/></w:rPr>'

    xml = rpr_pattern.sub(add_dark_color, xml)
    updated_xml = xml.encode("utf-8")

    with zipfile.ZipFile(TARGET, "w", zipfile.ZIP_DEFLATED) as target_zip:
        for item in source_zip.infolist():
            data = updated_xml if item.filename == "word/document.xml" else source_zip.read(item.filename)
            target_zip.writestr(item, data)

print(f"TARGET={TARGET}")
print(f"PAGE_BREAKS_FOUND={page_breaks}")
print(f"PAGE_SPACERS_ADDED={page_breaks}")
print(f"RUN_PROPERTIES_DARKENED={darkened[0]}")
print(f"PAGE_HEADINGS_SHIFTED={page_headings_shifted}")
