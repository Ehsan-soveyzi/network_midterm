from __future__ import annotations

from pathlib import Path

import win32com.client


ROOT = Path(__file__).resolve().parents[2]
ASSETS = Path(__file__).resolve().parent / "assets"
OUTPUT = ROOT / "document" / "RUDP_Project_Report_Final.docx"
PREVIEW_PDF = Path(__file__).resolve().parent / "RUDP_Project_Report_Final.pdf"

WD_ALIGN_LEFT = 0
WD_ALIGN_CENTER = 1
WD_ALIGN_RIGHT = 2
WD_ALIGN_JUSTIFY = 3
WD_COLLAPSE_END = 0
WD_PAGE_BREAK = 7
WD_PAPER_A4 = 7
WD_ORIENT_PORTRAIT = 0
WD_FIELD_PAGE = 33
WD_FORMAT_DOCX = 16
WD_EXPORT_PDF = 17
WD_AUTOFIT_WINDOW = 2
WD_CELL_ALIGN_CENTER = 1
WD_LINE_SPACE_MULTIPLE = 5
WD_READING_RTL = 0
WD_LANG_PERSIAN = 1065


def rgb(r, g, b):
    return r + (g << 8) + (b << 16)


def cm(value):
    return value * 28.3464567


def inch(value):
    return value * 72


NAVY = rgb(31, 78, 121)
BLUE = rgb(91, 155, 213)
TEAL = rgb(42, 127, 114)
ORANGE = rgb(217, 119, 6)
RED = rgb(196, 60, 57)
GRAY = rgb(95, 105, 118)
DARK = rgb(38, 45, 54)
LIGHT_BLUE = rgb(234, 242, 248)
LIGHT_GRAY = rgb(244, 247, 250)
WHITE = rgb(255, 255, 255)


word = None
doc = None


def end_range():
    return doc.Range(doc.Content.End - 1, doc.Content.End - 1)


def format_font(rng, size=11, bold=False, italic=False, color=None, name="Tahoma"):
    rng.Font.Name = name
    try:
        rng.Font.NameBi = name
    except Exception:
        pass
    rng.Font.Size = size
    try:
        rng.Font.SizeBi = size
    except Exception:
        pass
    rng.Font.Bold = -1 if bold else 0
    rng.Font.Italic = -1 if italic else 0
    try:
        rng.LanguageID = WD_LANG_PERSIAN
    except Exception:
        pass
    rng.Font.Color = DARK if color is None else color


def add_paragraph(
    text="", *, size=11, bold=False, italic=False, color=None,
    align=WD_ALIGN_JUSTIFY, rtl=True, before=0, after=6,
    line=14.5, keep=False, indent=0, first_indent=0, font="Tahoma",
):
    start = doc.Content.End - 1
    rng = doc.Range(start, start)
    rng.InsertAfter(text + "\r")
    para = doc.Range(start, start + len(text) + 1).Paragraphs(1)
    fmt = para.Format
    fmt.Alignment = align
    if rtl:
        fmt.ReadingOrder = WD_READING_RTL
    fmt.SpaceBefore = before
    fmt.SpaceAfter = after
    fmt.LineSpacingRule = WD_LINE_SPACE_MULTIPLE
    fmt.LineSpacing = line
    fmt.RightIndent = indent
    fmt.FirstLineIndent = first_indent
    fmt.KeepWithNext = -1 if keep else 0
    format_font(para.Range, size, bold, italic, color, font)
    return para


def add_heading(text, level=1):
    if level == 1:
        return add_paragraph(text, size=16, bold=True, color=NAVY,
                             align=WD_ALIGN_RIGHT, before=0, after=9,
                             line=18, keep=True)
    return add_paragraph(text, size=12.5, bold=True, color=TEAL,
                         align=WD_ALIGN_RIGHT, before=5, after=5,
                         line=15, keep=True)


def add_bullet(text, size=10.5, color=None, after=3):
    p = add_paragraph(text, size=size, color=color, align=WD_ALIGN_RIGHT,
                      before=0, after=after, line=13.5, indent=18)
    p.Range.ListFormat.ApplyBulletDefault()
    p.Format.ReadingOrder = WD_READING_RTL
    return p


