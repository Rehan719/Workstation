"""FU-9752 - the person's own tick, for a test that drives an outside call through a stand-in."""


def ticked(monkeypatch):
    """THE OWNER'S RULING OF 27 DECEMBER 2026 (FU-9752). Asked "Should text that people type go to an outside AI only when
    they tick that request as OK to send?", the Owner said "Yes, tick each request". A test written before it, that drives
    an outside call through a stand-in, takes the person's own tick here: every POST through the test's client carries a
    fresh mark, as a page sends one for a request the person ticked, and a call made with no request round it is made as
    if inside such a request. The tick is only added to what the test already gives: every kept class, screen, limit and
    switch it holds is read as before. Returns {"on": True}; set it False to send without the tick."""
    import secrets
    from starlette.testclient import TestClient
    from agentic_core.ai import persons_mark as _pm
    says, real, send = {"on": True}, _pm._ASKED, TestClient.send
    door = type("Route", (), {"path": "/api/v1/native-ai/complete"})()
    none_round: list = []

    class _Asked:                                   # what this request carries, or, with none round the call, a ticked one
        def get(self):
            a = real.get()
            if a is None and says["on"]:
                if not none_round or none_round[-1].mark is None:
                    none_round.append(_pm.Asked({"type": "http", "method": "POST", "route": door}, "0" * 32))
                a = none_round[-1]
            return a
        set, reset = real.set, real.reset

    def _send(self, request, **kw):
        if says["on"] and request.method == "POST":
            request.headers[_pm.HEADER] = "this-request " + secrets.token_hex(32)
        return send(self, request, **kw)
    ticked.says = says
    monkeypatch.setattr(_pm, "_ASKED", _Asked())
    monkeypatch.setattr(TestClient, "send", _send)
    return says


def take_a_tick_at(monkeypatch, *doors):
    """The named doors take a tick, in this test only: the platform offers none there (outside_doors.json), and a leg that
    asks what a text can do where it DOES reach an outside model still has to reach one."""
    from agentic_core.ai import persons_mark as _pm
    now = {**_pm.doors(), **{d: {"tick": []} for d in doors}}
    assert all("stays" in _pm.doors()[d] for d in doors), "a door named here takes a tick already"
    monkeypatch.setattr(_pm, "doors", lambda: now)
