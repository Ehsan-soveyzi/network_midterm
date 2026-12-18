$ErrorActionPreference = 'Stop'
$stage = Join-Path $PSScriptRoot 'verified_wireshark_v2'
$report = Join-Path $stage 'RUDP_Project_Report_Final_Wireshark.docx'
$word = New-Object -ComObject Word.Application
$document = $null
try {
    $word.Visible = $false
    $word.DisplayAlerts = 0
    $document = $word.Documents.Open($report, $false, $true, $false)
    $document.Repaginate()
    $pageCount = $document.ComputeStatistics(2)
    Write-Output "Pages=$pageCount"
    foreach ($picture in $document.InlineShapes) {
        Write-Output "Picture page=$($picture.Range.Information(3)) $($picture.AlternativeText)"
    }
    $pages = $document.ActiveWindow.Panes.Item(1).Pages
    foreach ($number in 1..$pageCount) {
        $bits = $null
        try { $bits = $pages.Item($number).EnhMetaFileBits } catch { Write-Output $_.Exception.Message }
        if ($null -eq $bits -or $bits.Length -eq 0) {
            $head = $document.GoTo(1, 1, $number).Start
            $end = if ($number -eq $pageCount) { $document.Content.End } else { $document.GoTo(1, 1, $number + 1).Start }
            $range = $document.Range($head, $end - 1)
            $bits = $range.EnhMetaFileBits
        }
        [IO.File]::WriteAllBytes((Join-Path $stage ('native-page-{0:00}.emf' -f $number)), [byte[]]$bits)
        Write-Output "Page $number native preview exported, $($bits.Length) bytes"
    }
}
finally {
    if ($null -ne $document) {
        $document.Close($false)
        [void][Runtime.InteropServices.Marshal]::ReleaseComObject($document)
    }
    $word.Quit()
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($word)
}
