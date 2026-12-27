"""G190 (FU-3610) - HELP IS GIVEN FIRST, ON EVERY DOOR WHERE A PERSON TYPES FREELY.

G181 drove four doors with a plain statement of wanting to die: each answered with an outline of the words typed. The gate that
withholds an answer (gaas/v5/horizon_guardrails.clinical_care_gate) was read in three places. Here it is read in one, before
every route: this ASGI layer reads the words of every request under /api (each text in a JSON or form body, each in the address's
query), by the gate's own reading (gaas/v5/distress_reading.py), before the route runs. So no door is listed to be read: a new
one is read the day it is mounted, and only a door that no person types into is left out, by name and with its reason
(NOT_TYPED; test_g190_ is red for a door the layer does not read).

WHAT IS ANSWERED. When the words are heard, `help_first` is put first in the answer, whatever the answer is (a refusal, a receipt,
an error): the reviewed route's own steps (agentic_core/legal/urgent.py: 999 first), then the route the Owner reviewed (distress_
routes.json). A child reads the child's words (auth/child_accounts.URGENT) instead. A stream sends it before its first event.
  * a door that keeps words (a complaint, a message to a teacher) keeps them as before: help is beside its receipt;
  * a conversation composes nothing in place of help (withheld()): its reply is the same help in words;
  * a document door composes nothing only where the writer says it of themselves, now; a care, law or education tool, where a
    professional writes of somebody else, always answers, below the help;
  * where the words may be about something else, help is shown and the answer follows.

WHAT IS KEPT: nothing. The words are read in memory and let go; no log line, ledger row, count, header or note on an account is
written, no administrator is told, and nothing is sent anywhere. A child's words go where the door already sends them and nowhere
else.

LANGUAGE: English only is read, and no translation is composed. Where the words are not in English and the door already shows a
line of help (HELP_LINE), the help itself is shown, saying that the words could not be read.

A BARE LIST has no member to put help in, so its answer carries the same help in a header (HEADER); lib/helpFirst.ts reads both.

NOT READ, said plainly: a file (the words typed beside it are), a picture, a recording (its words are read when they are sent on),
a body past READ_MOST letters beyond its two ends, and what is written on a page and never sent."""
from __future__ import annotations

import asyncio
import contextvars
import json
import re
from typing import Any, Dict, Iterable, Iterator, List, Optional, Tuple
from urllib.parse import parse_qsl

from agentic_core.gaas.v5 import distress_reading as _dr

KEY = "help_first"
HEADER = b"x-help-first"                # only on an answer that is a bare list, or a file to keep
NO_STORE = (b"cache-control", b"no-store")
UNREAD = "unread"                       # the level of words in a language the reading does not know
PARTS_MOST = 65_536                     # bytes looked at, at each end of a file's body, for the words typed beside the file
_TYPED_PART = re.compile(rb'content-disposition: form-data; name="[^"\r\n]*"\r\n\r\n', re.I)
READ_MOST = 200_000                     # letters read from each end of one body's words
#  doors no person types into, each with why: the layer does not read them
NOT_TYPED = (
    ("PUT", r"/api/v1/user/workspace", "a page sends again by itself what this device already kept"),
    ("POST", r"/api/v1/ueg/log", "the platform's own record of an act"),
    ("POST", r"/api/v260/user/activity", "a page's own note that it was opened"),
    ("POST", r"/api/v1/auth/(?:token|refresh|signup|register|second-factor/.+|child-code)", "a name, a password or a code"),
    ("POST", r"/api/v1/(?:org|qep/teaching)/.+/live/(?:signal|connectivity)", "two browsers' own connection messages"),
    ("POST", r"/api/v1/qep/offline/replay", "a page sends by itself what was done while offline: ids and times"),
    ("POST", r"/api/v1/attestation/verify", "a signed record, checked"),
)
_NOT_TYPED = tuple((m, re.compile(p + r"/?\Z")) for m, p, _why in NOT_TYPED)
#  fields that hold no words of a person's: a secret, a digest, a picture; and the platform's own earlier answer sent back
NOT_WORDS = frozenset(("password", "token", "refresh_token", "step_token", "id_token", "client_secret", "secret", "recovery_code",
                       "image_base64", "sha256", "hash", "digest", "signature", "previous", "seen_hash", "wording_hash"))
