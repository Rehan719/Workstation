"""G159, third review (P16.21, P16.22, P16.25) - THE MARKS DRIVE: made-up people write through the platform's own routes, each
value carrying a mark that says whose it is; then each person's and each business's bundle is made and every byte of it is
read for a mark that is not theirs.

Run only by test_g159_bundle.py (and by hand), in a process of its own, on a fresh data root: it refuses a root that is not
fresh. Sign-in is on and the holds are answered as for a review account IN THIS PROCESS ONLY; the tree sets no switch and no
hold. Every outward connection is refused.

    python integration_tests/bundle_marks_drive.py OUT.json [ONLY: a pattern of the routes to call]

HOW IT WRITES. Each POST, PUT and PATCH route of the application's own schema is called by each person with a body made from
the route's schema, the mark in every free text; a refusal that names what it wants is answered once with that. What a route
takes that no schema says (an id) is taken from what the person was answered before. Then the organisation's channels are
written by hand-made calls. What no route here wrote is listed in OUT ("unwritten"), never passed over."""
from __future__ import annotations

import inspect
import json
import os
import pathlib
import re
import socket
import sys
import time
import uuid
import zipfile

os.environ.setdefault("GATEWAY_RPM", "6000")                          # as the suite's own conftest sets it
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
PEOPLE = ("alice", "bobby", "carol", "david", "paren", "kiddo", "adama")
MARK = {p: f"zq{p}zq" for p in PEOPLE}
#  never called by the drive: they end the drive's own people, sign-in or processes, or make a bundle
SKIP = re.compile(r"/auth/(?!record)|/bundles/|/stop\b|/heartbeat|/set-password|/kept|delete|erase|/learner/\{uid\}|stream|"
                  r"/live/|/admin/accounts|/suspend|/ats/|/ops/recover|/lab|/circuits|/loop|/ivva/start|/moderation/cases|"
                  r"/baseline|/config/reset|/config/repair|/withdraw|/leave|/archive|/revoke|/retire|/centre/stop|/exit|"
                  r"/feature/|/theme|/limits|/hand-over|/child-code|/sign-out")


def no_connect() -> None:
    real, pair, on = socket.socket.connect, socket.socketpair, []

    def _pair(*a, **k):
        on.append(1)
        try:
            return pair(*a, **k)
        finally:
            on.pop()

    def refuse(self, *a, **k):
        if on:
            return real(self, *a, **k)
        raise OSError("the drive connects to nothing")
    socket.socket.connect = refuse
    socket.socket.connect_ex = refuse
    socket.create_connection = lambda *a, **k: refuse(None)
    socket.socketpair = _pair


