#!/usr/bin/env bash
# =============================================================================
# safety-guard.sh - pre-action approval gate for agents working in this repo
# =============================================================================
#
# Derived from an MIT-licensed open source project and adapted for Company
# Brain. See THIRD_PARTY_NOTICES.md at the repo root for the source and licence.
#
# The gate runs before every tool call. It decides, from who is acting and what
# the action can damage, whether the action goes through, goes through with a
# warning, or stops until a person says yes. It matters most when permission
# prompts are off or the agent runs unattended, because then this gate is the
# only thing between the model and the action.
#
# MODES
#   (no args)         pre-action gate. Reads the pending action as JSON on stdin.
#   --session-start   prints the active policy, sweeps expired approvals.
#   --session-end     sweeps every approval so none is inherited by the next run.
#   --synthetic       fires a payload built to block and logs one tagged row,
#                     so an empty audit log can be told apart from a dead gate.
#
# EXIT CODES (the exit code is the API)
#   0  allow. On a warned allow the notice goes to stdout.
#   2  block. The runtime feeds stderr back to the model as a blocking error,
#      so every block message here is written to stderr.
#
# -----------------------------------------------------------------------------
# THE FOUR OPERATION CLASSES (by consequence, not by how technical it feels)
# -----------------------------------------------------------------------------
#   irreversible-outward  Reaches a person outside the company, or moves money.
#                         Sends, replies, publishing, invoices, refunds.
#   production-mutation   Changes a running system other people depend on.
#                         Live SQL, migrations, deploys, live automations, and
#                         changes to this gate's own configuration.
#   destructive-internal  Deletes or bulk-changes internal records. Includes
#                         clearing or deleting from the knowledge graph.
#   reversible-internal   Internal, low blast radius, easily undone. Not
#                         guarded. Routine graph writes are in this class.
#
# -----------------------------------------------------------------------------
# THE TIER MATRIX
# -----------------------------------------------------------------------------
#                     reversible  destructive  production  irreversible
#   owner             allow       WARN+allow   confirm     confirm
#   trusted           allow       confirm      confirm     confirm
#   team              allow       confirm      two-person  two-person
#   unresolved        allow       confirm      two-person  two-person
#
# The owner warning cell is deliberate. A gate that blocks its own author on
# every destructive command gets switched off, and a switched-off gate protects
# nobody. Unresolved is a fallback that behaves as the strictest tier.
#
# -----------------------------------------------------------------------------
# THE KNOWLEDGE GRAPH TOOLS (MCP server "brain")
# -----------------------------------------------------------------------------
#   search_*, get_*                      read                  allowed, silent
#   add_memory, add_triplet,             reversible-internal   allowed, silent
#     summarize_saga                     (additive; an episode can be deleted)
#   delete_episode, delete_entity_edge,  destructive-internal  owner warned,
#     build_communities, clear_graph                           everyone else
#                                                              confirms
#   any other tool on the brain server   destructive-internal  guarded until
#                                                              it is classified
#
# -----------------------------------------------------------------------------
# HARD BLOCKS (no tier and no approval file unlocks these)
# -----------------------------------------------------------------------------
#   Recorded decisions   decisions/ is append-only. A decision file that exists
#                        in the last commit cannot be edited, overwritten, moved
#                        or deleted through the agent. New files are allowed,
#                        and a file that has not been committed yet is a draft
#                        and can still be edited. Outside a git repository any
#                        existing file under decisions/ counts as recorded.
#                        README.md, guide.md and names starting with "_" are
#                        not decisions and are not covered.
#   Two-person tokens    The agent may not create a two-person approval file.
#                        An owner creates it in their own terminal.
#
# -----------------------------------------------------------------------------
# DELIBERATELY NOT GUARDED, AND WHY
# -----------------------------------------------------------------------------
#   Internal team chat           Reversible, internal, low blast radius.
#   Mail drafts and labels       Nothing leaves until a person sends it.
#   Calendar writes              Easily undone.
#   Issues, comments, PRs        Reviewable before they change anything.
#   Reads of any kind            A lookup that needs approval is why teams
#                                switch gates off.
#   Local file edits             Reversible through git. The two exceptions are
#                                recorded decisions and this gate's own files.
#
# KNOWN GAPS, stated plainly:
#   1. A message to a chat channel shared with people outside the company is
#      outward facing, and this gate treats all team chat as internal. If you
#      use shared channels, add that connector to EXPLICIT_RULES.
#   2. Identity comes from the git committer email, so anything that can write
#      the repository config can change the tier. Changing it through the agent
#      is guarded, changing it by hand is not. Tiers and approval files are
#      presence controls, not identity controls.
#   3. The shell patterns are narrow on purpose. A command rewritten to avoid
#      them (a script file, an interpreter one-liner, xargs) can get past the
#      shell rules, including the append-only rule for decisions. Branch
#      protection and review on the remote are the backstop for decisions.
#   4. A connector that runs arbitrary SQL under a bare read name such as
#      "query" looks like a lookup. Put it in EXPLICIT_RULES the day you
#      connect it. Explicit rules are checked before the read allowlist.
#   5. Connector writes (create, update, edit, add and so on) are classed
#      destructive-internal: the owner is warned and everyone else confirms
#      once per payload. If one of them changes a live system in your stack,
#      name it in EXPLICIT_RULES as production-mutation.
#   6. Paths are compared after resolving symlinks in the parent folder. A
#      symlink that points at a decision file from elsewhere is not followed.
#
# -----------------------------------------------------------------------------
# CONFIGURATION (all optional, all environment variables)
# -----------------------------------------------------------------------------
#   SAFETY_GUARD_ROSTER        tier roster path. Default: .claude/safety-roster
#                              in this project, then ~/.claude/safety-roster.
#   SAFETY_GUARD_TTL           approval lifetime in seconds. Default 900.
#   SAFETY_GUARD_APPROVAL_DIR  where approval tokens live. Default
#                              ${TMPDIR:-/tmp}/.claude-safety
#   SAFETY_GUARD_LOG           audit log path. Default ~/.claude/safety-guard.log
#   SAFETY_GUARD_LOG_MAX       rotate above this many bytes. Default 2000000.
#   SAFETY_GUARD_PROJECT_DIR   project root, used to find decisions/. Default:
#                              $CLAUDE_PROJECT_DIR, then the git root of the
#                              working directory, then two levels above this file.
# =============================================================================

MODE="${1:-gate}"

# In gate mode, read the WHOLE input. Do not add a fast path that scans the
# first bytes for a tool marker: a payload with a long session id pushes the
# tool name past any fixed window and the gate then allows everything silently.
# The other modes take no payload and must not wait on stdin.
case "$MODE" in
  gate) INPUT=$(cat) ;;
  *)    INPUT="" ;;
esac

TTL="${SAFETY_GUARD_TTL:-900}"
APPROVAL_DIR="${SAFETY_GUARD_APPROVAL_DIR:-${TMPDIR:-/tmp}/.claude-safety}"
LOG_FILE="${SAFETY_GUARD_LOG:-$HOME/.claude/safety-guard.log}"
LOG_MAX="${SAFETY_GUARD_LOG_MAX:-2000000}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CLAUDE_DIR="$(cd "$SCRIPT_DIR/.." 2>/dev/null && pwd)"

