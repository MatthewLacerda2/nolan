"""Renews tests/seconds.txt, the processor seconds of each test by which CI deals them out (`deal`,
tools/run_tests.py), from the logs of CI runs. Plain Python, by hand, never by CI:

    make seconds                                  # from the newest green runs on main
    make seconds RUN="52143391774 52149401244"    # from these

Worth it when the parts of a run end far apart. GitHub's machines differ, the slowest near twice as
slow as the fastest, and each part gets the one it gets: `levelled` takes that out of the seconds, for
which it needs several runs, best of different deals.
"""
import os
import re
import statistics
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from tools import run_tests  # noqa: E402

Test = tuple[str, str]      # its file, and "Class.test"

NEWEST = 5
ROUNDS = 30     # of `levelled`; it settles in fewer
RUNS = "repos/{owner}/{repo}/actions"       # gh fills in the repository of the checkout
TOOK = re.compile(r"^\S+Z took (\d+\.\d) (tests/\w+\.py) (\w+\.\w+)$", re.MULTILINE)   # after the log's own time


def gh(path: str, query: str | None = None) -> str:
    # a log holds the colours of what was run, which gh refuses to pass on by itself; here they are only read. An older gh, as a
    # cloud session's, passes them on and does not know the option
    for allow in (["--allow-escape-sequences"], []):
        done = subprocess.run(["gh", "api", *allow, f"{RUNS}/{path}", *(["--jq", query] if query else [])],
                              cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if "unknown flag" not in done.stderr:
            break
    if done.returncode:
        raise SystemExit(f"seconds: GitHub did not answer {path}: {done.stderr.strip()}")
    return done.stdout


def levelled(parts: list[dict[Test, float]]) -> dict[Test, float]:
    """The seconds of each test on a machine of middling speed, from what each part of some runs took.
    A test's seconds are its middle ones, each divided by how slow its machine was; and a machine is
    as slow as its tests took longer than that. Each is worked out from the other, in turn."""
    slow = [1.0] * len(parts)
    for _ in range(ROUNDS):
        took: dict[Test, list[float]] = {}
        for part, by in zip(parts, slow):
            for test, seconds in part.items():
                took.setdefault(test, []).append(seconds / by)
        level = {test: statistics.median(seconds) for test, seconds in took.items()}
        slow = [(sum(part.values()) / (sum(level[test] for test in part) or 1.0)) or 1.0 for part in parts]
        middle = statistics.median(slow)
        slow = [by / middle for by in slow]
    return level


def text_of(logs: list[str]) -> str:
    """The file, from the logs of every part of some runs."""
    parts = [{(file, test): float(seconds) for seconds, file, test in TOOK.findall(log)} for log in logs]
    if not any(parts):
        raise SystemExit("seconds: no `took` line in the logs of these runs; name others with RUN=")
    return run_tests.HEAD + "".join(f"{file} {test} {seconds:.1f}\n"
                                    for (file, test), seconds in sorted(levelled(parts).items()))


def logs_of(run: str) -> list[str]:
    """The log of every part, all of them green: a red one is without some tests."""
    parts = '.jobs[] | select(.name | startswith("part")) | "\\(.id) \\(.conclusion)"'
    jobs = [line.split() for line in gh(f"runs/{run}/jobs?per_page=100", parts).splitlines()]
    if not jobs or any(conclusion != "success" for _, conclusion in jobs):
        raise SystemExit(f"seconds: run {run} is not green in every part; name others with RUN=")
    return [gh(f"jobs/{job}/logs") for job, _ in jobs]


def main(*runs: str) -> None:
    runs = runs or gh(f"workflows/ci.yml/runs?branch=main&status=success&per_page={NEWEST}", ".workflow_runs[].id").split()
    text = text_of([log for run in runs for log in logs_of(run)])
    with open(os.path.join(ROOT, "tests", run_tests.SECONDS), "w", encoding="utf-8") as f:
        f.write(text)
    print(f"seconds: tests/{run_tests.SECONDS} is from {', '.join(runs)}")


if __name__ == "__main__":
    main(*sys.argv[1:])
