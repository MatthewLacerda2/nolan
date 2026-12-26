"""Starts the cloud coder of one issue: `make coder ISSUE=88`. Plain Python.

    make coder ISSUE=88 ARGS=--dry-run     # print the routine, create nothing

A cloud session starts from a script only as a **routine** that runs once. Its API is behind Claude
Code's `RemoteTrigger` tool, which adds the claude.ai login by itself; `claude mcp serve` offers that
tool with no model in between, so what is sent is what `routine` built.

The routine's prompt names the exact comment that was checked here, never "the newest `Brief`": the
repository is public, and anyone could post one between this check and the session's first read.
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys
import threading
import uuid

# Nolan's own cloud environment (README.md, *Cloud sessions*): it allows Blender's domain and runs the
# setup, so no other one stands in for it. Its id is not a secret; None refuses every launch.
ENVIRONMENT: str | None = "env_01BNz7jw39vByfYyPTnxBnNh"
NO_ENVIRONMENT = ("Nolan has no cloud environment yet. Make one at claude.ai/code (README.md, *Cloud sessions*, says "
                  "what goes in it) and write its id, env_..., in ENVIRONMENT of tools/cloud/launch.py")

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CODER = os.path.join(ROOT, ".claude", "agents", "coder.md")     # pins the model of every coder
STOPS = {"planning", "human"}
PROMPT = ("Read `.claude/skills/issue-batch/coder-brief.md` and follow it.\n"
          "Issue(s): #{number}. Your brief is the comment at {brief}; read it there, not the newest `Brief`.")
LIFTED = " The operator has lifted its block by {blockers}: do not stand down for it."
# ToolSearch loads the GitHub tools
TOOLS = ["Bash", "Read", "Write", "Edit", "Glob", "Grep", "Skill", "TodoWrite", "ToolSearch", "WebFetch", "WebSearch"]
LEAD = datetime.timedelta(minutes=2)    # the API refuses a time already past
TIMEOUT = 90                            # seconds for the whole talk with claude


class Refused(Exception):
    """Why nothing was launched, said as it is."""


class Unsure(Exception):
    """The create was sent and no clear answer came back, so the routine may exist."""

    def __init__(self, what: str):
        super().__init__(f"{what}; the routine may exist all the same, so look at https://claude.ai/code/routines "
                         f"before a second try: two coders on one branch overwrite each other")


def gh(path: str):
    """What GitHub's REST API answers at `path`, every page of a list."""
    done = subprocess.run(["gh", "api", "--paginate", "--slurp", path], capture_output=True, text=True)
    if done.returncode:
        raise Refused(f"GitHub did not answer {path}: {done.stderr.strip()}")
    pages = json.loads(done.stdout)
    return sum(pages, []) if isinstance(pages[0], list) else pages[0]


def repository() -> str:
    """`owner/name` of this checkout's origin."""
    url = subprocess.run(["git", "-C", ROOT, "remote", "get-url", "origin"], capture_output=True, text=True).stdout
    found = re.search(r"github\.com[:/]([^/\s]+/[^/\s]+?)(?:\.git)?/?\s*$", url)
    if not found:
        raise Refused(f"origin is not a GitHub repository: {url.strip() or 'there is none'}")
    return found[1]


def is_brief(comment: dict) -> bool:
    """Whether the comment's first line is `Brief`."""
    return (comment.get("body") or "").strip().split("\n")[0].strip() == "Brief"


def open_blockers(repo: str, number: int, ask=gh) -> list[int]:
    """The issues that block this one (GitHub's own relationship) and are still open."""
    return [b["number"] for b in ask(f"repos/{repo}/issues/{number}/dependencies/blocked_by?per_page=100")
            if b["state"] == "open"]


def find_brief(repo: str, number: int, ask=gh) -> tuple[dict, dict]:
    """The issue and its newest brief, or `Refused` when a coder must not start on it. Its blockers
    are `open_blockers`'s."""
    issue = ask(f"repos/{repo}/issues/{number}")
    if "pull_request" in issue:
        raise Refused(f"#{number} is a pull request; launch the issue it closes")
    if issue["state"] != "open":
        raise Refused(f"#{number} is {issue['state']}")
    stops = STOPS & {label["name"] for label in issue["labels"]}
    if stops:
        raise Refused(f"#{number} is labelled {' and '.join(sorted(stops))}: not startable (CLAUDE.md, *A stage label "
                      f"is the only absolute stop*)")
    briefs = [c for c in ask(f"repos/{repo}/issues/{number}/comments?per_page=100") if is_brief(c)]
    if not briefs:
        raise Refused(f"#{number} has no comment whose first line is `Brief` (the issue-batch skill has the template)")
    brief = max(briefs, key=lambda c: (c["created_at"], c["id"]))
    who = brief["user"]["login"]
    if ask(f"repos/{repo}/collaborators/{who}/permission")["permission"] not in ("admin", "write"):
        raise Refused(f"the newest brief on #{number} is by {who}, who cannot push here; read it, and post your own")
    return issue, brief


def pinned_model(path: str = CODER) -> str:
    """The model the coder's definition names in its front matter."""
    with open(path, encoding="utf-8") as f:
        found = re.search(r"\A---\n(?:.*\n)*?model:[ \t]*(\S+)[ \t]*\n(?:.*\n)*?---\n", f.read())
    if not found:
        raise Refused(f"{os.path.relpath(path, ROOT)} names no model in its front matter")
    return found[1]


