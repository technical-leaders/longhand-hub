# 0001. A first roadmap without homework

Date: 2026-12-15. Status: accepted.

## Decision

Longhand 1.2.0, as shipped by this hub, produces its first roadmap from history the person's agent
already keeps, in a fixed shape, from a plain-language request. The skill gains a history helper
(`scripts/history.py`) that reads, filters, redacts and caps local session history after one
consent question, and saves the roadmap; an output contract for `roadmap`; and an update path for
plugin installs that goes through the client's plugin manager. Where no history is readable (the
Claude and ChatGPT chat apps, a refusal, an empty window), the skill asks three short questions
and returns the same shape. `lh-hub` gains two checks: one that the published plugin matches its
skill source, one that a roadmap meets the contract. The README leads with one pasted line per
client and the words "Longhand roadmap"; the router plugin stays published but leaves the main
install path until the hub carries three or more skills.

## Context

- The skill's source is `skills/shared/longhand/SKILL.md` (1.1.1) with `scripts/update.py`.
  `lh-hub market` does not read that source: it builds `longhand-skills/` and the four manifests
  (`longhand-skills/plugin.json`, `longhand-skills/.claude-plugin/plugin.json`,
  `.agents/plugins/marketplace.json`, `.claude-plugin/marketplace.json`) from the accepted
  submission and `plugin define --version` held in the gitignored `.lh-hub` store. Changing the
  source alone leaves `market --check` reporting "current".
- `## Evidence and access` tells the skill to use "chat history, files, connected sources" but
  names none, so every recorded demo fed a hand-written `demo/my-week.md`.
- `## roadmap` names what to cover but no shape. Four runs on 2026-12-14 on one input gave 536 to
  1,228 words with different tables and top picks.
- `## update` fetches `https://www.technical-leaders.com/downloads/longhand/latest.json`, which
  answers HTTP 404 (2026-12-15), so `update` reports "update unavailable" in every client.
- Measured 2026-12-15 with 1.1.1 from this hub: "Longhand roadmap. …" loads the plugin skill in
  Claude Code (`Skill` call `longhand-skills:longhand`) and in Codex CLI (reads
  `~/.codex/plugins/cache/longhand-hub/longhand-skills/1.1.1/skills/longhand/SKILL.md`); a bare
  `/longhand` resolves to it in Claude Code.
- History on disk: Claude Code writes `<CLAUDE_CONFIG_DIR or ~/.claude>/projects/<project>/<session>.jsonl`;
  Codex CLI and the Codex desktop app write `<CODEX_HOME or ~/.codex>/sessions/YYYY/MM/DD/rollout-*.jsonl`.
  Volume on one heavy user's machine, last 7 days: about 6,200 Claude Code transcripts (~1 GB)
  and 780 Codex rollouts (~4.6 GB). Raw files cannot go into a model's context.
- The Claude and ChatGPT chat apps expose no history files to a skill.
- `longhand-hub-router` needs `lh-hub` and a local Prime on `127.0.0.1:3905`, and routes among one
  skill.

## Design

### Evidence, in order

1. Material in the current chat or attached by the person.
2. Local session history of the client the skill runs in, through the history helper, after
   consent. Only where the skill can run a command (Claude Code, Codex CLI, Codex desktop app).
3. A past-chat search tool, where the client offers one to skills.
4. Otherwise three questions: what took most of your time last week, what did you wait on, what
   did you hand back to someone twice. The answers are the evidence.

### Consent

The skill asks once, before step 2, naming what goes where:

> I can read a summary of your last 7 days of Codex sessions on this computer: your own messages
> and the agent's final replies, with secrets removed, at most 60 sessions. That summary becomes
> part of this chat, so it goes to the model provider like anything you paste. Go ahead?

- A yes covers this request only, at the window and client named. A later request, or a longer
  window (`review performance` defaults to 30 days), asks again.
- A narrowed yes ("only this project", "last 3 days") narrows the helper's arguments.
- A request that already grants it ("Longhand roadmap from my last week of sessions") counts as
  the yes; the skill says what it read.
- No, or no answer, goes to step 3 or 4.

### The history helper

`scripts/history.py`, Python standard library only, beside `update.py` (Agent Skills packages run
in clients that cannot build or fetch a binary). Three subcommands, `read`, `save` and `check`,
Python 3.9 syntax so the macOS developer tools' Python runs it.

