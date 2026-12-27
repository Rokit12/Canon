#!/usr/bin/env bash
# Cut a branch for the second coding agent that cannot know a decision except from Meko.
#   scripts/isolated_branch.sh <base-commit> <branch> <term> [<term> ...]
# e.g. scripts/isolated_branch.sh HEAD~1 opencode-ord-202 tenacity
# The branch starts at <base-commit>; every committed and working-tree mention of each term is removed
# in a commit of its own, and the script refuses to finish if `git grep` still finds one in HEAD or on disk.
# (The Nov 29 run cut the branch by hand and left tenacity in the committed requirements file.)
set -euo pipefail
base=$1; branch=$2; shift 2
git switch -c "$branch" "$base"
for term in "$@"; do
  files=$(git grep -l -i -- "$term" || true)
  for f in $files; do
    grep -v -i -- "$term" "$f" > "$f.tmp" && mv "$f.tmp" "$f"
  done
done
git add -A && git commit -q -m "isolate: remove mentions of $* (the agent must learn them from Meko)" || true
for term in "$@"; do
  if git grep -q -i -- "$term" HEAD || grep -r -q -i --exclude-dir=.git -- "$term" .; then
    echo "still found '$term': not isolated" >&2; exit 1
  fi
done
echo "branch $branch is isolated from: $*"
