# Builds "Fund report.xlsm" from the pipeline's latest.xlsx:
#   1. imports the VBA module (release checks, release log, guarded PDF export)
#   2. adds Power Query connections that load the gold tables straight from GitHub
#   3. runs the release checks and exports the client PDF, then saves the macro-enabled workbook
# Run:  powershell -ExecutionPolicy Bypass -File "build-workbook.ps1"   (from the folder holding the files)

$ErrorActionPreference = 'Stop'
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$src = Join-Path $dir 'Fund report.xlsx'
$bas = Join-Path $dir 'FundReportTools.bas'
$out = Join-Path $dir 'Fund report.xlsm'
$base = 'https://raw.githubusercontent.com/sihlangu-mthembu/sa-macro-brief/main/reports/fund/data/'

# Excel only lets code import a VBA module while "Trust access to the VBA project object model" is on.
# Turn it on for this run and put it back as it was at the end.
$key = 'HKCU:\Software\Microsoft\Office\16.0\Excel\Security'
if (-not (Test-Path $key)) { New-Item -Path $key | Out-Null }
$old = (Get-ItemProperty -Path $key -Name AccessVBOM -ErrorAction SilentlyContinue).AccessVBOM
Set-ItemProperty -Path $key -Name AccessVBOM -Value 1 -Type DWord

$xl = $null
try {
    $xl = New-Object -ComObject Excel.Application
    $xl.Visible = $false
    $xl.DisplayAlerts = $false
    if (Test-Path $out) { Remove-Item $out }
    $wb = $xl.Workbooks.Open($src)

    Write-Host 'Importing the VBA module...'
    $wb.VBProject.VBComponents.Import($bas) | Out-Null

    Write-Host 'Adding Power Query connections to the gold tables on GitHub...'
    $tables = [ordered]@{
        'gold_performance'         = 'PQ Performance'
        'gold_returns_monthly'     = 'PQ Monthly returns'
        'gold_attribution_monthly' = 'PQ Attribution'
        'gold_compliance_latest'   = 'PQ Compliance'
        'dq_results'               = 'PQ Data quality'
    }
    foreach ($t in $tables.Keys) {
        $m = "let`n    Source = Csv.Document(Web.Contents(""$base$t.csv""), [Delimiter="","", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),`n" +
             "    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true])`nin`n    Promoted"
        $wb.Queries.Add($t, $m) | Out-Null
        $ws = $wb.Worksheets.Add([Type]::Missing, $wb.Worksheets.Item($wb.Worksheets.Count))
        $ws.Name = $tables[$t]
        $conn = "OLEDB;Provider=Microsoft.Mashup.OleDb.1;Data Source=`$Workbook`$;Location=$t;Extended Properties="""""
        $lo = $ws.ListObjects.Add(0, $conn, [Type]::Missing, 1, $ws.Range('A1'))
        $lo.Name = $t
        $lo.QueryTable.CommandType = 2          # xlCmdSql
        $lo.QueryTable.CommandText = "SELECT * FROM [$t]"
        $lo.QueryTable.BackgroundQuery = $false
        $lo.QueryTable.Refresh($false) | Out-Null
        Write-Host ("  {0,-26} {1,4} rows" -f $t, $lo.ListRows.Count)
    }
    $wb.Worksheets.Item('Summary').Activate()

    Write-Host 'Saving as a macro-enabled workbook...'
    $wb.SaveAs($out, 52)                       # 52 = xlOpenXMLWorkbookMacroEnabled

    Write-Host 'Running the release checks and exporting the client PDF...'
    $xl.Run("'Fund report.xlsm'!FundReportTools.AutomatedRelease")
    $log = $wb.Worksheets.Item('Release log')
    $r = $log.Cells($log.Rows.Count, 1).End(-4162).Row     # xlUp
    Write-Host ("  Result: {0}   limit breaches: {1}   problems: {2}" -f $log.Cells($r, 3).Text, $log.Cells($r, 4).Text, $log.Cells($r, 5).Text)
    $wb.Save()
    $wb.Close($false)
    Write-Host "Done: $out"
}
finally {
    if ($xl) { $xl.Quit(); [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($xl) }
    if ($null -eq $old) { Remove-ItemProperty -Path $key -Name AccessVBOM -ErrorAction SilentlyContinue }
    else { Set-ItemProperty -Path $key -Name AccessVBOM -Value $old -Type DWord }
}
