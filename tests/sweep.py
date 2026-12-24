"""Plans shared out over processes: `pooled(function, runs)`, and `sweep_problems(check, runs)` for the
`test_every_seed_*` tests whose plans take long.

A worker that dies (killed for want of memory, say) raises BrokenProcessPool here;
`multiprocessing.Pool` would wait for its plans for ever.
"""
from concurrent.futures import ProcessPoolExecutor

PROCESSES = 4


def pooled(function, runs: list, chunk: int = 8) -> list:
    """What `function` returns for each run, in order. It is a module's own function, so that a
    worker can import it. A worker takes `chunk` runs at a time: 1 where each takes long."""
    with ProcessPoolExecutor(PROCESSES) as pool:
        return list(pool.map(function, runs, chunksize=chunk))


def sweep_problems(check, runs: list, chunk: int = 8) -> list[tuple]:
    """(run, problem) of every run that `check` finds a problem in, in order: it returns the
    problem or None."""
    return [(run, p) for run, p in zip(runs, pooled(check, runs, chunk)) if p]
