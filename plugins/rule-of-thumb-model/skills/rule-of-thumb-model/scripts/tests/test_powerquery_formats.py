"""Exercise post-refresh metadata and format retries without launching Excel."""
import os
from pathlib import Path
import shutil
import subprocess

import pytest


@pytest.mark.parametrize("shell", ["powershell.exe", "pwsh.exe"])
def test_table_format_retry_is_bounded_and_reacquires_the_range(shell):
    exe = shutil.which(shell)
    if not exe:
        pytest.skip("Windows PowerShell or PowerShell 7 not installed")
    worker = Path(__file__).resolve().parents[1] / "lib" / "excel_job.ps1"
    # Use a fake query that counts calls and a different body for every Item request.
    script = r"""
$ErrorActionPreference = 'Stop'
$errors = $null
$tree = [System.Management.Automation.Language.Parser]::ParseFile(
    $env:ROTM_TEST_WORKER, [ref]$null, [ref]$errors)
if ($errors) { throw $errors[0] }
foreach ($name in @('Clean-Address', 'Get-LoadedTableInfo', 'Set-LoadedRangeLook', 'Do-PqAttach')) {
    $helper = $tree.Find({
        param($node)
        $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and
            $node.Name -eq $name
    }, $false)
    if ($null -eq $helper) { throw 'range helper missing' }
    . ([scriptblock]::Create($helper.Extent.Text))
}
$script:addressCalls = 0
$script:rejectAddress = $false
$sheet = [pscustomobject]@{Name = 'raw'}
$range = [pscustomobject]@{}
$range | Add-Member -MemberType ScriptMethod -Name Address -Value {
    $script:addressCalls++
    if ($script:rejectAddress -or $script:addressCalls -lt 3) { throw 'busy reading address' }
    return '$A$1:$B$1'
}
$mock = [pscustomobject]@{ Name = 'orders'; Range = $range; ListRows = @(); ListColumns = @(1,2) }
$info = Get-LoadedTableInfo $sheet $mock
if ($script:addressCalls -ne 3 -or $info.range -ne 'A1:B1' -or $info.rows -ne 0 -or
    $info.columns -ne 2 -or $info.sheet -ne 'raw' -or $info.table_name -ne 'orders') { throw 'wrong table info' }
$script:addressCalls = 0
$script:rejectAddress = $true
try {
    [void](Get-LoadedTableInfo $sheet $mock)
    throw 'permanent read error was swallowed'
} catch {
    if ($_.Exception.Message -notmatch 'busy reading address' -or $script:addressCalls -ne 5) { throw }
}

# Drive the actual attachment path. A busy address read must not repeat Refresh.
$script:wb = [pscustomobject]@{ Queries = @([pscustomobject]@{ Name = 'q'; Formula = 'old' }) }
$script:refreshes = 0
$query = [pscustomobject]@{ BackgroundQuery = $true }
$query | Add-Member -MemberType ScriptMethod -Name Refresh -Value {
    param($background)
    if ($background) { throw 'expected a synchronous query' }
    $script:refreshes++
}
$mock | Add-Member -NotePropertyName QueryTable -NotePropertyValue $query
function Get-Sheet($name) { return $sheet }
function Find-QueryTable($ws, $name) { return $mock }
function Set-QueryTableKeep($qt) {}
function Get-RawFormat($op, $name) { return $null }
$script:rejectAddress = $false
$script:addressCalls = 0
$step = @{}
Do-PqAttach @{sheet='raw'; table_name='orders'; query_name='q'; m_text='new'} $step
if ($script:refreshes -ne 1 -or $script:addressCalls -ne 3 -or $step.range -ne 'A1:B1' -or
    $step.rows -ne 0 -or $step.table -ne 'kept') { throw 'attachment repeated or lost its result' }

$script:reads = 0
$script:writes = 0
$columns = [pscustomobject]@{}
$columns | Add-Member -MemberType ScriptMethod -Name Item -Value {
    param($index)
    $script:reads++
    if ($index -eq 2) { return [pscustomobject]@{ DataBodyRange = $null } }
    return [pscustomobject]@{ DataBodyRange = $script:reads }
}
$table = [pscustomobject]@{ ListColumns = $columns; ListRows = @(); HeaderRowRange = 'header' }
function Apply-Look($range, $request) {
    $script:writes++
    if ($request -eq 'header') {
        if ($range -ne 'header') { throw 'wrong header' }
        return
    }
    if ($range -ne $script:reads) { throw 'stale range' }
    if ($request -eq 'permanent') { throw 'permanent format error' }
    if ($script:writes -lt 3) { throw 'simulated busy table' }
}
if (-not (Set-LoadedRangeLook $table 1 'busy')) { throw 'transient case did not recover' }
if ($script:reads -ne 3 -or $script:writes -ne 3) { throw 'unexpected retry count' }
if (Set-LoadedRangeLook $table 2 'empty') { throw 'empty body was formatted' }
if ($script:writes -ne 3) { throw 'touched empty body' }
if (-not (Set-LoadedRangeLook $table 0 'header')) { throw 'header was skipped' }
$script:writes = 0
try {
    [void](Set-LoadedRangeLook $table 1 'permanent')
    throw 'permanent error was swallowed'
} catch {
    if ($_.Exception.Message -ne 'permanent format error' -or $script:writes -ne 5) { throw }
}
'OK'
"""
    proc = subprocess.run([exe, "-NoProfile", "-NonInteractive", "-Command", script],
                          env=dict(os.environ, ROTM_TEST_WORKER=str(worker)),
                          capture_output=True, timeout=30)
    assert proc.returncode == 0 and proc.stdout.strip() == b"OK", (proc.stderr, proc.stdout)