def add_page_break():
    end_range().InsertAfter("\f\r")


def add_picture(filename, *, width=None, height=None):
    p = add_paragraph("", align=WD_ALIGN_CENTER, after=2, line=12)
    shape = p.Range.InlineShapes.AddPicture(
        str(ASSETS / filename), LinkToFile=False, SaveWithDocument=True
    )
    shape.LockAspectRatio = -1
    if width is not None:
        shape.Width = inch(width)
    if height is not None and shape.Height > inch(height):
        shape.Height = inch(height)
    p.Format.Alignment = WD_ALIGN_CENTER
    return shape


def add_caption(text):
    add_paragraph(text, size=8.5, italic=True, color=GRAY,
                  align=WD_ALIGN_CENTER, before=0, after=6, line=11)


def add_table(headers, rows, *, widths=None, font_size=9, header_size=9,
              cell_after=1.5, alternate=True):
    rng = end_range()
    table = doc.Tables.Add(rng, len(rows) + 1, len(headers))
    table.TableDirection = WD_READING_RTL
    table.Borders.Enable = 1
    table.AllowAutoFit = True
    table.AutoFitBehavior(WD_AUTOFIT_WINDOW)
    table.Rows(1).HeadingFormat = -1
    for col, header in enumerate(headers, 1):
        cell = table.Cell(1, col)
        cell.Range.Text = str(header)
        cell.Shading.BackgroundPatternColor = NAVY
        cell.VerticalAlignment = WD_CELL_ALIGN_CENTER
        format_font(cell.Range, header_size, True, False, WHITE)
        cell.Range.ParagraphFormat.Alignment = WD_ALIGN_CENTER
        cell.Range.ParagraphFormat.ReadingOrder = WD_READING_RTL
        cell.Range.ParagraphFormat.SpaceAfter = 0
    for row_index, values in enumerate(rows, 2):
        for col, value in enumerate(values, 1):
            cell = table.Cell(row_index, col)
            cell.Range.Text = str(value)
            cell.VerticalAlignment = WD_CELL_ALIGN_CENTER
            if alternate and row_index % 2 == 0:
                cell.Shading.BackgroundPatternColor = LIGHT_GRAY
            format_font(cell.Range, font_size, False, False, None)
            cell.Range.ParagraphFormat.Alignment = WD_ALIGN_RIGHT
            cell.Range.ParagraphFormat.ReadingOrder = WD_READING_RTL
            cell.Range.ParagraphFormat.SpaceAfter = cell_after
            cell.Range.ParagraphFormat.SpaceBefore = 0
            cell.Range.ParagraphFormat.LineSpacingRule = WD_LINE_SPACE_MULTIPLE
            cell.Range.ParagraphFormat.LineSpacing = font_size + 2
    if widths:
        for col, centimeters in enumerate(widths, 1):
            try:
                table.Columns(col).PreferredWidth = cm(centimeters)
            except Exception:
                pass
    after = doc.Range(table.Range.End, table.Range.End)
    after.InsertParagraphAfter()
    return table


def setup_document():
    section = doc.Sections(1)
    ps = section.PageSetup
    ps.PaperSize = WD_PAPER_A4
    ps.Orientation = WD_ORIENT_PORTRAIT
    ps.TopMargin = cm(1.7)
    ps.BottomMargin = cm(1.6)
    ps.LeftMargin = cm(1.8)
    ps.RightMargin = cm(1.8)
    ps.HeaderDistance = cm(0.65)
    ps.FooterDistance = cm(0.65)
    ps.DifferentFirstPageHeaderFooter = -1

    normal = doc.Styles(-1)
    normal.Font.Name = "Tahoma"
    try:
        normal.Font.NameBi = "Tahoma"
    except Exception:
        pass
    normal.Font.Size = 11
    normal.ParagraphFormat.Alignment = WD_ALIGN_JUSTIFY
    normal.ParagraphFormat.ReadingOrder = WD_READING_RTL

    header = section.Headers(1).Range
    header.Text = "گزارش پروژه میان‌ترم شبکه  |  Reliable UDP"
    header.ParagraphFormat.Alignment = WD_ALIGN_RIGHT
    header.ParagraphFormat.ReadingOrder = WD_READING_RTL
    format_font(header, 8, False, False, GRAY)

    footer = section.Footers(1).Range
    footer.Text = "صفحه "
    footer.ParagraphFormat.Alignment = WD_ALIGN_CENTER
    footer.ParagraphFormat.ReadingOrder = WD_READING_RTL
    format_font(footer, 8, False, False, GRAY)
    field_range = footer.Duplicate
    field_range.Collapse(WD_COLLAPSE_END)
    section.Footers(1).Range.Fields.Add(field_range, WD_FIELD_PAGE)

    doc.BuiltInDocumentProperties("Title").Value = "گزارش پیاده‌سازی RUDP"
    doc.BuiltInDocumentProperties("Author").Value = "احسان سویزی"
    doc.BuiltInDocumentProperties("Subject").Value = "پروژه میان‌ترم درس شبکه"


