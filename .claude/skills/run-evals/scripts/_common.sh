#!/usr/bin/env bash
# Shared helpers for run-case.sh, run-set.sh and probe.sh. Sourced, never executed.
#
# Nothing account- or machine-specific lives here: the Claude config dir that
# eval runs are billed to is discovered at runtime (resolve_config_dir).

die() { printf 'run-evals: %s\n' "$*" >&2; exit 1; }

# Print the calling script's header comment (from line 2 to the first line that is not a
# comment) as its usage, then exit 64. A message, when given, comes first.
usage_exit() {
  local script=$1; shift
  [ $# -eq 0 ] || printf 'run-evals: %s\n' "$*" >&2
  awk 'NR == 1 { next } /^#/ { print; next } { exit }' "$script" >&2
  exit 64
}

# Print the path of the plugin's evalrun.py (config check, post-run checks, bare stub).
evalrun_of() {
  local f="$1/evals/evalrun.py"
  [ -f "$f" ] || die "no $f: the run needs its config check and post-run checks (ADR 0036)"
  printf '%s\n' "$f"
}

# True when plugin dir $2 is a tracked plugin of the git repository that holds script dir $1:
# the same top level, and its .claude-plugin/plugin.json in the index. A nested repository,
# an untracked dir and a dir outside are not. It reads the index, not the content: a local
# change, an untracked file inside the plugin and a checked-out foreign branch all pass.
# The GIT_* variables of the caller's shell never name the repository.
own_plugin() {
  local git=(env -u GIT_DIR -u GIT_WORK_TREE -u GIT_INDEX_FILE -u GIT_COMMON_DIR git)
  local top dir
  top=$("${git[@]}" -C "$1" rev-parse --show-toplevel 2>/dev/null) || return 1
  dir=$(cd "$2" && pwd -P) || return 1
  [ "$("${git[@]}" -C "$dir" rev-parse --show-toplevel 2>/dev/null)" = "$top" ] || return 1
  case "$dir" in "$top"/*) ;; *) return 1 ;; esac
  "${git[@]}" --literal-pathspecs -C "$top" ls-files --error-unmatch -- \
    "${dir#"$top"/}/.claude-plugin/plugin.json" >/dev/null 2>&1
}

# Print the Claude config dir to bill eval runs to. Resolution order:
#   1. --config-dir DIR (passed in as $1)
#   2. $EVAL_CONFIG_DIR   — set this in your shell profile to the account that should pay
#   3. $CLAUDE_CONFIG_DIR — whatever the current shell has set
#   4. ~/.claude
resolve_config_dir() {
  local dir="${1:-${EVAL_CONFIG_DIR:-${CLAUDE_CONFIG_DIR:-$HOME/.claude}}}"
  [ -n "$dir" ] || die "cannot resolve a Claude config dir: pass --config-dir DIR or set EVAL_CONFIG_DIR"
  dir="${dir/#\~/$HOME}"
  dir="${dir/#\$HOME/$HOME}"
  dir="${dir/#\$\{HOME\}/$HOME}"
  [ -d "$dir" ] || die "config dir does not exist: $dir"
  printf '%s\n' "$dir"
}

# Refuse to run while the Xcode git shim would be the git the agent sandbox sees.
check_git() {
  [ "${EVAL_SKIP_GIT_CHECK:-}" = 1 ] && return 0
  local first
  first=$(command -v git || true)
  [ -n "$first" ] || die "git not found on PATH"
  case "$first" in
    /usr/bin/git) die "first git on PATH is the Xcode shim ($first), which the agent sandbox blocks; brew install git and put /opt/homebrew/bin first on PATH (EVAL_SKIP_GIT_CHECK=1 overrides)" ;;
    /opt/homebrew/bin/git|/usr/local/bin/git) ;;
    *) printf 'run-evals: warning: first git on PATH is %s, not Homebrew git\n' "$first" >&2 ;;
  esac
}

# A scratch HOME: the harness scans $HOME for credential stores that
# contain symlinks (Docker Desktop's ~/.docker does) and refuses Bash-granting
# runs when it finds one. The scratch HOME holds no credential store. On macOS
# it links the login keychain and its security plist when the real HOME has
# them: an account whose login lives in the keychain is "Not logged in" without
# them. Nothing else is linked; removing the scratch HOME removes only the links.
make_scratch_home() {
  local h
  h=$(mktemp -d "${TMPDIR:-/tmp}/eval-home.XXXXXX") || return 1
  # On a failure the dir goes before the return: the caller's EXIT trap is not set yet.
  if [ -d "$HOME/Library/Keychains" ]; then
    { mkdir -p "$h/Library" && ln -s "$HOME/Library/Keychains" "$h/Library/Keychains"; } \
      || { rm -rf "$h"; return 1; }
    if [ -f "$HOME/Library/Preferences/com.apple.security.plist" ]; then
      { mkdir -p "$h/Library/Preferences" \
        && ln -s "$HOME/Library/Preferences/com.apple.security.plist" "$h/Library/Preferences/"; } \
        || { rm -rf "$h"; return 1; }
    fi
  fi
  printf '%s\n' "$h"
}

# Print $PATH without every directory that holds an executable `codegraph`, so the
# agent sandbox runs shipgate's regex fallback. The harness drops unknown variables
# such as SHIPGATE_CODEGRAPH_BIN from the agent's environment, but it passes PATH.
path_without_codegraph() {
  local out="" dir
  local IFS=:
  for dir in $PATH; do
    [ -n "$dir" ] && [ -x "$dir/codegraph" ] && continue
    out="${out:+$out:}$dir"
  done
  printf '%s\n' "$out"
}
