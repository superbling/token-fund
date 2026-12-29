#!/bin/sh
# Commit what was read and built, and push it, also when somebody else pushed in the meantime: reading takes a quarter of an
# hour, and it must not be for nothing. Usage: .github/keep.sh "what this is"
set -eu
cd "$(dirname "$0")/.."
kept="data lists badges donors certificates assets README.md README.zh-CN.md"
if [ -z "$(git status --porcelain -- $kept)" ]; then echo "Nothing changed"; exit 0; fi
git add $kept
git commit -q -m "$1"
turn=1
until git push -q origin HEAD:main; do
    if [ $turn -gt 3 ]; then echo "Not pushed after $turn tries; it is committed here." >&2; exit 1; fi
    git fetch -q origin main
    if git merge-base --is-ancestor FETCH_HEAD HEAD; then echo "Refused, and not because of another push." >&2; exit 1; fi
    # Both sides stay, line by line; where they meet, what was read just now counts. Then everything is built again from data/.
    git merge -q --no-commit -X ours -m "$1" FETCH_HEAD
    python3 -m signpost.build
    git add $kept
    git commit -q --no-edit
    turn=$((turn + 1))
done
git log -1 --format="Pushed %h %s"