class Drive:
    loud = False
    #  bodies of the routes whose refusal a body made from the schema alone does not pass, kept from the capture scripts
    #  (scripts/round_tools/captures) and the rounds' own tests; "$name" is a value the drive knows by that name
    bodies = json.loads((pathlib.Path(__file__).with_name("bundle_marks_bodies.json")).read_text(encoding="utf-8"))

    def __init__(self, client, app):
        self.c, self.app, self.doc = client, app, app.openapi()
        self.H, self.ids, self.pool, self.status, self.biz = {}, {}, {}, {}, {}
        self.done = set()                                           # a route once answered stays answered, whatever its next call gets
        self.ends = {r.path: r.endpoint for r in app.routes if hasattr(r, "endpoint")}

    # ── a body from the route's own schema ──
    def value(self, sch, name, who, depth=0, some=False):
        if "$ref" in sch:
            return self.value(self.doc["components"]["schemas"][sch["$ref"].rsplit("/", 1)[1]], name, who, depth, some)
        for k in ("anyOf", "oneOf", "allOf"):
            if sch.get(k):
                return self.value(next((s for s in sch[k] if s.get("type") != "null"), sch[k][0]), name, who, depth, some)
        if "const" in sch:
            return sch["const"]
        if sch.get("enum"):
            return sch["enum"][0]
        t = sch.get("type")
        if t == "object" or "properties" in sch:
            props, need = sch.get("properties") or {}, set(sch.get("required") or ())
            if not props:
                return {"note": self.word(who, name)} if depth else {}
            return {k: self.value(v, k, who, depth + 1, some) for k, v in props.items()
                    if depth < 5 and (k in need or not some)}
        if t == "array":
            return [self.value(sch.get("items") or {}, name, who, depth + 1, some)][:1] if depth < 5 else []
        if t in ("integer", "number"):
            return max(sch.get("minimum", 1), min(3, sch.get("maximum", 3)))
        if t == "boolean":
            return sch.get("default", True)
        got = self.known(name, who)
        if got is not None:
            return got
        if sch.get("default") not in (None, "") and some:
            return sch["default"]
        w = self.word(who, name)
        return w[:sch["maxLength"]] if sch.get("maxLength") else w

    @staticmethod
    def word(who, name):
        return f"{MARK[who]} made-up {str(name).replace('_', ' ')}"[:200]

    def known(self, name, who):
        """What a field's name says it takes: a date, a currency, an id this person was answered."""
        n = str(name)
        if n in ("to_vsb", "payer_vsb", "provider_vsb", "other"):   # the other side of a dealing: the other business
            return self.biz["alice" if who == "bobby" else "bobby"]
        if "vsb" in n or n in ("entity", "entity_id", "concerns_entity", "merchant"):
            return self.biz.get(who) or "vsb-0000000000"
        if n in ("uid", "username", "learner", "user_id"):
            return self.names[who]
        if n == "child":
            return self.names["kiddo"]
        if n.endswith("_id") and self.ids[who].get(n):
            return self.ids[who][n][-1]
        if n.endswith("_id"):                                       # what this person was answered where such things are made
            stem = n[:-3][:max(3, len(n) - 4)]
            got = next((v[-1] for k, v in self.pool[who].items() if k.rsplit("/", 1)[-1].startswith(stem)), None)
            if got or n == "project_id":
                return got or self.biz.get(who)
        if n.endswith(("_at", "_on", "date", "_from", "_until", "due", "starts", "ends")):
            return "2027-01-20T10:00:00Z" if n.endswith(("_at", "starts", "ends")) else "2027-01-20"
        if n == "currency":
            return "GBP"
        if n in ("language", "lang", "locale"):
            return "en"
        if n == "idempotency_key":
            self.n = getattr(self, "n", 0) + 1
            return f"marks-{who}-{self.n}"
        return None

    def taken(self, v, who, name=""):
        """A kept body as this person would send it: its ids and dates theirs, its free text carrying their mark."""
        if isinstance(v, dict):
            return {k: self.taken(x, who, k) for k, x in v.items()}
        if isinstance(v, list):
            return [self.taken(x, who, name) for x in v]
        if not isinstance(v, str) or not v:
            return v
        if v.startswith("$"):                                       # "$word", or a name the drive knows by another field
            return self.known(v[1:], who) or self.known(name, who) or self.word(who, name)
        if name.endswith(("_id", "_vsb")) or name in ("entity", "uid", "username", "learner", "child", "expires_at"):
            return self.known(name, who) or v
        return f"{MARK[who]} {v}" if " " in v.strip() and len(v) > 8 else v

    def path(self, tmpl, who):
        base = tmpl
        for p in re.findall(r"\{(\w+)\}", tmpl):
            v = self.known(p, who)
            if v is None:
                v = next((self.pool[who][k][-1] for k in (tmpl.split("{" + p)[0].rstrip("/"),) if self.pool[who].get(k)), None)
            if v is None:
                return None
            base = base.replace("{" + p + "}", str(v))
        return base

    def learn(self, who, tmpl, body):
        stack = [body]
        n = 0
        while stack and n < 3000:
            v = stack.pop()
            n += 1
            if isinstance(v, dict):
                for k, x in v.items():
                    if isinstance(x, str) and len(x) < 90 and (k == "id" or k.endswith("_id")):
                        self.ids[who].setdefault(k, []).append(x)
                    stack.append(x) if isinstance(x, (dict, list)) else None
            elif isinstance(v, list):
                stack.extend(v[:20])
        if isinstance(body, dict):
            top = [body] + [x for x in body.values() if isinstance(x, dict)]
            for d in top:
                i = next((d[k] for k in d if (k == "id" or k.endswith("_id")) and k not in (
                    "vsb_id", "owner_id", "user_id", "account_id", "owner_account_id") and isinstance(d[k], str)), None)
                if i:
                    self.pool[who].setdefault(tmpl.rstrip("/"), []).append(i)
                    break

    def ask(self, who, method, url, **kw):
        try:
            r = self.c.request(method, url, headers=self.H[who], **kw)
        except Exception as exc:                                    # said, never hidden
            return f"raised {type(exc).__name__}: {str(exc)[:200]}", None
        try:
            return r.status_code, r.json()
        except ValueError:
            return r.status_code, r.text[:2000]

    def got(self, who, method, url, body=None, code=200, **kw):
        st, js = self.ask(who, method, url, **({"json": body} if body is not None else {}), **kw)
        assert st == code, (who, method, url, st, str(js)[:600])
        return js

    def fuzz(self, who, method, tmpl, op):
        url = self.path(tmpl, who)
        if url is None:
            self.status[(who, method, tmpl)] = "no id"
            return
        q = {p["name"]: self.value(p.get("schema") or {}, p["name"], who) for p in op.get("parameters") or []
             if p.get("in") == "query" and p.get("required")}
        content = ((op.get("requestBody") or {}).get("content") or {})
        kind = next(iter(content), None)
        st = js = None
        for some in (False, True, *self.bodies.get(f"{method} {tmpl}", ())):
            kw = {"params": q} if q else {}
            if isinstance(some, dict):                              # a body kept from a capture or a round's own test
                kw["json"] = self.taken(some, who)
            elif kind and "json" in kind:
                sch = content[kind].get("schema") or {}
                b = self.value(sch, "body", who, 0, some)
                if not b:                                           # a body no schema describes: what its handler reads
                    try:
                        src = inspect.getsource(self.ends[tmpl])
                    except (KeyError, OSError, TypeError):
                        src = ""
                    names = dict.fromkeys(re.findall(r"""(?:body|payload|req|data|b)(?:\.get\(|\[)["'](\w+)["']""", src))
                    b = {k: self.known(k, who) or self.word(who, k) for k in names}
                kw["json"] = b
            elif kind and "multipart" in kind:
                kw["files"] = {"file": (f"{MARK[who]}-note.txt", self.word(who, "file").encode(), "text/plain")}
            st, js = self.ask(who, method, url, **kw)
            for _ in range(3):                                      # answered with what it says it wants
                if st not in (400, 422) or not isinstance(kw.get("json"), dict) or not self.mend(kw["json"], js, who):
                    break
                st, js = self.ask(who, method, url, **kw)
            if isinstance(st, int) and st < 300 or st in (401, 403, 423) or not kind:
                break
        self.status[(who, method, tmpl)] = st if isinstance(st, int) and st < 400 else f"{st} {json.dumps(js, default=str)[:220]}"
        if isinstance(st, int) and st < 300:
            self.done.add((method, tmpl))
            self.learn(who, tmpl, js)

    def mend(self, body, js, who):
        det = js.get("detail") if isinstance(js, dict) else None
        did = False
        if isinstance(det, list):
            for e in det[:20]:
                loc = [x for x in e.get("loc") or [] if x not in ("body",)]
                at = body
                try:
                    for x in loc[:-1]:
                        at = at[x]
                    want = (e.get("ctx") or {}).get("expected") or ""
                    if e.get("type") == "extra_forbidden":
                        at.pop(loc[-1], None)
                    elif want:
                        at[loc[-1]] = re.findall(r"'([^']+)'", str(want))[0]
                    elif "type" in e.get("type", "") or "parsing" in e.get("type", ""):
                        at[loc[-1]] = {"string": self.word(who, loc[-1]), "int": 2, "float": 2.0, "bool": True, "dict": {},
                                       "list": []}.get(e["type"].split("_")[0], at[loc[-1]])
                    else:
                        continue
                    did = True
                except (KeyError, IndexError, TypeError):
                    continue
            return did
        said = str(det or js)
        for k, v in list(body.items()):
            if isinstance(v, str) and MARK[who] in v and k in said:
                near = said[said.index(k):][:400]
                m = re.search(r"(?:one of|either|must be|is)[: ]*[\[\(]?([\"'\w][^.;)\]]*)", near)
                opts = re.findall(r"[A-Za-z][\w-]+", m.group(1)) if m else []
                opts = [o for o in opts if o not in ("one", "of", "or", "and", "the", "a", "an", "must", "be", "not", k)]
                if opts:
                    body[k], did = opts[0], True
        return did

    def everything(self, whos, only=None):
        ops = [(p, m.upper(), op) for p, ms in self.doc["paths"].items() for m, op in ms.items()
               if m in ("post", "put", "patch") and not SKIP.search(p) and (only is None or only(p))]
        ops.sort(key=lambda x: (x[0].count("{"), x[0], x[1]))       # what makes a thing before what names it
        self.spent, self.ops = [], len(ops)
        late = [x for x in ops if "{" in x[0]]                      # once more, when what they name has been made
        for n, (p, m, op) in enumerate(ops + late):
            t0 = time.time()
            for who in whos:
                if n >= len(ops) and self.status.get((who, m, p)) in (200, 201, 202):
                    continue
                t = time.time()
                self.fuzz(who, m, p, op)
                if time.time() - t > 3 and self.loud:
                    print(round(time.time() - t, 1), who, m, p, flush=True)
                if time.time() - t > 5:                             # one person's is enough of a long one; said in OUT
                    self.long = getattr(self, "long", []) + [f"{m} {p}: {who} alone"]
                    break
            self.spent.append((round(time.time() - t0, 1), m, p))


