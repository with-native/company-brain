#!/usr/bin/env bash
# Fresh-clone test: copy the working tree into a new folder and do what a new
# user does, in the order the README gives it.
#
#   bash tests/setup/test_fresh_clone.sh            run it
#   bash tests/setup/test_fresh_clone.sh --keep     keep the temp copy and the logs
#   bash tests/setup/test_fresh_clone.sh --no-live  never run the live engine part
#
# What is copied: every tracked file and every untracked file that .gitignore
# does not exclude. So engine/.env, .venv and .brain/ never come along, exactly
# as in a real clone.
#
# The live part (start the engine, doctor, the engine tests, stop the engine)
# runs only when the Docker daemon answers AND the environment has
# OPENAI_API_KEY or ANTHROPIC_API_KEY. The key is read from the environment only. This script never
# writes it to disk and never prints it. The live part uses its own Docker
# Compose project name, so it cannot touch the containers or the graph data of
# an engine you already have. If one is already running on the engine ports,
# the live part is skipped.
#
# Prints one PASS, FAIL or SKIP line per step. Exits 1 when any step failed.
# Works with bash 3.2.

set -u
set -o pipefail

KEEP=0
NO_LIVE=0
for arg in "$@"; do
  case "$arg" in
    --keep) KEEP=1 ;;
    --no-live) NO_LIVE=1 ;;
    -h | --help) sed -n '2,22p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "error: unknown option: $arg" >&2; exit 2 ;;
  esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
SRC="$(cd "$SCRIPT_DIR/../.." && pwd -P)"

PASSES=0
FAILS=0
SKIPS=0
ENGINE_STARTED=0
WORK=""
COPY=""
LOGS=""
CLOSED_URL="http://127.0.0.1:1/mcp/"
LIVE_PROJECT="brain-freshclone-$$"

have() { command -v "$1" >/dev/null 2>&1; }

pass() { echo "PASS  $1"; PASSES=$((PASSES + 1)); }
skip() { echo "SKIP  $1"; SKIPS=$((SKIPS + 1)); }
fail() {
  echo "FAIL  $1"
  FAILS=$((FAILS + 1))
  if [ -n "${2:-}" ] && [ -f "$2" ]; then
    if grep -Eq '^(FAIL|STALE|ERROR|error:)' "$2"; then
      echo "      failing lines:"
      grep -E -A 2 '^(FAIL|STALE|ERROR|error:)' "$2" | head -n 30 | sed 's/^/      | /'
    fi
    echo "      last lines of the output:"
    tail -n 8 "$2" | sed 's/^/      | /'
  fi
}

