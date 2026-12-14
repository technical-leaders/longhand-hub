# Longhand Skills Hub

Skills from [Technical Leaders](https://www.technical-leaders.com/longhand) for your AI coding agent.
Install once, then ask your agent in plain words.

## Install

**Codex**

```sh
codex plugin marketplace add technical-leaders/longhand-hub
codex plugin add longhand-skills@longhand-hub
```

**Claude Code**

```sh
claude plugin marketplace add technical-leaders/longhand-hub
claude plugin install longhand-skills@longhand-hub
```

Start a new session after installing.

## Try it

| Ask your agent | What you get |
|---|---|
| `$longhand roadmap` (Codex) or `/longhand-skills:longhand roadmap` (Claude Code) | Where you are the bottleneck, and what an agent could take over |
| `review performance` | Which of your skills and instructions help, overlap, or need fixing |
| `track ROI` | Human hours saved by AI work in the last week, with low, central and high estimates |

## See it work

Real runs, from no Longhand installed to a roadmap, on the [sample week](demo/my-week.md).

**Codex**

![Longhand installed and run in Codex](demo/demo-codex.gif)

**Claude Code**

![Longhand installed and run in Claude Code](demo/demo-claude.gif)

Re-record with `demo/record-codex.sh` or `demo/record-claude.sh` under `asciinema rec`.

## What's in the hub

| Plugin | Skill | For |
|---|---|---|
| `longhand-skills` | `longhand`: roadmap, review performance, track ROI | everyone |
| `longhand-hub-router` | `longhand-hub`: "is there a skill for…" finds and installs the right one | everyone |

[INSTALL.md](INSTALL.md) has every install line, Claude Desktop included.
