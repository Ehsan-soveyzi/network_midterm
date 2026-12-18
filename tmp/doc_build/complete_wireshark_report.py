from copy import deepcopy
from decimal import Decimal
from pathlib import Path
import subprocess
from zipfile import ZIP_DEFLATED, ZipFile

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

from add_wireshark_cases import (
    ROOT, add_frame_table, add_paragraph, checksum_values, elapsed, packet,
    put_text, set_direction, validate_captures,
)
from protocol import HEADER, decode_response_packet


STAGING = Path(__file__).with_name('verified_wireshark_v2')
ORIGINAL = ROOT / 'document' / 'RUDP_Project_Report_Final.docx'
DESTINATION = STAGING / 'RUDP_Project_Report_Final_Wireshark.docx'


def read_capture(name, client_port):
    capture = ROOT / 'wireshark_results' / f'{name}.pcapng'
    output = subprocess.run(
        [r'C:\Program Files\Wireshark\tshark.exe', '-n', '-r', str(capture),
         '-Y', f'udp.port == 5000 && udp.port == {client_port}', '-T', 'fields',
         '-e', 'frame.number', '-e', 'frame.time_relative', '-e', 'udp.payload'],
        check=True, capture_output=True, text=True,
    )
    return {
        int(frame): (Decimal(time), bytes.fromhex(payload.replace(':', '')))
        for frame, time, payload in (line.split('\t') for line in output.stdout.splitlines())
    }


def ltr_text(paragraph, *, alignment=Align.CENTER):
    value = paragraph.text
    style = deepcopy(paragraph.runs[0]._r.rPr)
    paragraph.clear()
    set_direction(paragraph._p.get_or_add_pPr(), 'bidi', False)
    paragraph.alignment = alignment
    put_text(paragraph, f'`{value}`', style)


def normalize_added_paragraph(paragraph):
    props = paragraph._p.get_or_add_pPr()
    bidi = props.find(qn('w:bidi'))
    if bidi is not None and bidi.get(qn('w:val')) == '1' and paragraph.alignment == Align.RIGHT:
        props.find(qn('w:jc')).set(qn('w:val'), 'start')
    for run in paragraph.runs:
        if run._r.rPr is not None:
            run._r.insert(0, run._r.rPr)


def add_evidence(doc, template, capture_name, caption, alt):
    paragraph = doc.add_paragraph()
    paragraph.alignment = Align.CENTER
    paragraph.paragraph_format.keep_with_next = True
    paragraph.paragraph_format.space_before = Pt(5)
    paragraph.paragraph_format.space_after = Pt(3)
    paragraph.paragraph_format.line_spacing = 1.0
    shape = paragraph.add_run().add_picture(
        str(ROOT / 'wireshark_results' / f'{capture_name}.png'), width=Cm(17.2),
    )
    shape._inline.docPr.set('descr', alt)
    label = add_paragraph(doc, template, caption)
    label.alignment = Align.CENTER


def add_rows(doc, table_template, capture, first, entries):
    add_frame_table(doc, table_template, [
        (f'`{frame}`', f'`{elapsed(capture, first, frame)}`', f'`{kind}`', detail)
        for frame, kind, detail in entries
    ])


def save_preserving_package(doc):
    new_parts = {part.partname[1:]: part.blob for part in doc.part.package.image_parts}
    replacements = {
        'word/document.xml': doc.part.blob,
        'word/_rels/document.xml.rels': doc.part.rels.xml,
    }
    with ZipFile(ORIGINAL) as source, ZipFile(DESTINATION, 'w', ZIP_DEFLATED) as result:
        assert b'Extension="png"' in source.read('[Content_Types].xml')
        for member in source.infolist():
            contents = replacements.get(member.filename)
            result.writestr(member, source.read(member) if contents is None else contents)
        for name, blob in new_parts.items():
            if name not in source.namelist():
                result.writestr(name, blob)


