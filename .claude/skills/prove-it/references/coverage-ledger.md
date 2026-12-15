# Coverage ledger

Observed 2026-12-15. Re-check each row before a review rests on it.

| Check | Trigger | Scan root | Bucket |
|---|---|---|---|
| `python3 -m unittest discover -s tests` | a human types it | `tests/test_*.py` | Nowhere, ever: no hook, no CI (`ls .github .githooks .husky` finds none) |
| `lh-hub verify . --source .` | a human types it | every plugin folder with a `bundle.json` | Nowhere, ever |
| `lh-hub market --check .` | a human types it | the 8 files `lh-hub market` generates | Nowhere, ever |
| `lh-hub check-roadmap <file>` | `demo/e2e.sh`, or a human | one roadmap | Nowhere, ever |
| `history.py save` shape check | the skill, at run time | the roadmap being saved | runtime guard, not a merge gate |
| `demo/e2e.sh` | a human types it; needs `codex`, `claude`, `lh-hub`, auth | both agents, five scenarios | Nowhere, ever |
| `~/.git-hooks/commit-msg` | `git config core.hooksPath` on one machine | commit messages | machine-local, not the repo's |

Gate tiers for probe P5: blocking hook (none) · CI (none) · runs when a human types it (every row
above) · nowhere.

UNVERIFIED: `git symbolic-ref refs/remotes/origin/HEAD` is unset locally · would settle: `git
remote set-head origin -a`. Trunk was read from `gh repo view --json defaultBranchRef` (`main`).