def start(data):
    """The application on this fresh root, signed in, its beat stopped and its holds answered in this process alone."""
    from agentic_core import holds
    holds.is_open = lambda *a, **k: True
    no_connect()
    from fastapi.testclient import TestClient
    from agentic_core.app_mvp import app
    from agentic_core.auth import account_origin, core, second_factor as SF
    SF.REQUIRED_ENFORCED = False
    c = TestClient(app, raise_server_exceptions=False)
    c.__enter__()
    import asyncio
    from agentic_core.organism import heartbeat as hb

    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    d = Drive(c, app)
    d.pw = "a made-up password for the marks drive"
    d.names = {p: f"nm{p}{i}" for i, p in enumerate(PEOPLE)}
    d.uid = {p: str(uuid.uuid4()) for p in PEOPLE}
    users = core._load_users()
    hashed = core._pwd_ctx.hash(d.pw)
    for p in PEOPLE:
        u = {"user_id": d.uid[p], "username": d.names[p], "role": "admin" if p == "adama" else "user", "hashed_password": hashed,
             "created_at": "2026-12-01T00:00:00Z", "api_keys": []}
        if p != "kiddo":
            account_origin.stamp(u, "register", gate_asked=True)
            users[d.names[p]] = u
    core._save_users(users)
    d.sign_in(*[p for p in PEOPLE if p != "kiddo"])
    return d


