"""Which request models REFUSE an undeclared field, and why (W628, FU-398).

Pydantic v2 ignores an undeclared field by default, so a caller can send one, receive 200 and have it
discarded. On most routes that is harmless. On a route whose request IS an instruction - a commitment, a
governance decision, a change to the organism, a directive to the Board or the Chief - a dropped field is a
LOST INSTRUCTION that reads exactly like a recorded one (FU-313 was the first measured case). Those models
forbid extras, so the caller gets a 422 naming the field instead of a 200 that quietly ignored it.

The rest of the ~206 models stay tolerant ON PURPOSE: forbidding everywhere would answer 422 to any caller
sending an extra field, the frontend included, for no gain in truth. A model joins this list only when an
undeclared field on it would mean an instruction silently not carried out.
"""
from pydantic import ConfigDict

STRICT = ConfigDict(extra="forbid")

#  module:Model -> why an undeclared field there is a lost instruction. A guard asserts every entry forbids.
STRICT_INSTRUCTION_MODELS = {
    "agentic_core.api.transformation_orchestration:OrchestrateRequest":
        "a transformation commitment (committed_rounds, confidence) - FU-313's original loss",
    "agentic_core.api.change_control:SubmitChangeRequest":
        "a governed change record: an undeclared field is a change the record never holds",
    "agentic_core.api.change_control:ConfigChangeSpec":
        "the organism lever a change will move: a misspelt key would apply nothing and report success",
    "agentic_core.api.change_control:ReviewDecision":
        "a review decision on a change, including an admin override",
    "agentic_core.api.change_control:ImmuneReconfigureRequest":
        "a defensive reconfiguration of the live organism",
    "agentic_core.api.board:RatificationDecision":
        "the Owner's ratification or refusal, recorded by the Board",
    "agentic_core.api.board:ChiefInstruction":
        "an instruction in the Owner's name that cascades to the CEO",
    "agentic_core.api.board:BoardDirective":
        "a topic put to the Board for deliberation",
    "agentic_core.api.economy:PayoutRequest":
        "a request to pay out of an owner-payments account: an undeclared field (a typed payee name was one) "
        "would be dropped and the payout answered as if it had been honoured",
}


