$ErrorActionPreference = 'Stop'
$stage = Join-Path $PSScriptRoot 'wireshark_review'
$docxPath = Join-Path $stage 'RUDP_Project_Report_Final_Wireshark.docx'
$pdfPath = Join-Path $stage 'RUDP_Project_Report_Final_Wireshark.pdf'
Write-Output 'Starting Word automation.'
$word = New-Object -ComObject Word.Application
$report = $null

try {
    $word.Visible = $false
    $word.DisplayAlerts = 0
    Write-Output 'Opening the staged document.'
    $report = $word.Documents.Open($docxPath, $false, $true, $false)
    $report.Repaginate()
    Write-Output "PAGES=$($report.ComputeStatistics(2))"
    $report.ExportAsFixedFormat($pdfPath, 17)
    Get-Item -LiteralPath $pdfPath | Select-Object Name,Length
}
finally {
    if ($null -ne $report) {
        $report.Close($false)
        [void][Runtime.InteropServices.Marshal]::ReleaseComObject($report)
    }
    $word.Quit()
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($word)
}
