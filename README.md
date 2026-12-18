# انتقال قابل‌اعتماد داده روی UDP (RUDP)

این پروژه یک پروتکل ساده و قابل‌اعتماد بر پایه UDP پیاده‌سازی می‌کند. ارتباط با بسته‌های `OPEN` و `CLOSE` مدیریت می‌شود و متن یا فایل با روش Stop-and-Wait، شمارهٔ توالی، `ACK`، بازارسال در زمان Timeout و Internet Checksum منتقل می‌شود. همچنین یک شبیه‌ساز داخلی برای بررسی رفتار پروتکل هنگام حذف، خرابی، تأخیر، تکرار بسته و قطعی موقت یا دائمی شبکه وجود دارد.

## قابلیت‌ها

- ارسال پیام متنی تا 64 KiB
- ارسال فایل تا 5 MiB
- تقسیم داده به Payloadهای 64 تا 1024 بایتی
- تشخیص خرابی بسته با Checksum شانزده‌بیتی
- بازارسال خودکار بسته‌های تأییدنشده
- تشخیص بسته‌های تکراری و خارج از ترتیب
- ثبت رخدادهای Client و Server در فایل Log
- شبیه‌سازی خطاهای قطعی و تصادفی شبکه

## پیش‌نیازها

- Python 3.9 یا جدیدتر
- Git، فقط برای Clone کردن مخزن

پروژه فقط از کتابخانهٔ استاندارد Python استفاده می‌کند؛ بنابراین نیازی به `pip install` یا فایل `requirements.txt` نیست.

## دریافت پروژه از GitHub

```powershell
git clone https://github.com/Ehsan-soveyzi/network_midterm.git
cd network_midterm
```

برای اطمینان از نصب Python:

```powershell
python --version
```

در Linux یا macOS ممکن است لازم باشد به‌جای `python` از `python3` استفاده کنید.

## راه‌اندازی سریع

Server فقط روی آدرس Loopback یعنی `127.0.0.1` گوش می‌دهد؛ در نتیجه Client و Server باید روی یک سیستم اجرا شوند.

### 1. اجرای Server

در ترمینال اول:

```powershell
python server.py --port 9000
```

### 2. اجرای Client

در ترمینال دوم و از همان پوشه:

```powershell
python client.py --server-ip 127.0.0.1 --server-port 9000
```

مقدار `--server-port` در Client باید دقیقاً با `--port` در Server یکسان باشد.

### 3. ارسال داده

پس از نمایش علامت `>` در Client، یکی از فرمان‌های زیر را وارد کنید:

```text
text سلام، این یک پیام آزمایشی است.
file .\sample.txt
exit
```

| فرمان | کاربرد |
|---|---|
| `text <message>` | ارسال یک پیام UTF-8 با حجم 1 بایت تا 64 KiB |
| `file <path>` | ارسال فایل با حجم 1 بایت تا 5 MiB |
| `exit` | بستن صحیح ارتباط و خروج از Client |

فایل‌های دریافتی در پوشهٔ `received/` ذخیره می‌شوند. اگر فایلی با همان نام از قبل در این پوشه وجود داشته باشد، Server برای جلوگیری از بازنویسی آن فایل، انتقال جدید را رد می‌کند.

## پارامترهای اصلی Client

```powershell
python client.py --help
```

| پارامتر | اجباری | مقدار پیش‌فرض | توضیح و محدودیت |
|---|:---:|---:|---|
| `--server-ip` | بله | — | IP یا نام میزبان Server؛ در وضعیت فعلی از `127.0.0.1` استفاده شود |
| `--server-port` | بله | — | پورت UDP مربوط به Server، مانند `9000` |
| `--log-file` | خیر | `client.log` | مسیر فایل ثبت رخدادهای Client |
| `--timeout-ms` | خیر | `500` | زمان انتظار برای ACK بر حسب میلی‌ثانیه؛ باید مثبت باشد |
| `--max-attempts` | خیر | `10` | حداکثر تعداد تلاش ارسال هر بسته؛ باید مثبت باشد |
| `--payload-size` | خیر | `1024` | اندازهٔ هر قطعهٔ DATA بر حسب بایت؛ بین `64` و `1024` |

نمونه با Payload کوچک‌تر و زمان انتظار بیشتر:

```powershell
python client.py --server-ip 127.0.0.1 --server-port 9000 --payload-size 256 --timeout-ms 1000 --max-attempts 15
```

## پارامترهای اصلی Server

```powershell
python server.py --help
```

