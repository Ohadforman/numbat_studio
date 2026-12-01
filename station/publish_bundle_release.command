#!/bin/bash
# Makes the GitHub repo public and uploads _station_disc/offline_bundle as release assets,
# so any internet computer can get everything with: git clone + station\fetch_offline_bundle.bat
cd "$(dirname "$0")/.."
caffeinate -dimsu -w $$ &  # keep the Mac and its display awake until this script ends
REPO_DIR="$(pwd)"; LOG="$REPO_DIR/station/publish_release.log"
exec > >(tee "$LOG") 2>&1
export GH_CONFIG_DIR="$HOME/Library/Application Support/gh-cli"
export PATH="/opt/homebrew/bin:/usr/local/bin:/opt/local/bin:$PATH"
say() { echo "[$(date +%H:%M:%S)] $*"; }
SRC="$REPO_DIR/_station_disc/offline_bundle"; STAGE="$REPO_DIR/_station_disc/_release_assets"
TAG="bundle-$(date +%Y.%m.%d)"; GHREPO=$(gh repo view --json nameWithOwner -q .nameWithOwner) || { say "PUB_FAIL gh not signed in - run Upload to GitHub.command"; read -p "Enter"; exit 1; }
say "repo $GHREPO  tag $TAG"
say "== 1. Make the repo public =="
gh repo edit "$GHREPO" --visibility public --accept-visibility-change-consequences && say "public"
say "== 2. Stage assets (flat names, files > 1.9 GB split) =="
[ -f "$SRC/MANIFEST.txt" ] || { say "PUB_FAIL no bundle - run build_offline_bundle.command"; read -p "Enter"; exit 1; }
rm -rf "$STAGE"; mkdir -p "$STAGE"
TSV="$REPO_DIR/station/bundle_assets.tsv"; printf 'asset\tpath\tpart\n' > "$TSV"
i=0
cd "$SRC/.."
while IFS= read -r rel; do
  i=$((i+1)); base=$(printf 'a%03d_%s' $i "$(basename "$rel" | sed 's/[^A-Za-z0-9._-]/_/g')")
  size=$(stat -f %z "$rel")
  if [ "$size" -gt 1900000000 ]; then
    split -b 1900m -a 2 "$rel" "$STAGE/$base.part"
    for f in $(ls "$STAGE" | grep "^$base.part" | sort); do printf '%s\t%s\t%s\n' "$f" "$rel" "${f##*.part}" >> "$TSV"; done
  else
    ln "$rel" "$STAGE/$base" 2>/dev/null || cp "$rel" "$STAGE/$base"
    printf '%s\t%s\t-\n' "$base" "$rel" >> "$TSV"
  fi
done < <(find offline_bundle -type f | sort)
cd "$REPO_DIR"; echo "$TAG" > station/bundle_release.txt
cp "$TSV" "$STAGE/bundle_assets.tsv"
say "$(($(wc -l < "$TSV")-1)) assets, $(du -sh "$STAGE" | cut -f1)"
say "== 3. Create release + upload (resumable: re-run to finish) =="
gh release view "$TAG" -R "$GHREPO" >/dev/null 2>&1 || gh release create "$TAG" -R "$GHREPO" --title "Offline station bundle $TAG" \
  --notes "Windows offline bundle (Python, wheels incl. PyTorch cu128, Gmsh, NumBAT, VC++). Get it with station\\fetch_offline_bundle.bat"
have=$(gh release view "$TAG" -R "$GHREPO" --json assets -q '.assets[] | "\(.name) \(.size)"')
fail=0
for f in $(ls "$STAGE" | sort); do
  sz=$(stat -f %z "$STAGE/$f")
  if echo "$have" | grep -qx "$f $sz"; then continue; fi
  say "upload $f ($((sz/1048576)) MB)"
  ok=0; for t in 1 2 3; do if gh release upload "$TAG" "$STAGE/$f" -R "$GHREPO" --clobber; then ok=1; break; fi; say "retry $t"; sleep 5; done
  [ $ok = 1 ] || { fail=1; say "FAILED $f"; }
done
n=$(gh release view "$TAG" -R "$GHREPO" --json assets -q '.assets | length'); want=$(ls "$STAGE" | wc -l | tr -d ' ')
say "release has $n / $want assets"
say "== 4. Commit asset list =="
git add station/bundle_assets.tsv station/bundle_release.txt && git commit -q -m "Bundle release $TAG asset list" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01T31gzfhsvAhhAYbyik47wC" && git push -q && say "pushed"
if [ "$n" = "$want" ] && [ $fail = 0 ]; then
  say "RELEASE OK -> https://github.com/$GHREPO/releases/tag/$TAG"
  echo "On the internet computer:  git clone https://github.com/$GHREPO.git   then  numbat_studio\\station\\fetch_offline_bundle.bat"
else say "PUB_FAIL incomplete upload - run this script again (it only uploads what is missing)"; fi
read -p "Press Enter to close"
