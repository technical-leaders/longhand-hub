# Guard ratchets

Guards that bound what history leaves the machine, or what shape a roadmap has. Compare each by
key at base and HEAD (`git show <base>:<file> | grep -n '<KEY>'`); a value moving in the loosening
direction is a finding unless the PR states why.

| File | Key | Loosening direction |
|---|---|---|
| `skills/shared/longhand/scripts/history.py` | `MAX_SESSIONS`, `MAX_CHARS`, `MAX_REPLY_CHARS`, `MAX_BYTES` | up |
| same | `RECENT_SECONDS` | down (the current session leaks into its own digest) |
| same | `CLAUDE_INTERACTIVE` | an entry added (more session kinds read) |
| same | `CODEX_AUTOMATED` | an entry removed |
| same | `INJECTED_PREFIXES` | an entry removed (system text read as the person's) |
| same | `SECRET_PATTERNS` | an entry removed or a pattern narrowed |
| same | `PROSE_LIMIT`, the 1..3 row rule in `roadmap_failures` | up / widened |
| `skills/shared/longhand/SKILL.md` | "Never read the session files yourself", the consent paragraph, the literal update commands | removed or softened |
| `demo/e2e.sh` | each `check` line | a check removed, or its pattern widened until it cannot fail |

`history.py`'s shape rules and `lh-hub check-roadmap` (crate `longhand-skills-hub`, module
`checks`) are two copies of one contract: a rule changed in one and not the other is a finding.