def page_1_cover():
    add_paragraph("", after=0, line=12)
    add_paragraph("گزارش پروژه میان‌ترم درس شبکه", size=24, bold=True, color=NAVY,
                  align=WD_ALIGN_CENTER, before=70, after=14, line=28)
    add_paragraph("پیاده‌سازی Reliable UDP (RUDP)", size=18, bold=True, color=TEAL,
                  align=WD_ALIGN_CENTER, after=20, line=22)
    add_paragraph("انتقال قابل‌اعتماد متن و فایل روی UDP", size=12, color=GRAY,
                  align=WD_ALIGN_CENTER, after=28, line=16)
    add_paragraph("نویسنده: احسان سویزی", size=12, bold=True,
                  align=WD_ALIGN_CENTER, after=7, line=15)
    add_paragraph("شماره دانشجویی: 4032262112", size=11.5,
                  align=WD_ALIGN_CENTER, after=20, line=15)
    add_paragraph("GitHub: https://github.com/Ehsan-soveyzi/network_midterm", size=9.5,
                  color=BLUE, align=WD_ALIGN_CENTER, after=32, line=13)
    add_paragraph(
        "توی این گزارش سعی کردم روند طراحی و تست پروژه رو ساده و قابل‌فهم توضیح بدم؛ "
        "تمرکز اصلی روی رفتار پروتکل و نتیجهٔ آزمایش‌هاست، نه جزئیات ریز کد.",
        size=10.5, color=GRAY, align=WD_ALIGN_CENTER, after=0, line=15,
        indent=45,
    )


def page_2_contents():
    add_heading("فهرست مطالب")
    rows = [
        ("۱", "تشریح معماری کلی سیستم", "۳ تا ۴"),
        ("۲", "ساختار بسته‌های پروتکل", "۵"),
        ("۳", "ماشین حالت فرستنده و گیرنده", "۶ تا ۷"),
        ("۴", "مدیریت تایمر و ارسال مجدد", "۸"),
        ("۵", "تشخیص خطا و بسته‌های تکراری", "۹"),
        ("۶", "سناریوهای آزمایشی", "۱۰ تا ۱۱"),
        ("۷", "نمودارها و تحلیل عملکرد", "۱۲"),
        ("۸", "تحلیل بسته‌ها با Wireshark", "۱۳ تا ۱۵"),
    ]
    add_table(["ردیف", "بخش", "صفحه"], rows, widths=[2, 10, 3], font_size=9.5)
    add_heading("ایدهٔ پروژه در یک نگاه", 2)
    add_paragraph(
        "UDP سریع و ساده است، ولی خودش تضمین نمی‌کند بسته حتماً برسد، به ترتیب برسد یا سالم باشد. "
        "کاری که توی این پروژه انجام دادم این بود که یک لایهٔ سبک روی UDP گذاشتم تا با شمارهٔ توالی، "
        "ACK، Checksum و Timeout این کمبودها جبران شوند.",
        size=10.5,
    )
    add_paragraph(
        "مدل انتقال Stop-and-Wait است؛ یعنی فرستنده هر بار فقط یک بسته می‌فرستد و تا گرفتن تأیید همان بسته جلو نمی‌رود. "
        "این مدل برای دیدن و تحلیل رفتار پروتکل خیلی شفاف است، هرچند در شبکهٔ شلوغ از نظر سرعت محدودیت دارد.",
        size=10.5, after=0,
    )


