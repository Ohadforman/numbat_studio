# Downloads the offline station bundle from the GitHub release into  <repo>\offline_bundle
# Run on any Windows computer WITH internet (after git clone), then copy the whole repo folder
# to the offline station and run station\install_station.bat there.
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$Station = $PSScriptRoot; $Repo = Split-Path $Station -Parent
if (Test-Path (Join-Path $Repo "offline_bundle\MANIFEST.txt")) {
    Write-Host "The offline bundle is already in this folder (it comes with git clone) - nothing to download." -ForegroundColor Green
    Write-Host "Copy the whole folder to the station and run station\install_station.bat there."
    exit 0
}
$Tag = (Get-Content (Join-Path $Station "bundle_release.txt") -First 1).Trim()
$GhRepo = "Ohadforman/numbat_studio"
$Base = "https://github.com/$GhRepo/releases/download/$Tag"
$Out = Join-Path $Repo "offline_bundle"; $Parts = Join-Path $Repo "offline_bundle_parts"
New-Item -ItemType Directory -Force -Path $Out, $Parts | Out-Null
# company networks: use the proxy Windows itself uses (browser settings), with the logged-in user's credentials
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
[System.Net.WebRequest]::DefaultWebProxy = [System.Net.WebRequest]::GetSystemWebProxy()
[System.Net.WebRequest]::DefaultWebProxy.Credentials = [System.Net.CredentialCache]::DefaultNetworkCredentials
$SysProxy = $null
try { $pu = [System.Net.WebRequest]::GetSystemWebProxy().GetProxy([Uri]"https://github.com"); if ($pu.Host -ne "github.com") { $SysProxy = $pu.AbsoluteUri } } catch {}
Write-Host ("Proxy: " + ($(if ($SysProxy) { $SysProxy } else { "none (direct)" })))
$LastErr = ""
$UseCurl = $true
$rows = Import-Csv (Join-Path $Station "bundle_assets.tsv") -Delimiter "`t"
Write-Host "Bundle $Tag : $($rows.Count) files from $Base"
$fail = @()
$n = 0
foreach ($r in $rows) {
    $n++
    $dst = Join-Path $Parts $r.asset
    if (Test-Path $dst) { continue }
    Write-Host ("[{0}/{1}] {2}" -f $n, $rows.Count, $r.asset)
    $url = "$Base/$($r.asset)"
    # 1) curl with the Windows system proxy and without the certificate-revocation lookup that
    #    company proxies with TLS inspection often block (curl error 35 CRYPT_E_NO_REVOCATION_CHECK)
    $curlArgs = @("-L", "--fail", "--retry", "3", "--retry-delay", "5", "--ssl-no-revoke", "-C", "-", "-o", "$dst.tmp")
    if ($SysProxy) { $curlArgs += @("--proxy", $SysProxy, "--proxy-anyauth", "--proxy-user", ":") }
    $ok = $false
    if ($UseCurl) {
        & curl.exe @curlArgs $url
        $ok = ($LASTEXITCODE -eq 0)
        if (-not $ok -and $LASTEXITCODE -in @(5, 7, 35, 56, 60, 94, 407)) {
            # proxy / TLS refused curl itself: use only the browser download stack from now on
            $UseCurl = $false
            Write-Host "     curl cannot pass this network (exit $LASTEXITCODE): using Invoke-WebRequest for all files" -ForegroundColor Yellow
        }
    }
    if (-not $ok) {
        # 2) fallback: the same download stack as the browser (system proxy + Windows certificate store)
        try {
            Invoke-WebRequest -Uri $url -OutFile "$dst.tmp" -UseBasicParsing -UseDefaultCredentials
            $ok = $true
        } catch { Write-Host "     $($_.Exception.Message)" -ForegroundColor Red; $LastErr = $_.Exception.Message }
    }
    if ($ok) { Move-Item -Force "$dst.tmp" $dst } else { $fail += $r.asset; Write-Host "[FAIL] D101 download $($r.asset)" -ForegroundColor Red }
}
if ($fail.Count) {
    Write-Host "D101: $($fail.Count) downloads failed - run fetch_offline_bundle.bat again (it resumes)" -ForegroundColor Red
    Write-Host "If ALL fail: send the lines above starting with 'curl:' and the last error: $LastErr" -ForegroundColor Yellow
    Write-Host "Manual fallback: open https://github.com/Ohadforman/numbat_studio/releases/tag/$Tag in the browser," -ForegroundColor Yellow
    Write-Host "download every file into $Parts and run this script again (it skips what is already there)." -ForegroundColor Yellow
    exit 1
}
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
