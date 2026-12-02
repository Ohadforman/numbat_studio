#!/bin/bash
# Double-click in Finder: puts the offline station bundle INSIDE the git repository so that
# "git clone" (GitHub -> disc -> station) brings everything the station needs.
# Files over 90 MB are split into 90 MB pieces (GitHub refuses files > 100 MB); install_station.bat
# joins them. Pushed in batches below GitHub's 2 GB-per-push limit. Safe to run again (resumes).
cd "$(dirname "$0")/.." || exit 1
caffeinate -dimsu -w $$ &
LOG="$(pwd)/station/put_bundle.log"
exec > >(tee "$LOG") 2>&1
export GH_CONFIG_DIR="$HOME/Library/Application Support/gh-cli"
export PATH="/opt/homebrew/bin:/usr/local/bin:/opt/local/bin:$PATH"
say() { echo "[$(date +%H:%M:%S)] $*"; }
SRC="_station_disc/offline_bundle"; DST="offline_bundle"
[ -f "$SRC/MANIFEST.txt" ] || { say "PUT_FAIL no bundle on this Mac"; read -p "Enter"; exit 1; }
git config http.postBuffer 524288000; git config http.version HTTP/1.1; git config http.lowSpeedLimit 1000; git config http.lowSpeedTime 600
say "== 1. copy bundle into the repo and split big files =="
if [ ! -f "$DST/.split_done" ]; then
  rm -rf "$DST"; mkdir -p "$DST"
  rsync -a "$SRC/" "$DST/"
  find "$DST" -type f -size +90M | while read -r f; do
    say "split $(basename "$f") ($(($(stat -f %z "$f")/1048576)) MB)"
    split -b 90m -a 3 "$f" "$f.part" && rm "$f"
  done
  date > "$DST/.split_done"
fi
say "repo bundle: $(du -sh "$DST" | cut -f1), $(find "$DST" -type f | wc -l | tr -d ' ') files, largest $(find "$DST" -type f -exec stat -f %z {} + | sort -n | tail -1 | awk '{printf "%d MB", $1/1048576}')"
push() { for t in 1 2 3; do git push origin main && return 0; say "push retry $t"; sleep 10; done; return 1; }
say "== 2. commit + push in batches (~250 MB each) =="
batch=(); size=0; n=0
commit_batch() {
  [ ${#batch[@]} -eq 0 ] && return 0
  n=$((n+1)); git add -- "${batch[@]}" .gitattributes .gitignore station 2>/dev/null
  git -c user.name="Ohad Forman" commit -q -m "Offline station bundle in the repository (part $n)

GitHub -> disc -> station: git clone now brings Python, wheels (incl. PyTorch cu128 for the RTX 5070),
Gmsh, NumBAT and the VC++ runtime. Files > 90 MB are split; install_station.bat joins them.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01T31gzfhsvAhhAYbyik47wC" || true
  say "pushing part $n ($((size/1048576)) MB)"; push || { say "PUT_FAIL push part $n - run this again"; read -p "Enter"; exit 1; }
  batch=(); size=0
}
while IFS= read -r f; do
  if git ls-files --error-unmatch -- "$f" >/dev/null 2>&1 && git diff --quiet -- "$f"; then continue; fi  # already committed
  s=$(stat -f %z "$f"); batch+=("$f"); size=$((size+s))
  [ $size -gt 250000000 ] && commit_batch
done < <(find "$DST" -type f ! -name .split_done | sort)
commit_batch
git add -A .gitattributes .gitignore station "$DST" 2>/dev/null; git -c user.name="Ohad Forman" commit -q -m "Offline bundle: finishing files

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01T31gzfhsvAhhAYbyik47wC" 2>/dev/null && push
if [ "$(git status -sb | head -1 | grep -c ahead)" = 0 ]; then
  say "PUT OK - the repository now contains the complete station package"
  echo "Flow: git clone https://github.com/Ohadforman/numbat_studio.git -> disc -> station -> station\\install_station.bat"
else say "PUT_FAIL not everything pushed - run again"; fi
read -p "Press Enter to close"
