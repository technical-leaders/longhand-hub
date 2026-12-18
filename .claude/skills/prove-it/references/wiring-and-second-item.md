# Wiring and second item

## The publishing chain (L5)

A skill change reaches a user only through every hop:

1. `skills/shared/<skill>/SKILL.md` and its `scripts/`, with `metadata.version` bumped.
2. `lh-hub submit .` and `lh-hub review <skill> accept` (store, not git).
3. `lh-hub plugin define <plugin> --version <same version> …` (store, not git).
4. `lh-hub bundle . <plugin>`: copies into `<plugin>/skills/`.
5. `lh-hub market .`: writes both plugin manifests, both marketplaces and `INSTALL.md`.
6. Merge to `main`: the agents install from the repository's default branch.

Missing hop 3 is the silent one: `market --check` stays green at the old version. `lh-hub verify .
--source .` catches it (plugin version not equal to `metadata.version`).

## The run chain, per agent (L5)

Request → skill loaded (Claude Code `Skill` call `longhand-skills:longhand`; Codex reads
`plugins/cache/longhand-hub/longhand-skills/<v>/skills/longhand/SKILL.md`) → Python probe →
consent → `history.py read --client <claude-code|codex>` → roadmap → `history.py save`. A change
to one client's branch with no matching change to the other is a finding unless the PR says why.

## Second item and exits (L6), facts from this repo

- `history.py read` caps sessions **after** the automated filter; a change that caps first lets
  `sdk-cli` sessions (most recent Claude Code files on a heavy machine) crowd out the person's own.
- The 48 KB budget is split across sessions; the first session is always shown at least one turn.
  Ask what the last of 60 sessions gets.
- `save` suffixes `-2`, `-3` on the same day and stops at 99; ask what the 100th does.
- Evidence order has four exits (chat, history, past-chat search, three questions) and two
  failure exits (probe fails, consent declined). A new exit must still produce the four-section
  roadmap.
- Update has four outcomes; a failed command must leave the installed version and report
  "update unavailable".
- Incident, 2026-12-15: an E2E run reused the previous scenario's working folder, read the saved
  roadmap there, and skipped the consent question. Each scenario needs its own folder.
