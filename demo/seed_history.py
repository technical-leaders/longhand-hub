#!/usr/bin/env python3
"""Write a sample week of agent sessions for a head of customer success, for demos and tests.

Claude Code: <projects-dir>/<encoded project>/<id>.jsonl with entrypoint "cli".
Codex: <codex-home>/sessions/YYYY/MM/DD/rollout-<id>.jsonl from "Codex Desktop".
Each session is dated by modification time across the last six days, so history.py's
seven-day window reads all of them.
"""

import argparse
import json
import os
import re
import time
import uuid
from pathlib import Path

WEEK = [
    (6, "Go through the 23 support tickets escalated over the weekend and tell me which need engineering.",
     "4 need engineering: two login failures, one data export bug, one billing sync. The rest are how-to questions."),
    (6, "Draft DMs to my 6 CSMs asking for their account updates before the 10:00 sync.",
     "Six DMs drafted, one per CSM, asking for renewals at risk, expansions and blockers."),
    (6, "Write the renewal-risk summary for the CEO from these HubSpot notes and the usage dashboard numbers.",
     "Summary drafted: 3 accounts at high risk, 2 at medium, with the usage drop for each."),
    (5, "Here are 5 QBR decks from the team. Same problems as last week? Missing usage trend and no next steps.",
     "Yes: 4 of 5 lack the usage trend slide and 3 have no next steps. Comments drafted per deck."),
    (5, "Write the follow-up email for my Acme Corp call. Notes attached.",
     "Follow-up drafted with the three action items and the renewal date."),
    (5, "Look up contract value and churn risk for these 3 discount requests so I can approve them.",
     "Contract values and risk scores listed; two are low risk, one is a renewal at risk."),
    (4, "Triage the 17 tickets escalated since yesterday.",
     "2 need engineering, both on the reporting module."),
    (4, "Make an onboarding checklist for 2 new customers from the last one we used.",
     "Two checklists drafted from the previous template with the new customers' integrations."),
    (4, "Where is the latest pricing sheet? The team asked me again.",
     "It is the December pricing PDF in the shared drive; I drafted a pinned message for the team channel."),
    (3, "Update the renewal-risk summary for the CEO with this week's numbers, same sources as Monday.",
     "Updated: one account moved from medium to high risk after a usage drop of 30%."),
    (3, "Follow-up email for the Globex call, notes below.",
     "Drafted with the two open questions and the next meeting date."),
    (3, "2 more discount requests: pull contract value and churn risk again.",
     "Both listed; one needs your call because the account is in its renewal month."),
    (2, "Triage the 19 tickets escalated since Wednesday.",
     "3 need engineering; 16 are answered by existing help articles."),
    (2, "Build the weekly leadership report: NPS, churn and expansion from the 3 dashboards.",
     "Report drafted with NPS 41, gross churn 1.8% and two expansions."),
    (1, "Review 3 more QBR decks, same checklist as Tuesday.",
     "2 of 3 still lack the usage trend; comments drafted."),
]


def stamp(path, days_ago, n):
    when = time.time() - days_ago * 86400 + n * 60
    os.utime(path, (when, when))


def write(path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record) + "\n")


def claude(projects, project):
    folder = projects / re.sub(r"[^A-Za-z0-9]", "-", str(Path(project).resolve()))
    for n, (days, ask, reply) in enumerate(WEEK):
        path = folder / "{}.jsonl".format(uuid.uuid4())
        write(path, [
            {"type": "user", "entrypoint": "cli", "cwd": project, "message": {"role": "user", "content": ask}},
            {"type": "assistant", "entrypoint": "cli", "message": {"role": "assistant",
                                                                    "content": [{"type": "text", "text": reply}]}},
        ])
        stamp(path, days, n)
    return folder


def codex(home):
    for n, (days, ask, reply) in enumerate(WEEK):
        day = time.localtime(time.time() - days * 86400)
        path = home / "sessions" / time.strftime("%Y/%m/%d", day) / "rollout-{}.jsonl".format(uuid.uuid4())
        write(path, [
            {"type": "session_meta", "payload": {"originator": "Codex Desktop", "source": "vscode",
                                                 "creator_account_id": "sample-account", "cwd": "/Users/sample"}},
            {"type": "response_item", "payload": {"type": "message", "role": "user",
                                                  "content": [{"type": "input_text", "text": ask}]}},
            {"type": "event_msg", "payload": {"type": "task_complete", "last_agent_message": reply}},
        ])
        stamp(path, days, n)
    return home / "sessions"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--client", choices=["claude-code", "codex"], required=True)
    parser.add_argument("--home", required=True, help="Claude projects dir, or CODEX_HOME")
    parser.add_argument("--project", help="Claude Code: the working folder the sessions belong to")
    args = parser.parse_args()
    if args.client == "claude-code":
        print(claude(Path(args.home), args.project or os.getcwd()))
    else:
        print(codex(Path(args.home)))


if __name__ == "__main__":
    main()
