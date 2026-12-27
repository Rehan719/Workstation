"""THE ACTS THAT CANNOT BE UNDONE, AND WHAT EACH ASKS TYPED BACK (W1797, merged round G14; P5.14 clause 6).

"An act that cannot be undone is not performed on a general yes." W968 made the page hold such an act until its own
name is typed back (components/AskPerson.tsx); W971 made the project route ask for the title itself. This module is
the ONE list of those routes: for each, the query parameter that carries what was typed, what must be typed, and the
page control that asks it through AskPerson. A route here refuses (409, nothing changed) unless the right words come
back exactly, and it asks only once it knows the caller may act on the record (another person's id is not found
first, so nothing can be probed). test_g14_records holds every row against the route and the page.

Every other mounted DELETE is in NOT_YET_ASKED with the reason it is not asked here, and the follow-up row that
carries the ones that cannot be undone either. Nothing in this module deletes anything.
"""
from __future__ import annotations

from typing import Optional

from fastapi import HTTPException

#  the fixed words a person types back where the record has no name of its own (their own profile, history, record)
PROFILE_WORDS = "delete my profile"
HISTORY_WORDS = "clear all"
RECORD_WORDS = "delete my record"
REFLECTION_WORDS = "delete my records"        # G50 review 2: an adult's private reflection and worship records
#  merged round G58 (FU-2703): the fixed words of the acts W1797 left in NOT_YET_ASKED
CONVERSATION_WORDS = "clear this conversation"   # an avatar conversation's session, cleared from the server
QUESTION_WORDS = "delete this question"          # one kept question and its answer
QUESTIONS_WORDS = "delete my questions"          # every kept question on a page
FEEDBACK_WORDS = "delete the feedback"           # a teacher's feedback for one child
NOTE_WORDS = "delete this note"                  # a circle note or a word note
ENTRY_WORDS = "delete this entry"                # a piece of private writing, a Fitrah entry, a deed, a week entry
FILE_WORDS = "delete this file"                  # an uploaded file and its row