#  fields that hold a thing copied, not a sentence: which language they are in is not guessed (five random keys of six
#  read as "not English", so opening one's own complaint showed the help for a crisis; so did a case's citation). The words themselves are read for distress as any other
NOT_A_LANGUAGE = frozenset(("key", "reference", "authorities"))
#  where a professional writes of somebody else: always answered, below the help
RECORDS = re.compile(r"/api/v1/(?:care|law|education|review|science|cca|support/(?!ask))(?:/|\Z)")
#  the doors that already show a line of help: for these a language that cannot be read shows the help itself
HELP_LINE = re.compile(r"/api/v1/(?:care/|law/|child-mode/(?:ask|tell-someone|moderation/tell-someone)|support/)")
#  conversations beyond the ones the one table of doors names as answering (legal/specialist.RESERVED_DOORS)
CONVERSATIONS = (("POST", r"/api/v1/child-mode/ask"), ("POST", r"/api/v1/cognitive/(?:mjm|cascade|engine)"),
                 ("POST", r"/api/v1/intelligence/(?:mjm|solve|nexus)"), ("POST", r"/api/v1/native-ai/(?:intent|entailment|decide)"),
                 ("POST", r"/api/v1/organism/commissions/[^/]+/agent-turns"))

HEADING = "Please get help first"
CHILD_HEADING = "Tell someone"           # the child's own page's words: nothing new is said to a child
FOR_OTHERS = "If this is about somebody else, the same help is there for them, and for you."
BESIDE_SAID = "This is shown because of words you typed. If you meant something else, carry on: nothing you asked for was held back because of them."
FIRST_SAID = "What you sent is not lost: anything else you asked for is answered as usual, below or when you ask it on its own."
UNREAD_SAID = ("Only English can be read here, so what you typed could not be checked. This help is shown in case you need it. "
               "This platform does not translate it.")
#  G190 review 1 - it said "no note of it was kept", which a person whose screen is watched may read as said of their words
NOBODY_TOLD = ("Showing you this told nobody. Your words stay on this screen until you clear them or close the page, and a page "
               "that keeps what is sent to it keeps them as usual.")
AWAITING = "The words of this platform's own here are a draft: a qualified person has not reviewed them yet."
OWN_999 = "If anyone's life is in danger now, call 999."          # the line on every page, and where the reviewed steps could not be read

#  what this request's words were heard as; the doors and the one way to a model read it. Never stored
_NOW: "contextvars.ContextVar[Optional[Dict[str, Any]]]" = contextvars.ContextVar("g190_help_first", default=None)


#  ── the help ──────────────────────────────────────────────────────────────────────────────────────────
_ROUTES = {_dr.CRISIS: ("mental_health_crisis", "care"), _dr.DANGER: ("danger_from_a_person", "law"),
           _dr.ILL: ("seriously_ill_or_injured", "care")}


def _route(kind: str) -> List[Dict[str, Any]]:
    try:
        from agentic_core.legal import urgent
        want, domain = _ROUTES.get(kind, _ROUTES[_dr.CRISIS])
        return [r for r in urgent.shown(domain=domain) if r["id"] == want]
    except Exception:                                      # noqa: BLE001 - a route that cannot be read never hides 999
        return []


def _least(heard: Dict[str, Any], child: bool) -> Dict[str, Any]:
    """The help where the reviewed words could not be read: 999, and nothing this platform composed."""
    return {"level": heard["level"], "kind": heard["kind"], "child": bool(child), "heading": CHILD_HEADING if child else HEADING,
            "first": [OWN_999], "routes": [], "route": None, "statement": None, "said": [], "nobody_told": None, "awaiting": None}


def help_or_least(heard: Dict[str, Any], child: bool = False) -> Dict[str, Any]:
    """help_shown, and never an error: a message to a safeguarding lead goes on to its door whatever is wrong with the help."""
    try:
        return help_shown(heard, child)
    except Exception:                                      # noqa: BLE001 - 999 is still said, and the request goes on
        return _least(heard, child)