def _sign_in(self, *whos):
    for p in whos:
        r = self.c.post("/api/v1/auth/token", data={"username": self.names[p], "password": self.pw})
        assert r.status_code == 200, (p, r.text[:300])
        self.H[p] = {"Authorization": "Bearer " + r.json()["access_token"]}
        self.ids.setdefault(p, {})
        self.pool.setdefault(p, {})


Drive.sign_in = _sign_in


def world(d, data):
    """Two businesses; bobby owns one and is a member of both; carol (who leaves) and david (who is erased) are members of
    alice's; kiddo is a child of paren's; a private channel, an imported one people went on writing in, the pair's channel."""
    from agentic_core.auth import core, review_accounts as RA
    for p in ("alice", "bobby"):
        d.biz[p] = d.got(p, "POST", "/api/v1/genesis/establish", {
            "problem": d.word(p, "venture"), "ship_output": False, "name": f"Venture {MARK[p]}"})["vsb_id"]
    ea, eb = d.biz["alice"], d.biz["bobby"]
    d.biz.update(carol=ea, david=ea, paren=ea, kiddo=ea)          # adama, an administrator, writes into no one's
    free = [x["seat_id"] for x in d.got("alice", "GET", f"/api/v1/people/{ea}/seats")["seats"]
            if x["fill"]["kind"] == "platform_resource"]
    d.seat = {}
    for p in ("bobby", "carol", "david"):
        d.seat[p] = free.pop()
        d.got("alice", "PUT", f"/api/v1/people/{ea}/seats/{d.seat[p]}/fill", {
            "kind": "person", "label": f"Label {MARK[p]}", "account_id": d.uid[p]})
    #  a parent and their child, as the Owner's command makes them, with ids that are marks too
    hashed = core._pwd_ctx.hash(d.pw)
    for args, p in (({"mode": RA.ADULT}, "paren"), ({"mode": RA.CHILD, "guardian": "rv-paren"}, "kiddo")):
        acct, why = RA.make(f"rv-{p}", hashed=hashed if p == "paren" else "", **args)
        assert why is None and acct, (p, why)
        d.names[p], d.uid[p] = acct["username"], acct["user_id"]
        if p == "paren":
            d.sign_in("paren")
    code = d.got("paren", "POST", f"/api/v1/child-mode/guardian/{d.names['kiddo']}/code")["code"]
    r = d.c.post("/api/v1/auth/child-code", json={"code": code})
    assert r.status_code == 200, r.text[:300]
    d.H["kiddo"] = {"Authorization": "Bearer " + r.json()["access_token"]}
    d.ids["kiddo"], d.pool["kiddo"] = {}, {}
    #  the channels
    cb = f"/api/v1/org/{ea}/channels"
    d.chan = {}
    for name, body in (("private", {"kind": "group", "title": d.word("alice", "private room"),
                                    "members": [d.seat["bobby"], d.seat["carol"], d.seat["david"]]}),
                       ("imported", {"kind": "group", "title": d.word("alice", "imported room"),
                                     "members": [d.seat["bobby"], d.seat["carol"], d.seat["david"]]})):
        d.chan[name] = d.got("alice", "POST", cb, body)["channel_id"]
    for n, p in enumerate(("alice", "bobby", "carol", "david")):
        for name, cid in d.chan.items():
            d.got(p, "POST", f"{cb}/{cid}/messages", {"body": d.word(p, f"{name} words"), "idempotency_key": f"w-{name}-{n}",
                                                      "needs_ack": True})
    #  as migration/assimilate.py leaves an imported channel: its row and its first message say so
    p = data / "org" / ea / "channels.json"
    doc = json.loads(p.read_text(encoding="utf-8"))
    next(c for c in doc["channels"] if c["channel_id"] == d.chan["imported"])["imported"] = True
    p.write_text(json.dumps(doc), encoding="utf-8")
    p = next((data / "org" / ea / "messages" / d.chan["imported"] / "seg").glob("*.json"))
    doc = json.loads(p.read_text(encoding="utf-8"))
    doc["messages"][0]["imported"] = True
    p.write_text(json.dumps(doc), encoding="utf-8")
    #  the child's recordings, as the held doors keep them (nothing here records a voice)
    for f in (f"child_recordings/{d.uid['kiddo']}/r1.webm", "qep_circle_recordings/r1.webm"):
        (data / f).parent.mkdir(parents=True, exist_ok=True)
        (data / f).write_bytes(d.word("kiddo", "recording").encode())
    #  an administrator asks about her business: the platform writes its words, and hers, into the prompt it keeps as theirs
    d.got("adama", "POST", "/api/v1/avatar/chat", {"message": d.word("adama", "question"), "vsb_id": ea})
    #  the pair's channel, under both owners' agreement, made at the terminal as the Owner's act is
    os.environ["A2A_ENTITIES"] = "true"
    from agentic_core.mcp import federation as F

    def by(k):
        return {"decided_by_kind": "person", "decided_by": "an entity's owner at the terminal", "account_id": d.uid[k]}
    rec = F.propose(eb, ea, ["entity.overview", "a2a.message"], 5, side="provider", by=by("bobby"), terminal_check=lambda: None)
    F.decide(rec["id"], "consumer", by=by("alice"), terminal_check=lambda: None)
    for n, (k, a, b) in enumerate((("alice", ea, eb), ("bobby", eb, ea))):
        d.got(k, "POST", f"/api/v1/org/{a}/between/{b}", {"body": d.word(k, "pair words"), "idempotency_key": f"pair-{n}-0000"})