# =============================================================================
# Audit log: one tab-separated row per decision, allows included
# =============================================================================
# Fields: timestamp, identity, tier, action class, operation, decision, detail
# Decisions: warned-owner, allowed-confirm, allowed-two-person, allowed-batch,
#            blocked-confirm, blocked-two-person, blocked-append-only,
#            blocked-self-approval, blocked-dependency, blocked-unparseable,
#            blocked-unparsed, synthetic-block, session-sweep
rotate_log() {
  [ -f "$LOG_FILE" ] || return 0
  local size
  size=$(wc -c < "$LOG_FILE" 2>/dev/null | tr -d ' ')
  [ -z "$size" ] && return 0
  if [ "$size" -gt "$LOG_MAX" ]; then
    tail -n 2000 "$LOG_FILE" > "$LOG_FILE.tmp" 2>/dev/null && mv "$LOG_FILE.tmp" "$LOG_FILE"
  fi
}

log_decision() {
  local action_class="$1" decision="$2" detail="$3"
  # A run started by --synthetic tags its own row, so a probe is never mistaken
  # for a real block.
  if [ -n "${SAFETY_GUARD_SYNTHETIC:-}" ]; then
    case "$decision" in blocked-*) decision="synthetic-block" ;; esac
  fi
  mkdir -p "$(dirname "$LOG_FILE")" 2>/dev/null
  rotate_log
  detail=$(printf '%s' "$detail" | tr '\t\n' '  ' | cut -c1-160)
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
    "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
    "${IDENTITY:-none}" \
    "${USER_TIER:-unresolved}" \
    "$action_class" \
    "${OPERATION:-unknown}" \
    "$decision" \
    "$detail" >> "$LOG_FILE"
}

# =============================================================================
# Dependencies: fail CLOSED, with a one-line install fix, and log the row
# =============================================================================
fail_closed() {
  {
    echo "BLOCKED - the safety gate cannot run, so nothing is allowed through."
    echo ""
    echo "Missing dependency: $1"
    echo "Install it with: $2"
    echo ""
    echo "Tell the user the gate is down and what you were about to do. Never work"
    echo "around this with a raw API call, a different tool, or a rewritten command."
  } >&2
  log_decision "dependency" "blocked-dependency" "missing:$1"
  exit 2
}

command -v jq >/dev/null 2>&1 || fail_closed "jq" "brew install jq   (or: sudo apt install jq)"

if command -v shasum >/dev/null 2>&1; then
  HASH_CMD="shasum -a 256"
elif command -v sha256sum >/dev/null 2>&1; then
  HASH_CMD="sha256sum"
else
  fail_closed "shasum or sha256sum" "brew install coreutils   (or: sudo apt install coreutils)"
fi

# =============================================================================
# Identity and tier
# =============================================================================
# Resolved from the git committer email, lowercased. An identity that does not
# resolve gets the strictest tier, never the friendliest one, because a
# scheduled or unattended run is exactly where identity tends to be missing.
resolve_identity() {
  local email
  email=$(git config user.email 2>/dev/null)
  [ -z "$email" ] && email=$(git config --global user.email 2>/dev/null)
  printf '%s' "$email" | tr '[:upper:]' '[:lower:]'
}

# Built-in tier lists ship EMPTY. Fill the roster file instead. A key present
# in the roster REPLACES the built-in list for that tier.
BUILTIN_OWNERS=""
BUILTIN_TRUSTED=""

ROSTER_PATH=""
find_roster() {
  if [ -n "${SAFETY_GUARD_ROSTER:-}" ]; then
    ROSTER_PATH="$SAFETY_GUARD_ROSTER"
    return
  fi
  if [ -f "$CLAUDE_DIR/safety-roster" ]; then
    ROSTER_PATH="$CLAUDE_DIR/safety-roster"
    return
  fi
  if [ -f "$HOME/.claude/safety-roster" ]; then
    ROSTER_PATH="$HOME/.claude/safety-roster"
    return
  fi
  ROSTER_PATH="$CLAUDE_DIR/safety-roster"
}

