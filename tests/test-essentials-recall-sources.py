import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugins/essentials/scripts/lib"))
import recall_sources as sources  # noqa: E402

ALL = sources.Scope(None)
PROJECT = "/sample"
HERE = sources.Scope(frozenset([PROJECT]))
SID = "11111111-1111-4111-8111-111111111111"
STAMP = "2026-02-01T19:15:00Z"


def lines(*rows):
    return "".join(json.dumps(row) + "\n" for row in rows)


def write(path, *rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(lines(*rows))
    return path


def claude(text, kind="user", **kwargs):
    return dict(type=kind, message={"content": text}, cwd=PROJECT, timestamp=STAMP, **kwargs)


def codex(payload):
    return dict(type="response_item", timestamp=STAMP, payload=payload)


def item(role, text):
    return codex(dict(type="message", role=role, content=[dict(type="text", text=text)]))


class Histories(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        env = patch.dict(
            os.environ,
            {"HOME": str(self.home), "CLAUDE_CONFIG_DIR": "", "CODEX_HOME": "", "XDG_DATA_HOME": ""},
        )
        env.start()
        self.addCleanup(env.stop)
        self.claude = self.home / ".claude/projects/p" / (SID + ".jsonl")
        self.codex = self.home / ".codex/sessions/2026/02/01/rollout-a.jsonl"
        self.header = dict(type="session_meta", payload=dict(id=SID, source="cli", cwd=PROJECT))

    def test_peer_paste_and_human_text_share_a_source_line_in_order(self):
        pasted = '<pasted_content id="42">\nChat from helper: draft\n</pasted_content id="42">'
        write(
            self.claude,
            claude(pasted),
            claude("before " + pasted + " after"),
            claude("<pasted_content>Chat from helper: second</pasted_content>"),
            claude("<pasted_content>my own notes</pasted_content>"),
        )
        _, (doc,) = sources.load("claude", HERE)
        self.assertEqual(
            [(t.role, t.ref, t.text.strip()) for t in doc.turns],
            [
                ("peer", "L1", "Chat from helper: draft"),
                ("user", "L2", "before"),
                ("peer", "L2", "Chat from helper: draft"),
                ("user", "L2", "after"),
                ("peer", "L3", "Chat from helper: second"),
                ("user", "L4", "<pasted_content>my own notes</pasted_content>"),
            ],
        )

    def test_paste_boundaries_survive_alongside_peer_messages_without_paste_ids(self):
        log = '<pasted_content id="123">/ship\nlog</pasted_content id="123">'
        peer = '<pasted_content id="456">Chat from helper: check</pasted_content>'
        marked = "<pasted_content>/ship\nlog</pasted_content>"
        write(self.claude, claude(log), claude("see " + log + peer + log + " above"))
        _, (doc,) = sources.load("claude", HERE)
        self.assertEqual(
            [(t.role, t.text, t.command) for t in doc.turns],
            [
                ("user", marked, None),
                ("user", "see " + marked, None),
                ("peer", "Chat from helper: check", None),
                ("user", marked + " above", None),
            ],
        )

    def test_shell_output_is_not_a_prompt(self):
        write(
            self.claude,
            claude("<bash-input>example</bash-input>"),
            claude("<bash-stdout>out</bash-stdout>"),
            claude("<bash-stderr>err</bash-stderr>"),
        )
        _, (doc,) = sources.load("claude", HERE)
        self.assertEqual([t.text for t in doc.turns], ["<bash-input>example</bash-input>"])
        write(
            self.codex,
            self.header,
            item("user", "<user_shell_command>out</user_shell_command>"),
            item("user", "<recommended_plugins>auto</recommended_plugins>"),
            item("user", "question"),
        )
        _, (doc,) = sources.load("codex", HERE)
        self.assertEqual([t.text for t in doc.turns], ["question"])

    def test_explicit_global_scope_includes_unclassified_session(self):
        write(self.claude, {**claude("question"), "cwd": None})
        for scope in (ALL, sources.Scope(None, frozenset([SID]))):
            _, (doc,) = sources.load("claude", scope)
            self.assertEqual((), doc.projects)
        self.assertEqual([], sources.load("claude", HERE)[1])

    def test_cursor_wrappers_do_not_date_undated_turns(self):
        folder = self.home / ".cursor/projects/demo/agent-transcripts"
        write(self.home / ".cursor/chats/workspace" / SID / "meta.json", dict(cwd=PROJECT))

        def query(stamp):
            text = f"<timestamp>{stamp}</timestamp>\n<user_query>\nquestion\n</user_query>"
            return dict(role="user", message=dict(content=[dict(type="text", text=text)]))

        write(
            folder / SID / (SID + ".jsonl"),
            query("Sunday, February 1, 2026, 11:15 AM (UTC-8)"),
            query("Sun, Feb 1, 2026, 11:15 AM"),
            query("bad"),
            query("2026-02-01T11:15:00-08:00"),
            dict(role="assistant", message=dict(content="answer")),
        )
        _, (doc,) = sources.load("cursor", HERE)
        self.assertEqual([STAMP, None, None, STAMP, None], [t.at for t in doc.turns])
        self.assertEqual(["question"] * 4 + ["answer"], [t.text for t in doc.turns])

    def test_ignore_incomplete_tail_and_keep_last_complete_line(self):
        write(self.claude, claude("question"))
        with self.claude.open("ab") as f:
            f.write(b"{")
        report, (doc,) = sources.load("claude", HERE)
        self.assertEqual(("ok", "one-sided", "L1"), (report.status, doc.completeness, doc.read_to))

    def test_missing_and_unknown_sources(self):
        for source in sources.SOURCES:
            report, docs = sources.load(source, ALL)
            self.assertEqual(("unavailable", []), (report.status, docs))
        with self.assertRaises(ValueError):
            sources.load("unknown", ALL)

    def test_claude_keeps_commands_queued_turns_and_auditable_refs(self):
        write(
            self.claude,
            dict(type="custom-title", customTitle="named"),
            dict(type="ai-title", aiTitle="generated"),
            claude(
                "<command-name>/ship</command-name><command-args>one\ntwo</command-args>", entrypoint="cli"
            ),
            dict(
                type="attachment", attachment=dict(type="queued_command", prompt="continue", timestamp=STAMP)
            ),
            claude("ignore", isCompactSummary=True),
            claude("ignore", isMeta=True),
            claude("ignore", isSidechain=True),
            claude("ignore", origin={"kind": "task-notification"}),
            claude("Chat from helper: draft"),
            claude([{"type": "text", "text": "done"}], "assistant"),
        )
        report, (doc,) = sources.load("claude", HERE)
        self.assertEqual(
            ("ok", "whole", "named", "L10"), (report.status, doc.completeness, doc.title, doc.read_to)
        )
        self.assertEqual(
            doc.turns,
            (
                sources.Turn("user", "/ship one\ntwo", STAMP, "L3", "ship"),
                sources.Turn("user", "continue", STAMP, "L4"),
                sources.Turn("peer", "Chat from helper: draft", STAMP, "L9"),
                sources.Turn("agent", "done", STAMP, "L10"),
            ),
        )

    def test_claude_tool_lookup_stops_at_next_message(self):
        def result(t):
            return claude([{"type": "tool_result", "content": t}])

        write(
            self.claude,
            claude("ask"),
            result("first"),
            result([{"type": "text", "text": "second"}]),
            claude("reply", "assistant"),
            result("third"),
        )
        doc = sources.load("claude", HERE)[1][0]
        self.assertEqual(["L1", "L4"], [t.ref for t in doc.turns])
        self.assertEqual("first\nsecond", sources.tool_output("claude", doc.path, SID, "L1"))
        self.assertEqual("", sources.tool_output("claude", doc.path, SID, "L2"))
        self.assertEqual("", sources.tool_output("claude", doc.path, "other", "L1"))
        self.assertEqual(
            "",
            sources.tool_output(
                "claude",
                str(write(self.home / (SID + ".jsonl"), claude("ask"), result("outside"))),
                SID,
                "L1",
            ),
        )

    def test_skips_worker_unknown_project_symlink_and_other_project(self):
        write(self.claude, claude("worker", entrypoint="sdk-cli"))
        write(self.claude.with_name("other.jsonl"), {**claude("other"), "cwd": "/elsewhere"})
        write(self.claude.with_name("unknown.jsonl"), {**claude("unknown"), "cwd": ""})
        self.claude.with_name("link.jsonl").symlink_to(self.claude)
        report, docs = sources.load("claude", HERE)
        self.assertEqual([], docs)
        self.assertEqual({"headless": 1, "unsafe file": 1, "unknown project": 1}, report.skipped)

    def test_id_filters_and_diverging_copies(self):
        os.environ["CLAUDE_CONFIG_DIR"] = str(self.home / "alternate")
        for folder, sid, body in [
            ("a", "aaaa0001", "one"),
            ("b", "aaaa0001", "two"),
            ("a", "aaaa0002", "three"),
            ("a", "bbbb0001", "four"),
        ]:
            write(self.home / "alternate/projects" / folder / (sid + ".jsonl"), claude(body))
        report, docs = sources.load("claude", sources.Scope(None, frozenset(["aaaa"])))
        self.assertEqual(["aaaa0001", "aaaa0002"], [s.id for s in docs])
        self.assertEqual(("aaaa0001",), report.conflicts)
        self.assertEqual("partial", report.status)
        self.assertEqual(
            2, sources.load("claude", sources.Scope(None, exclude_ids=frozenset(["aaaa0001"])))[0].sessions
        )

    def test_malformed_and_changed_format_are_reported(self):
        write(self.claude, {"unexpected": 1})
        self.assertNotEqual("ok", sources.load("claude", ALL)[0].status)
        write(self.claude, claude("/ping"))
        with self.claude.open("ab") as f:
            f.write(b"{\n")
        report, (doc,) = sources.load("claude", ALL)
        self.assertEqual(("partial", "partial"), (report.status, doc.completeness))

    def test_codex_injected_context_workers_and_tool_reply(self):
        write(
            self.codex,
            self.header,
            item("user", "# AGENTS.md instructions\nstuff"),
            item("developer", "context"),
            item("user", "/plan task"),
            codex({"type": "function_call_output", "output": "tool result"}),
            item("assistant", "reply"),
        )
        for i, source in enumerate(["exec", {"subagent": "task"}]):
            write(
                self.codex.with_name(f"rollout-{i}.jsonl"),
                dict(type="session_meta", payload=dict(id=str(i), source=source, cwd=PROJECT)),
                item("user", "worker"),
            )
        report, (doc,) = sources.load("codex", HERE)
        self.assertEqual(2, report.skipped["headless"])
        self.assertEqual(["/plan task", "reply"], [t.text for t in doc.turns])
        self.assertEqual("tool result", sources.tool_output("codex", doc.path, SID, "L4"))
        self.assertEqual("", sources.tool_output("codex", doc.path, "other", "L4"))

    def test_archived_compressed_rollout_and_duplicate(self):
        data = lines(self.header, item("user", "Chat from helper: a"), item("assistant", "reply")).encode()
        file = self.home / ".codex/archived_sessions/rollout-old.jsonl.zst"
        file.parent.mkdir(parents=True)
        if sources.zstd:
            file.write_bytes(sources.zstd.compress(data))
        elif shutil.which("zstd"):
            file.write_bytes(subprocess.check_output(["zstd", "-cq"], input=data))
        else:
            self.skipTest("no zstd encoder")
        report, (doc,) = sources.load("codex", ALL)
        self.assertEqual(("ok", "peer"), (report.status, doc.turns[0].role))
        self.codex.parent.mkdir(parents=True)
        self.codex.write_bytes(data)
        report, docs = sources.load("codex", ALL)
        self.assertEqual((1, 1, ()), (len(docs), report.skipped["duplicate"], report.conflicts))

    def test_missing_decoder_still_loads_plain_rollouts(self):
        write(self.codex, self.header, item("user", "ok"))
        self.codex.with_suffix(".jsonl.zst").write_bytes(b"")
        with patch.object(sources, "zstd", None), patch("shutil.which", return_value=None):
            report, docs = sources.load("codex", ALL)
        self.assertEqual(("partial", 1, 1), (report.status, len(docs), report.skipped["no decoder"]))

    def test_cursor_requires_matching_metadata_without_fabricating_dates(self):
        folder = self.home / ".cursor/projects/demo/agent-transcripts"
        row = dict(role="user", message=dict(content=[dict(type="text", text="first")]))
        write(folder / SID / (SID + ".jsonl"), row, dict(type="status", status="done"))
        write(folder / "extra/extra.jsonl", row)
        write(self.home / ".cursor/chats/workspace" / SID / "meta.json", dict(cwd=PROJECT, createdAtMs=1000))
        report, (doc,) = sources.load("cursor", HERE)
        self.assertEqual(1, report.skipped["no metadata"])
        self.assertEqual("one-sided", doc.completeness)
        self.assertIsNone(doc.turns[0].at)

    def test_opencode_live_wal_parent_only_ordered_parts_and_tools(self):
        os.environ["XDG_DATA_HOME"] = str(self.home)
        path = self.home / "opencode/opencode.db"
        path.parent.mkdir()
        with closing(sqlite3.connect(path)) as c:
            c.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE session(id,directory,title,parent_id);
                CREATE TABLE message(id,session_id,time_created,data);
                CREATE TABLE part(id,session_id,message_id,time_created,data);
                INSERT INTO session VALUES('s','/sample','title',NULL),('worker','/sample','child','s');
                INSERT INTO message VALUES('m','s',1000,'{"role":"user"}'),('n','s',2000,'{"role":"assistant"}');
            """)
            for i, (mid, part) in enumerate(
                [
                    ("m", dict(type="text", text="skip", synthetic=True)),
                    ("m", dict(type="text", text="<system-reminder>auto</system-reminder>")),
                    (
                        "m",
                        dict(
                            type="text",
                            text="<skill-instruction>auto</skill-instruction>one<command-instruction>omit</command-instruction>",
                        ),
                    ),
                    ("m", dict(type="text", text="<ultrawork-mode>omit</ultrawork-mode>")),
                    ("m", dict(type="text", text="two")),
                    ("n", dict(type="tool", state=dict(output="result"))),
                    ("n", dict(type="text", text="answer")),
                ]
            ):
                c.execute("insert into part values(?,?,?,?,?)", (str(i), "s", mid, i, json.dumps(part)))
            c.commit()
            report, (doc,) = sources.load("opencode", HERE)
            self.assertEqual(("ok", 1), (report.status, report.skipped["headless"]))
            self.assertEqual(sources.Turn("user", "one\ntwo", "1970-01-01T00:00:01Z", "msg:m"), doc.turns[0])
            self.assertEqual("result", sources.tool_output("opencode", doc.path, "s", "msg:m"))

    def test_antigravity_excerpts_are_always_partial(self):
        path = self.home / ".gemini/antigravity-cli/conversation_summaries.db"
        path.parent.mkdir(parents=True)
        with closing(sqlite3.connect(path)) as c:
            c.executescript("""
                CREATE TABLE conversation_summaries(conversation_id,title,workspace_uris,parent_conversation_id);
                CREATE TABLE conversations_fts(conversation_id,chunk_index,user_body,agent_body);
                INSERT INTO conversation_summaries VALUES('id','name','["file:///sample"]','');
                INSERT INTO conversations_fts VALUES('id',1,'question','answer');
            """)
        report, (doc,) = sources.load("antigravity", HERE)
        self.assertEqual(("partial", "partial", None), (report.status, doc.completeness, doc.turns[0].at))
        self.assertEqual(["question", "answer"], [t.text for t in doc.turns])
        self.assertEqual("", sources.tool_output("antigravity", doc.path, "id", "chunk:1:user"))

    def test_locked_database_is_unavailable(self):
        path = self.home / ".local/share/opencode/opencode.db"
        path.parent.mkdir(parents=True)
        with closing(sqlite3.connect(path)) as db:
            db.execute("create table session(id,directory,title,parent_id)")
            db.execute("begin exclusive")
            self.assertEqual("unavailable", sources.load("opencode", ALL)[0].status)

    def test_large_claude_file_checks_real_project_not_nested_cwd(self):
        body = {**claude("a" * 1_000_001), "cwd": "/other"}
        write(self.claude, body, {"tool": {"cwd": PROJECT}})
        self.assertEqual([], sources.load("claude", HERE)[1])
        write(self.claude, body, {"tool": {"cwd": "/other"}, **claude("last")})
        self.assertEqual("last", sources.load("claude", HERE)[1][0].turns[-1].text)

    def test_codex_uses_override_and_latest_stored_title(self):
        os.environ["CODEX_HOME"] = str(self.home / "alternate")
        base = self.home / "alternate"
        write(base / "session_index.jsonl", dict(id=SID, thread_name="old"), dict(id=SID, thread_name="new"))
        write(base / "sessions/rollout-sample.jsonl", self.header, item("user", "ask"))
        report, (doc,) = sources.load("codex", HERE)
        self.assertEqual(("new", SID, 1), (doc.title, doc.id, report.sessions))

    def test_invalid_compressed_file_is_a_gap(self):
        write(self.codex.with_suffix(".jsonl.zst"), self.header)
        self.assertEqual("partial", sources.load("codex", ALL)[0].status)

    def test_bad_timestamp_and_slash_arguments(self):
        write(
            self.claude,
            {**claude("first"), "timestamp": "not-a-date"},
            dict(
                type="attachment",
                attachment=dict(
                    type="queued_command", prompt="/run arg", timestamp="2026-02-01T11:15:00-08:00"
                ),
            ),
        )
        _, (doc,) = sources.load("claude", HERE)
        self.assertIsNone(doc.turns[0].at)
        self.assertEqual(sources.Turn("user", "/run arg", STAMP, "L2", "run"), doc.turns[1])

    def test_sync_checks_mode_bytes_and_absence(self):
        script = self.home / "scripts/sync-essentials-shared.py"
        script.parent.mkdir()
        shutil.copyfile(ROOT / "scripts" / script.name, script)
        for name in ("sl-redact.sh", "lib/sl_retro.py"):
            source = self.home / "plugins/session-learnings/scripts" / name
            source.parent.mkdir(parents=True, exist_ok=True)
            source.write_text("sample")

        def run(*args):
            return subprocess.run([sys.executable, str(script), *args], capture_output=True).returncode

        self.assertEqual(1, run("--check"))
        self.assertEqual(0, run())
        self.assertEqual(0, run("--check"))
        copy = self.home / "plugins/essentials/scripts/sl-redact.sh"
        copy.chmod(0o755)
        self.assertEqual(1, run("--check"))
        self.assertEqual(0, run())
        copy.write_text("other")
        self.assertEqual(1, run("--check"))

    def test_claude_metadata_only_is_not_a_format_failure(self):
        write(self.claude, dict(type="session-owner", cwd=PROJECT))
        report, docs = sources.load("claude", ALL)
        self.assertEqual(("ok", {"no text": 1}, []), (report.status, report.skipped, docs))

    def test_bad_database_never_raises(self):
        path = self.home / ".local/share/opencode/opencode.db"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"bad database")
        self.assertEqual("unavailable", sources.load("opencode", ALL)[0].status)


if __name__ == "__main__":
    unittest.main()
