#!/bin/bash
# Real-run Codex demo for asciinema: a fresh CODEX_HOME, the two README install lines, one roadmap.
S=${DEMO_TMP:-$(mktemp -d)}; HERE=$(cd "$(dirname "$0")" && pwd)
export CODEX_HOME=$S/codex-demo-home
rm -rf "$CODEX_HOME"; mkdir -p "$CODEX_HOME"; cp ~/.codex/auth.json "$CODEX_HOME/"
cd "$HERE" || exit 1
clear

say() { printf '\n\033[1;36m# %s\033[0m\n' "$1"; sleep 2; }
type_cmd() {
  printf '\033[1;32m$\033[0m '
  local i; for ((i = 0; i < ${#1}; i++)); do printf '%s' "${1:i:1}"; sleep 0.025; done
  echo; sleep 0.5
}
slow_print() {
  # rendered markdown, scrolled slowly enough to read in the video
  glow -s dark -w 106 "$1" | while IFS= read -r line; do printf '%s\n' "$line"; sleep 0.22; done
}

say "Longhand in Codex. Starting from a Codex with no Longhand installed."
type_cmd "codex plugin list | grep longhand || echo 'nothing installed'"
codex plugin list | grep longhand || echo 'nothing installed'
sleep 1.5

say "Step 1 of 2: add the Longhand Skills Hub"
type_cmd "codex plugin marketplace add technical-leaders/longhand-hub"
codex plugin marketplace add technical-leaders/longhand-hub | head -1
sleep 1

say "Step 2 of 2: install the Longhand skill"
type_cmd "codex plugin add longhand-skills@longhand-hub"
codex plugin add longhand-skills@longhand-hub | head -1
sleep 1.5

say "Some evidence for it to read: one person's week (a sample)"
type_cmd "head -12 my-week.md"
head -12 my-week.md
sleep 3

say "Ask for a roadmap: where am I the bottleneck, and what could an agent take over?"
type_cmd "codex exec '\$longhand roadmap. My week is in my-week.md.'"
printf '\033[2m(Codex is working: reading the skill and the file...)\033[0m\n'
codex exec --skip-git-repo-check --sandbox read-only -o "$S/demo-codex-out.md" \
  '$longhand roadmap. My week is in my-week.md.' >/dev/null 2>"$S/demo-codex.err"
skill=$(grep -o -m1 'longhand-skills/[0-9.]*/skills/longhand/SKILL.md' "$S/demo-codex.err")
printf '\033[2mskill loaded: %s\033[0m\n\n' "${skill:-NOT FOUND}"
sed "s#$HERE/##g" "$S/demo-codex-out.md" > "$S/demo-codex-out.clean.md"
slow_print "$S/demo-codex-out.clean.md"

say "Two commands to install, one sentence to use. github.com/technical-leaders/longhand-hub"
sleep 3
