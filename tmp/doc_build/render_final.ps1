$ErrorActionPreference = 'Stop'

$buildRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$docxPath = Join-Path $buildRoot 'document\RUDP_Project_Report_Final.docx'
$pdfPath = Join-Path $PSScriptRoot 'RUDP_Project_Report_Final.pdf'

$wordApp = New-Object -ComObject Word.Application
$wordApp.Visible = $false
$wordApp.DisplayAlerts = 0
$reportDoc = $null

try {
    $reportDoc = $wordApp.Documents.Open($docxPath, $false, $false, $false)
    $reportDoc.Fields.Update() | Out-Null
    $reportDoc.Repaginate()
    $pageCount = $reportDoc.ComputeStatistics(2)
    $reportDoc.Save()
    $reportDoc.ExportAsFixedFormat($pdfPath, 17)
    Write-Output "DOCX=$docxPath"
    Write-Output "PDF=$pdfPath"
    Write-Output "PAGES=$pageCount"
}
finally {
    if ($null -ne $reportDoc) {
        $reportDoc.Close($false)
        [void][Runtime.InteropServices.Marshal]::ReleaseComObject($reportDoc)
    }
    $wordApp.Quit()
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($wordApp)
    [GC]::Collect()
    [GC]::WaitForPendingFinalizers()
}
