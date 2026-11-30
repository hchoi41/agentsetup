[CmdletBinding()]
param(
  [string]$WorkspaceRoot,
  [switch]$DryRun,
  [switch]$CopyOnly,
  [switch]$AdoptMappedDestinations
)
$ErrorActionPreference = 'Stop'

if (-not $WorkspaceRoot) {
  $scriptDir = $PSScriptRoot
  if (-not $scriptDir -and $MyInvocation.MyCommand.Path) {
    $scriptDir = Split-Path $MyInvocation.MyCommand.Path -Parent
  }
  $WorkspaceRoot = if ($scriptDir) { Split-Path $scriptDir -Parent } else { (Get-Location).Path }
}

function Get-NormalizedPath([string]$path) {
  [IO.Path]::GetFullPath($path)
}

function Write-Utf8NoBom([string]$path, [string]$content) {
  $dir = [IO.Path]::GetDirectoryName($path)
  if ($dir) { [void][IO.Directory]::CreateDirectory($dir) }
  [IO.File]::WriteAllText($path, $content, [Text.UTF8Encoding]::new($false))
}

function Test-Within([string]$path, [string]$root) {
  $p = (Get-NormalizedPath $path).TrimEnd('\','/')
  $r = (Get-NormalizedPath $root).TrimEnd('\','/')
  $p.Equals($r, [StringComparison]::OrdinalIgnoreCase) -or
    $p.StartsWith($r + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)
}

function Test-Overlap([string]$a, [string]$b) {
  (Test-Within $a $b) -or (Test-Within $b $a)
}

function Get-ExistingItem([string]$path) {
  try { Get-Item -LiteralPath $path -Force -ErrorAction Stop }
  catch [System.Management.Automation.ItemNotFoundException] { return }
}

function Assert-SafeItem($item, [switch]$CloudSource) {
  # Neither Windows PowerShell 5.1 nor PS7 exposes the numeric tag through Get-Item.
  # LinkType or a populated Target identifies links (including hard links). An ordinary
  # OneDrive placeholder can have ReparsePoint with neither property populated.
  # Keep the hub's stricter guard against *any* reparse point on hub paths.
  if ($item.LinkType -or $item.Target -or
      (-not $CloudSource -and ($item.Attributes -band [IO.FileAttributes]::ReparsePoint))) {
    throw "Link or reparse point in adapter path: $($item.FullName)"
  }
}

function Assert-NoReparseChain([string]$path, [switch]$CloudSource) {
  $current = Get-NormalizedPath $path
  while ($current) {
    $item = Get-ExistingItem $current
    if ($item) { Assert-SafeItem $item -CloudSource:$CloudSource }
    $current = [IO.Path]::GetDirectoryName($current)
  }
}

function Resolve-AdapterPath([string]$relative) {
  if (-not $relative -or [IO.Path]::IsPathRooted($relative) -or
      $relative -match '(^|[\\/])\.\.([\\/]|$)|:') {
    throw 'Adapter paths must be relative and inside the workspace.'
  }
  $absolute = Get-NormalizedPath (Join-Path $WorkspaceRoot $relative)
  if ($absolute.TrimEnd('\','/') -eq $WorkspaceRoot.TrimEnd('\','/') -or
      -not (Test-Within $absolute $WorkspaceRoot)) {
    throw 'Adapter path escapes the workspace.'
  }
  $absolute
}

function Assert-MapPathComponent([string]$value) {
  # Reject Win32 aliases (trailing dots/spaces, device names and alternate streams).
  if (-not $value -or $value -match '[<>:"/\\|?*\x00-\x1f]|[. ]$' -or
      $value -match '^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(\.|$)') {
    throw "Invalid source-map path component '$value'."
  }
}

function Get-TreeEntries([string]$dir, [switch]$CloudSource) {
  # Walk one level at a time so a child link is checked before any descent.
  foreach ($item in (Get-ChildItem -LiteralPath $dir -Force -ErrorAction Stop)) {
    if ($CloudSource -and (($item.PSIsContainer -and $item.Name -ieq '__pycache__') -or
        (-not $item.PSIsContainer -and $item.Name -like '*.bak_*'))) { continue }
    Assert-SafeItem $item -CloudSource:$CloudSource
    $item
    if ($item.PSIsContainer) { Get-TreeEntries $item.FullName -CloudSource:$CloudSource }
  }
}

function Get-RelativeEntries([string]$dir, [switch]$CloudSource) {
  $prefixLength = $dir.TrimEnd('\','/').Length + 1
  foreach ($item in (Get-TreeEntries $dir -CloudSource:$CloudSource)) {
    [pscustomobject]@{
      Relative = $item.FullName.Substring($prefixLength)
      Source = $item.FullName
      Directory = $item.PSIsContainer
    }
  }
}

function New-MapRow($name, $source, $dest, $status, $definition, $text, [switch]$IsAlias) {
  [pscustomobject]@{
    Skill = $name
    Source = $source
    Destination = $dest
    Status = $status
    Definition = $definition
    Text = $text
    IsAlias = [bool]$IsAlias
    Entries = @()
    Exists = $false
    Current = $false
    Backup = $null
  }
}

function Read-SourceMap([hashtable]$retiredAliases) {
  $encoding = [Text.UTF8Encoding]::new($false, $true)
  $lines = @([IO.File]::ReadAllLines($mapPath, $encoding) |
    Where-Object { $_.Trim() -and -not $_.TrimStart().StartsWith('#') })
  $originalHeader = 'skill,source,destination,status'
  if (-not $lines.Count -or $lines[0] -cnotin @($originalHeader, "$originalHeader,aliases")) {
    throw "Expected '$originalHeader' with an optional ',aliases' in '$mapPath'."
  }
  $columns = $lines[0].Split(',')
  $separators = $columns.Count - 1

  $seenNames = @{}
  $seenAliases = @{}
  $seenDestinations = @{}
  $field = '(?:"(?:[^"]|"")*"|[^",]*)'
  for ($i = 1; $i -lt $lines.Count; $i++) {
    $line = $lines[$i]
    if ($line -notmatch "^(?:$field,){$separators}$field$") {
      throw "Invalid $($columns.Count)-column map row: $line"
    }
    $row = $line | ConvertFrom-Csv -Header $columns
    $name = ([string]$row.skill).Trim()
    $status = ([string]$row.status).Trim()
    Assert-MapPathComponent $name
    if ($status -cnotin @('active','transition','retired')) { throw "Unknown status '$status' for '$name'." }
    if ($seenNames.ContainsKey($name)) { throw "Duplicate source-map skill '$name'." }

    $relative = ([string]$row.destination).Trim()
    $dest = (Resolve-AdapterPath $relative).TrimEnd('\','/')
    foreach ($part in ($relative -split '[\\/]')) {
      if ($part -and $part -ne '.') { Assert-MapPathComponent $part }
    }
    if ($seenDestinations.ContainsKey($dest)) { throw "Duplicate source-map destination '$dest'." }
    $seenDestinations[$dest] = $true
    if ($seenAliases.ContainsKey($name)) { throw "Alias '$name' conflicts with a mapped skill." }
    $seenNames[$name] = $true
    if (Test-Overlap $dest $skillsDir) {
      if ([IO.Path]::GetDirectoryName($dest) -ine $skillsDir -or
          [IO.Path]::GetFileName($dest) -ine $name) {
        throw "A destination in canonical skills must be the skill's own folder: $dest"
      }
      if ($name -match $backupNamePattern) { throw "Reserved adoption backup name '$name'." }
    }
    Assert-NoReparseChain $dest

    $expanded = [Environment]::ExpandEnvironmentVariables(([string]$row.source).Trim())
    if ($expanded -notmatch '^(?:[A-Za-z]:[\\/]|[\\/]{2}[^\\/]+[\\/][^\\/]+)' -or
        $expanded -match '^[\\/]{2}[?.][\\/]') {
      throw "Source for '$name' must expand to an absolute filesystem path: $expanded"
    }
    $source = Get-NormalizedPath $expanded
    $source = ([IO.DirectoryInfo]::new($source)).FullName
    $definition = Join-Path $source 'SKILL.md'
    Assert-NoReparseChain $definition -CloudSource
    if (-not [IO.Directory]::Exists($source) -or -not [IO.File]::Exists($definition)) {
      throw "Missing source folder or SKILL.md for '$name': $source"
    }

    $raw = [IO.File]::ReadAllText($definition, $encoding)
    $header = [regex]::Match($raw, '(?ms)\A---[ \t]*(?<nl>\r?\n)(?<yaml>.*?)^---[ \t]*(?<end>\r?\n|\z)')
    if (-not $header.Success) { throw "Missing SKILL.md frontmatter delimiters: $definition" }
    $names = [regex]::Matches($header.Groups['yaml'].Value,
      '(?m)^name:[ \t]*(?:"(?<n>[^"\r\n]+)"|''(?<n>[^''\r\n]+)''|(?<n>[^#\r\n]+?))[ \t]*(?:[ \t]+#[^\r\n]*)?\r?$')
    if ($names.Count -ne 1 -or $names[0].Groups['n'].Value.Trim() -cne $name) {
      throw "Map skill '$name' must equal the frontmatter name in '$definition'."
    }

    $notice = "<!-- generated from $source by scripts/sync_agent_adapters.ps1; do not edit here, edit the source -->"
    $newline = $header.Groups['end'].Value
    if ($newline) {
      $generated = $raw.Insert($header.Length, $notice + $newline)
    } else {
      $generated = $raw + $header.Groups['nl'].Value + $notice
    }

    New-MapRow $name $source $dest $status $definition $generated

    if ($columns.Count -eq 4 -or [string]::IsNullOrWhiteSpace($row.aliases)) { continue }
    foreach ($token in $row.aliases.Split(';')) {
      $oldName = $token.Trim()
      if ($status -eq 'retired') {
        $retiredAliases[$oldName] = $true
        continue
      }
      Assert-MapPathComponent $oldName
      if ($oldName.Length -gt 255 -or $oldName -match '^(CONIN\$|CONOUT\$|(?:COM|LPT)[\u00b9\u00b2\u00b3])(\.|$)') {
        throw "Invalid alias folder name '$oldName'."
      }
      if ($oldName -match $backupNamePattern) { throw "Reserved adoption backup name '$oldName'." }
      $aliasDest = Get-NormalizedPath (Join-Path $skillsDir $oldName)
      if ($seenDestinations.ContainsKey($aliasDest)) { throw "Duplicate source-map destination '$aliasDest'." }
      if ($seenNames.ContainsKey($oldName)) { throw "Alias '$oldName' conflicts with a mapped skill." }
      if ($seenAliases.ContainsKey($oldName)) { throw "Duplicate source-map alias '$oldName'." }
      $seenAliases[$oldName] = $true
      $seenDestinations[$aliasDest] = $true
      Assert-NoReparseChain $aliasDest
      $aliasText = @(
        '---'
        "name: $oldName"
        "description: `"Alias of $name. The old name still works and hands over to $name.`""
        '---'
        "<!-- generated from $mapPath by scripts/sync_agent_adapters.ps1; do not edit here, edit the source -->"
        ''
        ('Invoke the `{0}` skill and follow it exactly with the same inputs (on agents without a skill tool, read `../{0}/SKILL.md` and follow it exactly with the same inputs).' -f $name)
        ''
      ) -join "`n"
      New-MapRow $oldName $mapPath $aliasDest $status $mapPath $aliasText -IsAlias
    }
  }
}

function Open-EntryStream($entry, $row) {
  # A mapped definition uses the generated text. Other mapped files keep their
  # bytes except for BOM handling. A native directory copy uses exact hub bytes.
  if ($row -and $entry.Source -ieq $row.Definition) {
    return ,([IO.MemoryStream]::new([Text.Encoding]::UTF8.GetBytes($row.Text)))
  }

  $stream = [IO.File]::OpenRead($entry.Source)
  try {
    if (-not $row) { return ,$stream }
    $prefix = New-Object byte[] 4
    $n = $stream.Read($prefix, 0, 4)
    $unicode = ($n -ge 2 -and (($prefix[0] -eq 255 -and $prefix[1] -eq 254) -or
      ($prefix[0] -eq 254 -and $prefix[1] -eq 255))) -or
      ($n -eq 4 -and $prefix[0] -eq 0 -and $prefix[1] -eq 0 -and
       $prefix[2] -eq 254 -and $prefix[3] -eq 255)
    if ($unicode) {
      $stream.Dispose()
      $text = [IO.File]::ReadAllText($entry.Source)
      return ,([IO.MemoryStream]::new([Text.Encoding]::UTF8.GetBytes($text)))
    }
    $stream.Position = 0
    if ($n -ge 3 -and $prefix[0] -eq 239 -and $prefix[1] -eq 187 -and $prefix[2] -eq 191) {
      $stream.Position = 3
    }
    return ,$stream
  } catch {
    $stream.Dispose()
    throw
  }
}

function Test-StreamMatchesFile([IO.Stream]$expected, [string]$path) {
  # This function consumes and closes the expected stream.
  try {
    if (-not [IO.File]::Exists($path)) { return $false }
    $actual = [IO.File]::OpenRead($path)
    try {
      if ($actual.Length -ne ($expected.Length - $expected.Position)) { return $false }
      $sha = [Security.Cryptography.SHA256]::Create()
      try {
        $a = [Convert]::ToBase64String($sha.ComputeHash($expected))
        $b = [Convert]::ToBase64String($sha.ComputeHash($actual))
        return $a -ceq $b
      } finally { $sha.Dispose() }
    } finally { $actual.Dispose() }
  } finally { $expected.Dispose() }
}

function Test-TextMatchesFile([string]$text, [string]$path) {
  Test-StreamMatchesFile ([IO.MemoryStream]::new([Text.Encoding]::UTF8.GetBytes($text))) $path
}

function Test-TreeMatches([string]$dest, $entries, [int]$actualCount, $row) {
  if ($actualCount -ne $entries.Count) { return $false }
  foreach ($entry in $entries) {
    $path = Join-Path $dest $entry.Relative
    if ($entry.Directory) {
      if (-not [IO.Directory]::Exists($path)) { return $false }
    } elseif (-not (Test-StreamMatchesFile (Open-EntryStream $entry $row) $path)) {
      return $false
    }
  }
  return $true
}

function New-MapFileEntry([string]$path, [string]$source) {
  [pscustomobject][ordered]@{ path = $path; target = $mapTarget; mode = 'generate'; source = $source }
}

function Save-Ledger($entries) {
  $sorted = @($entries | Sort-Object path)
  $json = $sorted | ConvertTo-Json -Depth 5
  if ($reuseUnchanged -and (Test-TextMatchesFile $json $ledgerPath)) { return }
  if (-not $hasMap) {
    Write-Utf8NoBom $ledgerPath $json
    return
  }
  $temp = "$ledgerPath.$([guid]::NewGuid().ToString('N'))"
  $previous = "$temp.previous"
  try {
    Write-Utf8NoBom $temp $json
    if ([IO.File]::Exists($ledgerPath)) {
      [IO.File]::Replace($temp, $ledgerPath, $previous)
    } else {
      [IO.File]::Move($temp, $ledgerPath)
    }
  } finally {
    foreach ($file in @($temp, $previous)) {
      if ([IO.File]::Exists($file)) { Remove-Item -LiteralPath $file -Force -ErrorAction Continue }
    }
  }
}

function Install-MappedSkills($rows) {
  $active = @($rows | Where-Object { $_.Status -ne 'retired' })
  if (-not $active.Count) { return }
  $work = Join-Path ([IO.Path]::GetDirectoryName($ledgerPath)) ('.adapter-sync-' + [guid]::NewGuid().ToString('N'))
  $swaps = New-Object System.Collections.Generic.List[object]
  $keepWork = $false
  try {
    for ($i = 0; $i -lt $active.Count; $i++) {
      $row = $active[$i]
      if (-not $DryRun) {
        foreach ($entry in $row.Entries) {
          if (-not $entry.Directory) {
            $newLedger.Add((New-MapFileEntry (Join-Path $row.Destination $entry.Relative) $entry.Source))
          }
        }
      }
      if ($row.Current) { continue }

      $build = Join-Path $work "new-$i"
      $previous = if ($row.Backup) { $row.Backup } else { Join-Path $work "old-$i" }
      $swaps.Add([pscustomobject]@{
        Row = $row; Build = $build; Previous = $previous; Saved = $false; Installed = $false
      })
      if ($DryRun) {
        if ($row.Backup) { $plan.Add("ADOPT: $($row.Destination) -> $($row.Backup)") }
        if (-not $row.IsAlias) { $plan.Add("MIRROR: $($row.Source) -> $($row.Destination)") }
      } else {
        [void][IO.Directory]::CreateDirectory($build)
      }
      foreach ($entry in $row.Entries) {
        $path = Join-Path $row.Destination $entry.Relative
        $stagePath = Join-Path $build $entry.Relative
        if ($entry.Directory) {
          if (-not $DryRun) { [void][IO.Directory]::CreateDirectory($stagePath) }
          continue
        }
        if ($DryRun) {
          if ($row.IsAlias) { $plan.Add("WRITE: $path") }
          else { $plan.Add("COPY: $($entry.Source) -> $path") }
          continue
        }
        $stream = Open-EntryStream $entry $row
        try {
          $out = [IO.File]::Create($stagePath)
          try { $stream.CopyTo($out) } finally { $out.Dispose() }
        } finally { $stream.Dispose() }
      }
    }
    if ($DryRun -or -not $swaps.Count) { return }

    # All copies are staged before moving even the first hand-authored directory.
    foreach ($swap in $swaps) {
      $dest = $swap.Row.Destination
      [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dest))
      if ($swap.Row.Exists) {
        [IO.Directory]::Move($dest, $swap.Previous)
        $swap.Saved = $true
      }
      [IO.Directory]::Move($swap.Build, $dest)
      $swap.Installed = $true
    }
    # Establish canonical ownership before adapter work, which can fail independently.
    Save-Ledger (@($oldAdapters) + $newLedger.ToArray())
  } catch {
    $installError = $_
    try {
      for ($i = $swaps.Count - 1; $i -ge 0; $i--) {
        $swap = $swaps[$i]
        if ($swap.Installed) { [IO.Directory]::Move($swap.Row.Destination, $swap.Build) }
        if ($swap.Saved) { [IO.Directory]::Move($swap.Previous, $swap.Row.Destination) }
      }
    } catch {
      $keepWork = $true
      throw "Map installation failed ($installError). Rollback also failed ($_). Recovery files: $work"
    }
    throw $installError
  } finally {
    if (-not $DryRun -and -not $keepWork -and [IO.Directory]::Exists($work)) {
      Remove-Item -LiteralPath $work -Recurse -Force
    }
  }
}

function Remove-Generated([string]$path) {
  # Delete a junction itself, including a dangling one. Never recurse into its target.
  $item = Get-Item -LiteralPath $path -Force -ErrorAction SilentlyContinue
  if ($item) {
    if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
      if ($item.PSIsContainer) { [IO.Directory]::Delete($item.FullName, $false) }
      else { [IO.File]::Delete($item.FullName) }
    } else {
      Remove-Item -LiteralPath $item.FullName -Recurse -Force
    }
    return
  }
  try { [IO.Directory]::Delete($path, $false) } catch {}
}

function Get-SkillMeta($skillDir) {
  if ($mappedText.ContainsKey($skillDir.FullName)) {
    # Also supplies the first dry-run's input, when the canonical folder does not exist yet.
    $raw = $mappedText[$skillDir.FullName]
  } else {
    $raw = Get-Content -LiteralPath (Join-Path $skillDir.FullName 'SKILL.md') -Raw
  }
  $name = $skillDir.Name
  $desc = ''
  if ($raw -match '(?m)^name:\s*(.+?)\s*$') { $name = $Matches[1].Trim().Trim('"') }
  if ($raw -match '(?m)^description:\s*(.+?)\s*$') { $desc = $Matches[1].Trim().Trim('"') }
  $body = $raw -replace '(?s)^---.*?---\s*',''
  [pscustomobject]@{ name = $name; description = $desc; body = $body; raw = $raw }
}

function Add-LedgerEntry([string]$path, [string]$target, [string]$mode, [switch]$JunctionFallback) {
  $entry = [ordered]@{ path = (Get-NormalizedPath $path); target = $target; mode = $mode }
  if ($JunctionFallback) { $entry['junctionFallback'] = $true }
  $newLedger.Add([pscustomobject]$entry)
}

function Test-LedgerOwned([string]$path) {
  $oldAdaptersByPath.ContainsKey((Get-NormalizedPath $path))
}

function Set-Generated($path, $content, $target) {
  if ((Test-Path -LiteralPath $path) -and -not (Test-LedgerOwned $path)) {
    $plan.Add("SKIP (hand-authored, not in ledger): $path")
    return
  }
  $plannedPaths.Add((Get-NormalizedPath $path))
  if ($DryRun) { $plan.Add("WRITE: $path"); return }
  if (-not $reuseUnchanged -or -not (Test-TextMatchesFile $content $path)) {
    Write-Utf8NoBom $path $content
  }
  Add-LedgerEntry $path $target 'generate'
}

function Set-Link($link, $targetDir, $target) {
  if ((Test-Path -LiteralPath $link) -and -not (Test-LedgerOwned $link)) {
    $plan.Add("SKIP (exists, not in ledger): $link")
    return
  }
  $normalized = Get-NormalizedPath $link
  $plannedPaths.Add($normalized)
  if ($DryRun) { $plan.Add("LINK: $link -> $targetDir"); return }

  if ($reuseUnchanged -and $oldAdaptersByPath.ContainsKey($normalized)) {
    $old = $oldAdaptersByPath[$normalized]
    $item = Get-ExistingItem $link
    if ($item -and -not $CopyOnly -and $item.LinkType -eq 'Junction' -and
        @($item.Target)[0] -ieq $targetDir) {
      Add-LedgerEntry $link $target 'junction'
      return
    }
    if ($item -and $item.PSIsContainer -and $old.mode -eq 'copy' -and
        ($CopyOnly -or $old.junctionFallback) -and -not ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
      $entries = @(Get-RelativeEntries $targetDir)
      $actualCount = @(Get-TreeEntries $link).Count
      if (Test-TreeMatches $link $entries $actualCount $null) {
        Add-LedgerEntry $link $target 'copy' -JunctionFallback:(-not $CopyOnly)
        return
      }
    }
  }

  Remove-Generated $link
  $parent = Split-Path $link -Parent
  if (-not (Test-Path -LiteralPath $parent)) { [void][IO.Directory]::CreateDirectory($parent) }
  $mode = 'junction'
  try {
    if ($CopyOnly) { throw 'copy-only' }
    New-Item -ItemType Junction -Path $link -Target $targetDir -ErrorAction Stop | Out-Null
  } catch {
    Copy-Item -LiteralPath $targetDir -Destination $link -Recurse -Force
    $mode = 'copy'
  }
  Add-LedgerEntry $link $target $mode -JunctionFallback:($reuseUnchanged -and $mode -eq 'copy' -and -not $CopyOnly)
}

function Invoke-AdapterSync {
  Assert-NoReparseChain $WorkspaceRoot
  Assert-NoReparseChain $manifestPath
  Assert-NoReparseChain $ledgerPath
  Assert-NoReparseChain $mapPath
  if (-not [IO.File]::Exists($manifestPath)) {
    throw "Workspace root '$WorkspaceRoot' has no 00.ABOUT/AGENT_TARGETS.json. Re-run with an explicit -WorkspaceRoot pointing at the hub."
  }
  $manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
  $skillsDir = (Resolve-AdapterPath $manifest.canonical_skill_dir).TrimEnd('\','/')
  $agentsFile = Resolve-AdapterPath $manifest.agents_md
  Assert-NoReparseChain $skillsDir
  Assert-NoReparseChain $agentsFile

  $oldLedger = @()
  if (Test-Path -LiteralPath $ledgerPath) {
    # Assign first. PS 5.1 can return a JSON array as a single pipeline object.
    $parsedLedger = Get-Content -LiteralPath $ledgerPath -Raw -Encoding UTF8 | ConvertFrom-Json
    $oldLedger = @($parsedLedger)
  }
  $oldAdapters = @($oldLedger | Where-Object { $_.path -and $_.target -ne $mapTarget })
  $oldAdaptersByPath = @{}
  foreach ($old in $oldAdapters) {
    $oldAdaptersByPath[(Get-NormalizedPath ([string]$old.path))] = $old
  }
  $newLedger = New-Object System.Collections.Generic.List[object]
  $plannedPaths = New-Object System.Collections.Generic.List[string]
  $plan = New-Object System.Collections.Generic.List[string]

  $retiredAliases = @{}
  $rows = @()
  if ($hasMap) { $rows = @(Read-SourceMap $retiredAliases) }
  $reuseUnchanged = $hasMap

  $skillsByName = @{}
  $mappedText = @{}
  $retired = @{}
  foreach ($row in $rows) {
    if ($row.Status -eq 'retired') { $retired[$row.Skill] = $true }
  }
  foreach ($old in $oldLedger) {
    if (-not $old.path -or $old.target -ne $mapTarget -or $old.mode -ne 'generate' -or $old.source -ine $mapPath) { continue }
    $path = Get-NormalizedPath ([string]$old.path)
    if ([IO.Path]::GetFileName($path) -ine 'SKILL.md') { continue }
    $dir = [IO.Path]::GetDirectoryName($path)
    $name = [IO.Path]::GetFileName($dir)
    if ($retiredAliases.ContainsKey($name) -and [IO.Path]::GetDirectoryName($dir) -ieq $skillsDir -and
        $dir -notin $rows.Destination) {
      $retired[$name] = $true
      $newLedger.Add($old)
    }
  }
  foreach ($s in (Get-ChildItem -LiteralPath $skillsDir -Directory -ErrorAction SilentlyContinue)) {
    if ($retired.ContainsKey($s.Name) -or $s.Name -match $backupNamePattern) { continue }
    $definition = Join-Path $s.FullName 'SKILL.md'
    if (Test-Path -LiteralPath $definition) {
      Assert-NoReparseChain $definition
      $skillsByName[$s.Name] = $s
    }
  }
  foreach ($row in $rows) {
    if ($row.Status -ne 'retired' -and [IO.Path]::GetDirectoryName($row.Destination) -ieq $skillsDir) {
      $skillsByName[$row.Skill] = [pscustomobject]@{ Name = $row.Skill; FullName = $row.Destination }
      $mappedText[$row.Destination] = $row.Text
    }
  }
  $skills = @($skillsByName.Values | Sort-Object Name)

  $outputRoots = New-Object System.Collections.Generic.List[string]
  $outputFiles = New-Object System.Collections.Generic.List[string]
  $protected = New-Object System.Collections.Generic.List[string]
  foreach ($file in @($manifestPath, $ledgerPath, $mapPath, $agentsFile, $PSCommandPath)) {
    if ($file) { $protected.Add($file) }
  }
  $retiredLinks = @{}
  foreach ($t in $manifest.targets) {
    if (-not $t.enabled) { continue }
    foreach ($inst in $t.install) {
      $outputRoot = Resolve-AdapterPath $inst
      Assert-NoReparseChain $outputRoot
      if (Test-Overlap $outputRoot $skillsDir) { throw 'Adapter output and canonical skills must be separate folders.' }
      $outputRoots.Add($outputRoot)
      $protected.Add($outputRoot)
      if ($t.mechanism -eq 'skill-native') {
        foreach ($name in $retired.Keys) { $retiredLinks[(Join-Path $outputRoot $name)] = $true }
      }
    }
    if ($t.instructions_file) {
      $outputFile = Resolve-AdapterPath $t.instructions_file
      Assert-NoReparseChain $outputFile
      if (Test-Overlap $outputFile $skillsDir) { throw 'Adapter instructions overlap canonical skills.' }
      $outputFiles.Add($outputFile)
      $protected.Add($outputFile)
    }
    if ($t.mechanism -eq 'adapter') {
      $fmt = $manifest.formats.($t.format)
      $template = Resolve-AdapterPath $fmt.template
      Assert-NoReparseChain $template
      $protected.Add($template)
      if ($fmt.ext -notmatch '^\.[A-Za-z0-9.]+$') { throw 'Unsupported adapter filename extension.' }
      foreach ($inst in $t.install) {
        foreach ($s in $skills) {
          Assert-NoReparseChain (Join-Path (Resolve-AdapterPath $inst) ($s.Name + $fmt.ext))
        }
      }
      if ($fmt.emit_readme) { Assert-NoReparseChain (Join-Path (Resolve-AdapterPath $t.install[0]) 'README.md') }
    }
  }

  # Map records never authorize writes to adapter outputs. Dropping a row relinquishes
  # its canonical files. Only a current, explicitly mapped directory can be mirrored.
  $oldMapFiles = @{}
  foreach ($old in $oldLedger) {
    if (-not $old.path) { continue }
    $oldPath = Get-NormalizedPath ([string]$old.path)
    if ($old.target -eq $mapTarget) {
      if ($old.mode -ne 'generate' -or -not $old.source -or
          $oldPath -ieq $WorkspaceRoot -or -not (Test-Within $oldPath $WorkspaceRoot)) {
        throw "Invalid mapped-file ledger entry: $oldPath"
      }
      $oldMapFiles[$oldPath] = $old
      continue
    }
    $allowed = $outputFiles.Contains($oldPath)
    foreach ($outputRoot in $outputRoots) {
      if ($oldPath.TrimEnd('\','/') -ne $outputRoot.TrimEnd('\','/') -and (Test-Within $oldPath $outputRoot)) {
        $allowed = $true
      }
    }
    if (-not $allowed) {
      throw 'Adapter ledger contains a path outside the configured adapter outputs; review it before regeneration.'
    }
    Assert-NoReparseChain (Split-Path -Parent $oldPath)
    if ($old.mode -eq 'generate') { Assert-NoReparseChain $oldPath }
  }

  $date = Get-Date -Format yyyyMMdd
  foreach ($row in $rows) {
    $dest = $row.Destination
    foreach ($path in $protected) {
      if (Test-Overlap $dest $path) { throw "Mapped destination '$dest' overlaps configured path '$path'." }
    }
    foreach ($path in @($outputRoots.ToArray()) + @($outputFiles.ToArray()) + @($ledgerPath)) {
      if (Test-Overlap $row.Source $path) { throw "Source '$($row.Source)' overlaps sync output '$path'." }
    }
    foreach ($other in $rows) {
      if ((Test-Overlap $dest $other.Source) -or
          ($dest -ine $other.Destination -and (Test-Overlap $dest $other.Destination))) {
        throw "Overlapping source-map paths at '$dest'."
      }
    }
    if ($row.Status -eq 'retired') {
      foreach ($old in $oldMapFiles.Values) {
        if (Test-Within $old.path $dest) { $newLedger.Add($old) }
      }
      continue
    }

    if ($row.IsAlias) {
      $row.Entries = @([pscustomobject]@{ Relative = 'SKILL.md'; Source = $mapPath; Directory = $false })
    } else {
      $row.Entries = @(Get-RelativeEntries $row.Source -CloudSource)
    }
    $existing = Get-ExistingItem $dest
    if (-not $existing) { continue }
    $row.Exists = $true
    if (-not $existing.PSIsContainer) { throw "Mapped destination is not a folder: $dest" }
    if (-not $oldMapFiles.ContainsKey((Join-Path $dest 'SKILL.md'))) {
      if (-not $AdoptMappedDestinations) {
        throw "Existing folder '$dest' is not ledger-owned. Review it and use -AdoptMappedDestinations to move it aside."
      }
      if ([IO.Path]::GetDirectoryName($dest) -ine $skillsDir) {
        throw "First adoption is supported only directly inside '$skillsDir': $dest"
      }
      $row.Backup = "$dest.pre_map_$date"
      Assert-NoReparseChain $row.Backup
      if (Get-ExistingItem $row.Backup) { throw "Adoption backup already exists: $($row.Backup)" }
      foreach ($other in $rows) {
        if ((Test-Overlap $row.Backup $other.Source) -or (Test-Overlap $row.Backup $other.Destination)) {
          throw "Adoption backup overlaps a mapped path: $($row.Backup)"
        }
      }
    }
    # Inspect every descendant before either comparing or replacing this tree.
    $actualCount = @(Get-TreeEntries $dest).Count
    if ($reuseUnchanged -and -not $DryRun -and -not $row.Backup) {
      $row.Current = Test-TreeMatches $dest $row.Entries $actualCount $row
    }
  }

  Install-MappedSkills $rows

  foreach ($t in $manifest.targets) {
    if (-not $t.enabled) { continue }
    if ($t.mechanism -eq 'skill-native') {
      foreach ($inst in $t.install) {
        foreach ($s in $skills) {
          Set-Link (Join-Path $WorkspaceRoot (Join-Path $inst $s.Name)) $s.FullName $t.id
        }
      }
    } elseif ($t.mechanism -eq 'adapter') {
      $fmt = $manifest.formats.($t.format)
      $tpl = Get-Content -LiteralPath (Join-Path $WorkspaceRoot $fmt.template) -Raw
      foreach ($s in $skills) {
        $m = Get-SkillMeta $s
        $descForTpl = if ($fmt.kind -eq 'pointer') { $m.description.Replace('\','\\').Replace('"','\"') } else { $m.description }
        $out = $tpl.Replace('{{skill_name}}',$m.name).Replace('{{skill_description}}',$descForTpl).Replace('{{skill_body}}',$m.body)
        foreach ($inst in $t.install) {
          Set-Generated (Join-Path $WorkspaceRoot (Join-Path $inst ($s.Name + $fmt.ext))) $out $t.id
        }
      }
      if ($t.instructions_file) {
        $agents = Get-Content -LiteralPath $agentsFile -Raw
        $banner = "<!-- Generated from AGENTS.md by sync_agent_adapters.ps1. .github/ is a local Copilot folder; nothing is published to github.com. -->`n`n"
        Set-Generated (Join-Path $WorkspaceRoot $t.instructions_file) ($banner + $agents) $t.id
      }
      if ($fmt.emit_readme) {
        $idx = ($skills | ForEach-Object { "- $($_.Name).md" }) -join "`n"
        $readme = "# Microsoft Copilot packs`nFull self-contained procedures. Attach in Copilot in Windows, or publish this folder to OneDrive for M365 grounding.`n`n$idx`n"
        Set-Generated (Join-Path $WorkspaceRoot (Join-Path $t.install[0] 'README.md')) $readme $t.id
      }
    }
  }

  foreach ($old in $oldAdapters) {
    $oldPath = Get-NormalizedPath ([string]$old.path)
    if ($retiredLinks.ContainsKey($oldPath) -and $old.mode -in @('junction','copy')) {
      $message = "SKIP (retired, ledger-owned): $oldPath"
      if ($DryRun) { $plan.Add($message) } else { Write-Host $message }
      $newLedger.Add($old)
      continue
    }
    if ($plannedPaths -notcontains $oldPath) {
      if ($DryRun) {
        if (Get-Item -LiteralPath $oldPath -Force -ErrorAction SilentlyContinue) {
          $plan.Add("REMOVE (de-listed): $oldPath")
        }
      } else {
        Remove-Generated $oldPath
      }
    }
  }

  if ($DryRun) {
    Write-Host "=== adapter sync plan (dry-run) ===" -ForegroundColor Cyan
    $plan | ForEach-Object { Write-Host "  $_" }
    return
  }
  Save-Ledger $newLedger
  Write-Host ("adapter sync: {0} surfaces written." -f $newLedger.Count) -ForegroundColor Green
}

$WorkspaceRoot = Get-NormalizedPath $WorkspaceRoot
$manifestPath = Join-Path $WorkspaceRoot '00.ABOUT/AGENT_TARGETS.json'
$ledgerPath = Join-Path $WorkspaceRoot 'scripts/.agent_adapters_ledger.json'
$mapPath = Join-Path $WorkspaceRoot 'scripts/skill_source_map.csv'
$mapTarget = 'skill-source-map'
$backupNamePattern = '\.pre_(map|alias)_\d{8}(-\d+)?$'
$hasMap = Test-Path -LiteralPath $mapPath
if (-not $hasMap -or $DryRun) {
  Invoke-AdapterSync
} else {
  # Serialize mapped installs for this workspace without creating a lock file in the hub.
  $sha = [Security.Cryptography.SHA256]::Create()
  try {
    $mutexRoot = $WorkspaceRoot.TrimEnd('\','/').ToUpperInvariant()
    $keyBytes = $sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($mutexRoot))
    $key = [BitConverter]::ToString($keyBytes)
  } finally { $sha.Dispose() }
  $mutex = [Threading.Mutex]::new($false, "Local\AgentAdapterSync-$key")
  $held = $false
  try {
    try { $held = $mutex.WaitOne(0) }
    catch [Threading.AbandonedMutexException] { $held = $true }
    if (-not $held) { throw "Another mapped adapter sync is running for '$WorkspaceRoot'." }
    Invoke-AdapterSync
  } finally {
    if ($held) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
  }
}
