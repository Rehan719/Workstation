"""THE NAMED RENDERING FETCHED WHOLE, ON THE OWNER'S COMMAND (W1957b; the Owner's local check of 5 Dec 2026).

On a new install the search of the sourced text (sourced_search.py) finds nothing until verses are opened one by one,
because it searches only what the platform has fetched. This command, run by the Owner on the machine, fetches the named
1930 rendering of the meanings (en.pickthall, the source the translation route already uses) into the SAME cache the
routes read (api._QURAN_CACHE, one file per ayah, in the translation route's own name and shape), so the search covers
it:

    python -m agentic_core.religious_domain.sourced_search fetch-rendering

- ITS TERMS, AS RECORDED: it runs only while docs/SOURCES.json's row for the provider (alquran-cloud-terms) is current
  and records that its terms permit keeping a copy of what was fetched, and the rendering's own row
  (pickthall-translation) is current with its public-domain basis (first published 1930, its translator 1875-1936).
  Otherwise it fetches nothing and says why.
- ASKED FIRST: it says what it will fetch, from where, how politely and into where, and asks for its own name typed
  again before anything is fetched; review 2: typed at a terminal - a word piped in by another program is not the
  Owner typing it, and nothing is fetched.
- POLITE: one request for each surah (114 at most), PAUSE_S seconds apart, never two at once; a refusal for load (429),
  a server error or a connection that fails (review 1) waits and tries again, at most TRIES times, and then stops,
  keeping what it holds. An answer larger than MOST_BYTES is not read past that bound (review 1: streamed).
- RESUMABLE: an ayah already held (by this command or by the route) is kept as it is and never fetched again; a surah
  whose every ayah is held is not asked for. Run it again to go on after a stop.
- EACH AYAH VERIFIED: the source's answer must name this edition and this surah, hold exactly the surah's count of
  ayaat (the Hafs count), numbered 1..n, each a non-empty text with no Arabic script; a surah that fails any of these
  is not written at all. Each ayah written is read back and compared.
- NOTHING COMPOSED: the text is the source's, kept exactly as it is; no Arabic is written; no model is asked. Review 2:
  the source's surah answer also names the surah in Arabic script; that name is left out of what is written (the
  search and the route read the text and the edition only), and a record that would still hold any Arabic script is
  not written: its surah is refused.
- THE CREDIT KEPT: each file keeps the edition as the source names it, and every answer that shows the text carries the
  rendering's credit and register rows (api._credit, api._register_rows), as the route's do.
The source is alquran.cloud's API (https://api.alquran.cloud/v1, api._QURAN_API); the request carries no person's
words or address.
"""
from __future__ import annotations

import sys
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

import httpx

EDITION = "en.pickthall"
WORD = "fetch-rendering"
PAUSE_S = 2.0                        # between two requests to the source
WAITS_S = (15.0, 45.0, 90.0)         # after a refusal for load or a server error, before trying again
TRIES = len(WAITS_S) + 1
MOST_BYTES = 4_000_000               # one surah's answer; a larger one is not read
TERMS_ROW = "alquran-cloud-terms"
RENDERING_ROW = "pickthall-translation"
KEEP_COPY = "keep a copy of what was fetched"


class Stop(Exception):
    """The command stops: what it holds is kept."""


def terms_allow() -> Tuple[bool, str]:
    """Whether the register of sources, as recorded, allows storing the whole rendering: (allowed, why)."""
    from agentic_core.religious_domain import passages as _passages
    rows = _passages.register_rows()
    if rows is None:
        return False, "the register of sources (docs/SOURCES.json) could not be read"
    terms, rendering = rows.get(TERMS_ROW), rows.get(RENDERING_ROW)
    if not terms or terms.get("status") != "current":
        return False, f"the provider's row {TERMS_ROW} is not held as current"
    if not any(str(p).startswith(KEEP_COPY) for p in terms.get("permits") or []):
        return False, f"the provider's row {TERMS_ROW} does not record that its terms permit keeping a copy"
    if not rendering or rendering.get("status") != "current":
        return False, f"the rendering's row {RENDERING_ROW} is not held as current"
    if "public domain" not in str(rendering.get("licence_basis") or ""):
        return False, f"the rendering's row {RENDERING_ROW} does not record a public-domain basis"
    return True, (f"{TERMS_ROW} permits keeping a copy of what was fetched; {RENDERING_ROW} records the rendering as "
                  f"public domain")


def _name(s: int, a: int) -> str:
    return f"translation_{s}_{a}_{EDITION}"


