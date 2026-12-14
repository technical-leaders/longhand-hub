#!/bin/bash
# Real-run Claude Code demo for asciinema: the hub removed off camera, the two README lines, one roadmap.
S=${DEMO_TMP:-$(mktemp -d)}; HERE=$(cd "$(dirname "$0")" && pwd)
claude() { command claude "$@"; }
claude plugin marketplace remove longhand-hub >/dev/null 2>&1
cd "$HERE" || exit 1
clear

say() { printf '\n\033[1;36m# %s\033[0m\n' "$1"; sleep 2; }
type_cmd() {
  printf '\033[1;32m$\033[0m '
  local i; for ((i = 0; i < ${#1}; i++)); do printf '%s' "${1:i:1}"; sleep 0.025; done
  echo; sleep 0.5
}
slow_print() {
  glow -s dark -w 106 "$1" | while IFS= read -r line; do printf '%s\n' "$line"; sleep 0.22; done
}

say "Longhand in Claude Code. Starting with no Longhand installed."
type_cmd "claude plugin list | grep longhand || echo 'nothing installed'"
claude plugin list 2>/dev/null | grep longhand || echo 'nothing installed'
sleep 1.5

say "Step 1 of 2: add the Longhand Skills Hub"
type_cmd "claude plugin marketplace add technical-leaders/longhand-hub"
claude plugin marketplace add technical-leaders/longhand-hub 2>/dev/null | tail -1
sleep 1

say "Step 2 of 2: install the Longhand skill"
type_cmd "claude plugin install longhand-skills@longhand-hub"
claude plugin install longhand-skills@longhand-hub 2>/dev/null | tail -1
sleep 1.5

say "Some evidence for it to read: one person's week (a sample)"
type_cmd "head -12 my-week.md"
head -12 my-week.md
sleep 3

say "Ask for a roadmap: where am I the bottleneck, and what could an agent take over?"
type_cmd "claude -p '/longhand-skills:longhand roadmap. My week is in my-week.md.'"
printf '\033[2m(Claude is working: reading the skill and the file...)\033[0m\n'
claude -p '/longhand-skills:longhand roadmap. My week is in my-week.md. Put the whole roadmap in your final message.' \
  --model opus --setting-sources project \
  --settings '{"disableAllHooks":true,"enabledPlugins":{"longhand-skills@longhand-hub":true}}' \
  --output-format stream-json --verbose \
  --allowedTools Read Skill >"$S/demo-claude.jsonl" 2>"$S/demo-claude.err"
skill=$(grep -o -m1 'longhand-hub/longhand-skills/[0-9.]*' "$S/demo-claude.jsonl")
printf '\033[2mskill loaded: %s\033[0m\n\n' "${skill:-NOT FOUND}"
jq -r 'select(.type=="result") | .result' "$S/demo-claude.jsonl" | sed "s#$HERE/##g" >"$S/demo-claude-out.md"
slow_print "$S/demo-claude-out.md"

say "Two commands to install, one sentence to use. github.com/technical-leaders/longhand-hub"
sleep 3
