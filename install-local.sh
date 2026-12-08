#!/usr/bin/env bash

set -euo pipefail

script_path=${BASH_SOURCE[0]}
while [[ -L $script_path ]]; do
  link=$(readlink "$script_path")
  if [[ $link == /* ]]; then
    script_path=$link
  else
    script_path="$(dirname "$script_path")/$link"
  fi
done
repo_root=$(CDPATH='' cd -- "$(dirname -- "$script_path")" && pwd -P)

for arg in "$@"; do
  case $arg in
    --client|--rollback|--harness|--client=*|--rollback=*|--harness=*)
      exec python3 -B "$repo_root/adapters/install.py" "$@" ;;
  esac
done

mode='link'
dry_run=0
skill_name=
target_root=${CODEX_HOME:-${HOME:?HOME must be set}/.codex}/skills

usage() {
  cat <<'EOF'
Usage: ./install-local.sh [options] [skill-name]

Rust harness: --client {opencode,codex,antigravity} (repeatable), --dry-run,
  --migrate-opencode (archive exact audited originals), --sync-antigravity,
  or --rollback RECEIPT [--dry-run].

Legacy single-root installer: install or replace a skill from this repository.
Omit skill-name to install the general skills. Use --client for the Rust harness.

Options:
  --link              Link the repository skill into the target (default).
  --copy              Install an independent copy of the skill.
  --target-root DIR   Skill root (default: ${CODEX_HOME:-$HOME/.codex}/skills).
  --dry-run           Print the planned changes without modifying files.
  -h, --help          Show this help.

Existing destinations are moved to <target-root>.backups before replacement.
EOF
}

die() {
  printf 'error: %s\n' "$*" >&2
  exit 1
}

path_exists() {
  [[ -e $1 || -L $1 ]]
}

next_backup_path() {
  local backup_root=$1
  local name=$2
  local timestamp candidate suffix

  timestamp=$(date '+%Y%m%d-%H%M%S')
  candidate="$backup_root/$name-$timestamp"
  suffix=1
  while path_exists "$candidate"; do
    candidate="$backup_root/$name-$timestamp-$suffix"
    suffix=$((suffix + 1))
  done
  printf '%s\n' "$candidate"
}

is_harness_skill() {
  local name=$1
  [[ $name == rust-* && -f "$repo_root/adapters/opencode/commands/rust/${name#rust-}.md" ]] ||
    [[ $name == fe-engineering || $name == fe-performance ]] ||
    [[ $name == fe-* && -f "$repo_root/adapters/opencode/commands/fe/${name#fe-}.md" ]] ||
    grep -Fq "skills/$name/SKILL.md" "$repo_root/adapters/opencode/legacy-sha256.json"
}

while (($# > 0)); do
  case $1 in
    --link)
      mode='link'
      ;;
    --copy)
      mode='copy'
      ;;
    --target-root)
      shift
      (($# > 0)) || die '--target-root requires a directory'
      target_root=$1
      ;;
    --dry-run)
      dry_run=1
      ;;
    -h | --help)
      usage
      exit 0
      ;;
    --)
      shift
      break
      ;;
    -*)
      die "unknown option: $1"
      ;;
    *)
      [[ -z $skill_name ]] || die 'exactly one skill name is required'
      skill_name=$1
      ;;
  esac
  shift
done

if (($# > 0)); then
  [[ -z $skill_name ]] || die 'exactly one skill name is required'
  skill_name=$1
  shift
fi
(($# == 0)) || die 'exactly one skill name is required'

[[ -n $target_root && $target_root != / ]] || die 'target root must not be empty or /'

if [[ -z $skill_name ]]; then
  discovered_skills=()
  for candidate in "$repo_root"/*; do
    [[ -d $candidate && -f $candidate/SKILL.md ]] || continue
    candidate_name=${candidate##*/}
    [[ $candidate_name =~ ^[a-z0-9][a-z0-9-]*$ ]] ||
      die "invalid repository skill name: $candidate_name"
    is_harness_skill "$candidate_name" && continue
    discovered_skills+=("$candidate_name")
  done

  ((${#discovered_skills[@]} > 0)) || die 'no repository skills found'
  install_args=("--$mode" --target-root "$target_root")
  ((dry_run == 0)) || install_args+=(--dry-run)

  printf 'Installing %d skill(s)\n' "${#discovered_skills[@]}"
  for discovered_skill in "${discovered_skills[@]}"; do
    "$repo_root/install-local.sh" "${install_args[@]}" "$discovered_skill"
  done
  exit 0
fi

[[ $skill_name =~ ^[a-z0-9][a-z0-9-]*$ ]] || die "invalid skill name: $skill_name"

if is_harness_skill "$skill_name"; then
  die 'use --client for the Rust/frontend harnesses and their adapters'
fi

source_dir="$repo_root/$skill_name"
destination="$target_root/$skill_name"
backup_root="${target_root}.backups"

[[ -d $source_dir && -f $source_dir/SKILL.md ]] ||
  die "repository skill not found: $source_dir"

if [[ -d $destination ]]; then
  resolved_destination=$(CDPATH='' cd -- "$destination" && pwd -P)
  if [[ $resolved_destination == "$source_dir" ]]; then
    if [[ $mode == link && -L $destination ]]; then
      printf 'Already linked: %s -> %s\n' "$destination" "$source_dir"
      exit 0
    fi
    [[ -L $destination ]] || die 'target resolves to the repository source directory'
  fi
fi

backup_path=
if path_exists "$destination"; then
  backup_path=$(next_backup_path "$backup_root" "$skill_name")
fi

if ((dry_run)); then
  [[ -z $backup_path ]] || printf 'Would move: %s -> %s\n' "$destination" "$backup_path"
  if [[ $mode == link ]]; then
    printf 'Would link: %s -> %s\n' "$destination" "$source_dir"
  else
    printf 'Would copy: %s -> %s\n' "$source_dir" "$destination"
  fi
  exit 0
fi

mkdir -p "$target_root"
staging_dir=$(mktemp -d "$target_root/.${skill_name}.install.XXXXXX")
staged_skill="$staging_dir/$skill_name"
cleanup_staging() {
  if [[ -n ${staging_dir:-} && -d $staging_dir ]]; then
    rm -rf "$staging_dir"
  fi
}
trap cleanup_staging EXIT

if [[ $mode == link ]]; then
  ln -s "$source_dir" "$staged_skill"
else
  mkdir "$staged_skill"
  cp -R "$source_dir/." "$staged_skill/"
fi

if [[ -n $backup_path ]]; then
  mkdir -p "$backup_root"
  mv "$destination" "$backup_path"
fi

restore_backup() {
  if [[ -n $backup_path ]] && ! path_exists "$destination" && path_exists "$backup_path"; then
    mv "$backup_path" "$destination"
  fi
}

if ! mv "$staged_skill" "$destination"; then
  restore_backup
  die "failed to install skill: $skill_name"
fi
rmdir "$staging_dir"
staging_dir=

printf 'Installed (%s): %s -> %s\n' "$mode" "$source_dir" "$destination"
[[ -z $backup_path ]] || printf 'Previous installation: %s\n' "$backup_path"
