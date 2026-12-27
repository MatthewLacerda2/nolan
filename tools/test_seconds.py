"""Renews tests/seconds.txt, the processor seconds of each test by which CI deals them out (`deal`,
tools/run_tests.py), from the logs of CI runs. Plain Python, by hand, never by CI:

    make seconds                                  # from the newest green runs on main
    make seconds RUN="52143391774 52149401244"    # from these

Worth it when the parts of a run end far apart. GitHub's machines differ, some half as fast again
as others, so a test gets the middle one of its seconds in several runs.
"""
import os
import re
import statistics
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from tools import run_tests  # noqa: E402

NEWEST = 5
RUNS = "repos/{owner}/{repo}/actions"       # gh fills in the repository of the checkout
TOOK = re.compile(r"^\S+Z took (\d+\.\d) (tests/\w+\.py) (\w+\.\w+)$", re.MULTILINE)   # after the log's own time


def gh(path: str, query: str | None = None) -> str:
    done = subprocess.run(["gh", "api", f"{RUNS}/{path}", *(["--jq", query] if query else [])], cwd=ROOT,
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    if done.returncode:
        raise SystemExit(f"seconds: GitHub did not answer {path}: {done.stderr.strip()}")
    return done.stdout


def text_of(runs: list[list[str]]) -> str:
    """The file, from the logs of every part of each run."""
    took: dict[tuple[str, str], list[float]] = {}
    for logs in runs:
        for seconds, file, test in TOOK.findall("\n".join(logs)):
            took.setdefault((file, test), []).append(float(seconds))
    if not took:
        raise SystemExit("seconds: no `took` line in the logs of these runs; name others with RUN=")
    return run_tests.HEAD + "".join(f"{file} {test} {statistics.median_low(seconds):.1f}\n"
                                    for (file, test), seconds in sorted(took.items()))


def logs_of(run: str) -> list[str]:
    """The log of every part, all of them green: a red one is without some tests."""
    parts = '.jobs[] | select(.name | startswith("part")) | "\\(.id) \\(.conclusion)"'
    jobs = [line.split() for line in gh(f"runs/{run}/jobs?per_page=100", parts).splitlines()]
    if not jobs or any(conclusion != "success" for _, conclusion in jobs):
        raise SystemExit(f"seconds: run {run} is not green in every part; name others with RUN=")
    return [gh(f"jobs/{job}/logs") for job, _ in jobs]


def main(*runs: str) -> None:
    runs = runs or gh(f"workflows/ci.yml/runs?branch=main&status=success&per_page={NEWEST}", ".workflow_runs[].id").split()
    text = text_of([logs_of(run) for run in runs])
    with open(os.path.join(ROOT, "tests", run_tests.SECONDS), "w", encoding="utf-8") as f:
        f.write(text)
    print(f"seconds: tests/{run_tests.SECONDS} is from {', '.join(runs)}")


if __name__ == "__main__":
    main(*sys.argv[1:])