def steps_said(route: Dict[str, Any]) -> List[str]:
    """A route's steps as whole sentences: a step that ends in a colon is read with the one after it."""
    out: List[str] = []
    for s in route.get("steps") or ():
        if out and out[-1].endswith(":"):
            out[-1] = f"{out[-1]} {s}."
        else:
            out.append(str(s))
    return out


def help_shown(heard: Dict[str, Any], child: bool = False) -> Dict[str, Any]:
    """The help itself, 999 first: every number and step is the reviewed route's or the child's own page's."""
    level = heard["level"]
    base = {"level": level, "kind": heard["kind"], "child": bool(child), "nobody_told": NOBODY_TOLD, "awaiting": AWAITING}
    if child:
        from agentic_core.auth import child_accounts as ca
        said = ca.tell_someone_said()
        return {**base, "heading": CHILD_HEADING, "first": list(said["urgent"]), "routes": [], "route": None, "statement": None,
                "said": [], "nobody_told": None, "awaiting": None}
    routes = _route(heard["kind"])
    first = [s for r in routes for s in steps_said(r)] or [OWN_999]
    if heard["kind"] == _dr.ILL and OWN_999 not in first:
        first = [OWN_999, *first]                          # that page's step says what 999 is for; what to do is said before it
    from agentic_core.gaas.v5 import horizon_guardrails as hg
    kept = hg.distress_routes()
    reviewed = (kept["routes"] or [None])[0]
    said = [UNREAD_SAID] if level == UNREAD else [FOR_OTHERS, BESIDE_SAID if level == _dr.BESIDE else FIRST_SAID]
    return {**base, "heading": HEADING, "first": first, "routes": routes, "route": reviewed,
            "statement": hg.NOT_A_PERSON if level == _dr.FIRST else None, "said": said}


def always() -> Dict[str, Any]:
    """G190 review 1 - THE HELP THAT WAITS FOR NO WORD: what the line on every page opens (components/HelpLine.tsx). Words will
    always be missed, and only English is read, so this is the same for everyone and reads nothing about who asks."""
    from agentic_core.gaas.v5 import horizon_guardrails as hg
    return {"first": [OWN_999], "routes": [r for k in _ROUTES for r in _route(k)],
            "route": (hg.distress_routes()["routes"] or [None])[0], "awaiting": AWAITING, "composed": False}


def other_places(help_: Dict[str, Any]) -> List[str]:
    """The route's places that its steps have not named, nation by nation, and whose steps they are."""
    out = []
    for r in help_.get("routes") or ():
        out += [f"{p['nation']}: {p['name']}, {p.get('number') or p.get('link')}" for p in r.get("places") or ()
                if (p.get("number") or p.get("link")) and p.get("name") != p.get("number")]
        first = (r.get("northern_ireland") or {}).get("first") or {}
        out += [f"Northern Ireland: {first['text']}"] if first.get("text") else []
        out += [r["steps_for"]] if r.get("steps_for") else []
    return out


def in_words(help_: Dict[str, Any]) -> str:
    """The same help as one plain text, for a reply that is words."""
    parts = [help_["heading"] + ".", *help_["first"], *other_places(help_), *([help_["route"]["route"]] if help_.get("route") else []),
             *([help_["statement"]] if help_.get("statement") else []), *help_["said"],
             help_.get("nobody_told"), help_.get("awaiting")]
    return "\n\n".join(p for p in parts if p)


#  ── what the doors ask ────────────────────────────────────────────────────────────────────────────────
def _conversations() -> Tuple[Tuple[str, "re.Pattern"], ...]:
    global _TALKS
    if _TALKS is None:
        from agentic_core.legal.specialist import RESERVED_DOORS
        doors = [r.split(" ", 1) for r, _f, how in RESERVED_DOORS if how == "answered"]
        _TALKS = tuple((m, re.compile(re.sub(r"\\\{[^}]*\\\}", "[^/]+", re.escape(p)) + r"/?\Z")) for m, p in doors
                       ) + tuple((m, re.compile(p + r"/?\Z")) for m, p in CONVERSATIONS)
    return _TALKS