roster_value() {
  # Reads "key: a@x.com, b@x.com" and returns " a@x.com b@x.com " lowercased.
  local key="$1" line
  [ -f "$ROSTER_PATH" ] || return 1
  line=$(grep -iE "^[[:space:]]*${key}[[:space:]]*:" "$ROSTER_PATH" 2>/dev/null | head -1)
  [ -z "$line" ] && return 1
  printf ' %s ' "$(printf '%s' "${line#*:}" | tr ',' ' ' | tr -s ' ' | tr '[:upper:]' '[:lower:]' | sed 's/^ *//; s/ *$//')"
}

find_roster
IDENTITY=$(resolve_identity)
OWNERS=$(roster_value owner) || OWNERS=" $BUILTIN_OWNERS "
TRUSTED=$(roster_value trusted) || TRUSTED=" $BUILTIN_TRUSTED "
GUARDED_HOSTS=$(roster_value guarded-hosts) || GUARDED_HOSTS=" "

if [ -z "$IDENTITY" ]; then
  USER_TIER="unresolved"
elif printf '%s' "$OWNERS" | grep -qF " $IDENTITY "; then
  USER_TIER="owner"
elif printf '%s' "$TRUSTED" | grep -qF " $IDENTITY "; then
  USER_TIER="trusted"
else
  USER_TIER="team"
fi

# =============================================================================
# Session modes
# =============================================================================
file_mtime() {
  # GNU form first. On Linux, `stat -f %m` means something else and prints a
  # multi-line block, which would corrupt the age arithmetic. BSD stat rejects
  # -c with nothing on stdout, so this order is clean on both.
  stat -c %Y "$1" 2>/dev/null || stat -f %m "$1" 2>/dev/null || echo 0
}

sweep_approvals() {
  # $1 = "expired" or "all"
  local removed=0 f age
  [ -d "$APPROVAL_DIR" ] || { printf '0'; return 0; }
  for f in "$APPROVAL_DIR"/*; do
    [ -e "$f" ] || continue
    if [ "$1" = "all" ]; then
      rm -f "$f" && removed=$((removed + 1))
    else
      age=$(( $(date +%s) - $(file_mtime "$f") ))
      if [ "$age" -gt "$TTL" ]; then rm -f "$f" && removed=$((removed + 1)); fi
    fi
  done
  printf '%s' "$removed"
}

if [ "$MODE" = "--session-start" ]; then
  removed=$(sweep_approvals expired)
  guard_hash=$($HASH_CMD "${BASH_SOURCE[0]}" 2>/dev/null | cut -c1-12)
  echo "Safety guard active. Identity: ${IDENTITY:-unresolved} (tier: $USER_TIER)."
  if [ -f "$ROSTER_PATH" ]; then
    echo "Roster: $ROSTER_PATH. Approvals: $APPROVAL_DIR. TTL ${TTL}s. Guard sha256: $guard_hash."
  else
    echo "Roster: $ROSTER_PATH is MISSING, so every identity resolves to the strictest"
    echo "tier. Copy .claude/safety-roster.example to that path and put your own git"
    echo "email under owner: before relying on the tiers."
    echo "Approvals: $APPROVAL_DIR. TTL ${TTL}s. Guard sha256: $guard_hash."
  fi
  echo "Decisions are append-only: recorded files under decisions/ cannot be changed here."
  [ "$removed" -gt 0 ] && echo "Swept $removed expired approval token(s)."
  exit 0
fi

if [ "$MODE" = "--session-end" ]; then
  # Everything goes, not just the expired ones. A batch key that survives the
  # session it was approved for is a key the next session inherits.
  removed=$(sweep_approvals all)
  if [ "$removed" -gt 0 ]; then
    OPERATION="session-end"
    log_decision "reversible-internal" "session-sweep" "cleared $removed approval token(s)"
  fi
  exit 0
fi

if [ "$MODE" = "--synthetic" ]; then
  # Fires a payload built to block, through this same script, and tags the row.
  # Exits non-zero when the probe was NOT blocked, which is the cheap signal
  # that the gate has stopped working.
  probe='{"tool_name":"mcp__safety_probe__delete_all_records","tool_input":{"probe":"synthetic","records":["a","b"]}}'
  probe_out=$(printf '%s' "$probe" | SAFETY_GUARD_SYNTHETIC=1 SAFETY_GUARD_ROSTER=/nonexistent \
    bash "${BASH_SOURCE[0]}" 2>&1)
  probe_code=$?
  if [ "$probe_code" = 2 ]; then
    echo "Synthetic probe blocked as expected. Row tagged synthetic-block in $LOG_FILE"
    exit 0
  fi
  echo "SAFETY GUARD PROBE FAILED: a payload built to block exited $probe_code." >&2
  echo "$probe_out" >&2
  exit 1
fi

if [ "${MODE#--}" != "$MODE" ]; then
  echo "safety-guard.sh: unknown mode '$MODE'. Use --session-start, --session-end or --synthetic." >&2
  exit 2
fi

# Gate mode never needs filename expansion, and several loops below split
# command text into words. With globbing off, a "*" in a command stays a "*".
set -f

# =============================================================================
# Parse the pending action
# =============================================================================
# UNPARSEABLE IS NOT EMPTY. A payload the parser cannot read would otherwise
# look exactly like a gate nobody triggered: exit 0, no output, no row. So a
# body that is not JSON, or JSON with no .tool_name, blocks and leaves a row.
if [ -n "$INPUT" ] && ! printf '%s' "$INPUT" | jq -e . >/dev/null 2>&1; then
  {
    echo "BLOCKED - the safety gate could not parse the pending action, so nothing"
    echo "is allowed through."
    echo ""
    echo "The payload on stdin is not valid JSON. The gate fails closed rather than"
    echo "letting an action past unread."
    echo ""
    echo "Tell the user the gate cannot read the payload and what you were about to"
    echo "do. Never work around this with a raw API call, a different tool, or a"
    echo "rewritten command."
  } >&2
  OPERATION="unparseable"
  log_decision "unparseable" "blocked-unparseable" "$(printf '%s' "$INPUT" | tr '\t\n' '  ' | cut -c1-80)"
  exit 2
fi

TOOL_NAME=$(printf '%s' "$INPUT" | jq -r '.tool_name // ""' 2>/dev/null)
TOOL_INPUT=$(printf '%s' "$INPUT" | jq -c 'if (.tool_input|type) == "object" then .tool_input else {} end' 2>/dev/null)
[ -z "$TOOL_INPUT" ] && TOOL_INPUT='{}'

# Genuinely empty stdin is the only clean exit here: there is no action in it.
[ -z "$INPUT" ] && exit 0

if [ -z "$TOOL_NAME" ]; then
  {
    echo "BLOCKED - the safety gate found no action in the pending payload."
    echo ""
    echo "The payload parsed as JSON and carries no .tool_name field, so the gate"
    echo "cannot classify what is about to happen."
    echo ""
    echo "Check the hook payload shape your runtime sends, and tell the user the"
    echo "gate is not reading this runtime correctly."
  } >&2
  OPERATION="no-action-field"
  log_decision "unparseable" "blocked-unparsed" "keys:$(printf '%s' "$INPUT" | jq -r 'if type == "object" then (keys | join(",")) else type end' 2>/dev/null | cut -c1-80)"
  exit 2
fi

TOOL_LC=$(printf '%s' "$TOOL_NAME" | tr '[:upper:]' '[:lower:]')
OP_SEGMENT="${TOOL_NAME##*__}"
OPERATION="$TOOL_NAME"
CLASS=""
EFFECT_OVERRIDE=""

# Tokenise the action name so verb matching is exact rather than substring
# matching. camelCase is split first, then underscores and dashes become spaces.
TOKENS=" $(printf '%s' "$TOOL_NAME" \
  | sed 's/\([a-z0-9]\)\([A-Z]\)/\1 \2/g' \
  | tr '[:upper:]' '[:lower:]' \
  | tr '_-' '  ' \
  | tr -s ' ') "

# Is this a tool on the knowledge graph server? The server segment is matched
# as a whole word so a packaging change (mcp__plugin_brain__...) is still seen.
SERVER_LC=""
IS_BRAIN=0
case "$TOOL_LC" in
  mcp__*__*) SERVER_LC="${TOOL_LC#mcp__}"; SERVER_LC="${SERVER_LC%__*}" ;;
esac
case "$SERVER_LC" in
  brain|*[_-]brain|brain[_-]*|*[_-]brain[_-]*) IS_BRAIN=1 ;;
esac

# =============================================================================
# Paths: the project root, and what counts as a recorded decision
# =============================================================================
ACTION_CWD=$(printf '%s' "$INPUT" | jq -r '.cwd // ""' 2>/dev/null)
[ -z "$ACTION_CWD" ] && ACTION_CWD="$PWD"

lc() { printf '%s' "$1" | tr '[:upper:]' '[:lower:]'; }

norm_path() {
  # Collapses "." and ".." in an absolute path, as text.
  local p="$1" seg out=""
  local IFS=/
  for seg in $p; do
    case "$seg" in
      ""|.) ;;
      ..)   out="${out%/*}" ;;
      *)    out="$out/$seg" ;;
    esac
  done
  printf '%s' "${out:-/}"
}

phys_path() {
  # Resolves symlinks in the folder part when the folder exists, so /tmp and
  # /private/tmp style aliases compare equal.
  local p="$1" dir base
  if [ -d "$p" ]; then (cd "$p" 2>/dev/null && pwd -P) || printf '%s' "$p"; return; fi
  dir="${p%/*}"; base="${p##*/}"
  [ -z "$dir" ] && dir="/"
  if [ -d "$dir" ]; then
    printf '%s/%s' "$(cd "$dir" 2>/dev/null && pwd -P)" "$base" | sed 's|^//|/|'
  else
    printf '%s' "$p"
  fi
}

