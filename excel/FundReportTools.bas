Attribute VB_Name = "FundReportTools"
Option Explicit

' Fund report tools for reports/fund/latest.xlsx (save it as .xlsm, then File > Import this module).
'
'   RunReleaseChecks  re-checks the workbook's own numbers and writes the result to a "Release log" sheet
'   ExportClientPack  saves Summary, Attribution and Compliance as one PDF, only if today's checks passed
'   RefreshData       refreshes every Power Query connection in the workbook
'   AutomatedRelease  refresh, checks and export with no message boxes (for scheduled or scripted runs)
'
' The idea is the same as in the Python pipeline: nothing goes to a client until the controls pass,
' and there is a record of who checked it and when.

Public Sub RunReleaseChecks()
    DoReleaseChecks False
End Sub

Public Sub ExportClientPack()
    DoExport False
End Sub

Public Sub AutomatedRelease()
    ThisWorkbook.RefreshAll
    Application.CalculateFull
    DoReleaseChecks True
    DoExport True
End Sub

Private Sub DoReleaseChecks(quiet As Boolean)
    Dim ws As Worksheet, r As Long, lastRow As Long
    Dim problems As New Collection
    Dim side As Variant, total As Double, breaches As Long

    Application.CalculateFull

    ' 1. Attribution effects must add up to the active return (the check cell must be zero)
    Set ws = ThisWorkbook.Worksheets("Attribution")
    r = FindRow(ws, 1, "Check: total effect")
    If r = 0 Then
        problems.Add "Attribution check row not found"
    ElseIf Abs(ws.Cells(r, 9).Value) > 0.0000000001 Then
        problems.Add "Attribution effects do not add up to the active return (gap " & ws.Cells(r, 9).Value & ")"
    End If

    ' 2. Current weights must add up to 100% for the fund and for the benchmark
    Set ws = ThisWorkbook.Worksheets("Holdings")
    lastRow = ws.Cells(ws.Rows.Count, 1).End(xlUp).Row
    For Each side In Array("portfolio", "benchmark")
        total = Application.WorksheetFunction.SumIf(ws.Range("A4:A" & lastRow), side, ws.Range("F4:F" & lastRow))
        If Abs(total - 1) > 0.000001 Then problems.Add side & " weights add up to " & Format(total, "0.0000%")
    Next side

    ' 3. No data-quality control may have failed
    Set ws = ThisWorkbook.Worksheets("Data quality & lineage")
    r = 4
    Do While ws.Cells(r, 1).Value <> ""
        If ws.Cells(r, 2).Value = "FAIL" Then problems.Add "Control failed: " & ws.Cells(r, 1).Value
        r = r + 1
    Loop

    ' 4. Limit breaches don't block the report, but they must be counted and reported
    Set ws = ThisWorkbook.Worksheets("Compliance")
    r = 4
    Do While ws.Cells(r, 2).Value <> ""
        If ws.Cells(r, 7).Value = "BREACH" Then breaches = breaches + 1
        r = r + 1
    Loop

    LogResult problems, breaches
    If quiet Then Exit Sub
    If problems.Count = 0 Then
        MsgBox "All release checks passed." & IIf(breaches > 0, vbCrLf & breaches & " limit breach(es) must be reported to the client.", ""), _
               vbInformation, "Release checks"
    Else
        MsgBox problems.Count & " problem(s) found. See the Release log sheet before sending anything.", vbExclamation, "Release checks"
    End If
End Sub

Private Sub DoExport(quiet As Boolean)
    Dim ws As Worksheet, r As Long, folder As String, path As String

    On Error Resume Next
    Set ws = ThisWorkbook.Worksheets("Release log")
    On Error GoTo 0
    If ws Is Nothing Then
        If Not quiet Then MsgBox "Run the release checks first.", vbExclamation, "Export"
        Exit Sub
    End If
    r = ws.Cells(ws.Rows.Count, 1).End(xlUp).Row
    If r < 2 Then
        If Not quiet Then MsgBox "Run the release checks first.", vbExclamation, "Export"
        Exit Sub
    End If
    If ws.Cells(r, 3).Value <> "PASS" Or Int(ws.Cells(r, 1).Value) <> Date Then
        If Not quiet Then MsgBox "The last release check did not pass today. Run it again before exporting.", vbExclamation, "Export"
        Exit Sub
    End If

    folder = ThisWorkbook.Path
    If folder = "" Or Left$(folder, 4) = "http" Then folder = Environ$("USERPROFILE") & "\Downloads"   ' OneDrive or unsaved
    path = folder & Application.PathSeparator & "Fund report " & Format(Date, "yyyy-mm-dd") & ".pdf"

    ThisWorkbook.Worksheets(Array("Summary", "Attribution", "Compliance")).Select
    ActiveSheet.ExportAsFixedFormat Type:=xlTypePDF, Filename:=path, Quality:=xlQualityStandard, OpenAfterPublish:=Not quiet
    ThisWorkbook.Worksheets("Summary").Select
    If Not quiet Then MsgBox "Saved " & path, vbInformation, "Export"
End Sub

Public Sub RefreshData()
    ThisWorkbook.RefreshAll
    Application.CalculateFull
    MsgBox "Power Query tables refreshed. Run the release checks again before exporting.", vbInformation, "Refresh"
End Sub

Private Function FindRow(ws As Worksheet, col As Long, startsWith As String) As Long
    Dim r As Long, lastRow As Long
    lastRow = ws.Cells(ws.Rows.Count, col).End(xlUp).Row
    For r = 1 To lastRow
        If Left$(CStr(ws.Cells(r, col).Value), Len(startsWith)) = startsWith Then
            FindRow = r
            Exit Function
        End If
    Next r
End Function

Private Sub LogResult(problems As Collection, breaches As Long)
    Dim ws As Worksheet, r As Long, i As Long, msg As String

    On Error Resume Next
    Set ws = ThisWorkbook.Worksheets("Release log")
    On Error GoTo 0
    If ws Is Nothing Then
        Set ws = ThisWorkbook.Worksheets.Add(After:=ThisWorkbook.Worksheets(ThisWorkbook.Worksheets.Count))
        ws.Name = "Release log"
        ws.Range("A1:E1").Value = Array("Checked at", "Checked by", "Result", "Limit breaches", "Problems")
        ws.Range("A1:E1").Font.Bold = True
    End If

    For i = 1 To problems.Count
        If i > 1 Then msg = msg & "; "
        msg = msg & problems(i)
    Next i

    r = ws.Cells(ws.Rows.Count, 1).End(xlUp).Row + 1
    ws.Cells(r, 1).Value = Now
    ws.Cells(r, 1).NumberFormat = "yyyy-mm-dd hh:mm"
    ws.Cells(r, 2).Value = Application.UserName
    ws.Cells(r, 3).Value = IIf(problems.Count = 0, "PASS", "FAIL")
    ws.Cells(r, 4).Value = breaches
    ws.Cells(r, 5).Value = msg
    ws.Columns("A:E").AutoFit
End Sub
