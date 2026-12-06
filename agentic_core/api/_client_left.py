"""W2708 (an adviser demo's laptop dry run, 6 Dec 2026) - A MODEL CALL STOPS WHEN THE PERSON WHO ASKED HAS GONE.

On a small laptop a live Genesis journey took more than 90 s, once more than 600 s; the person moved on, and the
abandoned journey kept the server and the model busy, so the pages after it were slow. A route that asks the model
in stages now passes each call through `while_connected`: while the call runs, a watcher waits on the request's own
receive channel for the server's disconnect message, and when the connection has closed the call is CANCELLED (the
model's stream is closed with it; the orchestrator records a cancelled attempt as such and re-raises) and `ClientLeft`
is raised, so no next stage starts. (Starlette's request.is_disconnected() never saw the close through the platform's
http middleware: measured on a real server, so the watcher waits on receive itself.) A route wrapped by
`stops_when_left` answers that with an empty 499 (the client is gone; nobody reads it). A caller with no request (the
resource fabric calls the journey directly) is not watched.

`RUNNING` counts the model calls in flight through this helper on this process; GET /api/v1/genesis/status says it
(model_calls_running), so the demo autopilot can wait until it is 0 before its next stop.
"""
from __future__ import annotations

import asyncio
import functools
from typing import Any, Awaitable

RUNNING = {"n": 0}                               # model calls in flight through while_connected, on this process
BASIS = ("model calls running on this process that stop when the person who asked leaves (the Genesis journey's "
         "stages and the CV tool's call); a call of any other route is not counted")


class ClientLeft(BaseException):
    """The person who asked has gone (their connection closed). A BaseException, as a cancellation is, so no stage's
    `except Exception` takes it for a failed call and goes on to the next stage."""


GONE = "_w2708_client_left"                     # marked on the request once its disconnect has been seen


async def _disconnected(request: Any) -> bool:
    """Waits on the request's receive channel until the server says the connection closed (True); a channel that
    cannot be read answers False at once, so nothing is stopped on a guess."""
    try:
        while True:
            msg = await request.receive()
            if (msg or {}).get("type") == "http.disconnect":
                setattr(request, GONE, True)
                return True
    except asyncio.CancelledError:
        raise
    except Exception:                            # noqa: BLE001 - not known is not gone
        return False


async def while_connected(request: Any, call: Awaitable) -> Any:
    """Await one model call; when the request's connection closes meanwhile, cancel it and raise ClientLeft. With no
    request the call is simply awaited."""
    if request is None:
        return await call
    if getattr(request, GONE, False):
        if hasattr(call, "close"):
            call.close()                         # never started: nothing is asked of the model
        raise ClientLeft()
    task = asyncio.ensure_future(call)
    watch = asyncio.ensure_future(_disconnected(request))
    RUNNING["n"] += 1
    try:
        done, _ = await asyncio.wait({task, watch}, return_when=asyncio.FIRST_COMPLETED)
        if task in done:
            return task.result()
        if watch.result():
            task.cancel()
            try:
                await task
            except BaseException:                # noqa: BLE001 - its cancellation, or what it ended with
                pass
            raise ClientLeft()
        return await task                        # the channel could not be read: the call runs to its end
    finally:
        for t in (task, watch):                  # the route itself was cancelled: the call goes with it
            if not t.done():
                t.cancel()
        RUNNING["n"] -= 1


def stops_when_left(fn):
    """A route that stops when the person who asked has gone answers an empty 499 (nobody reads it)."""
    @functools.wraps(fn)
    async def _inner(*args, **kwargs):
        try:
            return await fn(*args, **kwargs)
        except ClientLeft:
            from starlette.responses import Response
            return Response(status_code=499)
    return _inner
