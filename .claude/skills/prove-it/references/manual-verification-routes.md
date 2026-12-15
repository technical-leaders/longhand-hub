# Manual verification routes

No check runs on a pull request here, so every row is a routine hand-check for a diff that touches
its paths.

| Paths touched | run | pass |
|---|---|---|
| `skills/shared/*/scripts/` | `python3 -m unittest discover -s tests` | `OK`, and the test count printed |
| any skill source or generated plugin | `lh-hub verify . --source .` then `lh-hub market --check .` | both exit 0 |
| `SKILL.md` roadmap, evidence or update sections, `history.py` | `OUT=<dir> CLIENTS=codex bash demo/e2e.sh` and `OUT=<dir> CLIENTS=claude bash demo/e2e.sh` (separate commands, they can run together) | last line `<n> passed, 0 failed` for each |
| README install lines | paste each line into a clean agent home (Codex: `CODEX_HOME=$(mktemp -d)` with `auth.json` copied) | `codex plugin list` / `claude plugin list --json` shows the plugin at the expected version |
| desktop apps | no runbook exists; describe the run you did | the Codex app and the Claude app each return a roadmap that passes `lh-hub check-roadmap` |

Caveats:

- `demo/e2e.sh` for Claude Code uses the real `~/.claude` (a fresh config dir is not logged in);
  it seeds and removes its own project folder under `~/.claude/projects`.
- A user-level skill whose name matches (for example `~/.agents/skills/longhand-dev-update`) can
  win a plain-words request on the machine running the test; the E2E uses `$longhand update` for
  that reason.
- The desktop apps install from `main`; a branch is visible to them only through a marketplace
  `--ref`.