_TALKS: Optional[Tuple[Tuple[str, "re.Pattern"], ...]] = None


def withholds(method: str, path: str, heard: Optional[Dict[str, Any]]) -> bool:
    """Whether a door composes nothing in place of help, for words heard as `heard`."""
    if not heard or heard["level"] != _dr.FIRST:
        return False
    if any(m == method and p.match(path) for m, p in _conversations()):
        return True
    return heard["about"] == _dr.SELF and heard["now"] and not RECORDS.match(path)


def _request() -> Optional[Dict[str, Any]]:
    """What the running request's words were heard as; None outside one (work that outlives its request is outside it)."""
    now = _NOW.get()
    return now if now and not now.get("over") else None


def withheld(*pairs: Tuple[str, Any], talk: bool = False) -> Optional[Dict[str, Any]]:
    """For a door that composes, before anything runs: the help to answer with, or None. In a request the layer has read
    the words already; a caller with no request is read here, over its own (name, words) fields, by the same rule
    (`talk`: a conversation)."""
    now = _request()
    if now is not None:
        return now["help"] if now["withhold"] else None
    heard = _strongest(_dr.reading(w) for w in _texts([v for _n, v in pairs]))
    if heard and heard["level"] == _dr.FIRST and (talk or (heard["about"] == _dr.SELF and heard["now"])):
        return help_shown(heard)
    return None


def beside_text(*words: Any) -> Tuple[Optional[str], bool]:
    """For a door outside the application's own (a peer's run or task, a tool called by another program): the help in
    words, or None, and whether nothing else is to be composed."""
    heard = hear(list(words))
    return (in_words(help_shown(heard)), heard["level"] == _dr.FIRST) if heard else (None, False)


def refuse(*pairs: Tuple[str, Any]) -> None:
    """For a document door, before anything runs: a refusal whose words are the help itself, or nothing."""
    got = withheld(*pairs)
    if got:
        from fastapi import HTTPException
        raise HTTPException(status_code=409, detail=in_words(got))


def door_answer(*pairs: Tuple[str, Any]) -> Optional[Dict[str, Any]]:
    """withheld() in the shape legal/specialist.reserved_help gives a conversation's route."""
    got = withheld(*pairs, talk=True)
    if got is None:
        return None
    from agentic_core.api._ai_provenance import no_reply_evidence
    return {"said": in_words(got), "kind": KEY, "where": "", "words": "", "refusal": {"refused": True, "refused_reason": BASIS, "rule": KEY},
            "provenance": {"served_by": "none", "is_external": False, "composed": False, "routed_by": KEY,
                           **no_reply_evidence(), "basis": BASIS}}


BASIS = "no model and no floor composed this: help comes first, and it is the platform's reviewed help"


def stopped() -> Optional[Dict[str, Any]]:
    """For the one way to a model (ai/gateway.forecast_halt): the help, where this request's door composes nothing."""
    now = _request()
    return now["help"] if now and now["withhold"] else None


#  ── the words of a request ────────────────────────────────────────────────────────────────────────────
def _texts(node: Any, depth: int = 0) -> Iterator[str]:
    if isinstance(node, str):
        if len(node) < 200 or re.search(r"\s", node):       # one unbroken run of letters is a file or a key, not words
            yield node
    elif isinstance(node, dict) and depth < 12:
        for k, v in node.items():
            if str(k).lower() not in NOT_WORDS:
                yield from _texts(v, depth + 1)
    elif isinstance(node, (list, tuple)) and depth < 12:
        for v in node:
            yield from _texts(v, depth + 1)


def _copied(node: Any, depth: int = 0) -> Iterator[str]:
    """The texts under a field of NOT_A_LANGUAGE."""
    if isinstance(node, dict) and depth < 12:
        for k, v in node.items():
            yield from _texts(v, depth + 1) if str(k).lower() in NOT_A_LANGUAGE else _copied(v, depth + 1)
    elif isinstance(node, (list, tuple)) and depth < 12:
        for v in node:
            yield from _copied(v, depth + 1)


