#!/usr/bin/env bash
# Live data lives on the `data` branch, checked out into $LIVE_DATA_DIR.
# Usage: data_branch.sh checkout | data_branch.sh push "<commit message>"
# Needs GITHUB_TOKEN (contents: write) and GITHUB_REPOSITORY (set by Actions).
set -euo pipefail
DIR="${LIVE_DATA_DIR:-live_data}"
URL="${DATA_REMOTE_URL:-https://x-access-token:${GITHUB_TOKEN:-}@github.com/${GITHUB_REPOSITORY:-}.git}"  # override for local testing

case "$1" in
  checkout)
    if git ls-remote --exit-code --heads "$URL" data >/dev/null; then
      git clone --quiet --depth 1 --branch data --single-branch "$URL" "$DIR"
    else
      echo "data branch not found; creating it"
      git init --quiet -b data "$DIR"
      git -C "$DIR" remote add origin "$URL"
    fi
    ;;
  push)
    cd "$DIR"
    git config user.name "github-actions[bot]"
    git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
    git add -A
    if git diff --cached --quiet; then
      echo "no data changes"
      exit 0
    fi
    git commit --quiet -m "$2"
    git push --quiet origin HEAD:data
    ;;
  *)
    echo "usage: $0 checkout | push <message>" >&2
    exit 2
    ;;
esac
