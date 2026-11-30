# Downloads the offline station bundle from the GitHub release into  <repo>\offline_bundle
# Run on any Windows computer WITH internet (after git clone), then copy the whole repo folder
# to the offline station and run station\install_station.bat there.
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$Station = $PSScriptRoot; $Repo = Split-Path $Station -Parent
$Tag = (Get-Content (Join-Path $Station "bundle_release.txt") -First 1).Trim()
$GhRepo = "Ohadforman/numbat_studio"
$Base = "https://github.com/$GhRepo/releases/download/$Tag"
$Out = Join-Path $Repo "offline_bundle"; $Parts = Join-Path $Repo "offline_bundle_parts"
New-Item -ItemType Directory -Force -Path $Out, $Parts | Out-Null
$rows = Import-Csv (Join-Path $Station "bundle_assets.tsv") -Delimiter "`t"
Write-Host "Bundle $Tag : $($rows.Count) files from $Base"
$fail = @()
$n = 0
foreach ($r in $rows) {
    $n++
    $dst = Join-Path $Parts $r.asset
    if (Test-Path $dst) { continue }
    Write-Host ("[{0}/{1}] {2}" -f $n, $rows.Count, $r.asset)
    & curl.exe -L --fail --retry 5 --retry-delay 5 -C - -o "$dst.tmp" "$Base/$($r.asset)"
    if ($LASTEXITCODE -eq 0) { Move-Item -Force "$dst.tmp" $dst } else { $fail += $r.asset; Write-Host "[FAIL] D101 download $($r.asset)" -ForegroundColor Red }
}
if ($fail.Count) { Write-Host "D101: $($fail.Count) downloads failed - run fetch_offline_bundle.bat again (it resumes)" -ForegroundColor Red; exit 1 }
# assemble: whole files are moved, split files are concatenated in part order
foreach ($g in ($rows | Group-Object path)) {
    $target = Join-Path $Repo ($g.Name -replace '/', '\')
    New-Item -ItemType Directory -Force -Path (Split-Path $target -Parent) | Out-Null
    $items = $g.Group | Sort-Object part
    if ($items.Count -eq 1 -and $items[0].part -eq "-") { Move-Item -Force (Join-Path $Parts $items[0].asset) $target; continue }
    $fs = [IO.File]::Create($target)
    foreach ($it in $items) { $in = [IO.File]::OpenRead((Join-Path $Parts $it.asset)); $in.CopyTo($fs); $in.Close() }
    $fs.Close()
}
# verify against MANIFEST.txt
$bad = 0
foreach ($line in Get-Content (Join-Path $Out "MANIFEST.txt")) {
    if ($line -notmatch '^([0-9a-f]{64})\s+(.+)$') { continue }
    $f = Join-Path $Repo ($Matches[2] -replace '/', '\')
    if (-not (Test-Path $f) -or (Get-FileHash -Algorithm SHA256 $f).Hash.ToLower() -ne $Matches[1]) { $bad++; Write-Host "[FAIL] D102 checksum $($Matches[2])" -ForegroundColor Red }
}
if ($bad) { Write-Host "D102: $bad files bad - delete offline_bundle_parts and run again" -ForegroundColor Red; exit 1 }
Remove-Item -Recurse -Force $Parts
Write-Host ""
Write-Host "FETCH OK -> $Out" -ForegroundColor Green
Write-Host "Now copy the whole folder $Repo to the station and run station\install_station.bat there."
