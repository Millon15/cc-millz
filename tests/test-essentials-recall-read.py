import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "plugins/essentials/scripts"
SCRIPT = SCRIPTS / "recall-read.py"
spec = importlib.util.spec_from_file_location("recall_read", SCRIPT)
recall = importlib.util.module_from_spec(spec)
sys.modules["recall_read"] = recall
spec.loader.exec_module(recall)
text, gate = recall.text, recall.gate

FINDER = "99999999-0000-4000-8000-000000000000"
WORKFLOW = "wf_test0001-abc"


def session_id(number):
    return f"{number:08d}-1111-4111-8111-111111111111"


class Home(unittest.TestCase):
    """A temporary home and project, with readers played by the test."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.project = self.root / "work"
        self.project.mkdir()
        subprocess.run(["git", "init", "-q", str(self.project)], check=True)
        (self.project / ".gitignore").write_text("tmp/\n")
        self.env = {**os.environ, "HOME": str(self.root), "CLAUDE_CODE_SESSION_ID": FINDER, "TZ": "UTC"}
        for name in ("CLAUDE_CONFIG_DIR", "CODEX_HOME", "XDG_DATA_HOME"):
            self.env.pop(name, None)
        self.agents = 0

    def session(self, number, *turns, day="2026-03-01", project=None):
        path = self.root / ".claude/projects/p" / f"{session_id(number)}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        rows = [
            {"type": kind, "entrypoint": "cli", "cwd": str(project or self.project), "timestamp": f"{day}T10:{n:02}:00Z", "message": {"content": body}}
            for n, (kind, body) in enumerate(turns)
        ]
        path.write_text("".join(json.dumps(r) + "\n" for r in rows))
        return path

    def call(self, *arguments, code=0):
        run = subprocess.run([sys.executable, "-B", str(SCRIPT), *arguments], cwd=self.project, env=self.env, capture_output=True, text=True)
        self.assertEqual(code, run.returncode, run.stderr)
        if code:
            return run.stderr
        head, _, answer = run.stdout.partition("\n")
        return {**json.loads(head), "answer": answer}

    def start(self, *arguments, question="what was decided about the cache?"):
        return self.call("start", "--source", "claude", *arguments, "--", question)

    def tasks(self, step):
        return self.assigned(step, self.workflow(step)["first"])

    def workflow(self, step):
        script = Path(step["scriptPath"]).read_text()
        return json.loads(re.search(r"^const RUN = (.*)$", script, re.M)[1])

    def assigned(self, step, given):
        return [{"prompt": (Path(step["run"]) / "batches" / name / "task.md").read_text(), "name": name} for name in given["tasks"]]

    def inside(self, step, number, code=0):
        return self.call("step", "--run", step["run"], "--number", number, code=code)

    def play(self, task, result, reads=None, prompt=None, workflow=WORKFLOW, plain=False, limit=False, over=None):
        """Writes what Claude Code would leave for one reader. A workflow that ended also has its own record."""
        self.agents += 1
        base = self.root / ".claude/projects/p" / FINDER / "subagents"
        folder = base if plain else base / "workflows" / workflow
        folder.mkdir(parents=True, exist_ok=True)
        agent = f"a{self.agents:04}"
        rows = [{"type": "user", "message": {"content": "[Workflow harness]\n  " + (prompt or task["prompt"]).replace("\n", "\n  ")}}]
        for number, path in enumerate(self.files(task) if reads is None else reads):
            numbered = "".join(f"{n}\t{line}\n" for n, line in enumerate(Path(path).read_text().split("\n")[:-1], 1))
            rows.append({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": f"t{number}", "name": "Read", "input": {"file_path": path}}]}})
            rows.append({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": f"t{number}", "content": numbered}]}})
        if limit:
            rows.append({"type": "assistant", "isApiErrorMessage": True, "message": {"content": [{"type": "text", "text": "You've hit your 5-hour limit"}]}})
        if plain and result is not None:
            rows.append({"type": "assistant", "message": {"stop_reason": "end_turn", "content": [{"type": "text", "text": json.dumps(result)}]}})
        transcript = folder / f"agent-{agent}.jsonl"
        transcript.write_text("".join(json.dumps(r) + "\n" for r in rows))
        if not plain and result is not None:
            with (folder / "journal.jsonl").open("a") as journal:
                journal.write(json.dumps({"type": "result", "agentId": agent, "result": result}) + "\n")
        if not plain and (result is not None if over is None else over):
            record = base.parent / "workflows" / f"{workflow}.json"
            record.parent.mkdir(exist_ok=True)
            record.write_text(json.dumps({"runId": workflow, "status": "completed"}))

    def files(self, task):
        return re.findall(r"^(/\S+part-\d+\.txt) \(", task["prompt"], re.M)

    def keys(self, task):
        body = "".join(Path(f).read_text() for f in self.files(task))
        return list(dict.fromkeys(re.findall(r"^===== (s\d+) \|", body, re.M)))

    def state(self, step):
        return json.loads((Path(step["run"]) / "run.json").read_text())

    def next(self, step, *arguments, code=0):
        return self.call("next", "--run", step["run"], *(arguments or ("--workflow", WORKFLOW)), code=code)


    # ---- what each kind of reader would return

    def pieces(self, task):
        """Piece by piece, the places that this reader was shown."""
        found, name = {}, ""
        for line in "".join(Path(f).read_text() for f in self.files(task)).split("\n"):
            head = re.match(r"##### piece (p\d+) #####$", line)
            name = head[1] if head else name
            found.setdefault(name, []) if head else None
            place = re.match(r"\[(s\d+) (L\d+)\] ", line)
            if place and name:
                found[name].append((place[1], place[2]))
        return found

    def notes(self, task, *items, lookups=(), more=()):
        """A reader's result: each item goes to the first piece that shows its place, or to the first piece."""
        shown = self.pieces(task)
        filed = {name: [] for name in shown}
        for item in items:
            home = next((n for n, places in shown.items() if (item["s"], item["ref"]) in places), next(iter(shown)))
            filed[home].append(item)
        rows = [{"piece": n, "state": "more" if n in more else "findings" if f else "nothing", "reason": "" if f else "off topic", "findings": f} for n, f in filed.items()]
        return {"pieces": rows, "lookups": list(lookups)}

    def one_each(self, task):
        return self.notes(task, *(fact(places[0][0], places[0][1]) for places in self.pieces(task).values() if places))

    def ids(self, task, letter="F"):
        body = "".join(Path(f).read_text() for f in self.files(task))
        lines = re.findall(rf"^({letter}\d+) \|", body, re.M) or re.findall(rf'^{{"id":"({letter}\d+)"', body, re.M)
        return list(dict.fromkeys(lines))

    def alone(self, task):
        return {"groups": [], "alone": self.ids(task) or self.ids(task, "G")}

    def said(self, task):
        return {"answer": f"All of it [{self.ids(task)[0]}]", "conclusions": []}

    def approved(self, task, refused=()):
        body = "".join(Path(f).read_text() for f in self.files(task))
        numbers = re.findall(r"^===== statement (\S+) =====$", body, re.M)
        wrong = {n for n in numbers for words in refused if words in body.split(f"===== statement {n} =====\n")[1].split("\n")[0]}
        return {"verdicts": [{"n": n, "supported": n not in wrong, "why": "the messages do not say so" if n in wrong else ""} for n in numbers]}

    def repaired(self, change=lambda line: line):
        def lines(task):
            said = re.findall(r"^===== statement (\S+) =====\n(.*)$", "".join(Path(f).read_text() for f in self.files(task)), re.M)
            return {"lines": [{"n": n, "line": change(line)} for n, line in said]}

        return lines

    def result(self, stage, task):
        usual = {
            "find": lambda t: verdicts(*((k, "relevant", 5) for k in self.keys(t))),
            "read": self.one_each,
            "group": self.alone,
            "join": self.alone,
            "pick": lambda t: {"groups": self.ids(t, "G")},
            "answer": self.said,
            "check": self.approved,
            "repair": self.repaired(),
        }
        return usual[stage](task)

    def go(self, step, until="", **play):
        """Plays every step until a stage begins or the run is over. `play` replaces the usual result of a stage."""
        self.stages = []
        while step["stage"] not in ("done", until):
            self.stages.append(step["stage"])
            for task in self.tasks(step):
                self.play(task, play[step["stage"]](task) if step["stage"] in play else self.result(step["stage"], task))
            step = self.next(step)
            if step.get("do") == "stop":
                break
        return step

    def book(self, step):
        return json.loads((Path(step["run"]) / "findings.json").read_text())

    def batch_list(self, step, stage):
        return [b for b in self.state(step)["batches"] if b["stage"] == stage]


def fact(s, ref, what="it happened", quote="", speaker="", kind="decision", who="the user"):
    return {"kind": kind, "what": what, "who": who, "s": s, "ref": ref, "quote": quote, "speaker": speaker}


def verdicts(*judged):
    return {"verdicts": [{"s": s, "verdict": v, "score": n, "why": "test"} for s, v, n in judged]}


LONG = ("the cache discussion goes on with more detail " * 20 + "\n") * 100