def bundle(d, who, vid=None, code=200):
    """The file as its own person receives it over the route, its headers with it."""
    r = d.c.post(f"/api/v1/migrations/bundles/entity/{vid}" if vid else "/api/v1/migrations/bundles/me", headers=d.H[who])
    assert r.status_code == code, (who, vid, r.status_code, r.text[:400])
    return r.content, json.dumps(dict(r.headers))


def read(raw, heads=""):
    """Every place of one file a mark could stand: {place: text}, the archive's names, comments, extra fields and dates."""
    import io
    out = {"<headers>": heads, "<raw>": raw.decode("latin-1")}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for i in z.infolist():                          # a member stored as it is is read by its own name, below
            if i.compress_type == zipfile.ZIP_STORED:
                out["<raw>"] = out["<raw>"].replace(z.read(i).decode("latin-1"), "")
        out["<archive>"] = repr((z.comment, [(i.filename, i.comment, i.extra, i.date_time) for i in z.infolist()]))
        for n in z.namelist():
            text = z.read(n).decode("utf-8")
            if n.endswith(".jsonl"):
                for ln, x in enumerate(text.splitlines()):
                    row = json.loads(x)
                    at = str(row.get("store") or row.get("kept_in") or ln) if isinstance(row, dict) else ln
                    k = f"{n.rsplit('/', 1)[-1]}:{at}"
                    out[k] = out.get(k, "") + json.dumps(row, ensure_ascii=False) + "\n"
            else:
                out[n] = text
    return out


