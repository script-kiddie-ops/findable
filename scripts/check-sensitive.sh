#!/usr/bin/env bash
# Refuse unpublished paths and literals from .sensitive-denylist.
# ADR-0034. Prints the file and the line number, not the line text.
set -euo pipefail

root=$(git rev-parse --show-toplevel)
cd "$root"

mode=${1:-}
if [[ "$mode" != "--staged" && "$mode" != "--push" && "$mode" != "--publishable" ]]; then
  echo "usage: scripts/check-sensitive.sh --staged|--push|--publishable" >&2
  exit 2
fi

fail=0
denylist="$root/.sensitive-denylist"
clean=$(mktemp)
trap 'rm -f "$clean"' EXIT

if [[ -f "$denylist" ]]; then
  while IFS= read -r line || [[ -n "$line" ]]; do
    [[ "$line" =~ ^[[:space:]]*# ]] && continue
    trim=${line#"${line%%[![:space:]]*}"}
    trim=${trim%"${trim##*[![:space:]]}"}
    [[ -z "$trim" ]] && continue
    [[ ${#trim} -lt 3 ]] && continue
    printf '%s\n' "$trim" >> "$clean"
  done < "$denylist"
fi

note() {
  echo "sensitive-data check: $*" >&2
  fail=1
}

check_path() {
  local path=$1
  case "$path" in
    docs/conversations|docs/conversations/*|.sensitive-denylist|.env|*/.env|.cursor/mcp.json)
      note "unpublished path: $path"
      return
      ;;
    .env.*|*/.env.*)
      case "$path" in
        *.env.example) ;;
        *) note "unpublished path: $path" ;;
      esac
      ;;
  esac
}

scan_file() {
  local path=$1
  local blob=$2
  [[ -s "$clean" ]] || return 0
  [[ -f "$blob" ]] || return 0
  local numbers
  numbers=$(grep -I -i -F -n -f "$clean" "$blob" | cut -d: -f1 || true)
  [[ -n "$numbers" ]] || return 0
  local n
  while IFS= read -r n; do
    [[ -n "$n" ]] || continue
    note "personal denylist: $path:$n"
  done <<< "$numbers"
}

scan_staged_path() {
  local path=$1
  local blob
  blob=$(mktemp)
  if git show ":$path" > "$blob" 2>/dev/null; then
    scan_file "$path" "$blob"
  fi
  rm -f "$blob"
}

scan_rev_path() {
  local rev=$1
  local path=$2
  local blob
  blob=$(mktemp)
  if git show "$rev:$path" > "$blob" 2>/dev/null; then
    scan_file "$path" "$blob"
  fi
  rm -f "$blob"
}

scan_worktree_path() {
  local path=$1
  [[ -f "$path" ]] || return 0
  scan_file "$path" "$path"
}

refs_file=$(mktemp)
trap 'rm -f "$clean" "$refs_file"' EXIT

collect_push_paths() {
  local local_sha remote_sha
  while read -r _local_ref local_sha _remote_ref remote_sha; do
    [[ -n "${local_sha:-}" ]] || continue
    if [[ "$local_sha" == 0000000000000000000000000000000000000000 ]]; then
      continue
    fi
    if [[ "$remote_sha" == 0000000000000000000000000000000000000000 ]]; then
      git ls-tree -r --name-only "$local_sha"
    else
      git diff --name-only --diff-filter=ACMR "$remote_sha" "$local_sha"
    fi
  done < "$refs_file"
}

case "$mode" in
  --staged)
    while IFS= read -r -d '' path; do
      check_path "$path"
      scan_staged_path "$path"
    done < <(git diff --cached --name-only --diff-filter=ACMR -z)
    ;;
  --push)
    cat > "$refs_file"
    while IFS= read -r path; do
      [[ -n "$path" ]] || continue
      check_path "$path"
    done < <(collect_push_paths)
    while read -r _local_ref local_sha _remote_ref remote_sha; do
      [[ -n "${local_sha:-}" ]] || continue
      [[ "$local_sha" == 0000000000000000000000000000000000000000 ]] && continue
      if [[ "$remote_sha" == 0000000000000000000000000000000000000000 ]]; then
        while IFS= read -r path; do
          [[ -n "$path" ]] || continue
          scan_rev_path "$local_sha" "$path"
        done < <(git ls-tree -r --name-only "$local_sha")
      else
        while IFS= read -r path; do
          [[ -n "$path" ]] || continue
          scan_rev_path "$local_sha" "$path"
        done < <(git diff --name-only --diff-filter=ACMR "$remote_sha" "$local_sha")
      fi
    done < "$refs_file"
    ;;
  --publishable)
    while IFS= read -r -d '' path; do
      check_path "$path"
      scan_worktree_path "$path"
    done < <(git ls-files --cached --others --exclude-standard -z)
    ;;
esac

exit "$fail"