class SmallQuestion(Home):
    def test_one_session_goes_all_the_way_to_a_checked_answer_and_a_findings_file(self):
        self.session(1, ("user", "drop the cache"), ("assistant", "dropped"), ("user", "no, keep it for a day"))
        records = lambda t: self.notes(t, fact("s001", "L1", "drop the cache"), fact("s001", "L3", "keep it for a day", "no, keep it for a day", "user", "correction"))
        joined = lambda t: {"groups": [{"title": "cache", "cost": "", "reversed": True, "ids": ["F1", "F2"], "typical": "F1", "contradiction": "F2"}], "alone": []}
        said = lambda t: {"answer": 'Keep it for a day, not dropped: "no, keep it for a day" [F1 F2]', "conclusions": ["The cache stays for a day [F2]"]}
        step = self.start()
        self.assertEqual(("read", "workflow"), (step["stage"], step["do"]))
        done = self.go(step, read=records, group=joined, answer=said)
        self.assertEqual(["read", "group", "answer", "check"], self.stages)
        self.assertIn('"no, keep it for a day" [F1 F2]', done["answer"])
        self.assertIn("Read in full: 1 session of 1 in scope", done["answer"])
        self.assertIn("Tool output and subagent logs were left out", done["answer"])
        self.assertIn(f"2 findings in 1 group, 0 of them not in this answer: {done['run']}/findings.md", done["answer"])
        file = (Path(done["run"]) / "findings.md").read_text()
        self.assertIn("may be incomplete", file.split("\n")[0])
        self.assertLess(file.index("The cache stays for a day [F2]"), file.index("F1 (decision)"))
        self.assertIn("2026-03-01", file)

    def test_the_run_folder_is_private_ignored_and_unique(self):
        self.session(1, ("user", "cache"))
        first, second = self.start(), self.start()
        self.assertNotEqual(first["run"], second["run"])
        self.assertTrue(first["run"].startswith(str(self.project / "tmp/recall/")))
        self.assertEqual(0o700, os.stat(first["run"]).st_mode & 0o777)
        self.assertEqual(0o600, os.stat(first["scriptPath"]).st_mode & 0o777)

    def test_a_project_that_does_not_ignore_tmp_gets_a_temporary_folder(self):
        self.session(1, ("user", "cache"))
        (self.project / ".gitignore").write_text("")
        folder = Path(self.start()["run"])
        self.addCleanup(lambda: subprocess.run(["mv", str(folder), str(self.root / "used-run")]))
        self.assertNotIn(str(self.project), str(folder))
        self.assertTrue(folder.name.startswith("recall."))

    def test_a_symlinked_tmp_is_refused(self):
        self.session(1, ("user", "cache"))
        (self.root / "elsewhere").mkdir()
        (self.project / "tmp").symlink_to(self.root / "elsewhere")
        folder = Path(self.start()["run"])
        self.addCleanup(lambda: subprocess.run(["mv", str(folder), str(self.root / "used-run")]))
        self.assertEqual([], list((self.root / "elsewhere").iterdir()))

    def test_no_session_in_scope(self):
        self.session(1, ("user", "cache"), project="/elsewhere")
        step = self.start()
        self.assertEqual("done", step["stage"])
        self.assertIn("No past session is in this scope. Searched: claude", step["answer"])

    def test_a_missing_history_is_not_searched_rather_than_empty(self):
        step = self.call("start", "--source", "opencode", "--", "cache")
        self.assertIn("opencode: not searched", step["answer"])


class InsideTheWorkflow(Home):
    """One workflow asks the script for the next step until it hands back."""

    def setUp(self):
        super().setUp()
        self.session(1, ("user", "first " + LONG))
        self.session(2, ("user", "second " + LONG), day="2026-03-02")
        self.step = self.start("--all")
        self.one, self.two = self.tasks(self.step)

    def read(self, task, over=False):
        self.play(task, self.one_each(task), over=over)

    def test_the_steps_lead_to_the_answer_without_the_main_conversation(self):
        given, number, stages = self.workflow(self.step)["first"], 0, []
        while given["do"] == "read":
            number += 1
            stages.append(given["stage"])
            for task in self.assigned(self.step, given):
                self.play(task, self.result(given["stage"], task), over=False)
            given = self.inside(self.step, f"1.{number}")
        self.assertEqual(["read", "group", "answer", "check"], stages)
        self.assertIn("All of it [F1]", self.next(self.step)["answer"])

    def test_a_step_called_twice_gives_the_same_work(self):
        self.read(self.one)
        self.read(self.two)
        first = self.inside(self.step, "1.1")
        self.assertEqual(first, self.inside(self.step, "1.1"))
        self.assertEqual(1, len(self.batch_list(self.step, "group")))

    def test_pieces_without_a_record_are_read_again_inside_the_workflow(self):
        self.play(self.one, {"pieces": [], "lookups": []}, over=False)
        self.read(self.two)
        given = self.inside(self.step, "1.1")
        self.assertEqual(("read", ["r01.1", "r02.1"]), (given["stage"], given["tasks"]))

    def test_a_reader_without_a_proven_end_hands_back_and_only_the_main_conversation_reads_again(self):
        self.play(self.one, None, over=False)
        self.read(self.two)
        self.assertEqual("hand back", self.inside(self.step, "1.1")["do"])
        self.assertEqual("wait", self.next(self.step)["do"])
        self.play(self.two, None, over=True, prompt="nothing")
        again = self.next(self.step)
        self.assertEqual({"b01.2"}, set(self.workflow(again)["first"]["tasks"]))

    def test_a_usage_limit_hands_back(self):
        self.play(self.one, None, limit=True, over=False)
        self.read(self.two)
        self.assertEqual("hand back", self.inside(self.step, "1.1")["do"])
        self.assertEqual("stop", self.next(self.step)["do"])

    def test_an_older_workflow_gets_no_new_work(self):
        self.play(self.one, None, over=True)
        self.read(self.two, over=True)
        again = self.next(self.step)
        self.assertEqual(2, self.workflow(again)["swarm"])
        before = self.state(again)
        self.assertEqual("hand back", self.inside(again, "1.1")["do"])
        self.assertEqual("hand back", self.inside(again, "2.2")["do"])
        self.assertEqual(before, self.state(again))

    def test_the_step_line_holds_no_text_of_a_session_or_the_question(self):
        self.read(self.one)
        self.read(self.two)
        given = self.inside(self.step, "1.1")
        self.assertEqual({"do", "stage", "tasks", "answer"}, set(given))
        self.assertLess(len(json.dumps(given)), 200)

    def test_a_step_number_has_one_form(self):
        self.inside(self.step, "../1", code=2)


class ReaderAndBatch(Home):
    """Acceptance 1: which reader got which batch, whether it got everything, and whether it finished."""

    def setUp(self):
        super().setUp()
        self.session(1, ("user", "first " + LONG))
        self.session(2, ("user", "second " + LONG), day="2026-03-02")
        self.step = self.start("--all")
        self.one, self.two = self.tasks(self.step)
        self.good = [self.one_each(t) for t in (self.one, self.two)]

    def statuses(self, step):
        return {b["id"]: b["status"] for b in self.state(step)["batches"]}

    def test_both_readers_deliver(self):
        self.play(self.one, self.good[0])
        self.play(self.two, self.good[1])
        self.assertEqual("group", self.next(self.step)["stage"])

    def refused(self, reason):
        step = self.next(self.step)
        self.assertEqual("read", step["stage"])
        (again,) = self.tasks(step)
        self.assertIn(reason, again["prompt"])
        self.assertNotEqual(self.files(self.one), self.files(again))
        return step, again

    def test_swapped_readers(self):
        self.play(self.one, self.good[1], reads=self.files(self.two))
        self.play(self.two, self.good[0], reads=self.files(self.one))
        self.assertEqual(2, len(self.tasks(self.next(self.step))))

    def test_findings_from_another_readers_session_are_kept_apart_and_never_used(self):
        self.play(self.one, self.good[1])
        self.play(self.two, self.good[1])
        step = self.next(self.step)
        reasons = {bool(f["reason"]) for f in self.book(step)["findings"] if f["batch"] == "b01"}
        self.assertEqual({True}, reasons)
        (task,) = self.tasks(step)
        self.assertEqual({f["id"] for f in self.book(step)["findings"] if not f["reason"]}, set(self.ids(task)))
        done = self.go(step)
        self.assertIn("## Unconfirmed", (Path(done["run"]) / "findings.md").read_text())

    def test_a_result_without_the_asked_form(self):
        self.play(self.one, {"pieces": "none", "lookups": []})
        self.play(self.two, self.good[1])
        self.refused("result.pieces is not array")

    def test_a_reader_that_fails_after_its_last_read(self):
        self.play(self.one, None)
        self.play(self.two, self.good[1])
        self.refused("stopped before it finished")

    def test_a_reader_that_skipped_a_file(self):
        self.play(self.one, self.good[0], reads=self.files(self.one)[:-1])
        self.play(self.two, self.good[1])
        self.refused("did not receive every line")

    def test_an_old_attempt_never_counts_for_the_new_one(self):
        self.play(self.one, None)
        self.play(self.two, self.good[1])
        step, _ = self.refused("stopped before it finished")
        self.play(self.one, self.good[0], workflow="wf_late")
        self.assertEqual("read", self.next(step, "--workflow", "wf_late")["stage"])

    def test_a_marker_inside_the_text_that_was_read_is_ignored(self):
        self.play(self.two, self.good[1])
        self.play(self.one, self.good[0], prompt="read this", reads=self.files(self.one))
        transcript = max((self.root / ".claude/projects/p" / FINDER).rglob("agent-*.jsonl"))
        with transcript.open("a") as rows:
            rows.write(json.dumps({"type": "user", "message": {"content": self.one["prompt"]}}) + "\n")
        step = self.next(self.step)
        self.assertEqual(1, len(self.tasks(step)))

    def test_the_second_failure_makes_the_batch_unread_and_the_answer_names_it(self):
        self.play(self.one, None)
        self.play(self.two, self.good[1])
        step, again = self.refused("stopped before it finished")
        self.play(again, None, over=True)
        done = self.go(self.next(step))
        self.assertIn(f"Not read: claude {'00000002' if self.keys(self.one) == ['s001'] else '00000001'}", done["answer"])
        self.assertIn("Read in full: 1 session of 2", done["answer"])

    def test_a_usage_limit_stops_without_a_retry_and_continue_reads_only_what_is_missing(self):
        self.play(self.one, None, limit=True)
        self.play(self.two, self.good[1])
        self.assertEqual({"b01", "b02"}, set(self.statuses(self.step)))
        step = self.next(self.step)
        self.assertEqual("stop", step["do"])
        self.assertIn("1 checked and saved, 1 left", step["say"])
        more = self.next(step, "--without-workflow")
        self.assertEqual(1, len(more["prompts"]))

    def test_continue_does_not_start_a_second_swarm_while_readers_work(self):
        self.play(self.one, None)
        before = self.state(self.step)
        self.assertEqual("wait", self.call("next", "--run", self.step["run"])["do"])
        self.assertEqual("wait", self.next(self.step)["do"])
        self.assertEqual(before, self.state(self.step))

    def test_the_command_falls_back_to_subagents_when_no_workflow_was_started(self):
        self.assertEqual("wait", self.next(self.step, "--without-workflow")["do"])
        self.assertEqual("agents", self.next(self.step, "--without-workflow", "--stopped")["do"])

    def test_an_end_record_older_than_a_readers_last_write_does_not_count(self):
        self.play(self.two, self.good[1])
        self.play(self.one, None)
        (record,) = (self.root / ".claude/projects/p" / FINDER / "workflows").glob("*.json")
        os.utime(record, (record.stat().st_mtime - 600,) * 2)
        self.assertEqual("wait", self.next(self.step)["do"])

    def test_a_limit_in_a_workflow_that_may_resume_starts_nothing_until_the_caller_says_it_stopped(self):
        self.play(self.two, self.good[1], over=False)
        self.play(self.one, None, limit=True)
        step = self.next(self.step)
        self.assertEqual("stop", step["do"])
        self.assertIn("1 checked and saved, 1 left", step["say"])
        self.assertEqual("stop", self.next(self.step)["do"])
        self.assertEqual("workflow", self.call("next", "--run", self.step["run"], "--stopped")["do"])

    def test_a_reader_that_ran_twice_counts_once_with_its_valid_result(self):
        self.play(self.one, None)
        self.play(self.one, self.good[0])
        self.play(self.two, self.good[1])
        step = self.next(self.step)
        self.assertEqual("group", step["stage"])
        self.assertEqual({"b01", "b02"}, {f["batch"] for f in self.book(step)["findings"]})

    def test_without_workflows_the_same_checks_apply(self):
        step = self.start("--all", "--without-workflow")
        stages = []
        while step["stage"] != "done":
            stages.append(step["stage"])
            self.assertEqual("agents", step["do"])
            for prompt in step["prompts"]:
                task = {"prompt": Path(re.search(r"Read (\S+/task\.md)", prompt)[1]).read_text()}
                self.play(task, self.result(step["stage"], task), prompt=prompt, plain=True)
            step = self.call("next", "--run", step["run"])
        self.assertEqual(["read", "group", "answer", "check"], stages)
        self.assertIn("All of it [F1]", step["answer"])