#  "METHOD path" -> the parameter, what is typed back, the page that asks (through AskPerson, unless `asks` names the
#  page's own type-back control), and who entered the row and when
IRREVERSIBLE_ACTS = {
    "DELETE /api/v1/projects/{project_id}": {
        "param": "confirm_title", "typed": "the project's title", "page": "pages/projects/ProjectsHub.tsx",
        "by": "W971 (entered in this list by W1797, merged round G14)", "on": "2026-12-12"},
    "POST /api/v1/org/{vsb_id}/channels/{channel_id}/messages/{message_id}/remove": {
        "param": "confirm_seq", "typed": "the message's own number", "page": "pages/Messages.tsx",
        "asks": "its own type-back: disabled={removing.typed !== String(m.seq)}",
        "by": "W2204 (R03; entered in this list by W1797, merged round G14, FU-2258)", "on": "2026-12-12"},
    "POST /api/v1/org/{vsb_id}/between/{other}/{message_id}/remove": {
        "param": "confirm_seq", "typed": "the message's own number", "page": "components/org/BetweenChannel.tsx",
        "asks": "its own type-back: disabled={busy || removing.typed !== String(m.seq)}",
        "sends": "body: { confirm_seq: m.seq }", "by": "G144 (FU-3068)", "on": "2026-12-26"},
    "POST /api/v1/org/{vsb_id}/between/{other}/repair": {
        "param": "confirm_last", "typed": "the last message number the repair takes",
        "page": "components/org/BetweenChannel.tsx",
        "asks": "its own type-back: disabled={repair.busy || !/^\\d+$/.test(repair.typed)}",
        "sends": "askRepair(Number(repair.typed))", "by": "G164 (FU-3068)", "on": "2026-12-26"},
    "POST /api/v1/org/{vsb_id}/channels/{channel_id}/repair": {
        "param": "confirm_last", "typed": "the last message number the repair takes", "page": "pages/Messages.tsx",
        "asks": "its own type-back: disabled={repair.busy || !/^\\d+$/.test(repair.typed)}",
        "sends": "askRepair(Number(repair.typed))", "by": "G144 (FU-3068)", "on": "2026-12-26"},
    "DELETE /api/v1/resources/compositions/{cid}": {
        "param": "confirm", "typed": "the design's name", "page": "pages/synthesis/ResourceFabric.tsx",
        "by": "W1797 (merged round G14)", "on": "2026-12-12"},
    "DELETE /api/v1/resources/swarm/{sid}": {
        "param": "confirm", "typed": "the cascade's name", "page": "pages/developers/NativeAI.tsx",
        "by": "W1797 (merged round G14)", "on": "2026-12-12"},
    "DELETE /api/v1/user/profile": {
        "param": "confirm", "typed": PROFILE_WORDS, "page": "pages/Settings.tsx",
        "by": "W1797 (merged round G14)", "on": "2026-12-12"},
    "DELETE /api/v1/user/workspace": {
        "param": "confirm", "typed": HISTORY_WORDS, "page": "pages/Settings.tsx",
        "by": "W1797 (merged round G14)", "on": "2026-12-12"},
    "DELETE /api/v1/marketplace/listings/{listing_id}": {
        "param": "confirm", "typed": "the listing's name", "page": "pages/marketplace/LivingMarketplace.tsx",
        "by": "W1797 (merged round G14)", "on": "2026-12-12"},
    "DELETE /api/v1/qep/learner/{uid}": {
        "param": "confirm", "typed": RECORD_WORDS, "page": "components/QEPStudio.tsx",
        "by": "W1797 (merged round G14)", "on": "2026-12-12"},
    #  G25 (W2314): both are hard deletes in the person's evidence store (library.delete_*), nothing kept to restore
    "DELETE /api/v1/science/library/collections/{collection_id}": {
        "param": "confirm", "typed": "the collection's name", "page": "components/science/ScienceLibrary.tsx",
        "by": "W2314 (merged round G25; entered in this list by the fix of PR 482's CI)", "on": "2026-12-13"},
    "DELETE /api/v1/science/library/sources/{source_id}": {
        "param": "confirm", "typed": "the source's name as the library draws it (its title, else its first identifier)",
        "page": "components/science/ScienceLibrary.tsx",
        "by": "W2314 (merged round G25; entered in this list by the fix of PR 482's CI)", "on": "2026-12-13"},
    #  G50 (W1912): every private record of an adult's (writing, the Fitrah aid's words, the deeds log), the file removed
    #  whole and nothing kept to restore it
    "DELETE /api/v1/qep/reflection/mine": {
        "param": "confirm", "typed": REFLECTION_WORDS, "page": "components/qep/Reflection.tsx",
        "by": "G50 (W1912; entered in this list by G50 review 2)", "on": "2026-12-13"},
    #  merged round G58 (FU-2703): the acts W1797 left in NOT_YET_ASKED, each asked by name or fixed words
    "DELETE /api/v1/avatar/session/{session_id}": {
        "param": "confirm", "typed": CONVERSATION_WORDS, "page": "components/avatar/ClearConversationButton.tsx",
        "by": "G58 (FU-2703)", "on": "2026-12-19"},
    "DELETE /api/v1/ingest/{file_id}": {
        "param": "confirm", "typed": FILE_WORDS, "page": "pages/synthesis/SynthesisStudio.tsx",
        "by": "G58 (FU-2703)", "on": "2026-12-19"},
    "DELETE /api/v1/kept/{page}": {
        "param": "confirm", "typed": QUESTIONS_WORDS, "page": "components/KeptQuestions.tsx",
        "by": "G58 (FU-2703)", "on": "2026-12-19"},
    "DELETE /api/v1/kept/{page}/{rowid}": {
        "param": "confirm", "typed": QUESTION_WORDS, "page": "components/KeptQuestions.tsx",
        "by": "G58 (FU-2703)", "on": "2026-12-19"},
    "DELETE /api/v1/law/kept": {
        "param": "confirm", "typed": QUESTIONS_WORDS, "page": "components/KeptQuestions.tsx",
        "by": "G58 (FU-2703)", "on": "2026-12-19"},
    "DELETE /api/v1/law/kept/{rowid}": {
        "param": "confirm", "typed": QUESTION_WORDS, "page": "components/KeptQuestions.tsx",
        "by": "G58 (FU-2703)", "on": "2026-12-19"},
    "DELETE /api/v1/qep/children/companion/{child}/feedback": {
        "param": "confirm", "typed": FEEDBACK_WORDS, "page": "pages/children/TajwidCompanion.tsx",
        "by": "G58 (FU-2703)", "on": "2026-12-19"},
    "DELETE /api/v1/qep/circle/word-notes/{word_note_id}": {
        "param": "confirm", "typed": NOTE_WORDS, "page": "components/qep/CircleTeaching.tsx",
        "by": "G58 (FU-2703)", "on": "2026-12-19"},
    "DELETE /api/v1/qep/notes/{note_id}": {
        "param": "confirm", "typed": NOTE_WORDS, "page": "components/qep/CirclePanel.tsx",
        "by": "G58 (FU-2703)", "on": "2026-12-19"},
    "DELETE /api/v1/qep/reflection/fitrah/{entry_id}": {
        "param": "confirm", "typed": ENTRY_WORDS, "page": "components/qep/Reflection.tsx",
        "by": "G58 (FU-2703)", "on": "2026-12-19"},
    "DELETE /api/v1/qep/reflection/writing/{entry_id}": {
        "param": "confirm", "typed": ENTRY_WORDS, "page": "components/qep/Reflection.tsx",
        "by": "G58 (FU-2703)", "on": "2026-12-19"},
    "DELETE /api/v1/qep/worship/deeds/{entry_id}": {
        "param": "confirm", "typed": ENTRY_WORDS, "page": "components/qep/Worship.tsx",
        "by": "G58 (FU-2703)", "on": "2026-12-19"},
    "DELETE /api/v1/wellbeing/entries/{entry_id}": {
        "param": "confirm", "typed": ENTRY_WORDS, "page": "pages/MyWeek.tsx",
        "by": "G58 (FU-2703)", "on": "2026-12-19"},
    #  FU-2922 (merged round G71; P6.15) - one customer's record erased: the customer's name typed back
    "POST /api/v1/vsb/{vsb_id}/customers/{customer_id}/erase": {
        "param": "confirm", "typed": "the customer's name", "page": "components/enterprise/CustomersPanel.tsx",
        "by": "G71 (FU-2922)", "on": "2026-12-22"},
}