@pytest.mark.parametrize("shell", ["powershell.exe", "pwsh.exe"])
def test_only_skip_inside_borders_missing_from_the_range(shell):
    exe = shutil.which(shell)
    if not exe:
        pytest.skip("Windows PowerShell or PowerShell 7 not installed")
    worker = Path(__file__).resolve().parents[1] / "lib" / "excel_job.ps1"
    script = r"""
$ErrorActionPreference = 'Stop'
$errors = $null
$tree = [System.Management.Automation.Language.Parser]::ParseFile(
    $env:ROTM_TEST_WORKER, [ref]$null, [ref]$errors)
if ($errors) { throw $errors[0] }
foreach ($name in @('Get-Opt', 'List-Of', 'Apply-Look', 'Set-LoadedRangeLook')) {
    $helper = $tree.Find({
        param($node)
        $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and
            $node.Name -eq $name
    }, $false)
    if ($null -eq $helper) { throw "missing $name" }
    . ([scriptblock]::Create($helper.Extent.Text))
}
function Start-Sleep([int]$Milliseconds) { $script:delays++ }
$borders = [pscustomobject]@{}
$borders | Add-Member -MemberType ScriptMethod -Name Item -Value {
    param($index)
    if ($index -eq $script:inside) {
        $script:attempts++
        if ($script:attempts -le $script:busy) { throw 'busy inside border' }
        return $script:line
    }
    $script:edges++
    return [pscustomobject]@{LineStyle=0; Weight=0}
}
$columns = [pscustomobject]@{}
$columns | Add-Member -MemberType ScriptMethod -Name Item -Value {
    param($index)
    return [pscustomobject]@{DataBodyRange = $script:body}
}
$table = [pscustomobject]@{ListColumns=$columns}
foreach ($insideIndex in @(11,12)) {
    $script:inside = $insideIndex
    $edge = if ($insideIndex -eq 11) { 7 } else { 9 }
    $look = @{border=@{side=@{indices=@($edge, $insideIndex);line=1;weight=2;color=$null}}}
    foreach ($size in @(2, 1)) {
        $rows = if ($insideIndex -eq 12) { $size } else { 1 }
        $width = if ($insideIndex -eq 11) { $size } else { 1 }
        $script:body = [pscustomobject]@{Borders=$borders; Rows=@{Count=$rows}; Columns=@{Count=$width}}
        foreach ($busyCount in @(2, 5)) {
            $script:busy = $busyCount
            $script:line = [pscustomobject]@{LineStyle=0; Weight=0}
            $script:attempts = 0
            $script:delays = 0
            $script:edges = 0
            $failed = $false
            try {
                if (-not (Set-LoadedRangeLook $table 1 $look)) { throw 'range skipped' }
            } catch {
                if ($_.Exception.Message -notmatch 'busy inside border') { throw }
                $failed = $true
            }
            if ($size -eq 1) {
                if ($failed -or $script:attempts -or $script:delays -or $script:edges -ne 1) {
                    throw 'unavailable inside border was accessed'
                }
            } elseif ($busyCount -eq 2) {
                if ($failed -or $script:attempts -ne 3 -or $script:delays -ne 2 -or
                    $script:line.LineStyle -ne 1 -or $script:line.Weight -ne 2) {
                    throw 'transient inside border failure was not retried'
                }
            } elseif (-not $failed -or $script:attempts -ne 5 -or $script:delays -ne 4) {
                throw 'permanent inside border failure was hidden'
            }
        }
    }
}
'OK'
"""
    proc = subprocess.run([exe, "-NoProfile", "-NonInteractive", "-Command", script],
                          env=dict(os.environ, ROTM_TEST_WORKER=str(worker)),
                          capture_output=True, timeout=30)
    assert proc.returncode == 0 and proc.stdout.strip() == b"OK", (proc.stderr, proc.stdout)


