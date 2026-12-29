#!/bin/sh
# Turns the two hooks on for this clone, once.
set -e
cd "$(git rev-parse --show-toplevel)"
if other=$(git config core.hooksPath); then
  echo "your git takes its hooks from $other, so ours would never run. Nothing was changed."
  echo "Run python3 tests/run.py quick before a commit, and python3 tests/run.py before a push."; exit 0
fi
D=$(git rev-parse --git-path hooks); mkdir -p "$D"
for name in pre-commit pre-push; do
  [ ! -e "$D/$name" ] || [ -L "$D/$name" ] || { echo "you already have $D/$name: nothing was changed"; exit 1; }
done
for name in pre-commit pre-push; do ln -sf "$PWD/tests/hooks/$name" "$D/$name"; done
echo "hooks are on: a look of two seconds before each commit, ten seconds before a push"
