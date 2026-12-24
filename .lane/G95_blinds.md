# G95 - blinds

Each defect was put back in the tree, its guard in integration_tests/test_g95_mcp_remote.py run alone and seen red,
and the file restored (`git status` clean of it afterwards).

## Clause 1: with the defaults no listener exists

| blind | file | the defect put back | result | the guard's line that failed |
|---|---|---|---|---|
| c1-switch | agentic_core/mcp/remote.py | the switch not read | RED | `assert json.loads(line[0][3:]) == [[], 1, [], R.REFUSE_OFF]` |
| c1-near | agentic_core/mcp/remote.py | a near miss turns the switch on | RED | `assert start() == R.REFUSE_OFF, v` |
| c1-host | agentic_core/mcp/remote.py | any bind address taken | RED | `assert start(host=h) == R.REFUSE_HOST, h` |
| c1-row | agentic_core/mcp/remote.py | the Owner's dated row not read | RED | `assert use_register.mcp_admitted("mcp_remote_host") is False and start() == R.REFUSE_ADMISSION` |
| c1-routes | agentic_core/mcp/remote.py | a route that skips the gate is served | RED | `with pytest.raises(R.Refused, match="gate"):` |
| c1-boot | agentic_core/app_mvp.py | the product binds a socket with its defaults | RED | `assert json.loads(line[0][3:]) == [[], 1, [], R.REFUSE_OFF]` |

## Clause 2: 503 and the session closed

| blind | file | the defect put back | result | the guard's line that failed |
|---|---|---|---|---|
| c2-gate | agentic_core/mcp/remote.py | the conditions read at the start only | RED | `assert r.status_code == 503 and "result" not in r.text and "workstation" not in r.text` |
| c2-close | agentic_core/mcp/remote.py | 503, but the sessions and waiting sign-ins stay | RED | `assert far.access.open_sessions() == 0` |
| c2-tokens | agentic_core/mcp/remote.py | 503, but the tokens stand | RED | `assert [bool(t["revoked_at"]) for t in token_rows(M)] == [True]` |
| c2-signin | agentic_core/mcp/remote.py | sign-in not read at a request | RED | `assert r.status_code == 503 and "result" not in r.text and "workstation" not in r.text` |
| c2-stop | agentic_core/mcp/remote.py | the Owner's scoped stop not read | RED | `assert r.status_code == 503 and "result" not in r.text and "workstation" not in r.text` |

## Clause 3: audience, Origin, expiry

| blind | file | the defect put back | result | the guard's line that failed |
|---|---|---|---|---|
| c3-audience | agentic_core/mcp/remote_auth.py | a token for another audience taken | RED | `assert there.read(tok).status_code == 401` |
| c3-missing | agentic_core/mcp/remote.py | a missing Origin let through | RED | `assert r.status_code == 403 and "result" not in r.text, (bad, r.text)` |
| c3-missing2 | agentic_core/mcp/remote.py | another listed client's Origin taken with the token | RED | `assert far.read(tok, origin=ORIGIN2).status_code == 401` |
| c3-foreign | agentic_core/mcp/remote.py | an Origin compared by its beginning | RED | `assert r.status_code == 403 and "result" not in r.text, (bad, r.text)` |
| c3-expired | agentic_core/mcp/remote_auth.py | an expired token taken | RED | `assert far.read(tok).status_code == 401 and far.listed(tok, sid).status_code == 401` |
| c3-host | agentic_core/mcp/remote.py | a rebound Host taken | RED | `assert far.read(tok, Host="rebound.example:8712").status_code == 403` |
| c3-form | agentic_core/mcp/remote.py | another site's form decides | RED | `assert far.decide(page, origin="https://foreign.example").status_code == 403` |
| c3-outlive | agentic_core/mcp/remote_auth.py | a token outlives its grant | RED | `assert r.status_code == 200 and 0 < r.json()["expires_in"] <= 600, r.text` |

## Clause 4: replay, PKCE, redirect, revoked or erased

