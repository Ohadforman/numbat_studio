#!/bin/bash
# Run on the Mac (internet needed). Builds _station_disc/ = everything the offline Windows
# station needs: a clean copy of the code + installers + Windows wheels + checksums.
# Copy the whole _station_disc folder to the disc / USB drive.
set -u
cd "$(dirname "$0")/.." || exit 1
caffeinate -dimsu -w $$ &  # keep the Mac and its display awake until this script ends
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

say "== 4. Windows wheels (GPU training env: PyTorch CUDA build for RTX 50xx) =="
# PyPI's Windows torch is CPU-only: take torch strictly from the PyTorch CUDA index.
# cu128 first: it runs on any RTX 50xx driver >= 570 (newer CUDA builds need newer drivers).
TW="$B/wheels/train-cp${TRAIN_PY/./}"
mkdir -p "$TW"
rm -f "$TW"/torch-*.whl.cpu 2>/dev/null
TORCH_URL=""
for idx in cu128 cu129; do
  curl -fsL "https://download.pytorch.org/whl/$idx/torch/" -o "$B/wheels/torch_index_$idx.html" || continue
  TORCH_URL=$("$PY" - "$B/wheels/torch_index_$idx.html" "$idx" "${TRAIN_PY/./}" <<'PYEOF'
import re, sys, html
page, idx, tag = open(sys.argv[1]).read(), sys.argv[2], sys.argv[3]
best = None
for href in re.findall(r'href="([^"]+)"', page):
    href = html.unescape(href)
    m = re.search(r'torch-(\d+)\.(\d+)\.(\d+)%2B' + idx + r'-cp' + tag + r'-cp' + tag + r'-win_amd64\.whl', href) or \
        re.search(r'torch-(\d+)\.(\d+)\.(\d+)\+' + idx + r'-cp' + tag + r'-cp' + tag + r'-win_amd64\.whl', href)
    if m:
        ver = tuple(int(x) for x in m.groups())
        url = href if href.startswith("http") else "https://download.pytorch.org" + href.split("#")[0]
        if best is None or ver > best[0]:
            best = (ver, url.split("#")[0])
print(best[1] if best else "")
PYEOF
)
  [ -n "$TORCH_URL" ] && { say "torch: $TORCH_URL"; break; }
done
if [ -z "$TORCH_URL" ]; then say "FAILED: no CUDA torch wheel found for cp${TRAIN_PY/./} win_amd64"; fail=1; else
  TORCH_FILE="$TW/$(basename "${TORCH_URL//%2B/+}")"
  # remove any CPU-only torch pip may have fetched earlier
  for f in "$TW"/torch-*.whl; do [ -e "$f" ] && [ "$f" != "$TORCH_FILE" ] && { say "removing CPU-only $(basename "$f")"; rm -f "$f"; }; done
  get "$TORCH_URL" "$TORCH_FILE" || fail=1
  # torch's own dependencies + the rest of the training stack (from PyPI)
  "$PY" -m pip download --only-binary=:all: --platform win_amd64 --python-version "$TRAIN_PY" --implementation cp \
      "$TORCH_FILE" -r <(grep -v '^torch' station/requirements-train.txt) pip setuptools wheel -d "$TW" >> "$LOG" 2>&1 \
      || { say "FAILED wheels train"; fail=1; }
  for f in "$TW"/torch-*.whl; do [ "$f" != "$TORCH_FILE" ] && rm -f "$f"; done
  ls -la "$TW"/torch-*.whl | tee -a "$LOG"
fi

say "== 5. Gmsh for Windows =="
got=0
for g in $GMSH_VERSIONS; do get "https://gmsh.info/bin/Windows/gmsh-$g-Windows64.zip" "$B/gmsh/gmsh-$g-Windows64.zip" && { got=1; break; }; done
[ $got = 1 ] || fail=1

say "== 6. NumBAT Windows release (installer + math libs) =="
# curl (system certificates) for the network; Python only parses the JSON.
if curl -fsL -H "User-Agent: sbs-bundle" https://api.github.com/repos/michaeljsteel/NumBAT/releases -o "$B/numbat/releases_all.json"; then
  "$PY" - "$B/numbat" > "$B/numbat/assets.txt" <<'PYEOF'
import json, sys, pathlib
dest = pathlib.Path(sys.argv[1])
for rel in json.loads((dest / "releases_all.json").read_text()):
    assets = [a for a in rel.get("assets", []) if a["name"].lower().endswith((".exe", ".zip", ".msi"))]
    if any("installer" in a["name"].lower() and "win" in a["name"].lower() for a in assets):
        (dest / "release.json").write_text(json.dumps({"tag": rel["tag_name"], "name": rel.get("name"), "body": rel.get("body"),
                                                       "assets": [(a["name"], a["size"], a["browser_download_url"]) for a in assets]}, indent=2))
        for a in assets:
            print(a["browser_download_url"], a["name"], a["size"])
        break
PYEOF
  if [ -s "$B/numbat/assets.txt" ]; then
    say "NumBAT release: $("$PY" -c "import json;print(json.load(open('$B/numbat/release.json'))['tag'])")"
    while read -r url name size; do get "$url" "$B/numbat/$name" || fail=1; done < "$B/numbat/assets.txt"
    TAG=$("$PY" -c "import json;print(json.load(open('$B/numbat/release.json'))['tag'])")
    get "https://github.com/michaeljsteel/NumBAT/archive/refs/tags/$TAG.tar.gz" "$B/numbat/NumBAT-$TAG-source.tar.gz" || fail=1
  else say "FAILED: no NumBAT release with a Windows installer"; fail=1; fi
else say "FAILED: GitHub API not reachable"; fail=1; fi

say "== 7. Microsoft VC++ runtime =="
get "https://aka.ms/vs/17/release/vc_redist.x64.exe" "$B/vc/vc_redist.x64.exe" || fail=1

say "== 7b. Git bundle (clone offline: git clone numbat_studio.bundle numbat_studio) =="
( cd "$REPO" && git bundle create "$DISC/numbat_studio.bundle" --all ) || fail=1

say "== 8. Checksums =="
cd "$DISC" && find offline_bundle -type f ! -name MANIFEST.txt -print0 | sort -z | xargs -0 shasum -a 256 > offline_bundle/MANIFEST.txt
cp "$REPO/station/START_HERE.txt" "$DISC/START_HERE.txt" 2>/dev/null
du -sh "$DISC" | tee -a "$LOG"
if [ $fail = 0 ]; then say "BUNDLE OK -> $DISC"; else say "BUNDLE INCOMPLETE (see FAILED lines above)"; fi
echo; echo "Finished. You can close this window."
