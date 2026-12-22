"""W3400 (G01; P6.21) - THE OWNER'S PREVIEW, from the Owner's own terminal on their own laptop:

    python -m agentic_core.preview check              whether preview may start here, and every reason it may not
    python -m agentic_core.preview seed [--fresh]     the preview store, with made-up people only (--fresh: the old one
                                                      is renamed aside with the date, never deleted)
    python -m agentic_core.preview on [--as VIEW] [--port N]
                                                      preview ON in this window only: it asks you to type PREVIEW, then
                                                      serves the whole product on http://127.0.0.1:N (default 8050),
                                                      every built held feature shown under a PREVIEW banner. VIEW is
                                                      owner (default), adult, child or public; the banner switches it
    python -m agentic_core.preview off                how preview ends (close its window or press Ctrl+C); nothing else
                                                      is to undo, because nothing else was changed

`on` refuses to start, and says why, while sign-in, self-serve sign-up, real money or outside AI is on, while an
outside sign-in provider is configured, or where this is not the Owner's own laptop or not at its keyboard (a remote
login, a container, a cloud machine: guard.refusals), and when the
preview store would be the Owner's real data (guard.store_refusal). It changes none of the Owner's switches. It needs an
interactive terminal: no script, scheduled job or web page can start it. In this window only it points every data root
at the preview store, leaves the Owner's .env and the shell's keys and file settings out, refuses every outside
connection and every program start (guard.install_outbound_block), marks every log line PREVIEW, and binds 127.0.0.1 on Python's own event loop (never uvloop, which the block cannot
see). The pages are the built ones (apps/workstation-superapp/dist): `check` and `on` say when they are missing or
older than the banner.
"""
from __future__ import annotations

import logging
import os
import re
import sys

from agentic_core import preview as _pv
from agentic_core.preview import guard, seed

PORT = 8050
WORD = "PREVIEW"
USAGE = ("usage: python -m agentic_core.preview check | seed [--fresh] | on [--as owner|adult|child|public] "
         "[--port N] | off")
OFF_SAID = ("Preview runs only while its window is open. To turn it off, close that window or press Ctrl+C in it. "
            "Nothing else is to undo: preview changed no switch and released nothing, and the normal backend never "
            "starts in preview, so it shows exactly today's view.")
SECRET_NAME = r"(?:^|_)(?:API_?KEY|KEY|SECRET|TOKEN|PASSWORD|PASSWD|PASSPHRASE|CREDENTIALS?|CLIENT_ID)(?:_|$)"
FILE_NAME = r"_(?:DIR|PATH|ROOT|FILE|FOLDER)$"
FILE_KEPT = ("PLAYWRIGHT_BROWSERS_PATH", "SSL_CERT_FILE", "SSL_CERT_DIR", "VIRTUAL_ENV")
PROXIES = ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy")


def _say(line: str, err: bool = False) -> None:
    print(line, file=sys.stderr if err else sys.stdout, flush=True)


def why_not(host: str = "127.0.0.1") -> list:
    """Every reason preview may not start here, the store's included; [] when it may."""
    out = guard.refusals(host=host)
    store = seed.default_store()
    s = guard.store_refusal(store) or seed.unmarked_refusal(store)
    if s:
        out.append(s)
    try:
        from dotenv import main as dm
        if not hasattr(dm, "_load_dotenv_disabled"):
            out.append("the installed python-dotenv cannot be told to leave the Owner's .env out; install the pinned "
                       "one first: pip install -r requirements.txt")
    except Exception:                                    # noqa: BLE001 - no dotenv: nothing loads the .env at all
        pass
    return out


def left_out(env) -> list:
    """The shell's keys, secrets and file settings taken out of this process's environment (names only)."""
    out = sorted(k for k in env if k not in FILE_KEPT and not k.upper().startswith("XDG_")
                 and (re.search(SECRET_NAME, k.upper()) or re.search(FILE_NAME, k.upper())))
    for k in out:
        env.pop(k, None)
    return out


def configure(store) -> None:
    """This process only: the Owner's .env left out, the shell's keys and file settings left out, no proxy, and every
    data root at the preview store. None of the Owner's switches is set or changed."""
    left_out(os.environ)
    for k in PROXIES:
        os.environ.pop(k, None)
    os.environ["PYTHON_DOTENV_DISABLED"] = "1"
    os.environ.update(seed.folders(store))
    os.environ["WORKSTATION_DEMO_STORE"] = "1"           # the repository's own register is never shown here
    #  review 1: uvloop connects and starts programs below Python, past the outbound block; it is never loaded here
    #  (uvicorn falls back to Python's own loop, and web.PreviewApp refuses any request served on another)
    sys.modules.setdefault("uvloop", None)