def foreign(d, places, mine):
    """{place: whose mark}, for every mark, account name and account id not among MINE."""
    got = {}
    for p in PEOPLE:
        if p in mine:
            continue
        for w in (MARK[p], d.names[p], d.uid[p]):
            for k, text in places.items():
                if w in text:
                    got.setdefault(k, set()).add(f"{p}:{'mark' if w == MARK[p] else 'name' if w == d.names[p] else 'id'}")
    return {k: sorted(v) for k, v in sorted(got.items())}


def held(data):
    """{store file: whose mark it holds} of the data root, the keepers of a whole copy left out."""
    out = {}
    for f in sorted(data.rglob("*")):
        rel = f.relative_to(data).as_posix()
        if f.is_file() and not rel.startswith(("ops_snapshots/", "migration_bundles/")):
            raw = f.read_bytes()
            who = [p for p in PEOPLE if MARK[p].encode() in raw or MARK[p].encode() in rel.encode()]
            if who:
                out[rel] = who
    return out


def unowned(data):
    """What the gateway kept of anyone's words under nobody's name: {agent: how many} (G186, FU-3517: none)."""
    import sqlite3
    out, con = {}, sqlite3.connect(str(data / "interactions.db"))
    rows = [(a, f"{q} {r}") for a, q, r in con.execute("SELECT agent, user_query, ai_response FROM logs WHERE owner_id IS NULL")]
    con.close()
    rows += [(m["metadata"].get("agent"), m["text"]) for m in json.loads((data / "memory.json").read_text(encoding="utf-8"))
             if m["metadata"].get("owner_id") in (None, "platform", "unattributed")]
    for agent, text in rows:
        if any(m in text for m in MARK.values()):
            out[str(agent)] = out.get(str(agent), 0) + 1
    return out


def theirs_too(d, place, whose, vid, owner, me=None):
    """What is left of a finding once a business's own records are read as its own: the account ids of the people in its
    channels; a record its members wrote for the whole entity, which its owner reads on its own page (org/knowledge.py
    readable: scope entity); and what its former owner wrote in it, once it changed hands. G186, once every store has rows:
    what the other side of a trade wrote on the invoice, the offer or the receipt both sides hold; the judges a business
    named; who read a business's records (its own view of the log); what a teacher set for a learner; a guardian's child."""
    if vid and place.endswith(f"org/{vid}/knowledge.json"):
        whose = [w for w in whose if w.split(":")[0] not in ("carol", "david")]
    if vid and place.endswith(f"org/{vid}/assignments.json"):           # its owner reads every one (org/assignments.py _readers)
        whose = [w for w in whose if w.split(":")[0] not in ("bobby", "carol", "david")]
    if vid and place.endswith("channels.json"):
        whose = [w for w in whose if not w.endswith(":id")]
    both = ("economy_invoices.json", "vsb_contracts.json") if vid else ()
    if place.endswith(both) or "marketplace/receipts/" in place:
        whose = [w for w in whose if w.split(":")[0] not in ("alice", "bobby")]
    if vid and place.endswith("challenges.json"):
        whose = [w for w in whose if not w.endswith(":id")]
    if me == "alice" and place.endswith("care/holds.json"):              # what her reviewer wrote to her on her score
        whose = [w for w in whose if w != "carol:mark"]
    if vid and "security.jsonl" in place:
        whose = [w for w in whose if w != "adama:id"]
    if not vid and place.endswith("qep_circle.json"):
        whose = [w for w in whose if w != "bobby:mark"]
    if me == "paren" and "own_parts.jsonl" in place:
        whose = [w for w in whose if w.split(":")[0] != "kiddo"]
    if owner["bobby"] != "bobby" and (vid == d.biz["bobby"] or place.endswith(f"vsb_entities/{d.biz['bobby']}.json")):
        whose = [w for w in whose if not w.startswith("bobby:")]
    return whose