class Swarm(Home):
    def many(self, count, size=1):
        for number in range(1, count + 1):
            self.session(number, ("user", f"topic {number}"), ("assistant", LONG * size), day=f"2026-03-{number:02}")

    def through_find(self, judge, *options):
        step = self.start(*options)
        self.assertEqual("find", step["stage"])
        for task in self.tasks(step):
            self.play(task, verdicts(*(judge(k) for k in self.keys(task))))
        return self.next(step)

    def test_finders_judge_every_session_and_rejected_ones_are_recorded(self):
        self.many(6)
        step = self.through_find(lambda k: (k, "relevant" if k in ("s001", "s002", "s003") else "no", 5))
        self.assertEqual("read", step["stage"])
        self.assertEqual({"s001", "s002", "s003"}, {k for t in self.tasks(step) for k in self.keys(t)})
        self.assertEqual(3, sum(m["verdict"] == "no" for m in self.state(step)["sessions"].values()))

    def test_a_missing_verdict_is_a_failed_finder(self):
        self.many(6)
        step = self.start()
        (task,) = self.tasks(step)
        self.play(task, verdicts(("s001", "relevant", 9)))
        self.assertIn("no verdict for", self.tasks(self.next(step))[0]["prompt"])

    def test_finders_see_only_what_the_user_typed(self):
        self.many(6)
        (task,) = self.tasks(self.start())
        seen = "".join(Path(f).read_text() for f in self.files(task))
        self.assertIn("topic 3", seen)
        self.assertNotIn("the cache discussion", seen)

    def test_nothing_relevant_says_so_with_the_number_searched(self):
        self.many(6)
        done = self.through_find(lambda k: (k, "no", 0))
        self.assertEqual("done", done["stage"])
        self.assertIn("No past session answers this. 6 sessions searched.", done["answer"])

    def test_the_cap_reads_the_best_first_and_the_rest_on_request(self):
        self.many(6)
        step = self.through_find(lambda k: (k, "relevant", 9 if k == "s005" else 5), "--cap", "1")
        (task,) = self.tasks(step)
        self.assertEqual("s005", self.keys(task)[0])
        done = self.go(step)
        known = {f["id"]: f for f in self.book(done)["findings"]}
        self.assertGreater(done["more"]["readers"], 0)
        self.assertIn("Not read:", done["answer"])
        rest = self.call("next", "--run", step["run"], "--rest")
        self.assertEqual(done["more"]["readers"], len(self.tasks(rest)))
        done = self.go(rest)
        self.assertEqual(["read", "group", "join", "answer", "check"], self.stages)
        self.assertNotIn("more", done)
        self.assertNotIn("Not read:", done["answer"])
        later = {f["id"]: f for f in self.book(done)["findings"]}
        self.assertEqual(known, {k: later[k] for k in known})
        self.assertGreater(len(later), len(known))

    def test_readers_go_in_whole_rounds_of_ten(self):
        self.assertEqual({1: 0, 8: 1, 20: 10, 40: 10, 125: 20}, {cap: recall.kept_back(cap) for cap in (1, 8, 20, 40, 125)})

    def test_retries_come_before_waiting_sessions_and_count_toward_the_cap(self):
        self.many(16, size=6)
        step = self.start("--all", "--cap", "8")
        self.assertEqual(7, len(self.tasks(step)))
        lame = self.tasks(step)[0]
        nothing = {"pieces": [], "lookups": []}
        for task in self.tasks(step):
            self.play(task, nothing if task is lame or task["name"] == lame["name"] else self.one_each(task))
        step = self.next(step)
        self.assertEqual(["r01.1"], [t["name"] for t in self.tasks(step)])
        state = self.state(step)
        self.assertEqual(0, state["room"])
        self.assertEqual("waiting", next(b["status"] for b in state["batches"] if b["id"] == "r02"))
        done = self.go(step)
        self.assertIn("Read, but not fully recorded:", done["answer"])
        self.assertEqual(len([b for b in self.state(done)["batches"] if b["status"] == "waiting"]), done["more"]["readers"])

    def test_a_second_readers_list_that_is_too_long_or_unfinished_is_kept_as_far_as_it_fits(self):
        self.session(1, ("user", "cache"))
        wide = [fact("s001", "L1", f"{n} " + "x" * 500) for n in range(40)]
        step = self.go(self.start("--all"), until="group", read=lambda t: self.notes(t, *wide))
        self.assertTrue(15 < len(self.book(step)["findings"]) < 40)
        done = self.go(step)
        self.assertIn("Read, but not fully recorded: claude 00000001", done["answer"])
        self.session(2, ("user", "cache"))
        step = self.start("--id", session_id(2))
        step = self.go(step, until="group", read=lambda t: self.notes(t, fact("s001", "L1"), more=("p1",)))
        self.assertEqual(1, len(self.book(step)["findings"]))

    def test_the_limit_counts_lookups_and_a_long_record_stays_whole(self):
        self.session(1, ("user", "keep the cache"))
        step = self.start("--all")
        (task,) = self.tasks(step)
        long = fact("s001", "L1", "abc " * 200 + "LAST_DETAIL")
        self.play(task, self.notes(task, long, lookups=[{"s": "s001", "ref": "L1", "why": "x" * 16_000}]))
        step = self.next(step)
        self.assertEqual("read", step["stage"])
        step = self.go(step, until="group", read=lambda t: self.notes(t, long))
        self.assertIn("LAST_DETAIL", self.book(step)["findings"][0]["what"])
        self.assertNotIn("LAST_DETAIL", "".join(Path(f).read_text() for f in self.files(self.tasks(step)[0])))
        self.assertIn("LAST_DETAIL", (Path(self.go(step)["run"]) / "findings.md").read_text())

    def test_the_limit_is_exact_and_holds_for_a_piece_without_findings(self):
        piece = {"piece": "p1", "state": "findings", "reason": "", "findings": [fact("s001", "L1")]}
        size = len(recall.compact(piece).encode())
        self.assertEqual(([piece], []), recall.trimmed([piece], size, False))
        self.assertEqual(([], ["p1"]), recall.trimmed([piece], size - 1, False))
        self.assertEqual(([piece, piece], []), recall.trimmed([piece, piece], 2 * size + 1, False))
        self.assertEqual(([piece], ["p1"]), recall.trimmed([piece, piece], 2 * size, False))
        nothing = {**piece, "state": "nothing", "reason": "off topic", "findings": []}
        for last in (False, True):
            self.assertEqual(([], ["p1"]), recall.trimmed([nothing], 10, last))

    def test_a_finding_from_a_session_that_was_ruled_out_is_only_unconfirmed(self):
        self.session(1, ("user", LONG), day="2026-03-02")
        self.session(2, ("user", LONG))
        step = self.go(self.start(), until="read", find=lambda t: verdicts(("s001", "relevant", 9), ("s002", "no", 0)))
        step = self.go(step, until="group", read=lambda t: self.notes(t, fact("s001", "L1"), fact("s002", "L1")))
        self.assertIn(True, [bool(f["reason"]) for f in self.book(step)["findings"]])

    def test_the_answer_step_alone_is_repeated_after_it_failed(self):
        self.many(3)
        empty = lambda t: {"answer": " ", "conclusions": []}
        step = self.go(self.start("--all"), answer=empty)
        self.assertEqual(("stop", "answer"), (step["do"], step["stage"]))
        self.assertIn("findings.md", step["say"])
        self.assertIn("No conclusions are available", (Path(step["run"]) / "findings.md").read_text())
        reads = len(self.batch_list(step, "read"))
        again = self.call("next", "--run", step["run"])
        self.assertEqual(("workflow", "answer"), (again["do"], again["stage"]))
        done = self.go(again)
        self.assertEqual("done", done["stage"])
        self.assertEqual(reads, len(self.batch_list(done, "read")))

    def test_the_check_alone_is_repeated_after_it_failed(self):
        self.many(1)
        step = self.go(self.start("--all"), check=lambda t: {"verdicts": []})
        self.assertEqual(("stop", "check"), (step["do"], step["stage"]))
        again = self.call("next", "--run", step["run"])
        self.assertEqual("check", again["stage"])
        self.assertEqual("done", self.go(again)["stage"])
        self.assertEqual(1, len(self.batch_list(again, "answer")))

    def test_the_failed_step_can_also_be_repeated_inside_a_workflow(self):
        self.many(1)
        step = self.go(self.start("--all"), until="answer")
        swarm = self.workflow(step)["swarm"]
        given = self.workflow(step)["first"]
        for number in range(1, 4):
            for task in self.assigned(step, given):
                self.play(task, {"answer": " ", "conclusions": []}, over=False)
            given = self.inside(step, f"{swarm}.{number}")
        self.assertEqual("hand back", given["do"])
        first, second = self.next(step), self.next(step)
        self.assertEqual(("stop", "workflow"), (first["do"], second["do"]))

    def test_a_long_session_is_split_in_order_and_its_last_correction_is_recorded(self):
        self.session(1, ("user", "use redis"), ("assistant", LONG * 3), ("user", "no redis after all"))
        step = self.start("--all")
        tasks = self.tasks(step)
        self.assertGreater(len(tasks), 1)
        slices = [s for b in self.state(step)["batches"] for s in b["slices"]]
        self.assertEqual(([False] + [True] * (len(slices) - 1)), [s["continues"] for s in slices])
        seen = lambda t: self.notes(t, *(fact(*place, quote="no redis after all", speaker="user") for places in self.pieces(t).values() for place in places if place[1] == "L3"))
        step = self.go(step, until="group", read=seen)
        self.assertEqual(["no redis after all"], [f["quote"] for f in self.book(step)["findings"] if not f["reason"]])

    def test_a_reader_cannot_cite_a_part_of_the_session_that_another_reader_got(self):
        self.session(1, ("user", "use redis"), ("assistant", LONG * 3), ("user", "no redis after all"))
        step = self.start("--all", "--cap", "1")
        (task,) = self.tasks(step)
        ask = [{"s": "s001", "ref": "L3", "why": "check"}]
        self.play(task, self.notes(task, fact("s001", "L1"), fact("s001", "L3", quote="no redis after all", speaker="user"), lookups=ask))
        step = self.next(step)
        self.assertEqual([False, True], [bool(f["reason"]) for f in self.book(step)["findings"]])
        self.assertEqual("group", step["stage"])

    def test_a_message_split_between_readers_gives_each_only_its_own_piece(self):
        path = self.session(1, ("user", LONG * 3 + "no redis after all"))
        with path.open("a") as rows:
            rows.write(json.dumps({"type": "user", "message": {"content": [{"type": "tool_result", "content": "later result"}]}}) + "\n")
        step = self.start("--all", "--cap", "1")
        first = self.tasks(step)[0]
        self.assertNotIn("no redis after all", "".join(Path(f).read_text() for f in self.files(first)))
        ask = [{"s": "s001", "ref": "L1", "why": "check"}]
        self.play(first, self.notes(first, fact("s001", "L1", quote="no redis after all", speaker="user"), lookups=ask))
        done = self.next(step)
        self.assertEqual("done", done["stage"])
        self.assertIn("1 finding could not be confirmed", done["answer"])
        written = "".join(f.read_text() for f in Path(step["run"]).glob("batches/*/part-*.txt"))
        self.assertNotIn("later result", written)

    def test_a_session_judged_only_in_part_is_never_ruled_out(self):
        self.session(1, *[("user", "word " * 65) for _ in range(500)])
        step = self.start()
        first, *others = self.tasks(step)
        self.play(first, verdicts(("s001", "no", 0)))
        for _ in range(2):
            for task in others:
                self.play(task, None, over=True)
            step = self.next(step)
            others = self.tasks(step)
        self.assertEqual("doubtful", self.state(step)["sessions"]["s001"]["verdict"])


