# Manual and external actions

Actions this hub needs that only the owner of technical-leaders.com can take. Design:
[ADR 0001](adr/0001-first-roadmap-without-homework.md).

## EXT-1: Serve the release manifest

- Owner: technical-leaders.com site owner
- Trigger: `https://www.technical-leaders.com/downloads/longhand/latest.json` answers HTTP 404 (checked 2026-12-15).
- Action: publish the manifest the skill's `update` section reads (version, download URL, SHA-256, byte length, skill name) at that URL, with the matching skill package beside it.
- Evidence to record: `curl -sI` of the URL showing 200 and `content-type: application/json`.
- Agent follow-up after evidence exists: run "Longhand update" on a copy installed from a ZIP and confirm it reports the manifest's version.
- Product/release impact: ChatGPT, Copilot and uploaded installs cannot update; plugin installs are unaffected.
- Status: pending

## EXT-2: Agree the 1.2.0 release

- Owner: technical-leaders.com site owner
- Trigger: this hub publishes Longhand 1.2.0 while the official release is 1.1.1.
- Action: publish the hub's `skills/shared/longhand/` as the official 1.2.0, or choose another number for it.
- Evidence to record: the version in the manifest from EXT-1.
- Agent follow-up after evidence exists: if the number differs, republish the hub at that number with `lh-hub plugin define` and `lh-hub market`.
- Product/release impact: until aligned, a ZIP install of a different 1.2.0 and the hub's 1.2.0 would report "already current" to each other.
- Status: pending

## EXT-3: An install section on technical-leaders.com/longhand

- Owner: technical-leaders.com site owner
- Trigger: the page has no install instructions for Codex or Claude.
- Action: add the README's Install block (one line per CLI, one click path per desktop app) and the words "Longhand roadmap".
- Evidence to record: the page URL showing the section.
- Agent follow-up after evidence exists: none.
- Product/release impact: people arriving from the site have no way in except this repo.
- Status: pending

## EXT-4: More skills for the hub

- Owner: Technical Leaders
- Trigger: the hub carries one skill, so the router is listed under "Coming with more skills".
- Action: choose two or more further skills to publish through the hub.
- Evidence to record: the skills' source folders.
- Agent follow-up after evidence exists: submit them with `lh-hub submit`, define their plugins, run `lh-hub market`; the router then moves to the main install table.
- Product/release impact: the router stays secondary.
- Status: pending

## EXT-5: Merge the 1.2.0 pull request

- Owner: technical-leaders/longhand-hub maintainer
- Trigger: Longhand 1.2.0 is on the `docs/demo-videos` branch (pull request #1); the desktop apps install from `main`, which carries 1.1.1.
- Action: review and merge pull request #1.
- Evidence to record: `main` showing `longhand-skills/plugin.json` at 1.2.0.
- Agent follow-up after evidence exists: record a run of at most 60 seconds in the Codex app (history path) and the Claude app (three-question path), each roadmap passing `lh-hub check-roadmap`, with no private data on screen; add the mp4 to `demo/` and the README.
- Product/release impact: until then the desktop apps install 1.1.1, and the README's demo videos show 1.1.1 reading a sample file.
- Status: pending