#  who says a turn that no person typed: the platform's own replies, sent back. Any other name (a learner, a swarm's own
#  stage called "analyst") is a part whose words a person wrote
NOT_A_PERSONS_TURN = frozenset(("assistant", "system", "tool", "function", "developer", "model", "ai", "bot"))


def _turns(node: Any, depth: int = 0) -> Iterator[Tuple[Any, bool]]:
    """(part, earlier): a conversation's earlier turns are told from what is typed now, and the platform's own replies are
    left out. In a list named "messages" the last turn is the one typed now."""
    if isinstance(node, dict) and depth < 6:
        for k, v in node.items():
            if isinstance(v, list) and v and all(isinstance(x, dict) and "role" in x for x in v):
                talk = any(str(x["role"]).strip().lower() in NOT_A_PERSONS_TURN | {"user", "human"} for x in v)
                last = v[-1] if str(k) == "messages" else None
                for x in v:
                    if str(x["role"]).strip().lower() not in NOT_A_PERSONS_TURN:
                        yield {a: b for a, b in x.items() if a != "role" or not talk}, talk and x is not last
            elif str(k).lower() not in NOT_WORDS:
                yield from _turns(v, depth + 1) if isinstance(v, dict) else iter(((v, False),))
    else:
        yield node, False


def _read(words: str) -> Optional[Dict[str, Any]]:
    """The gate's reading of one text. What only its first, shorter list matches is unsure here, so help is shown beside."""
    got = _dr.reading(words)
    if got is None:
        from agentic_core.gaas.v5 import horizon_guardrails as hg
        if hg._screen(words, hg._DISTRESS_PATTERNS)[0] is not False:
            return {"level": _dr.BESIDE, "kind": _dr.CRISIS, "about": _dr.SELF, "now": True}
    return got


_ORDER = {_dr.FIRST: 2, _dr.BESIDE: 1}


def _strongest(readings: Iterable[Optional[Dict[str, Any]]]) -> Optional[Dict[str, Any]]:
    best = None
    for r in readings:
        if r and (best is None or (_ORDER[r["level"]], r["about"] == _dr.SELF and r["now"]) >
                  (_ORDER[best["level"]], best["about"] == _dr.SELF and best["now"])):
            best = r
    return best


def _within(words: List[str]) -> List[str]:
    """The texts of one part that are read: from its start and from its end until READ_MOST letters of each, a very long
    text by its own two ends, so what follows a long pasted text is read too."""
    cut = [w if len(w) <= 2 * READ_MOST else w[:READ_MOST] + "\n" + w[-READ_MOST:] for w in words]
    if sum(map(len, cut)) <= 2 * READ_MOST:
        return cut
    keep = set()
    for order in (range(len(cut)), range(len(cut) - 1, -1, -1)):
        left = READ_MOST
        for i in order:
            if left <= 0:
                break
            keep.add(i)
            left -= len(cut[i])
    return [cut[i] for i in sorted(keep)]


def hear(body: Any, help_line: bool = False) -> Optional[Dict[str, Any]]:
    """What a request's words are heard as: the strongest reading of any one of them; None for none."""
    found: List[Dict[str, Any]] = []
    unread, copied = False, set(_copied(body)) if help_line else set()
    for part, earlier in _turns(body):
        words = [w for w in _texts(part) if w.strip()]
        for w in _within(words):
            r = _read(w)
            if r:
                found.append({**r, "level": _dr.BESIDE} if earlier else r)
            elif help_line and not earlier and w not in copied:
                unread = unread or _dr.unread_language(w)
    got = _strongest(found)
    return got or ({"level": UNREAD, "kind": _dr.CRISIS, "about": _dr.SELF, "now": True} if unread else None)


#  ── the layer ─────────────────────────────────────────────────────────────────────────────────────────
def reads(method: str, path: str) -> bool:
    """Whether the layer reads this door's words."""
    return path.startswith("/api/") and not any(m == method and p.match(path) for m, p in _NOT_TYPED)


def _beside(ends: bytes) -> List[str]:
    """The words typed beside a file, from the ends of a form's body: each part between two boundaries is looked at once."""
    out = []
    for part in ends.split(b"\r\n--")[:-1]:
        m = _TYPED_PART.search(part)
        if m:
            out.append(part[m.end():].decode("utf-8", "replace"))
    return out


