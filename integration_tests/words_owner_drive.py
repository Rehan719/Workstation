"""G186 (FU-3517) - the owner drive: made-up people ask at the same moment through routes that name no owner, and what the
interaction log and the AI memory store then hold is read back: whose name each kept question is under.

Run only by test_g186_words_owner.py (and by hand), in a process of its own, on a fresh data root, as the marks drive is
(bundle_marks_drive.py, whose start() it uses): sign-in on in this process only, no outward connection.

    python integration_tests/words_owner_drive.py OUT.json"""
from __future__ import annotations

import asyncio
import concurrent.futures
import json
import os
import pathlib
import sqlite3
import sys
import threading

from fastapi import BackgroundTasks

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bundle_marks_drive as M  # noqa: E402

TIMES = 6


def routes(app, held, seen):
    """Routes as a round might add them tomorrow: each hands the gateway the person's words and names no owner."""
    from fastapi import FastAPI
    from fastapi.responses import StreamingResponse
    from agentic_core.ai import words_owner
    from agentic_core.ai.gateway import gateway
    from agentic_core.api._ai_provenance import ai_text
    probe = FastAPI()
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=2)

    async def ask(words, how):
        await asyncio.sleep(0.005)
        return await gateway.query_meta(f"{how}: {words}", agent=f"g186_{how}", augment=False)

    @probe.post("/query_meta")
    async def _q(b: dict):
        return {"o": (await ask(b["w"], "query_meta"))["served_by"]}

    @probe.post("/query")
    async def _q2(b: dict):
        return {"o": await gateway.query(f"query: {b['w']}", agent="g186_query")}

    @probe.post("/ai_text")
    async def _q3(b: dict):
        return {"o": (await ai_text(f"ai_text: {b['w']}", agent="g186_ai_text", user_text=b["w"]))[0]}

    @probe.post("/stream")
    async def _s(b: dict):
        async def out():
            async for ev in gateway.stream_meta(f"stream: {b['w']}", agent="g186_stream"):
                await asyncio.sleep(0.001)
                yield json.dumps(ev.get("token", "")) + "\n"
        return StreamingResponse(out())

    @probe.post("/background")
    async def _b(b: dict, tasks: BackgroundTasks):
        tasks.add_task(ask, b["w"], "background")
        return {}

    @probe.post("/task")
    async def _t(b: dict):
        held.append(asyncio.get_running_loop().create_task(ask(b["w"], "task")))      # outlives the answer
        return {}

    @probe.post("/worker")
    def _w(b: dict):                                                 # a sync route: the server's own worker thread
        return {"o": asyncio.run(ask(b["w"], "worker"))["served_by"]}

    @probe.post("/to_thread")
    async def _tt(b: dict):
        return {"o": (await asyncio.to_thread(lambda: asyncio.run(ask(b["w"], "to_thread"))))["served_by"]}

    @probe.post("/pool")
    async def _p(b: dict):                                           # a pool's thread carries no request at all
        fut = pool.submit(lambda: asyncio.run(ask(b["w"], "pool")))
        return {"o": (await asyncio.wrap_future(fut))["served_by"]}

    @probe.post("/named")
    async def _n(b: dict):                                           # a caller that names someone else
        return {"o": (await gateway.query_meta(f"named: {b['w']}", agent="g186_named", owner_id=b["as"],
                                               augment=False))["served_by"]}

    @probe.post("/job")
    async def _j(b: dict):                                           # a beat run in this person's request runs a job
        from agentic_core.organism import jobs

        async def runner(job, check):
            await ask("the platform's own words", "job")
            return {}
        real, jobs.RUNNERS["ops.observe"] = jobs.RUNNERS["ops.observe"], runner
        try:
            #  120 s: 180 questions are asked at once, and on a busy machine 20 s ended each job before it asked
            await jobs.run({"id": "job-made-up", "kind": "ops.observe", "limits": {"seconds": 120}, "payload": None,   # as the client's own
                            "commission_id": None, "lease": None})
        except Exception as exc:                                     # noqa: BLE001 - it holds no lease; it ran
            seen["job"] = type(exc).__name__
        finally:
            jobs.RUNNERS["ops.observe"] = real
        return {"o": (await ask(b["w"], "after_the_job"))["served_by"]}

    @probe.post("/beat")
    async def _hb(b: dict):                                          # the real beat, read as it begins
        from agentic_core.organism import heartbeat as hb

        class Stop(Exception):
            pass

        def first():
            seen["beat"] = list(words_owner.of("somebody"))[:2] + [words_owner.work()]
            raise Stop
        real, hb.circadian_phase = hb.circadian_phase, first
        try:
            await hb.heartbeat.beat()
        except Stop:
            pass
        finally:
            hb.circadian_phase = real
        return {}

    @probe.post("/slow")
    async def _sl(b: dict):                                          # an answer still being written when its asker is erased
        async def later():
            await held[0]["go"].wait()
            await ask(b["w"], "slow")
        held.append(asyncio.get_running_loop().create_task(later()))
        return {}
    from starlette.routing import Mount
    app.router.routes.insert(0, Mount("/g186", app=probe))         # before the pages' own catch-all


