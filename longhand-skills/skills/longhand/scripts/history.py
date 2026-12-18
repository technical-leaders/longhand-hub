#!/usr/bin/env python3
"""Read a redacted, capped digest of this computer's agent sessions, or save a roadmap.

read: only the person's own messages and the agent's final reply per turn are emitted; tool
calls, tool results, file contents, system and developer text never are. Standard library
only, Python 3.9 or newer.
save: writes the roadmap from stdin to the working folder under a dated name, never
overwriting, and refuses one that breaks the roadmap's shape. check: lists the ways a roadmap
on stdin breaks that shape.
"""

import argparse
import datetime as dt
import json
import os
import re
import sys
import time
from pathlib import Path

MAX_SESSIONS = 60
MAX_CHARS = 400
MAX_REPLY_CHARS = 200
MAX_BYTES = 48 * 1024
RECENT_SECONDS = 600
CLAUDE_INTERACTIVE = {"cli", "claude-desktop", "claude-vscode", "claude-jetbrains"}
CODEX_AUTOMATED = {"codex_exec"}
INJECTED_PREFIXES = ("<", "# AGENTS.md", ">>>", "The following is", "This session is being continued")

SECRET_PATTERNS = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.S),
    re.compile(r"\b(?:sk|pk|rk)-[A-Za-z0-9_\-]{16,}"),
    re.compile(r"\b(?:ghp|gho|ghs|ghu|github_pat|glpat|xox[abpr])[-_][A-Za-z0-9_\-]{16,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"https://hooks\.slack\.com/\S+"),
    re.compile(r"\bAIza[0-9A-Za-z_\-]{30,}"),
    re.compile(r"\b\d/0A[A-Za-z0-9_\-]{20,}"),
    re.compile(r"(?i)(?:password|passwd|secret|token|api[_-]?key)[A-Za-z0-9_\-]*\s*[:=]\s*\S+"),
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-+/=]{16,}"),
    re.compile(r"\beyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+"),
    re.compile(r"\b[0-9a-fA-F]{32,}\b"),
    re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"),
]


# Every long run of key characters, slashes included: AWS secret keys and base64 carry slashes,
# and a key written as a folder name cannot be told from a path, so long paths go too.
LONG_RUN = re.compile(r"[A-Za-z0-9+/_\-]{32,}={0,2}")


def redact(text):
    for pattern in SECRET_PATTERNS:
        text = pattern.sub("[redacted]", text)
    return LONG_RUN.sub("[redacted]", text)


def clip(text, limit=MAX_CHARS):
    text = " ".join(text.split())
    if len(text) > limit:
        return text[:limit] + " [cut]", True
    return text, False


def is_injected(text):
    return text.lstrip().startswith(INJECTED_PREFIXES)