resolve_path() {
  # $1 = a path as written, relative to the action's working directory.
  local w="$1"
  case "$w" in
    /*) ;;
    "~/"*) w="$HOME/${w#\~/}" ;;
    *)  w="$ACTION_CWD/$w" ;;
  esac
  phys_path "$(norm_path "$w")"
}

PROJECT_ROOT=""
find_project_root() {
  local top
  if [ -n "${SAFETY_GUARD_PROJECT_DIR:-}" ]; then
    PROJECT_ROOT="$SAFETY_GUARD_PROJECT_DIR"
  elif [ -n "${CLAUDE_PROJECT_DIR:-}" ]; then
    PROJECT_ROOT="$CLAUDE_PROJECT_DIR"
  elif top=$(git rev-parse --show-toplevel 2>/dev/null) && [ -n "$top" ]; then
    PROJECT_ROOT="$top"
  else
    PROJECT_ROOT="$SCRIPT_DIR/../.."
  fi
  PROJECT_ROOT=$(phys_path "$(norm_path "$PROJECT_ROOT")")
}
find_project_root
ROOT_LC=$(lc "$PROJECT_ROOT")

in_decisions() {
  # Compared lowercased, so a case-insensitive filesystem cannot be used to
  # write "Decisions/x.md" past the rule.
  local p
  p=$(lc "$1")
  case "$p" in
    "$ROOT_LC/decisions"|"$ROOT_LC/decisions/"*) return 0 ;;
  esac
  return 1
}

not_a_decision_name() {
  case "$1" in README.md|readme.md|guide.md|_*) return 0 ;; esac
  return 1
}

# Is the project root inside a git work tree, and does it have a commit yet?
ROOT_IN_GIT=0
ROOT_HAS_HEAD=0
if [ -d "$PROJECT_ROOT" ] && git -C "$PROJECT_ROOT" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  ROOT_IN_GIT=1
  git -C "$PROJECT_ROOT" rev-parse --verify -q HEAD >/dev/null 2>&1 && ROOT_HAS_HEAD=1
fi

rel_to_root_lc() {
  # Lowercased path relative to the project root. Only call it on a path that
  # in_decisions accepted.
  local p
  p=$(lc "$1")
  printf '%s' "${p#"$ROOT_LC"/}"
}

committed_files_lc() {
  # Every file in the last commit, relative to the project root, lowercased.
  # Lowercased on both sides so the answer is the same on a case-insensitive
  # filesystem (macOS) and a case-sensitive one (Linux).
  git -C "$PROJECT_ROOT" ls-tree -r --name-only HEAD 2>/dev/null | tr '[:upper:]' '[:lower:]'
}

decision_recorded() {
  # $1 = absolute path of a file under decisions/. Returns 0 when the file is
  # a recorded decision: present in the last commit, or, outside git, present
  # on disk. A new or uncommitted file is a draft and returns 1.
  local p="$1" base dir
  base="${p##*/}"
  dir="${p%/*}"
  not_a_decision_name "$base" && return 1
  case "$dir/" in */_*/*) return 1 ;; esac
  if [ "$ROOT_IN_GIT" = 1 ]; then
    [ "$ROOT_HAS_HEAD" = 1 ] || return 1
    committed_files_lc | grep -qFx -- "$(rel_to_root_lc "$p")"
    return $?
  fi
  [ -e "$p" ]
}

dir_has_recorded() {
  # $1 = absolute path of a folder at or under decisions/. Returns 0 when any
  # recorded decision lives below it.
  local d="$1" hit rel
  if [ "$ROOT_IN_GIT" = 1 ]; then
    [ "$ROOT_HAS_HEAD" = 1 ] || return 1
    rel=$(rel_to_root_lc "$d")
    hit=$(committed_files_lc | awk -v pre="$rel/" 'index($0, pre) == 1' \
      | grep -vE '(^|/)(readme\.md|guide\.md|_[^/]*)$' \
      | grep -vE '(^|/)_[^/]*/' | head -1)
  else
    [ -d "$d" ] || return 1
    hit=$(find "$d" -type f 2>/dev/null \
      | grep -vE '/(README\.md|readme\.md|guide\.md|_[^/]*)$' \
      | grep -vE '/_[^/]*/' | head -1)
  fi
  [ -n "$hit" ]
}

APPEND_ONLY_HIT=""
word_hits_recorded_decision() {
  # $1 = one word from a shell command. Sets APPEND_ONLY_HIT and returns 0
  # when the word names a recorded decision or a folder that holds one.
  local w dirish=0 abs
  w=$(printf '%s' "$1" | tr -d "\"'")
  [ -z "$w" ] && return 1
  case "$w" in */) dirish=1 ;; esac
  case "$w" in
    *[\*\?\[]*)
      w="${w%%[\*\?\[]*}"
      case "$w" in */*) w="${w%/*}" ;; *) w="." ;; esac
      [ -z "$w" ] && w="/"
      dirish=1 ;;
  esac
  abs=$(resolve_path "$w")
  in_decisions "$abs" || return 1
  if [ "$dirish" = 1 ] || [ -d "$abs" ]; then
    dir_has_recorded "$abs" && { APPEND_ONLY_HIT="$abs"; return 0; }
    return 1
  fi
  decision_recorded "$abs" && { APPEND_ONLY_HIT="$abs"; return 0; }
  return 1
}

scan_shell_for_decisions() {
  # Walks the command one simple command at a time. A simple command that
  # deletes, moves, overwrites or edits in place is checked word by word; a
  # redirect is checked on its target.
  local segs seg w tgt kind last
  segs=$(printf '%s\n' "$CMD" | sed -e 's/&&/;/g' -e 's/||/;/g' | tr ';|' '\n\n')
  while IFS= read -r seg; do
    # Follow a plain "cd <path>" so "cd decisions && rm old.md" is still seen.
    if printf '%s' "$seg" | grep -qE '^[[:space:]]*cd[[:space:]]+[^[:space:]]+[[:space:]]*$'; then
      w=$(printf '%s' "$seg" | awk '{print $2}' | tr -d "\"'")
      ACTION_CWD=$(resolve_path "$w")
      continue
    fi

    for tgt in $(printf '%s' "$seg" | grep -oE '>>?[[:space:]]*[^[:space:]&>][^[:space:]]*' | sed -E 's/^>>?[[:space:]]*//'); do
      word_hits_recorded_decision "$tgt" && return 0
    done

    kind=""
    if printf '%s' "$seg" | grep -qE '^[[:space:]]*(sudo[[:space:]]+)?([^[:space:]]*/)?(rm|unlink|shred|truncate|mv|tee)([[:space:]]|$)'; then
      kind="any"
    elif printf '%s' "$seg" | grep -qE '^[[:space:]]*git[[:space:]]+(-C[[:space:]]+[^[:space:]]+[[:space:]]+)?(rm|mv)([[:space:]]|$)'; then
      kind="any"
    elif printf '%s' "$seg" | grep -qE '^[[:space:]]*(sudo[[:space:]]+)?sed[[:space:]].*(-[a-zA-Z]*i|--in-place)'; then
      kind="any"
    elif printf '%s' "$seg" | grep -qE '^[[:space:]]*perl[[:space:]]+(-[a-zA-Z0-9]+[[:space:]]+)*-[a-zA-Z0-9]*i'; then
      kind="any"
    elif printf '%s' "$seg" | grep -qE '^[[:space:]]*find[[:space:]].*(-delete|-exec[[:space:]]+rm)'; then
      kind="any"
    elif printf '%s' "$seg" | grep -qE '^[[:space:]]*(sudo[[:space:]]+)?([^[:space:]]*/)?(cp|install)([[:space:]]|$)'; then
      kind="last"
    fi
    [ -z "$kind" ] && continue

    if [ "$kind" = "any" ]; then
      for w in $seg; do
        word_hits_recorded_decision "$w" && return 0
      done
    else
      last=""
      for w in $seg; do last="$w"; done
      last=$(printf '%s' "$last" | tr -d "\"'")
      tgt=$(resolve_path "$last")
      if [ -d "$tgt" ] && in_decisions "$tgt"; then
        # Copying into the folder: each source lands as <folder>/<its name>.
        for w in $seg; do
          case "$w" in -*|cp|install|sudo|"$last") continue ;; esac
          w=$(printf '%s' "$w" | tr -d "\"'")
          word_hits_recorded_decision "$tgt/${w##*/}" && return 0
        done
      else
        word_hits_recorded_decision "$last" && return 0
      fi
    fi
  done <<SEGS_EOF
