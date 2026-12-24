"""EVERY QURAN PLATFORM ANSWER SAYS WHAT IT IS (W1772, merged round M14; P5.17, FU-1927, restart round R7).

One table maps each Quran platform route to the role of what it answers; RoledRoute, the route class of the four QEP
routers (religious_domain/api.py, api/qep_intelligence.py, api/qep_children.py, api/qep_analytics.py), adds it to
every successful JSON answer as "content_role", and, for an answer of several parts, "content_roles" names each part's
role. A refusal (an error status) carries none: it is the platform's reason, said in its own words. A route with no
row in the table carries no label, which the guard's census reports (test_w1772). Not a route module.

The brief's five roles (scripture, translation, commentary, ai_assisted, teacher_note) are kept, each in the sense
below; an answer that is none of them says what it is instead, from the four further words (source_metadata,
recitation_reference, learner_record, platform). No route serves a commentary or a teacher's note today (no
commentary's terms have been read, and the teacher label is hidden until a teacher can be verified): the words are
kept so a later round labels them, never as a claim that one is served.
"""
from __future__ import annotations

import json
from typing import Any, Dict, Optional, Tuple

from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute

ROLES: Dict[str, str] = {
    "scripture": "the Qur'an's text, or words of it, as fetched from the named source; never composed",
    "translation": "a named translator's translation of the meanings, fetched from the named source; not the Qur'an",
    "commentary": "a published commentary on the text (none is served: no commentary's terms have been read)",
    "ai_assisted": ("written by a model and labelled so; religious teaching from it is shown only once a scholar on "
                    "the roster approves the exact text"),
    "teacher_note": ("a teacher's note (none is served: the teacher label is hidden until a teacher can be "
                     "verified)"),
    "scholar_approved": "text a scholar on the roster approved in its exact words, with who approved it",
    "source_metadata": "facts the named source gives about the text (names, counts, editions), not the text itself",
    "recitation_reference": ("a licensed reciter's reference recitation: the publisher's audio address and timings; "
                             "nothing here listens to anyone"),
    "learner_record": "the learner's own record: what they set, scheduled, reviewed, practised or opted in to",
    #  W1777 (merged round M33) - an instruction is the educator's own words, never approved teaching
    "educator_words": ("the words of the circle's educator, whom the Owner named, shown as theirs: not scripture, a "
                       "translation, a commentary or approved teaching, never composed and never reviewed by a "
                       "scholar"),
    #  M36 (W1814) - a teacher's written feedback in the tajwid companion is the signed-in adult's own words
    "adult_words": ("the words of the signed-in parent or teacher who runs a children's tool, shown as theirs and "
                    "read by them only: not scripture, a translation, a commentary or approved teaching, never "
                    "composed, never a score and never reviewed by a scholar"),
    #  W1905 - a lesson or an explanation a named author wrote, before a scholar approved that version
    "author_words": ("the words of an author the Owner named, a lesson or an explanation shown to its author and, marked 'draft, not approved by a scholar', to the Owner's review accounts: not approved teaching until a scholar on the roster approves that exact version"),
    #  G52 (W1916, W1917) - a chat line or a caption typed in a live teaching session by its teacher or a learner
    "session_words": ("the words a teacher or a learner typed in a live teaching session (a chat line, a caption or "
                      "whiteboard text), shown as theirs to that session's people only and labelled with the typist's role "
                      "and 'not verified' (it may be Arabic: G52 review 2, FU-2897): not scripture, a translation, a "
                      "commentary or approved teaching, never composed and never reviewed by a scholar"),
    #  G51 (W1914, W1915) - a post, a reply, an event's note or a question typed by a person on a board or to a scholar
    "member_words": ("the words a person typed on a board, in an event's note or in a question to a scholar, shown as "
                     "theirs to the people of that board (or to the scholars) and labelled with the typist's role and "
                     "'not verified' (it may be Arabic: FU-2897): not scripture, a translation, a commentary or "
                     "approved teaching, never composed and never reviewed by a scholar"),
    #  G54 (W1954, W1955; P6.17) - AI Ask-a-Scholar's sentences: the platform's own model's, each checked against the
    #  source it cites, labelled AI-generated and not reviewed by a scholar (a scholar's review is a later spot-check)
    "ai_labelled": ("sentences the platform's own model drafted only from the sources they cite, each checked "
                    "automatically against its source or the whole answer withheld, labelled AI-generated and not "
                    "reviewed by a teacher or scholar; a scholar's later review, if any, is shown with their name"),
    "platform": ("this platform's own statement or computation (a status, a count, a comparison, a reason): not "
                 "scripture, a translation, a commentary or teaching"),
}