def main(to):
    data = pathlib.Path(os.environ["DATA_DIR"])
    if any(data.iterdir()):
        raise SystemExit("the drive runs on a fresh data root alone")
    held, seen, out = [{}], {}, {}
    d = M.start(data)
    app = d.app
    routes(app, held, seen)
    import httpx
    whos = ("alice", "bobby", "carol")
    ways = ("query_meta", "query", "ai_text", "stream", "background", "task", "worker", "to_thread", "pool", "job")

    async def together():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver", timeout=120) as c:
            async def one(who, way, n, **more):
                r = await c.post(f"/g186/{way}", headers=d.H.get(who) or {}, json={"w": f"{M.MARK.get(who, 'zqnobodyzq')} {n}",
                                                                                 **more})
                return r.status_code
            got = await asyncio.gather(*[one(w, way, n) for n in range(TIMES) for way in ways for w in whos])
            got += await asyncio.gather(one("alice", "named", 0, **{"as": d.names["bobby"]}), one("adama", "beat", 0),
                                        *[one("nobody", way, 0) for way in ways if way != "job"])
            held[0]["go"] = asyncio.Event()
            got.append(await one("david", "slow", 0))
            #  an account of the same name made after the asker's was removed is not the asker
            got.append(await one("carol", "slow", 1))
            await asyncio.gather(*[t for t in held[1:-2]])
            return got
    out["codes"] = sorted(set(d.c.portal.call(together)))
    out["erased"] = M.erase(d.names["david"])
    from agentic_core.auth import core
    users = core._load_users()
    users[d.names["carol"]] = {**users[d.names["carol"]], "user_id": "another-account"}
    core._save_users(users)

    async def go():
        held[0]["go"].set()
        await asyncio.gather(*held[-2:])
    d.c.portal.call(go)
    con = sqlite3.connect(str(data / "interactions.db"))
    who = {v: k for k, v in d.names.items()}
    out["rows"] = [[a, next((p for p, m in {**M.MARK, "nobody": "zqnobodyzq"}.items() if m in (q or "")), None),
                    who.get(o, o), b, (q or "").startswith("[NOT KEPT"), "zq" in (r or "")]
                   for a, q, r, o, b in con.execute("SELECT agent, user_query, ai_response, owner_id, owner_basis FROM logs")]
    con.close()
    mem = json.loads((data / "memory.json").read_text(encoding="utf-8"))
    out["memory"] = [[m["metadata"].get("agent"), next((p for p, k in {**M.MARK, "nobody": "zqnobodyzq"}.items()
                                                        if k in m["text"]), None),
                      who.get(m["metadata"].get("owner_id"), m["metadata"].get("owner_id"))] for m in mem]
    from agentic_core.ai.memory import VectorMemory
    vm = VectorMemory()
    out["recalled"] = vm.query_memory("made question query zqalicezq words", k=5, owner_id=d.names["alice"])
    out["seen"], out["threads"] = seen, threading.active_count()
    pathlib.Path(to).write_text(json.dumps(out, indent=1, sort_keys=True), encoding="utf-8", newline="\n")
    os._exit(0)


if __name__ == "__main__":
    main(sys.argv[1])