@pytest.mark.excel
def test_style_mixed_areas_keeps_interior_borders_on_the_saved_workbook(tmp_path):
    from openpyxl import Workbook, load_workbook
    from lib import excel

    src = tmp_path / "areas.xlsx"
    out = tmp_path / "styled.xlsx"
    book = Workbook()
    book.active.title = "groups"
    ws = book.active
    addresses = ["A1", "C3:D5", "G3:J3", "L3:L6"]
    cells = ["A1", "C3", "C4", "C5", "D3", "D4", "D5", "G3", "H3", "I3", "J3", "L3", "L4", "L5", "L6"]
    for name in cells + ["B2"]:
        ws[name] = name
    book.save(src)
    book.close()
    op = {"op": "style", "sheet": "groups", "ranges": addresses, "border": {"all": "thin"}}
    result = excel.apply_edits(src, [op], out=out)
    assert result.ok, result.errors
    saved = load_workbook(out)
    try:
        table = saved["groups"]
        for name in cells:
            assert table[name].value == name
            border = table[name].border
            for edge in ("left", "right", "top", "bottom"):
                assert getattr(border, edge).style == "thin", (name, edge)
        assert table["B2"].value == "B2" and not table["B2"].has_style
    finally:
        saved.close()


@pytest.mark.parametrize("shell", ["powershell.exe", "pwsh.exe"])
def test_sheet_lookup_retries_incomplete_reads_only(shell):
    exe = shutil.which(shell)
    if not exe:
        pytest.skip("Windows PowerShell or PowerShell 7 not installed")
    worker = Path(__file__).resolve().parents[1] / "lib" / "excel_job.ps1"
    script = r"""
$ErrorActionPreference = 'Stop'
$errors = $null
$tree = [System.Management.Automation.Language.Parser]::ParseFile(
    $env:ROTM_TEST_WORKER, [ref]$null, [ref]$errors)
if ($errors) { throw $errors[0] }
$helper = $tree.Find({
    param($node)
    $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and
        $node.Name -eq 'Get-Sheet'
}, $false)
. ([scriptblock]::Create($helper.Extent.Text))
function Start-Sleep([int]$Milliseconds) { $script:delays++ }
$script:wb = [pscustomobject]@{}
$script:wb | Add-Member -MemberType ScriptProperty -Name Worksheets -Value {
    $script:reads++
    if ($script:reads -le $script:busy) {
        if ($script:mode -eq 'empty') { return }
        if ($script:mode -eq 'unnamed') { return @([pscustomobject]@{Name='other'}, $null) }
        throw 'busy reading worksheets'
    }
    return @([pscustomobject]@{Name='first'}, [pscustomobject]@{Name='raw_sales'})
}
foreach ($mode in @('empty', 'unnamed', 'busy')) {
    $script:reads = 0
    $script:delays = 0
    $script:busy = 2
    $found = Get-Sheet 'raw_sales'
    if ($found.Name -ne 'raw_sales' -or $script:reads -ne 3 -or $script:delays -ne 2) {
        throw 'incomplete worksheet read was not retried'
    }
}
$script:reads = 0
$script:delays = 0
$script:busy = 0
try {
    [void](Get-Sheet 'absent')
    throw 'missing worksheet accepted'
} catch {
    if ($_.Exception.Message -notmatch 'no worksheet named' -or $script:reads -ne 1 -or $script:delays) { throw }
}
$script:mode = 'empty'
$script:busy = 10
$script:reads = 0
$script:delays = 0
try {
    [void](Get-Sheet 'raw_sales')
    throw 'unavailable worksheet accepted'
} catch {
    if ($_.Exception.Message -notmatch 'worksheet list' -or $script:reads -ne 5 -or $script:delays -ne 4) { throw }
}
'OK'
"""
    proc = subprocess.run([exe, "-NoProfile", "-NonInteractive", "-Command", script],
                          env=dict(os.environ, ROTM_TEST_WORKER=str(worker)),
                          capture_output=True, timeout=30)
    assert proc.returncode == 0 and proc.stdout.strip() == b"OK", (proc.stderr, proc.stdout)