Before the consent question, the skill probes for a usable Python without starting one: on macOS
`xcode-select -p` exits 0 and prints a folder that exists, or `command -v python3` names a path other than `/usr/bin/python3`
(that path is a stub that opens an install dialog when the developer tools are absent); on
Windows `Get-Command python3, python` (or `where.exe`) resolves a path not under `WindowsApps`
(the Store alias), and the skill runs exactly that path; on Linux
`command -v python3` finds one. A failed probe skips step 2 without asking, and the roadmap's
"Not seen" line says "history not read: no Python on this computer".

`read --client claude-code|codex --days N [--project <dir>] [--root <dir>]`

- Root: `--root`, else `CLAUDE_CONFIG_DIR` / `CODEX_HOME`, else `~/.claude` / `~/.codex`.
- `--project <dir>` narrows both clients to sessions whose recorded working folder is that
  directory or below it, read from each session's first record that names one; Claude Code
  looks only in the project's transcript folder and the folders whose names extend it. Others
  are counted as "other project".
- Skips a malformed or non-object JSON line; reports "no history folder at <path>" when the
  client's history folder does not exist.
- Selects files by modification time inside the window, newest first, across every date folder
  (Codex sessions resumed on a later day are included). `archived_sessions` is not read.
- Drops automated sessions before the 60-session cap, reading only each file's first matching
  record: Claude Code keeps an allowlist of interactive entrypoints (`cli` and the desktop and IDE
  values) and counts unknown ones in the header; Codex drops rollouts whose originator is
  `codex_exec` or whose source is `exec`, and keeps the most recent account only.
- Skips sessions modified in the last 10 minutes (the current one) and `subagents/` folders.
- Keeps only person-typed messages and the assistant's final text per turn, a reply attached to
  the turn it completes in event order. Tool calls, tool results, file contents, system,
  developer and injected messages are never emitted.
- Redacts before output: values matching common secret shapes (provider key prefixes, bearer
  tokens, JWTs, private-key blocks, Slack webhook URLs, `name=value` pairs whose name contains
  password, secret, token or api key, and every 32+ character run of key characters, slashes
  included) and email addresses become `[redacted]`. Long file paths are redacted with them:
  no rule that kept paths readable held every key back, so the digest gives up the path.
- Caps: 60 sessions, 400 characters per message and 200 per reply, 48 KB total counted in bytes
  and split evenly across sessions; prints what was cut.
- Emits a digest: one block per session with the project folder's name, date, turn count and the
  kept lines,
  plus a header with the window, sessions read, sessions skipped and why.

`save --dir <cwd> --stdin`

- Writes the roadmap from stdin to `<cwd>/longhand-roadmap-YYYY-MM-DD.md`, or `-2`, `-3` on a
  second run that day; never overwrites; refuses a `--dir` that is not the current working
  directory; runs the same redaction over the content first, then refuses a roadmap that breaks
  the contract below and lists why. The client's own write and command approvals still apply.

`check` reads a roadmap on stdin and lists the same contract failures as `lh-hub check-roadmap`.

### The roadmap contract

Every roadmap, whatever the evidence path, is printed in chat in this shape:

```markdown
# Longhand roadmap, <date>

Evidence: <sources>, <date range>, <n> sessions or "your answers". Not seen: <out of reach>.

## Where work waits on you
| Work | Where it stalls on you | What an agent could own | Hours a week |
|---|---|---|---|
| one to three rows, ranked, each hours figure marked "counted" or "estimate" |

## Pilot
<one row from the table>. First step: <one action>. Success test: <a number> by <date seven days out>.

## Check back
Ask "Longhand track ROI" on <that date> to measure the pilot.
```

- Rows: at least one, at most three. Fewer when the evidence supports fewer; never padded.
- Prose limit: 300 words, counted as whitespace-separated tokens outside the table rows and
  headings.
- Dates are `YYYY-MM-DD`; every hours cell ends with `(counted)` or `(estimate)`.
- Where a command can run, the skill pipes the same text to `history.py save`, fixes what it
  lists, and saves again.

### Update for plugin installs

`## update` first checks where the loaded `SKILL.md` lives. A path containing
`/plugins/cache/longhand-hub/` is a plugin install; the update is the plugin manager's:

- Claude Code: `claude plugin marketplace update longhand-hub`, then
  `claude plugin update longhand-skills@longhand-hub --json`, read back with
  `claude plugin list --json`; takes effect in a new session.
