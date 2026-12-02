# Offline installer for the SBS dataset station (Windows 11).
# Run via install_station.bat (it sets the execution policy for this script only).
# Everything installs under C:\SBS (no admin needed except the VC++ runtime and possibly NumBAT).
param(
    [string]$Prefix = "C:\SBS",
    [string]$DataDir = "C:\SBS\data"
)
$ErrorActionPreference = "Continue"
$StationDir = $PSScriptRoot
$RepoSrc = Split-Path $StationDir -Parent
$DiscRoot = Split-Path $RepoSrc -Parent
$Bundle = Join-Path $DiscRoot "offline_bundle"
# Layout 2: git clone + fetch_offline_bundle.bat puts offline_bundle inside the repo
if (Test-Path (Join-Path $RepoSrc "offline_bundle\MANIFEST.txt")) { $DiscRoot = $RepoSrc; $Bundle = Join-Path $RepoSrc "offline_bundle" }
New-Item -ItemType Directory -Force -Path $Prefix | Out-Null
$Log = Join-Path $Prefix "install_log.txt"
Start-Transcript -Path $Log -Append | Out-Null
$Failures = New-Object System.Collections.ArrayList

function Step($t) { Write-Host ""; Write-Host "== $t ==" -ForegroundColor Cyan }
function Ok($m) { Write-Host "[ OK ] $m" -ForegroundColor Green }
function Warn($m) { Write-Host "[WARN] $m" -ForegroundColor Yellow }
function Fail($code, $m) { Write-Host "[FAIL] $code $m" -ForegroundColor Red; [void]$Failures.Add("$code $m") }

Write-Host "SBS station installer   bundle: $Bundle   target: $Prefix"

# ---------------------------------------------------------------- 0. bundle check
Step "0. Checking the bundle (I100-I102)"
# Files over 100 MB are stored in git as 90 MB pieces (<name>.partaaa, .partaab, ...): join them once.
if (Test-Path $Bundle) {
    Get-ChildItem -Path $Bundle -Recurse -File -Filter "*.partaaa" | ForEach-Object {
        $whole = $_.FullName.Substring(0, $_.FullName.Length - 8)
        if (-not (Test-Path -LiteralPath $whole)) {
            $parts = Get-ChildItem -Path $_.DirectoryName -File | Where-Object { $_.Name -like ((Split-Path $whole -Leaf) + ".part*") } | Sort-Object Name
            $out = [IO.File]::Create($whole)
            foreach ($pt in $parts) { $in = [IO.File]::OpenRead($pt.FullName); $in.CopyTo($out); $in.Close() }
            $out.Close()
            Ok ("joined " + (Split-Path $whole -Leaf) + " from " + $parts.Count + " pieces")
        }
    }
}
$Manifest = Join-Path $Bundle "MANIFEST.txt"
if (-not (Test-Path $Manifest)) {
    Fail "I100" "No $Manifest. Run station\fetch_offline_bundle.bat on a computer with internet first (or copy numbat_studio + offline_bundle side by side)."
    Stop-Transcript | Out-Null; exit 1
}
$bad = 0
foreach ($line in Get-Content $Manifest) {
    if ($line -notmatch '^([0-9a-f]{64})\s+(.+)$') { continue }
    $hash = $Matches[1]; $rel = $Matches[2] -replace '/', '\'
    $file = Join-Path $DiscRoot $rel
    if (-not (Test-Path $file)) { Fail "I101" "missing $rel"; $bad++; continue }
    $actual = (Get-FileHash -Algorithm SHA256 $file).Hash.ToLower()
    if ($actual -ne $hash) { Fail "I102" "checksum mismatch $rel"; $bad++ }
}
if ($bad -eq 0) { Ok "all bundle files present and intact" }

