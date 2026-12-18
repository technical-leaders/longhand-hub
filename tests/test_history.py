import io
import json
import os
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/shared/longhand/scripts"))
import history  # noqa: E402

SECRETS = {
    "anthropic": "sk-ant-api03-" + "a" * 40,
    "github": "ghp_" + "b" * 36,
    "aws": "AKIA" + "C" * 16,
    "bearer": "Bearer " + "d" * 40,
    "jwt": "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.c2lnbmF0dXJlc2lnbmF0dXJl",
    "hex": "0123456789abcdef" * 3,
    "key": "-----BEGIN PRIVATE KEY-----\nMIIabc\n-----END PRIVATE KEY-----",
    "email": "jane.doe@example.com",
    "oauth": "4/0Abcdefghijklmnopqrstuvwxyz0123",
    "pair": "password=hunter2xyz",
}


def write_jsonl(path, records, age_seconds=3600):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record) + "\n")
    stamp = time.time() - age_seconds
    os.utime(path, (stamp, stamp))


def claude_session(entrypoint, person, final, extra=()):
    records = [
        {"type": "user", "entrypoint": entrypoint, "cwd": "/work/acme", "message": {"role": "user", "content": "<command-name>/clear</command-name>"}},
        {"type": "assistant", "entrypoint": entrypoint, "message": {"role": "assistant", "content": [
            {"type": "text", "text": "reply to the command"}]}},
        {"type": "user", "entrypoint": entrypoint, "message": {"role": "user", "content": person}},
        {"type": "assistant", "entrypoint": entrypoint, "message": {"role": "assistant", "content": [
            {"type": "tool_use", "name": "Read", "input": {"file_path": "/etc/hosts"}}]}},
        {"type": "user", "entrypoint": entrypoint, "message": {"role": "user", "content": [
            {"type": "tool_result", "content": "TOOL OUTPUT " + SECRETS["anthropic"]}]}},
        {"type": "system", "entrypoint": entrypoint, "content": "SYSTEM TEXT"},
        {"type": "user", "isMeta": True, "entrypoint": entrypoint, "message": {"role": "user", "content": "META TEXT"}},
        {"type": "assistant", "entrypoint": entrypoint, "message": {"role": "assistant", "content": [
            {"type": "text", "text": "intermediate reply"}]}},
        {"type": "assistant", "entrypoint": entrypoint, "message": {"role": "assistant", "content": [
            {"type": "text", "text": final}]}},
    ]
    return records + list(extra)


def codex_session(originator, account, person, final, source="vscode"):
    return [
        {"type": "session_meta", "payload": {"originator": originator, "source": source,
                                             "creator_account_id": account, "cwd": "/work/acme"}},
        {"type": "response_item", "payload": {"type": "message", "role": "developer", "content": [
            {"type": "input_text", "text": "DEVELOPER TEXT"}]}},
        {"type": "response_item", "payload": {"type": "message", "role": "user", "content": [
            {"type": "input_text", "text": "<environment_context>ENV</environment_context>"}]}},
        {"type": "response_item", "payload": {"type": "message", "role": "user", "content": [
            {"type": "input_text", "text": person}]}},
        {"type": "response_item", "payload": {"type": "function_call_output", "output": "TOOL OUTPUT"}},
        {"type": "event_msg", "payload": {"type": "task_complete", "last_agent_message": final}},
    ]


class ReadTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def read(self, client, *extra):
        out = io.StringIO()
        with redirect_stdout(out):
            code = history.main(["read", "--client", client, "--root", str(self.root)] + list(extra))
        self.assertEqual(code, 0)
        return out.getvalue()

    def test_claude_keeps_person_and_final_text_only(self):
        write_jsonl(self.root / "projects/-work-acme/s1.jsonl",
                    claude_session("cli", "spent Tuesday chasing invoices", "final answer here"))
        digest = self.read("claude-code")
        self.assertIn("you: spent Tuesday chasing invoices", digest)
        self.assertIn("agent: final answer here", digest)
        for absent in ("TOOL OUTPUT", "SYSTEM TEXT", "META TEXT", "/clear", "reply to the command", "intermediate reply", "/etc/hosts"):
            self.assertNotIn(absent, digest)

    def test_secrets_and_emails_are_redacted(self):
        person = "ping " + " and ".join(SECRETS.values())
        write_jsonl(self.root / "projects/-work-acme/s1.jsonl", claude_session("cli", person, "ok"))
        digest = self.read("claude-code")
        for name, value in SECRETS.items():
            self.assertNotIn(value.split("\n")[0][-12:], digest, name)
        self.assertIn("[redacted]", digest)

    def test_automated_sessions_dropped_before_the_cap(self):
        for n in range(70):
            write_jsonl(self.root / "projects/-work-acme/sdk{}.jsonl".format(n),
                        claude_session("sdk-cli", "automated {}".format(n), "x"), age_seconds=700 + n)
        write_jsonl(self.root / "projects/-work-acme/human.jsonl",
                    claude_session("cli", "the human one", "y"), age_seconds=5000)
        digest = self.read("claude-code")
        self.assertIn("the human one", digest)
        self.assertNotIn("you: automated", digest)
        self.assertIn("70 automated", digest)

    def test_unknown_entrypoint_is_counted_not_read(self):
        write_jsonl(self.root / "projects/-work-acme/s1.jsonl", claude_session("mystery-app", "hidden", "x"))
        digest = self.read("claude-code")
        self.assertNotIn("hidden", digest)
        self.assertIn("1 unknown entrypoint", digest)

    def test_subagents_and_recent_and_old_sessions_excluded(self):
        write_jsonl(self.root / "projects/-work-acme/abc/subagents/a.jsonl", claude_session("cli", "subagent text", "x"))
        write_jsonl(self.root / "projects/-work-acme/now.jsonl", claude_session("cli", "current session", "x"), age_seconds=30)
        write_jsonl(self.root / "projects/-work-acme/old.jsonl", claude_session("cli", "last month", "x"), age_seconds=20 * 86400)
        digest = self.read("claude-code")
        for absent in ("subagent text", "current session", "last month"):
            self.assertNotIn(absent, digest)

    def test_long_messages_are_cut(self):
        write_jsonl(self.root / "projects/-work-acme/s1.jsonl", claude_session("cli", "word " * 2000, "x"))
        digest = self.read("claude-code")
        self.assertIn("[cut]", digest)
        self.assertIn("1 long messages", digest)
        self.assertLess(len(digest.encode()), history.MAX_BYTES + 2048)

    def test_size_cap_holds(self):
        for n in range(60):
            write_jsonl(self.root / "projects/-work-acme/s{}.jsonl".format(n),
                        claude_session("cli", "long " * 200, "reply " * 200), age_seconds=700 + n)
        digest = self.read("claude-code")
        self.assertLessEqual(len(digest.encode()), history.MAX_BYTES + 1024)
        self.assertIn("sessions read: 60", digest)

    def test_size_cap_holds_for_non_latin_text(self):
        for n in range(60):
            write_jsonl(self.root / "sessions/2026/12/14/rollout-{}.jsonl".format(n),
                        codex_session("Codex Desktop", "acct-1", "\u6f22" * 500, "\u5b57" * 500),
                        age_seconds=700 + n)
        digest = self.read("codex")
        self.assertLessEqual(len(digest.encode("utf-8")), history.MAX_BYTES)

    def test_codex_reply_goes_to_the_turn_it_completes(self):
        write_jsonl(self.root / "sessions/2026/12/14/rollout-a.jsonl", [
            {"type": "session_meta", "payload": {"originator": "Codex Desktop", "creator_account_id": "a"}},
            {"type": "response_item", "payload": {"type": "message", "role": "user",
                                                  "content": [{"type": "input_text", "text": "turn A"}]}},
            {"type": "event_msg", "payload": {"type": "turn_aborted"}},
            {"type": "response_item", "payload": {"type": "message", "role": "user",
                                                  "content": [{"type": "input_text", "text": "<environment_context>x</environment_context>"}]}},
            {"type": "event_msg", "payload": {"type": "task_complete", "last_agent_message": "reply to injected"}},
            {"type": "response_item", "payload": {"type": "message", "role": "user",
                                                  "content": [{"type": "input_text", "text": "turn B"}]}},
            {"type": "event_msg", "payload": {"type": "task_complete", "last_agent_message": "reply to B"}},
        ])
        digest = self.read("codex")
        self.assertIn("you: turn A\nyou: turn B\nagent: reply to B", digest)
        self.assertNotIn("reply to injected", digest)

    def test_claude_reply_to_an_injected_message_is_dropped(self):
        write_jsonl(self.root / "projects/-work-acme/s1.jsonl", [
            {"type": "user", "entrypoint": "cli", "cwd": "/work/acme", "message": {"role": "user", "content": "first real ask"}},
            {"type": "assistant", "entrypoint": "cli", "message": {"role": "assistant", "content": [{"type": "text", "text": "reply to first"}]}},
            {"type": "user", "entrypoint": "cli", "message": {"role": "user", "content": "<command-name>/review</command-name>"}},
            {"type": "assistant", "entrypoint": "cli", "message": {"role": "assistant", "content": [{"type": "text", "text": "reply to injected slash command"}]}},
        ])
        digest = self.read("claude-code")
        self.assertIn("you: first real ask\nagent: reply to first", digest)
        self.assertNotIn("reply to injected", digest)

    def test_automated_sessions_are_classified_from_the_first_record(self):
        calls = []
        real = history.claude_session
        history.claude_session = lambda path: calls.append(path) or real(path)
        try:
            write_jsonl(self.root / "projects/-work-acme/sdk.jsonl", claude_session("sdk-cli", "automated", "x"))
            self.read("claude-code")
        finally:
            history.claude_session = real
        self.assertEqual(calls, [])

    def test_header_names_the_project_folder_not_its_path(self):
        write_jsonl(self.root / "projects/-work-acme/s1.jsonl", claude_session("cli", "hello", "x"))
        digest = self.read("claude-code")
        self.assertIn("## ", digest)
        self.assertNotIn("/work/acme", digest)
        self.assertIn(" acme (", digest)

    def test_codex_reads_typed_text_and_final_reply(self):
        write_jsonl(self.root / "sessions/2026/12/14/rollout-a.jsonl",
                    codex_session("Codex Desktop", "acct-1", "triage the escalations", "done triage"))
        digest = self.read("codex")
        self.assertIn("you: triage the escalations", digest)
        self.assertIn("agent: done triage", digest)
        for absent in ("DEVELOPER TEXT", "ENV", "TOOL OUTPUT"):
            self.assertNotIn(absent, digest)

    def test_codex_drops_exec_and_other_accounts_and_reads_resumed(self):
        write_jsonl(self.root / "sessions/2026/12/14/rollout-new.jsonl",
                    codex_session("Codex Desktop", "acct-1", "newest work", "a"), age_seconds=1000)
        write_jsonl(self.root / "sessions/2026/11/01/rollout-resumed.jsonl",
                    codex_session("codex-tui", "acct-1", "resumed work", "b"), age_seconds=2000)
        write_jsonl(self.root / "sessions/2026/12/14/rollout-exec.jsonl",
                    codex_session("codex_exec", "acct-1", "scripted", "c", source="exec"), age_seconds=1500)
        write_jsonl(self.root / "sessions/2026/12/14/rollout-other.jsonl",
                    codex_session("Codex Desktop", "acct-2", "other account work", "d"), age_seconds=3000)
        digest = self.read("codex")
        self.assertIn("newest work", digest)
        self.assertIn("resumed work", digest)
        self.assertNotIn("scripted", digest)
        self.assertNotIn("other account work", digest)
        self.assertIn("1 other account", digest)

    def test_claude_project_narrowing_includes_subfolders_only(self):
        for folder, cwd, text in [("-work-alpha", "/work/alpha", "alpha root"),
                                  ("-work-alpha-sub", "/work/alpha/sub", "alpha sub"),
                                  ("-work-alpha-old", "/work/alpha-old", "lookalike")]:
            records = claude_session("cli", text, "x")
            records[0]["cwd"] = cwd
            write_jsonl(self.root / "projects" / folder / "s.jsonl", records)
        digest = self.read("claude-code", "--project", "/work/alpha")
        self.assertIn("alpha root", digest)
        self.assertIn("alpha sub", digest)
        self.assertNotIn("lookalike", digest)

    def test_slash_bearing_secrets_and_prefixed_key_names_are_redacted(self):
        aws = "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"
        b64 = "QUJDREVGR0hJSktMTU5PUFFSU1RVVldY/WVowMTIzNDU2Nzg5YWJjZGVm+Z2hpams="
        for text, secret in [("key " + aws, aws),
                             ("aws_secret_access_key=" + "Zx9" * 8, "Zx9" * 8),
                             ("client_secret: hunter2hunter2", "hunter2hunter2"),
                             ("blob " + b64, b64[33:])]:
            self.assertNotIn(secret, history.redact(text), text)

    def test_random_aws_keys_webhooks_and_azure_keys_are_redacted(self):
        import random
        rng = random.Random(7)
        alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
        leaked = 0
        for _ in range(1000):
            key = "".join(rng.choice(alphabet) for _ in range(40))
            out = history.redact("AWS_SECRET_ACCESS_KEY=" + key) + history.redact("key: " + key)
            leaked += key[8:24] in out
        self.assertEqual(leaked, 0)
        # Built at run time so no webhook-shaped string sits in the source for scanners to flag.
        hook = "https://hooks." + "slack.com/services/" + "/".join(["T0ABCDEFG", "B0HIJKLMN", "abcdefghijklmnopqrstuvwx"])
        self.assertNotIn("abcdefghijklmnopqrstuvwx", history.redact("post to " + hook))
        rooted = 0
        for _ in range(1000):
            key = "".join(rng.choice(alphabet.replace("+", "")) for _ in range(40))
            for form in ("/tmp/" + key, "cat /home/ci/secrets/" + key, "x /var/" + key):
                rooted += key[8:24] in history.redact(form)
        self.assertEqual(rooted, 0)
        azure = "AccountKey=Eby8vdM02xNOcqFlqUwJPLlmEtlCDXJ1OUzFT50uSRZ6IFsuFq2UVErCz4I6tq/K1SZFPTOtr/KBHBeksoGMGw=="
        self.assertNotIn("CDXJ1OUzFT50uSRZ6", history.redact(azure))

    def test_long_runs_are_redacted_even_when_they_read_as_paths(self):
        token = "A" * 40
        path = "/Users/jane/Projects/fractional-projects/longhand-skills-hub/crates/main.rs"
        out = history.redact("edit " + path + " then use " + token)
        self.assertNotIn(token, out)
        self.assertNotIn("fractional-projects/longhand-skills-hub", out)
        self.assertIn("[redacted].rs", out)

    def test_codex_project_narrowing_keeps_only_that_project(self):
        alpha = codex_session("Codex Desktop", "acct-1", "alpha work", "a")
        alpha[0]["payload"]["cwd"] = "/work/alpha"
        beta = codex_session("Codex Desktop", "acct-1", "beta work", "b")
        beta[0]["payload"]["cwd"] = "/work/beta"
        write_jsonl(self.root / "sessions/2026/12/14/rollout-a.jsonl", alpha)
        write_jsonl(self.root / "sessions/2026/12/14/rollout-b.jsonl", beta)
        digest = self.read("codex", "--project", "/work/alpha")
        self.assertIn("alpha work", digest)
        self.assertNotIn("beta work", digest)
        self.assertIn("1 other project", digest)

    def test_a_malformed_line_is_skipped(self):
        path = self.root / "projects/-work-acme/s1.jsonl"
        write_jsonl(path, claude_session("cli", "still read", "x"))
        with open(path, "a", encoding="utf-8") as handle:
            handle.write("[1, 2]\n\"text\"\nnot json\n")
        os.utime(path, (time.time() - 3600, time.time() - 3600))
        self.assertIn("still read", self.read("claude-code"))

    def test_a_missing_history_folder_says_so(self):
        self.assertIn("no history folder at", self.read("codex"))

    def test_env_root_is_honoured(self):
        write_jsonl(self.root / "sessions/2026/12/14/rollout-a.jsonl",
                    codex_session("Codex Desktop", "acct-1", "from env", "x"))
        old = os.environ.get("CODEX_HOME")
        os.environ["CODEX_HOME"] = str(self.root)
        try:
            out = io.StringIO()
            with redirect_stdout(out):
                history.main(["read", "--client", "codex"])
        finally:
            if old is None:
                del os.environ["CODEX_HOME"]
            else:
                os.environ["CODEX_HOME"] = old
        self.assertIn("from env", out.getvalue())

    def test_empty_history_reports_zero(self):
        digest = self.read("claude-code")
        self.assertIn("sessions read: 0", digest)