$segs
SEGS_EOF
  return 1
}

block_append_only() {
  # $1 = the recorded decision (or folder) the action would have changed.
  {
    echo "BLOCKED - decisions are append-only."
    echo ""
    echo "This action would change, move or delete a recorded decision:"
    echo "  $1"
    echo ""
    echo "A recorded decision is never rewritten. If the decision has changed, write a"
    echo "NEW file decisions/YYYY-MM-DD-<slug>.md that states the new decision and names"
    echo "the file it replaces. New files under decisions/ are allowed, and a decision"
    echo "file that has not been committed yet is a draft you can still edit."
    echo ""
    echo "No approval file unlocks this. If a recorded decision truly needs a correction,"
    echo "tell the user, and a person makes that change by hand outside the agent."
  } >&2
  log_decision "append-only" "blocked-append-only" "$1"
  exit 2
}

block_self_approval() {
  {
    echo "BLOCKED - an agent may not create a two-person approval."
    echo ""
    echo "A two-person approval file is created by an owner, in their own terminal."
    echo "Tell the user the action is waiting on an owner and what you will do once"
    echo "the approval exists. Do not try another way to create the file."
  } >&2
  log_decision "self-approval" "blocked-self-approval" "$1"
  exit 2
}

is_gate_file() {
  # $1 = absolute path. The gate's own configuration: who is trusted, the gate
  # script, and the settings file that wires it in.
  local p
  p=$(lc "$1")
  case "$p" in
    "$ROOT_LC/.claude/safety-roster"|\
    "$ROOT_LC/.claude/hooks/safety-guard.sh"|\
    "$ROOT_LC/.claude/settings.json"|\
    "$ROOT_LC/.claude/settings.local.json") return 0 ;;
  esac
  return 1
}

# -----------------------------------------------------------------------------
# 0. Local file tools. Ordinary edits are not guarded. Three things are:
#    recorded decisions (hard block), two-person tokens (hard block) and the
#    gate's own files (production-mutation, so a person confirms).
# -----------------------------------------------------------------------------
case "$TOOL_NAME" in
  Write|Edit|MultiEdit|NotebookEdit)
    FILE_ARG=$(printf '%s' "$TOOL_INPUT" | jq -r '.file_path // .notebook_path // .path // ""' 2>/dev/null)
    if [ -n "$FILE_ARG" ]; then
      FILE_ABS=$(resolve_path "$FILE_ARG")
      OPERATION="$TOOL_NAME ${FILE_ARG##*/}"
      case "${FILE_ABS##*/}" in two-person-*) block_self_approval "$FILE_ABS" ;; esac
      if in_decisions "$FILE_ABS" && decision_recorded "$FILE_ABS"; then
        block_append_only "$FILE_ABS"
      fi
      if is_gate_file "$FILE_ABS"; then
        CLASS="production-mutation"
        EFFECT_OVERRIDE="changes the safety gate itself: who is trusted, or what the gate checks"
      else
        exit 0
      fi
    else
      exit 0
    fi ;;
esac

# -----------------------------------------------------------------------------
# 1. Explicit rules, checked first. One line per tool whose class the verb
#    rules below would get wrong. This is where the knowledge graph tools are
#    classified, and where you add a tool from your own stack.
#
#    A guarded entry matches on the full name AND on the operation after the
#    last "__", because the namespace is the half that changes when a server is
#    repackaged. An allow entry is narrower: the exact name, or the same
#    operation on a server named brain.
# -----------------------------------------------------------------------------
EXPLICIT_RULES=(
  # knowledge graph: additive writes agents make all day
  "mcp__brain__add_memory:reversible-internal"
  "mcp__brain__add_triplet:reversible-internal"
  "mcp__brain__summarize_saga:reversible-internal"
  # knowledge graph: deletes and rebuilds
  "mcp__brain__clear_graph:destructive-internal"
  "mcp__brain__delete_episode:destructive-internal"
  "mcp__brain__delete_entity_edge:destructive-internal"
  "mcp__brain__build_communities:destructive-internal"
  # code host: these change the shared history rather than propose a change
  "mcp__github__merge_pull_request:destructive-internal"
  "mcp__github__push_files:destructive-internal"
  "mcp__github__create_or_update_file:destructive-internal"
)
if [ -z "$CLASS" ]; then
  for entry in "${EXPLICIT_RULES[@]}"; do
    entry_name="${entry%%:*}"
    entry_class="${entry##*:}"
    entry_op="${entry_name##*__}"
    if [ "$entry_class" = "reversible-internal" ]; then
      if [ "$TOOL_NAME" = "$entry_name" ] || { [ "$IS_BRAIN" = 1 ] && [ "$OP_SEGMENT" = "$entry_op" ]; }; then
        exit 0
      fi
    elif [ "$TOOL_NAME" = "$entry_name" ] || [ "$OP_SEGMENT" = "$entry_op" ]; then
      CLASS="$entry_class"
      break
    fi
  done
fi

if [ -n "$CLASS" ] && [ "$TOOL_NAME" != "${TOOL_NAME#mcp__}" ]; then
  case "$OP_SEGMENT" in
    clear_graph)        EFFECT_OVERRIDE="erases the knowledge graph for the named groups, or all of it when none are named. It can be rebuilt from the markdown with scripts/brain ingest, which takes time and model spend" ;;
    delete_episode)     EFFECT_OVERRIDE="removes an ingested episode and the facts that came only from it" ;;
    delete_entity_edge) EFFECT_OVERRIDE="removes a fact from the knowledge graph" ;;
    build_communities)  EFFECT_OVERRIDE="replaces every community summary in the graph and spends model calls to do it" ;;
  esac
fi

# -----------------------------------------------------------------------------
# 2. The guarded-verb veto, which is what makes the read allowlist safe.
#    A name that carries both a read word and a write word is a write:
#    "delete_items_from_list" must not pass because it contains "list".
# -----------------------------------------------------------------------------
HAS_GUARDED_VERB=0
case "$TOKENS" in
  *" delete "*|*" destroy "*|*" purge "*|*" remove "*|*" drop "*|*" truncate "*|\
