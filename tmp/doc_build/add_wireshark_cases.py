from copy import deepcopy
from decimal import Decimal
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from lxml import etree

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from checksum import internet_checksum
from protocol import HEADER, decode_message_start, decode_response_packet


def read_capture(case, client_port):
    capture = ROOT / "wireshark_results" / f"scenario_{case}.pcapng"
    result = subprocess.run(
        [r"C:\Program Files\Wireshark\tshark.exe", "-n", "-r", str(capture),
         "-Y", f"udp.port == 5000 && udp.port == {client_port}", "-T", "fields",
         "-e", "frame.number", "-e", "frame.time_relative", "-e", "udp.payload"],
        check=True, capture_output=True, text=True,
    )
    return {
        int(frame): (Decimal(time), bytes.fromhex(payload.replace(":", "")))
        for frame, time, payload in (line.split("\t") for line in result.stdout.splitlines())
    }


def packet(capture, frame):
    return capture[frame][1]


def elapsed(capture, first, frame):
    return f"{(capture[frame][0] - capture[first][0]) * 1000:.3f}"


def checksum_values(data):
    kind, seq, ack, size, stored = HEADER.unpack_from(data)
    calculated = internet_checksum(HEADER.pack(kind, seq, ack, size, 0) + data[HEADER.size:])
    return stored, calculated


def validate_captures(drop, corrupt):
    assert len(drop) == 23 and len(corrupt) == 24
    assert decode_message_start(packet(drop, 41)[HEADER.size:]) == (400, None, 64)
    assert decode_message_start(packet(corrupt, 183)[HEADER.size:]) == (400, None, 64)
    assert packet(drop, 47) == packet(drop, 48) == packet(corrupt, 191)
    assert HEADER.unpack_from(packet(drop, 47))[:4] == (1, 5, 0, 64)
    assert HEADER.unpack_from(packet(drop, 49))[:3] == (2, 5, 5)
    assert list(range(47, 50)) == [frame for frame in drop if 47 <= frame <= 49]
    assert packet(corrupt, 189)[:-1] == packet(corrupt, 191)[:-1]
    assert (packet(corrupt, 189)[-1], packet(corrupt, 191)[-1]) == (0x79, 0x78)
    assert checksum_values(packet(corrupt, 189)) == (0xF0AA, 0xF0A9)
    assert checksum_values(packet(corrupt, 191)) == (0xF0AA, 0xF0AA)
    assert packet(corrupt, 188) == packet(corrupt, 190)
    assert HEADER.unpack_from(packet(corrupt, 190))[:3] == (2, 4, 4)
    assert packet(drop, 49) == packet(corrupt, 192)
    for data, frame in ((drop, 58), (corrupt, 201)):
        assert decode_response_packet(packet(data, frame)) == (1, 9, 1, 400)
        assert HEADER.unpack_from(packet(data, frame + 1))[:3] == (2, 1, 1)


def set_direction(element, name, rtl):
    prop = element.find(qn(f"w:{name}"))
    if prop is None:
        prop = OxmlElement(f"w:{name}")
        following = (("w:tabs", "w:spacing", "w:ind", "w:jc", "w:rPr")
                     if name == "bidi" else ("w:cs", "w:lang"))
        element.insert_element_before(prop, *following)
    prop.set(qn("w:val"), "1" if rtl else "0")


def put_text(paragraph, text, run_properties):
    for index, span in enumerate(re.split(r"`([^`]+)`", text)):
        if not span:
            continue
        run = paragraph.add_run(span)
        run._r.append(deepcopy(run_properties))
        set_direction(run._r.rPr, "rtl", index % 2 == 0)


def add_paragraph(doc, template, text, *, new_page=False, ltr=False, keep=False):
    paragraph = doc.add_paragraph()
    paragraph._p.append(deepcopy(template._p.pPr))
    set_direction(paragraph._p.pPr, "bidi", not ltr)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER if ltr else WD_ALIGN_PARAGRAPH.RIGHT
    if new_page:
        paragraph.paragraph_format.page_break_before = True
    if keep:
        paragraph.paragraph_format.keep_with_next = True
    if ltr:
        paragraph.paragraph_format.space_before = Pt(0)
        paragraph.paragraph_format.space_after = Pt(6)
        text = f"`{text}`"
    put_text(paragraph, text, template.runs[0]._r.rPr)
    return paragraph


def add_frame_table(doc, template, entries):
    values = [("فریم", "زمان (ms)", "نوع و شماره", "مشاهده"), *entries]
    table = doc.add_table(rows=len(values), cols=4)
    table.autofit = False
    properties = deepcopy(template._tbl.tblPr)
    table._tbl.replace(table._tbl.tblPr, properties)
    table.autofit = False
    widths = list(map(Cm, (1.45, 2.45, 4.0, 8.7)))
    width = properties.find(qn("w:tblW"))
    width.set(qn("w:w"), str(sum(val.twips for val in widths)))
    width.set(qn("w:type"), "dxa")
    for column, width in zip(table.columns, widths):
        column.width = width
    for i, contents in enumerate(values):
        row = table.rows[i]
        row_properties = deepcopy(template.rows[i]._tr.trPr)
        if row_properties is not None:
            height = row_properties.find(qn("w:trHeight"))
            if height is not None:
                row_properties.remove(height)
            row._tr.insert(0, row_properties)
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        for j, text in enumerate(contents):
            cell = row.cells[j]
            sample = template.rows[i].cells[0 if j < 3 else 3]
            cell._tc.replace(cell._tc.tcPr, deepcopy(sample._tc.tcPr))
            cell.width = widths[j]
            paragraph = cell.paragraphs[0]
            sample_paragraph = sample.paragraphs[0]
            paragraph._p.append(deepcopy(sample_paragraph._p.pPr))
            set_direction(paragraph._p.pPr, "bidi", i == 0 or j == 3)
            paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT if j == 3 and i else WD_ALIGN_PARAGRAPH.CENTER
            paragraph.paragraph_format.space_after = Pt(2)
            paragraph.paragraph_format.space_before = Pt(2)
            if i == 0:
                paragraph.paragraph_format.keep_with_next = True
            put_text(paragraph, text, sample_paragraph.runs[0]._r.rPr)