GOOD = """# Longhand roadmap, 2026-12-15

Evidence: Codex sessions, 2026-12-08 to 2026-12-15, 41 sessions. Not seen: email.

## Where work waits on you
| Work | Where it stalls on you | What an agent could own | Hours a week |
|---|---|---|---|
| Escalation triage | You read every ticket first | First-pass triage | 4 (counted) |

## Pilot
Escalation triage. First step: share last week's tickets. Success test: 30 tickets triaged by 2026-12-22.

## Check back
Ask "Longhand track ROI" on 2026-12-22 to measure the pilot.
"""


class CheckTests(unittest.TestCase):
    def test_template_passes(self):
        self.assertEqual(history.roadmap_failures(GOOD), [])

    def test_each_rule_fails(self):
        cases = {
            "missing line: Evidence:": GOOD.replace("Evidence:", "**Evidence**"),
            "missing heading: ## Pilot": GOOD.replace("## Pilot", "## Next"),
            "3 columns": GOOD.replace("| Work | Where it stalls on you | What an agent could own | Hours a week |", "| a | b | c |"),
            "0 rows": GOOD.replace("| Escalation triage | You read every ticket first | First-pass triage | 4 (counted) |\n", ""),
            "row 1 hours": GOOD.replace("4 (counted)", "Unknown"),
            "no YYYY-MM-DD": GOOD.replace("by 2026-12-22", "by December 22"),
            "no YYYY-MM-DD ": GOOD.replace("by 2026-12-22", "by \uff12\uff10\uff12\uff16-\uff11\uff12-\uff12\uff12"),
            "words of prose": GOOD + "\n" + "word " * 300,
            "heading has no": GOOD.replace("# Longhand roadmap, 2026-12-15", "# Longhand roadmap, Dec 15"),
            "row 1 hours": GOOD.replace("4 (counted)", "not estimated, counted nowhere"),
            "seven days after the roadmap": GOOD.replace("by 2026-12-22", "by 2025-01-01"),
            "not a real date": GOOD.replace("roadmap, 2026-12-15", "roadmap, 2026-02-31"),
        }
        for needle, text in cases.items():
            self.assertTrue(any(needle.strip() in f for f in history.roadmap_failures(text)), needle)


class SaveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cwd = os.getcwd()
        os.chdir(self.tmp.name)

    def tearDown(self):
        os.chdir(self.cwd)
        self.tmp.cleanup()

    def save(self, text, directory="."):
        sys.stdin = io.StringIO(text)
        out = io.StringIO()
        try:
            with redirect_stdout(out):
                code = history.main(["save", "--dir", directory, "--stdin"])
        finally:
            sys.stdin = sys.__stdin__
        return code, out.getvalue().strip()

    def test_writes_dated_file_then_suffixes(self):
        code, first = self.save(GOOD)
        self.assertEqual(code, 0)
        self.assertRegex(first, r"longhand-roadmap-\d{4}-\d{2}-\d{2}\.md$")
        code, second = self.save(GOOD)
        self.assertRegex(second, r"longhand-roadmap-\d{4}-\d{2}-\d{2}-2\.md$")
        self.assertEqual(Path(first).read_text(), GOOD)

    def test_refuses_a_roadmap_out_of_shape(self):
        code, out = self.save("# Longhand roadmap\n")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(list(Path(self.tmp.name).iterdir()), [])

    def test_refuses_other_directory(self):
        code, _ = self.save("x", directory="/etc")
        self.assertEqual(code, 2)
        self.assertEqual(list(Path(self.tmp.name).iterdir()), [])

    def test_redacts_content(self):
        _, path = self.save(GOOD.replace("Not seen: email.", "Not seen: email. token " + SECRETS["anthropic"]))
        self.assertNotIn(SECRETS["anthropic"], Path(path).read_text())


if __name__ == "__main__":
    unittest.main()