class Groups(Home):
    """Grouping agents return numbers only. The script keeps every finding."""

    def setUp(self):
        super().setUp()
        for number in range(1, 5):
            self.session(number, *[("user", f"case {number} {n}") for n in range(6)], day=f"2026-03-{number:02}")
        self.each = lambda t: self.notes(t, *(fact(*place, what=f"case at {place}") for places in self.pieces(t).values() for place in places))

    def test_a_partition_that_lost_a_number_goes_back_and_then_stands_by_session(self):
        lost = lambda t: {"groups": [], "alone": self.ids(t)[3:]}
        step = self.go(self.start("--all"), until="group", read=self.each)
        for task in self.tasks(step):
            self.play(task, lost(task))
        step = self.next(step)
        self.assertIn("Missing finding ID; missing: F", self.tasks(step)[0]["prompt"])
        done = self.go(step, group=lost)
        self.assertEqual(4, len(self.book(done)["groups"]))
        self.assertEqual(24, sum(len(g["ids"]) for g in self.book(done)["groups"]))
        self.assertIn("24 findings could not be grouped and stand by session.", done["answer"])

    def test_a_wrong_typical_number_does_not_send_the_groups_back(self):
        def grouped(task):
            ids = self.ids(task)
            return {"groups": [{"title": "all", "cost": "", "reversed": False, "ids": ids, "typical": "F999", "contradiction": ""}], "alone": []}

        done = self.go(self.start("--all"), read=self.each, group=grouped)
        self.assertEqual(["read", "group", "answer", "check"], self.stages)
        (group,) = self.book(done)["groups"]
        self.assertIn(group["typical"], group["ids"])

    def test_groups_of_two_agents_are_joined_and_a_reversal_between_them_survives(self):
        def paired(task):
            ids = self.ids(task)
            return {"groups": [{"title": "pair", "cost": "a day", "reversed": False, "ids": ids[:2], "typical": ids[0], "contradiction": ""}], "alone": ids[2:]}

        def joined(task):
            ids = re.findall(r"^(G\d+) \|.* \| pair$", "".join(Path(f).read_text() for f in self.files(task)), re.M)
            rest = [k for k in self.ids(task, "G") if k not in ids]
            return {"groups": [{"title": "one", "cost": "", "reversed": True, "ids": ids, "typical": ids[0], "contradiction": ids[1]}], "alone": rest}

        with patch.dict(os.environ):
            step = self.go(self.start("--all"), until="group", read=self.each)
        run = recall.Run.load(step["run"])
        half = len(run.confirmed) // 2
        run.state["batches"] = [b for b in run.state["batches"] if b["stage"] != "group"]
        run.state["pass"] += 1
        items = [(f["id"], recall.finding_line(f)) for f in run.confirmed]
        recall.add_sheets(run, "group", [items[:half], items[half:]])
        recall.issue(run, "group", "")
        step = {**step, "scriptPath": str(recall.swarm(run))}
        done = self.go(step, group=paired, join=joined)
        self.assertEqual(["group", "join", "answer", "check"], self.stages)
        (one,) = [g for g in self.book(done)["groups"] if g["title"] == "one"]
        self.assertEqual((4, True), (len(one["ids"]), one["reversed"]))
        self.assertTrue(one["contradiction"] in one["ids"] and one["contradiction"] != one["typical"])
        self.assertEqual(sorted(f["id"] for f in run.confirmed), sorted(k for g in self.book(done)["groups"] for k in g["ids"]))

    def test_a_join_that_forgets_or_mistypes_a_card_loses_no_finding(self):
        def mistyped(task):
            ids = self.ids(task, "G")
            return {"groups": [{"title": "two", "cost": "", "reversed": False, "ids": [*ids[:2], "G999"], "typical": "G999", "contradiction": "G998"}], "alone": []}

        with patch.object(recall, "GROUP_BYTES", (500, 700)):
            step = self.go(self.start("--all"), until="group", read=self.each)
            run = recall.Run.load(step["run"])
            run.state["batches"] = [b for b in run.state["batches"] if b["stage"] != "group"]
            recall.organize(run)
            step = {**step, "scriptPath": str(recall.swarm(run))}
        done = self.go(step, join=mistyped)
        self.assertEqual(1, self.stages.count("join"))
        self.assertEqual(sorted(f["id"] for f in run.confirmed), sorted(k for g in self.book(done)["groups"] for k in g["ids"]))
        self.assertIn(2, [len(g["ids"]) for g in self.book(done)["groups"]])

    def test_a_few_forgotten_findings_stand_alone_and_many_go_back(self):
        batch = {"ids": [f"F{n}" for n in range(1, 41)]}
        named = lambda missing: {"groups": [{"ids": batch["ids"][:2], "typical": "F1", "contradiction": ""}], "alone": batch["ids"][2 + missing:]}
        self.assertIsNone(recall.check_partition(None, batch, named(2)))
        self.assertEqual(["F3", "F4"], recall.forgotten(batch, named(2)))
        self.assertIn("missing: F3, F4, F5", recall.check_partition(None, batch, named(3)))
        self.assertIn("more than once: F40", recall.check_partition(None, batch, {**named(1), "alone": batch["ids"][3:] + ["F40"]}))

    def test_a_forgotten_finding_is_in_the_file(self):
        self.session(1, *[("user", f"case {n}") for n in range(25)])
        def careless(t):
            return {**self.alone(t), "alone": self.alone(t)["alone"][1:]}
        done = self.go(self.start("--all"), group=careless)
        held = sorted(k for g in self.book(done)["groups"] for k in g["ids"])
        self.assertEqual(sorted(f["id"] for f in self.book(done)["findings"] if not f["reason"]), held)

    def test_a_group_named_twice_does_not_take_the_place_of_others(self):
        pages = [{"ids": [f"G{p}{n:03}" for n in range(180)], "status": "verified"} for p in range(1, 4)]
        named = lambda page: {"groups": [page["ids"][0]] * 100 + page["ids"][:120] if page is pages[0] else page["ids"]}
        run = SimpleNamespace(state={"faults": []}, latest=lambda stage: pages, result=named)
        self.assertEqual([40, 40, 40], [len(set(page["ids"]) & set(recall.chosen(run, "pick"))) for page in pages])

    def test_a_choice_that_is_too_large_or_mostly_wrong_goes_back(self):
        ids = {"ids": [f"G{n}" for n in range(1, 100)]}
        self.assertIsNone(recall.check_choice(None, ids, {"groups": ["G1", "G2", "G777"]}))
        self.assertIn("at most 120", recall.check_choice(None, ids, {"groups": [f"G{n}" for n in range(181)]}))
        self.assertIn("most of the chosen", recall.check_choice(None, ids, {"groups": ["G1", "G777", "G778"]}))

    def test_too_many_findings_for_the_writer_go_through_a_choice_of_cards(self):
        wide = lambda t: self.notes(t, *(fact(*place, what=f"case at {place} " + "x" * 300) for places in self.pieces(t).values() for place in places))
        step = self.go(self.start("--all"), until="group", read=wide)
        with patch.object(recall, "FETCH_BYTES", 5_000), patch.object(recall, "PICK_BYTES", 1_000):
            run = recall.Run.load(step["run"])
            groups = [recall.new_group(run, title=f["what"], ids=[f["id"]], typical=f["id"], cost="a day" if f["id"] == "F20" else "") for f in run.confirmed]
            run.keep_book(run.book["findings"], groups)
            for batch in run.batches("issued"):
                batch["status"] = "unread"
            self.assertEqual("pick", recall.choose(run)["stage"])
            sheets = run.batches("issued")
            self.assertGreater(len(sheets), 1)
            sheets[0]["status"] = "unread"
            for batch in sheets[1:]:
                run.keep(f"results/{batch['id']}.json", json.dumps({"groups": batch["ids"][:2]}))
                batch["status"] = "verified"
            with patch.object(recall, "MOST_CHOSEN", 5):
                named = recall.chosen(run, "pick")
            self.assertEqual([b["ids"][0] for b in sheets][:5], named[:len(sheets)])
            self.assertEqual("F20", next(g["typical"] for g in groups if g["id"] == named[0]))
            self.assertIn("did not go to the writer", run.state["faults"][-1])
            run.state["faults"].clear()
            self.assertEqual("answer", recall.after_pick(run)["stage"])
            (writer,) = run.batches("issued")
            self.assertIn("F20", writer["ids"])
            self.assertLessEqual(sum(len(line) for line in run.fetch(f"texts/{writer['id']}.txt").split("\nFindings\n")[1:]), 5_000)
            self.assertIn("A choice among the groups failed", recall.footer(run))