cleanup() {
  local code=$?
  trap - EXIT INT TERM
  if [ "$ENGINE_STARTED" -eq 1 ] && [ -n "$COPY" ] && [ -d "$COPY" ]; then
    echo "cleanup: stopping the test engine and deleting its data"
    (cd "$COPY" && COMPOSE_PROJECT_NAME="$LIVE_PROJECT" scripts/brain down -v >/dev/null 2>&1) ||
      echo "cleanup: WARNING could not stop the test engine. Run: docker compose -p $LIVE_PROJECT down -v"
  fi
  if [ -n "$WORK" ] && [ -d "$WORK" ]; then
    if [ "$KEEP" -eq 1 ]; then
      echo "cleanup: kept $WORK"
    else
      rm -rf "$WORK"
    fi
  fi
  exit "$code"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

# `docker info` can hang when Docker Desktop is unwell, so it gets a time limit.
docker_up() {
  have docker || return 1
  if have perl; then
    perl -e 'alarm 20; exec @ARGV' docker info >/dev/null 2>&1
  else
    docker info >/dev/null 2>&1
  fi
}

port_busy() {
  if have nc; then
    nc -z 127.0.0.1 "$1" >/dev/null 2>&1
  else
    (exec 3<>"/dev/tcp/127.0.0.1/$1") >/dev/null 2>&1
  fi
}

# step "<label>" <expected exit code> <command...>   runs inside the copy
STEP_N=0
step() {
  local label="$1" want="$2" log code
  shift 2
  STEP_N=$((STEP_N + 1))
  log="$LOGS/$(printf '%02d' "$STEP_N").log"
  (cd "$COPY" && "$@") >"$log" 2>&1
  code=$?
  LAST_LOG="$log"
  if [ "$code" -eq "$want" ]; then
    pass "$label (exit $code)"
    return 0
  fi
  fail "$label (exit $code, expected $want)" "$log"
  return 1
}

# ---- 0. make the fresh copy --------------------------------------------------

for tool in git tar; do
  have "$tool" || { echo "FAIL  $tool is needed to make the copy"; exit 1; }
done
git -C "$SRC" rev-parse --is-inside-work-tree >/dev/null 2>&1 ||
  { echo "FAIL  $SRC is not a git work tree"; exit 1; }

WORK="$(mktemp -d "${TMPDIR:-/tmp}/brain-fresh-clone.XXXXXX")" || { echo "FAIL  mktemp"; exit 1; }
WORK="$(cd "$WORK" && pwd -P)"
COPY="$WORK/company-brain"
LOGS="$WORK/logs"
mkdir -p "$COPY" "$LOGS"

echo "Source:     $SRC"
echo "Fresh copy: $COPY"
echo

if (cd "$SRC" && git ls-files -co --exclude-standard -z |
    while IFS= read -r -d '' f; do [ -e "$f" ] && printf '%s\0' "$f"; done |
    tar --null -T - -cf - | tar -xf - -C "$COPY") 2>"$LOGS/copy.log"; then
  pass "copy the working tree ($(cd "$COPY" && find . -type f | wc -l | tr -d ' ') files, .gitignore honoured)"
else
  fail "copy the working tree" "$LOGS/copy.log"
  exit 1
fi

leaked=""
for p in engine/.env .venv .brain .claude/safety-roster .claude/sessions; do
  [ -e "$COPY/$p" ] && leaked="$leaked $p"
done
if [ -z "$leaked" ]; then
  pass "no local state in the copy (engine/.env, .venv, .brain, safety roster, sessions)"
else
  fail "local state was copied:$leaked"
fi

if (cd "$COPY" && git init -q && git config user.name "Fresh Clone Test" &&
    git config user.email "fresh-clone@example.invalid" && git config commit.gpgsign false &&
    git add -A && git commit -q -m "fresh clone") >"$LOGS/git.log" 2>&1; then
  pass "git init and first commit in the copy"
else
  fail "git init and first commit in the copy" "$LOGS/git.log"
fi

DOCKER_OK=0
if docker_up; then DOCKER_OK=1; fi

# ---- 1. offline steps: what a new user runs before the engine ---------------

# Unit steps must never talk to an engine that happens to run on this machine.
export BRAIN_MCP_URL="$CLOSED_URL"

# setup exits 1 when the Docker daemon is down, by design. With Docker down the
# step passes when the daemon is the only thing setup complains about.
STEP_N=$((STEP_N + 1))
SETUP_LOG="$LOGS/$(printf '%02d' "$STEP_N").log"
(cd "$COPY" && scripts/brain setup) >"$SETUP_LOG" 2>&1
setup_code=$?
other_fails="$(grep '^FAIL' "$SETUP_LOG" | grep -vi 'docker' || true)"
if [ "$setup_code" -eq 0 ]; then
  pass "scripts/brain setup (exit 0)"
elif [ "$DOCKER_OK" -eq 0 ] && [ "$setup_code" -eq 1 ] && [ -z "$other_fails" ]; then
  pass "scripts/brain setup (exit 1 only because Docker is not running; every other check passed)"
else
  fail "scripts/brain setup (exit $setup_code)" "$SETUP_LOG"
fi

made=""
[ -f "$COPY/engine/.env" ] || made="$made engine/.env"
[ -f "$COPY/.claude/safety-roster" ] || made="$made .claude/safety-roster"
[ -d "$COPY/.venv" ] || made="$made .venv"
if [ -z "$made" ]; then
  pass "setup created engine/.env, .claude/safety-roster and .venv"
else
  fail "setup did not create:$made" "$SETUP_LOG"
fi

if [ -f "$COPY/engine/.env" ]; then
  if grep -Eq '^OPENAI_API_KEY=[[:space:]]*$' "$COPY/engine/.env"; then
    pass "engine/.env has an empty OPENAI_API_KEY (no key shipped)"
  else
    fail "engine/.env from the example does not have an empty OPENAI_API_KEY line"
  fi
  if (cd "$COPY" && [ -z "$(git status --porcelain)" ]); then
    pass "setup left the git tree clean (everything it wrote is gitignored)"
  else
    (cd "$COPY" && git status --porcelain) >"$LOGS/dirty.log" 2>&1
    fail "setup left untracked or changed files" "$LOGS/dirty.log"
  fi
fi

step "scripts/brain help" 0 scripts/brain help
step "scripts/brain check" 0 scripts/brain check
step "uv run pytest -q tests/unit" 0 uv run pytest -q tests/unit
step "scripts/brain ingest --dry-run" 0 scripts/brain ingest --dry-run
if [ -e "$COPY/.brain" ]; then
  fail "ingest --dry-run wrote .brain/"
else
  pass "ingest --dry-run wrote no state"
fi

step "usage: scripts/brain (no command) exits 2" 2 scripts/brain
step "usage: scripts/brain nosuchcommand exits 2" 2 scripts/brain nosuchcommand
step "usage: scripts/brain query (no arguments) exits 2" 2 scripts/brain query
step "usage: scripts/brain query \"q\" without --as exits 2" 2 scripts/brain query "Who approves pricing?"
step "usage: scripts/brain query --as executive without a question exits 2" 2 scripts/brain query --as executive
step "usage: scripts/brain query with an unknown role exits 2" 2 scripts/brain query "Who approves pricing?" --as no-such-role
step "scripts/brain status with no engine exits 3" 3 scripts/brain status
step "scripts/brain query with no engine exits 3" 3 scripts/brain query "Who approves pricing?" --as executive

unset BRAIN_MCP_URL

# ---- 2. live part ------------------------------------------------------------

echo
LIVE_SKIP=""
if [ "$NO_LIVE" -eq 1 ]; then
  LIVE_SKIP="--no-live was given"
elif [ "$DOCKER_OK" -eq 0 ]; then
  if have docker; then LIVE_SKIP="the Docker daemon is not answering (docker info failed)"; else LIVE_SKIP="docker is not installed"; fi
elif [ -z "${OPENAI_API_KEY:-}" ] && [ -z "${ANTHROPIC_API_KEY:-}" ]; then
  LIVE_SKIP="neither OPENAI_API_KEY nor ANTHROPIC_API_KEY is set in the environment"
else
  for port in 6379 3000 8000; do
    if port_busy "$port"; then
      LIVE_SKIP="port $port on 127.0.0.1 is already in use (an engine or another program is running there, and this test will not touch it)"
      break
    fi
  done
fi

if [ -n "$LIVE_SKIP" ]; then
  echo "LIVE PART SKIPPED: $LIVE_SKIP."
  echo "Not run: scripts/brain up, scripts/brain doctor, uv run pytest -m engine, scripts/brain down -v."
  skip "scripts/brain up"
  skip "scripts/brain doctor"
  skip "uv run pytest -m engine -q"
  skip "scripts/brain down -v"
else
  if [ -z "${OPENAI_API_KEY:-}" ]; then
    # Anthropic key only: use option B from engine/.env.example (local embeddings).
    export LLM_PROVIDER=anthropic COMPOSE_PROFILES=local-embed
    export MODEL_NAME="${MODEL_NAME:-claude-haiku-5-5}"
    export EMBEDDER_API_URL=http://brain-embed:11434/v1 EMBEDDER_API_KEY=local
    export EMBEDDER_MODEL=nomic-embed-text EMBEDDER_DIM=768
  fi
  echo "Live part: Docker answers and a model API key is in the environment. Compose project: $LIVE_PROJECT"
  export COMPOSE_PROJECT_NAME="$LIVE_PROJECT"
  ENGINE_STARTED=1
  if step "scripts/brain up" 0 scripts/brain up; then
    step "scripts/brain status" 0 scripts/brain status
    step "scripts/brain doctor" 0 scripts/brain doctor
    STEP_N=$((STEP_N + 1))
    ENGINE_LOG="$LOGS/$(printf '%02d' "$STEP_N").log"
    (cd "$COPY" && uv run pytest -m engine -q) >"$ENGINE_LOG" 2>&1
    engine_code=$?
    if [ "$engine_code" -ne 0 ]; then
      fail "uv run pytest -m engine -q (exit $engine_code)" "$ENGINE_LOG"
    elif grep -Eq '[0-9]+ skipped' "$ENGINE_LOG"; then
      fail "uv run pytest -m engine -q (exit 0, but tests were skipped with the engine up)" "$ENGINE_LOG"
    else
      pass "uv run pytest -m engine -q ($(tail -n 1 "$ENGINE_LOG" | tr -d '='))"
    fi
  else
    skip "scripts/brain doctor (the engine did not start)"
    skip "uv run pytest -m engine -q (the engine did not start)"
  fi
  if step "scripts/brain down -v" 0 scripts/brain down -v; then
    ENGINE_STARTED=0
    left="$(docker ps -aq --filter "label=com.docker.compose.project=$LIVE_PROJECT" 2>/dev/null | wc -l | tr -d ' ')"
    vols="$(docker volume ls -q --filter "label=com.docker.compose.project=$LIVE_PROJECT" 2>/dev/null | wc -l | tr -d ' ')"
    if [ "$left" = "0" ] && [ "$vols" = "0" ]; then
      pass "no test containers or volumes left behind"
    else
      fail "left behind: $left container(s), $vols volume(s) in compose project $LIVE_PROJECT"
    fi
  fi
  unset COMPOSE_PROJECT_NAME
fi

# ---- summary -----------------------------------------------------------------

echo
echo "Result: $PASSES passed, $FAILS failed, $SKIPS skipped."
if [ -n "$LIVE_SKIP" ]; then
  echo "The live engine part did NOT run: $LIVE_SKIP."
fi
if [ "$FAILS" -gt 0 ]; then
  [ "$KEEP" -eq 1 ] || echo "Run again with --keep to keep the copy and the full logs."
  exit 1
fi
exit 0
