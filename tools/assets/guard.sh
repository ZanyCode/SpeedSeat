#!/usr/bin/env bash
# Stops large assets that would land in normal Git: this repository is public, and what was pushed once stays in its history.
# Looks at the index, so in a hook at what is about to be committed. Runs as the pre-commit hook that
# tools/assets/setup.ps1 installs, and on GitHub (.github/workflows/check-assets.yml). See flightsim-unreal/README.md, "Assets".
cd "$(git rev-parse --show-toplevel)" || exit 1
big=$(git -c core.quotepath=off ls-files -s | sed -E 's/^[0-9]+ ([0-9a-f]+) [0-9]\t/\1 /' |
      git cat-file --batch-check='%(objectsize) %(rest)' | awk '$1 > 1024')      # an LFS pointer has about 130 bytes
raw=$(sed -E 's/^[0-9]+ //' <<<"$big" | git -c core.quotepath=off check-attr --cached --stdin filter | sed -n 's/: filter: lfs$//p')
# files that no LFS rule covers
large=$(awk '$1 > 1048576' <<<"$big" | sed -E 's/^[0-9]+ //' | grep '^flightsim-unreal/' | grep -vxF -- "${raw:-/}")
[ -z "$raw$large" ] && exit 0
{
  echo
  echo "STOP: these assets would go into the public Git history instead of Git LFS:"
  [ -n "$raw" ] && sed 's/^/  /' <<<"$raw" && cat <<'TXT'
Git LFS was not active when they were added. Run this, then commit again:
  git lfs install
  git rm --cached -f <file>
  git add <file>
TXT
  [ -n "$large" ] && sed 's/^/  /' <<<"$large" && cat <<'TXT'
They are larger than 1 MB and no rule sends them to Git LFS. Put them under flightsim-unreal/Content/Added/, or add their
type to flightsim-unreal/.gitattributes; then "git rm --cached -f <file>", "git add <file>" and commit again.
TXT
  echo 'More: flightsim-unreal/README.md, "Assets".'
} >&2
exit 1
