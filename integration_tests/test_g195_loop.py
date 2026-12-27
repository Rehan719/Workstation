"""G195 (FU-3662) - the reads that work longest are worked off the server's own loop, so that nobody waits behind one."""
import asyncio
import threading

import pytest

from agentic_core import plan_followups
from agentic_core.api import method, registers


@pytest.mark.parametrize("what", ["sources", "coverage", "forecast", "appraise"])
def test_g195_fu3662_the_long_reads_are_worked_off_the_loop(monkeypatch, what):
    worked = []

    def note(real):
        def f(*a, **k):
            worked.append(threading.current_thread())
            return real(*a, **k)
        return f
    if what in ("sources", "coverage"):
        script = registers._script

        def loaded(name):
            mod = script(name)
            mod.check = note(mod.check)
            return mod
        monkeypatch.setattr(registers, "_script", loaded)
        ask = getattr(registers, what)
    else:
        name = {"forecast": "forecast", "appraise": "plan_items"}[what]
        monkeypatch.setattr(plan_followups, name, note(getattr(plan_followups, name)))
        ask = {"forecast": lambda: method.method_forecast(user=None), "appraise": lambda: method.appraise(None, True, None)}[what]
    out = asyncio.run(asyncio.wait_for(ask(), 300))
    #  review 1: nor in the pool a child telling someone is worked in, which a few of these at once would fill
    assert out and worked and all(t.name.startswith("long-read") for t in worked), worked


def test_g195r1_a_child_telling_someone_never_waits_behind_the_long_reads_or_the_pulls():
    from agentic_core import off_loop
    from agentic_core.api import child_mode

    async def go():
        gate = threading.Event()
        held = [asyncio.create_task(f(gate.wait, 30)) for f in (off_loop.long_read, off_loop.source_pull) for _ in range(40)]
        try:
            await asyncio.sleep(0.05)
            assert await asyncio.wait_for(child_mode._off(lambda: "told"), 5) == "told"
        finally:
            gate.set()
        assert all(await asyncio.gather(*held))
    asyncio.run(go())