def page_3_architecture():
    add_heading("۱. تشریح معماری کلی سیستم")
    add_paragraph(
        "ساختار پروژه رو ماژولار در نظر گرفتم تا بخش ارتباط شبکه، ساخت بسته، تشخیص خطا و شبیه‌سازی خرابی از هم جدا باشند. "
        "در یک سمت Client ورودی متن یا فایل را می‌گیرد و در سمت دیگر Server داده را دوباره سرهم می‌کند.",
        size=10.5,
    )
    add_picture("architecture.png", width=6.65, height=4.2)
    add_caption("شکل ۱ ـ نمای کلی اجزای پروژه و مسیر رفت‌وبرگشت بسته‌ها")
    add_paragraph(
        "مسیر اصلی همیشه از Client به Server است، ولی برای قابل‌اعتماد شدن انتقال یک مسیر برگشت هم داریم که ACK یا RESPONSE را برمی‌گرداند. "
        "Network Emulator بین این دو مسیر قرار گرفته تا حذف، تأخیر، خرابی یا تکرار بسته‌ها را کنترل‌شده ایجاد کند.",
        size=10.3, after=0,
    )


def page_4_modules():
    add_heading("اجزای اصلی و نحوهٔ تعامل آن‌ها")
    rows = [
        ("client.py", "گرفتن فرمان text/file، قطعه‌بندی داده و پیگیری ACKها"),
        ("server.py", "دریافت بسته‌ها، بررسی ترتیب، سرهم‌کردن پیام و ذخیرهٔ فایل"),
        ("protocol.py", "تعریف قالب بسته و تبدیل فیلدها به بایت و برعکس"),
        ("emulator.py", "ایجاد Loss، Delay، Corruption، Duplicate و Outage"),
        ("checksum.py", "محاسبهٔ Internet Checksum برای تشخیص خرابی"),
        ("event_log.py", "ثبت TX، RX، Timeout، Retry و نتیجهٔ انتقال"),
        ("config.py", "نگهداری مقادیر مشترک مثل Timeout و حداکثر Payload"),
    ]
    add_table(["ماژول", "نقش در پروژه"], rows, widths=[4, 11], font_size=8.8)
    add_heading("جریان کلی یک انتقال", 2)
    add_bullet("Client اول با بستهٔ OPEN ارتباط منطقی را شروع می‌کند.")
    add_bullet("برای هر پیام، MESSAGE_START نوع و اندازهٔ داده را به Server می‌گوید.")
    add_bullet("قطعه‌های DATA یکی‌یکی فرستاده می‌شوند و هرکدام ACK جدا دارند.")
    add_bullet("بعد از کامل‌شدن داده، Server یک RESPONSE می‌فرستد و در پایان CLOSE ردوبدل می‌شود.")
    add_paragraph(
        "نکتهٔ مهم اینه که Socket همچنان UDP است؛ این نظم و اطمینان را خود لایهٔ RUDP پروژه ایجاد می‌کند.",
        size=10.2, bold=True, color=NAVY, align=WD_ALIGN_RIGHT, before=4, after=0,
    )


def page_5_packets():
    add_heading("۲. ساختار بسته‌های پروتکل")
    add_paragraph(
        "همهٔ بسته‌ها یک Header ثابت ۱۴ بایتی دارند. بعد از Header، بسته می‌تواند Payload داشته باشد یا مثل ACK بدون Payload باشد. "
        "استفاده از Network Byte Order باعث می‌شود ترتیب بایت‌ها در دو سمت یکسان تفسیر شود.",
        size=10.3,
    )
    add_picture("packet-header.png", width=6.65, height=2.0)
    add_caption("شکل ۲ ـ چیدمان فیلدهای بستهٔ RUDP")
    rows = [
        ("OPEN", "3", "شروع Session"),
        ("MESSAGE_START", "5", "اعلام نوع، اندازه و Payload Size"),
        ("DATA", "1", "حمل بخش واقعی متن یا فایل"),
        ("ACK", "2", "تأیید آخرین Sequence معتبر"),
        ("RESPONSE", "6", "اعلام دریافت کامل پیام"),
        ("CLOSE", "4", "پایان Session"),
    ]
    add_table(["نوع بسته", "کد", "کاربرد"], rows, widths=[4.5, 2, 8.5], font_size=8.5)
    add_paragraph(
        "فیلد Sequence ترتیب بسته را مشخص می‌کند، Ack Number می‌گوید کدام بسته تأیید شده، Payload Length جلوی برداشت اشتباه از طول داده را می‌گیرد و Checksum خرابی بیتی را نشان می‌دهد.",
        size=10.1, after=0,
    )


