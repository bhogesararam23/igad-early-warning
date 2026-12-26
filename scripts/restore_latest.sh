#!/usr/bin/env bash
# Take the data of the last automatic refresh, unless main has changed the archive since.
# The data-latest branch is always one commit on top of the main commit it was built from.
set -euo pipefail
cd "$(dirname "$0")/.."

# Assigned on its own, so that a network error stops the script instead of looking like a missing branch.
published=$(git ls-remote origin refs/heads/data-latest)
if [ -z "$published" ]; then
  echo "No published data yet. Starting from main."
  exit 0
fi
git fetch --quiet origin refs/heads/data-latest
latest=$(git rev-parse FETCH_HEAD)
if git diff --quiet "$latest^" HEAD -- data/raw data/catalog; then
  git checkout "$latest" -- data/raw
  echo "Continuing from $(git log -1 --format=%s "$latest")"
else
  echo "The archive on main changed since the last refresh. Starting from main."
fi