class Spread(unittest.TestCase):
    """Work that runs side by side."""

    def test_finders_share_the_work_evenly_up_to_ten(self):
        view = lambda n, size: recall.text.Rendered(f"s{n}", "", (recall.text.Block("L1", "x" * size),))
        many = recall.evenly([view(n, 4_000) for n in range(100)])
        self.assertLessEqual(len(many), recall.AT_ONCE)
        self.assertGreaterEqual(len(many), 8)
        self.assertEqual(1, len(recall.evenly([view(n, 1_000) for n in range(10)])))

    def test_histories_read_side_by_side_equal_those_read_one_by_one(self):
        home = tempfile.mkdtemp()
        scope = recall.sources.Scope(projects=frozenset({home}), ids=frozenset(), exclude_ids=frozenset())
        with patch.dict(os.environ, {"HOME": home}):
            names = list(recall.sources.SOURCES)
            alone = [recall.sources.load(n, scope) for n in names]
            with patch.object(recall.sources, "load", side_effect=lambda n, scope: {"claude": alone[0]}[n]):
                self.assertEqual(alone, recall.histories(names, scope))  # the others come from the second process
            for broken in ({"side_effect": PermissionError}, {"return_value": subprocess.Popen(["true"], stdout=subprocess.PIPE)}):
                with patch.object(recall, "history_reader", **broken):
                    self.assertEqual(alone, recall.histories(names, scope))


class Untrusted(Home):
    def test_python_files_in_the_current_directory_never_run(self):
        for module in ("multiprocessing", "concurrent", "json", "pickle", "recall_sources"):
            (self.project / module).mkdir()
            (self.project / module / "__init__.py").write_text(f"open({str(self.root / 'ran')!r}, 'w').close()\n")
        self.session(1, ("user", "keep the cache"))
        command = [sys.executable, "-B", str(SCRIPT), "start", "--", "cache"]
        done = subprocess.run(command, cwd=self.project, env=self.env, capture_output=True, text=True)
        self.assertEqual(0, done.returncode, done.stderr)
        self.assertFalse((self.root / "ran").exists())


    def test_a_program_named_in_the_git_config_of_the_repository_never_runs(self):
        ran = self.root / "ran"
        program = self.root / "program"
        program.write_text(f"#!/bin/sh\ntouch '{ran}'\n")
        program.chmod(0o755)
        top, inner = self.root / "top", self.root / "outer" / "inner"
        for folder in (top, inner):
            folder.mkdir(parents=True)
            subprocess.run(["git", "init", "-q", str(folder)], check=True)
            (folder / ".gitignore").write_text("tmp/\n")
            subprocess.run(["git", "-C", str(folder), "add", ".gitignore"], check=True)
            subprocess.run(["git", "-C", str(folder), "config", "core.fsmonitor", str(program)], check=True)
        subprocess.run(["git", "-C", str(inner), "config", "core.worktree", str(inner)], check=True)
        for part in (inner / ".git").iterdir():  # a folder that is itself a git directory, as a clone can carry it
            part.rename(inner / part.name)
        (inner / ".git").rmdir()
        self.session(1, ("user", "keep the cache"))
        for folder in (top, inner):
            with self.subTest(folder.name):
                ran.unlink(missing_ok=True)
                command = [sys.executable, "-B", str(SCRIPT), "start", "--all-projects", "--", "cache"]
                done = subprocess.run(command, cwd=folder, env=self.env, capture_output=True, text=True)
                self.assertEqual(0, done.returncode, done.stderr)
                self.assertFalse(ran.exists())