def page_6_sender_fsm():
    add_heading("۳. ماشین حالت فرستنده (Sender FSM)")
    add_paragraph(
        "فرستنده در هر لحظه دقیقاً می‌داند منتظر چه پاسخی است. تا وقتی ACK درست نرسد، Sequence جلو نمی‌رود؛ به همین دلیل بستهٔ گم‌شده باعث به‌هم‌ریختن ادامهٔ پیام نمی‌شود.",
        size=10.3,
    )
    add_picture("sender-fsm.png", width=6.3, height=4.7)
    add_caption("شکل ۳ ـ حالت‌های اصلی Client از OPEN تا CLOSE")
    add_bullet("در حالت READY می‌توان دستور text یا file را شروع کرد.", size=9.8)
    add_bullet("هر حالت انتظار فقط ACK مربوط به همان Sequence را قبول می‌کند.", size=9.8)
    add_bullet("بعد از RESPONSE، Client آن را ACK می‌کند تا Server هم انتقال را تمام‌شده بداند.", size=9.8, after=0)


def page_7_receiver_fsm():
    add_heading("ماشین حالت گیرنده (Receiver FSM)")
    add_paragraph(
        "Server برای هر آدرس Client وضعیت جدا نگه می‌دارد. اول باید OPEN معتبر برسد، بعد اطلاعات اولیهٔ پیام و در ادامه DATAها با ترتیب درست دریافت شوند.",
        size=10.3,
    )
    add_picture("receiver-fsm.png", width=6.3, height=4.55)
    add_caption("شکل ۴ ـ مسیر پردازش بسته در سمت Server")
    add_bullet("اگر MESSAGE_START نرسیده باشد، DATA پذیرفته نمی‌شود.", size=9.8)
    add_bullet("فایل فقط وقتی ذخیره می‌شود که همهٔ بایت‌های اعلام‌شده کامل رسیده باشند.", size=9.8)
    add_bullet("برای بستهٔ تکراری دوباره ACK قبلی ارسال می‌شود، ولی داده دوباره به Buffer اضافه نمی‌شود.", size=9.8, after=0)


def page_8_timer():
    add_heading("۴. مدیریت تایمر و ارسال مجدد")
    add_paragraph(
        "بعد از هر ارسال، Client حداکثر به‌اندازهٔ Timeout منتظر ACK می‌ماند. اگر تأیید نیاید، همان بسته با همان Sequence دوباره فرستاده می‌شود. "
        "این کار تا رسیدن ACK یا تمام‌شدن Max Attempts ادامه دارد.",
        size=10.3,
    )
    add_picture("retransmission.png", width=4.9, height=5.1)
    add_caption("شکل ۵ ـ نمونهٔ حذف یک DATA و ارسال دوباره بعد از Timeout")
    rows = [
        ("Timeout پیش‌فرض", "500 ms"),
        ("حداکثر تلاش", "10 بار"),
        ("Sequence در Retry", "بدون تغییر"),
    ]
    add_table(["پارامتر", "مقدار"], rows, widths=[8, 6], font_size=8.8)
    add_paragraph(
        "با این روش اگر خود DATA یا ACK آن گم شود، فرستنده در نهایت دوباره تلاش می‌کند. اگر همهٔ تلاش‌ها شکست بخورند، انتقال با خطای کنترل‌شده تمام می‌شود و برنامه بی‌نهایت منتظر نمی‌ماند.",
        size=9.8, after=0,
    )