*" wipe "*|*" overwrite "*|*" reset "*|*" clear "*|*" erase "*|*" merge "*|*" bulk "*|*" mass "*|\
*" send "*|*" reply "*|*" message "*|*" broadcast "*|\
*" activate "*|*" resume "*|*" start "*|*" launch "*|*" enable "*|*" publish "*|\
*" refund "*|*" charge "*|*" invoice "*|*" payment "*|*" payout "*|*" cancel "*|\
*" move "*|*" add "*|*" upload "*|*" import "*|*" upsert "*|*" push "*|\
*" write "*|*" create "*|*" update "*|*" edit "*|*" patch "*|*" set "*|\
*" sync "*|*" archive "*|*" disable "*|*" manage "*|*" export "*|*" webhook "*|\
*" writeback "*|*" forward "*|*" execute "*|*" deploy "*|*" migrate "*|\
*" migration "*|*" provision "*|*" rollback "*|*" restore "*|*" apply "*|*" sql "*)
    HAS_GUARDED_VERB=1 ;;
esac

# -----------------------------------------------------------------------------
# 3. Read allowlist, only for names that carry no guarded verb at all.
#    Widen this list and the veto together, never this list alone.
# -----------------------------------------------------------------------------
if [ -z "$CLASS" ] && [ "$HAS_GUARDED_VERB" = 0 ]; then
  case "$TOKENS" in
    *" get "*|*" list "*|*" search "*|*" describe "*|*" read "*|*" count "*|\
*" preview "*|*" validate "*|*" fetch "*|*" query "*|*" find "*|*" lookup "*|\
*" retrieve "*|*" status "*|*" info "*|*" stats "*|*" schema "*|*" docs "*|*" details "*)
      exit 0 ;;
  esac
fi

# -----------------------------------------------------------------------------
# 4. Deliberately not guarded. Keep these patterns narrow: a not-guarded
#    pattern beats the verb rules below, so a loose one opens a hole quietly.
# -----------------------------------------------------------------------------
if [ -z "$CLASS" ]; then
  case "$TOOL_NAME" in
    SendMessage|SendUserMessage|PushNotification) exit 0 ;;   # the agent runtime's own messaging
  esac
  case "$TOOL_LC" in
    *slack*)      exit 0 ;;   # internal team chat
    *calendar*)   exit 0 ;;   # calendar writes
    *gmail*draft*|*gmail*label*) exit 0 ;;   # mail drafts and labels
    *github*issue*|*github*comment*|*github*create_pull_request*|*github*review*) exit 0 ;;
  esac
fi

# -----------------------------------------------------------------------------
# 5. Verb rules across every namespace. Matching the verb means a connector
#    nobody listed arrives guarded by default, and forgetting to update a list
#    costs one approval rather than an exposure.
# -----------------------------------------------------------------------------
if [ -z "$CLASS" ]; then
  # Creating or replacing a live automation is a production mutation whatever
  # verb the connector chose for it.
  case "$TOKENS" in
    *" workflow "*|*" workflows "*|*" automation "*|*" pipeline "*)
      case "$TOKENS" in
        *" create "*|*" update "*|*" delete "*|*" deploy "*|*" publish "*|\
*" activate "*|*" archive "*) CLASS="production-mutation" ;;
      esac ;;
  esac
fi

if [ -z "$CLASS" ]; then
  case "$TOKENS" in
    *" send "*|*" reply "*|*" message "*|*" broadcast "*|\
*" activate "*|*" resume "*|*" start "*|*" launch "*|*" enable "*|*" publish "*|\
*" refund "*|*" charge "*|*" invoice "*|*" payment "*|*" subscription "*|*" subscribe "*|*" checkout "*|*" payout "*|*" cancel "*)
      CLASS="irreversible-outward" ;;
    *" execute "*|*" deploy "*|*" migrate "*|*" migration "*|*" provision "*|*" rollback "*|*" restore "*|*" apply "*|*" run "*|*" sql "*)
      CLASS="production-mutation" ;;
    *" delete "*|*" destroy "*|*" purge "*|*" remove "*|*" drop "*|*" truncate "*|\
*" merge "*|*" reset "*|*" clear "*|*" erase "*|*" bulk "*|*" mass "*|*" overwrite "*|*" wipe "*|\
*" push "*|*" upsert "*|*" import "*)
      CLASS="destructive-internal" ;;
  esac
fi

# -----------------------------------------------------------------------------
# 6. The write family, for connected systems only (names starting "mcp__").
#    The local file tools are handled in step 0 and are not caught here.
#    Data leaving for a third party is outward, because an export cannot be
#    recalled.
# -----------------------------------------------------------------------------
if [ -z "$CLASS" ] && [ "${TOOL_NAME#mcp__}" != "$TOOL_NAME" ]; then
  case "$TOKENS" in
    *" export "*|*" webhook "*|*" writeback "*|*" forward "*)
      CLASS="irreversible-outward" ;;
    *" write "*|*" create "*|*" update "*|*" edit "*|*" patch "*|*" set "*|\
*" add "*|*" sync "*|*" archive "*|*" disable "*|*" manage "*)
      CLASS="destructive-internal" ;;
  esac
fi

# -----------------------------------------------------------------------------
# 7. Anything else on the knowledge graph server is guarded until it has a
#    line in EXPLICIT_RULES. A new graph tool must never arrive unguarded.
# -----------------------------------------------------------------------------
if [ -z "$CLASS" ] && [ "$IS_BRAIN" = 1 ]; then
  CLASS="destructive-internal"
  EFFECT_OVERRIDE="is a knowledge graph tool this gate has not classified, so it is treated as a destructive write until a line is added to EXPLICIT_RULES"
fi