| blind | file | the defect put back | result | the guard's line that failed |
|---|---|---|---|---|
| c4-replay | agentic_core/mcp/remote_auth.py | a code taken twice | RED | `assert gone(far.exchange(code))` |
| c4-replay2 | agentic_core/mcp/remote_auth.py | a replay leaves the first token standing | RED | `assert far.read(tok).status_code == 401, "the token of a code used twice is revoked"` |
| c4-pkce | agentic_core/mcp/remote_auth.py | the verifier not compared | RED | `assert gone(far.exchange(code, code_verifier=v)), v` |
| c4-plain | agentic_core/mcp/remote_auth.py | the plain or absent method taken | RED | `assert r.status_code == 303 and "error=invalid_request" in r.headers["location"] and "code=" not in \` |
| c4-redirect | agentic_core/mcp/remote_auth.py | the redirect address not compared at the exchange | RED | `assert gone(far.exchange(code, redirect_uri=to)), to` |
| c4-redirect2 | agentic_core/mcp/remote_auth.py | an unlisted redirect address redirected to | RED | `assert r.status_code == 400 and "location" not in r.headers and "form" not in r.text, to` |
| c4-client | agentic_core/mcp/remote_auth.py | another client's use of a code | RED | `assert gone(far.exchange(far.code(), client_id=second["id"], origin=ORIGIN2))` |
| c4-spend | agentic_core/mcp/remote_auth.py | a mismatch leaves the code good | RED | `assert gone(far.exchange(code)), "a mismatch spends the code"` |
| c4-revoked | agentic_core/mcp/remote_auth.py | a revoked account's token | RED | `assert (far.read(tok).status_code == 200) is good, (scope, days_ago)` |
| c4-generation | agentic_core/mcp/remote_auth.py | a token kept past a password change or signing out everywhere | RED | `assert r.status_code == 401 and "result" not in r.text, name` |
| c4-erased | agentic_core/mcp/grants.py | the erasure passes the token's record by | RED | `assert len(G.read()) == n and uid not in G.ledger_path().read_text(encoding="utf-8")` |
| c4-revoked-both | agentic_core/mcp/remote_auth.py | a revoked account's token taken: the account, its generation and its grant all unread | RED | `assert r.status_code == 401 and "result" not in r.text, name` |
| c4-grant-whole | agentic_core/mcp/remote_auth.py | the grant not read at all (its three lines) | RED | `assert r.status_code == 401 and "result" not in r.text, name` |

## Clause 5: the default app has none of the paths

| blind | file | the defect put back | result | the guard's line that failed |
|---|---|---|---|---|
| c5-mounted | agentic_core/app_mvp.py | the remote routes mounted in the default app | RED | `assert not any(str(getattr(getattr(r, "endpoint", None), "__module__", "")).startswith(` |

## Clause 6: no other person's scope

| blind | file | the defect put back | result | the guard's line that failed |
|---|---|---|---|---|
| c6-other | agentic_core/mcp/remote_auth.py | an administrator consents under another person's grant | RED | `assert r.status_code == 403 and "location" not in r.headers and "no current grant of its own" in r.text` |
| c6-scope | agentic_core/mcp/remote_auth.py | a scope naming another person taken | RED | `assert r.status_code == 303 and "error=invalid_scope" in r.headers["location"], scope` |
| c6-field | agentic_core/mcp/remote_auth.py | a field naming another person taken in silence | RED | `assert far.decide(far.ask(), "adm", **extra).status_code == 400, extra` |
| c6-factor | agentic_core/mcp/remote_auth.py | the second factor not asked | RED | `assert far.decide(far.ask(), "adm").status_code == 401` |

## Beside the clauses

| blind | file | the defect put back | result | the guard's line that failed |
|---|---|---|---|---|
| t-session | agentic_core/mcp/remote.py | another person's session answered | RED | `assert far.listed(b, sid).status_code == 404 and far.listed(a, "x").status_code == 404` |
| t-escape | agentic_core/mcp/remote.py | the client's label drawn unescaped | RED | `assert "<script" not in page.text and "&lt;script&gt;" in page.text and page.headers["cache-control"] == "no-store"` |
| t-digest | agentic_core/mcp/remote_auth.py | the token itself kept in the ledger | RED | `assert not any(s.encode() in text for s in secret), f` |
| t-guess | agentic_core/mcp/remote_auth.py | failed sign-ins not counted | RED | `assert r.status_code == 429 and int(r.headers["retry-after"]) > 0` |
| live-left | agentic_core/mcp/remote.py | a token outlives the listener that issued it | RED | `assert f.read(left).status_code == 401` |
| live-busy | agentic_core/mcp/remote.py | a second start on a taken port ends the running listener's tokens | RED | `assert f.listed(tok, sid).status_code == 200 and body(f.read(tok))["entities"] == []` |
| live-hold | agentic_core/mcp/remote.py | the port let go between choosing it and serving on it | RED | `assert R.LIVE == [made[-1].port] and sockets == ports[-1:] and sockets[0].open` |
| live-gap | agentic_core/mcp/remote.py | a port closed before it is served on | RED | `assert R.LIVE == [made[-1].port] and sockets == ports[-1:] and sockets[0].open` |
| listen-out | agentic_core/sandbox/loopback.py | the port module given a way out | RED | `assert not {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)} & {` |
| listen-token | agentic_core/sandbox/loopback.py | the port module reads the tokens | RED | `assert {a.name if isinstance(n, ast.Import) else n.module for n in ast.walk(tree)` |
| listen-remote | agentic_core/mcp/remote.py | remote.py given a socket of its own | RED | `assert not mods & {"httpx", "requests", "socket", "http", "aiohttp", "subprocess", "logging"}, (name, mods)` |
| form-short | agentic_core/mcp/remote.py | a form read past a field with no value | RED | `with pytest.raises(R.remote_auth.Refused):` |
| form-many | agentic_core/mcp/remote.py | a form of any number of fields read | RED | `with pytest.raises(R.remote_auth.Refused):` |
| form-bytes | agentic_core/mcp/remote.py | bytes that are not UTF-8 read as something else | RED | `with pytest.raises(R.remote_auth.Refused):` |
| hold-host | agentic_core/sandbox/loopback.py | the port held on an address that is not loopback | RED | `assert all(R.loopback.hold(h, 8712) is None for h in ("0.0.0.0", "::", "", "localhost"))` |
| l-exact | agentic_core/interop/peers.py | a loose redirect address listed | RED | `with pytest.raises(PE.Refused):` |
| r-switch | agentic_core/sandbox/contain.py | a contained process may receive the switch | RED | `assert "MCP_HTTP" in contain.SWITCHES and contain.forbidden_name("MCP_HTTP") and "MCP_HTTP" in centre.SWITCHES["MCP"]` |

## Found by the blinds

The first run left two green: the account check and the grant's re-read (`call_allowed`) each removed alone. For a revoked
or suspended account the two overlap, so either refuses. The account check alone holds a reviewer's expiry and scope,
which no guard drove: that leg was added to test_w2916_c4_a_revoked_... and c4-revoked is red on it; c4-revoked-both and
c4-grant-whole take each protection out whole. `call_allowed` removed alone stays green by that overlap: it is kept as
a second reading.

The third run ran every blind again on the final code (the port taken in agentic_core/sandbox/loopback.py, the forms
read without a URL library), in copies of the tree, so the worktree was never edited: 54 red, and `call_allowed` removed
alone green by the overlap above. live-hold was first run against the loopback guard and was green there: the server
then binds the port itself and works. Its guard is test_w2911_c1_, which reads which socket is handed on; it also reads
that the socket is still open, and live-hold and live-gap are both red on it.

## The one spine line changed on purpose (test_w3002_, who imports uvicorn)

| blind | file | the defect put back | result | the guard's line that failed |
|---|---|---|---|---|
| spine-uvicorn | agentic_core/mcp/remote_auth.py | one more module imports uvicorn, the census file left as it was | RED | capability_census.py --check (test_w2000_ holds it): "differs first at the capability 'library:pypi:uvicorn', column 'imported_by'" |
| spine-uvicorn2 | the same, and the census file generated again | the same | RED | `assert lib["library:pypi:uvicorn"]["imported_by"] == ["Dockerfile (loads it)", "agentic_core/interop/listener_app.py",` |

test_w3002_ reads the committed census file, so with the file left stale it alone stays green (seen): the census check is
what refuses that, and test_w3002_ is what refuses the regenerated one.