def page_9_errors():
    add_heading("۵. تشخیص خطا و بسته‌های تکراری")
    add_paragraph(
        "در سمت گیرنده قبل از قبول هر بسته چند بررسی انجام می‌شود: طول واقعی باید با Payload Length یکی باشد، Checksum باید درست دربیاید و Sequence هم باید همان مقداری باشد که انتظار داریم.",
        size=10.3,
    )
    add_picture("error-flow.png", width=4.95, height=5.0)
    add_caption("شکل ۶ ـ تصمیم‌گیری گیرنده برای بستهٔ سالم، خراب یا تکراری")
    add_bullet("Checksum اشتباه: بسته رد می‌شود و فرستنده بعد از Timeout دوباره تلاش می‌کند.", size=9.6)
    add_bullet("Sequence تکراری: Payload دوباره تحویل داده نمی‌شود و فقط ACK قبلی تکرار می‌شود.", size=9.6)
    add_bullet("Sequence جلوتر از انتظار: بسته Out-of-Order حساب می‌شود و آخرین ACK معتبر برمی‌گردد.", size=9.6, after=0)


def page_10_scenarios():
    add_heading("۶. نتایج اجرای سناریوهای آزمایشی")
    add_paragraph(
        "برای اینکه فقط حالت عادی را تست نکرده باشم، ۱۴ سناریو را هم برای متن و هم فایل اجرا کردم. جدول زیر خلاصهٔ چیزی است که در هر سناریو عمداً به شبکه اضافه شده.",
        size=10.1,
    )
    rows = [
        ("۱", "انتقال عادی 400 B", "موفق"),
        ("۲", "متن 12 KiB / فایل 1 MiB", "موفق"),
        ("۳", "حذف DATA شمارهٔ 3", "موفق با 1 Retry"),
        ("۴", "حذف ACK شمارهٔ 3", "موفق + 1 Duplicate"),
        ("۵", "سه بار حذف DATA شمارهٔ 3", "موفق با 3 Retry"),
        ("۶", "تکرار DATA شمارهٔ 2", "موفق + تشخیص Duplicate"),
        ("۷", "تکرار ACK شمارهٔ 2", "موفق"),
        ("۸", "خرابی DATA شمارهٔ 3", "موفق با Retry"),
        ("۹", "خرابی ACK شمارهٔ 3", "موفق + Duplicate"),
        ("۱۰", "تأخیر 750 ms روی DATA و ACK", "موفق با Retry"),
        ("۱۱", "حذف اولین OPEN و CLOSE", "موفق"),
        ("۱۲", "قطعی موقت 1500 ms", "موفق با 3 Retry"),
        ("۱۳", "قطعی دائمی", "شکست کنترل‌شده"),
        ("۱۴", "Loss تصادفی 10% با Seed ثابت", "موفق"),
    ]
    add_table(["سناریو", "شرایط آزمایش", "نتیجه"], rows,
              widths=[2, 8.5, 5], font_size=7.65, header_size=8.2, cell_after=0.5)
    add_paragraph(
        "تمام سناریوها با Seed یا شمارهٔ بستهٔ مشخص قابل تکرارند؛ بنابراین نتیجه‌ها وابسته به حدس یا اجرای اتفاقی نیستند.",
        size=9.6, bold=True, color=NAVY, align=WD_ALIGN_RIGHT, before=4, after=0,
    )


def page_11_scenario_analysis():
    add_heading("جمع‌بندی سناریوها")
    add_picture("scenario-results.png", width=6.65, height=3.65)
    add_caption("شکل ۷ ـ تعداد Retry و Duplicate ثبت‌شده در اجرای متنی هر سناریو")
    rows = [
        ("کل اجراها", "28", "14 سناریو × متن و فایل"),
        ("انتقال موفق", "26", "تمام سناریوها به‌جز قطعی دائمی"),
        ("شکست کنترل‌شده", "2", "متن و فایل سناریوی 13"),
    ]
    add_table(["شاخص", "تعداد", "توضیح"], rows, widths=[5, 3, 7], font_size=8.8)
    add_bullet("در سناریوهای حذف یا خرابی، Retry دقیقاً همان جایی دیده می‌شود که ACK معتبر نرسیده است.", size=9.8)
    add_bullet("Duplicate به معنی دوبار تحویل‌دادن داده نیست؛ Server آن را تشخیص داده و فقط ACK را تکرار کرده است.", size=9.8)
    add_bullet("قطعی دائمی عمداً موفق نمی‌شود؛ نکتهٔ مثبت این است که بعد از 10 تلاش، انتقال تمیز و قابل‌پیش‌بینی متوقف می‌شود.", size=9.8, after=0)