_Q, _C = "/api/v1/qep", "/api/v1/qep/children"
ROUTE_ROLES: Dict[str, Any] = {
    # religious_domain/api.py
    f"GET {_Q}/suwar": "source_metadata",
    f"GET {_Q}/surah/{{number}}": "scripture",
    f"GET {_Q}/ayah/{{surah_number}}/{{ayah_number}}": "scripture",
    f"GET {_Q}/recitation/source": "platform",
    f"GET {_Q}/recitation/reciters": "recitation_reference",
    f"GET {_Q}/recitation/audio/{{surah_number}}": "recitation_reference",
    f"GET {_Q}/translation/editions": "source_metadata",
    f"GET {_Q}/translation/{{surah_number}}/{{ayah_number}}": "translation",
    f"POST {_Q}/hifz/schedule": "learner_record",
    f"POST {_Q}/hifz/review": "learner_record",
    f"POST {_Q}/offline/replay": "learner_record",           # G58 (FU-2879) - a queued review, sent on reconnect
    f"GET {_Q}/learner/{{uid}}/export": ("learner_record", {"instruction": "educator_words",     # W1777 (M33)
                                                             #  M44: the notes pinned to a word, the attestations
                                                             "word_notes": "educator_words",
                                                             "attestations": "educator_words",
                                                             #  W1905: the lessons this account wrote, its requests
                                                             "authored_lessons": "author_words",
                                                             "explanation_requests": "learner_record",
                                                             #  W1906: their completions and records of completion
                                                             "lesson_completions": "learner_record"}),
    f"DELETE {_Q}/learner/{{uid}}": "learner_record",
    f"GET {_Q}/consent": "learner_record",
    f"POST {_Q}/consent/opt-in": "learner_record",
    f"POST {_Q}/consent/withdraw": "learner_record",
    f"POST {_Q}/practice/fact": "learner_record",
    f"GET {_Q}/hifz/progress/{{uid}}": "learner_record",
    f"GET {_Q}/hifz/practice/{{surah_number}}/{{ayah_number}}": "scripture",
    f"GET {_Q}/hifz/practice/{{surah_number}}/{{ayah_number}}/next": "scripture",
    f"GET {_Q}/lessons": ("platform", {"lessons": "scholar_approved"}),               # W1773 (M24)
    f"GET {_Q}/device-features": "platform",                                          # W1775, W1776 (M29): hold H27
    #  W1908 (P6.4) - the memorisation extras (religious_domain/memorisation_extras)
    f"GET {_Q}/memorisation/extras": "platform",
    f"GET {_Q}/memorisation/map/{{uid}}": "learner_record",
    f"GET {_Q}/memorisation/plan/{{uid}}/export": "learner_record",
    f"POST {_Q}/memorisation/plan/{{uid}}/import": "learner_record",
    f"GET {_Q}/memorisation/plan/{{uid}}/imported": "learner_record",
    f"GET {_Q}/memorisation/tips": ("platform", {"tips": "scholar_approved"}),
    #  G49 (X4, P6.4 clause 5) - the adult's own opt-in streak (hold H62)
    f"GET {_Q}/memorisation/streak/{{uid}}": "learner_record",
    f"POST {_Q}/memorisation/streak/{{uid}}": "learner_record",
    #  W1918 (P6.9) - immersive learning (religious_domain/immersive), held: a letter's teaching only as a scholar on the
    #  roster approved it; the palace is the learner's own record, its verses the verified dataset's bytes at their ids
    f"GET {_Q}/immersive": "platform",
    f"GET {_Q}/immersive/articulation": ("platform", {"teaching": "scholar_approved"}),
    f"GET {_Q}/immersive/articulation/{{letter_id}}": ("platform", {"teaching": "scholar_approved"}),
    f"GET {_Q}/immersive/palace": ("learner_record", {"verses": "scripture"}),
    f"POST {_Q}/immersive/palace": ("learner_record", {"verses": "scripture"}),
    f"GET {_Q}/immersive/palace/{{palace_id}}": ("learner_record", {"verses": "scripture"}),
    f"PUT {_Q}/immersive/palace/{{palace_id}}/loci/{{locus_id}}": ("learner_record", {"verses": "scripture"}),
    f"DELETE {_Q}/immersive/palace/{{palace_id}}/loci/{{locus_id}}": ("learner_record", {"verses": "scripture"}),
    #  W1919 (P6.9 clause 2; merged round G53) - the historical settings and the virtual mosque, held (H16): each
    #  setting's whole form only as a scholar on the roster approved it
    f"GET {_Q}/immersive/settings": ("platform", {"setting": "scholar_approved"}),
    f"GET {_Q}/immersive/settings/{{setting_id}}": ("platform", {"setting": "scholar_approved"}),
    #  W1951 (P6.16) - recitation scoring (religious_domain/recitation_scoring): the platform's own computation,
    #  never scripture (a word is named by its number), never a learner record (nothing is kept)
    f"GET {_Q}/recitation-scoring/scope": "platform",
    f"POST {_Q}/recitation-scoring/score/{{surah_number}}/{{ayah_number}}": "platform",
    #  W1777, W1778 (merged round M33): the teaching circle, hold H28
    f"GET {_Q}/circle": ("learner_record", {"facts": "learner_record", "assignments": "learner_record",
                                            "instruction": "educator_words", "shared_with_you": "learner_record"}),
    f"POST {_Q}/circle": "platform",
    f"POST {_Q}/circle/learners": "platform",
    f"POST {_Q}/circle/leave": "learner_record",
    f"POST {_Q}/circle/assignments": ("platform", {"instruction": "educator_words"}),
    #  review 1 (M33): the answers of opened and done carry the instruction, so they say whose words it is
    f"POST {_Q}/circle/assignments/{{assignment_id}}/opened": ("learner_record", {"instruction": "educator_words"}),
    f"POST {_Q}/circle/assignments/{{assignment_id}}/done": ("learner_record", {"instruction": "educator_words"}),
    f"POST {_Q}/circle/shares": "learner_record",
    f"DELETE {_Q}/circle/shares/{{share_id}}": "learner_record",
    f"POST {_Q}/circle/recordings": "learner_record",
    f"GET {_Q}/circle/recordings/{{share_id}}": "learner_record",
    f"GET {_Q}/notes": "learner_record",
    f"POST {_Q}/notes": "learner_record",
    f"GET {_Q}/notes/{{note_id}}": "learner_record",
    f"DELETE {_Q}/notes/{{note_id}}": "learner_record",
    #  M44 (W1828, W1829): the circle's extras (religious_domain/circle_extras), held; the educator's note and attestation
    #  are the educator's own words (educator_words, never teaching a scholar approved); the wording around an
    #  attestation is the platform's, shown to a learner only once a scholar on the roster approved it
    f"GET {_Q}/circle/teaching": ("learner_record", {"word_notes": "educator_words", "attestations": "educator_words",
                                                    "wording": "platform"}),
    f"POST {_Q}/circle/word-notes": ("platform", {"word_note": "educator_words"}),
    f"DELETE {_Q}/circle/word-notes/{{word_note_id}}": "learner_record",
    f"POST {_Q}/circle/attestations": ("platform", {"attestation": "educator_words", "wording": "platform"}),
    f"GET {_Q}/challenge": "learner_record",
    f"POST {_Q}/challenge": "learner_record",
    f"DELETE {_Q}/challenge": "learner_record",
    f"GET {_Q}/circle/total": "platform",
    f"GET {_Q}/circle/events": ("platform", {"criteria": "educator_words", "prize": "educator_words"}),
    f"POST {_Q}/circle/events": ("platform", {"criteria": "educator_words", "prize": "educator_words"}),
    f"POST {_Q}/circle/events/{{event_id}}/open": ("platform", {"criteria": "educator_words", "prize": "educator_words"}),
    f"POST {_Q}/circle/events/{{event_id}}/entry": "learner_record",
    f"DELETE {_Q}/circle/events/{{event_id}}/entry": "learner_record",
    f"POST {_Q}/circle/events/{{event_id}}/marks": "platform",
    #  G81 (FU-2939, FU-2936): the prize as people awarded it; the results a learner kept and the teacher's own words
    f"POST {_Q}/circle/events/{{event_id}}/award": ("platform", {"prize": "educator_words"}),
    f"GET {_Q}/circle/kept-results": ("learner_record", {"spot_check": "educator_words"}),
    f"POST {_Q}/circle/kept-results": "learner_record",
    f"DELETE {_Q}/circle/kept-results/{{kept_id}}": "learner_record",
    f"POST {_Q}/circle/kept-results/{{kept_id}}/spot-check": ("learner_record", {"spot_check": "educator_words"}),
    #  G49 (W1909, P6.5 clauses 1 and 3): lessons and quizzes assigned, announcements, written feedback; the board
    f"GET {_Q}/circle/coursework": ("learner_record", {"announcements": "educator_words", "feedback": "educator_words",
                                                       "lesson_assignments": "learner_record"}),
    f"POST {_Q}/circle/lesson-assignments": ("platform", {"lesson_assignment": "learner_record"}),
    f"POST {_Q}/circle/lesson-assignments/{{lesson_assignment_id}}/done": "learner_record",
    f"POST {_Q}/circle/announcements": ("platform", {"announcement": "educator_words"}),
    f"POST {_Q}/circle/shares/{{share_id}}/feedback": ("platform", {"feedback": "educator_words"}),
    f"GET {_Q}/circle/board": "platform",
    f"POST {_Q}/circle/board": "learner_record",
    #  G49 (W1907, P6.3 clauses 4 and 8): a lesson's quiz (the versioned gate) and the learner's own badges
    f"POST {_Q}/quiz-authoring/{{qep_lesson_id}}": ("platform", {"lesson": "author_words"}),
    f"GET {_Q}/lesson-quizzes/{{qep_lesson_id}}": ("platform", {"quiz": "scholar_approved", "draft": "author_words"}),
    f"POST {_Q}/lesson-quizzes/{{qep_lesson_id}}/answers": "platform",
    f"GET {_Q}/badges": "learner_record",
    #  W1953 (X2; merged round G53) - an entrant's own practice take in an adult practice competition: the platform's
    #  own computation (recitation scoring's), never kept, a word named by its number
    f"POST {_Q}/circle/events/{{event_id}}/practice/{{surah_number}}/{{ayah_number}}": "platform",
    #  W1905 (P6.3 clauses 1 and 6): a named author's lessons and explanations, and a learner's requests (held)
    f"GET {_Q}/authoring": ("platform", {"lessons": "author_words"}),
    f"POST {_Q}/authoring/lessons": ("platform", {"lesson": "author_words"}),
    f"PUT {_Q}/authoring/lessons/{{qep_lesson_id}}": ("platform", {"lesson": "author_words"}),
    f"POST {_Q}/authoring/lessons/{{qep_lesson_id}}/submit": ("platform", {"lesson": "author_words"}),
    f"POST {_Q}/authoring/lessons/{{qep_lesson_id}}/explanations": ("platform", {"lesson": "author_words"}),
    f"GET {_Q}/authored-lessons": ("platform", {"lessons": "scholar_approved", "drafts": "author_words"}),
    f"GET {_Q}/authored-lessons/{{qep_lesson_id}}": ("platform", {"lesson": "scholar_approved",
                                                                "draft": "author_words"}),
    f"POST {_Q}/explanation-requests": ("learner_record", {"explanations": "scholar_approved"}),
    f"GET {_Q}/explanation-requests": ("learner_record", {"explanations": "scholar_approved"}),
    f"GET {_Q}/explanation-requests/{{explanation_request_id}}": ("learner_record",
                                                                {"explanations": "scholar_approved"}),
    #  W1906 (P6.3 clauses 2, 3, 5, 7): the tracks, the player, the next lesson, completions and the record (held)
    f"GET {_Q}/tracks": "platform",
    f"GET {_Q}/tracks/{{track_id}}": "platform",
    f"GET {_Q}/player/{{qep_lesson_id}}": ("scholar_approved", {"lesson": "scholar_approved", "draft": "author_words"}),
    f"POST {_Q}/player/{{qep_lesson_id}}/completion": "learner_record",
    #  W1957 (P6.18 clause 3): the study companion (held) - the selection is the platform's; each passage's quote is
    #  scripture by its reference, its rendering the named translation's route, its explanations a scholar's approved text
    f"GET {_Q}/study-companion": "platform",
    f"POST {_Q}/study-companion": ("platform", {"quote": "scripture", "rendering": "translation",
                                                "explanations": "scholar_approved"}),
    #  G54 (W1954, W1955; P6.17): AI Ask-a-Scholar (held, H22) - the sentences are the model's, checked and labelled;
    #  a kept answer is the asker's record, its versions the model's draft and a scholar's typed correction
    f"GET {_Q}/ask-scholar-ai": "platform",
    f"POST {_Q}/ask-scholar-ai": ("platform", {"sentences": "ai_labelled"}),
    f"GET {_Q}/ask-scholar-ai/answers": "learner_record",
    f"GET {_Q}/ask-scholar-ai/answers/{{answer_id}}": ("learner_record", {"sentences": "ai_labelled"}),
    f"POST {_Q}/ask-scholar-ai/answers/{{answer_id}}/review": ("learner_record", {"sentences": "ai_labelled"}),
    #  W1911 (P6.6 clauses 1-2): the search of the sourced text (held) - each passage's Arabic is the source's text
    #  at its id, its English the named translation's; the companion (held) answers only the platform's sentences
    f"POST {_Q}/sourced-search": ("platform", {"text_arabic": "scripture", "translation_text": "translation"}),
    #  G50 (W1912, W1913; P6.6 clauses 3-6): reflection and worship for adults (held: H51, H13, H52, H53, H54) - prompts,
    #  aspects and guidance only as a scholar on the roster approved them; the adult's own records are theirs; ayat are
    #  named by reference only (the renderer draws the dataset's bytes)
    f"GET {_Q}/reflection/prompts": ("platform", {"prompts": "scholar_approved"}),
    f"GET {_Q}/reflection/writing": "learner_record",
    f"POST {_Q}/reflection/writing": "learner_record",
    f"DELETE {_Q}/reflection/writing/{{entry_id}}": "learner_record",
    f"GET {_Q}/reflection/fitrah": ("learner_record", {"aspects": "scholar_approved"}),
    f"POST {_Q}/reflection/fitrah": "learner_record",
    f"DELETE {_Q}/reflection/fitrah/{{entry_id}}": "learner_record",
    f"GET {_Q}/reflection/mine/export": "learner_record",
    f"DELETE {_Q}/reflection/mine": "learner_record",
    f"GET {_Q}/worship/prayer-times": "platform",
    f"GET {_Q}/worship/deeds": "learner_record",
    f"POST {_Q}/worship/deeds": "learner_record",
    f"DELETE {_Q}/worship/deeds/{{entry_id}}": "learner_record",
    f"GET {_Q}/worship/duas": "platform",
    f"GET {_Q}/worship/guidance": ("platform", {"texts": "scholar_approved"}),
    f"GET {_Q}/quran-companion": "platform",
    f"POST {_Q}/quran-companion": "platform",
    f"GET {_Q}/learning-goals": "platform",
    f"GET {_Q}/next-lesson": "platform",
    f"POST {_Q}/courses/{{course_id}}/completion-record": "learner_record",
    f"GET {_Q}/hifz/similar": ("platform", {"pairs": "platform", "shared_words": "scripture"}),
    f"POST {_Q}/hifz/portion": "learner_record",
    f"GET {_Q}/hifz/portions/{{uid}}": "learner_record",
    f"POST {_Q}/tajweed/analyse": "platform",
    f"POST {_Q}/tajweed/lesson": ("ai_assisted", {"lesson_plan": "ai_assisted", "review_note": "platform",
                                                  "example_passages": "scripture"}),
    f"GET {_Q}/gamification/{{uid}}": "learner_record",
    f"POST {_Q}/gamification/award": "learner_record",
    f"GET {_Q}/leaderboard": "platform",
    f"POST {_Q}/curriculum": ("ai_assisted", {"curriculum": "ai_assisted", "review_note": "platform"}),
    f"GET {_Q}/status": "platform",
    f"POST {_Q}/contribute/zakat": "platform",
    f"POST {_Q}/contribute/sponsor-a-student": "platform",
    f"GET {_Q}/contribute/statement/{{vsb_id}}": "platform",
    #  G56 (W1921, P6.11): QEP's own books as a trust (held: H18, H20, H25) - the trust, its published books and its
    #  governance, a giver's own statement of their gifts and the Owner's spends answer the platform's words only
    f"GET {_Q}/trust": "platform",
    f"GET {_Q}/trust/books": "platform",
    f"GET {_Q}/trust/mine": "platform",
    f"GET {_Q}/trust/governance": "platform",
    f"GET {_Q}/trust/ledger": "platform",
    f"POST {_Q}/trust/spends": "platform",
    f"POST {_Q}/trust/spends/{{spend_id}}/approve": "platform",
    f"POST {_Q}/trust/spends/{{spend_id}}/decline": "platform",
    f"POST {_Q}/trust/real-gift": "platform",
    #  G70 (FU-2919, FU-2921): an invited adult's own expression of interest (H20) and the trust's movements (H18)
    f"GET {_Q}/trust/interest": "platform",
    f"POST {_Q}/trust/interest/{{invite_id}}": "platform",
    f"GET {_Q}/trust/interest/all": "platform",
    f"GET {_Q}/trust/movements": "platform",
    f"POST {_Q}/trust/movements": "platform",
    f"POST {_Q}/trust/movements/host-funding": "platform",      # G82 (FU-2983), held (H18)
    f"POST {_Q}/trust/movements/{{movement_id}}/approve": "platform",
    f"POST {_Q}/trust/movements/{{movement_id}}/decline": "platform",
    # api/qep_intelligence.py
    f"GET {_Q}/xai/explanations": "platform",
    f"POST {_Q}/recommendation/update": "platform",
    f"GET {_Q}/translation/status": "platform",
    f"POST {_Q}/translation/translate": "ai_assisted",
    f"GET {_Q}/adaptation/registry": "platform",
    f"POST {_Q}/adaptation/execute": "ai_assisted",
    f"GET {_Q}/compliance/audit": "platform",
    # api/qep_children.py (held: hold H01)
    f"GET {_C}/memorisation/{{surah_number}}/{{ayah_number}}": "scripture",
    f"GET {_C}/memorisation/{{surah_number}}/{{ayah_number}}/next": "scripture",
    f"POST {_C}/challenge/{{child}}/practised": "learner_record",
    f"GET {_C}/challenge/{{child}}": "learner_record",
    f"DELETE {_C}/challenge/{{child}}": "learner_record",
    f"GET {_C}/teaching/sheet/{{surah_number}}": "scripture",
    f"GET {_C}/reflection/prompts": "scholar_approved",
    f"GET {_C}/check-in/questions": "platform",
    #  M36 (W1814, W1815; held: hold H01 with H02 and H03) - the rules a scholar approved, the adult's feedback, and
    #  the circle's own counts
    f"GET {_C}/companion/{{child}}": ("scholar_approved", {"feedback": "adult_words"}),
    f"POST {_C}/companion/{{child}}/feedback": ("scholar_approved", {"feedback": "adult_words"}),
    f"DELETE {_C}/companion/{{child}}/feedback": "platform",
    f"POST {_C}/circle": "platform",
    f"POST {_C}/circle/portions": "platform",
    f"GET {_C}/circle/total": "platform",
    f"DELETE {_C}/circle": "platform",
    #  W1900 (P6.2 clause 1; integration, 5 Dec 2026) - api/qep_admin.py, the admin console: the platform's own
    #  accounts, roles, settings and history of admin acts, never scripture, a translation or teaching
    f"GET {_Q}/admin/accounts": "platform",
    f"GET {_Q}/admin/actions": "platform",
    f"GET {_Q}/admin/settings": "platform",
    f"POST {_Q}/admin/settings": "platform",
    f"POST {_Q}/admin/accounts/{{username}}/role": "platform",
    f"POST {_Q}/admin/accounts/{{username}}/suspend": "platform",
    f"POST {_Q}/admin/accounts/{{username}}/unsuspend": "platform",
    f"POST {_Q}/admin/accounts/{{username}}/second-factor/reset": "platform",
    #  G46 (W1901, P6.1 clauses 3-4) - api/qep_identity.py: the teacher's own view (the onboarding record is the
    #  Owner's words about the teacher, the platform's record; a circle's facts are its learners' records and an
    #  instruction the educator's own words) and an institution's own space (the platform's record of who is in it)
    f"GET {_Q}/teacher": "platform",
    f"GET {_Q}/teacher/circles/{{circle_id}}": ("learner_record", {"facts": "learner_record",
                                                                  "instruction": "educator_words"}),
    f"GET {_Q}/institutions": "platform",
    f"GET {_Q}/institutions/{{institution_id}}": "platform",
    f"POST {_Q}/institutions/{{institution_id}}/members": "platform",
    f"POST {_Q}/institutions/{{institution_id}}/circles": "platform",
    f"GET {_Q}/admin/identity": "platform",
    #  G46 (W1922, P6.12) - integrations/lti_launch.py: a launch's answer is where the person lands, the platform's own
    f"POST {_Q}/launch": "platform",
    #  G48 (W1902 + X11, W1904; P6.2 clauses 2, 5) - api/qep_moderation.py: moderation's cases, decisions and appeals are
    #  the platform's record of people's acts; the translator workflow's strings are interface text, never sacred text
    f"POST {_Q}/moderation/reports": "platform",
    f"GET {_Q}/moderation/reports/mine": "platform",
    f"GET {_Q}/moderation/queue": "platform",
    f"POST {_Q}/moderation/cases/{{case_id}}/decision": "platform",
    f"POST {_Q}/moderation/decisions/{{decision_id}}/appeal": "platform",
    f"POST {_Q}/moderation/appeals/{{appeal_id}}/decision": "platform",
    f"GET {_Q}/translations": "platform",
    f"GET {_Q}/translations/{{locale}}/work": "platform",
    f"POST {_Q}/translations/{{locale}}/proposals": "platform",
    f"POST {_Q}/translations/{{locale}}/proposals/{{proposal_id}}/review": "platform",
    f"GET {_Q}/admin/moderation": "platform",
    f"GET {_Q}/admin/counts": "platform",
    #  G52 (W1916, W1917; P6.8) - api/qep_teaching.py: live teaching sessions, held (H15). A session, its room, its
    #  materials (references only), its breakouts and its made-up records are the platform's own records; a typed line
    #  and whiteboard text are the session's people's own words
    f"GET {_Q}/teaching": "platform",
    f"POST {_Q}/teaching": "platform",
    f"GET {_Q}/teaching/{{teaching_id}}": "platform",
    f"POST {_Q}/teaching/{{teaching_id}}/cancel": "platform",
    f"GET {_Q}/teaching/{{teaching_id}}/live": "platform",
    f"POST {_Q}/teaching/{{teaching_id}}/live/join": "platform",
    f"POST {_Q}/teaching/{{teaching_id}}/live/signal": "platform",
    f"GET {_Q}/teaching/{{teaching_id}}/live/signals": "platform",
    f"POST {_Q}/teaching/{{teaching_id}}/live/leave": "platform",
    f"POST {_Q}/teaching/{{teaching_id}}/live/connectivity": "platform",
    f"POST {_Q}/teaching/{{teaching_id}}/live/lines": "session_words",
    f"GET {_Q}/teaching/{{teaching_id}}/live/lines": ("platform", {"lines": "session_words"}),
    f"GET {_Q}/teaching/{{teaching_id}}/live/materials": "platform",
    f"POST {_Q}/teaching/{{teaching_id}}/live/materials": "platform",
    f"GET {_Q}/teaching/{{teaching_id}}/live/breakouts": "platform",
    f"POST {_Q}/teaching/{{teaching_id}}/live/breakouts": "platform",
    f"POST {_Q}/teaching/{{teaching_id}}/live/breakouts/end": "platform",
    f"GET {_Q}/teaching/{{teaching_id}}/records": "platform",
    f"POST {_Q}/teaching/{{teaching_id}}/records/capture": "platform",
    f"POST {_Q}/teaching/{{teaching_id}}/records/transcribe": "platform",
    f"GET {_Q}/teaching/{{teaching_id}}/live/screen": "platform",
    f"POST {_Q}/teaching/{{teaching_id}}/live/screen/start": "platform",
    f"POST {_Q}/teaching/{{teaching_id}}/live/screen/stop": "platform",
    f"GET {_Q}/teaching/{{teaching_id}}/live/board": ("platform", {"items": "session_words"}),
    f"POST {_Q}/teaching/{{teaching_id}}/live/board": "platform",
    f"POST {_Q}/teaching/{{teaching_id}}/live/board/page": "platform",
    #  G51 (W1914, W1915; P6.7) - api/qep_community.py: boards' posts and questions are people's words; an answer a
    #  rostered scholar released through the gate is shown as approved in its exact words, with who released it
    f"GET {_Q}/community/legal": "platform",
    f"GET {_Q}/community/boards": "platform",
    f"GET {_Q}/community/boards/{{board_id}}/posts": ("platform", {"posts": "member_words"}),
    f"POST {_Q}/community/boards/{{board_id}}/posts": ("platform", {"post": "member_words"}),
    f"POST {_Q}/community/posts/{{post_id}}/replies": ("platform", {"reply": "member_words"}),
    f"POST {_Q}/community/posts/{{post_id}}/reactions": "platform",
    f"POST {_Q}/community/posts/{{post_id}}/helpful": "platform",
    f"POST {_Q}/community/posts/{{post_id}}/share": "platform",
    f"GET {_Q}/community/shares/mine": ("platform", {"shares": "member_words"}),
    f"GET {_Q}/community/events": "platform",
    f"POST {_Q}/community/boards/{{board_id}}/events": "member_words",
    f"GET {_Q}/community/events/{{community_event_id}}": "member_words",
    f"POST {_Q}/community/events/{{community_event_id}}/rsvp": "member_words",
    f"POST {_Q}/community/events/{{community_event_id}}/cancel": "member_words",
    f"POST {_Q}/community/scholar/questions": ("platform", {"question": "member_words"}),
    f"GET {_Q}/community/scholar/questions/mine": ("platform", {"questions": "member_words"}),
    f"GET {_Q}/community/scholar/answers": ("platform", {"answers": "scholar_approved"}),
    f"GET {_Q}/community/scholar/queue": ("platform", {"questions": "member_words"}),
    f"POST {_Q}/community/scholar/questions/{{question_id}}/answer": "platform",
    # api/qep_analytics.py (mounted under /api)
    "GET /api/qep/analytics/overview": "platform",
    #  G48 (W1910, P6.5 clauses 4-5) - counts are the platform's own computation, naming no one
    "GET /api/qep/analytics/institution/{institution_id}": "platform",
    "GET /api/qep/analytics/circle/{circle_id}": "platform",
    "GET /api/qep/analytics/permission": "platform",
    "POST /api/qep/analytics/permission": "platform",
}


