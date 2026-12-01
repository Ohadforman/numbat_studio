#!/bin/bash
# Creates a PRIVATE GitHub repo "numbat_studio" under your account and pushes the code.
cd "$(dirname "$0")"
caffeinate -dimsu -w $$ &  # keep the Mac and its display awake until this script ends
LOG="$(pwd)/github_upload.log"
exec > >(tee "$LOG") 2>&1
export GH_CONFIG_DIR="$HOME/Library/Application Support/gh-cli"; mkdir -p "$GH_CONFIG_DIR"
export PATH="/opt/homebrew/bin:/usr/local/bin:/opt/local/bin:$PATH"
echo "== GitHub upload $(date) =="
if ! command -v gh >/dev/null; then
  echo "GitHub CLI (gh) not found - installing it"
  if command -v brew >/dev/null; then brew install gh
  elif command -v port >/dev/null; then sudo port install gh
  else
    echo "Downloading gh for macOS"
    U=$(curl -s https://api.github.com/repos/cli/cli/releases/latest | grep -o 'https://[^"]*macOS_universal.zip' | head -1)
    mkdir -p "$HOME/.local/gh" && curl -L -o /tmp/gh.zip "$U" && unzip -oq /tmp/gh.zip -d "$HOME/.local/gh"
    export PATH="$(dirname "$(find "$HOME/.local/gh" -name gh -type f -perm -u+x | head -1)"):$PATH"
  fi
fi
command -v gh >/dev/null || { echo "GH_FAIL: could not get the gh tool"; read -p "Press Enter to close"; exit 1; }
if ! gh auth status >/dev/null 2>&1; then
  echo ""; echo ">>> Sign in to GitHub: press Enter, a browser opens, paste the code shown here <<<"
  gh auth login --hostname github.com --git-protocol https --web || { echo "GH_FAIL: sign-in"; read -p "Press Enter"; exit 1; }
fi
gh auth setup-git
USER=$(gh api user --jq .login); echo "Signed in as: $USER"
if git remote get-url origin >/dev/null 2>&1; then
  git push -u origin main
elif gh repo view "$USER/numbat_studio" >/dev/null 2>&1; then
  git remote add origin "https://github.com/$USER/numbat_studio.git" && git push -u origin main
else
  gh repo create numbat_studio --private --source . --remote origin --push \
     --description "NumBAT Studio: SBS fibre simulation, dataset generation and offline station kit"
fi
echo ""
if git ls-remote origin main >/dev/null 2>&1; then
  echo "UPLOAD OK -> https://github.com/$USER/numbat_studio"
  echo "Clone on the other computer:  git clone https://github.com/$USER/numbat_studio.git"
else echo "GH_FAIL: push did not reach GitHub (see above)"; fi
read -p "Press Enter to close"