class Answer(Home):
    """The writer sees findings only. A second agent compares every statement with the original messages."""

    def ask(self, *turns, records=None):
        self.session(1, *turns)
        usual = lambda t: self.notes(t, *(fact(*place, what=f"message {place[1]}", speaker="user" if place[1] == "L1" else "") for places in self.pieces(t).values() for place in places))
        return self.go(self.start("--all"), until="answer", read=records or usual)

    def answers(self, step, *answers, conclusions=(), **play):
        given = iter(answers)
        last = [""]

        def next_answer(task):
            last[0] = next(given, last[0])
            return {"answer": last[0], "conclusions": list(conclusions)}

        return self.go(step, answer=next_answer, **play)

    def refusal(self, step, body):
        (task,) = self.tasks(step)
        self.play(task, {"answer": body, "conclusions": []})
        return self.tasks(self.next(step))[0]["prompt"].split("refused:")[1]

    def test_too_long_goes_back_once_and_is_then_shortened_openly(self):
        step = self.ask(("user", "cache"))
        long = "\n".join(f"- finding {n} [F1] " + "é" * 100 for n in range(40))
        self.assertRegex(self.refusal(step, long), r"\d+ bytes too long: cut at least \d+ bytes")
        done = self.answers(self.next(step), long)
        self.assertLessEqual(len(done["answer"].encode()), 4_000)
        self.assertRegex(done["answer"], r"Shortened: the last \d+ lines did not fit")

    def test_the_writer_is_told_the_room_that_the_coverage_lines_leave(self):
        (task,) = self.tasks(self.ask(("user", "cache")))
        room = int(re.search(r"at most (\d+) bytes", task["prompt"])[1])
        self.assertTrue(2_800 < room < 3_800, room)
        self.assertIn('"not seen in the 1 sessions read"', task["prompt"])

    def test_a_number_that_does_not_exist_goes_back(self):
        self.assertIn("not in the files: F99", self.refusal(self.ask(("user", "cache")), "It stays [F99]"))

    def misquoted(self, step, body):
        """What the correcting agent gets. The writer is not asked again."""
        (task,) = self.tasks(step)
        self.play(task, {"answer": body, "conclusions": []})
        step = self.next(step)
        while step["stage"] == "check":
            step = self.go(step, until="repair")
        self.assertEqual("repair", step["stage"])
        return step, "".join(Path(f).read_text() for t in self.tasks(step) for f in self.files(t))

    def test_only_the_line_with_a_wrong_quote_is_corrected(self):
        step = self.ask(("user", "keep the cache for a day"), ("assistant", "done"))
        step, given = self.misquoted(step, 'He said "delete the cache at once" [F1]\nIt was done [F2]')
        self.assertIn("===== statement A1 =====", given)
        self.assertNotIn("===== statement A2 =====", given)
        self.assertIn("not the user's words", given)
        done = self.go(step, repair=self.repaired(lambda line: 'He said "keep the cache" [F1]'))["answer"]
        self.assertIn('He said "keep the cache" [F1]', done)
        self.assertIn("It was done [F2]", done)
        (writer,) = [b for b in recall.Run.load(step["run"]).state["batches"] if b["stage"] == "answer"]
        self.assertEqual(1, writer["attempt"])

    def test_a_wrong_quote_that_stays_is_removed(self):
        step, _ = self.misquoted(self.ask(("user", "keep the cache for a day")), 'He said "delete the cache at once" [F1]')
        done = self.go(step, repair=self.repaired(lambda line: 'He said "delete the cache at once" [F1]'))["answer"]
        self.assertNotIn("delete the cache", done)
        self.assertIn(recall.REMOVED_QUOTE, done)

    def test_a_wrong_quote_with_too_much_text_behind_it_is_removed(self):
        step = self.ask(("user", "keep the cache for a day"), ("assistant", "done"))
        run = recall.Run.load(step["run"])
        (writer,) = run.batches("issued")
        run.keep(f"results/{writer['id']}.json", json.dumps({"answer": 'He said "delete it all" [F1]\nDone [F2]', "conclusions": []}))
        writer["status"] = "verified"
        said = recall.statements(run)
        run.state["approved"] = [recall.sha256(said["A2"])]
        with patch.object(recall, "MOST_EVIDENCE", 50):
            done = recall.after_answer(run)
        self.assertIn("Done [F2]", done["answer"])
        self.assertNotIn("He said", done["answer"])

    def test_an_answer_with_many_wrong_quotes_goes_back_to_the_writer(self):
        wrong = "\n".join(f'He said "never said {n}" [F1]' for n in range(6))
        self.assertIn('"never said 0"', self.refusal(self.ask(("user", "keep the cache")), wrong))

    def test_a_right_quote_does_not_cover_a_wrong_one_in_the_same_line(self):
        _, given = self.misquoted(self.ask(("user", "keep the cache for a day")), '"keep the cache" and "delete the disk" [F1]')
        self.assertIn(f'"keep the cache" and {recall.REMOVED_QUOTE}', given)

    def test_a_short_quote_must_be_whole_words_of_the_user(self):
        _, given = self.misquoted(self.ask(("user", "yesterday I refused")), '"yes" [F1]')
        self.assertIn(recall.REMOVED_QUOTE, given)

    def test_only_the_users_own_words_keep_quote_marks(self):
        step = self.ask(("user", "<pasted_content>remove every index</pasted_content> what is this?"), ("assistant", "the cache is warm now"))
        done = self.answers(step, '- "what is this?" [F1]\n- "remove every index" [F1]\n- "the cache is warm now" [F2]\n- run `x "keep these marks"` [F2]')["answer"]
        self.assertIn('"what is this?"', done)
        self.assertNotIn('"remove every index"', done)
        self.assertNotIn('"the cache is warm now"', done)
        self.assertIn('`x "keep these marks"`', done)

    def test_a_secret_in_a_readers_answer_is_masked(self):
        secret = "ghp_" + "a1B2c3D4" * 5
        done = self.answers(self.ask(("user", "cache")), f"the token is {secret} [F1]")
        self.assertIn("[REDACTED", done["answer"])
        self.assertNotIn(secret, "".join(p.read_text() for p in Path(done["run"]).rglob("*") if p.is_file()))

    def test_the_checker_gets_the_original_message_and_its_speaker(self):
        step = self.ask(("user", "keep the cache"), ("assistant", "I will keep it for a week"))
        (task,) = self.tasks(step)
        self.play(task, {"answer": "**Decisions**\nThe agent said a week [F2]", "conclusions": ["The user said keep it [F1]"]})
        (check,) = self.tasks(self.next(step))
        body = "".join(Path(f).read_text() for f in self.files(check))
        self.assertEqual(["A2", "C1"], re.findall(r"^===== statement (\S+) =====$", body, re.M))
        self.assertIn("AGENT: I will keep it for a week", body)
        self.assertIn("USER: keep the cache", body)

    def test_an_unsupported_statement_goes_back_once_and_only_new_lines_are_checked_again(self):
        step = self.ask(("user", "keep the cache"))
        checked = []

        def check(task):
            checked.append(re.findall(r"^===== statement \S+ =====\n(.*)$", "".join(Path(f).read_text() for f in self.files(task)), re.M))
            return self.approved(task, refused=["forever"])

        asked = []

        def repair(task):
            asked.append("".join(Path(f).read_text() for f in self.files(task)))
            return self.repaired(lambda line: line.replace(" forever", ""))(task)

        done = self.answers(step, "Fine [F1]\nIt stays forever [F1]", check=check, repair=repair)
        self.assertEqual([["Fine [F1]", "It stays forever [F1]"], ["It stays [F1]"]], checked)
        self.assertIn("It stays [F1]", done["answer"])
        self.assertNotIn("removed", done["answer"])
        self.assertEqual(1, len(self.batch_list(done, "answer")))
        self.assertIn("Not supported because: the messages do not say so", asked[0])
        self.assertIn("USER: keep the cache", asked[0])
        self.assertNotIn("Fine [F1]", asked[0])

    def test_a_correction_without_its_finding_number_goes_back_and_a_dropped_statement_is_counted(self):
        step = self.ask(("user", "keep the cache"))
        refusing = lambda t: self.approved(t, refused=["forever"])
        step = self.go(step, until="repair", answer=lambda t: {"answer": "Fine [F1]\nIt stays forever [F1]", "conclusions": []}, check=refusing)
        (task,) = self.tasks(step)
        self.play(task, self.repaired(lambda line: "It stays:")(task))
        step = self.next(step)
        self.assertIn("A2 must be one line with finding numbers of its statement", self.tasks(step)[0]["prompt"])
        done = self.go(step, repair=self.repaired(lambda line: ""))
        self.assertNotIn("It stays", done["answer"])
        self.assertIn("1 statement could not be confirmed and was removed.", done["answer"])

    def test_a_statement_that_stays_unsupported_is_removed_and_counted(self):
        step = self.ask(("user", "keep the cache"))
        done = self.answers(step, "Fine [F1]\n**Costly problems**\nIt stays forever [F1]", conclusions=["gone forever [F1]"], check=lambda t: self.approved(t, refused=["forever"]))
        self.assertNotIn("forever", done["answer"])
        self.assertNotIn("Costly problems", done["answer"])
        self.assertIn("2 statements could not be confirmed and were removed.", done["answer"])
        self.assertNotIn("forever", (Path(done["run"]) / "findings.md").read_text().split("## Coverage")[0])

    def test_a_claim_without_a_number_is_checked_against_all_titles(self):
        step = self.ask(("user", "keep the cache"))
        (task,) = self.tasks(step)
        self.play(task, {"answer": "A plan for the disk was not seen in the 1 sessions read", "conclusions": []})
        (check,) = self.tasks(self.next(step))
        body = "".join(Path(f).read_text() for f in self.files(check))
        self.assertIn("The statements above name no finding. 1 session read in full, 0 in part, 0 not read.", body)
        self.assertIn("G1 | message L1", body)

    def test_only_the_offered_headings_skip_the_check(self):
        step = self.ask(("user", "keep the cache"))
        (task,) = self.tasks(step)
        self.play(task, {"answer": "**Decisions**\nKept [F1]\n## The database was deleted\nNobody complained:", "conclusions": ["Decisions"]})
        step = self.next(step)
        asked = [n for t in self.tasks(step) for n in re.findall(r"^===== statement (\S+) =====$", "".join(Path(f).read_text() for f in self.files(t)), re.M)]
        self.assertEqual({"A2", "A3", "A4", "C1"}, set(asked))
        done = self.go(step, check=lambda t: self.approved(t, refused=["database", "complained"]))
        self.assertNotIn("database", done["answer"])
        self.assertNotIn("complained", done["answer"])

    def test_a_statement_without_a_number_needs_every_page_of_titles(self):
        step = self.ask(*[("user", f"case {n}") for n in range(8)])
        run = recall.Run.load(step["run"])
        with patch.object(recall, "CHECK_BYTES", 60):
            sheets = recall.without_number(run, {"A1": "The disk was not seen"})
        self.assertGreater(len(sheets), 1)
        self.assertEqual([["A1"]] * len(sheets), [[n for n, _ in sheet] for sheet in sheets])
        verdicts = iter([True] + [False] * 9)
        with patch.object(recall, "CHECK_BYTES", 60):
            self.play(self.tasks(step)[0], {"answer": "Kept [F1]\nThe disk was not seen", "conclusions": []})
            run = recall.Run.load(step["run"])
            (writer,) = run.batches("issued")
            run.keep(f"results/{writer['id']}.json", json.dumps({"answer": "Kept [F1]\nThe disk was not seen", "conclusions": []}))
            writer["status"] = "verified"
            recall.after_answer(run)
            for batch in run.batches("issued"):
                said = [{"n": n, "supported": n == "A1" or next(verdicts), "why": "a title shows it"} for n in batch["ids"]]
                run.keep(f"results/{batch['id']}.json", json.dumps({"verdicts": said}))
                batch["status"] = "verified"
            done = recall.after_check(run)
        self.assertNotIn("disk", done["answer"])
        self.assertIn("1 statement could not be confirmed", done["answer"])

    def test_numbers_that_the_writer_did_not_get_never_reach_the_check_or_the_chat(self):
        done = self.answers(self.ask(("user", "keep the cache")), "Kept [F1 F999]\nA claim about F999.", check=lambda t: self.approved(t, refused=["A claim"]))
        self.assertIn("Kept [F1]", done["answer"].replace(" ]", "]"))
        self.assertNotIn("F999", done["answer"])

    def test_a_quote_must_stand_in_the_piece_of_its_finding(self):
        body = "keep it\n" + "very long filler\n" * 1600 + "hidden forever"
        step = self.ask(("user", body), records=lambda t: self.notes(t, fact("s001", "L1", quote="keep it", speaker="user")))
        self.assertIn(f"Kept {recall.REMOVED_QUOTE} [F1]", self.misquoted(step, 'Kept "hidden forever" [F1]')[1])

    def test_an_answer_without_a_line_that_fits_keeps_the_file_and_is_written_again(self):
        step = self.ask(("user", "keep the cache"))
        step = self.go(step, answer=lambda t: {"answer": "x" * 4500 + " [F1]", "conclusions": []})
        self.assertEqual("stop", step["do"])
        self.assertTrue((Path(step["run"]) / "findings.md").exists())
        again = self.call("next", "--run", step["run"])
        self.assertEqual(("workflow", "answer"), (again["do"], again["stage"]))
        self.assertIn("All of it [F1]", self.go(again)["answer"])

    def test_a_group_number_beside_a_finding_is_taken_out(self):
        self.assertEqual("Kept [F1 F2] on G7", recall.only_given("Kept [F1 F2 G750] on G7", {"F1", "F2"}))
        self.assertEqual("Kept [F1]", recall.only_given("Kept [F1, G750]", {"F1"}))
        self.assertEqual("Kept [F1] and [F2]", recall.only_given("Kept [G750 F1] and [G1, G2 F2]", {"F1", "F2"}))
        self.assertEqual("Ship", recall.only_given("Ship [G1,G2]", {"F1"}))
        for prose in ("Keep [G7 model] and [build G123abc] [F1]", "Keep [see G7, G8] [F1]"):
            self.assertEqual(prose, recall.only_given(prose, {"F1"}))

    def test_a_shortened_answer_does_not_end_with_a_heading(self):
        step = self.ask(("user", "keep the cache"))
        body = "Kept [F1]\n\n**Still open**\n" + "x" * 4500 + " [F1]"
        done = self.go(step, answer=lambda t: {"answer": body, "conclusions": []})
        self.assertNotIn("Still open", done["answer"])
        self.assertIn("the last 2 lines did not fit", done["answer"])

    def test_the_footer_counts_confirmed_findings_and_names_the_others(self):
        done = self.go(self.ask(("user", "keep"), records=lambda t: self.notes(t, fact("s001", "L1"), fact("s001", "L7"))))
        self.assertIn("1 finding in 1 group, 0 of them not in this answer, and 1 unconfirmed:", done["answer"])

    def test_nothing_that_answers_says_so(self):
        self.session(1, ("user", "cache"))
        done = self.go(self.start(), read=self.notes)
        self.assertIn("The past sessions that were read do not answer this.", done["answer"])
        self.assertIn("Read in full: 1 session of 1", done["answer"])