#  W1796 (G14) - THE EDIT CENSUS. "METHOD path" -> how an undeclared field is refused, whether the refusal names it
#  (and why not), the guard that drives it, and who entered the row and when. `model` routes are driven live by the
#  census leg (a 422 naming the field before any record is read); `handler` routes read the body whole against an
#  allow-list in the handler, after whose-it-is (another person's id is not found before the body is read), and are
#  driven by the guard each row names. A row is added only with its `by` and `on`.
_G14 = {"by": "W1796 (merged round G14)", "on": "2026-12-12"}
_EARLIER = {"by": "entered by W1796 (G14) for the round that built it", "on": "2026-12-12"}
EDIT_ROUTES = {
    "PATCH /api/v1/marketplace/listings/{listing_id}": {
        "validator": "agentic_core.api.marketplace:_edit_fields",
        "refuses": "handler", "named": True, "driven_by": "test_g14_w1796_every_edit_refuses_a_field_it_does_not_take",
        "note": "a field a listing does not hold, or one it never takes by an edit (whose it is, what it was made from, "
                "its sales), is refused by name before the listing is read; nothing is dropped", **_G14},
    "PATCH /api/v1/projects/{project_id}": {
        "refuses": "model", "named": True, "driven_by": "test_g14_w1796_every_edit_refuses_a_field_it_does_not_take",
        **_EARLIER},
    "PUT /api/v1/resources/compositions/{cid}": {
        "refuses": "model", "named": True, "driven_by": "test_g14_w1796_every_edit_refuses_a_field_it_does_not_take",
        **_G14},
    "PUT /api/v1/resources/swarm/{sid}": {
        "refuses": "model", "named": True, "driven_by": "test_g14_w1796_every_edit_refuses_a_field_it_does_not_take",
        **_G14},
    "PUT /api/v1/user/profile": {
        "refuses": "model", "named": True, "driven_by": "test_g14_w1796_every_edit_refuses_a_field_it_does_not_take",
        **_G14},
    "PUT /api/v1/user/workspace": {
        "refuses": "model", "named": True, "driven_by": "test_g14_w1796_every_edit_refuses_a_field_it_does_not_take",
        **_G14},
    "PUT /api/v1/avatar/balance-objectives": {
        "refuses": "model", "named": True, "driven_by": "test_g14_w1796_every_edit_refuses_a_field_it_does_not_take",
        **_G14},
    "PUT /api/v1/economy/protected-entities": {
        "refuses": "model", "named": True, "driven_by": "test_g14_w1796_every_edit_refuses_a_field_it_does_not_take",
        **_G14},
    "PUT /api/v1/economy/invoices/{invoice_id}": {
        "refuses": "model", "named": True, "driven_by": "test_g14_w1796_every_edit_refuses_a_field_it_does_not_take",
        **_EARLIER},
    "PUT /api/v1/notifications/preferences": {
        "refuses": "model", "named": True, "driven_by": "test_g14_w1796_every_edit_refuses_a_field_it_does_not_take",
        **_EARLIER},
    "PUT /api/v1/org/{vsb_id}/channels/{channel_id}/messages/{message_id}": {
        "refuses": "model", "named": True, "driven_by": "test_g14_w1796_every_edit_refuses_a_field_it_does_not_take",
        **_EARLIER},
    "PUT /api/v1/org/{vsb_id}/channels/{channel_id}/read": {
        "refuses": "model", "named": True, "driven_by": "test_g14_w1796_every_edit_refuses_a_field_it_does_not_take",
        **_EARLIER},
    "PUT /api/v1/org/{vsb_id}/meetings/{meeting_id}": {
        "refuses": "model", "named": True, "driven_by": "test_g14_w1796_every_edit_refuses_a_field_it_does_not_take",
        **_EARLIER},
    "PUT /api/v1/org/{vsb_id}/meetings/{meeting_id}/agenda/{item_id}/notes": {
        "refuses": "model", "named": True, "driven_by": "test_g14_w1796_every_edit_refuses_a_field_it_does_not_take",
        **_EARLIER},
    "PUT /api/v1/org/{vsb_id}/meetings/{meeting_id}/rsvp": {
        "refuses": "model", "named": True, "driven_by": "test_g14_w1796_every_edit_refuses_a_field_it_does_not_take",
        **_EARLIER},
    "PUT /api/v1/org/{vsb_id}/knowledge/{record_id}": {
        "refuses": "model", "named": True, "driven_by": "test_g14_w1796_every_edit_refuses_a_field_it_does_not_take",
        **_EARLIER},
    "PUT /api/v1/agreements/{aid}/text": {
        "validator": "agentic_core.api.agreements:_only",
        "refuses": "handler", "named": True, "driven_by": "test_g14_w1796_every_edit_refuses_a_field_it_does_not_take",
        "note": "_Asked keeps what was sent so _only() refuses each field the change does not take, by name (400)",
        **_EARLIER},
    "PUT /api/v1/agreements/{aid}/premises": {
        "validator": "agentic_core.api.agreements:_premises_terms",
        "refuses": "handler", "named": True, "driven_by": "test_g14_w1796_every_edit_refuses_a_field_it_does_not_take",
        "note": "every field sent is read as a term, and a term with no clause is refused by name", **_EARLIER},
    "PUT /api/v1/agreements/{aid}/equipment/{eid}": {
        "validator": "agentic_core.api.agreements:_equipment_terms",
        "refuses": "handler", "named": True, "driven_by": "test_g14_w1796_every_edit_refuses_a_field_it_does_not_take",
        "note": "every field sent is read as a term, and a term with no clause is refused by name", **_EARLIER},
    "PUT /api/v1/economy/{vsb_id}/profile": {
        "validator": "agentic_core.economy.profiles:declare",
        "refuses": "handler", "named": True, "driven_by": "test_g14_w1796_every_edit_refuses_a_field_it_does_not_take",
        "note": "economy.profiles.declare refuses a field not on the profile's list, naming it (422)", **_EARLIER},
    "PUT /api/v1/people/{vsb_id}/seats/{seat_id}/fill": {
        "validator": "agentic_core.api.people:_fill_body",
        "refuses": "handler", "named": True, "driven_by": "test_g14_w1796_every_edit_refuses_a_field_it_does_not_take",
        "note": "_fill_body's allow-list (kind, label, account_id), after whose entity it is", **_EARLIER},
    "PUT /api/v1/people/{vsb_id}/seats/{seat_id}/fill/state": {
        "validator": "agentic_core.api.people:_state_body",
        "refuses": "handler", "named": True, "driven_by": "test_g14_w1796_every_edit_refuses_a_field_it_does_not_take",
        "note": "_state_body's allow-list (to, reason_kind), after whose entity it is", **_EARLIER},
    "PUT /api/v1/qep/authoring/lessons/{qep_lesson_id}": {
        "validator": "agentic_core.religious_domain.authored_lessons.store:read_fields",
        "refuses": "handler", "named": False, "driven_by": "test_g14_w1796_every_edit_refuses_a_field_it_does_not_take",
        "why_not_named": "a lesson's refusal never says back what was sent (W1905): it counts the fields a lesson does "
                         "not have and keeps none", **_EARLIER},
    "PUT /api/v1/qep/immersive/palace/{palace_id}/loci/{locus_id}": {
        "validator": "agentic_core.religious_domain.immersive.palace:_placement",
        "refuses": "handler", "named": False, "driven_by": "test_g14_w1796_every_edit_refuses_a_field_it_does_not_take",
        "why_not_named": "a placement is ids only and is read whole: anything but surah, ayah_from and ayah_to is "
                         "refused with the one sentence, never echoing what was sent (religious text stays out)",
        **_EARLIER},
    "PUT /api/v1/vsb/{vsb_id}/design": {
        "refuses": "model", "named": True, "driven_by": "test_g14_w1796_every_edit_refuses_a_field_it_does_not_take",
        "note": "W2411's accent: the owner's field, kept with who set it and when", **_G14},
    "PUT /api/v1/notifications/{notice_id}/read": {
        "refuses": "no_body", "named": True, "driven_by": "test_g14_w1796_every_edit_refuses_a_field_it_does_not_take",
        "note": "the route takes no body at all: it marks one notice read for its own person", **_EARLIER},
}