def page_12_performance():
    add_heading("۷. نمودارها و تحلیل عملکرد")
    add_paragraph(
        "برای مقایسهٔ عملکرد، یک فایل 1 MiB با Payload برابر 1024 بایت و Lossهای صفر، 5، 10 و 20 درصد اجرا شد. هر نقطه میانگین سه اجرای Seedدار است.",
        size=9.8,
    )
    add_picture("performance.png", width=5.75, height=6.72)
    add_caption("شکل ۸ ـ اثر Packet Loss روی زمان، Retry و Throughput")
    add_bullet("بدون Loss، انتقال حدود 0.47 ثانیه طول کشیده و Throughput نزدیک 2168 KiB/s بوده است.", size=8.9, after=1)
    add_bullet("در Loss بیست درصد، میانگین Retry به 596 رسیده و زمان انتقال حدود 307 ثانیه شده است.", size=8.9, after=1)
    add_bullet("افت شدید سرعت نتیجهٔ طبیعی Stop-and-Wait است؛ هر بستهٔ گم‌شده مسیر را تا Timeout متوقف می‌کند.", size=8.9, after=0)


def page_13_wireshark_table():
    add_heading("۸. تحلیل بسته‌ها با Wireshark")
    add_paragraph(
        "برای اینکه رفتار پروتکل فقط از روی Log بررسی نشود، یک انتقال واقعی پیام hello را روی Loopback Capture کردم. "
        "فیلتر اصلی برای جداکردن ترافیک پروژه `udp.port == 5000` است. در Capture هشت Datagram مربوط به RUDP دیده می‌شود.",
        size=10.2,
    )
    rows = [
        ("17", "60661 → 5000", "OPEN", "seq=1", "14"),
        ("18", "5000 → 60661", "ACK", "ack=1", "14"),
        ("51", "60661 → 5000", "MESSAGE_START", "seq=2", "21"),
        ("52", "5000 → 60661", "ACK", "ack=2", "14"),
        ("53", "60661 → 5000", "DATA", "seq=3", "19"),
        ("54", "5000 → 60661", "ACK", "ack=3", "14"),
        ("55", "5000 → 60661", "RESPONSE", "seq=1, ack=3", "19"),
        ("56", "60661 → 5000", "ACK", "ack=1", "14"),
    ]
    add_table(["Frame", "مسیر پورت", "نوع RUDP", "شماره‌ها", "Payload UDP"], rows,
              widths=[2, 4, 4, 3, 2.5], font_size=7.8, header_size=8, cell_after=0.5)
    add_heading("چیزی که از Capture مشخص است", 2)
    add_bullet("ارتباط با OPEN شروع شده و Server همان Sequence را با ACK=1 تأیید کرده است.", size=9.7)
    add_bullet("MESSAGE_START قبل از DATA آمده و اندازهٔ پیام و Payload Size را اعلام کرده است.", size=9.7)
    add_bullet("بعد از DATA، علاوه بر ACK معمولی، RESPONSE هم دریافت کامل پنج بایت را اعلام کرده است.", size=9.7)
    add_paragraph(
        "اعداد ستون آخر فقط Payload خود UDP هستند؛ 8 بایت Header استاندارد UDP جدا از این مقدار در Packet دیده می‌شود.",
        size=9.5, color=GRAY, align=WD_ALIGN_RIGHT, before=4, after=0,
    )


