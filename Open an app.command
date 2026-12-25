#!/bin/zsh
# Double-click this file and pick a project folder. BluePrint makes a page for it and opens it.
cd "$(dirname "$0")"
# uv picks a Python that is new enough; the one that comes with a Mac can be too old.
PATH="$PATH:$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin"
if ! command -v uv >/dev/null; then
  echo "BluePrint needs uv. Install it from https://docs.astral.sh/uv/ and open this file again."
  exit 1
fi
folder="${1:-$(osascript -e 'POSIX path of (choose folder with prompt "Which app do you want to explore?")')}"
[ -n "$folder" ] && uv run --no-dev python -m blueprint "$folder"