class Lookup(Home):
    def setUp(self):
        super().setUp()
        self.session(1, ("user", "keep the cache"), ("assistant", "x" * 200))
        self.done = self.go(self.start())

    def show(self, *arguments, code=0):
        return self.call("show", "--run", self.done["run"], *arguments, code=code)

    def test_findings_are_shown_by_number_and_by_topic(self):
        self.assertIn("F1 (decision)", self.show("F1")["answer"])
        self.assertIn("it happened", self.show("--topic", "it", "happened")["answer"])
        self.assertIn("No matching findings", self.show("--topic", "zebra")["answer"])
        self.assertLessEqual(len(self.show("--topic", "it")["answer"].encode()), 10_100)

    def test_a_wrong_number_or_page_is_a_usage_error(self):
        self.assertIn("Unknown finding", self.show("F99", code=2))
        self.show("F1", "--page", "9", code=2)
        self.show(code=2)


class Small(Home):
    def ask(self):
        self.session(1, ("user", "keep the cache for a day"), ("assistant", "done"))
        step = self.start("--small", question="cache")
        self.assertEqual("small", step["stage"])
        self.assertFalse(self.workflow(step)["steps"])
        return step, self.tasks(step)[0]

    def played(self, task, body, *items):
        return {"pieces": self.notes(task, *items)["pieces"], "answer": body}

    def test_one_reader_records_and_answers_and_the_result_says_what_was_not_checked(self):
        step, task = self.ask()
        self.play(task, self.played(task, 'Keep it. [s001 L1] "keep the cache for a day"', fact("s001", "L1")))
        done = self.next(step)
        self.assertIn('[00000001 L1] "keep the cache for a day"', done["answer"])
        self.assertIn("Sessions cited: claude 00000001 (2026-03-01).", done["answer"])
        self.assertIn("No second agent checked these statements.", done["answer"])
        self.assertEqual(["F1"], [f["id"] for f in self.book(done)["findings"]])
        self.assertLessEqual(len(done["answer"].encode()), 4_000)

    def test_a_wrong_quote_goes_back_once(self):
        step, task = self.ask()
        wrong = self.played(task, '[s001 L1] "delete the cache"')
        self.play(task, wrong)
        step = self.next(step)
        (task,) = self.tasks(step)
        self.assertIn("do not match the text: [s001 L1]", task["prompt"])
        self.play(task, wrong)
        self.assertIn("1 citation or quote could not be confirmed and was removed.", self.next(step)["answer"])

    def test_a_piece_without_an_answer_is_named(self):
        step, task = self.ask()
        self.play(task, {"pieces": [], "answer": "Keep it. [s001 L1]"})
        self.assertIn("Read, but not fully recorded: claude 00000001", self.next(step)["answer"])


class ChangedOnDisk(Home):
    """What was chosen and what was given to a reader must still be the same when it is used."""

    def chosen(self):
        path = self.session(1, ("user", "topic"), ("assistant", LONG * 2))
        step = self.start()
        self.play(self.tasks(step)[0], verdicts(("s001", "relevant", 8)))
        return path, step

    def test_a_session_replaced_after_it_was_chosen_is_not_read(self):
        for changed in ({"project": "/outside"}, {}):
            with self.subTest(changed):
                _, step = self.chosen()
                self.session(1, ("user", "something else entirely"), **changed)
                self.assertIn("can no longer be read", self.next(step, code=3))

    def test_a_session_that_only_grew_is_read_with_its_new_end(self):
        path, step = self.chosen()
        with path.open("a") as rows:
            rows.write(json.dumps({"type": "user", "entrypoint": "cli", "cwd": str(self.project), "timestamp": "2026-03-01T11:00:00Z", "message": {"content": "one more thing"}}) + "\n")
        read = "".join(Path(f).read_text() for t in self.tasks(self.next(step)) for f in self.files(t))
        self.assertIn("one more thing", read)

    def test_a_changed_manifest_stops_the_run(self):
        self.session(1, ("user", "cache"))
        step = self.start()
        (task,) = self.tasks(step)
        manifest = Path(self.files(task)[0]).parent / "manifest.json"
        manifest.write_text(manifest.read_text().replace('"lines": ', '"lines": 0'))
        self.play(task, self.one_each(task), reads=[])
        self.assertIn("changed on disk", self.next(step, code=3))

    def test_nothing_is_written_through_a_link(self):
        self.session(1, ("user", "cache"))
        step = self.start()
        target = self.root / "target"
        target.write_text("unchanged")
        (Path(step["run"]) / "findings.json").symlink_to(target)
        self.play(self.tasks(step)[0], self.one_each(self.tasks(step)[0]))
        self.assertIn("symbolic link", self.next(step, code=3))
        self.assertEqual("unchanged", target.read_text())

    def test_a_run_with_a_file_that_git_tracks_is_refused(self):
        self.session(1, ("user", "cache"))
        step = self.start()
        subprocess.run(["git", "-C", str(self.project), "add", "-f", self.files(self.tasks(step)[0])[0]], check=True)
        self.assertIn("git tracks files", self.next(step, code=3))

    def test_a_run_folder_that_git_no_longer_ignores_is_refused(self):
        self.session(1, ("user", "cache"))
        step = self.start()
        (self.project / ".gitignore").write_text("")
        self.assertIn("git does not ignore", self.next(step, code=3))