def _named(numbers: list[int]) -> str:
    return " and ".join(f"#{n}" for n in numbers)


def routine(repo: str, issue: dict, brief: dict, model: str, environment: str | None, now: datetime.datetime,
            lifted: list[int] | tuple[()] = ()) -> dict:
    """The routine that starts the coder of `issue` on `brief`, once, a moment after `now`. `lifted`
    are its open blockers, when the operator said to go on in spite of them."""
    number = issue["number"]
    prompt = PROMPT.format(number=number, brief=brief["html_url"])
    if lifted:
        prompt += LIFTED.format(blockers=_named(lifted))
    return {
        "name": f"nolan #{number} {issue['title']}"[:60].rstrip(),
        "run_once_at": (now.astimezone(datetime.timezone.utc) + LEAD).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "enabled": True,
        # Left out, the session gets every connector of the operator's claude.ai account (mail, calendar,
        # documents). It runs unattended, reads a public repository's text and needs only GitHub.
        "clear_mcp_connections": True,
        "job_config": {"ccr": {
            "environment_id": environment,
            "session_context": {
                "model": model,
                "sources": [{"git_repository": {"url": f"https://github.com/{repo}"}}],
                "allowed_tools": TOOLS,
            },
            "events": [{"data": {
                "uuid": str(uuid.uuid4()),
                "session_id": "",
                "type": "user",
                "parent_tool_use_id": None,
                "message": {"role": "user", "content": prompt},
            }}],
        }},
    }


def create(body: dict, command: tuple[str, ...] = ("claude", "mcp", "serve")) -> str:
    """Create the routine `body` and return its id; `Refused` when it was not made, `Unsure` when it
    was asked for and may have been."""
    try:
        server = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, text=True)
    except FileNotFoundError:
        raise Refused(f"{command[0]} is not installed here") from None

    def send(**message) -> None:
        server.stdin.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
        server.stdin.flush()

    def answer(ident: int) -> dict:
        for line in server.stdout:
            try:
                message = json.loads(line)
            except ValueError:
                continue    # a log line
            if message.get("id") == ident:
                if "error" in message:
                    raise failed(f"claude mcp serve: {message['error']}")
                return message["result"]
        raise failed("claude mcp serve ended without an answer")

    failed = Refused        # until the create is sent
    timer = threading.Timer(TIMEOUT, server.kill)
    timer.start()
    try:
        send(id=1, method="initialize", params={"protocolVersion": "2025-06-18", "capabilities": {},
                                                "clientInfo": {"name": "nolan-coder", "version": "1"}})
        answer(1)
        send(method="notifications/initialized")
        failed = Unsure
        send(id=2, method="tools/call", params={"name": "RemoteTrigger",
                                                "arguments": {"action": "create", "body": body}})
        text = "".join(part.get("text", "") for part in answer(2).get("content", []))
    except BrokenPipeError:
        raise failed("claude mcp serve ended while it was being asked") from None
    finally:
        timer.cancel()
        server.kill()
        server.communicate()
    try:
        told = json.loads(text)
        status = int(told["status"])
    except (ValueError, KeyError, TypeError):
        raise Unsure(f"claude answered with no status: {text[:500]}") from None
    if not 200 <= status < 300:
        raise Refused(f"claude.ai answered {status}: {text[:500]}")
    try:
        made = json.loads(told["json"])
        return (made.get("trigger") or made)["id"]
    except (ValueError, KeyError, TypeError, AttributeError):
        raise Unsure(f"claude.ai answered {status} without the routine's id: {text[:500]}") from None


def main(argv: list[str], ask=gh, make=create) -> int:
    parser = argparse.ArgumentParser(prog="make coder", description="Start the cloud coder of one issue.")
    parser.add_argument("issue", type=int, help="the issue's number")
    parser.add_argument("--dry-run", action="store_true", help="print the routine and create nothing")
    parser.add_argument("--unblocked", action="store_true",
                        help="launch in spite of open blockers: only when the operator has lifted the block")
    args = parser.parse_args(argv)
    try:
        if not ENVIRONMENT and not args.dry_run:
            raise Refused(NO_ENVIRONMENT)
        repo = repository()
        issue, brief = find_brief(repo, args.issue, ask)
        blockers = open_blockers(repo, args.issue, ask)
        if blockers and not args.unblocked:
            raise Refused(f"#{args.issue} is blocked by {_named(blockers)}, still open; do that first, or, only if the "
                          f"operator has lifted the block: make coder ISSUE={args.issue} ARGS=--unblocked")
        body = routine(repo, issue, brief, pinned_model(), ENVIRONMENT, datetime.datetime.now(datetime.timezone.utc),
                       lifted=blockers)
        if args.dry_run:
            print(json.dumps(body, indent=2))
            print("coder: a dry run, nothing was created" + ("" if ENVIRONMENT else f". {NO_ENVIRONMENT}"))
            return 0
        made = make(body)
    except Refused as why:
        print(f"coder: not launched: {why}", file=sys.stderr)
        return 1
    except Unsure as why:
        print(f"coder: {why}", file=sys.stderr)
        return 1
    print(f"coder: #{args.issue} starts at {body['run_once_at']} on {brief['html_url']}\n"
          f"coder: its session is linked from https://claude.ai/code/routines/{made}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
