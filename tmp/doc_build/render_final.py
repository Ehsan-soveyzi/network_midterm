from pathlib import Path

import win32com.client


ROOT = Path(__file__).resolve().parents[2]
DOCX = ROOT / "document" / "RUDP_Project_Report_Final.docx"
PDF = Path(__file__).resolve().parent / "RUDP_Project_Report_Final.pdf"

owns_word = False
try:
    word = win32com.client.DispatchEx("Word.Application")
    owns_word = True
except Exception:
    word = win32com.client.GetActiveObject("Word.Application")

previous_visible = word.Visible
previous_alerts = word.DisplayAlerts
if owns_word:
    word.Visible = False
word.DisplayAlerts = 0
doc = None
try:
    doc = word.Documents.Open(str(DOCX), ReadOnly=False, AddToRecentFiles=False)
    doc.Fields.Update()
    doc.Repaginate()
    pages = doc.ComputeStatistics(2)
    doc.Save()
    doc.ExportAsFixedFormat(str(PDF), 17)
    print(f"DOCX={DOCX}")
    print(f"PDF={PDF}")
    print(f"PAGES={pages}")
finally:
    if doc is not None:
        doc.Close(False)
    if owns_word:
        word.Quit()
    else:
        word.DisplayAlerts = previous_alerts
        word.Visible = previous_visible
