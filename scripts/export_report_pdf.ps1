# Opt-in PDF export for docs/report/bao-cao.docx via Microsoft Word COM.
#
# Usage:
#   powershell -ExecutionPolicy Bypass -File scripts/export_report_pdf.ps1
#
# The script skips quietly (exit 0) when Microsoft Word is not installed, so it
# is safe to call from CI or from a machine without Office. It updates the Word
# fields (TOC, list of tables, list of figures, page numbers) before exporting.

param(
    [string]$DocxPath = "docs/report/bao-cao.docx",
    [string]$PdfPath  = "docs/report/bao-cao.pdf"
)

$ErrorActionPreference = "Stop"

$docx = [System.IO.Path]::GetFullPath((Join-Path (Get-Location) $DocxPath))
$pdf  = [System.IO.Path]::GetFullPath((Join-Path (Get-Location) $PdfPath))

if (-not (Test-Path $docx)) {
    Write-Host "SKIP: $docx not found."
    exit 0
}

try {
    $word = New-Object -ComObject Word.Application
} catch {
    Write-Host "SKIP: Microsoft Word is not installed; PDF export was not run."
    exit 0
}

$word.Visible = $false
$word.DisplayAlerts = 0

try {
    $doc = $word.Documents.Open($docx, $false, $false)

    # Refresh TOC, list of tables/figures and page fields.
    $doc.Fields.Update() | Out-Null
    foreach ($toc in $doc.TablesOfContents) { $toc.Update() | Out-Null }
    $doc.Repaginate()

    $pages = $doc.ComputeStatistics(2)  # wdStatisticPages
    Write-Host "Pages: $pages"

    # Persist refreshed fields back into the DOCX, then export.
    $doc.Save()
    $doc.ExportAsFixedFormat($pdf, 17)  # wdExportFormatPDF
    Write-Host "Wrote $pdf"
}
finally {
    if ($doc) { $doc.Close($false) | Out-Null }
    $word.Quit() | Out-Null
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
}

exit 0