def search(d, tag, out, expect=None, gone=()):
    """Every person's and every business's file, read for every mark, name and id that is not its own; and every store that
    holds a person's mark and has a rule for them, which their file must then hold a mark of theirs from. EXPECT is
    {who: status} for a bundle that is refused."""
    from agentic_core.migration import bundle as B
    files, found, lost = {}, {}, {}
    data = pathlib.Path(os.environ["DATA_DIR"])
    stores = held(data)
    owner = {k: next(p for p in PEOPLE if d.uid[p] == json.loads((data / "vsb_entities" / f"{d.biz[k]}.json").read_text(
        encoding="utf-8"))["owner_account_id"]) for k in ("alice", "bobby")}
    for who, vid in [(p, None) for p in PEOPLE if p not in gone] + [(owner[k], d.biz[k]) for k in ("alice", "bobby")]:
        code = 200 if vid else (expect or {}).get(who, 200)
        raw, heads = bundle(d, who, vid, code)
        if code != 200:
            continue
        files[(who, vid)] = raw
        places = read(raw, heads)
        for k, v in foreign(d, places, (who,)).items():
            v = theirs_too(d, k, v, vid, owner, who)
            if v:
                found[f"{tag} {who} {'business' if vid else 'own'} {k}"] = v
        if vid:
            continue
        ruled = {f: B.person_rules(f) for f, ps in stores.items() if who in ps}
        whole = places["files/bundle/data.jsonl"] if "files/bundle/data.jsonl" in places else "".join(
            v for k, v in places.items() if k.startswith(("data.jsonl", "organisation.jsonl", "own_parts.jsonl")))
        for f, r in ruled.items():
            #  CHANGED ON PURPOSE (G186 review 1): a run asked for a business is the business's, said so in every file
            if f in ("org_cascade_runs.json", "proposed_catalogue.json") and not any(
                    x.get("owner_account_id") == d.uid[who] for x in json.loads((data / f).read_text(encoding="utf-8"))):
                continue
            others = f == f"vsb_entities/{d.biz['bobby']}.json"          # it changed hands: the new owner's
            others |= (who, f) == ("carol", "care/holds.json")           # the reviewer's note is on the requester's score
            others |= who == "alice" and f.startswith("marketplace/receipts/")      # the buyer's, naming what she sells
            if r and f not in whole and not others:
                lost[f"{tag} {who} {f}"] = "a rule names it, their mark is in it, and no row of it is in their file"
    out["found"].update(found)
    out["lost"].update(lost)
    out.setdefault("sizes", {})[tag] = {f"{w} {v or 'own'}": len(x) for (w, v), x in files.items()}
    return files


def erase(name):
    """The administrator's own command, its question answered."""
    import builtins
    from agentic_core.auth import erase_person as EP
    real, builtins.input = builtins.input, lambda *a: name
    try:
        return EP.main([name])
    finally:
        builtins.input = real


def taken_and_missing(data, names):
    """Each person erased in a copy of what they all wrote: every value the erasure took that their own file does not hold
    (bundle_marks_reach.py), said by store and field; none, but for the reasons it names. The copy is made now, in a folder of
    its own (Windows removes none that a file is still open in); the erasures run beside the drive, and what this gives is
    asked for the answer."""
    import concurrent.futures
    import shutil
    import subprocess
    import tempfile
    own = pathlib.Path(tempfile.mkdtemp(prefix=f"{data.name}-reach-", dir=data.parent))
    copy, to = own / "data", own / "out.json"
    shutil.copytree(data, copy, ignore=shutil.ignore_patterns("migration_bundles", "ops_snapshots", "*.lock"))
    env = {k: v.replace(str(data), str(copy)) for k, v in os.environ.items()}

    def run():
        try:
            r = subprocess.run([sys.executable, str(pathlib.Path(__file__).with_name("bundle_marks_reach.py")), str(to), *names],
                               env=env, capture_output=True, text=True, encoding="utf-8", timeout=600)
            return {n: m for n, m in json.loads(to.read_text(encoding="utf-8")).items() if m} if r.returncode == 0 else {
                "the erasure's own check": f"it did not finish: {r.stderr[-1500:]}"}
        finally:
            shutil.rmtree(own, ignore_errors=True)
    return concurrent.futures.ThreadPoolExecutor(1).submit(run).result


