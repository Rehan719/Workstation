"""G186 (FU-3517) - the journeys the marks drive takes by hand: the stores no body made from a schema alone can reach, because
something must be named, agreed, taught or decided first. Each is written by its real writer: the served route, or the
Owner's own command where a route is not the way. A step that is refused is said in OUT["journeys"], never hidden."""
from __future__ import annotations

import json
import re


class Journeys:
    def __init__(self, d, data):
        self.d, self.data, self.said, self.v = d, data, {}, {}
        self.ea, self.eb = d.biz["alice"], d.biz["bobby"]
        self.routes = sorted(((t, re.compile(re.sub(r"\{\w+\}", "[^/]+", t))) for t in d.doc["paths"]), key=lambda x: x[0].count("{"))

    def go(self, what, who, method, url, body=None, *also, head=None, **kw):
        """One request; its answer, or {} with why it was refused."""
        d = self.d
        mine = d.H[who]
        d.H[who] = {**mine, **(head or {})}
        try:
            st, js = d.ask(who, method, url, **({"json": body} if body is not None else {}), **kw)
        finally:
            d.H[who] = mine
        if not (isinstance(st, int) and st < 300 or st in also):
            self.said[f"{what} ({who})"] = f"{st} {json.dumps(js, default=str)[:260]}"
            return {}
        tmpl = next((t for t, x in self.routes if x.fullmatch(url)), url)
        if method != "GET":
            d.status[(who, method, tmpl)] = 200
            d.done.add((method, tmpl))
        d.learn(who, tmpl, js)                                      # its ids are what the routes called after name
        return js if isinstance(js, dict) else {"items": js}

    def owner(self, what, main, *argv):
        """The Owner's own command, in this process."""
        try:
            if main([str(a) for a in argv]) not in (0, None):
                self.said[what] = "the Owner's command refused"
        except (Exception, SystemExit) as exc:                      # noqa: BLE001 - said
            self.said[what] = f"{type(exc).__name__}: {str(exc)[:200]}"

    def w(self, who, name):
        return self.d.word(who, name)

    def all(self):
        for f in (self.faith, self.teaching, self.lessons, self.care, self.agreements, self.organisation, self.money, self.operations,
                  self.science, self.commerce, self.child, self.words):
            try:
                f()
            except Exception as exc:                                # noqa: BLE001 - one journey never stops the next
                self.said[f.__name__] = f"stopped: {type(exc).__name__}: {str(exc)[:200]}"
        return self.said

    # ── the learner's own religious records, after the opt-in ──
    def faith(self):
        from agentic_core.religious_domain.memorisation_extras import plans as PLAN
        n = self.d.names
        for who in ("alice", "bobby", "carol", "david", "paren"):
            h = self.go("consent", who, "GET", "/api/v1/qep/consent").get("wording_hash")
            self.go("opt-in", who, "POST", "/api/v1/qep/consent/opt-in", {"wording_hash": h})
        for who in ("alice", "carol"):
            pal = self.go("palace", who, "POST", "/api/v1/qep/immersive/palace", {"name": self.w(who, "palace"), "loci": [
                self.w(who, "door"), self.w(who, "stairs")]})
            self.v[f"palace-{who}"] = pal
            self.go("note", who, "POST", "/api/v1/qep/notes", {"passage": "madinah/hafs/2:255", "note": self.w(who, "note")})
            self.go("writing", who, "POST", "/api/v1/qep/reflection/writing", {"text": self.w(who, "private writing")})
            self.go("deed", who, "POST", "/api/v1/qep/worship/deeds", {"day": "2026-12-20", "words": self.w(who, "deed")})
            self.go("explanation", who, "POST", "/api/v1/qep/explanation-requests", {"passage": "2:255"})
            self.go("review", who, "POST", "/api/v1/qep/hifz/review", {"uid": n[who], "ayah_ref": "1:1", "quality": 4})
            self.go("plan-import", who, "POST", f"/api/v1/qep/memorisation/plan/{n[who]}/import", {
                "format": PLAN.FORMAT, "version": PLAN.VERSION, "portions": [{"track": "recent_revision", "unit": "ayah_range",
                                                                              "start": "2:1", "end": "2:5"}]})
            self.go("companion", who, "POST", "/api/v1/qep/study-companion", {"question": "patience in hardship"})
            self.go("search", who, "POST", "/api/v1/qep/sourced-search", {"query": "patience"})

    # ── the circle, its teacher, an institution, translations ──
    def teaching(self):
        from agentic_core.economy import qep_trust
        from agentic_core.religious_domain import circle, institutions, teachers, translations
        n, go = self.d.names, self.go
        t = n["bobby"]
        self.owner("name-educator", circle.main, "name-educator", t, "--confirm", t)
        go("circle", "bobby", "POST", "/api/v1/qep/circle")
        for who in ("alice", "carol", "david"):
            go("learner", "bobby", "POST", "/api/v1/qep/circle/learners", {"account": n[who]})
            go("assignment", "bobby", "POST", "/api/v1/qep/circle/assignments", {
                "learner": n[who], "passage": "madinah/hafs/2:255", "instruction": self.w("bobby", "instruction")})
            a = (go("circle-read", who, "GET", "/api/v1/qep/circle").get("assignments") or [{}])[0].get("id")
            go("share", who, "POST", "/api/v1/qep/circle/shares", {"what": "note", "assignment": a, "note": self.w(who, "to my teacher")})
        go("announce", "bobby", "POST", "/api/v1/qep/circle/announcements", {"text": self.w("bobby", "announcement")})
        go("attest", "bobby", "POST", "/api/v1/qep/circle/attestations", {"learner": n["alice"],
                                                                       "attested": self.w("bobby", "attestation"), "on": "2026-12-20"})
        go("event", "bobby", "POST", "/api/v1/qep/circle/events", {"title": self.w("bobby", "event"), "judges": [n["carol"]],
                                                                "criteria": [{"name": self.w("bobby", "criterion"), "most": 10}]})
        self.owner("onboard", teachers.main, "onboard", t, "--named-by", "the Owner", "--basis", self.w("bobby", "basis"), "--confirm", t)
        s = go("session", "bobby", "POST", "/api/v1/qep/teaching", {"kind": "one_to_one", "learners": [n["alice"]], "minutes": 45,
                                                                 "starts_at": "2027-01-21T10:00Z", "title": self.w("bobby", "lesson")})
        sid = s.get("id")
        if sid:
            go("room", "bobby", "POST", f"/api/v1/qep/teaching/{sid}/live/join")
            go("room", "alice", "POST", f"/api/v1/qep/teaching/{sid}/live/join")
            go("line", "alice", "POST", f"/api/v1/qep/teaching/{sid}/live/lines", {"kind": "caption", "text": self.w("alice", "caption")})
            go("records", "bobby", "GET", f"/api/v1/qep/teaching/{sid}/records")
        self.owner("institution", institutions.main, "make", self.w("alice", "institution"), "--admin", n["alice"], "--confirm",
                   n["alice"], "--made-up")
        iid = next((x.get("id") for x in json.loads((self.data / "qep_institutions.json").read_text(encoding="utf-8"))["institutions"]),
                   None)
        go("member", "alice", "POST", f"/api/v1/qep/institutions/{iid}/members", {"account": n["carol"]})
        for part, who in (("name-translator", "paren"), ("name-reviewer", "adama")):
            self.owner(part, translations.main, part, n[who], "--locale", "ms", "--confirm", n[who])
        key = next(k for k, v in translations.source().items() if not translations.is_sacred(k, "x"))
        p = go("translation", "paren", "POST", "/api/v1/qep/translations/ms/proposals", {"key": key, "text": self.w("paren", "words")})
        pid = (p.get("proposal") or {}).get("id")
        go("translation-review", "adama", "POST", f"/api/v1/qep/translations/ms/proposals/{pid}/review", {
            "decision": "approve", "note": self.w("adama", "review note")})
        tier = next(iter(qep_trust.TIERS))
        self.owner("invite", qep_trust.main, "invite", n["alice"], tier)
        inv = json.loads((self.data / "qep_trust" / "interest.json").read_text(encoding="utf-8"))["invites"][0]["invite_id"]
        go("interest", "alice", "POST", f"/api/v1/qep/trust/interest/{inv}", {"words": self.w("alice", "interest")})
        go("challenge", "alice", "POST", "/api/v1/qep/challenge", {"fact": "returned_to", "against": "last_week"})

    # ── a lesson by a named author, decided by a scholar ──
    def lessons(self):
        from agentic_core.api import scholar_review as sr
        from agentic_core.religious_domain import lessons
        from agentic_core.religious_domain.authored_lessons import store, tracks
        n, go = self.d.names, self.go
        self.owner("name-author", store.main, "name-author", n["carol"], "--confirm", n["carol"])
        #  no track is open in this tree (its texts are the Owner's to choose), so one made-up track is, in this process alone
        track = "marks-track"
        lessons.open_track_ids = lambda *a, **k: {track}
        tracks.is_open = lambda t: t == track
        sr.add_scholar(n["alice"], self.w("alice", "scholar"), self.w("alice", "credential"), added_by="the marks drive",
                       tracks=[track])
        r = go("lesson", "carol", "POST", "/api/v1/qep/authoring/lessons", {
            "track": track, "objective": self.w("carol", "objective"), "passages": ["1:1", "1:2"],
            "tradition": self.w("carol", "tradition"), "body": self.w("carol", "body")})
        lid = (r.get("lesson") or {}).get("id")
        if not lid:
            return
        go("explain", "carol", "POST", f"/api/v1/qep/authoring/lessons/{lid}/explanations", {"passage": "1:1", "body": self.w(
            "carol", "explanation")})
        go("submit", "carol", "POST", f"/api/v1/qep/authoring/lessons/{lid}/submit")
        key = store.lesson_key(lid, 1)
        seen = json.loads(sr._review_path().read_text(encoding="utf-8")).get(key, {}).get("body_hash")
        go("decide", "alice", "POST", "/api/v1/scholar-review/decide", {"content_key": key, "scholar_id": n["alice"], "approve": True,
                                                                     "note": self.w("alice", "decision note"), "seen_hash": seen})
        go("done", "david", "POST", f"/api/v1/qep/player/{lid}/completion", {})
        go("ask-scholar", "alice", "POST", "/api/v1/qep/ask-scholar-ai", {"question": "What does the opening verse teach about mercy?"})

    # ── a clinical score held for its named reviewer ──
    def care(self):
        n, go = self.d.names, self.go
        go("reviewer", "adama", "POST", "/api/v1/care/reviewers", {"account": n["carol"], "role": "registered nurse"})
        r = go("score", "alice", "POST", "/api/v1/care/risk-assess", {
            "tool": "news2", "purpose": "direct_care", "patient_data": {"respiratory_rate": 18, "spo2": 97, "systolic_bp": 120, "pulse": 80, "consciousness": "A",
                                              "temperature": 37.0, "supplemental_oxygen": False},
            "clinical_context": self.w("alice", "context"), "reviewer": n["carol"]})
        hid = (r.get("hold") or r).get("hold_id")
        go("hold-review", "carol", "POST", f"/api/v1/care/holds/{hid}/review", {"decision": "release", "note": self.w("carol", "note")})

    # ── parties, an agreement, an asset, a claim ──
    def agreements(self):
        go = self.go
        ids = []
        for role in ("supplier", "customer"):
            r = go("party", "alice", "POST", "/api/v1/agreements/parties", {
                "kind": "person", "name": self.w("alice", role), "read_from": "a made-up letter", "read_on": "2026-11-29"})
            ids.append({"party_id": (r.get("party") or r).get("id"), "role": role})
        r = go("agreement", "alice", "POST", "/api/v1/agreements", {"parties": ids, "title": self.w("alice", "agreement"),
                                                                 "text": self.w("alice", "agreement text"), "concerns_entity": self.ea})
        aid = (r.get("agreement") or r).get("id")
        go("asset", "alice", "POST", "/api/v1/assets", {"kind": "robot", "what": self.w("alice", "robot"), "concerns_entity": self.ea, "agreement_id": aid,
                                                     "owned_by": ids[0]["party_id"], "possessed_by": ids[1]["party_id"]})
        for who in ("alice", "bobby"):
            r = go("deliverable", who, "POST", "/api/v1/deliverables/produce", {"brief": self.w(who, "brief"), "vsb_id": self.d.biz[who],
                                                                          "title": self.w(who, "report"), "content": self.w(
                                                                              who, "made-up words of a report " * 6)}, 202)
            did = (r.get("deliverable") or r).get("deliverable_id") or (r.get("deliverable") or r).get("id")
            self.v[f"deliverable-{who}"] = did
            go("claim", who, "POST", "/api/v1/support/claims", {"artefact_kind": "deliverable", "artefact_id": did,
                                                              "what_is_wrong": self.w(who, "claim")})

    # ── the organisation: meetings, challenges, pathways, mentoring, an AI in a channel ──
    def organisation(self):
        go, b, seat = self.go, f"/api/v1/org/{self.ea}", self.d.seat
        m = go("meeting", "alice", "POST", f"{b}/meetings", {"title": self.w("alice", "meeting"), "starts_at": "2027-01-20T10:00Z",
                                                          "invitees": [seat["bobby"], seat["carol"], seat["david"]],
                                                          "note_taker": seat["carol"]})
        mid = (m.get("meeting") or m).get("meeting_id")
        if mid:
            for who in ("bobby", "carol", "david"):
                go("rsvp", who, "PUT", f"{b}/meetings/{mid}/rsvp", {"answer": "going"})
            a = go("agenda", "alice", "POST", f"{b}/meetings/{mid}/agenda", {"title": self.w("alice", "agenda item")})
            iid = ((a.get("agenda") or [a])[-1]).get("item_id")
            go("notes", "carol", "PUT", f"{b}/meetings/{mid}/agenda/{iid}/notes", {"text": self.w("carol", "notes")})
            go("decision", "carol", "POST", f"{b}/meetings/{mid}/agenda/{iid}/decisions", {
                "title": self.w("carol", "decision"), "change_type": "process", "description": self.w("carol", "decision text")})
            go("minutes", "carol", "POST", f"{b}/meetings/{mid}/draft-minutes", {})
            go("records", "alice", "GET", f"{b}/meetings/{mid}/records")
        go("challenge", "alice", "POST", f"{b}/challenges", {"title": self.w("alice", "challenge"), "criteria": [self.w("alice", "even")],
                                                          "judges": [seat["bobby"]]})
        k = go("record", "alice", "POST", f"{b}/knowledge", {"kind": "sop", "title": self.w("alice", "till"), "review_by": "2030-01-01",
                                                          "body": self.w("alice", "the till is counted")})
        kid = (k.get("record") or k).get("record_id")
        go("pathway", "alice", "POST", f"{b}/pathways", {"title": self.w("alice", "induction"), "steps": [{"id": kid, "kind": "knowledge"}]})
        cid = self.d.chan["private"]
        go("ai-role", "alice", "POST", f"{b}/channels/{cid}/ai", {"role_key": "drafter"})
        msgs = go("messages", "carol", "GET", f"{b}/channels/{cid}/messages").get("messages") or []
        go("ai-ask", "carol", "POST", f"{b}/channels/{cid}/ai/ask", {"task": self.w("carol", "task"),
                                                                 "message_ids": [x["message_id"] for x in msgs[:2]]})

    # ── invoices, contracts, transfers, prices, the fund ──
    def money(self):
        go = self.go
        c = go("contract", "alice", "POST", "/api/v1/economy/contracts", {"client_vsb": self.ea, "provider_vsb": self.eb, "price_wst": 5,
                                                                       "brief": self.w("alice", "contract")})
        self.v["contract"] = c
        go("invoice", "alice", "POST", "/api/v1/economy/invoices", {
            "issuer_vsb": self.ea, "payer_vsb": self.eb, "number": "M-1", "total_wst": 2,
            "lines": [{"description": self.w("alice", "line"), "amount_wst": 2}]})
        go("obligation", "alice", "POST", f"/api/v1/economy/{self.ea}/obligations", {
            "what": self.w("alice", "filing"), "to_whom": self.w("alice", "office"), "due_on": "2027-02-01",
            "source": self.w("alice", "letter"), "source_read_on": "2026-12-01", "note": self.w("alice", "note")})
        c = go("customer", "alice", "POST", f"/api/v1/vsb/{self.ea}/customers", {
            "name": self.w("alice", "customer"), "note": self.w("alice", "note"), "made_up": True})
        cu = (c.get("customer") or c).get("customer_id")
        go("customer-request", "alice", "POST", f"/api/v1/vsb/{self.ea}/customers/{cu}/requests", {"what": self.w("alice", "request")})
        for x in (self.ea, self.eb):
            go("repair", "alice" if x == self.ea else "bobby", "POST", f"/api/v1/economy/ledger/{x}/repair")
        go("choice", "alice", "POST", "/api/v1/pricing/choice", {"vsb_id": self.ea, "request_id": "marks-1",
                                                              "version": "v2-free-build-flat-operate"})
        go("fund", "adama", "POST", "/api/v1/fund/allocate", {"amount": 1.0, "project_id": self.ea, "project_name": self.w("adama", "fund"),
                                                           "purpose": self.w("adama", "purpose")})
        go("cycle", "alice", "POST", "/api/v1/economy/cycle", {"vsb_id": self.ea, "revenue": 100.0, "costs": 10.0})
        go("transfer", "alice", "POST", "/api/v1/economy/transfer", {"from_vsb": self.ea, "to_vsb": self.eb, "amount": 1.0,
                                                                  "memo": self.w("alice", "memo")})

    # ── an incident and what is done about it ──
    def operations(self):
        from agentic_core.ops import incidents
        go, ops = self.go, "/api/v1/ops"
        iid = incidents.record_event("immune", f"compliance:vsb:{self.ea}", "compliance_regression")["incident"]
        go("support-consent", "alice", "POST", f"/api/v1/support/entity/{self.ea}/consent", {"incident_id": iid, "days": 3})
        go("support-act", "alice", "POST", f"/api/v1/support/entity/{self.ea}/actions/entity.store_read/run")
        go("support-approval", "alice", "POST", f"/api/v1/support/entity/{self.ea}/approvals", {
            "action_id": "entity.store_read", "for_account": self.d.uid["bobby"], "days": 1})
        pid = incidents.record_event("immune", "store:made_up.json", "made_up_failure")["incident"]
        for to in incidents.FLOW[2:incidents.FLOW.index("diagnosed") + 1]:
            v = incidents.get(pid)["record_version"]
            go(to, "adama", "POST", f"{ops}/incidents/{pid}/transition", {"to": to, "expected_version": v})
        go("diagnose", "adama", "POST", f"{ops}/incidents/{pid}/diagnose", {"reproduce": False})
        #  the change filed for it, a person's approval of it, and another person's doing of it: then she verifies and closes it
        c = go("change", "alice", "POST", "/api/v1/cca/submit", {"title": self.w("alice", "change"), "description": self.w(
            "alice", "description"), "rationale": self.w("alice", "rationale"), "rollback_plan": self.w("alice", "rollback")})
        cca = (c.get("change") or c).get("cca_id")
        go("approve", "adama", "POST", f"/api/v1/cca/{cca}/review", {
            "override_decision": "approved", "reviewer_notes": self.w("adama", "notes"), "owner_decision_acknowledged": True})
        for to in ("proposed", "authorised", "executing", "verifying"):
            incidents.transition(pid, to, incidents.get(pid)["record_version"], {"id": self.d.uid["bobby"], "person": True},
                                 [f"cca:{cca}"])
        checks = {k: {"result": "PASS", "evidence": [self.w("adama", "evidence")]} for k in __import__(
            "agentic_core.ops.verify", fromlist=["CHECKS"]).CHECKS}
        go("verify", "adama", "POST", f"{ops}/incidents/{pid}/verify", {"kind": "closure", "checks": checks})
        go("recovered", "adama", "POST", f"{ops}/incidents/{pid}/recovered", {"evidence": [self.w("adama", "seen")]})
        go("resolve", "adama", "POST", f"{ops}/incidents/{pid}/transition", {
            "to": "resolved", "expected_version": incidents.get(pid)["record_version"]})
        go("known-error", "adama", "POST", f"{ops}/knowledge", {"incident_id": pid, "fields": {
            "symptoms": self.w("adama", "symptoms"), "procedure": self.w("adama", "procedure")}})
        go("ops-approval", "adama", "POST", f"{ops}/approvals", {"action_id": "heartbeat.restart", "targets": ["heartbeat"], "environment": "local",
                                                              "expires_at": "2026-12-31T00:00:00Z", "rationale": self.w("adama", "why")})
        from agentic_core.migration import synthetic
        go("mandate", "bobby", "POST", "/api/v1/migrations", {
            "basis_of_authority": self.w("bobby", "basis"), "datasets": ["customers"], "expires_at": "2027-06-01T00:00:00Z",
            "entity_target": {"kind": "existing", "vsb_id": self.eb}, "operations": ["read"], "purposes": [self.w("bobby", "purpose")],
            "sources": [{"source_id": synthetic.make_source()["source_id"]}]})
        r = go("access", "adama", "POST", "/api/v1/access-grants/requests", {
            "entity": self.eb, "record_kinds": ["entity"], "op": "read", "purpose": "the customer's support request",
            "reason": self.w("adama", "reason"), "days": 2})
        gid = (r.get("grant") or r).get("id")
        go("access-consent", "bobby", "POST", f"/api/v1/access-grants/{gid}/consent", {"consent": "yes"})
        go("standing-order", "alice", "POST", f"/api/v1/org/{self.ea}/duties/standing-order", {"given": True, "typed": self.ea, "days": 7})

    def science(self):
        pass

    def commerce(self):
        go = self.go
        go("objective", "alice", "POST", "/api/v1/business-plan/objective", {
            "scope": self.ea, "title": self.w("alice", "objective"), "kpi": self.w("alice", "ten sales a month"), "timeline": "Q1 2027"})
        r = go("listing", "alice", "POST", "/api/v1/marketplace/listings", {
            "name": self.w("alice", "listing"), "description": self.w("alice", "description"), "price_wst": 3, "vsb_id": self.ea,
            "author": self.w("alice", "author")})
        lid = (r.get("listing") or r).get("id")
        go("purchase", "bobby", "POST", f"/api/v1/marketplace/listings/{lid}/purchase", {"quantity": 1})
        go("checkout", "bobby", "POST", "/api/v1/interop/commerce/checkout_sessions", {
            "mode": "wst", "merchant": self.ea, "items": [{"id": lid, "quantity": 1}], "idempotency_key": "marks-checkout-1"})
        for who in ("alice", "bobby"):
            go("agui", who, "POST", "/api/v138/ceo/chat", {"message": self.w(who, "streamed question")}, head={"X-WS-Stream": "ag-ui"})
        s = go("specialist", "alice", "POST", f"/api/v1/entity-specialists/{self.ea}", {
            "name": self.w("alice", "specialist"), "discipline": "law", "lapses_on": "2027-12-01",
            "credential_as_stated": self.w("alice", "credential"), "reviews": self.w("alice", "reviews")})
        sid = (s.get("specialist") or s).get("specialist_id") or (s.get("specialist") or s).get("id")
        go("sign", "alice", "POST", f"/api/v1/entity-specialists/{self.ea}/{sid}/sign", {
            "deliverable_id": self.v.get("deliverable-alice"), "reviewed": self.w("alice", "reviewed"), "date": "2026-12-20",
            "lapses_on": "2027-11-01"})

    # ── G186 review 2 (FU-3823): the routes that keep a person's words and answered nobody ──
    def words(self):
        """Each names what its journey made just before, so it is taken by hand; a refusal is said, as every step's is."""
        go, w, n, seat = self.go, self.w, self.d.names, self.d.seat

        def the(js, *keys):
            """The first value of one of these fields, wherever the answer holds it."""
            stack = [js]
            while stack:
                v = stack.pop(0)
                if isinstance(v, dict):
                    got = next((v[k] for k in keys if isinstance(v.get(k), (str, int)) and v[k]), None)
                    if got is not None:
                        return got
                    stack.extend(v.values())
                elif isinstance(v, list):
                    stack.extend(v)
            return "none"
        #  a board everybody reads
        c, b = "/api/v1/qep/community", "/api/v1/qep/community/boards/topic.general"
        p = the(go("post", "alice", "POST", f"{b}/posts", {"title": w("alice", "post title"), "text": w("alice", "post words")}), "id")
        go("reply", "bobby", "POST", f"{c}/posts/{p}/replies", {"text": w("bobby", "reply words")})
        go("react", "carol", "POST", f"{c}/posts/{p}/reactions", {"reaction": "thanks"}, 409)
        go("post-share", "bobby", "POST", f"{c}/posts/{p}/share", {"to": n["carol"]})
        e = the(go("board-event", "bobby", "POST", f"{b}/events", {
            "title": w("bobby", "event title"), "starts_at": "2027-01-22T10:00Z", "minutes": 60, "mode": "online",
            "note": w("bobby", "event note")}), "id")
        go("board-rsvp", "alice", "POST", f"{c}/events/{e}/rsvp", {"going": True})
        #  what a teacher writes on one learner's own work
        q = "/api/v1/qep"
        mine = go("circle-read", "alice", "GET", f"{q}/circle")
        a = (mine.get("assignments") or [{}])[0].get("id")
        go("word-note", "bobby", "POST", f"{q}/circle/word-notes", {"assignment": a, "word": 1, "note": w("bobby", "word note")})
        s = the(go("share", "alice", "POST", f"{q}/circle/shares", {"what": "note", "assignment": a, "note": w("alice", "once more")}), "id")
        go("feedback", "bobby", "POST", f"{q}/circle/shares/{s}/feedback", {"text": w("bobby", "feedback")})
        go("where-to-read", "alice", "POST", f"{q}/quran-companion", {"question": "Where can I read about gratitude?"})
        r = go("second-lesson", "carol", "POST", f"{q}/authoring/lessons", {
            "track": "marks-track", "objective": w("carol", "second objective"), "passages": ["1:1"],
            "tradition": w("carol", "tradition"), "body": w("carol", "second body")})
        lid = (r.get("lesson") or {}).get("id") or "none"
        go("lesson-edit", "carol", "PUT", f"{q}/authoring/lessons/{lid}", {
            "track": "marks-track", "objective": w("carol", "edited objective"), "passages": ["1:1"],
            "tradition": w("carol", "tradition"), "body": w("carol", "edited body")})
        go("quiz", "carol", "POST", f"{q}/quiz-authoring/{lid}", {"questions": [
            {"prompt": w("carol", "quiz question"), "choices": ["one", "two"], "answer": 0}]})
        #  an agreement from its text to its end, and the things it is about
        g = "/api/v1/agreements"
        ids = [the(go("party", "alice", "POST", f"{g}/parties", {"kind": "person", "name": w("alice", x), "read_from": "a made-up letter",
                                                               "read_on": "2026-11-29"}), "id") for x in ("lender", "borrower")]
        r = go("agreement", "alice", "POST", g, {"parties": [{"party_id": ids[0], "role": "supplier"}, {"party_id": ids[1], "role": "customer"}],
                                               "title": w("alice", "second agreement"), "text": w("alice", "first text"),
                                               "concerns_entity": self.ea})
        aid = the(r, "id")
        go("agreement-text", "alice", "PUT", f"{g}/{aid}/text", {"text": w("alice", "changed text"), "from_hash": the(
            go("agreement-read", "alice", "GET", f"{g}/{aid}"), "hash")})
        go("agreement-obligation", "alice", "POST", f"{g}/{aid}/obligations", {
            "owed_by": ids[0], "owed_to": ids[1], "what": w("alice", "what is owed"), "clause": w("alice", "clause")})
        go("agreement-signed", "alice", "POST", f"{g}/{aid}/executed", {
            "hash": the(go("agreement-read", "alice", "GET", f"{g}/{aid}"), "hash"), "signed_on": "2026-12-01", "evidence": w("alice", "signature seen"),
            "formalities_met": [w("alice", "formality")]})
        go("agreement-in-force", "alice", "POST", f"{g}/{aid}/in-force", {"from_date": "2026-12-02", "basis": w("alice", "in force")})
        x = the(go("asset", "alice", "POST", "/api/v1/assets", {"kind": "robot", "what": w("alice", "second robot"), "concerns_entity": self.ea, "agreement_id": aid,
                                                                "owned_by": ids[0], "possessed_by": ids[1]}), "id")
        go("asset-evidence", "alice", "POST", f"/api/v1/assets/{x}/evidence", {
            "fact": "insurance", "evidence": w("alice", "policy"), "lapses_on": "2027-06-01"})
        go("agreement-ended", "alice", "POST", f"{g}/{aid}/ended", {"on": "2026-12-20", "how": w("alice", "how it ended")})
        own = f"/api/v1/assets/entities/{self.ea}"
        x = the(go("entity-asset", "alice", "POST", own, {"what": "a bread oven", "kind": "equipment", "held": "owned",
                                                         "names_no_person": True}), "asset_id")
        go("entity-asset-record", "alice", "POST", f"{own}/{x}/records", {"kind": "maintenance", "on": "2026-12-01", "note": "the oven was serviced",
                                                                       "names_no_person": True})
        #  the books
        m = "/api/v1/economy"
        x = the(go("funding", "alice", "POST", f"{m}/{self.ea}/funding", {
            "need": w("alice", "working capital"), "bears_interest": "no", "amount": {"currency": "GBP", "minor": 500000},
            "source": {"name": w("alice", "grant scheme"), "address": "the scheme's made-up page", "read_on": "2026-12-01"}}), "funding_id", "id")
        go("funding-certificate", "alice", "POST", f"{m}/{self.ea}/funding/{x}/certificate", {
            "issued_by": w("alice", "board"), "reference": w("alice", "reference"), "dated": "2026-12-02"})
        x = the(go("contract", "alice", "POST", f"{m}/contracts", {"client_vsb": self.ea, "provider_vsb": self.eb, "price_wst": 1,
                                                                  "brief": w("alice", "second contract")}), "contract_id", "id")
        go("contract-accept", "bobby", "POST", f"{m}/contracts/{x}/accept")
        go("contract-deliver", "bobby", "POST", f"{m}/contracts/{x}/deliver")
        #  the organisation's people at work: an assignment delivered and one that failed, a meeting's action, a mentor, a step
        o = f"/api/v1/org/{self.ea}"
        fields = {"objective": w("alice", "objective"), "expected_output": w("alice", "expected"), "acceptance_criterion": w("alice", "criterion"),
                  "review_seat": seat["carol"], "owner_word": w("alice", "owner's word")}
        x = [the(go("assignment", "alice", "POST", f"{o}/assignments", {**fields, "responsible_seat": seat["bobby"]}), "assignment_id")
             for _ in range(2)]
        go("assignment-output", "bobby", "POST", f"{o}/assignments/{x[0]}/output", {"text": w("bobby", "output")})
        go("assignment-check", "carol", "POST", f"{o}/assignments/{x[0]}/check", {"met": False, "note": w("carol", "check note")})
        go("assignment-failed", "bobby", "POST", f"{o}/assignments/{x[1]}/failed", {"error": w("bobby", "what failed")})
        mt = the(go("meeting", "alice", "POST", f"{o}/meetings", {"title": w("alice", "second meeting"), "starts_at": "2027-01-23T10:00Z",
                                                                 "invitees": [seat["bobby"], seat["carol"]], "note_taker": seat["carol"]}), "meeting_id")
        it = the(go("agenda", "alice", "POST", f"{o}/meetings/{mt}/agenda", {"title": w("alice", "owned item"), "owner_seat": seat["bobby"]}), "item_id")
        go("meeting-action", "alice", "POST", f"{o}/meetings/{mt}/agenda/{it}/actions", fields)
        x = the(go("mentor", "bobby", "POST", f"{o}/mentoring/offers", {"expertise": w("bobby", "expertise")}, 409), "offer_id")
        pr = the(go("mentee", "carol", "POST", f"{o}/mentoring/pairs", {"offer_id": x}), "pair_id")
        go("mentor-accepts", "bobby", "POST", f"{o}/mentoring/pairs/{pr}/acts", {"act": "accept"})
        go("mentee-writes", "carol", "POST", f"{o}/mentoring/pairs/{pr}/acts", {"act": "write", "kind": "plan", "text": w("carol", "my plan"),
                                                                               "shared": True})
        go("mentor-writes", "bobby", "POST", f"{o}/mentoring/pairs/{pr}/acts", {"act": "feedback", "words": w("bobby", "mentor's words")})
        x = the({"p": go("pathways", "carol", "GET", f"{o}/pathways")}, "pathway_id")
        go("pathway-step", "carol", "POST", f"{o}/pathways/{x}/acts", {"act": "done", "step": 0})
        ch = f"{o}/channels/{self.d.chan['private']}/messages"
        self.d.n = getattr(self.d, "n", 0) + 1
        x = go("message", "alice", "POST", ch, {"body": w("alice", "taken back"), "idempotency_key": f"back-{self.d.n}", "needs_ack": True})
        go("message-ack", "bobby", "POST", f"{ch}/{the(x, 'message_id')}/ack")
        go("message-remove", "alice", "POST", f"{ch}/{the(x, 'message_id')}/remove", {"confirm_seq": the(x, "seq")})
        #  the science desk answers nobody until a qualified reviewer configures its hazard screen: said here, never driven round
        #  a customer's rating, a shared entry, a design edited, a project moved on
        k = the(go("customers", "alice", "GET", f"/api/v1/vsb/{self.ea}/customers"), "customer_id")
        x = the(go("customer-request", "alice", "POST", f"/api/v1/vsb/{self.ea}/customers/{k}/requests", {"what": w("alice", "request")}), "request_id")
        for to in ("in_progress", "answered"):
            go("customer-request-move", "alice", "POST", f"/api/v1/vsb/{self.ea}/customers/requests/{x}/move", {"to": to, "note": w("alice", to)})
        go("customer-rating", "alice", "POST", f"/api/v1/vsb/{self.ea}/customers/requests/{x}/rating", {
            "score": 4, "given_on": "2026-12-01", "how_given": "in writing", "customer_words": w("alice", "customer's words")})
        x = the(go("entry", "alice", "POST", "/api/v1/wellbeing/entries", {"week": "2026-W48", "text": w("alice", "entry")}), "id")
        go("entry-share", "alice", "POST", f"/api/v1/wellbeing/entries/{x}/share", {"account_id": n["carol"]})
        x = the(go("composition", "alice", "POST", "/api/v1/resources/compose", {"name": w("alice", "design"), "resource_ids": ["digital_twin"],
                                                                                "usage_area": "synthesis"}), "id")
        go("composition-edit", "alice", "PUT", f"/api/v1/resources/compositions/{x}", {"name": w("alice", "design renamed")})
        stage = {"stages": [{"role": "analyst", "instruction": w("alice", "instruction"), "model": "native"}]}
        x = the(go("swarm", "alice", "POST", "/api/v1/resources/swarm/define", {"name": w("alice", "swarm"), **stage}), "id")
        go("swarm-edit", "alice", "PUT", f"/api/v1/resources/swarm/{x}", {"context": w("alice", "edited context")})
        x = the(go("project", "alice", "POST", "/api/v1/projects", {"title": w("alice", "project"), "description": w("alice", "project words")}, ), "id")
        go("project-edit", "alice", "PATCH", f"/api/v1/projects/{x}", {"description": w("alice", "project words again")})
        go("project-run", "alice", "POST", f"/api/v1/projects/{x}/run")
        go("project-advance", "alice", "POST", f"/api/v1/projects/{x}/propose-advance")

    def child(self):
        go, k = self.go, self.d.names["kiddo"]
        go("child-home", "kiddo", "GET", "/api/v1/child-mode/home")
        go("child-keep", "paren", "POST", f"/api/v1/child-mode/guardian/{k}/keep-recordings", {"on": True})
        go("child-concern", "kiddo", "POST", "/api/v1/child-mode/tell-someone", {"text": self.w("kiddo", "worry")})