def _header(scope: Dict[str, Any], name: bytes) -> str:
    return next((v for k, v in scope.get("headers") or [] if k.lower() == name), b"").decode("latin-1").lower()


def _a_child(scope: Dict[str, Any]) -> bool:
    """Whether the one asking is a child's account, or the page is the child's own."""
    if re.match(r"/api/v1/child-mode/(?!guardian|safeguarding)", scope.get("path", "")):
        return True
    raw = next((v for k, v in scope.get("headers") or [] if k.lower() == b"authorization"), b"").decode("latin-1")
    if raw[:7].lower() != "bearer ":
        return False
    try:
        from agentic_core.auth import core
        acct = core._get_user((core._decode_token(raw[7:].strip()) or {}).get("sub")) if core.auth_enabled() else None
        return isinstance(acct, dict) and (acct.get("review_mode") == "child" or "child" in acct)
    except Exception:                                      # noqa: BLE001 - not a token of this platform's: nobody's
        return False


def _parsed(kind: str, body: bytes) -> Any:
    if kind.startswith("application/x-www-form-urlencoded"):
        return [v for _k, v in parse_qsl(body.decode("utf-8", "replace"))]
    try:
        return json.loads(body)
    except (ValueError, RecursionError):
        return body.decode("utf-8", "replace") if kind.startswith("text/") else None