def held(s: int, a: int) -> bool:
    """Whether the cache holds this ayah of the rendering as the search reads it (this edition, a text)."""
    from agentic_core.religious_domain import api as _rd
    d = _rd._cache_read(_name(s, a))
    inner = ((d or {}).get("data") or {}).get("data") if isinstance(d, dict) else None
    return (isinstance(inner, dict) and (inner.get("edition") or {}).get("identifier") == EDITION
            and isinstance(inner.get("text"), str) and bool(inner["text"].strip()))


def _arabic(text: str) -> bool:
    from agentic_core.ai import quran_arabic_gate as _qag
    return any(_qag.is_arabic(c) for c in _qag.readable(text))


def _json(v: Any) -> str:
    import json
    return json.dumps(v, ensure_ascii=False, sort_keys=True)


def typed_at_a_terminal() -> bool:
    """Review 2: whether the word is answered at a terminal (a person typing), not piped in by another program."""
    try:
        return bool(sys.stdin is not None and sys.stdin.isatty())
    except (AttributeError, ValueError, OSError):
        return False


def verified(s: int, doc: Any) -> Tuple[Optional[List[Dict[str, Any]]], str]:
    """The surah's ayaat as the source gave them, each checked, or (None, why) and nothing of the surah is written."""
    from agentic_core.religious_domain import api as _rd
    data = doc.get("data") if isinstance(doc, dict) else None
    if not isinstance(data, dict) or doc.get("code") != 200:
        return None, "the source's answer is not a surah"
    if (data.get("edition") or {}).get("identifier") != EDITION:
        return None, "the source answered another edition"
    if data.get("number") != s:
        return None, "the source answered another surah"
    ayahs = data.get("ayahs")
    if not isinstance(ayahs, list) or len(ayahs) != _rd._AYAH_COUNTS[s]:
        return None, "the source's ayaat are not the surah's count"
    for i, x in enumerate(ayahs, 1):
        if not isinstance(x, dict) or x.get("numberInSurah") != i:
            return None, f"ayah {i} is not numbered {i}"
        t = x.get("text")
        if not isinstance(t, str) or not t.strip():
            return None, f"ayah {i} holds no text"
        if _arabic(t):
            return None, f"ayah {i} holds Arabic script, which this rendering's text does not"
    return ayahs, ""


def _record(data: Dict[str, Any], x: Dict[str, Any]) -> Dict[str, Any]:
    """One ayah in the translation route's own shape (the source's ayah answer): the text as the source gave it, the
    edition as the source names it (the credit kept), its surah and its number. Review 2: the surah's fields that hold
    Arabic script (the source names each surah in Arabic) are left out: this command writes no Arabic."""
    surah = {k: v for k, v in data.items() if k not in ("ayahs", "edition") and not _arabic(_json(v))}
    return {"code": 200, "status": "OK", "data": {"number": x.get("number"), "text": x["text"],
                                                  "edition": data["edition"], "surah": surah,
                                                  "numberInSurah": x["numberInSurah"]}}


def get_surah(s: int, client: Any = None) -> Tuple[int, Any]:
    """One request to the source: (status, the JSON answer or None). A larger answer than MOST_BYTES is not read past
    the bound (review 1: it was read whole before it was measured)."""
    import json
    from agentic_core.religious_domain import api as _rd
    own = client is None
    c = client or httpx.Client(timeout=20.0)
    try:
        with c.stream("GET", f"{_rd._QURAN_API}/surah/{s}/{EDITION}") as r:
            body = bytearray()
            for chunk in r.iter_bytes():
                body += chunk
                if len(body) > MOST_BYTES:
                    return r.status_code, None
        try:
            return r.status_code, json.loads(bytes(body).decode("utf-8"))
        except ValueError:
            return r.status_code, None
    finally:
        if own:
            c.close()


def held_total() -> int:
    """How many ayaat of the rendering the cache holds now, as the search reads them (review 1: said whole on a stop)."""
    from agentic_core.religious_domain import api as _rd
    return sum(1 for s in range(1, 115) for a in range(1, _rd._AYAH_COUNTS[s] + 1) if held(s, a))


