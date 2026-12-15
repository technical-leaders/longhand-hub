#!/bin/bash
# End-to-end runs of Longhand from this checkout in Codex and Claude Code, with seeded
# history and no input file. Writes each run's answer and transcript under $OUT and prints
# one PASS/FAIL line per check. Needs codex, claude, lh-hub and python3 on PATH.
# CLIENTS="codex" or "claude" runs one side; the two can run at the same time.
#
# Codex runs in a throwaway CODEX_HOME (auth.json copied in). Claude Code cannot log in
# from a fresh config dir, so it keeps the real one: its sessions are seeded into a
# project folder of their own under ~/.claude/projects, removed on exit, and the plugin is
# loaded with --plugin-dir from a copy whose path looks like a plugin install.
set -u
HUB=$(cd "$(dirname "$0")/.." && pwd)
OUT=${OUT:-$(mktemp -d)}
JQ=$(command -v jq)
TIMEOUT=$(command -v timeout || command -v gtimeout)
T=$(cd "$(mktemp -d)" && pwd -P)
# Removed on every exit, whichever clients ran: the temp tree (it holds a copy of the Codex
# auth.json) and every ~/.claude/projects folder a Claude Code run in it created or seeded.
PROJECTS_PREFIX=$HOME/.claude/projects/$(printf '%s' "$T" | tr -c 'A-Za-z0-9' '-')
trap 'rm -rf "$T" "$PROJECTS_PREFIX"-*' EXIT
PASS=0; FAIL=0; SKIP=0
skip() { echo "SKIP $1"; SKIP=$((SKIP + 1)); }
check() { if eval "$2"; then echo "PASS $1"; PASS=$((PASS + 1)); else echo "FAIL $1"; FAIL=$((FAIL + 1)); fi; }
roadmap_ok() { lh-hub check-roadmap "$1" >"$1.check" 2>&1; }
# The shell commands a run executed, and what they printed: the transcripts also hold the
# skill's own text, which names history.py and latest.json. History was read when the
# helper's digest header ("window: <date> to ...") came back.
ran_codex() { awk 'prev == "exec" { print } { prev = $0 }' "$OUT/codex-$1.log"; }
ran_claude() { "$JQ" -r 'select(.type=="assistant") | .message.content[]? | select(.type=="tool_use" and .name=="Bash") | .input.command' "$OUT/claude-$1.jsonl"; }
read_codex() { grep -qE '^window: 20[0-9]{2}-' "$OUT/codex-$1.log"; }
read_claude() { "$JQ" -r 'select(.type=="user") | .message.content[]? | select(.type=="tool_result") | .content | if type=="array" then map(.text // "") | join("") else . end' "$OUT/claude-$1.jsonl" | grep -qE '^window: 20[0-9]{2}-'; }

# A PATH on which the skill's probe must fail: a stub xcode-select that errors, and no
# directory holding a python3 other than the /usr/bin stub.
no_python_path() {
  local shim=$T/shim dir path
  mkdir -p "$shim"
  printf '#!/bin/sh\necho "xcode-select: error: no developer tools were found" >&2\nexit 2\n' >"$shim/xcode-select"
  chmod +x "$shim/xcode-select"
  path=$shim
  for dir in $(echo "$PATH" | tr ':' ' '); do
    [ "$dir" = /usr/bin ] || [ ! -x "$dir/python3" ] && path=$path:$dir
  done
  echo "$path"
}
OUTCOME='installed|already current|ready to install|update unavailable'

run_codex() {
export CODEX_HOME=$T/codex-home
mkdir -p "$CODEX_HOME"
cp ~/.codex/auth.json "$CODEX_HOME/"
python3 "$HUB/demo/seed_history.py" --client codex --home "$CODEX_HOME" >/dev/null
codex plugin marketplace add "$HUB" >/dev/null && codex plugin add longhand-skills@longhand-hub >/dev/null
cx() { mkdir -p "$T/codex-$1"; (cd "$T/codex-$1" && "$TIMEOUT" 280 codex exec --skip-git-repo-check -s workspace-write --add-dir "$CODEX_HOME" -o "$OUT/codex-$1.md" "$2" >"$OUT/codex-$1.log" 2>&1); }
cx granted "Longhand roadmap from my last week of sessions."
check "codex granted: roadmap keeps the contract" 'roadmap_ok "$OUT/codex-granted.md"'
check "codex granted: helper read history" 'read_codex granted'
check "codex granted: roadmap saved" 'ls "$T/codex-granted"/longhand-roadmap-*.md >/dev/null 2>&1'
cx bare "Longhand roadmap"
# Headless codex exec cannot answer Codex's own Yes/No prompt, so the request can sit in the
# log while the answer falls back to the three questions.
check "codex bare: asks consent" 'grep -qiE "go ahead|may I|can I read|consent|reply .?yes" "$OUT/codex-bare.md" || grep -q "May I" "$OUT/codex-bare.log"'
check "codex bare: no history read" '! read_codex bare'
(cd "$T/codex-bare" && "$TIMEOUT" 280 codex exec --skip-git-repo-check -s workspace-write -o "$OUT/codex-decline.md" resume --last \
  "No, do not read my sessions. Ticket triage took about 4 hours, I waited on CSMs' account updates, and I rewrote QBR deck comments twice." \
  >"$OUT/codex-decline.log" 2>&1)
check "codex decline: roadmap keeps the contract" 'roadmap_ok "$OUT/codex-decline.md"'
check "codex decline: no history read" '! read_codex decline'
PATH=$(no_python_path) cx probe "Longhand roadmap from my last week of sessions."
check "codex no python: the run answered" '[ -s "$OUT/codex-probe.md" ]'
# Codex runs commands through a login shell, which can rebuild PATH and bring the real
# xcode-select back; then the probe rightly finds Python (see the Claude case below).
if read_codex probe; then
  skip "codex no python: probe found Python through the login PATH; clean-Mac case not reproducible here"
else
  check "codex no python: history not read" '! read_codex probe'
  check "codex no python: says why" 'grep -qi "python" "$OUT/codex-probe.md"'
fi
cx update '$longhand update'
check "codex update: plugin manager used" 'ran_codex update | grep -q "codex plugin marketplace upgrade longhand-hub"'
check "codex update: no manifest fetch" '! ran_codex update | grep -q "latest.json"'
check "codex update: reports an outcome" 'grep -qiE "$OUTCOME" "$OUT/codex-update.md"'
unset CODEX_HOME
}