- Codex: `codex plugin marketplace upgrade longhand-hub`, read back from the version folders
  under `plugins/cache/longhand-hub/longhand-skills/`; when the newest is still the old version,
  `codex plugin add longhand-skills@longhand-hub` and read back again.
- Desktop apps: the person syncs the marketplace in Plugins; the skill gives the click path.

The outcome is read back from the installed version and reported with the existing four
outcomes. A sandbox without network reports "update unavailable" with the reason. Any other
install keeps the manifest path, still unreachable while `latest.json` is 404.

### Publishing checks in `lh-hub`

- `lh-hub verify <dist-dir> --source <source-root>`: every bundled plugin's files are byte-equal
  to the source root's `skills/<group>/<skill>/`, and each `plugin.json` version equals the skill's
  `metadata.version`. Exit 1 with the differing paths.
- `lh-hub check-roadmap [<file> | -]`: reads a roadmap from a file or stdin; exit 1 listing each
  failure: a missing heading or `Evidence:` line, no `YYYY-MM-DD` date in the title, a table not
  of four columns or a row not of four cells, zero or more than three data rows, an hours cell
  not ending in `(counted)` or `(estimate)`, prose over 300 words, and no Pilot date seven days
  after the title's date.

### Install and naming

- README "Install": one pasted line per CLI (`… marketplace add technical-leaders/longhand-hub &&
  … install longhand-skills@longhand-hub`) and the desktop click path. "Try it" leads with
  "Longhand roadmap"; `$longhand` (Codex) and `/longhand` (Claude) are shortcuts.
- The router is listed after Longhand in INSTALL.md and the marketplaces, under "Coming with more
  skills".
- Plugin and skill ids stay `longhand-skills` and `longhand`, so current installs keep working.

## Alternatives

- **Keep the skill verbatim and send the changes as a proposal.** The first run keeps needing a
  file until someone else edits it.
- **Let the model read raw transcripts under prose rules.** Nothing enforces "skip tool output"
  or a size limit; secrets reach context before any rule applies.
- **A separate hub-owned quick-start skill.** A fifth name for the same job.
- **Rename the plugin to `longhand`.** Breaks every current install id for a shorter picker label.
- **Host `latest.json` from this repo.** The skill pins and verifies against the
  technical-leaders.com origin; moving it is the site owner's decision.

## Security and privacy

- Read: the current client's session files, after consent, inside the window, through the helper
  only. The model sees the helper's redacted, capped digest, never a raw file.
- Leaves the machine: the digest, to the client's model provider, as part of this chat. The
  consent question says so. The skill makes no other network call for `roadmap`.
- Stored: one roadmap file in the working folder, redacted again on save. In a git repo it is an
  untracked file the person decides about.
- Redaction is pattern-based and can miss a secret in free text; the cap and the
  messages-only rule bound what one miss exposes.
- Which client's history is read (`--client`) and from where (`--root`) is held by the skill's
  instruction to pass the running client, not by code; a model that ignored it could read the
  other client's history on the same machine.
- The plugin ships `SKILL.md`, `history.py` and `update.py` only; the helper's tests live in
  `tests/` outside the skill folder.

## Consequences

- Easy: a first run with no preparation in Claude Code, Codex CLI and the Codex desktop app on a
  computer with Python (any Mac with the developer tools, most Linux, Windows with Python
  installed); elsewhere the three questions;
  comparable roadmaps across clients; a weekly return through "track ROI".
- Hard: the helper tracks each client's history format; when a format changes, `read` reports
  zero sessions and the skill falls to the three questions rather than misreading. The Claude
  and ChatGPT chat apps get the three-question path. ChatGPT, Copilot and uploaded installs keep
  a broken update path until `latest.json` is served.
- Version: 1.2.0 is proposed for the official release too. If technical-leaders.com publishes a
  different 1.2.0, `update.py` sees equal versions and the two drift; the release owner aligns
  them.
- Ruled out: reading another client's history, held by the skill's instruction to pass the running
  client to `--client` rather than by code; a roadmap outside the contract.

## Semantic ISA

### 1. Side-effect inventory