def page_14_wireshark_flow():
    add_heading("ترتیب واقعی بسته‌ها در Capture")
    add_paragraph(
        "نمودار زیر مستقیم از فایل `rudp_test.pcapng` ساخته شده و ترتیب Frameها، جهت حرکت، Sequence و Ack Number را نشان می‌دهد.",
        size=10.1,
    )
    add_picture("wireshark-flow.png", width=5.7, height=7.05)
    add_caption("شکل ۹ ـ جریان کامل OPEN، MESSAGE_START، DATA، RESPONSE و ACKها")
    add_paragraph(
        "این رفت‌وبرگشت با همان FSMهایی که قبل‌تر دیدیم هماهنگ است: هیچ DATAای قبل از ایجاد Session و Metadata ارسال نشده و هر مرحله تأیید خودش را دارد.",
        size=9.6, after=0,
    )


def page_15_wireshark_detail():
    add_heading("بازکردن یکی از بسته‌ها: Frame 53")
    add_paragraph(
        "Frame 53 همان DATAای است که کلمهٔ hello را حمل می‌کند. مقدار خام Payload UDP در Capture به شکل زیر دیده می‌شود:",
        size=10.1,
    )
    add_paragraph("0001 00000003 00000000 0005 bc24 68656c6c6f", size=10.5,
                  bold=True, color=NAVY, align=WD_ALIGN_CENTER, rtl=False,
                  before=5, after=8, line=14, font="Consolas")
    rows = [
        ("Packet Type", "0001", "DATA"),
        ("Sequence", "00000003", "3"),
        ("Ack Number", "00000000", "0"),
        ("Payload Length", "0005", "5 bytes"),
        ("Checksum", "bc24", "مقدار ثبت‌شده برای صحت بسته"),
        ("Payload", "68656c6c6f", "hello"),
    ]
    add_table(["فیلد", "Hex", "تفسیر"], rows, widths=[4.5, 5, 6], font_size=8.3)
    add_heading("زمان رفت‌وبرگشت در همین Capture", 2)
    rows2 = [
        ("OPEN → ACK", "0.853 ms"),
        ("MESSAGE_START → ACK", "0.726 ms"),
        ("DATA → ACK", "1.404 ms"),
        ("RESPONSE → ACK", "0.886 ms"),
    ]
    add_table(["جفت بسته", "فاصلهٔ زمانی"], rows2, widths=[9, 6], font_size=8.5)
    add_paragraph(
        "در این اجرای بدون خطا هیچ Retransmission دیده نمی‌شود و کل مسیر از MESSAGE_START تا ACK نهایی حدود 5.13 میلی‌ثانیه طول کشیده است. "
        "در نتیجه Capture تأیید می‌کند که ساختار Header، ترتیب Sequenceها و منطق ACK دقیقاً مطابق طراحی اجرا شده‌اند.",
        size=9.8, bold=True, color=NAVY, align=WD_ALIGN_JUSTIFY, before=5, after=0,
    )


def build():
    global word, doc
    word = win32com.client.DispatchEx("Word.Application")
    word.Visible = False
    word.DisplayAlerts = 0
    doc = word.Documents.Add()
    try:
        setup_document()
        pages = [
            page_1_cover, page_2_contents, page_3_architecture, page_4_modules,
            page_5_packets, page_6_sender_fsm, page_7_receiver_fsm, page_8_timer,
            page_9_errors, page_10_scenarios, page_11_scenario_analysis,
            page_12_performance, page_13_wireshark_table, page_14_wireshark_flow,
            page_15_wireshark_detail,
        ]
        for index, page in enumerate(pages):
            page()
            if index < len(pages) - 1:
                add_page_break()
        doc.Fields.Update()
        doc.Repaginate()
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        doc.SaveAs2(str(OUTPUT), FileFormat=WD_FORMAT_DOCX)
        doc.ExportAsFixedFormat(str(PREVIEW_PDF), WD_EXPORT_PDF)
        page_count = doc.ComputeStatistics(2)
        print(f"DOCX={OUTPUT}")
        print(f"PDF={PREVIEW_PDF}")
        print(f"PAGES={page_count}")
    finally:
        if doc is not None:
            doc.Close(False)
        if word is not None:
            word.Quit()


if __name__ == "__main__":
    build()
