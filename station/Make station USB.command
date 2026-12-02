#!/bin/bash
# Double-click in Finder with the USB drive plugged in: writes everything the offline station
# needs onto the drive (latest committed code + offline bundle), checks every file, done.
# On the station: run  numbat_studio\station\install_station.bat  from the drive (or a copy of it).
cd "$(dirname "$0")/.." || exit 1
caffeinate -dimsu -w $$ &
REPO="$(pwd)"
say() { echo "[$(date +%H:%M:%S)] $*"; }
# target: the single external drive under /Volumes, else a folder on the Desktop
VOLS=()
for v in /Volumes/*; do [ -d "$v" ] && [ "$(basename "$v")" != "Macintosh HD" ] && [ -w "$v" ] && VOLS+=("$v"); done
if [ ${#VOLS[@]} -eq 1 ]; then TARGET="${VOLS[0]}/SBS_station"
elif [ ${#VOLS[@]} -gt 1 ]; then say "More than one drive: ${VOLS[*]} - unplug the others and run again"; read -p "Enter"; exit 1
else TARGET="$HOME/Desktop/SBS_station"; say "No USB drive found - writing to the Desktop instead"; fi
say "Target: $TARGET"
mkdir -p "$TARGET/numbat_studio" || { say "USB_FAIL cannot write $TARGET"; read -p "Enter"; exit 1; }
say "== 1. code (latest commit, no data) =="
VER=$(git describe --always --dirty 2>/dev/null || echo unknown)
rm -rf "$TARGET/numbat_studio.new"; mkdir -p "$TARGET/numbat_studio.new"
git archive HEAD | tar -x -C "$TARGET/numbat_studio.new" || { say "USB_FAIL git archive"; read -p "Enter"; exit 1; }
echo "$VER" > "$TARGET/numbat_studio.new/VERSION.txt"
rm -rf "$TARGET/numbat_studio"; mv "$TARGET/numbat_studio.new" "$TARGET/numbat_studio"
say "code version $VER"
say "== 2. offline bundle (3.4 GB, only changed files are copied) =="
SRC="$REPO/_station_disc/offline_bundle"
[ -f "$SRC/MANIFEST.txt" ] || { say "USB_FAIL no bundle on this Mac - run station/build_offline_bundle.command"; read -p "Enter"; exit 1; }
rsync -rt --size-only --delete --info=progress2 "$SRC/" "$TARGET/offline_bundle/" 2>/dev/null || rsync -rt --size-only --delete "$SRC/" "$TARGET/offline_bundle/"
cp "$REPO/station/START_HERE.txt" "$TARGET/START_HERE.txt" 2>/dev/null
say "== 3. checking every file on the drive =="
( cd "$TARGET" && shasum -a 256 -c offline_bundle/MANIFEST.txt --quiet ) && OK=1 || OK=0
sync
if [ $OK = 1 ]; then
  say "USB READY: $TARGET  (code $VER)"
  echo "On the station: open SBS_station\\numbat_studio\\station and double-click install_station.bat"
else say "USB_FAIL checksum errors above - run this again"; fi
read -p "Press Enter to close"
