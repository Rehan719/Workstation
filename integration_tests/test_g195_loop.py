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
    assert out and worked and threading.main_thread() not in worked, worked
