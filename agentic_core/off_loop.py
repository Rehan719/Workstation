"""G195 review 1 (FU-3662) - LONG WORK HAS THREADS OF ITS OWN. asyncio.to_thread lends one small pool to the whole platform (five
threads on one processor), and a child telling someone, and a child's home page, are worked in it. A read that works for 17 s
under the release machine's caps, asked six times at once, would hold all of it and they would wait behind the reads. So the
long reads take one thread between them, one after another as they were on the loop, and the pulls of customers' sources two."""
from __future__ import annotations

import asyncio
import contextvars
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable

_READS = ThreadPoolExecutor(max_workers=1, thread_name_prefix="long-read")
_PULLS = ThreadPoolExecutor(max_workers=2, thread_name_prefix="source-pull")


async def _in(pool: ThreadPoolExecutor, fn: Callable[..., Any], *a: Any) -> Any:
    return await asyncio.get_running_loop().run_in_executor(pool, contextvars.copy_context().run, fn, *a)


async def long_read(fn: Callable[..., Any], *a: Any) -> Any:
    """fn worked on the long reads' one thread, with the request's own context."""
    return await _in(_READS, fn, *a)


async def source_pull(fn: Callable[..., Any], *a: Any) -> Any:
    """fn worked on one of the pulls' two threads, with the request's own context."""
    return await _in(_PULLS, fn, *a)