def build():
    drop = read_capture(4, 55535)
    corrupt = read_capture(8, 49211)
    validate_captures(drop, corrupt)

    original = ROOT / "document" / "RUDP_Project_Report_Final.docx"
    doc = Document(original)
    toc = doc.tables[0].cell(8, 2).paragraphs[0].runs[0]
    assert toc.text == "۱۳ تا ۱۵"
    toc.text = "۱۳ تا ۱۶"
    heading, subhead, body, code, emphasis = (doc.paragraphs[i] for i in (104, 108, 105, 106, 110))
    table = doc.tables[6]

    add_paragraph(doc, heading, "تحلیل دو سناریوی خطادار در `Wireshark`", new_page=True)
    add_paragraph(
        doc, body,
        "در هر دو ضبط، یک متن ۴۰۰ بایتی با حداکثر ۶۴ بایت داده در هر بسته ارسال شد. "
        "چون آغاز اتصال و مشخصات پیام به‌ترتیب شماره‌های توالی ۱ و ۲ را دارند، "
        "سومین بستهٔ داده با `seq=5` مشخص می‌شود. زمان‌های هر جدول نسبت به اولین ارسال همان بسته‌اند.",
    )
    add_paragraph(doc, subhead, "سناریوی ۴. حذف تأیید سومین بستهٔ داده")
    add_paragraph(doc, body, "فیلتر جریان ثبت‌شده در فایل `scenario_4.pcapng`", keep=True)
    add_paragraph(doc, code, "udp.port == 5000 && udp.port == 55535", ltr=True, keep=True)
    add_frame_table(doc, table, [
        (f"`{frame}`", f"`{elapsed(drop, 47, frame)}`", wire, description)
        for frame, wire, description in (
            (47, "`DATA seq=5`", "ارسال اول. تأیید این ارسال در ضبط دیده نمی‌شود."),
            (48, "`DATA seq=5`", "ارسال مجدد همان بسته پس از پایان مهلت انتظار."),
            (49, "`ACK ack=5`", "تأیید بسته پس از ارسال مجدد."),
            (58, "`RESPONSE ack=9`", "سرور دریافت ۴۰۰ بایت را اعلام می‌کند."),
        )
    ])
    add_paragraph(
        doc, body,
        "محتوای فریم‌های ۴۷ و ۴۸ کاملاً یکسان است. طبق رفتار گیرنده در `server.py`، "
        "نسخهٔ دوم به‌عنوان بستهٔ تکراری شناخته می‌شود و گیرنده، بدون افزودن دوبارهٔ داده "
        "به پیام، `ACK=5` را می‌فرستد.",
    )

    add_paragraph(doc, subhead, "سناریوی ۸. خرابی سومین بستهٔ داده")
    add_paragraph(doc, body, "فیلتر جریان ثبت‌شده در فایل `scenario_8.pcapng`", keep=True)
    add_paragraph(doc, code, "udp.port == 5000 && udp.port == 49211", ltr=True, keep=True)
    add_frame_table(doc, table, [
        (f"`{frame}`", f"`{elapsed(corrupt, 189, frame)}`", wire, description)
        for frame, wire, description in (
            (189, "`DATA seq=5`", "بسته با دادهٔ خراب به گیرنده می‌رسد."),
            (190, "`ACK ack=4`", "گیرنده تأیید آخرین بستهٔ پذیرفته‌شده را تکرار می‌کند."),
            (191, "`DATA seq=5`", "فرستنده پس از پایان مهلت انتظار نسخهٔ سالم را می‌فرستد."),
            (192, "`ACK ack=5`", "گیرنده نسخهٔ سالم را تأیید می‌کند."),
            (201, "`RESPONSE ack=9`", "سرور دریافت ۴۰۰ بایت را اعلام می‌کند."),
        )
    ])
    add_paragraph(
        doc, body,
        "آخرین بایت داده در فریم ۱۸۹ از `0x78` به `0x79` تغییر کرده است. "
        "مقدار ثبت‌شدهٔ `Checksum` در سربرگ `RUDP` برابر `0xF0AA` است، "
        "اما مقدار محاسبه‌شده از فریم خراب `0xF0A9` است. گیرنده بسته را رد می‌کند "
        "و `ACK=4` مهلت انتظار فرستنده برای `ACK=5` را پایان نمی‌دهد.",
    )
    add_paragraph(
        doc, emphasis,
        "در هر دو ضبط، انتقال پس از یک ارسال مجدد کامل شد. در سناریوی ۴ گیرنده "
        "نسخهٔ دوم را تکراری تشخیص داد و در سناریوی ۸ نسخهٔ سالم را پس از رد نسخهٔ خراب پذیرفت.",
    )

    staging = Path(__file__).with_name("wireshark_review")
    staging.mkdir(exist_ok=True)
    output = staging / "RUDP_Project_Report_Final_Wireshark.docx"
    updated_body = etree.tostring(doc._element, encoding="UTF-8", xml_declaration=True, standalone=True)
    with ZipFile(original) as source, ZipFile(output, "w", ZIP_DEFLATED) as result:
        for item in source.infolist():
            contents = updated_body if item.filename == "word/document.xml" else source.read(item)
            result.writestr(item.filename, contents)
    print(output)


if __name__ == "__main__":
    build()
