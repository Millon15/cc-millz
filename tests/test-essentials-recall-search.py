#!/usr/bin/env python3
"""recall-search.py against made-up transcripts in a throwaway Claude config directory."""

import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "plugins/essentials/scripts/recall-search.py"
FINDER = "00000000-0000-4000-8000-000000000000"


def session_id(number):
    return f"{number:08d}-0000-4000-8000-000000000000"


def user(text, cwd, **extra):
    return {"type": "user", "entrypoint": "cli", "cwd": str(cwd), "timestamp": "2026-01-02T03:04:05Z",
            "message": {"role": "user", "content": text}, **extra}


def skill_call(name):
    return {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Skill", "input": {"skill": name}}]}}


def command(name, args):
    return f"<command-message>{name}</command-message>\n<command-name>/{name}</command-name>\n<command-args>{args}</command-args>"


class RecallSearchTest(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root = Path(root.name).resolve()
        self.config = self.root / "config"
        self.work = self.directory("work")

    def directory(self, name):
        path = self.root / name
        path.mkdir(parents=True)
        return path

    def write(self, number, *entries, folder_of=None):
        folder = self.config / "projects" / re.sub(r"[^a-zA-Z0-9]", "-", str(folder_of or self.work))
        folder.mkdir(parents=True, exist_ok=True)
        lines = [e if isinstance(e, str) else json.dumps(e, ensure_ascii=False, separators=(",", ":")) for e in entries]
        (folder / f"{session_id(number)}.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
        return session_id(number)

    def run_search(self, *args, cwd=None):
        env = {**os.environ, "CLAUDE_CONFIG_DIR": str(self.config), "CLAUDE_CODE_SESSION_ID": FINDER}
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, env=env, cwd=cwd)

    def search(self, *args):
        result = self.run_search(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def ids(self, *args):
        return [c["id"] for c in self.search(*args)["candidates"]]

    def test_ranks_the_session_whose_messages_match_first(self):
        self.write(1, user("please rename the billing table", self.work))
        wanted = self.write(2, user("the export check is flaky, fix the flaky export", self.work))
        self.write(3, user("export the invoices", self.work))
        self.assertEqual(self.ids("--", "flaky", "export")[0], wanted)

    def test_a_stored_title_is_searched_and_a_custom_title_wins(self):
        wanted = self.write(1, user("do it", self.work), {"type": "custom-title", "customTitle": "Walrus migration"},
                            {"type": "ai-title", "aiTitle": "Database work"})
        found = self.search("--", "walrus")["candidates"]
        self.assertEqual([(c["id"], c["title"]) for c in found], [(wanted, "Walrus migration")])

    def test_searches_languages_other_than_english(self):
        wanted = self.write(1, user("почини экспорт отчёта", self.work))
        self.assertEqual(self.ids("--", "экспорт"), [wanted])

    def test_searches_the_arguments_of_a_slash_command(self):
        wanted = self.write(1, user(command("plan:make", "walrus caching"), self.work))
        self.assertEqual(self.ids("--", "walrus"), [wanted])

    def test_text_the_user_did_not_type_is_not_searched(self):
        generated = {
            "worker": user("walrus", self.work, entrypoint="sdk-cli"),
            "meta": user("walrus", self.work, isMeta=True),
            "sidechain": user("walrus", self.work, isSidechain=True),
            "compaction summary": user("walrus", self.work, isCompactSummary=True),
            "notification": user("<task-notification>walrus</task-notification>", self.work),
            "tool result": user([{"type": "tool_result", "content": "walrus"}], self.work),
        }
        for number, (name, entry) in enumerate(generated.items(), 1):
            with self.subTest(name):
                self.write(number, entry)
                self.assertEqual(self.ids("--", "walrus"), [])

    def test_the_finder_and_earlier_searches_are_not_results(self):
        self.write(0, user("the walrus session", self.work))
        self.write(1, user(command("recall", "walrus"), self.work))
        self.write(2, user(command("essentials:recall", "walrus"), self.work), skill_call("essentials:recall"))
        self.write(3, user("find and resume the walrus session", self.work), skill_call("essentials:recall"))
        self.assertEqual(self.ids("--", "walrus"), [])

    def test_a_session_that_also_searched_keeps_its_other_messages(self):
        kept = self.write(1, user("tune the walrus cache", self.work), user("resume the penguin one", self.work),
                          skill_call("essentials:recall"))
        self.assertEqual(self.ids("--", "walrus"), [kept])
        self.assertEqual(self.ids("--", "penguin"), [])

    def test_the_directory_is_the_one_the_project_folder_is_named_after(self):
        moved = self.directory("moved")
        self.write(1, user("walrus", self.work), user("continue", moved), user("continue", moved))
        self.assertEqual(self.search("--", "walrus")["candidates"][0]["cwd"], str(self.work))

    def test_the_resume_line_survives_spaces_and_quotes(self):
        odd = self.directory("it's a $(touch pwned) dir")
        sid = self.write(1, user("walrus", odd), folder_of=odd)
        found = self.search("--", "walrus")["candidates"][0]
        self.assertEqual(shlex.split(found["resume"]), ["cd", str(odd), "&&", "claude", "--resume", sid])

    def test_no_resume_line_without_exactly_one_existing_directory(self):
        one, two = self.directory("a-b"), self.directory("a/b")
        cases = {
            "missing": [user("walrus", self.root / "gone")],
            "ambiguous": [user("walrus", one), user("walrus", two)],
            "foreign": [user("walrus", self.work)],
            "backslash": [user("walrus", self.directory("back\\slash"))],
        }
        folders = {"missing": self.root / "gone", "ambiguous": one, "foreign": self.root / "elsewhere",
                   "backslash": self.root / "back\\slash"}
        for number, (name, entries) in enumerate(cases.items(), 1):
            with self.subTest(name):
                sid = self.write(number, *entries, folder_of=folders[name])
                found = {c["id"]: c for c in self.search("--", "walrus")["candidates"]}[sid]
                self.assertEqual((found["cwd"], found["resume"]), (None, None))

    def test_a_directory_named_only_inside_tool_data_is_ignored(self):
        other = self.root / "a.b"
        self.write(1, user("walrus", self.directory("a_b")),
                   {"type": "assistant", "toolUseResult": {"cwd": str(other)}}, folder_of=other)
        self.assertEqual(self.search("--", "walrus")["candidates"][0]["cwd"], str(self.root / "a_b"))

    def test_project_limits_the_search_to_one_directory(self):
        other = self.directory("other")
        self.write(1, user("walrus", self.work))
        wanted = self.write(2, user("walrus", other), folder_of=other)
        self.assertEqual(self.ids("--project", str(other), "--", "walrus"), [wanted])

    def test_project_excludes_a_directory_that_shares_its_folder_name(self):
        asked, neighbour = self.directory("a-b"), self.directory("a/b")
        wanted = self.write(1, user("walrus", asked), folder_of=asked)
        self.write(2, user("outside walrus", neighbour), folder_of=neighbour)
        self.assertEqual(self.ids("--project", str(asked), "--", "walrus"), [wanted])

    def test_only_regular_files_named_by_a_session_id_are_read(self):
        wanted = self.write(1, user("walrus", self.work))
        transcript = next(self.config.glob("projects/*/*.jsonl"))
        (transcript.parent / "backup transcript.jsonl").write_bytes(transcript.read_bytes())
        (transcript.parent / f"{session_id(2)}.jsonl").symlink_to(transcript)
        self.assertEqual(self.ids("--", "walrus"), [wanted])

    def test_python_files_in_the_current_directory_never_run(self):
        self.write(1, user("walrus", self.work))
        for module in ("multiprocessing", "concurrent", "json"):
            package = self.directory(f"work/{module}")
            (package / "__init__.py").write_text(f"open({str(self.root / 'ran')!r}, 'w').close()\n")
        result = self.run_search("--", "walrus", cwd=self.work)
        self.assertFalse((self.root / "ran").exists())
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_a_relative_config_directory_still_works(self):
        wanted = self.write(1, user("walrus", self.work))
        self.config = Path("config")
        result = self.run_search("--project", "work", "--", "walrus", cwd=self.root)
        self.assertEqual([c["id"] for c in json.loads(result.stdout)["candidates"]], [wanted])

    def test_excerpts_are_short_and_the_list_is_bounded(self):
        for number in range(1, 31):
            self.write(number, user("walrus " + "x" * 900, self.work), *[user(f"walrus note {i}", self.work) for i in range(9)])
        found = self.search("--", "walrus")
        self.assertEqual((found["scanned"], len(found["candidates"])), (30, 25))
        self.assertEqual(len(self.ids("--limit", "3", "--", "walrus")), 3)
        for excerpts in (c["excerpts"] for c in found["candidates"]):
            self.assertLessEqual(len(excerpts), 6)
            self.assertLessEqual(max(map(len, excerpts)), 260)

    def test_damaged_lines_are_skipped(self):
        wanted = self.write(1, '{"type":"user", broken', '["type":"user"]', '"\\"type\\":\\"user\\""', user("walrus", self.work))
        self.assertEqual(self.ids("--", "walrus"), [wanted])

    def test_nothing_found_is_a_normal_answer(self):
        self.assertEqual(self.search("--", "walrus"), {"scanned": 0, "candidates": []})
        self.write(1, user("walrus", self.work, entrypoint="sdk-cli"))
        self.assertEqual(self.search("--", "walrus"), {"scanned": 0, "candidates": []})

    def test_an_unknown_transcript_format_fails_instead_of_guessing(self):
        self.write(1, {"kind": "prompt", "text": "walrus"})
        result = self.run_search("--", "walrus")
        self.assertEqual((result.returncode, result.stdout), (3, ""))
        self.assertIn("format", result.stderr)

    def test_usage_errors(self):
        for args in ([], ["--", "ab"], ["--limit", "0", "--", "walrus"], ["--limit", "26", "--", "walrus"]):
            with self.subTest(args):
                self.assertEqual(self.run_search(*args).returncode, 2)


if __name__ == "__main__":
    unittest.main()
