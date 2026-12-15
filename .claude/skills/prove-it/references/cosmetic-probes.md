# Cosmetic probes

Each is a delta: run at HEAD and at base, report only what the diff added. Rule out the kill first.

| Id | Probe | Kill to rule out first |
|---|---|---|
| P3 | A test that re-declares its subject: `git grep -nE '^def (redact|clip|roadmap_failures)' -- 'tests/*.py'` | none |
| P4 | A test green on absent input: an E2E `check` that passes when the run produced nothing (`[ -s file ]` missing before a negative grep) | the scenario has a separate "the run answered" check |
| P4b | A negative check satisfied by the skill's own text: `grep -q` over a whole transcript for a phrase the skill itself contains (`history.py`, `latest.json`, "consent", "Go ahead") | the check reads executed commands or tool results only (`ran_*`, `read_*` in `demo/e2e.sh`) |
| P5 | A new check runnable only by hand (tier: runs when a human types it) | it is listed in the ledger and the PR's test plan cites its run |
| P6 | A redaction or shape regex that cannot match: test each new pattern against a real line | a unit test in `tests/test_history.py` feeds it a matching value |
| P8 | Config theatre: an env var or flag the skill or helper names that nothing reads | `git grep -n '<NAME>'` finds a reader in `history.py`, `SKILL.md` or `demo/` |
| P10 | Doc-only completion: README or ADR says a behaviour exists | grep the behaviour in `SKILL.md` or `history.py`, not the doc |
| P11 | Generated file edited by hand (a prohibition in `INSTALL.md`'s own header) | `lh-hub verify . --source .` and `lh-hub market --check .` both exit 0 at HEAD |