def pages_note() -> str:
    """Not a refusal: whether the pages preview serves are built, and built since the banner came (else the Owner sees
    no page, or pages without the PREVIEW banner and its switcher)."""
    dist = guard.ROOT / "apps" / "workstation-superapp" / "dist"
    if not (dist / "index.html").is_file():
        return ("the pages are not built, so 127.0.0.1 shows no page: first run `npm run build` in "
                "apps/workstation-superapp")
    try:
        built = any("preview-banner" in f.read_text(encoding="utf-8", errors="ignore")
                    for f in (dist / "assets").glob("*.js"))
    except OSError:
        built = False
    return "" if built else ("the built pages are older than preview and carry no PREVIEW banner: run `npm run build` "
                             "in apps/workstation-superapp again")


class _Marked(logging.Filter):
    def filter(self, record):                            # every log line of the preview process says PREVIEW
        if not str(record.msg).startswith("[PREVIEW] "):
            record.msg = "[PREVIEW] " + str(record.msg)
        return True


def _typed() -> bool:
    """The Owner's own act at their own terminal: an interactive terminal, and the word typed."""
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        _say("REFUSED: preview starts only at an interactive terminal, typed by the Owner. Nothing was started.", True)
        return False
    try:
        got = input(f"This turns the Owner's local preview on in this window only. Type {WORD} to go on: ")
    except EOFError:
        got = ""
    if got.strip() != WORD:
        _say("Not started: the word was not typed. Nothing was changed.", True)
        return False
    return True


def on(view: str, port: int) -> int:
    why = why_not()
    if why:
        for w in why:
            _say(f"REFUSED: {w}.", True)
        _say("Preview was not started and nothing was changed.", True)
        return 2
    if not _typed():
        return 2
    store = seed.default_store()
    taken = {k: os.environ[k] for k in PROXIES if os.environ.get(k)}     # review 1: read before configure drops them
    configure(store)
    made = seed.seed(store)
    try:
        guard.activate(view, proxies=taken)
    except guard.Refused as exc:
        for w in exc.reasons:
            _say(f"REFUSED: {w}.", True)
        return 2
    logging.getLogger().addFilter(_Marked())
    for h in logging.getLogger().handlers:
        h.addFilter(_Marked())
    try:
        import uvicorn
        from agentic_core.app_mvp import app
        from agentic_core.preview.web import wrap
        note = pages_note()
        if note:
            _say(f"NOTE: {note}.", True)
        _say(f"PREVIEW ON: http://127.0.0.1:{port} · looking as {_pv.VIEW_SAID[view]} · store {store}"
             + (f" ({', '.join(made['added'])} made)" if made["added"] else "")
             + " · nothing leaves this machine · close this window or press Ctrl+C to turn it off")
        _say(f"THE CHECKLIST (the preview's index, every hold and a link to see it): http://127.0.0.1:{port}/preview")
        uvicorn.run(wrap(app), host="127.0.0.1", port=port, reload=False, workers=1, log_level="warning",
                    loop="asyncio")                      # review 1: Python's own loop, which the block sees
    finally:
        guard.deactivate()
        _say("PREVIEW OFF. " + OFF_SAID)
    return 0


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    what = args[0] if args else ""
    rest = args[1:]
    if what == "check":
        if rest:
            _say(USAGE, True)
            return 2
        why = why_not()
        for w in why:
            _say(f"NOT READY: {w}.")
        _say("READY: preview may start here (python -m agentic_core.preview on)." if not why
             else "Preview would refuse to start here. Nothing was changed.")
        if pages_note():
            _say(f"NOTE: {pages_note()}.")
        return 0 if not why else 1
    if what == "seed":
        if rest not in ([], ["--fresh"]):
            _say(USAGE, True)
            return 2
        store = seed.default_store()
        s = guard.store_refusal(store)
        if s:
            _say(f"REFUSED: {s}. Nothing was written.", True)
            return 2
        try:
            out = seed.seed(store, fresh=rest == ["--fresh"])
        except seed.SeedStop as exc:
            _say(f"NOT SEEDED: {exc}. Nothing was changed.", True)
            return 1
        _say(f"preview store {out['store']}: " + (", ".join(out["added"]) or "already seeded")
             + (f"; the old one was renamed aside, not deleted ({out['set_aside']})" if out["set_aside"] else ""))
        return 0
    if what == "on":
        view, port = _pv.DEFAULT_VIEW, PORT
        i = 0
        while i < len(rest):
            if rest[i] == "--as" and i + 1 < len(rest) and rest[i + 1] in _pv.VIEWS:
                view = rest[i + 1]
            elif (rest[i] == "--port" and i + 1 < len(rest) and rest[i + 1].isdigit()
                  and 1024 < int(rest[i + 1]) < 65536):
                port = int(rest[i + 1])
            else:
                _say(USAGE, True)
                return 2
            i += 2
        return on(view, port)
    if what == "off":
        _say(OFF_SAID)
        return 0
    _say(USAGE, True)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