def read_lines(path):
    with open(path, "r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            try:
                record = json.loads(line)
            except ValueError:
                continue
            if isinstance(record, dict):
                yield record


def first_record(path, predicate):
    for record in read_lines(path):
        if predicate(record):
            return record
    return None


def default_root(client):
    if client == "claude-code":
        return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    return Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")


def candidate_files(client, root, project, since, until):
    if client == "claude-code":
        base = root / "projects"
        folders = [base]
        if project:
            # A subfolder's transcripts sit in a sibling folder whose name extends the project's;
            # the session's recorded cwd then tells a real subfolder from a lookalike name.
            name = re.sub(r"[^A-Za-z0-9]", "-", str(Path(project).resolve()))
            folders = [base / name] + sorted(base.glob(name + "-*"))
        files = [p for folder in folders for p in folder.glob("**/*.jsonl") if "subagents" not in p.parts]
    else:
        files = list((root / "sessions").glob("*/*/*/rollout-*.jsonl"))
    picked = []
    for path in files:
        mtime = path.stat().st_mtime
        if since <= mtime <= until:
            picked.append((mtime, path))
    picked.sort(reverse=True)
    return [path for _, path in picked]


def claude_text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(part.get("text", "") for part in content
                         if isinstance(part, dict) and part.get("type") == "text")
    return ""


def claude_session(path):
    head = first_record(path, lambda r: "entrypoint" in r)
    entrypoint = head.get("entrypoint") if head else None
    # The last assistant text before the next typed message is that turn's reply; a reply to an
    # injected message (a slash command, a reminder) belongs to no turn and is dropped.
    turns, current = [], None
    for record in read_lines(path):
        if record.get("isSidechain") or record.get("isMeta"):
            continue
        kind = record.get("type")
        message = record.get("message") or {}
        if kind == "user":
            text = claude_text(message.get("content"))
            if not text.strip():
                continue
            if is_injected(text):
                current = None
            else:
                current = {"person": text, "final": None}
                turns.append(current)
        elif kind == "assistant" and current is not None:
            text = claude_text(message.get("content"))
            if text.strip():
                current["final"] = text
    project = head.get("cwd") if head else None
    return {"kind": entrypoint, "account": None, "project": project, "turns": turns}


def codex_session(path):
    meta = first_record(path, lambda r: r.get("type") == "session_meta") or {}
    payload = meta.get("payload") or {}
    records = list(read_lines(path))
    # Newer rollouts log the typed text as a user_message event; older ones only as a
    # response_item. A reply belongs to the turn it completes, so pair in event order: an
    # aborted turn gets none, and an injected message's reply is dropped with it.
    typed_events = any(r.get("type") == "event_msg" and (r.get("payload") or {}).get("type") == "user_message"
                       for r in records)
    turns, current = [], None
    for r in records:
        p = r.get("payload") or {}
        text = None
        if typed_events and r.get("type") == "event_msg" and p.get("type") == "user_message":
            text = p.get("message", "")
        elif not typed_events and r.get("type") == "response_item" and p.get("type") == "message" \
                and p.get("role") == "user":
            text = "\n".join(c.get("text", "") for c in p.get("content") or [] if c.get("type") == "input_text")
        if text is not None:
            if text.strip() and not is_injected(text):
                current = {"person": text, "final": None}
                turns.append(current)
            else:
                current = None
        elif r.get("type") == "event_msg" and p.get("type") == "task_complete":
            if current is not None and p.get("last_agent_message"):
                current["final"] = p["last_agent_message"]
            current = None
        elif r.get("type") == "event_msg" and p.get("type") == "turn_aborted":
            current = None
    kind = payload.get("originator")
    if payload.get("source") == "exec":
        kind = "codex_exec"
    return {"kind": kind, "account": payload.get("creator_account_id"),
            "project": payload.get("cwd"), "turns": turns}


def session_kind(client, path):
    """Classify a session from its first matching record, before the file is read in full."""
    if client == "claude-code":
        head = first_record(path, lambda r: "entrypoint" in r)
        return head.get("entrypoint") if head else None
    meta = (first_record(path, lambda r: r.get("type") == "session_meta") or {}).get("payload") or {}
    return "codex_exec" if meta.get("source") == "exec" else meta.get("originator")


def session_cwd(client, path):
    """The working folder a session recorded, from its first record that names one."""
    if client == "claude-code":
        return (first_record(path, lambda r: "cwd" in r) or {}).get("cwd")
    return ((first_record(path, lambda r: r.get("type") == "session_meta") or {}).get("payload") or {}).get("cwd")


def interactive(client, kind):
    if client == "claude-code":
        return kind in CLAUDE_INTERACTIVE, kind not in CLAUDE_INTERACTIVE and not str(kind).startswith("sdk")
    return kind not in CODEX_AUTOMATED, False


def cmd_read(args):
    root = Path(args.root) if args.root else default_root(args.client)
    now = time.time()
    since = now - args.days * 86400
    until = now - RECENT_SECONDS
    files = candidate_files(args.client, root, args.project, since, until)
    reader = claude_session if args.client == "claude-code" else codex_session
    skipped = {"automated": 0, "unknown entrypoint": 0, "other account": 0, "other project": 0,
               "no typed messages": 0}
    project = Path(args.project).resolve() if args.project else None
    sessions, account = [], None
    for path in files:
        if len(sessions) >= MAX_SESSIONS:
            break
        keep, unknown = interactive(args.client, session_kind(args.client, path))
        if not keep:
            skipped["unknown entrypoint" if unknown else "automated"] += 1
            continue
        if project:
            where = session_cwd(args.client, path)
            where = Path(where).resolve() if where else None
            if where is None or (where != project and project not in where.parents):
                skipped["other project"] += 1
                continue
        session = reader(path)
        if session["account"]:
            account = account or session["account"]
            if session["account"] != account:
                skipped["other account"] += 1
                continue
        if not session["turns"]:
            skipped["no typed messages"] += 1
            continue
        session["date"] = dt.date.fromtimestamp(path.stat().st_mtime).isoformat()
        sessions.append(session)
    more = max(0, len(files) - sum(skipped.values()) - len(sessions))
    blocks, cut_messages, cut_turns = [], 0, 0
    budget = (MAX_BYTES - 2048) // max(1, len(sessions))
    for session in sessions:
        lines = ["## {} {} ({} turns)".format(
            session["date"], Path(session["project"]).name if session["project"] else "", len(session["turns"]))]
        used = len(lines[0].encode("utf-8")) + 1
        for shown, turn in enumerate(session["turns"]):
            turn_lines = []
            for label in ("person", "final"):
                if turn[label]:
                    text, cut = clip(redact(turn[label]), MAX_CHARS if label == "person" else MAX_REPLY_CHARS)
                    cut_messages += cut
                    turn_lines.append("{}: {}".format("you" if label == "person" else "agent", text))
            text = "\n".join(turn_lines)
            cost = len(text.encode("utf-8")) + 1
            if not shown and used + cost > budget:
                room = max(0, budget - used - len(" [cut]") - 1)
                turn_lines = [text.encode("utf-8")[:room].decode("utf-8", "ignore") + " [cut]"]
                cost = len(turn_lines[0].encode("utf-8")) + 1
            elif shown and used + cost > budget:
                cut_turns += len(session["turns"]) - shown
                lines.append("(+{} more turns)".format(len(session["turns"]) - shown))
                break
            lines.extend(turn_lines)
            used += cost
        blocks.append("\n".join(lines) + "\n")
    start = dt.date.fromtimestamp(since).isoformat()
    end = dt.date.fromtimestamp(now).isoformat()
    header = [
        "# Longhand history digest: {}".format(args.client),
    ]
    folder = root / ("projects" if args.client == "claude-code" else "sessions")
    if not folder.is_dir():
        header.append("no history folder at {}".format(folder))
    header += [
        "window: {} to {} ({} days); sessions read: {}".format(start, end, args.days, len(blocks)),
        "skipped: " + ", ".join("{} {}".format(v, k) for k, v in skipped.items() if v) if any(skipped.values()) else "skipped: none",
        "cut: {} long messages, {} turns over the size cap, {} sessions beyond the first {}".format(
            cut_messages, cut_turns, more, MAX_SESSIONS),
        "",
    ]
    sys.stdout.write("\n".join(header) + "\n".join(blocks))
    return 0


HEADINGS = ("# Longhand roadmap", "## Where work waits on you", "## Pilot", "## Check back")
PROSE_LIMIT = 300
ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def _heading_is(line, heading):
    return line == heading or (line.startswith(heading) and line[len(heading):len(heading) + 1] in (",", " ", ":"))


def _section(lines, heading):
    out, inside = [], False
    for line in lines:
        if inside and line.startswith("#"):
            break
        if inside:
            out.append(line)
        elif _heading_is(line, heading):
            inside = True
    return out


def roadmap_failures(text):
    """Each way text breaks the roadmap contract; the same rules as `lh-hub check-roadmap`."""
    lines = [line.strip() for line in text.splitlines()]
    failures = ["missing heading: " + h for h in HEADINGS if not any(_heading_is(l, h) for l in lines)]
    if not any(l.startswith("Evidence:") for l in lines):
        failures.append("missing line: Evidence:")
    rows = [[c.strip() for c in l.strip("|").split("|")] for l in _section(lines, HEADINGS[1]) if l.startswith("|")]
    if not rows:
        failures.append("no table under ## Where work waits on you")
    elif len(rows[0]) != 4:
        failures.append("table has {} columns, not 4".format(len(rows[0])))
    data = [r for r in rows[1:] if not all(set(c) <= set("-:") for c in r)]
    if not 1 <= len(data) <= 3:
        failures.append("table has {} rows, not 1 to 3".format(len(data)))
    for n, row in enumerate(data, 1):
        if len(row) != 4:
            failures.append("row {} has {} cells, not 4".format(n, len(row)))
        hours = row[-1].lower().rstrip(" .*_") if row else ""
        if not hours.endswith(("(counted)", "(estimate)")):
            failures.append("row {} hours not marked counted or estimate".format(n))
    prose = sum(len(l.split()) for l in lines if not l.startswith("#") and not l.startswith("|"))
    if prose > PROSE_LIMIT:
        failures.append("{} words of prose, over {}".format(prose, PROSE_LIMIT))
    title = next((l for l in lines if _heading_is(l, HEADINGS[0])), "")
    made = ISO_DATE.search(title)
    if title and not made:
        failures.append("heading has no YYYY-MM-DD date")
    pilot_dates = [m.group(0) for l in _section(lines, HEADINGS[2]) for m in ISO_DATE.finditer(l)]
    if not pilot_dates:
        failures.append("## Pilot has no YYYY-MM-DD date for the success test")
    elif made:
        try:
            due = (dt.date.fromisoformat(made.group(0)) + dt.timedelta(days=7)).isoformat()
        except ValueError:
            failures.append("heading date {} is not a real date".format(made.group(0)))
            return failures
        if due not in pilot_dates:
            failures.append("## Pilot date is not {}, seven days after the roadmap".format(due))
    return failures


def cmd_check(args):
    failures = roadmap_failures(sys.stdin.read())
    sys.stdout.write("\n".join(failures) + "\n" if failures else "roadmap keeps the contract\n")
    return 1 if failures else 0


def cmd_save(args):
    target = Path(args.dir).resolve()
    if target != Path.cwd().resolve():
        sys.stderr.write("save: --dir must be the current working folder\n")
        return 2
    text = redact(sys.stdin.read())
    failures = roadmap_failures(text)
    if failures:
        sys.stderr.write("save: not saved, the roadmap breaks its shape; fix these and save again:\n")
        sys.stderr.write("\n".join(failures) + "\n")
        return 1
    stem = "longhand-roadmap-{}".format(dt.date.today().isoformat())
    for n in range(1, 100):
        path = target / ("{}.md".format(stem) if n == 1 else "{}-{}.md".format(stem, n))
        try:
            with open(path, "x", encoding="utf-8") as handle:
                handle.write(text)
        except FileExistsError:
            continue
        sys.stdout.write("{}\n".format(path))
        return 0
    sys.stderr.write("save: too many roadmaps today\n")
    return 2


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    read = sub.add_parser("read")
    read.add_argument("--client", choices=["claude-code", "codex"], required=True)
    read.add_argument("--days", type=int, default=7, choices=range(1, 31), metavar="1..30")
    read.add_argument("--project")
    read.add_argument("--root")
    save = sub.add_parser("save")
    save.add_argument("--dir", required=True)
    save.add_argument("--stdin", action="store_true", required=True)
    sub.add_parser("check")
    args = parser.parse_args(argv)
    return {"read": cmd_read, "save": cmd_save, "check": cmd_check}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
