#!/usr/bin/env bash
# Point .git/hooks at .githooks. Does not change git configuration. ADR-0034.
set -euo pipefail

root=$(git rev-parse --show-toplevel)
cd "$root"
mkdir -p .git/hooks
for hook in pre-commit pre-push; do
  ln -sfn "../../.githooks/$hook" ".git/hooks/$hook"
done
echo "hooks installed: pre-commit, pre-push"
