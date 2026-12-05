#!/usr/bin/env bash
# =============================================================================
# session-logger.sh - writes every agent event to a per-session JSONL file
# =============================================================================
#
# Derived from an MIT-licensed open source project and adapted for Company
# Brain. See THIRD_PARTY_NOTICES.md at the repo root for the source and licence.
#
# Each session gets its own file: .claude/sessions/<session_id>.jsonl
# The folder is local to this machine and must stay out of git, because the
# log holds prompts and tool inputs.
#
# What gets logged:
#   - user prompts (first 2000 characters)
#   - tool calls (tool name and the first 1000 characters of the input)
#   - tool completions and failures
#   - response completions
#   - a snapshot before the context window is compacted
#   - a summary when the session ends
#
# Wired in settings.json to: UserPromptSubmit, PreToolUse, PostToolUse,
# PostToolUseFailure, Stop, PreCompact, SessionEnd.
#
# Requires jq. Without jq it prints one line and exits 0: logging is evidence,
# not a gate, so it never blocks work. The safety guard is the gate.
#
# EVERY LINE MUST PARSE. One malformed line makes the whole file unreadable to
# jq. So every value from the payload is encoded by jq before it reaches the
# line, and anything shortened is shortened INSIDE jq and written as a string.
# =============================================================================

command -v jq >/dev/null 2>&1 || {
  echo "session-logger.sh needs jq: brew install jq (or: sudo apt install jq)" >&2
  exit 0
}

INPUT=$(cat)

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
LOG_DIR="$SCRIPT_DIR/../sessions"
mkdir -p "$LOG_DIR"

SESSION_ID=$(printf '%s' "$INPUT" | jq -r '.session_id // "unknown"' 2>/dev/null)
EVENT=$(printf '%s' "$INPUT" | jq -r '.hook_event_name // "unknown"' 2>/dev/null)
TOOL_NAME=$(printf '%s' "$INPUT" | jq -r '.tool_name // empty' 2>/dev/null)
TIMESTAMP=$(date -u +%Y-%m-%dT%H:%M:%SZ)

# The session id becomes a filename, so keep it filesystem safe.
SESSION_ID=$(printf '%s' "$SESSION_ID" | tr -c '[:alnum:]._-' '-' | cut -c1-96)
[ -z "$SESSION_ID" ] && SESSION_ID="unknown"

SESSION_J=$(printf '%s' "$SESSION_ID" | jq -Rs .)
EVENT_J=$(printf '%s' "$EVENT" | jq -Rs .)
TOOL_J=$(printf '%s' "$TOOL_NAME" | jq -Rs .)

TRANSCRIPT="$LOG_DIR/${SESSION_ID}.jsonl"

count_of() {
  local n
  n=$(grep -c "$1" "$TRANSCRIPT" 2>/dev/null) || n=0
  printf '%s' "${n:-0}"
}

case "$EVENT" in

  UserPromptSubmit)
    PROMPT_J=$(printf '%s' "$INPUT" | jq -c '(.prompt // "") | tostring | .[0:2000]' 2>/dev/null)
    [ -z "$PROMPT_J" ] && PROMPT_J='""'
    echo "{\"ts\":\"$TIMESTAMP\",\"event\":\"user_prompt\",\"sid\":$SESSION_J,\"prompt\":$PROMPT_J}" >> "$TRANSCRIPT"
    ;;

  PreToolUse)
    # `input` is a string holding the first 1000 characters of the tool input.
    TOOL_INPUT=$(printf '%s' "$INPUT" | jq -c '(.tool_input // {}) | tojson | .[0:1000]' 2>/dev/null)
    [ -z "$TOOL_INPUT" ] && TOOL_INPUT='""'
    echo "{\"ts\":\"$TIMESTAMP\",\"event\":\"tool_start\",\"sid\":$SESSION_J,\"tool\":$TOOL_J,\"input\":$TOOL_INPUT}" >> "$TRANSCRIPT"
    ;;

  PostToolUse)
    echo "{\"ts\":\"$TIMESTAMP\",\"event\":\"tool_done\",\"sid\":$SESSION_J,\"tool\":$TOOL_J}" >> "$TRANSCRIPT"
    ;;

  PostToolUseFailure)
    ERROR_J=$(printf '%s' "$INPUT" | jq -c '(.tool_error // .error // "") | tostring | .[0:500]' 2>/dev/null)
    [ -z "$ERROR_J" ] && ERROR_J='""'
    echo "{\"ts\":\"$TIMESTAMP\",\"event\":\"tool_fail\",\"sid\":$SESSION_J,\"tool\":$TOOL_J,\"error\":$ERROR_J}" >> "$TRANSCRIPT"
    ;;

  Stop)
    echo "{\"ts\":\"$TIMESTAMP\",\"event\":\"response_complete\",\"sid\":$SESSION_J}" >> "$TRANSCRIPT"
    ;;

  PreCompact)
    # Counts survive compaction because they are written here first.
    PROMPT_COUNT=$(count_of '"user_prompt"')
    TOOL_COUNT=$(count_of '"tool_start"')
    FAIL_COUNT=$(count_of '"tool_fail"')
    LAST_PROMPT_J=$(grep '"user_prompt"' "$TRANSCRIPT" 2>/dev/null | tail -1 | jq -c '(.prompt // "") | .[0:300]' 2>/dev/null)
    [ -z "$LAST_PROMPT_J" ] && LAST_PROMPT_J='""'
    echo "{\"ts\":\"$TIMESTAMP\",\"event\":\"compaction\",\"sid\":$SESSION_J,\"snapshot\":{\"prompts\":$PROMPT_COUNT,\"tools\":$TOOL_COUNT,\"failures\":$FAIL_COUNT,\"last_prompt\":$LAST_PROMPT_J}}" >> "$TRANSCRIPT"
    ;;

  SessionEnd)
    PROMPT_COUNT=$(count_of '"user_prompt"')
    TOOL_COUNT=$(count_of '"tool_start"')
    FAIL_COUNT=$(count_of '"tool_fail"')
    COMPACT_COUNT=$(count_of '"compaction"')
    FIRST_TS=$(head -1 "$TRANSCRIPT" 2>/dev/null | jq -r '.ts // ""' 2>/dev/null)
    TOP_TOOLS=$(grep '"tool_start"' "$TRANSCRIPT" 2>/dev/null \
      | jq -r '.tool' 2>/dev/null \
      | sort | uniq -c | sort -rn | head -5 \
      | awk '{print $2 "(" $1 ")"}' \
      | tr '\n' ',' | sed 's/,$//')
    echo "{\"ts\":\"$TIMESTAMP\",\"event\":\"session_end\",\"sid\":$SESSION_J,\"summary\":{\"started\":$(printf '%s' "$FIRST_TS" | jq -Rs .),\"prompts\":$PROMPT_COUNT,\"tools\":$TOOL_COUNT,\"failures\":$FAIL_COUNT,\"compactions\":$COMPACT_COUNT,\"top_tools\":$(printf '%s' "$TOP_TOOLS" | jq -Rs .)}}" >> "$TRANSCRIPT"
    ;;

  *)
    echo "{\"ts\":\"$TIMESTAMP\",\"event\":$EVENT_J,\"sid\":$SESSION_J}" >> "$TRANSCRIPT"
    ;;
esac

exit 0