# ---------------------------------------------------------------- 1. code
Step "1. Copying the code to $Prefix\numbat_studio"
$CodeDst = Join-Path $Prefix "numbat_studio"
if ((Resolve-Path $RepoSrc).Path.TrimEnd('\') -ieq $CodeDst.TrimEnd('\')) { Ok "code already at $CodeDst" }
else {
    robocopy $RepoSrc $CodeDst /MIR /NFL /NDL /NJH /NJS /XD reports offline_bundle .git | Out-Null
    if ($LASTEXITCODE -lt 8) { Ok "code copied" } else { Fail "I100" "robocopy failed ($LASTEXITCODE)" }
}
$Repo = Join-Path $Prefix "numbat_studio"

# ---------------------------------------------------------------- 2. VC++ runtime
Step "2. Microsoft VC++ runtime (I110)"
$vc = Join-Path $Bundle "vc\vc_redist.x64.exe"
if (Test-Path $vc) {
    $p = Start-Process $vc -ArgumentList "/install /quiet /norestart" -Wait -PassThru
    $code = $p.ExitCode
    if (@(0, 1638, 3010) -notcontains $code) {
        # 1602 = cancelled / no admin rights, 1618 = another install running: retry with an admin prompt (click Yes)
        Write-Host "  vc_redist exit $code - retrying with an administrator prompt (click Yes)" -ForegroundColor Yellow
        try { $p = Start-Process $vc -ArgumentList "/install /passive /norestart" -Verb RunAs -Wait -PassThru; $code = $p.ExitCode } catch { $code = 1602 }
    }
    $vcKey = "HKLM:\SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64"
    $vcInstalled = (Test-Path $vcKey) -and ((Get-ItemProperty $vcKey -ErrorAction SilentlyContinue).Installed -eq 1)
    if (@(0, 1638, 3010) -contains $code) { Ok "VC++ runtime ready (exit $code)" }
    elseif ($vcInstalled) { Ok "VC++ runtime already present (installer exit $code ignored)" }
    else { Fail "I110" "vc_redist exit code $code - double-click offline_bundle\vc\vc_redist.x64.exe, click Install, then run install_station.bat again" }
} else { Fail "I110" "vc_redist.x64.exe not in bundle" }

# ---------------------------------------------------------------- 3. Python(s)
Step "3. Python (I120)"
$Pythons = @{}
foreach ($inst in Get-ChildItem (Join-Path $Bundle "python") -Filter "python-*-amd64.exe") {
    if ($inst.Name -match 'python-(\d+)\.(\d+)\.(\d+)-amd64\.exe') {
        $tag = "$($Matches[1])$($Matches[2])"
        $target = Join-Path $Prefix "py$tag"
        $exe = Join-Path $target "python.exe"
        if (-not (Test-Path $exe)) {
            $pyArgs = "/quiet InstallAllUsers=0 TargetDir=`"$target`" Include_launcher=0 PrependPath=0 Include_test=0 Shortcuts=0 AssociateFiles=0"
            $p = Start-Process $inst.FullName -ArgumentList $pyArgs -Wait -PassThru
            if ($p.ExitCode -ne 0) { Fail "I120" "$($inst.Name) exit $($p.ExitCode)"; continue }
        }
        if (Test-Path $exe) { $Pythons[$tag] = $exe; Ok "Python $tag -> $exe" } else { Fail "I120" "python.exe missing in $target" }
    }
}

# ---------------------------------------------------------------- 4. Gmsh
Step "4. Gmsh (I130)"
$GmshExe = Get-ChildItem (Join-Path $Prefix "gmsh") -Recurse -Filter gmsh.exe -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $GmshExe) {
    $zip = Get-ChildItem (Join-Path $Bundle "gmsh") -Filter "*.zip" | Select-Object -First 1
    if ($zip) {
        Expand-Archive -Force $zip.FullName (Join-Path $Prefix "gmsh")
        $GmshExe = Get-ChildItem (Join-Path $Prefix "gmsh") -Recurse -Filter gmsh.exe | Select-Object -First 1
    }
}
if ($GmshExe) { Ok "gmsh -> $($GmshExe.FullName)" } else { Fail "I130" "gmsh.exe not found after unzip" }

# ---------------------------------------------------------------- 5. NumBAT
Step "5. NumBAT (I140)"
function Find-NumbatBackend {
    $roots = @((Join-Path $Prefix "NumBAT"), "$env:LOCALAPPDATA\NumBAT", "$env:USERPROFILE\numbat", "$env:USERPROFILE\NumBAT", "C:\NumBAT", "C:\Program Files\NumBAT", "C:\Program Files (x86)\NumBAT")
    foreach ($r in $roots) {
        if (Test-Path $r) {
            $hit = Get-ChildItem $r -Recurse -Filter numbat.py -ErrorAction SilentlyContinue | Where-Object { $_.Directory.Name -eq "backend" } | Select-Object -First 1
            if ($hit) { return $hit.Directory.FullName }
        }
    }
    return $null
}
$Backend = Find-NumbatBackend
if (-not $Backend) {
    $inst = Get-ChildItem (Join-Path $Bundle "numbat") -Filter "*installer*win*.exe" | Select-Object -First 1
    if ($inst) {
        Write-Host ""
        Write-Host ">>> The NumBAT installer will open. Please install it to:  $Prefix\NumBAT" -ForegroundColor Yellow
        Write-Host ">>> (accept the default components, then close it when finished)" -ForegroundColor Yellow
        Start-Process $inst.FullName -Wait
        $Backend = Find-NumbatBackend
    }
}
if ($Backend) { Ok "NumBAT backend -> $Backend" } else { Fail "I140" "NumBAT backend (backend\numbat.py) not found. Install NumBAT to $Prefix\NumBAT and re-run." }
$NumbatRoot = if ($Backend) { Split-Path $Backend -Parent } else { "" }
$DllDirs = @()
if ($NumbatRoot) {
    $DllDirs = Get-ChildItem $NumbatRoot -Recurse -Filter *.dll -ErrorAction SilentlyContinue | ForEach-Object { $_.DirectoryName } | Sort-Object -Unique
}

# Which Python matches NumBAT's compiled module? Try each until 'import nb_fortran' works.
$SimTag = $null
if ($Backend) {
    $env:NUMBAT_DLL_DIRS = ($DllDirs -join ";")
    foreach ($tag in ($Pythons.Keys | Sort-Object -Descending)) {
        $code = "import os,sys; [os.add_dll_directory(d) for d in os.environ.get('NUMBAT_DLL_DIRS','').split(';') if d and os.path.isdir(d)]; sys.path.insert(0, r'$Backend'); sys.path.insert(0, r'$Backend\fortran'); import nb_fortran; print('ok')"
        $out = & $Pythons[$tag] -c $code 2>&1
        if ("$out" -match "ok") { $SimTag = $tag; Ok "NumBAT compiled module loads with Python $tag"; break }
        else { Write-Host "  Python $tag : $out" }
    }
    if (-not $SimTag) { Fail "I140" "nb_fortran did not load with any bundled Python (see lines above; self-test E211 explains)" }
}
if (-not $SimTag) { $SimTag = ($Pythons.Keys | Sort-Object -Descending | Select-Object -First 1) }

# ---------------------------------------------------------------- 6. simulation venv
Step "6. Simulation environment (I150/I151) with Python $SimTag"
$SimVenv = Join-Path $Prefix "venv-sim"
if ($Pythons[$SimTag]) {
    if (-not (Test-Path "$SimVenv\Scripts\python.exe")) { & $Pythons[$SimTag] -m venv $SimVenv }
    if (Test-Path "$SimVenv\Scripts\python.exe") {
        $wh = Join-Path $Bundle "wheels\sim-cp$SimTag"
        & "$SimVenv\Scripts\python.exe" -m pip install --no-index --find-links $wh -r (Join-Path $Repo "station\requirements-station.txt")
        if ($LASTEXITCODE -eq 0) { Ok "simulation packages installed" } else { Fail "I151" "pip install from $wh failed (see log)" }
    } else { Fail "I150" "venv creation failed" }
} else { Fail "I150" "no Python available" }

# ---------------------------------------------------------------- 7. GPU training venv
Step "7. GPU training environment (I160)"
$TrainVenv = Join-Path $Prefix "venv-train"
$trainWheels = Get-ChildItem (Join-Path $Bundle "wheels") -Directory -Filter "train-cp*" | Select-Object -First 1
if ($trainWheels) {
    $ttag = $trainWheels.Name -replace 'train-cp', ''
    if ($Pythons[$ttag]) {
        if (-not (Test-Path "$TrainVenv\Scripts\python.exe")) { & $Pythons[$ttag] -m venv $TrainVenv }
        & "$TrainVenv\Scripts\python.exe" -m pip install --no-index --find-links $trainWheels.FullName -r (Join-Path $Repo "station\requirements-train.txt")
        if ($LASTEXITCODE -eq 0) { Ok "PyTorch + training packages installed" } else { Fail "I160" "pip install of training packages failed" }
    } else { Fail "I160" "Python $ttag for training not installed" }
} else { Fail "I160" "no train wheels in bundle" }

# ---------------------------------------------------------------- 8. environment file
Step "8. Writing $Prefix\sbs_env.bat"
New-Item -ItemType Directory -Force -Path $DataDir | Out-Null
$gm = if ($GmshExe) { $GmshExe.FullName } else { "" }
@"
@echo off
rem Generated by install_station.ps1 -- environment for SBS station scripts
set "SBS_PREFIX=$Prefix"
set "SBS_REPO=$Repo"
set "SBS_DATA_DIR=$DataDir"
set "SBS_SIM_PYTHON=$SimVenv\Scripts\python.exe"
set "SBS_TRAIN_PYTHON=$TrainVenv\Scripts\python.exe"
set "NUMBAT_BACKEND_DIR=$Backend"
set "NUMBAT_ROOT_DIR=$NumbatRoot"
set "NUMBAT_PATH_GMSH=$gm"
set "NUMBAT_DLL_DIRS=$($DllDirs -join ';')"
set "OMP_NUM_THREADS=1"
set "OPENBLAS_NUM_THREADS=1"
set "MKL_NUM_THREADS=1"
set "MPLBACKEND=Agg"
set "GIT_PYTHON_REFRESH=quiet"
set "PYTHONUNBUFFERED=1"
"@ | Set-Content -Encoding ASCII (Join-Path $Prefix "sbs_env.bat")
Ok "environment file written"

# ---------------------------------------------------------------- summary
Write-Host ""
Write-Host "===== INSTALL REPORT (copy from here) =====" -ForegroundColor Cyan
Write-Host "bundle: $(Get-Content (Join-Path $Repo 'VERSION.txt') -ErrorAction SilentlyContinue)"
Write-Host "pythons: $($Pythons.Keys -join ',') | sim python: $SimTag | numbat backend: $Backend"
Write-Host "gmsh: $gm"
if ($Failures.Count -eq 0) { Write-Host "INSTALL OK - next: run $Repo\station\run_selftest.bat" -ForegroundColor Green }
else { foreach ($f in $Failures) { Write-Host "FAIL $f" -ForegroundColor Red } }
Write-Host "===== END INSTALL REPORT =====" -ForegroundColor Cyan
Write-Host "Full log: $Log"
Stop-Transcript | Out-Null
