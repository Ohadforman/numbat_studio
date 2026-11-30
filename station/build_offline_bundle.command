#!/bin/bash
# Run on the Mac (internet needed). Builds _station_disc/ = everything the offline Windows
# station needs: a clean copy of the code + installers + Windows wheels + checksums.
# Copy the whole _station_disc folder to the disc / USB drive.
set -u
cd "$(dirname "$0")/.." || exit 1
REPO="$(pwd)"
PY="$REPO/.venv311/bin/python"
DISC="$REPO/_station_disc"
B="$DISC/offline_bundle"
LOG="$REPO/station/build_bundle.log"
PY_VERSIONS="3.11.9 3.12.10 3.13.5"        # Windows installers; NumBAT's .pyd decides which one is used
TRAIN_PY="3.12"
GMSH_VERSIONS="4.13.1 4.12.2"
fail=0
say() { echo "[$(date +%H:%M:%S)] $*" | tee -a "$LOG"; }
get() {  # url dest
  if [ -s "$2" ]; then say "have $(basename "$2")"; return 0; fi
  say "download $1"
  curl -fL --retry 3 --connect-timeout 30 -o "$2.part" "$1" && mv "$2.part" "$2" && return 0
  rm -f "$2.part"; say "FAILED $1"; return 1
}
: > "$LOG"
mkdir -p "$B/python" "$B/wheels" "$B/gmsh" "$B/numbat" "$B/vc"

say "== 1. clean code copy (git HEAD) =="
if [ -n "$(git status --porcelain -- backend dataset station calibration)" ]; then say "WARNING: uncommitted changes are NOT included (commit first)"; fi
rm -rf "$DISC/numbat_studio"; mkdir -p "$DISC/numbat_studio"
git archive --format=tar HEAD | tar -x -C "$DISC/numbat_studio"
echo "$(git rev-parse --short HEAD) $(date +%Y-%m-%d)" > "$DISC/numbat_studio/VERSION.txt"
rm -rf "$DISC/numbat_studio/frontend"   # GUI not needed on the station

say "== 2. Python installers =="
for v in $PY_VERSIONS; do get "https://www.python.org/ftp/python/$v/python-$v-amd64.exe" "$B/python/python-$v-amd64.exe" || fail=1; done

say "== 3. Windows wheels (simulation env, per Python version) =="
for v in $PY_VERSIONS; do
  mm="${v%.*}"; tag="cp${mm/./}"
  "$PY" -m pip download --only-binary=:all: --platform win_amd64 --python-version "$mm" --implementation cp \
      -r station/requirements-station.txt -d "$B/wheels/sim-$tag" >> "$LOG" 2>&1 || { say "FAILED wheels sim-$tag"; fail=1; }
  "$PY" -m pip download --only-binary=:all: --platform win_amd64 --python-version "$mm" --implementation cp \
      pip setuptools wheel -d "$B/wheels/sim-$tag" >/dev/null 2>&1
done

say "== 4. Windows wheels (GPU training env: PyTorch CUDA 12.8 for RTX 50xx) =="
"$PY" -m pip download --only-binary=:all: --platform win_amd64 --python-version "$TRAIN_PY" --implementation cp \
    --index-url https://download.pytorch.org/whl/cu128 --extra-index-url https://pypi.org/simple \
    -r station/requirements-train.txt -d "$B/wheels/train-cp${TRAIN_PY/./}" >> "$LOG" 2>&1 || { say "FAILED wheels train"; fail=1; }
"$PY" -m pip download --only-binary=:all: --platform win_amd64 --python-version "$TRAIN_PY" --implementation cp \
    pip setuptools wheel -d "$B/wheels/train-cp${TRAIN_PY/./}" >/dev/null 2>&1

say "== 5. Gmsh for Windows =="
got=0
for g in $GMSH_VERSIONS; do get "https://gmsh.info/bin/Windows/gmsh-$g-Windows64.zip" "$B/gmsh/gmsh-$g-Windows64.zip" && { got=1; break; }; done
[ $got = 1 ] || fail=1

say "== 6. NumBAT Windows release (installer + math libs) =="
"$PY" - "$B/numbat" <<'PYEOF' 2>&1 | tee -a "$LOG"
import json, sys, urllib.request, pathlib
dest = pathlib.Path(sys.argv[1])
req = urllib.request.Request("https://api.github.com/repos/michaeljsteel/NumBAT/releases", headers={"User-Agent": "sbs-bundle"})
releases = json.load(urllib.request.urlopen(req, timeout=60))
for rel in releases:
    assets = [a for a in rel.get("assets", []) if a["name"].lower().endswith((".exe", ".zip", ".msi"))]
    if any("installer" in a["name"].lower() and "win" in a["name"].lower() for a in assets):
        (dest / "release.json").write_text(json.dumps({"tag": rel["tag_name"], "name": rel.get("name"), "body": rel.get("body"),
                                                       "assets": [(a["name"], a["size"], a["browser_download_url"]) for a in assets]}, indent=2))
        print("release", rel["tag_name"])
        for a in assets:
            target = dest / a["name"]
            if target.exists() and target.stat().st_size == a["size"]:
                print("have", a["name"]); continue
            print("download", a["name"], a["size"])
            urllib.request.urlretrieve(a["browser_download_url"], target)
        break
else:
    print("FAILED: no NumBAT release with a Windows installer found"); sys.exit(1)
PYEOF
[ ${PIPESTATUS[0]} = 0 ] || fail=1

say "== 7. Microsoft VC++ runtime =="
get "https://aka.ms/vs/17/release/vc_redist.x64.exe" "$B/vc/vc_redist.x64.exe" || fail=1

say "== 8. Checksums =="
cd "$DISC" && find offline_bundle -type f ! -name MANIFEST.txt -print0 | sort -z | xargs -0 shasum -a 256 > offline_bundle/MANIFEST.txt
cp "$REPO/station/START_HERE.txt" "$DISC/START_HERE.txt" 2>/dev/null
du -sh "$DISC" | tee -a "$LOG"
if [ $fail = 0 ]; then say "BUNDLE OK -> $DISC"; else say "BUNDLE INCOMPLETE (see FAILED lines above)"; fi
echo; echo "Finished. You can close this window."
