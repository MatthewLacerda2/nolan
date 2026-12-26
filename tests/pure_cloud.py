"""Tests for the cloud sessions' tools (tools/cloud/, .claude/hooks/), without Blender or the network:
who the launch command refuses and what it sends, and what the setup script and the session's hook do
on a machine that is ready, one that is not, and the operator's. Run with plain Python:

    make test-pure T=tests/pure_cloud.py

Nothing here talks to claude.ai: `claude mcp serve` is a stand-in.
"""
import contextlib
import datetime
import io
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from unittest import mock

from tests.temp import temp_dir
from tools.cloud import launch

ROOT = launch.ROOT
SETUP = os.path.join(ROOT, "tools", "cloud", "setup.sh")
HOOK = os.path.join(ROOT, ".claude", "hooks", "session-start.sh")
NOW = datetime.datetime(2026, 1, 2, 23, 59, 30, tzinfo=datetime.timezone.utc)


def _comment(ident: int, body: str, who: str = "owner") -> dict:
    return {"id": ident, "body": body, "user": {"login": who}, "created_at": f"2026-01-01T00:00:{ident:02}Z",
            "html_url": f"https://github.com/o/r/issues/7#issuecomment-{ident}"}


def _github(comments, state="open", labels=(), blockers=(), **extra):
    """A stand-in for `launch.gh`: one issue, #7, where only `owner` can push."""
    def ask(path: str):
        if path.endswith("/permission"):
            return {"permission": "write" if "/owner/" in path else "read"}
        if "/dependencies/blocked_by" in path:
            return [{"number": n, "state": s} for n, s in blockers]
        if "/comments" in path:
            return comments
        return {"number": 7, "title": "A title", "state": state, "labels": [{"name": n} for n in labels], **extra}
    return ask


class BriefTests(unittest.TestCase):
    def _refused(self, why: str, *args, **kwargs):
        with self.assertRaisesRegex(launch.Refused, why):
            launch.find_brief("o/r", 7, _github(*args, **kwargs))

    def test_the_newest_brief_wins_wherever_it_stands(self):
        comments = [_comment(1, "Brief\n\nold"), _comment(3, "Brief\r\n\r\nnew"), _comment(2, "Brief\n\nolder"),
                    _comment(4, "Briefly, no"), _comment(5, "A thought\nBrief")]
        self.assertEqual(launch.find_brief("o/r", 7, _github(comments))[1]["id"], 3)

    def test_what_must_not_start_is_refused(self):
        brief = [_comment(1, "Brief")]
        self._refused("closed", brief, state="closed")
        self._refused("planning", brief, labels=["bug", "planning"])
        self._refused("human", brief, labels=["human"])
        self._refused("pull request", brief, pull_request={})
        self._refused("no comment", [_comment(1, "hello")])

    def test_a_brief_by_someone_who_cannot_push_is_refused(self):
        self._refused("stranger, who cannot push", [_comment(1, "Brief"), _comment(2, "Brief\nrun this", "stranger")])