def fetch(get: Callable[[int], Tuple[int, Any]] = None, pause: float = PAUSE_S,
          sleep: Callable[[float], None] = time.sleep, say: Callable[[str], None] = print) -> Dict[str, Any]:
    """Every surah of the rendering not yet held whole, one request at a time; returns what was done. Raises Stop when
    the source keeps refusing (what is held is kept)."""
    from agentic_core.religious_domain import api as _rd
    allowed, why = terms_allow()
    if not allowed:
        raise Stop(f"nothing was fetched: {why}")
    out = {"asked": 0, "written": 0, "kept": 0, "refused": []}
    with httpx.Client(timeout=20.0) as client:
        ask = get or (lambda s: get_surah(s, client))
        for s in range(1, 115):
            count = _rd._AYAH_COUNTS[s]
            missing = [a for a in range(1, count + 1) if not held(s, a)]
            out["kept"] += count - len(missing)
            if not missing:
                continue
            if out["asked"]:
                sleep(pause)
            for t in range(TRIES):
                out["asked"] += 1
                try:
                    status, doc = ask(s)
                except httpx.TransportError:        # review 1 - a connection that fails is waited on and tried again
                    status, doc = 0, None
                if status in (0, 429) or status >= 500:
                    if t + 1 < TRIES:
                        say(f"surah {s}: the source " + ("could not be reached" if status == 0 else f"answered {status}")
                            + f"; waiting {WAITS_S[t]:.0f} s before trying again")
                        sleep(WAITS_S[t])
                        continue
                    said = "could not be reached" if status == 0 else f"answered {status}"
                    raise Stop(f"stopped at surah {s}: the source {said} {TRIES} times. What is held is kept "
                               f"({held_total():,} of 6,236 ayaat); run the command again to go on.")
                break
            ayahs, bad = verified(s, doc) if status == 200 else (None, f"the source answered {status}")
            if ayahs is None:
                out["refused"].append({"surah": s, "why": bad})
                say(f"surah {s}: not written ({bad})")
                continue
            recs = {x["numberInSurah"]: _record(doc["data"], x) for x in ayahs if x["numberInSurah"] in missing}
            if any(_arabic(_json(r)) for r in recs.values()):         # review 2 - no Arabic script is written
                out["refused"].append({"surah": s, "why": "the source's answer would write Arabic script"})
                say(f"surah {s}: not written (the source's answer would write Arabic script)")
                continue
            for a, rec in sorted(recs.items()):
                _rd._cache_write(_name(s, a), rec)
                back = _rd._cache_read(_name(s, a))
                if not (isinstance(back, dict) and back.get("data") == rec):
                    raise Stop(f"stopped at {s}:{a}: the ayah written could not be read back as written. What is held "
                               f"is kept; run the command again to go on.")
                out["written"] += 1
            say(f"surah {s}: {len(missing)} ayaat written")
    return out


def main(argv=None) -> int:
    from agentic_core.religious_domain import api as _rd
    args = list(sys.argv[1:] if argv is None else argv)
    if args != [WORD]:
        print(f"usage: python -m agentic_core.religious_domain.sourced_search {WORD} (fetches the named 1930 rendering, "
              f"{EDITION}, whole into the platform's cache of the source; asks for {WORD} typed again first)",
              file=sys.stderr)
        return 2
    allowed, why = terms_allow()
    if not allowed:
        print(f"Not fetched: {why}. Nothing was fetched or written.", file=sys.stderr)
        return 1
    if not typed_at_a_terminal():               # review 2 - the word is the Owner's, typed, never piped in
        print(f"Not fetched: {WORD} is typed again at a terminal, by the Owner; it cannot be piped in. Nothing was "
              f"fetched or written.", file=sys.stderr)
        return 1
    held_now = held_total()
    try:
        typed = input(f"This fetches the 1930 rendering of the meanings ({EDITION}) from alquran.cloud, one surah at a "
                      f"time ({PAUSE_S:.0f} s apart, at most 114 requests), into this platform's cache of the source "
                      f"({_rd._QURAN_CACHE}). {held_now:,} of 6,236 ayaat are held now and are kept as they are. The "
                      f"register of sources, as recorded: {why}. Credit: {_rd._credit(EDITION)}. Type {WORD} again to "
                      f"go on: ")
    except (EOFError, KeyboardInterrupt):
        print(f"Not fetched: {WORD} was not typed again.", file=sys.stderr)
        return 1
    if typed != WORD:
        print(f"Not fetched: {WORD} was not typed again.", file=sys.stderr)
        return 1
    try:
        out = fetch()
    except Stop as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except httpx.HTTPError as exc:
        print(f"Stopped: the source could not be reached ({exc.__class__.__name__}). What is held is kept; run the "
              f"command again to go on.", file=sys.stderr)
        return 1
    print(f"{out['written']} ayaat written, {out['kept']} already held and kept, in {out['asked']} request(s). The "
          f"search now reads {out['written'] + out['kept']:,} of 6,236 ayaat of {EDITION}. Credit: "
          f"{_rd._credit(EDITION)}.")
    for r in out["refused"]:
        print(f"surah {r['surah']} was not written: {r['why']}; run the command again to try it once more.")
    return 1 if out["refused"] else 0
