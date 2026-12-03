#!/usr/bin/env bash
# Start the Snyk MCP from the repository root. ADR-0016.
# The MCP environment sets SNYK_MCP_PROFILE=lite. This script does not set a token.
set -euo pipefail

# The agent daemon starts this file with a cwd outside the repository.
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
root=$(git -C "$here" rev-parse --show-toplevel)
cd "$root"

if ! command -v snyk >/dev/null 2>&1; then
  echo "snyk is not on PATH. Once per machine: npm install -g snyk@latest" >&2
  exit 1
fi

exec snyk mcp -t stdio
