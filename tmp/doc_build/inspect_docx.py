import sys
import zipfile

sys.stdout.reconfigure(encoding="utf-8")

p = r"document/RUDP_Project_Report_Final.docx"
with zipfile.ZipFile(p) as z:
    xml = z.read("word/document.xml").decode("utf-8")

for needle in ["Sender FSM", "Receiver FSM", "نتایج اجرای سناریوهای آزمایشی"]:
    index = xml.find(needle)
    print("\nNEEDLE", needle, "INDEX", index)
    print(xml[max(0, index - 900):index + 500])

print("color", xml.count("<w:color"))
print("pageBreakBefore", xml.count("pageBreakBefore"))
print("page breaks", xml.count('w:type="page"'))