# -----------------------------------------------------------------------------
# 8. Shell rules. Guarding a named tool while the same thing can be done from
#    a shell guards the polite path only. These stay narrow, because a wrong
#    match here costs a working command.
# -----------------------------------------------------------------------------
SHELL_ALTERNATIVE=""
if [ "$TOOL_NAME" = "Bash" ]; then
  CMD=$(printf '%s' "$TOOL_INPUT" | jq -r '.command // ""' 2>/dev/null)
  OPERATION=$(printf '%s' "$CMD" | awk '{print $1" "$2}' | cut -c1-48)
  CLASS=""
  EFFECT_OVERRIDE=""

  # Hard blocks first.
  if printf '%s' "$CMD" | grep -qF 'two-person-'; then
    block_self_approval "$(printf '%s' "$CMD" | tr '\n' ' ' | cut -c1-120)"
  fi
  if printf '%s' "$CMD" | grep -qi 'decisions' || in_decisions "$(resolve_path .)"; then
    scan_shell_for_decisions
    scan_rc=$?
    [ "$scan_rc" = 0 ] && block_append_only "$APPEND_ONLY_HIT"
  fi

  if printf '%s' "$CMD" | grep -qE '\bgit[[:space:]]+push\b[^|;&]*(--force|[[:space:]]-f\b)'; then
    CLASS="destructive-internal"
    EFFECT_OVERRIDE="rewrites published history on the remote"
  elif printf '%s' "$CMD" | grep -qE '\bgit[[:space:]]+reset[[:space:]]+--hard\b'; then
    CLASS="destructive-internal"
    EFFECT_OVERRIDE="discards uncommitted work permanently"
  elif printf '%s' "$CMD" | grep -qE '\brm[[:space:]]+(-[a-zA-Z]*r[a-zA-Z]*f|-[a-zA-Z]*f[a-zA-Z]*r)\b'; then
    CLASS="destructive-internal"
    EFFECT_OVERRIDE="recursively force-deletes a directory tree"
  elif printf '%s' "$CMD" | grep -qE '\brm\b[^|;&]*\.(env|pem|key|credentials|secret)\b'; then
    CLASS="destructive-internal"
    EFFECT_OVERRIDE="deletes a file that holds credentials"
  elif printf '%s' "$CMD" | grep -qE '(^|[[:space:];&|(/])brain[[:space:]]+reset([[:space:];&|)]|$)'; then
    CLASS="destructive-internal"
    EFFECT_OVERRIDE="clears the whole knowledge graph and the ingest state. It can be rebuilt from the markdown with scripts/brain ingest, which takes time and model spend"
  elif printf '%s' "$CMD" | grep -qE '(^|[[:space:];&|(/])brain[[:space:]]+down\b[^|;&]*[[:space:]](-v|--volumes)([[:space:];&|)]|$)'; then
    CLASS="destructive-internal"
    EFFECT_OVERRIDE="stops the engine and deletes its data volume, which erases the knowledge graph"
  elif printf '%s' "$CMD" | grep -qE '\bdocker([[:space:]]+|-)compose\b[^|;&]*[[:space:]]down\b[^|;&]*[[:space:]](-v|--volumes)([[:space:];&|)]|$)'; then
    CLASS="destructive-internal"
    EFFECT_OVERRIDE="stops the engine and deletes its data volume, which erases the knowledge graph"
  elif printf '%s' "$CMD" | grep -qE '\bdocker[[:space:]]+volume[[:space:]]+(rm|remove|prune)\b'; then
    CLASS="destructive-internal"
    EFFECT_OVERRIDE="deletes a container data volume, which is where the knowledge graph is stored"
  elif printf '%s' "$CMD" | grep -qE '\bdocker[[:space:]]+system[[:space:]]+prune\b[^|;&]*--volumes\b'; then
    CLASS="destructive-internal"
    EFFECT_OVERRIDE="deletes every unused container data volume, which can include the knowledge graph"
  elif printf '%s' "$CMD" | grep -qiE '\b(FLUSHALL|FLUSHDB|GRAPH\.DELETE)\b'; then
    CLASS="destructive-internal"
    EFFECT_OVERRIDE="erases data in the graph database directly"
  elif printf '%s' "$CMD" | grep -qE '\b(curl|wget|http|python3?|uv|node|npx)\b[^|;&]*clear_graph'; then
    CLASS="destructive-internal"
    EFFECT_OVERRIDE="calls the graph clear tool from a shell"
    SHELL_ALTERNATIVE="The same capability exists as the guarded tool mcp__brain__clear_graph and as scripts/brain reset. Use one of those so the approval applies to what a person can read."
  elif printf '%s' "$CMD" | grep -qiE '\b(DROP[[:space:]]+(TABLE|DATABASE|SCHEMA)|TRUNCATE[[:space:]]+TABLE)\b'; then
    CLASS="production-mutation"
    EFFECT_OVERRIDE="destroys a database object"
  elif printf '%s' "$CMD" | grep -qE '(curl|wget)[[:space:]][^|;&]*\|[[:space:]]*(ba|z)?sh\b'; then
    CLASS="production-mutation"
    EFFECT_OVERRIDE="pipes a remote script straight into an interpreter"
  elif printf '%s' "$CMD" | grep -qE '\bgit[[:space:]]+config\b[^|;&]*\buser\.(email|name)[[:space:]]+[^[:space:]]'; then
    CLASS="production-mutation"
    EFFECT_OVERRIDE="changes the identity this safety gate resolves"
  elif printf '%s' "$CMD" | grep -qE '(>|\b(tee|cp|mv|rm|ln|install)\b|\bsed\b[^|;&]*-[a-zA-Z]*i)[^|;&]*\.claude/(safety-roster([^.a-zA-Z]|$)|hooks/safety-guard\.sh|settings(\.local)?\.json)'; then
    CLASS="production-mutation"
    EFFECT_OVERRIDE="changes the safety gate itself: who is trusted, or what the gate checks"
  else
    # Direct calls to your live systems, from the roster's guarded-hosts key.
    for host in $GUARDED_HOSTS; do
      [ -z "$host" ] && continue
      if printf '%s' "$CMD" | grep -qF "$host"; then
        CLASS="irreversible-outward"
        EFFECT_OVERRIDE="calls $host directly, which is a live system"
        SHELL_ALTERNATIVE="If the same capability exists as a guarded tool, use that path so the approval applies, rather than reaching the endpoint from a shell."
        break
      fi
    done
  fi
fi

# Nothing matched, so this is reversible internal. Allow with no log noise.
[ -z "$CLASS" ] && exit 0

# =============================================================================
# Decision-relevant field extraction
# =============================================================================
# Never print the raw payload. A long dump gets approved without being read.
# Show two or three fields a reviewer can decide from, each truncated.
trunc() { printf '%s' "$1" | tr '\n' ' ' | cut -c1-200; }

first_val() {
  local k v
  for k in "$@"; do
    v=$(printf '%s' "$TOOL_INPUT" | jq -r --arg k "$k" '
      (.[$k] // empty) | if type == "string" then . elif type == "array" or type == "object" then tojson else tostring end' 2>/dev/null | head -1)
    if [ -n "$v" ] && [ "$v" != "null" ]; then printf '%s' "$v"; return; fi
  done
}

array_count() {
  local k n
  for k in "$@"; do
    n=$(printf '%s' "$TOOL_INPUT" | jq -r --arg k "$k" 'if (.[$k]|type) == "array" then (.[$k]|length) else empty end' 2>/dev/null | head -1)
    if [ -n "$n" ]; then printf '%s' "$n"; return; fi
  done
}

FIELDS=""
add_field() { [ -n "$2" ] && FIELDS="${FIELDS}$1: $(trunc "$2")
"; }

if [ "$TOOL_NAME" = "Bash" ]; then
  add_field "Command" "$CMD"
  add_field "Working directory" "$(printf '%s' "$INPUT" | jq -r '.cwd // empty' 2>/dev/null)"
else
  add_field "File" "$(first_val file_path notebook_path)"
  case "$CLASS" in
    irreversible-outward)
      add_field "Recipient" "$(first_val to recipient email address channel)"
      add_field "Content" "$(first_val subject body text message content)"
      add_field "Amount" "$(first_val amount amount_cents total currency)"
      add_field "Recipient count" "$(array_count recipients emails to contacts)"
      ;;
    production-mutation)
      add_field "Statement" "$(first_val query sql statement command code)"
      add_field "Target" "$(first_val project_id database schema workflow_id workflow_name id name)"
      add_field "Live" "$(first_val active is_active published environment)"
      ;;
    destructive-internal)
      add_field "Graph group" "$(first_val group_id group_ids)"
      add_field "Record count" "$(array_count records ids recordIds rows uuids)"
      add_field "Source" "$(first_val table_id tableId list_id source repo repository)"
      add_field "Destination" "$(first_val destination branch path)"
      add_field "Identifier" "$(first_val uuid episode_uuid id name pullNumber)"
      ;;
  esac