def build():
    normal = read_capture('rudp_test', 60661)
    drop = read_capture('scenario_4', 55535)
    corrupt = read_capture('scenario_8', 49211)
    validate_captures(drop, corrupt)
    assert tuple(normal) == (17, 18, 51, 52, 53, 54, 55, 56)
    assert packet(normal, 53)[HEADER.size:] == b'hello'
    assert checksum_values(packet(normal, 53)) == (0xBC24, 0xBC24)
    assert decode_response_packet(packet(normal, 55)) == (1, 3, 1, 5)

    doc = Document(ORIGINAL)
    toc = doc.tables[0].cell(8, 2).paragraphs[0].runs[0]
    assert toc.text == '۱۳ تا ۱۵'
    toc.text = '۱۳ تا ۱۷'
    heading, subhead, body, code, caption, closing = (
        doc.paragraphs[index] for index in (119, 123, 120, 121, 116, 125)
    )
    table_template = doc.tables[6]

    ltr_text(code)
    clean_paragraphs = [code]
    for row in doc.tables[7].rows[1:]:
        paragraph = row.cells[1].paragraphs[0]
        ltr_text(paragraph, alignment=Align.RIGHT)
        clean_paragraphs.append(paragraph)
    for row in doc.tables[8].rows[1:]:
        paragraph = row.cells[1].paragraphs[0]
        ltr_text(paragraph, alignment=Align.RIGHT)
        clean_paragraphs.append(paragraph)

    add_evidence(
        doc, caption, 'rudp_test',
        'شکل ۱۰ ـ اجرای بدون خطا و بایت‌های خام فریم ۵۳ در تصویر `rudp_test.png`',
        'نمای Wireshark با هشت دیتاگرام و فریم ۵۳ که دادهٔ hello را حمل می‌کند.',
    )
    add_paragraph(
        doc, body,
        'در شکل ۱۰، `Wireshark` فریم ۵۳ را به‌صورت `TAPA` و با هشدار `Malformed Packet` نشان می‌دهد. '
        'این برچسب از تفسیر خودکار بایت‌های `RUDP` به‌عنوان پروتکل دیگری می‌آید. '
        'پس از غیرفعال‌کردن مفسر `TAPA`، همان فریم به‌شکل `UDP` نمایش داده می‌شود. '
        'سربرگ و داده از بایت‌های خام `UDP Payload` خوانده شده‌اند.',
    )

    add_paragraph(doc, heading, 'سناریوی ۴ ـ حذف تأیید سومین بستهٔ داده', new_page=True)
    add_paragraph(
        doc, body,
        'فایل `scenario_4.pcapng` شامل ۲۳ دیتاگرام این جریان است. در هر دو سناریوی خطادار، '
        'یک پیام متنی ۴۰۰ بایتی با حداکثر ۶۴ بایت داده در هر بسته ارسال شد. '
        'شماره‌های ۱ و ۲ به آغاز اتصال و اعلام مشخصات پیام تعلق دارند، بنابراین سومین بستهٔ داده `seq=5` دارد.',
    )
    add_paragraph(doc, subhead, 'فیلتر نمایش جریان')
    add_paragraph(doc, code, 'udp.port == 5000 && udp.port == 55535', ltr=True)
    add_evidence(
        doc, caption, 'scenario_4',
        'شکل ۱۱ ـ دو ارسال پیاپی سومین بستهٔ داده در تصویر `scenario_4.png`',
        'نمای Wireshark از فریم ۴۷، ارسال مجدد پس از حدود ۵۱۵ میلی‌ثانیه و تأیید بعدی.',
    )
    add_paragraph(doc, subhead, 'فریم‌های کلیدی و زمان سپری‌شده از فریم ۴۷')
    add_rows(doc, table_template, drop, 47, (
        (47, 'DATA seq=5', 'ارسال اول. تأیید این ارسال در ضبط دیده نمی‌شود.'),
        (48, 'DATA seq=5', 'ارسال مجدد همان بسته پس از پایان مهلت انتظار.'),
        (49, 'ACK ack=5', 'رسیدن تأیید بسته پس از ارسال مجدد.'),
        (58, 'RESPONSE ack=9', 'اعلام دریافت ۴۰۰ بایت از سوی سرور.'),
    ))
    add_paragraph(
        doc, body,
        'بایت‌های `UDP Payload` در فریم‌های ۴۷ و ۴۸ یکسان‌اند. در این سناریو شبیه‌ساز اولین تأیید سومین '
        'بستهٔ داده را پیش از ارسال حذف می‌کند. گیرنده نسخهٔ دوم را تکراری تشخیص می‌دهد و '
        'با فرستادن `ACK=5` ادامهٔ انتقال را ممکن می‌کند، بی‌آنکه همان داده را دوباره به پیام اضافه کند.',
    )

    add_paragraph(doc, heading, 'سناریوی ۸ ـ خرابی سومین بستهٔ داده', new_page=True)
    add_paragraph(
        doc, body,
        'در فایل `scenario_8.pcapng`، تعداد ۲۴ دیتاگرام از این جریان ثبت شده است. '
        'فریم ۱۸۹ اولین ارسال سومین بستهٔ داده و فریم ۱۹۱ ارسال مجدد آن است.',
    )
    add_paragraph(doc, subhead, 'فیلتر نمایش جریان')
    add_paragraph(doc, code, 'udp.port == 5000 && udp.port == 49211', ltr=True)
    add_evidence(
        doc, caption, 'scenario_8',
        'شکل ۱۲ ـ تأیید قبلی، بستهٔ خراب و ارسال مجدد در تصویر `scenario_8.png`',
        'نمای Wireshark از خط زمانی فریم‌های ۱۸۸ تا ۱۹۲ در سناریوی خرابی داده.',
    )
    add_paragraph(doc, subhead, 'فریم‌های کلیدی و زمان سپری‌شده از فریم ۱۸۹')
    add_rows(doc, table_template, corrupt, 189, (
        (189, 'DATA seq=5', 'رسیدن نسخهٔ خراب به گیرنده.'),
        (190, 'ACK ack=4', 'تکرار تأیید آخرین بستهٔ پذیرفته‌شده.'),
        (191, 'DATA seq=5', 'ارسال نسخهٔ سالم پس از پایان مهلت انتظار.'),
        (192, 'ACK ack=5', 'تأیید نسخهٔ سالم.'),
        (201, 'RESPONSE ack=9', 'اعلام دریافت ۴۰۰ بایت از سوی سرور.'),
    ))
    add_paragraph(
        doc, body,
        'در فریم ۱۸۹ آخرین بایت داده از `0x78` به `0x79` تغییر کرده است. '
        'مقدار ثبت‌شدهٔ `Checksum` در سربرگ `RUDP` برابر `0xF0AA` است، '
        'درحالی‌که محاسبهٔ دوباره روی نسخهٔ خراب مقدار `0xF0A9` را می‌دهد. '
        'گیرنده بسته را رد می‌کند و فرستنده همچنان منتظر `ACK=5` می‌ماند. '
        'مقدار محاسبه‌شده برای نسخهٔ سالم با `0xF0AA` برابر است.',
    )
    add_paragraph(
        doc, closing,
        'هر دو انتقال با یک ارسال مجدد کامل شدند. در سناریوی ۴، ارسال مجدد مشکل حذف تأیید را جبران کرد. '
        'در سناریوی ۸، گیرنده پس از رد بستهٔ خراب، نسخهٔ سالم را پذیرفت.',
    )
    add_paragraph(
        doc, body,
        'فایل‌های ضبط و تصویرهای مرجع در پوشهٔ `wireshark_results` پروژه قرار دارند.',
    )

    clean_paragraphs.extend(doc.paragraphs[127:])
    clean_paragraphs.extend(
        paragraph for table in doc.tables[9:] for row in table.rows
        for cell in row.cells for paragraph in cell.paragraphs
    )
    for paragraph in clean_paragraphs:
        normalize_added_paragraph(paragraph)

    STAGING.mkdir(exist_ok=True)
    save_preserving_package(doc)
    print(DESTINATION)


if __name__ == '__main__':
    build()