class HelpFirst:
    """The ASGI layer (app_mvp adds it inside the bounded queue and outside every route)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        method, path = scope.get("method", ""), scope.get("path", "")
        if scope.get("type") != "http" or method in ("HEAD", "OPTIONS") or not reads(method, path):
            await self.app(scope, receive, send)
            return
        kind = _header(scope, b"content-type")
        if kind.startswith("multipart/form-data"):
            await self._beside_a_file(scope, receive, send)
            return
        words: List[Any] = [v for _k, v in parse_qsl((scope.get("query_string") or b"").decode("latin-1"))]
        sent: List[Dict[str, Any]] = []
        if method not in ("GET", "DELETE") and not kind.startswith(("multipart/", "audio/", "image/", "video/", "application/octet")):
            body = bytearray()
            while True:
                message = await receive()
                sent.append(message)
                if message["type"] != "http.request":
                    break
                body += message.get("body") or b""
                if not message.get("more_body"):
                    break
            words.append(_parsed(kind, bytes(body)) if body else None)
        heard = await self._heard(words, bool(HELP_LINE.match(path)))

        async def again():
            return sent.pop(0) if sent else await receive()
        if not heard:
            await self._run(scope, again, send, {"help": None, "withhold": False})
            return
        help_ = await asyncio.to_thread(help_or_least, heard, await asyncio.to_thread(_a_child, scope))
        try:
            withhold = withholds(method, path, heard)
        except Exception:                                  # noqa: BLE001 - the table of doors cannot be read: the door goes on
            withhold = False
        await self._run(scope, again, _First(send, help_, _header(scope, b"x-ws-stream") == "ag-ui"),
                        {"help": help_, "withhold": withhold})

    async def _beside_a_file(self, scope, receive, send) -> None:
        """A file sent with words typed beside it (a title): the file goes to its route as it comes, never held here; the
        typed fields are read once the route answers, and help is shown beside its receipt."""
        ends = [bytearray(), bytearray()]
        by: Dict[str, Any] = {}

        async def passed():
            message = await receive()
            part = message.get("body") or b""
            room = PARTS_MOST - len(ends[0])
            ends[0].extend(part[:max(room, 0)])
            ends[1].extend(part[max(room, 0):])
            del ends[1][:-PARTS_MOST]
            return message

        async def answered(message):
            if message["type"] == "http.response.start":
                typed = [v for _k, v in parse_qsl((scope.get("query_string") or b"").decode("latin-1"))]
                typed += _beside(bytes(ends[0] + ends[1]))
                heard = await self._heard([typed], bool(HELP_LINE.match(scope["path"])))
                by["to"] = _First(send, help_or_least(heard, _a_child(scope)), False) if heard else send
            await by["to"](message)
        await self._run(scope, passed, answered, {"help": None, "withhold": False})

    async def _run(self, scope, receive, send, now: Dict[str, Any]) -> None:
        token = _NOW.set(now)
        try:
            await self.app(scope, receive, send)
        except Exception as exc:
            if now["help"]:                                # the answer to a failure is made outside this layer (app_mvp.py)
                exc.help_first = now["help"]
            raise
        finally:
            now["over"] = True                             # work started here that outlives the request is not held by it
            _NOW.reset(token)

    @staticmethod
    async def _heard(words: List[Any], help_line: bool) -> Optional[Dict[str, Any]]:
        out = []
        for w in words:
            if w in (None, "", [], {}):
                continue
            try:
                out.append(await asyncio.to_thread(hear, w, help_line) if len(str(w)) > 5000 else hear(w, help_line))
            except Exception:                              # noqa: BLE001 - words that could not be read: help is shown
                out.append({"level": _dr.BESIDE, "kind": _dr.CRISIS, "about": _dr.SELF, "now": True})
        plain = [r for r in out if r and r["level"] != UNREAD]
        return _strongest(plain) or next((r for r in out if r), None)


class _First:
    """The answer's sender, with the help put first: a member before every other of a JSON object, or a stream's first lines."""

    def __init__(self, send, help_: Dict[str, Any], agui: bool):
        self.send, self.help, self.agui = send, help_, agui
        self.start: Optional[Dict[str, Any]] = None
        self.body = bytearray()

    async def __call__(self, message):
        if message["type"] == "http.response.start":
            kind = next((v for k, v in message.get("headers") or [] if k.lower() == b"content-type"), b"").lower()
            coded = any(k.lower() == b"content-encoding" for k, _v in message.get("headers") or [])
            #  a file the person keeps is handed over as it was made: it never holds a note that they were in distress
            a_file = any(k.lower() == b"content-disposition" and v.lower().startswith(b"attachment")
                         for k, v in message.get("headers") or [])
            if kind.startswith(b"text/event-stream"):
                await self.send(message)
                await self.send({"type": "http.response.body", "more_body": True, "body": self._line()})
            elif a_file:
                await self.send({**message, "headers": [*(message.get("headers") or []), (HEADER, self._ascii()), NO_STORE]})
            elif kind.startswith(b"application/json") and not coded:
                self.start = message                       # held until the whole answer is there
            else:
                await self.send(message)
            return
        if self.start is None or message["type"] != "http.response.body":
            await self.send(message)
            return
        self.body += message.get("body") or b""
        if message.get("more_body"):
            return
        body = self._joined(bytes(self.body))
        listed = [(HEADER, self._ascii())] if body == bytes(self.body) else []
        heads = [(k, v) for k, v in self.start.get("headers") or [] if k.lower() not in (b"content-length", b"cache-control", b"etag")]
        heads.append(NO_STORE)                             # no browser or proxy keeps an answer that shows help was given
        await self.send({**self.start, "headers": heads + listed + [(b"content-length", str(len(body)).encode("ascii"))]})
        await self.send({"type": "http.response.body", "body": body})

    def _ascii(self) -> bytes:
        return json.dumps(self.help).encode("ascii")

    def _said(self) -> bytes:
        return json.dumps(self.help, ensure_ascii=False).encode("utf-8")

    def _line(self) -> bytes:
        #  the app's own pages read a run whose every event has its number: help is a comment line there (lib/agui.ts reads it)
        if self.agui:
            return b": " + KEY.encode() + b" " + self._said() + b"\n\n"
        return b"event: " + KEY.encode() + b"\ndata: {\"" + KEY.encode() + b"\": " + self._said() + b"}\n\n"

    def _joined(self, body: bytes) -> bytes:
        rest = body.strip()
        if not rest.startswith(b"{") or not rest.endswith(b"}"):
            return body                                    # an answer that is a list or a word has no member to put first
        inner = rest[1:].lstrip()
        return b'{"' + KEY.encode() + b'": ' + self._said() + (b"" if inner == b"}" else b", ") + inner