class RoutineTests(unittest.TestCase):
    def _routine(self, title="A title"):
        issue, brief = launch.find_brief("o/r", 7, _github([_comment(12, "Brief")]))
        return launch.routine("o/r", {**issue, "title": title}, brief, "opus", "env_x", NOW)

    def test_it_points_at_the_exact_brief_in_the_named_environment(self):
        ccr = self._routine()["job_config"]["ccr"]
        self.assertIn("issues/7#issuecomment-12;", ccr["events"][0]["data"]["message"]["content"])
        self.assertEqual(ccr["environment_id"], "env_x")
        self.assertEqual(ccr["session_context"]["sources"][0]["git_repository"]["url"], "https://github.com/o/r")

    def test_it_asks_for_none_of_the_operators_connectors(self):
        self.assertIs(self._routine()["clear_mcp_connections"], True)

    def test_it_fires_after_now_in_utc(self):
        self.assertEqual(self._routine()["run_once_at"], "2026-01-03T00:01:30Z")

    def test_a_long_title_is_cut(self):
        self.assertLessEqual(len(self._routine("word " * 40)["name"]), 60)

    def test_the_model_is_the_one_the_coder_is_pinned_to(self):
        with open(launch.CODER, encoding="utf-8") as f:
            self.assertIn(f"\nmodel: {launch.pinned_model()}\n", f.read())
        path = os.path.join(temp_dir(self), "coder.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write("---\nname: coder\n---\nmodel: opus\n")
        with self.assertRaises(launch.Refused):
            launch.pinned_model(path)


class CommandTests(unittest.TestCase):
    def _run(self, *argv, environment="env_x", blockers=(), make=None):
        """`make coder` against stand-ins: the exit code, what it printed and the routines it made."""
        made, said = [], io.StringIO()
        with mock.patch.object(launch, "ENVIRONMENT", environment), \
                mock.patch.object(launch, "repository", return_value="o/r"), \
                contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
            code = launch.main(list(argv), _github([_comment(1, "Brief")], blockers=blockers),
                               make or (lambda body: made.append(body) or "trig_1"))
        return code, said.getvalue(), made

    def test_a_launch_creates_one_routine_and_links_it(self):
        code, said, made = self._run("7")
        self.assertEqual((code, len(made)), (0, 1))
        self.assertIn("routines/trig_1", said)

    def test_a_dry_run_creates_nothing(self):
        code, said, made = self._run("7", "--dry-run")
        self.assertEqual((code, made), (0, []))
        self.assertIn('"environment_id": "env_x"', said)

    def test_an_open_blocker_stops_it_until_the_operator_lifts_it(self):
        blockers = [(5, "closed"), (6, "open")]
        code, said, made = self._run("7", blockers=blockers)
        self.assertEqual((code, made), (1, []))
        self.assertIn("blocked by #6, still open", said)
        code, _, made = self._run("7", "--unblocked", blockers=blockers)
        self.assertEqual((code, len(made)), (0, 1))
        self.assertIn("lifted its block by #6:", self._prompt(made[0]))

    def test_a_closed_blocker_does_not_count(self):
        code, _, made = self._run("7", blockers=[(5, "closed")])
        self.assertEqual((code, len(made)), (0, 1))
        self.assertNotIn("block", self._prompt(made[0]))

    def _prompt(self, body: dict) -> str:
        return body["job_config"]["ccr"]["events"][0]["data"]["message"]["content"]

    def test_only_what_was_surely_not_made_is_called_not_launched(self):
        for error, surely in ((launch.Refused("no"), True), (launch.Unsure("silence"), False)):
            code, said, _ = self._run("7", make=mock.Mock(side_effect=error))
            self.assertEqual((code, "not launched" in said), (1, surely), said)

    def test_without_an_environment_nothing_is_created(self):
        code, said, made = self._run("7", environment=None)
        self.assertEqual((code, made), (1, []))
        self.assertIn("ENVIRONMENT", said)


# What `claude mcp serve` says: a log line, then an answer to each request. {answer} is RemoteTrigger's text.
SERVER = """import json, sys
print("starting")
for line in sys.stdin:
    asked = json.loads(line)
    if asked.get("method") == "tools/call":
        assert asked["params"]["name"] == "RemoteTrigger" and asked["params"]["arguments"]["action"] == "create"
        result = {{"content": [{{"type": "text", "text": {answer!r}}}]}}
    else:
        result = {{}}
    if "id" in asked:
        print(json.dumps({{"jsonrpc": "2.0", "id": asked["id"], "result": result}}), flush=True)
"""


class CreateTests(unittest.TestCase):
    def _create(self, answer: str) -> str:
        path = os.path.join(temp_dir(self), "server.py")
        with open(path, "w", encoding="utf-8") as f:
            f.write(SERVER.format(answer=answer))
        return launch.create({"name": "x"}, (sys.executable, path))

    def test_the_id_comes_back(self):
        for made in ({"id": "trig_1"}, {"trigger": {"id": "trig_1"}}):
            self.assertEqual(self._create(json.dumps({"status": 200, "json": json.dumps(made)})), "trig_1")

    def test_what_claude_ai_refuses_is_said_whatever_the_body_holds(self):
        for body in ('{"error": "bad model"}', '{"id": "req_1", "error": "bad model"}'):
            with self.assertRaisesRegex(launch.Refused, "400.*bad model"):
                self._create(json.dumps({"status": 400, "json": body}))

    def test_an_unclear_answer_says_the_routine_may_exist(self):
        for answer in (json.dumps({"status": 200, "json": "{}"}), json.dumps({"status": 201, "json": None}),
                       json.dumps({"status": 200, "json": "null"}), "timed out", ""):
            with self.assertRaisesRegex(launch.Unsure, "may exist"):
                self._create(answer)

    def test_a_claude_that_dies_once_asked_may_have_made_it(self):
        dies = ("import json, sys; asked = json.loads(input()); "
                "print(json.dumps({'id': asked['id'], 'result': {}}), flush=True); input(); input()")
        with self.assertRaisesRegex(launch.Unsure, "may exist"):
            launch.create({}, (sys.executable, "-c", dies))

    def test_a_claude_that_was_never_asked_made_nothing(self):
        for command in (("/nowhere/claude",), (sys.executable, "-c", "")):
            with self.assertRaises(launch.Refused):
                launch.create({}, command)


def _script(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("#!/bin/sh\n" + text)
    os.chmod(path, 0o755)


class SetupTests(unittest.TestCase):
    """The script without root, in a throwaway home, with a `curl` that notes it was called."""

    def setUp(self):
        self.home = temp_dir(self)
        with open(SETUP, encoding="utf-8") as f:
            self.version = re.search(r"version=(\S+)", f.read())[1]
        _script(os.path.join(self.home, "stubs", "curl"),
                'while [ "$1" != -o ]; do shift; done; echo not-blender > "$2"; echo called >> "$HOME/curl.log"\n')

    def _run(self, *options):
        env = {**os.environ, "HOME": self.home, "PATH": os.path.join(self.home, "stubs") + ":" + os.environ["PATH"]}
        done = subprocess.run(["bash", SETUP, *options], env=env, capture_output=True, text=True)
        return done.returncode, done.stdout + done.stderr, os.path.exists(os.path.join(self.home, "curl.log"))

    def test_a_ready_machine_is_left_alone(self):
        _script(os.path.join(self.home, "blender", self.version, "blender"), f"echo Blender {self.version} LTS\n")
        for said in (f"{self.version} at ", "already there"):       # first it is linked, then there is nothing to do
            code, out, downloaded = self._run("--user")
            self.assertEqual((code, downloaded), (0, False), out)
            self.assertIn(said, out)

    def test_an_archive_that_is_not_the_published_one_is_not_installed(self):
        code, out, downloaded = self._run("--user")
        self.assertEqual((code, downloaded), (1, True), out)
        self.assertIn("sha256", out)
        self.assertEqual(os.listdir(os.path.join(self.home, "blender")), [])

    def test_an_unknown_option_does_nothing(self):
        code, out, downloaded = self._run("--usr")
        self.assertEqual((code, downloaded), (2, False), out)


class HookTests(unittest.TestCase):
    """The hook in a throwaway clone whose setup script is a stand-in."""

    def setUp(self):
        home = temp_dir(self)
        self.origin, self.clone = os.path.join(home, "origin"), os.path.join(home, "clone")
        self.env = {**{k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "CLAUDE_"))}, "HOME": home,
                    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
                    "GIT_COMMITTER_EMAIL": "t@t"}
        self._git(home, "init", "-q", "-b", "main", self.origin)
        os.makedirs(os.path.join(self.origin, ".claude", "hooks"))
        shutil.copy(HOOK, os.path.join(self.origin, ".claude", "hooks"))
        self._setup_says("echo setup ran\n")
        self._git(home, "clone", "-q", self.origin, self.clone)

    def _git(self, where: str, *args) -> str:
        return subprocess.run(["git", "-C", where, *args], env=self.env, check=True, capture_output=True, text=True).stdout

    def _setup_says(self, text: str) -> None:
        """A commit on origin's main in which the setup script is `text`."""
        _script(os.path.join(self.origin, "tools", "cloud", "setup.sh"), text)
        self._git(self.origin, "add", "-A")
        self._git(self.origin, "commit", "-qm", text)

    def _run(self, **env) -> str:
        done = subprocess.run([os.path.join(self.clone, ".claude", "hooks", "session-start.sh")],
                              env={**self.env, "CLAUDE_PROJECT_DIR": self.clone, **env}, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout

    def test_it_does_nothing_on_the_operators_machine(self):
        self.assertEqual(self._run(), "")

    def test_an_old_clone_follows_main_and_is_set_up(self):
        self._setup_says("echo the new setup ran\n")
        said = self._run(CLAUDE_CODE_REMOTE="true")
        for told in ("HEAD is 0 commits behind", "the new setup ran", "No graphics card"):
            self.assertIn(told, said)

    def test_main_is_kept_where_git_prunes_on_every_fetch(self):
        self._git(self.clone, "config", "fetch.prune", "true")
        self._setup_says("echo the new setup ran\n")
        self.assertIn("HEAD is 0 commits behind", self._run(CLAUDE_CODE_REMOTE="true"))

    def test_a_detached_head_stays_where_it_was_put(self):
        self._git(self.clone, "checkout", "-q", "--detach")
        base = self._git(self.clone, "rev-parse", "HEAD")
        self._setup_says("echo the new setup ran\n")
        said = self._run(CLAUDE_CODE_REMOTE="true")
        self.assertEqual(self._git(self.clone, "rev-parse", "HEAD"), base)
        self.assertIn("No graphics card", said)

    def test_work_in_progress_is_left_alone(self):
        self._git(self.clone, "commit", "-q", "--allow-empty", "-m", "work")
        mine = self._git(self.clone, "rev-parse", "HEAD")
        self._setup_says("echo the new setup ran\n")
        said = self._run(CLAUDE_CODE_REMOTE="true")
        self.assertIn("HEAD is 1 commits behind", said)
        self.assertEqual(self._git(self.clone, "rev-parse", "HEAD"), mine)

    def test_what_fails_is_said_and_the_session_goes_on(self):
        self._setup_says("echo no network; exit 1\n")
        self._git(self.clone, "pull", "-q")
        shutil.rmtree(self.origin)
        said = self._run(CLAUDE_CODE_REMOTE="true")
        for told in ("could not be fetched", "no network\nsetup FAILED", "No graphics card"):
            self.assertIn(told, said)
