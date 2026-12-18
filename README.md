# Longhand Skills Hub

Skills from [Technical Leaders](https://www.technical-leaders.com/longhand) for your AI coding agent.
Install once, then ask your agent in plain words.

## Install

**Codex** (paste in a terminal)

```sh
codex plugin marketplace add technical-leaders/longhand-hub && codex plugin add longhand-skills@longhand-hub
```

**Claude Code** (paste in a terminal)

```sh
claude plugin marketplace add technical-leaders/longhand-hub && claude plugin install longhand-skills@longhand-hub
```

**Codex app**: Settings → Plugins → Add → Add a marketplace → `technical-leaders/longhand-hub` → Longhand → Install.

**Claude app**: Plugins → Add → Add marketplace → `technical-leaders/longhand-hub` → Sync → Longhand → Add.

Start a new chat after installing.

## Try it

Type **Longhand roadmap**. That is all.

Longhand asks once whether it may read a summary of your last 7 days of sessions in that app on this computer: your own messages and the agent's final replies, with secrets removed, at most 60 sessions. The summary becomes part of the chat, so it goes to the model provider like anything you paste. In the Claude app it asks instead whether it may search your past chats and saved memory there. Say no and it asks you three short questions.

You get the same four parts every time:

- **Where work waits on you**: up to three things, with hours a week, each marked counted or estimate.
- **Pilot**: one thing to hand to an agent, its first step and a success test with a date.
- **Check back**: when to ask "Longhand track ROI" to measure it.
- A saved copy, `longhand-roadmap-<date>.md`, where the app can write files.

| Ask | What you get |
|---|---|
| `Longhand roadmap` | Where you are the bottleneck, and one pilot an agent could take over |
| `Longhand review performance` | Which of your skills and instructions help, overlap, or need fixing |
| `Longhand track ROI` | Human hours saved by AI work in the last week, with low, central and high estimates |

Shortcuts: `$longhand` in Codex, `/longhand` in Claude Code and the Claude app.

## Update

Type **Longhand update**. In Claude Code and Codex it runs the plugin manager and reports the version it reads back. In the Claude app it tells you where to click: Plugins → Longhand → ⋯ → Check for updates → Update. Copies installed some other way update from the official release at technical-leaders.com.

**On 1.1.1?** That version updates only from the official release, so "Longhand update" reports it unavailable. Move to the current version once with the plugin manager, then start a new chat; from then on, "Longhand update" works on its own.

```sh
codex plugin marketplace upgrade longhand-hub && codex plugin add longhand-skills@longhand-hub
```

```sh
claude plugin marketplace update longhand-hub && claude plugin update longhand-skills@longhand-hub
```

In the Claude app: Plugins → Longhand → ⋯ → Check for updates → Update. In the Codex app: Plugins → `longhand-hub` → Sync.

## See it work

Real runs ending in a roadmap. The desktop app videos are 1.2.1: Longhand asks before reading your history (past chats and memory in the Claude app, local sessions in the Codex app), is told no, and builds the roadmap from three answers. The terminal recordings are 1.1.1, which read a [sample week](demo/my-week.md) from a file; their 1.2.1 recordings will replace them.

**Codex**

![Longhand installed and run in Codex](demo/demo-codex.gif)

**Claude Code**

![Longhand installed and run in Claude Code](demo/demo-claude.gif)

Full-length videos: [Codex](demo/demo-codex.mp4) (60s), [Claude Code](demo/demo-claude.mp4) (79s).
Desktop apps: [Codex app](demo/demo-codex-app.mp4) (288s, 1.2.1), [Claude app](demo/demo-claude-app.mp4) (170s, 1.2.1).
Re-record with `demo/record-codex.sh` or `demo/record-claude.sh` under `asciinema rec`.

## What's in the hub

| Plugin | Skill | For |
|---|---|---|
| `longhand-skills` | `longhand`: roadmap, review performance, track ROI, update | everyone |

Coming with more skills: `longhand-hub-router` finds the right skill once the hub holds three or more. It is published now; [INSTALL.md](INSTALL.md) lists it.

[INSTALL.md](INSTALL.md) has every install line, Claude Desktop included.