| پارامتر | اجباری | مقدار پیش‌فرض | توضیح و محدودیت |
|---|:---:|---:|---|
| `--port` | بله | — | پورت UDP که Server روی آن گوش می‌دهد، مانند `9000` |
| `--log-file` | خیر | `server.log` | مسیر فایل ثبت رخدادهای Server |
| `--timeout-ms` | خیر | `500` | زمان انتظار برای ACK مربوط به RESPONSE؛ باید مثبت باشد |
| `--max-attempts` | خیر | `10` | حداکثر تعداد تلاش برای ارسال RESPONSE؛ باید مثبت باشد |

## پارامترهای شبیه‌ساز شبکه

پارامترهای زیر برای آزمایش بازیابی پروتکل از خطا هستند. همهٔ درصدها باید بین `0` و `100` باشند و مقدار پیش‌فرض آن‌ها صفر است.

### پارامترهای مشترک Client و Server

| پارامتر | توضیح |
|---|---|
| `--drop-first TYPE` | اولین بسته از نوع انتخاب‌شده را حذف می‌کند. مقادیر مجاز: `open`، `close`، `message-start`، `data`، `ack` و `response`. برای چند نوع می‌توان پارامتر را تکرار کرد |
| `--loss-percent N` | درصد حذف تصادفی بسته‌های DATA، ACK و RESPONSE |
| `--corrupt-percent N` | درصد خرابی تصادفی بسته‌های DATA و ACK |
| `--delay-percent N` | درصد تأخیر تصادفی بسته‌های DATA و ACK؛ همراه با `--delay-ms` مثبت استفاده شود |
| `--duplicate-percent N` | درصد تکرار تصادفی بسته‌های DATA و ACK |
| `--seed N` | Seed مولد تصادفی برای تکرارپذیر شدن آزمایش |
| `--outage-after-data-index N` | قطعی را بعد از DATA شمارهٔ `N` فعال می‌کند؛ `N` باید مثبت باشد |
| `--outage-ms N` | مدت قطعی موقت بر حسب میلی‌ثانیه؛ همراه با `--outage-after-data-index` |
| `--outage-permanent` | قطعی دائمی؛ با `--outage-ms` هم‌زمان قابل استفاده نیست |

### پارامترهای اختصاصی Client

| پارامتر | توضیح |
|---|---|
| `--drop-data-index N` | DATA شمارهٔ `N` را حذف می‌کند |
| `--drop-data-count N` | تعداد ارسال‌های اولیه‌ای که برای DATA انتخاب‌شده حذف می‌شوند؛ پیش‌فرض `1` و حداقل `0` |
| `--duplicate-data-index N` | اولین ارسال DATA شمارهٔ `N` را تکرار می‌کند |
| `--corrupt-data-index N` | یک بیت از اولین ارسال DATA شمارهٔ `N` را خراب می‌کند |
| `--delay-data-index N` | اولین ارسال DATA شمارهٔ `N` را به تأخیر می‌اندازد |
| `--delay-ms N` | مقدار تأخیر بر حسب میلی‌ثانیه؛ حداقل `0` |

نمونهٔ حذف اولین ارسال DATA شمارهٔ 2:

```powershell
python client.py --server-ip 127.0.0.1 --server-port 9000 --drop-data-index 2
```

نمونهٔ خطای تصادفی تکرارپذیر با 20 درصد Packet Loss:

```powershell
python client.py --server-ip 127.0.0.1 --server-port 9000 --loss-percent 20 --seed 31
```

نمونهٔ تأخیر تصادفی:

```powershell
python client.py --server-ip 127.0.0.1 --server-port 9000 --delay-percent 15 --delay-ms 300 --seed 31
```

### پارامترهای اختصاصی Server

| پارامتر | توضیح |
|---|---|
| `--drop-ack-data-index N` | ACK مربوط به DATA شمارهٔ `N` را حذف می‌کند |
| `--duplicate-ack-data-index N` | اولین ACK مربوط به DATA شمارهٔ `N` را تکرار می‌کند |
| `--corrupt-ack-data-index N` | یک بیت از اولین ACK مربوط به DATA شمارهٔ `N` را خراب می‌کند |
| `--delay-ack-data-index N` | اولین ACK مربوط به DATA شمارهٔ `N` را به تأخیر می‌اندازد |
| `--delay-ms N` | مقدار تأخیر ACK بر حسب میلی‌ثانیه؛ حداقل `0` |

نمونهٔ حذف ACK مربوط به DATA شمارهٔ 2:

```powershell
python server.py --port 9000 --drop-ack-data-index 2
```

نمونهٔ قطعی موقت 2 ثانیه‌ای پس از DATA شمارهٔ 3:

```powershell
python server.py --port 9000 --outage-after-data-index 3 --outage-ms 2000
```

## تنظیم مقادیر پیش‌فرض

