#!/bin/zsh
# Double-click this file to open BluePrint. Then pick a folder or paste a repository link.
cd "$(dirname "$0")"
# uv picks a Python that is new enough; the one that comes with a Mac can be too old.
PATH="$PATH:$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin"
if ! command -v uv >/dev/null; then
  echo "BluePrint needs uv. Install it from https://docs.astral.sh/uv/ and open this file again."
  exit 1
fi
uv run --no-dev python -m blueprint "$@"