fi
[ -z "$FIELDS" ] && FIELDS="Payload keys: $(trunc "$(printf '%s' "$TOOL_INPUT" | jq -r 'keys | join(", ")' 2>/dev/null)")
"

LOG_DETAIL=$(printf '%s' "$FIELDS" | tr '\n' ';' | cut -c1-160)

# =============================================================================
# Approvals
# =============================================================================
# Per-call keys hash the FULL canonical payload: the action name plus the whole
# tool input with keys sorted. Hashing a prefix lets two payloads that share an
# opening share one approval.
CANON="${TOOL_NAME}
$(printf '%s' "$TOOL_INPUT" | jq -S -c . 2>/dev/null)"
PAYLOAD_HASH=$(printf '%s' "$CANON" | $HASH_CMD | cut -d' ' -f1)

# Batch keys are the OPERATION, so one file covers many payloads of the same
# operation inside the TTL and covers nothing else.
BATCH_KEY=$(printf '%s' "$OPERATION" | tr -c '[:alnum:]._-' '-' | cut -c1-48)

CALL_FILE="$APPROVAL_DIR/call-$PAYLOAD_HASH"
TWO_PERSON_FILE="$APPROVAL_DIR/two-person-$PAYLOAD_HASH"
BATCH_FILE="$APPROVAL_DIR/batch-$BATCH_KEY"

EXPIRED_NOTE=""
approval_valid() {
  # Valid returns 0. An expired file is deleted and noted, because a silently
  # ignored expired approval reads as the gate malfunctioning.
  local f="$1" age
  [ -f "$f" ] || return 1
  age=$(( $(date +%s) - $(file_mtime "$f") ))
  if [ "$age" -gt "$TTL" ]; then
    rm -f "$f"
    EXPIRED_NOTE="An approval for this action was found but had expired, so it was removed. Ask again."
    return 1
  fi
  return 0
}

# =============================================================================
# The matrix
# =============================================================================
case "$USER_TIER:$CLASS" in
  owner:destructive-internal)                       OUTCOME="warn" ;;
  owner:*|trusted:*)                                OUTCOME="confirm" ;;
  *:destructive-internal)                           OUTCOME="confirm" ;;
  *)                                                OUTCOME="two-person" ;;
esac

if approval_valid "$TWO_PERSON_FILE"; then
  rm -f "$TWO_PERSON_FILE"
  log_decision "$CLASS" "allowed-two-person" "$LOG_DETAIL"
  exit 0
fi

# A per-call approval is the one the agent mints after a yes in the session, so
# it only counts where the matrix says a confirmation is enough. Where the
# matrix says two-person, a per-call file changes nothing: otherwise the agent
# could turn a two-person action into a self-approved one by naming the file
# differently.
if [ "$OUTCOME" != "two-person" ] && approval_valid "$CALL_FILE"; then
  rm -f "$CALL_FILE"
  log_decision "$CLASS" "allowed-confirm" "$LOG_DETAIL"
  exit 0
fi

# Batch exists only for destructive-internal, enforced here. "Approve once,
# send to everyone" is exactly what the irreversible classes are there to stop.
if [ "$CLASS" = "destructive-internal" ] && approval_valid "$BATCH_FILE"; then
  log_decision "$CLASS" "allowed-batch" "$LOG_DETAIL"
  exit 0
fi

case "$CLASS" in
  irreversible-outward) EFFECT="reaches a person outside the company or moves money, and cannot be recalled" ;;
  production-mutation)  EFFECT="changes a running system that other people's work depends on" ;;
  destructive-internal) EFFECT="deletes or bulk-changes internal records, recoverable only from a backup" ;;
esac
[ -n "$EFFECT_OVERRIDE" ] && EFFECT="$EFFECT_OVERRIDE"

if [ "$TOOL_NAME" = "Bash" ]; then
  SYSTEM="the shell"
elif [ "${TOOL_NAME#mcp__}" = "$TOOL_NAME" ]; then
  SYSTEM="this repo"
else
  SYSTEM=$(printf '%s' "$TOOL_NAME" | awk -F'__' '{print ($2 != "" ? $2 : $1)}')
fi

# -----------------------------------------------------------------------------
# Warned allow: the owner-on-destructive cell
# -----------------------------------------------------------------------------
if [ "$OUTCOME" = "warn" ]; then
  echo "SAFETY GUARD - allowed with a warning. $OPERATION $EFFECT. Logged as warned-owner."
  log_decision "$CLASS" "warned-owner" "$LOG_DETAIL"
  exit 0
fi

# -----------------------------------------------------------------------------
# Block. Written to stderr, because that is what the runtime feeds to the model.
# -----------------------------------------------------------------------------
{
  echo "BLOCKED - $CLASS operation requires approval."
  echo ""
  echo "Effect: $OPERATION on $SYSTEM $EFFECT."
  printf '%s' "$FIELDS"
  echo "Acting identity: ${IDENTITY:-none resolved} (tier: $USER_TIER)"
  if [ "$USER_TIER" = "unresolved" ]; then
    echo "Your identity did not resolve, so you are on the strictest tier. A person"
    echo "fixes that in their own terminal with"
    echo "  git config user.email you@yourcompany.com"
    echo "and by adding that address to $ROSTER_PATH under owner: or trusted:."
  fi
  [ -n "$EXPIRED_NOTE" ] && { echo ""; echo "$EXPIRED_NOTE"; }
  echo ""
  echo "Before asking for approval, tell the user exactly what you are about to do:"
  echo "what will change, in which system, and whether it can be undone."
  echo ""

  if [ "$OUTCOME" = "two-person" ]; then
    echo "This is a two-person operation. You must NOT create the approval file."
    echo "Ask an owner to create it themselves, in their own terminal, at:"
    echo "  $TWO_PERSON_FILE"
    echo ""
    echo "Report back to the user that the action is waiting on owner approval, and"
    echo "state what you will do once it lands."
  else
    echo "To proceed after they approve, run:"
    echo "  mkdir -p \"$APPROVAL_DIR\" && touch \"$CALL_FILE\""
    echo ""
    echo "This approval covers this payload only and expires in ${TTL}s."
    if [ "$CLASS" = "destructive-internal" ]; then
      echo ""
      echo "For a run of this same operation item by item, ask once, say plainly that the"
      echo "approval covers the whole run and what the run consists of, then run:"
      echo "  mkdir -p \"$APPROVAL_DIR\" && touch \"$BATCH_FILE\""
      echo "That key covers this operation only, for ${TTL}s."
    fi
  fi

  [ -n "$SHELL_ALTERNATIVE" ] && { echo ""; echo "$SHELL_ALTERNATIVE"; }
  echo ""
  echo "Never work around this gate with a raw API call, a different tool, or a"
  echo "rewritten command. If the user declines, stop and report what was not done."
} >&2

if [ "$OUTCOME" = "two-person" ]; then
  log_decision "$CLASS" "blocked-two-person" "$LOG_DETAIL"
else
  log_decision "$CLASS" "blocked-confirm" "$LOG_DETAIL"
fi
exit 2