#  every other mounted DELETE: why it is not asked by name here (an undoable act, or a row that carries it)
_ROW = "FU-2703"
NOT_YET_ASKED = {
    "DELETE /api/v1/auth/api-key/{key_id}": "revoking a key is undone by issuing a new one; nothing kept is lost",
    "DELETE /api/v1/hub/agents/{agent_id}": "a deregistered agent is registered again by the same call that made it",
    "DELETE /api/v1/qep/challenge": "stopping a challenge is undone by starting it again; its record is kept",
    "DELETE /api/v1/qep/children/challenge/{child}": "a challenge removed from a child is set again by the guardian",
    "DELETE /api/v1/qep/children/circle": "leaving a circle is undone by joining it again; the child's record is kept",
    "DELETE /api/v1/qep/circle/events/{event_id}/entry": "leaving an event is undone by entering it again",
    "DELETE /api/v1/qep/circle/kept-results/{kept_id}": ("G81 (FU-2936) - the findings a learner kept for their teacher: "
                                                         "scoring the take again gives them again to keep; taking a "
                                                         "consent back is never slowed by a word to type"),
    "DELETE /api/v1/qep/circle/shares/{share_id}": "a share ended is shared again by its owner; nothing of theirs is lost",
    "DELETE /api/v1/qep/immersive/palace/{palace_id}/loci/{locus_id}": "a placement cleared is placed again (ids only)",
    "DELETE /api/v1/wellbeing/entries/{entry_id}/share": "a share ended is shared again by its owner",
}


def typed_back(given: Optional[str], expected: str, what: str, param: str = "confirm") -> None:
    """Refuse (409, nothing changed) unless `given` is `expected` exactly. Called only after the caller is known to
    reach the record, so a refusal says nothing about another person's records."""
    if given is None or str(given) != str(expected):
        raise HTTPException(status_code=409, detail=(
            f"Not done: this cannot be undone, so it needs {what} typed back exactly ({param}), and it was not. "
            f"Nothing was changed."))