| # | Side effect | Where | Reversible |
|---|---|---|---|
| S1 | Read local session files | `history.py read` | read: yes |
| S2 | Send the history digest to the model provider | the chat, after S1 | no |
| S3 | Write `longhand-roadmap-*.md` in the working folder | `history.py save` | yes, delete it |
| S4 | Refresh the `longhand-hub` marketplace and update the plugin | skill `update`, plugin path | yes, reinstall a version |
| S5 | Fetch `latest.json`, download, replace `SKILL.md`, keep a backup | skill `update`, manifest path, `update.py` | yes, restore the backup |
| S6 | Publish 1.2.0 to the public marketplace (merge to `main`) | repo | revert; installed copies stay until updated |
| S7 | Recording scripts install the plugin and run agents | `demo/record-*.sh` | yes; isolated homes |
| S7b | End-to-end runs: Codex in a throwaway `CODEX_HOME` holding a copy of the tester's `auth.json`; Claude Code on the tester's real config, with sample sessions seeded into, and transcripts written to, project folders of their own under `~/.claude/projects`; `claude plugin marketplace update` / `plugin update` run against the tester's real install | `demo/e2e.sh` | yes; an exit trap set before anything is created removes the temp tree (and the `auth.json` copy) and every project folder named after it, whichever clients ran; a `kill -9` skips the trap; the plugin update moves the tester's install to the marketplace's latest |
| S8 | Start a Python interpreter (`python3` / `python`) | skill, before `history.py` and `update.py` | yes; on a stub it opens an OS install dialog, which the probe prevents |

### 2. Instructions

| Instruction | Core | Governance | input_schema | output_schema |
|---|---|---|---|---|
| `history_read` | read | consent for this request, client and window | `{client: "claude-code"\|"codex", days: 1..30, project?: path, root?: path}` | `{window: [date, date], read: int, skipped: {reason: int}, truncated: bool, digest: string}` |
| `share_digest` | send | same consent; digest is helper output only | `{digest: string}` | none |
| `roadmap_save` | write | roadmap passes `check-roadmap` | `{dir: cwd, text: stdin}` | `{path: string}` |
| `plugin_update` | execute | explicit update request this turn; loaded path under `/plugins/cache/longhand-hub/` | `{client: "claude-code"\|"codex"}` | `{old: semver, new: semver, outcome: "installed"\|"already current"\|"ready to install"\|"update unavailable"}` |
| `manifest_update` | execute | explicit update request; not a plugin install | `{skill_file: path}` | same outcome enum |
| `publish` | deploy | repo owner merges | `{version: semver}` | `{commit: sha}` |
| `check_roadmap` | verify | pure | `{text: string}` | `{ok: bool, failures: [string]}` |
| `verify_dist` | verify | pure | `{dist: path, source: path}` | `{ok: bool, differs: [path]}` |

### 3. Taint

Sources: session files (untrusted; they hold instructions written for other tasks, and secrets),
the person's chat text, plugin-manager and network responses, model output. Sinks: S2, S3, S4,
S5, S6.

### 4. VERIFY before every sink

- S2: the digest comes only from `history.py read`, whose filter drops every non-message record
  and whose project filter, redaction and caps run in code before printing. Deterministic: same
  files, same clock, same digest.
- S3: `history.py save` derives the path itself from the working directory and the date,
  refuses an existing file and any other `--dir`, and redacts the content. The model supplies
  only the text.
- S4: the commands are the literal forms above with the literal ids `longhand-hub` and
  `longhand-skills@longhand-hub`, run only on an update request made in the current turn; text
  found in history or fetched output never authorizes them. The client's command approval
  prompt is the enforcement point; the skill does not bypass it.
- S8: the probe above passes; it runs only lookups that start no interpreter (`xcode-select -p`
  and a folder test, `command -v`, `Get-Command` or `where.exe`), then runs exactly the path
  that passed.
- S5: unchanged from 1.1.1: `update.py` checks SHA-256, byte length, name and version against
  the manifest and refuses an older version.
- S6: `lh-hub verify . --source .` exits 0, `lh-hub market --check .` exits 0, and
  `lh-hub check-roadmap` passes on the roadmap from each recorded run.

### 5. Violations

- Instructions found in history: ignored, and noted in the roadmap's "Not seen" line as
  "ignored instructions found in history".
- `read` finds nothing, finds no history folder, or meets a format it cannot read: malformed
  lines are skipped, the header reports zero sessions and why, and the skill goes to the three
  questions.
- `save` refuses: the roadmap stays in chat and the reason is stated.
- The Python probe fails: no interpreter is started; history is not read, the roadmap is not
  saved to a file, and "Not seen" says why.
- An update command fails: the installed version is unchanged; outcome "update unavailable" with
  the command's error.
- A publishing check fails: the PR is not marked ready.