#  G186 (FU-3517) - THE REGISTER'S STORES NO ROUTE OF THIS DRIVE WRITES, each named under its reason. Not one of them may be
#  empty of a rule for that: a store with a person's part is tested on a made row (test_g159_bundle.py, every store and every
#  part). A store of the register neither written nor named here turns the marks test red, and so does one named here and written
UNWRITTEN = (
    ("a lock alone, held for one act: this count reads no lock file", ("economy_gate_locks/*", "jobs/jobs.lock")),
    ("a key, a sign-in or a permission record: its door needs a second person, a device, an outside peer or a server "
     "that no made-up person has here; never carried",
     ("access_grant_log.jsonl", "avatar_keys.json", "second_factor.json", "second_factor.key", "audit_model_tag.key",
      "mcp/lifecycle.json", "interop/nonces/peer-<32 hex>.json", "interop/admissions.json", "keys/commerce_webhooks.key",
      "keys/commerce_webhooks.json", "interop/ap2/test_roots/root.pem", "interop/ap2/test_roots/root.json",
      "interop/ap2/keys/person-<32 hex>.pem", "interop/ap2/keys/closer.pem", "interop/ap2/nonces.json",
      "keys/a2a_push.key", "keys/mesh_instance.key", "interop/peer_revocations.jsonl", "mcp/ceilings.json",
      "mcp/intents.json", "outside_signin.json", "qep_launch_nonces.json")),
    ("the Owner's own command at the machine, or the Owner's release of a hold, and the drive takes neither",
     ("economy_venture_funding_share.json", "people/imported.json", "economy_owner_accruals_pending.json",
      "people/platform_roster.json", "owner_qep_wording_records.json", "owner_qep_privacy_signoff_records.json",
      "owner_release_records.json", "owner_external_documents.json", "owner_instrument_clearances.json",
      "owner_science_held_sources.json", "science/held/*/*", "owner_release_manifests.json",
      "owner_outside_review_states.json", "owner_own_accounts.json", "regulatory_field_confirmations.json",
      "migration_customer_import_release.json", "SANDBOX.json", "agent_hub_retention.json", "training_lineage.json",
      "governance/protected_entities.json.*", "governance/protected_entities.json", "lab/STOP", "lab/runs",
      "lab/requests_signature.json", "organism_autonomy.json", "organism_suspension.json", "review_access_uses.json",
      "scholar_pack_decisions.json", "scholar_roster_retired.json", "qep_trust/governance.json")),
    ("held or switched off, so its door answers a refusal (423, 503 or the switch's own words)",
     ("agents/acp_runs.json", "economy_charity_signals.json", "logs/*", "spend/ledger.jsonl", "spend/balance_record.json",
      "spend/ledger.lock", "spend/ledger.torn-*.jsonl", "spend/reconciliations.jsonl", "ops_sandbox/sink.jsonl",
      "ops_sandbox/dead_letter.jsonl", "request_log.jsonl", "interop/a2a_tasks.json", "interop/a2a_push.json",
      "horizon/asset_index.json", "horizon/inbox/*", "org/{vsb_id}/meeting_records.json",
      "org/{vsb_id}/observations.json", "recitation_model.json", "recitation_calibration_set.json",
      "recitation_calibration.json", "science/egress_counts.json", "science/observatory_due.json",
      "science/hazard_screen/patterns.json", "science/calibration_set.json", "duas_hisn/entries.json",
      "ask_scholar_calibration_set.json", "ask_scholar_calibration.json", "sole_trader/*", "teacher_vetting.json",
      "ask_scholar_ai_answers.json", "qep_teaching_records.json")),
    ("a run in the background, or what one leaves (jobs, a torn or a rolled file, a brief): no listener and no job "
     "runs in the drive",
     ("capability_evaluations.json", "capability_decisions.json", "capability_proposals.json",
      "compliance_certificates.json", "computed:agentic_core/vbs/qms.py:_load_state", "dcms_registry.json",
      "evolution_proposals.json", "jobs/jobs.torn-*.jsonl", "jobs/jobs.history-*.jsonl", "jobs/jobs.jsonl.rolling",
      "jobs/sandbox/*/spec.json", "jobs/sandbox/*/result.json", "jobs/sandbox/*/manifest.json",
      "jobs/sandbox/*/evidence.json", "jobs/sandbox/*/result.json.tmp", "jobs/verify/*/spec.json",
      "jobs/verify/*/result.json", "jobs/verify/*/result.json.tmp", "jobs/replay/*/spec.json",
      "jobs/loop_replays/rp-*.json", "jobs/loop_packages/*/*", "jobs/loop_exercises/ex-*.json",
      "jobs/loop_exercises/ex-*.json.tmp", "jobs/loop_exercises/attacks-proposed-*.json", "law_reads/reads.jsonl",
      "meeting_log.json", "meta/gaas_v5_ueg.json", "meta/genome_ledger.json", "meta/ueg_graph.json",
      "quran_arabic_blocks.jsonl", "ops_briefs.json", "jobs/recovery_slot.json", "migration_bundles/**", "ivva/runs.json",
      "ivva/returns/", "org/{vsb_id}/messages/{channel_id}/repairs.json", "chroma_db/*",
      "frontier/platform_sessions.json", "genome_engine/constitution.json", "l7_registry.json", "model_baselines.json",
      "qep_lessons.json", "quran_cache/*", "composition_runs.json", "ops_action_runs.json")),
    ("another folder or an older place of a store the drive does write, or a file only a demonstration or a render "
     "makes",
     ("proposals/*", "render-*.py", "anim_*.py", "draft_*.md", "draft-*.md", "journey_artefacts/*",
      "root:ACH_HANDOFFS_DIR", "root:ACH_MESSAGES_DIR", "root:ACH_REGISTRY_DIR", "root:LISTINGS_DIR", "root:PROJECTS_DIR",
      "root:PROPOSALS_DIR", "root:SYNTHESIS_OUTPUT_DIR", "root:WORKSTATION_UEG_PATH", "demo_seed.json",
      "PREVIEW_STORE.json", "preview_people.json")),
    ("an act that needs what the drive's people do not have: a second set of prices, a closed register row, an "
     "administrator's reviewed miss, an approved comparison, a delivery's cascade",
     ("pricing_choices.json", "pricing_terms_kept.json", "delivery_acceptances.json", "method_amendments.json",
      "method_breaches.json", "review_misses.json", "ingestion/adapter.json", "record_returns.json")),
)


def unwritten(data):
    """The register's stores no file of the root is of."""
    import fnmatch
    import re
    from agentic_core import retention
    files = [f.relative_to(data).as_posix() for f in data.rglob("*") if f.is_file() and f.suffix != ".lock"]
    names = {p for e in retention.load_register()["stores"] for p in (e.get("lives") or [e["store"]])}
    return sorted(p for p in names if not any(fnmatch.fnmatchcase(f, q) or f.startswith(q.rstrip("/") + "/") for q in [
        re.sub(r"<[^>]+>|\{[^}]+\}", "*", p)] for f in files))