def role_of(method: str, path: str) -> Optional[Tuple[str, Optional[Dict[str, str]]]]:
    said = ROUTE_ROLES.get(f"{method} {path}")
    if said is None:
        return None
    return (said, None) if isinstance(said, str) else (said[0], dict(said[1]))


def problems() -> list:
    """Every role in the table is a word of ROLES (the guard reads this as well as the answers)."""
    out = []
    for k, v in ROUTE_ROLES.items():
        role, parts = (v, {}) if isinstance(v, str) else v
        for r in [role, *parts.values()]:
            if r not in ROLES:
                out.append(f"{k}: {r!r} is not a role")
    return out


def labelled(response, method: str, path: str):
    """The answer with its role added, when it is a successful JSON object; anything else as it was."""
    said = role_of(method, path)
    if said is None or not isinstance(response, JSONResponse) or not 200 <= response.status_code < 300:
        return response
    try:
        body = json.loads(response.body)
    except ValueError:
        return response
    if not isinstance(body, dict) or "content_role" in body:
        return response
    body["content_role"] = said[0]
    if said[1]:
        body["content_roles"] = said[1]
    headers = {k: v for k, v in response.headers.items() if k.lower() not in ("content-length", "content-type")}
    return JSONResponse(body, status_code=response.status_code, headers=headers, background=response.background)


class RoledRoute(APIRoute):
    """A route whose successful JSON answer says its content role (W1772)."""

    def get_route_handler(self):
        inner = super().get_route_handler()
        methods = sorted(self.methods or [])
        method, path = (methods[0] if methods else "GET"), self.path

        async def handler(request):
            return labelled(await inner(request), method, path)
        return handler
