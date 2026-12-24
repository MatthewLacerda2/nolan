"""A seed sweep shared out over processes: `sweep_problems(check, runs)`, for the
`test_every_seed_*` tests whose plans take long.

A worker that dies (killed for want of memory, say) raises BrokenProcessPool here;
`multiprocessing.Pool` would wait for its plans for ever.
"""
from concurrent.futures import ProcessPoolExecutor

PROCESSES = 4


def sweep_problems(check, runs: list, chunk: int = 8) -> list[tuple]:
    """(run, problem) of every run that `check` finds a problem in, in order. `check` is a
    module's own function, so that a worker can import it; it returns the problem or None. A
    worker takes `chunk` runs at a time: 1 where each takes long."""
    with ProcessPoolExecutor(PROCESSES) as pool:
        return [(run, p) for run, p in zip(runs, pool.map(check, runs, chunksize=chunk)) if p]