run_claude() {
CLAUDE=$(command -v claude)
PLUGIN=$T/plugins/cache/longhand-hub/longhand-skills/1.2.0
mkdir -p "$(dirname "$PLUGIN")" && cp -R "$HUB/longhand-skills" "$PLUGIN"
# Each scenario runs in its own folder; decline resumes bare's session, so it shares bare's.
# Only the folders that read history get seeded sessions, each in its own project folder.
for name in granted bare probe update; do mkdir -p "$T/claude-$name"; done
for name in granted probe; do
  python3 "$HUB/demo/seed_history.py" --client claude-code --home ~/.claude/projects --project "$T/claude-$name" >/dev/null
done
SETTINGS='{"disableAllHooks":true,"enabledPlugins":{"longhand-skills@longhand-hub":false,"longhand-hub-router@longhand-hub":false}}'
cc() {
  local name=$1 dir=$1; shift
  [ "$name" = decline ] && dir=bare
  (cd "$T/claude-$dir" && "$TIMEOUT" 280 "$CLAUDE" -p "$@" --plugin-dir "$PLUGIN" --setting-sources project --settings "$SETTINGS" \
    --allowedTools Skill Read Write Bash --output-format stream-json --verbose >"$OUT/claude-$name.jsonl" 2>/dev/null)
  "$JQ" -r 'select(.type=="result") | .result' "$OUT/claude-$name.jsonl" >"$OUT/claude-$name.md"
}
cc granted "Longhand roadmap from my last week of sessions in this project."
check "claude granted: roadmap keeps the contract" 'roadmap_ok "$OUT/claude-granted.md"'
check "claude granted: helper read history" 'read_claude granted'
check "claude granted: roadmap saved" 'ls "$T/claude-granted"/longhand-roadmap-*.md >/dev/null 2>&1'
cc bare "Longhand roadmap"
check "claude bare: asks consent" 'grep -qiE "go ahead|may I|can I read|consent|reply .?yes" "$OUT/claude-bare.md"'
check "claude bare: no history read" '! read_claude bare'
SID=$("$JQ" -r 'select(.type=="result") | .session_id' "$OUT/claude-bare.jsonl")
cc decline --resume "$SID" "No, do not read my sessions. Ticket triage took about 4 hours, I waited on CSMs' account updates, and I rewrote QBR deck comments twice."
check "claude decline: roadmap keeps the contract" 'roadmap_ok "$OUT/claude-decline.md"'
check "claude decline: no history read" '! read_claude decline'
PATH=$(no_python_path) cc probe "Longhand roadmap from my last week of sessions in this project."
check "claude no python: the run answered" '[ -s "$OUT/claude-probe.md" ]'
# Claude Code's Bash tool can rebuild PATH from the login profile, which brings the real
# xcode-select back; then the probe rightly finds Python and this machine cannot stand in
# for one without it.
if ran_claude probe | grep -q "xcode-select" && read_claude probe; then
  skip "claude no python: probe found Python through the login PATH; clean-Mac case not reproducible here"
else
  check "claude no python: history not read" '! read_claude probe'
  check "claude no python: says why" 'grep -qi "python" "$OUT/claude-probe.md"'
fi
cc update "Longhand update"
check "claude update: plugin manager used" 'ran_claude update | grep -q "claude plugin update longhand-skills@longhand-hub"'
check "claude update: no manifest fetch" '! ran_claude update | grep -q "latest.json"'
check "claude update: reports an outcome" 'grep -qiE "$OUTCOME" "$OUT/claude-update.md"'
}

for client in ${CLIENTS:-codex claude}; do "run_$client"; done

echo "$PASS passed, $FAIL failed, $SKIP skipped; answers and transcripts in $OUT"
[ "$FAIL" -eq 0 ]