مقادیر پیش‌فرض عمومی در فایل `config.py` قرار دارند. در استفادهٔ عادی بهتر است مقادیر هر اجرا را با پارامترهای خط فرمان تغییر دهید تا سورس پروژه دست‌کاری نشود.

| تنظیم | مقدار فعلی | کاربرد |
|---|---:|---|
| `LOOPBACK_IP` | `127.0.0.1` | آدرس Bind شدن Server |
| `DEFAULT_PAYLOAD_SIZE_BYTES` | `1024` | اندازهٔ پیش‌فرض Payload |
| `DEFAUDEFAULT_TIMEOUT_MS` | `500` | Timeout پیش‌فرض |
| `DEFAULT_MAX_ATTEMPTS` | `10` | تعداد تلاش پیش‌فرض |
| `MAX_TEXT_MESSAGE_BYTES` | `65536` | حداکثر حجم متن |
| `MAX_FILE_BYTES` | `5242880` | حداکثر حجم فایل |
| `RECEIVED_DIR` | `received` | پوشهٔ فایل‌های دریافتی |

## تنظیمات موردنیاز در GitHub

این نسخه برای اجرا به Environment Variable، Repository Variable یا GitHub Secret نیاز ندارد. همچنین در حال حاضر Workflowای در مسیر `.github/workflows/` تعریف نشده است؛ بنابراین اجرای پروژه به‌صورت محلی و با فرمان‌های بالا انجام می‌شود.

هنگام قرار دادن پروژه در GitHub موارد زیر را رعایت کنید:

- فایل‌های `client.log` و `server.log`، پوشهٔ `received/` و `__pycache__/` به‌وسیلهٔ `.gitignore` از Commit شدن مستثنا شده‌اند.
- پورت در GitHub تنظیم نمی‌شود؛ هنگام اجرای Server و Client با `--port` و `--server-port` تعیین می‌شود.
- درصد خطا، Timeout، Payload و Seed نیز پارامترهای زمان اجرا هستند و نیازی به ثبت آن‌ها در Settings مخزن نیست.
- اطلاعات حساس در پارامترهای پروژه وجود ندارد؛ در صورت افزودن Token یا Credential در آینده، آن را در `Settings > Secrets and variables > Actions` ذخیره کنید و هرگز داخل سورس Commit نکنید.

## خروجی‌ها و Logها

- رخدادهای Client در `client.log` ثبت می‌شوند.
- رخدادهای Server در `server.log` ثبت می‌شوند.
- مسیر Log با `--log-file` قابل تغییر است.
- فایل‌های دریافت‌شده در `received/` قرار می‌گیرند.
- داده‌ها و نمودارهای اجرای آزمایشی در `results/` و Capture مربوط به Wireshark در `wireshark_results/` نگهداری می‌شوند.

نمونهٔ تعیین مسیر جداگانه برای Log:

```powershell
New-Item -ItemType Directory -Force .\logs
python server.py --port 9000 --log-file .\logs\server-test.log
python client.py --server-ip 127.0.0.1 --server-port 9000 --log-file .\logs\client-test.log
```

پوشهٔ مقصد Log باید پیش از اجرا وجود داشته باشد.

## ساختار پروژه

| فایل یا پوشه | نقش |
|---|---|
| `client.py` | رابط تعاملی Client، تقسیم داده و مدیریت بازارسال |
| `server.py` | دریافت، اعتبارسنجی، مونتاژ و ذخیرهٔ داده |
| `protocol.py` | Encode و Decode انواع بسته‌های پروتکل |
| `checksum.py` | محاسبهٔ Internet Checksum |
| `emulator.py` | شبیه‌سازی خطاهای شبکه |
| `event_log.py` | قالب‌بندی و ثبت رخدادها |
| `config.py` | ثابت‌ها و محدودیت‌های مشترک |
| `results/` | نتایج سناریوها و آزمایش‌های کارایی |
| `wireshark_results/` | Captureهای تحلیل‌شده با Wireshark |
| `document/` | مستندات پروژه |

## رفع خطاهای متداول

- `Address already in use`: پورت انتخاب‌شده در حال استفاده است؛ هر دو برنامه را با یک پورت آزاد دیگر اجرا کنید.
- `Destination already exists`: فایل هم‌نام را از پوشهٔ `received/` جابه‌جا کنید یا فایل دیگری با نام متفاوت بفرستید.
- `CONNECTION_FAILED ... OPEN not acknowledged`: ابتدا Server را اجرا کنید و یکسان بودن پورت‌های Client و Server را بررسی کنید.
- `Cannot open log file`: از وجود پوشهٔ والد مسیر `--log-file` و مجوز نوشتن در آن مطمئن شوید.
- شکست انتقال در Loss بالا: مقدار `--max-attempts` یا `--timeout-ms` را افزایش دهید.