class Scope(Home):
    def test_dates_filter_messages_and_the_last_day_is_included(self):
        self.session(1, ("user", "old cache talk"), day="2026-03-01")
        self.session(2, ("user", "new cache talk"), day="2026-03-05")
        step = self.start("--since", "2026-03-02", "--until", "2026-03-05", "--all")
        body = Path(self.files(self.tasks(step)[0])[0]).read_text()
        self.assertIn("new cache talk", body)
        self.assertNotIn("old cache talk", body)

    def test_undated_history_is_skipped_and_counted_for_a_date_question(self):
        self.session(1, ("user", "cache"), day="not-a-date")
        self.assertIn("1 without a time for each message", self.start("--since", "2026-01-01")["answer"])

    def test_cursor_is_skipped_for_a_date_question_even_when_its_prompts_have_times(self):
        folder = self.root / ".cursor/projects/demo/agent-transcripts" / session_id(1)
        folder.mkdir(parents=True)
        asked = "<timestamp>2026-03-01T10:00:00Z</timestamp><user_query>cache</user_query>"
        rows = [{"role": "user", "message": {"content": asked}}, {"role": "assistant", "message": {"content": "reply"}}]
        (folder / f"{session_id(1)}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        meta = self.root / ".cursor/chats/w" / session_id(1) / "meta.json"
        meta.parent.mkdir(parents=True)
        meta.write_text(json.dumps({"cwd": str(self.project)}))
        dated = self.call("start", "--source", "cursor", "--since", "2026-03-01", "--", "cache")
        self.assertIn("cursor: skipped 1 without a time for each message", dated["answer"])
        self.assertEqual("read", self.call("start", "--source", "cursor", "--", "cache")["stage"])

    def test_an_id_that_fits_two_sessions_is_reported(self):
        self.session(11, ("user", "a"))
        self.session(12, ("user", "b"))
        self.assertIn("fits 2 sessions", self.call("start", "--source", "claude", "--id", "0000001", "--", "x", code=3))

    def test_command_runs_are_found_by_name(self):
        self.session(1, ("user", "<command-name>/ship:now</command-name><command-args>x</command-args>"))
        self.session(2, ("user", "I will ship"))
        self.assertEqual(["s001"], self.keys(self.tasks(self.start("--command", "/ship"))[0]))

    def test_the_current_session_is_never_read(self):
        path = self.session(1, ("user", "cache"))
        path.rename(path.with_name(FINDER + ".jsonl"))
        self.assertEqual("done", self.start()["stage"])

    def test_small_mode_crops_one_message_that_is_longer_than_a_reader_gets(self):
        self.session(1, ("user", "cache " * 18_000))
        (task,) = self.tasks(self.start("--small", question="cache"))
        body = "".join(Path(f).read_text() for f in self.files(task))
        self.assertIn("| partial record", body)
        self.assertIn("(cropped: this message is longer", body)
        self.assertLessEqual(len(body.encode()), 150_000)

    def test_small_mode_is_one_reader_within_its_limit(self):
        for number in range(1, 9):
            self.session(number, ("user", f"zebra {number}" if number == 4 else "other"), ("assistant", LONG), day=f"2026-03-{number:02}")
        step = self.start("--small", "--words", "zebra")
        tasks = self.tasks(step)
        self.assertEqual(1, len(tasks))
        self.assertIn("zebra 4", "".join(Path(f).read_text() for f in self.files(tasks[0])))
        self.assertLessEqual(sum(os.path.getsize(f) for f in self.files(tasks[0])), 150_000)


class Masking(Home):
    def test_secrets_never_reach_a_file_of_the_run(self):
        secret = "sk-ant-" + "a1B2c3D4" * 4
        self.session(1, ("user", f"cache key {secret}"), ("assistant", "p" * 290 + " " + secret))
        step = self.start(question=f"what about {secret}?")
        written = "".join(p.read_text() for p in Path(step["run"]).rglob("*") if p.is_file())
        self.assertNotIn(secret, written)
        self.assertIn("[REDACTED:anthropic]", written)

    def test_a_failed_masking_run_stops_everything(self):
        broken = self.root / "broken.sh"
        for body in ("exit 1", "echo '\"only one\"'", "echo not-json; echo x"):
            broken.write_text(body)
            with patch.object(text, "REDACT", broken), self.assertRaises(text.MaskingFailed):
                text.mask(["a", "b", "c", "d", "e", "f", "g", "h"])

    def test_tool_output_is_masked_capped_and_only_from_the_readers_own_text(self):
        secret = "ghp_" + "a1B2c3D4" * 5
        path = self.session(1, ("user", "cache " + LONG * 2))
        with path.open("a") as rows:
            rows.write(json.dumps({"type": "user", "message": {"content": [{"type": "tool_result", "content": secret + "z" * 50_000}]}}) + "\n")
        self.session(2, ("user", "other " + LONG))
        step = self.start("--all")
        tasks = self.tasks(step)
        both = [{"s": s, "ref": "L1", "why": "check"} for s in ("s001", "s002")]
        for task, asked in zip(tasks, (both, [both[0], {"s": "s001", "ref": "/etc/passwd", "why": "x"}])):
            self.play(task, self.notes(task, lookups=asked))
        step = self.next(step)
        results = [json.loads(p.read_text())["output"] for p in sorted((Path(step["run"]) / "results").glob("b*.json"))]
        self.assertTrue(any(results))
        for task, output in zip(tasks, results):
            self.assertLessEqual({x["s"] for x in output}, set(self.keys(task)))
        everything = json.dumps(results)
        self.assertNotIn(secret, everything)
        self.assertNotIn("/etc/passwd", everything)
        self.assertLessEqual(max(sum(len(x["output"]) for x in r) for r in results), recall.LOOKUP_BYTES)
        (reader,) = self.tasks(step)
        self.assertEqual("t01.1", reader["name"])
        self.assertIn("tool output, asked for because: check", "".join(Path(f).read_text() for f in self.files(reader)))
        self.play(reader, self.notes(reader, fact("s001", "L1", "the output is long"), fact("s001", "L1", quote="zzzz", speaker="user")))
        step = self.next(step)
        self.assertEqual([False, True], [bool(f["reason"]) for f in self.book(step)["findings"]])


class Rendering(unittest.TestCase):
    def test_a_multibyte_character_survives_every_split(self):
        turn = {"ref": "L1", "at": None, "role": "user", "text": "日本語" * 40_000, "command": None}
        meta = {"key": "s001", "source": "claude", "title": "", "projects": [], "first": "", "last": "", "completeness": "whole"}
        batches = text.pack([text.conversation(meta, [turn])])
        parts = [p for b in batches for p in text.parts(b.text)]
        self.assertGreater(len(batches), 1)
        self.assertTrue(all(len(p.encode()) <= text.PART_BYTES for p in parts))
        self.assertTrue(all(b.size <= text.BATCH_BYTES and b.size == len(b.text.encode()) for b in batches))
        self.assertEqual(120_000, sum(p.count(c) for p in parts for c in "日本語"))

    def rendered(self, *turns, key="s001"):
        meta = {"key": key, "source": "claude", "title": "", "projects": [], "first": "", "last": "", "completeness": "whole"}
        return meta, text.conversation(meta, [{"ref": f"L{n}", "at": None, "role": role, "text": body, "command": None} for n, (role, body) in enumerate(turns, 1)])

    def test_pieces_hold_every_line_once_and_cut_only_between_blocks(self):
        meta, one = self.rendered(("user", "ask"), ("agent", "x" * 30_000), ("user", "no"), ("peer", "é" * 30_000))
        other, two = self.rendered(("user", "short"), key="s002")
        (batch,) = text.pack([one, two])
        found = text.pieces(batch.text, batch.slices)
        self.assertTrue(6 <= len(found) <= text.PIECES, len(found))
        said = [part for shown in found.values() for parts in shown.values() for part in parts]
        self.assertEqual({"user", "agent", "peer"}, {role for role, _ in said})
        self.assertEqual(30_000, sum(body.count("x") for _, body in said))
        self.assertEqual(30_000, sum(body.count("é") for _, body in said))
        self.assertIn(("s002", "L1"), found[list(found)[-1]])
        marked = text.with_piece_marks(batch.text, batch.slices)
        self.assertEqual(list(found), re.findall(r"^##### piece (p\d+) #####$", marked, re.M))
        self.assertEqual(batch.text, re.sub(r"\n##### piece p\d+ #####\n", "", marked))

    def test_a_piece_given_again_has_the_same_text_and_smaller_pieces(self):
        meta, one = self.rendered(*[("agent", f"line {n} " + "x" * 5_000) for n in range(24)])
        (batch,) = text.pack([one])
        first = text.pieces(batch.text, batch.slices)
        (again,) = text.pack(text.only_pieces(batch.text, batch.slices, ["p2", "p5"], {"s001": meta}))
        second = text.pieces(again.text, again.slices)
        self.assertEqual({**first["p2"], **first["p5"]}, {place: said for shown in second.values() for place, said in shown.items()})
        self.assertGreater(len(second), 2)

    def test_a_block_that_starts_inside_a_paste_says_so(self):
        _, one = self.rendered(("user", "<pasted_content>" + LONG + "</pasted_content>\nmine: " + LONG))
        bodies = [b.text.split("\n", 2)[2] for b in one.blocks]
        self.assertGreater(len(bodies), 2)
        own = "".join(recall.PASTED.sub(" ", b) for b in bodies)
        self.assertTrue(own.strip().startswith("mine:"))
        self.assertAlmostEqual(len(LONG), len(own), delta=200)

    def test_lines_stay_one_line_for_the_reader(self):
        self.assertEqual("a b c\nd e", text.clean("a\x1bb\u2028c\r\nd\x00e"))

    def test_quotes_match_across_wrapping_and_markup(self):
        said = "Please **never** cut\nthe answer silently, it's bad"
        self.assertTrue(recall.holds(said, "never cut the answer silently"))
        self.assertTrue(recall.holds(said, "Please never … it’s bad"))
        self.assertFalse(recall.holds(said, "always cut"))
        self.assertFalse(recall.holds(said, "silently … never cut"))
        self.assertFalse(recall.holds("", "never cut"))


if __name__ == "__main__":
    unittest.main()
