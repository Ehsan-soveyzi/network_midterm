from copy import copy, deepcopy
from hashlib import sha256
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZipFile

from docx import Document
from docx.oxml.ns import qn
from docx.table import _Row
from lxml import etree


ROOT = Path(__file__).resolve().parents[2]
STAGE = Path(__file__).with_name('limitations_review')
SOURCE = ROOT / 'document' / 'RUDP_Project_doc.docx'
DESTINATION = STAGE / 'RUDP_Project_doc_with_limitations.docx'
TITLE = 'محدودیت‌های پیاده‌سازی فعلی'
ITEMS = (
    (
        'دامنهٔ اجرا و اعتبار آزمایش‌ها',
        'سرور به آدرس `127.0.0.1` متصل می‌شود و کلاینت و سرور باید روی یک سیستم اجرا شوند. '
        'ضبط‌های `Wireshark` و نتایج شبیه‌ساز رفتار پروتکل را در همین محیط محلی نشان می‌دهند. '
        'کارایی آن بین دو میزبان روی شبکهٔ واقعی در این گزارش اندازه‌گیری نشده است.',
    ), (
        'نرخ انتقال در روش توقف و انتظار',
        'در روش `Stop-and-Wait`، فرستنده برای تأیید هر بستهٔ داده منتظر می‌ماند و سپس بستهٔ بعدی را می‌فرستد. '
        'چون پنجرهٔ لغزان وجود ندارد، افزایش تأخیر رفت‌وبرگشت یا تعداد بسته‌های ازدست‌رفته، نرخ انتقال را کاهش می‌دهد.',
    ), (
        'زمان انتظار و بازیابی انتقال',
        'زمان انتظار در طول هر اجرا ثابت است و با تأخیر مشاهده‌شده تنظیم نمی‌شود. مقدار پیش‌فرض آن ۵۰۰ میلی‌ثانیه '
        'و سقف پیش‌فرض ۱۰ تلاش ارسال برای هر بسته است. اگر داده یا تأیید آن تا پایان این فرصت‌ها نرسد، '
        'فرستنده انتقال را متوقف می‌کند. برای پیام یا فایل ناتمام، امکان ادامه از آخرین قطعهٔ دریافت‌شده وجود ندارد.',
    ), (
        'اندازهٔ داده و مصرف حافظه',
        'حداکثر اندازهٔ پیام متنی ۶۴ کیبی‌بایت و حداکثر اندازهٔ فایل ۵ مِبی‌بایت است. '
        'فرستنده فایل را پیش از ارسال در حافظه می‌خواند و گیرنده قطعه‌ها را تا تکمیل فایل در حافظه نگه می‌دارد. '
        'بنابراین با افزایش اندازهٔ فایل در محدودهٔ مجاز، مصرف حافظهٔ دو طرف نیز بیشتر می‌شود.',
    ), (
        'صحت‌سنجی بسته و امنیت',
        'برای تشخیص خرابی تصادفی سربرگ و داده از `Internet Checksum` شانزده‌بیتی استفاده می‌شود. '
        'این بررسی ممکن است برخی الگوهای خرابی را تشخیص ندهد. نسخهٔ فعلی برای ارتباط، '
        'سازوکار رمزنگاری یا احراز هویت طرف مقابل ندارد.',
    ),
)


def style_run(run, template, *, rtl=True):
    properties = deepcopy(template._r.rPr)
    direction = properties.find(qn('w:rtl'))
    if not rtl and direction is not None:
        properties.remove(direction)
    run._r.insert(0, properties)


def append_paragraph(document, template, text):
    paragraph = document.add_paragraph()
    paragraph._p.insert(0, deepcopy(template._p.pPr))
    for index, chunk in enumerate(re.split(r'`([^`]+)`', text)):
        if chunk:
            style_run(paragraph.add_run(chunk), template.runs[0], rtl=index % 2 == 0)
    return paragraph


def add_toc_row(document):
    table = document.tables[0]
    assert table.rows[-1].cells[0].text == '۸'
    assert table.rows[-1].cells[2].text == '۱۳ تا ۱۷'
    row_xml = deepcopy(table.rows[-2]._tr)
    for node in row_xml.iter():
        for attribute in ('w14:paraId', 'w14:textId'):
            node.attrib.pop(qn(attribute), None)
    table._tbl.append(row_xml)
    for cell, value in zip(_Row(row_xml, table).cells, ('۹', TITLE, '۱۸')):
        paragraph = cell.paragraphs[0]
        template = paragraph.runs[0]
        paragraph.clear()
        style_run(paragraph.add_run(value), template)


def verify(source, result):
    names = source.namelist()
    assert result.namelist() == names and result.testzip() is None
    assert [name for name in names if source.read(name) != result.read(name)] == ['word/document.xml']
    original = Document(SOURCE)
    updated = Document(DESTINATION)
    assert len(original.inline_shapes) == len(updated.inline_shapes)
    before, after = original.element.body, updated.element.body
    for index, element in enumerate(before[:-1]):
        new_element = deepcopy(after[index])
        if element is original.tables[0]._tbl:
            new_element.remove(new_element.tr_lst[-1])
        assert etree.tostring(element, method='c14n', exclusive=True) == etree.tostring(new_element, method='c14n', exclusive=True), index
    assert etree.tostring(before[-1], method='c14n') == etree.tostring(after[-1], method='c14n')
    assert updated.paragraphs[len(original.paragraphs)].text == f'۹. {TITLE}'
    assert [cell.text for cell in updated.tables[0].rows[-1].cells] == ['۹', TITLE, '۱۸']
    assert [paragraph.text for paragraph in updated.paragraphs[len(original.paragraphs) + 1::2]] == [item[0] for item in ITEMS]


def build():
    STAGE.mkdir(exist_ok=True)
    original_hash = sha256(SOURCE.read_bytes()).digest()
    document = Document(SOURCE)
    heading, subhead, body = document.paragraphs[131], document.paragraphs[133], document.paragraphs[132]
    assert heading.paragraph_format.page_break_before and subhead.paragraph_format.keep_with_next
    add_toc_row(document)
    append_paragraph(document, heading, f'۹. {TITLE}')
    for label, detail in ITEMS:
        append_paragraph(document, subhead, label)
        append_paragraph(document, body, detail)

    with ZipFile(SOURCE) as source:
        with ZipFile(DESTINATION, 'w', ZIP_DEFLATED) as result:
            for entry in source.infolist():
                blob = document.part.blob if entry.filename == 'word/document.xml' else source.read(entry)
                result.writestr(copy(entry), blob)
        with ZipFile(DESTINATION) as result:
            verify(source, result)
    assert sha256(SOURCE.read_bytes()).digest() == original_hash
    print(DESTINATION)


if __name__ == '__main__':
    build()