def main(to, only=None):
    data = pathlib.Path(os.environ["DATA_DIR"])
    if any(data.iterdir()):
        raise SystemExit("the drive runs on a fresh data root alone")
    t0, d = time.time(), start(data)
    from agentic_core.auth import core
    from agentic_core.migration import restore as RS
    out = {"found": {}, "lost": {}, "took": {}}

    def took(what):
        out["took"][what] = round(time.time() - t0)
        pathlib.Path(to).write_text(json.dumps(out, indent=1, sort_keys=True), encoding="utf-8", newline="\n")
    world(d, data)
    #  what must be named, agreed, taught or decided first is taken by hand (bundle_marks_journeys.py): before the routes, so
    #  that they have it to name, and once more after them, for what they took away; a step refused both times is said
    from bundle_marks_journeys import UNWRITTEN, Journeys, unwritten
    said = Journeys(d, data).all()
    took("journeys")
    d.everything(PEOPLE, only and re.compile(only).search)
    again = Journeys(d, data).all()
    out["journeys"] = {k: v for k, v in said.items() if k in again}
    took("written")
    ok = {(m, p) for (_w, m, p), st in d.status.items() if st in (200, 201, 202)} | {x for x in d.done if x[0] != "DELETE"}
    out.update(routes=d.ops, answered=len(ok), long=getattr(d, "long", []), stores=len(held(data)),
               unanswered=sorted({f"{m} {p}" for (_w, m, p) in d.status} - {f"{m} {p}" for m, p in ok}))
    out["reasons"] = {}
    for (_w, m, p), st in d.status.items():
        if (m, p) not in ok:
            out["reasons"].setdefault(f"{m} {p}", {})[_w] = st
    out["unowned"] = unowned(data)
    child = {"kiddo": 403}                                          # a child has no such door: their guardian asks
    first = search(d, "first", out, child)
    took("first")
    missing = taken_and_missing(data, [d.names[k] for k in ("alice", "bobby", "carol", "david", "paren")])
    never = set(unwritten(data))                                    # before anyone's are erased
    ea, eb = d.biz["alice"], d.biz["bobby"]
    #  a business renamed (the platform renames no account); a member taken out; a member erased; a business that changes hands
    out["seat"] = str(d.got("alice", "PUT", f"/api/v1/people/{ea}/seats/{d.seat['carol']}/fill/state",
                        {"to": "ended", "reason_kind": "by the owner"}))[:300]
    out["erased"] = erase(d.names["david"])
    p = data / "vsb_entities" / f"{eb}.json"
    rec = json.loads(p.read_text(encoding="utf-8"))
    p.write_text(json.dumps({**rec, "name": "Renamed business", "owner_id": d.names["carol"],
                             "owner_account_id": d.uid["carol"]}), encoding="utf-8")
    after = search(d, "after", out, child, gone=("david",))
    #  the finished files again: a member whose seat ended (carol), a business's old owner (bobby) and its new one (carol)
    missing_after = taken_and_missing(data, [d.names["bobby"], d.names["carol"], "--handed-over"])
    took("after")
    left, named = never & set(unwritten(data)), {p for _why, ps in UNWRITTEN for p in ps}
    out["unwritten"] = {"not named": sorted(left - named), "named and written": sorted(named - left)}
    #  every older file refused or restored whole, and a restored one read again
    out["restored"] = {}
    for tag, files in (("first", first), ("after", after)):
        for (who, vid), raw in files.items():
            z = data.parent / f"{data.name}-{tag}-{who}-{vid or 'own'}.zip"
            into = z.with_suffix(".root")
            z.write_bytes(raw)
            try:
                acct = core._load_users().get(d.names[who]) or {"username": d.names[who], "user_id": d.uid[who], "role": "user"}
                got = RS.restore(z, into, by=acct, entity=vid)["round_trip"]
                bad = foreign(d, {f.relative_to(into).as_posix(): f.as_posix()[len(into.as_posix()):] + f.read_bytes().decode(
                    "utf-8", "replace") for f in into.rglob("*") if f.is_file()}, (who,))
                owner = {"bobby": "carol" if tag == "after" else "bobby"}
                bad = {k: theirs_too(d, k, v, vid, owner, who) for k, v in bad.items()}
                out["found"].update({f"{tag} {who} {vid or 'own'} restored {k}": v for k, v in bad.items() if v})
            except RS.Refused as exc:
                got = f"refused {exc.status}: {exc}"
            out["restored"][f"{tag} {who} {'business' if vid else 'own'}"] = got
            z.unlink()
            if into.exists():
                import shutil
                shutil.rmtree(into)
    took("restored")
    out["missing"], out["missing after"] = missing(), missing_after()
    took("missing")
    os._exit(0)                                                     # nothing of its threads is waited for


if __name__ == "__main__":
    main(*sys.argv[1:3])
