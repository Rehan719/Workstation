"""W507 (FU-249) — every parallel worker must own its store, or a parallel run proves nothing.

The suite runs in parallel only because each xdist worker gets its own DATA_DIR. Parallel workers over ONE
store is the documented corruption mode: two concurrent suites once produced ~40 false failures on shared
memory.json and UEG ledgers, and a green parallel run over a shared store would be meaningless rather than
merely slow. So this asserts the precondition every other test's result now depends on.

It also covers the trap the isolation was written for: conftest uses `os.environ.setdefault`, so an EXPLICIT
DATA_DIR wins — and the isolated-run recipe used for every verification run sets one. Without subdividing an
explicit root, `-n 8` would point all eight workers at the same directory while looking correctly isolated.
"""
import os

import pytest


@pytest.mark.parametrize("i", list(range(4)))   # several cases, so more than one worker is exercised
def test_each_worker_owns_its_store(i, tmp_path):
    worker = os.environ.get("PYTEST_XDIST_WORKER")
    data_dir = os.environ["DATA_DIR"]
    ueg = os.environ.get("WORKSTATION_UEG_PATH") or ""

    if not worker:
        pytest.skip("serial run — there is no worker to isolate from")

    assert f"__{worker}" in data_dir, (
        f"worker {worker} is using {data_dir}, which is not its own — a parallel run over a shared store "
        f"corrupts the stores and its result means nothing")
    assert f"__{worker}" in ueg, (
        f"worker {worker}'s UEG path is {ueg}, shared with the other workers — the chain would interleave")

    # W537 — THIS PROBE PROVES WRITABILITY, AND SAYS SO. It used to assert "another worker overwrote this
    # worker's file", which CANNOT FIRE even under the condition it names: the file is named for this worker
    # inside a directory named for this worker, so the filenames differ whether or not the directories are
    # shared and no overwrite is possible either way. The SHARING property is established by the two path
    # assertions above, which do fail on a shared root. The claim is corrected rather than replaced by a
    # cross-worker detector: that would have to race two workers against one filename, and a flaky guard is
    # worse than an honest one.
    probe = os.path.join(data_dir, f"xdist_probe_{worker}.txt")
    with open(probe, "w", encoding="utf-8") as f:
        f.write(worker)
    with open(probe, encoding="utf-8") as f:
        assert f.read() == worker, (
            "this worker's own store is not writable and readable as its own — which is a precondition for "
            "every other test's result, and is all this probe establishes: isolation itself is asserted on "
            "the PATHS above, not here")


def test_the_suite_calls_no_outside_service_and_the_quran_provider_fails_closed(monkeypatch, tmp_path):
    """Fix of int-base (2026-12-12): conftest's _the_suite_calls_no_outside_service refuses every httpx request to a
    host that is not this machine before a connection is opened. The religion routes' Qur'an provider, read cache-first,
    is the caller that went out: with nothing cached it now meets the refusal, answers None (the source-down path, never
    a generated text) and writes nothing to its cache; a socket opened anywhere in the attempt fails the test."""
    import asyncio
    import socket
    import httpx
    from agentic_core.religious_domain import api as rd
    #  every connection this machine's sockets attempt is recorded; one to another host is refused and fails the test.
    #  Loopback is let through: on Windows asyncio.run's proactor loop connects a socketpair to 127.0.0.1 for its own
    #  self-pipe (PR 481's Windows run), which reaches nothing outside
    opened, local = [], []
    real_connect = socket.socket.connect

    def connect(self, addr):
        host = addr[0] if isinstance(addr, tuple) else addr
        if isinstance(host, str) and (host in ("127.0.0.1", "::1", "localhost") or host.startswith("127.")):
            local.append(addr)
            return real_connect(self, addr)
        opened.append(addr)
        raise OSError("a socket was opened to another host")
    monkeypatch.setattr(socket.socket, "connect", connect)
    monkeypatch.setattr(rd, "_QURAN_CACHE", tmp_path)
    monkeypatch.setenv("QURAN_TEXT_FETCH", "true")      # G156 (on purpose): off, the provider is not even tried
    #  CHANGED ON PURPOSE (G184): the Owner's file answers before any provider, and nothing is asked; with no file pinned the
    #  provider is tried, as here
    asked, ask = [], rd._read_answer

    async def seen(url, *a, **k):
        asked.append(url)
        return await ask(url, *a, **k)
    monkeypatch.setattr(rd, "_read_answer", seen)
    asyncio.run(rd.fetch_ayah_arabic(1, 1))
    assert asked == [] and opened == [] and list(tmp_path.iterdir()) == [], opened
    monkeypatch.setattr(rd._pinned, "pinned", lambda: False)
    monkeypatch.setattr(rd, "_NO_TEXT_SINCE", {})
    assert asyncio.run(rd.fetch_ayah_arabic(1, 1)) is None
    assert len(asked) == 1 and asked[0].startswith(rd._QURAN_API), ("the provider was not tried", asked)
    assert list(tmp_path.iterdir()) == [] and opened == [], opened

    async def get():
        async with httpx.AsyncClient() as c:
            return await c.get(f"{rd._QURAN_API}/ayah/1:1/quran-uthmani")
    with pytest.raises(httpx.ConnectError, match="calls no outside service"):
        asyncio.run(get())
    with pytest.raises(httpx.ConnectError, match="calls no outside service"):
        httpx.get("https://api.alquran.cloud/v1/surah")
    assert opened == [], opened
    #  and nothing reached a proxy on this machine either (a proxy is loopback here, so the loopback let through above
    #  must be the event loop's own pipe and never the way out)
    import os
    import urllib.parse
    proxies = {urllib.parse.urlsplit(v).port for k, v in os.environ.items()
               if k.lower() in ("https_proxy", "http_proxy", "all_proxy") and v and urllib.parse.urlsplit(v).port}
    assert not [a for a in local if isinstance(a, tuple) and len(a) > 1 and a[1] in proxies], (local, proxies)
