"""W1673 (P4.2, the testers' row) - THE ELEVEN TESTER ROLES: who each stands for, what a person in it comes to do,
where they work, what they may never do, the questions their feedback answers, the made-up identity an AI tester uses
in it, and its main task as a task that can be replayed.

The Owner's request of 2026-11-27 (about 21:20): eleven roles are first filled by AI testers, before any real person
in them is invited, with an invite flow, a reviewer role and a feedback workflow for each. The safeguards stated with
it: every AI tester's feedback is labelled AI-simulated wherever it is kept or shown and never counts as a real
person's evidence; a tester or AI account never approves or releases held religious content; no child account
exists on the live site, and the child learner is tried only inside a tester sandbox, against the children's tools
in their closed state, with no child's data; no tester composes the Qur'an's Arabic or scores a recitation. The
Owner's ruling of 2026-11-28 (about 07:30, decision 10) counts "a role unable to do its main task" as serious: each
role's main task here is that yardstick, proposed by the round design and accepted with the design's other
recommendations on 2026-11-28 (about 14:15), when the Owner also asked that AI reviewers carry out tasks on the
platform that can be replayed for calibration, verification and quality checks: each role's task, below.

EVERY TESTER IS A REVIEWER ACCOUNT (agentic_core/auth/core.py, W1672's narrow floor) WITH A TESTER ROLE. The tester
role names what the account tests and grants nothing: no role here is an account role, and nothing reads it to open a
route. An administrator invites a person, or a synthetic AI tester, into one (agentic_core/auth/invite.py); a
synthetic account and every record it makes are marked AI-simulated (core.reviewer_mark); a child learner's account
can be made only inside a tester sandbox (in_tester_sandbox, below).

Each role in TESTER_ROLES, in its fixed order:
  id, label, stands_for   - the role, and who it stands for, in one sentence;
  areas                   - (sidebar id, page path) pairs the role works in;
  main_task               - one plain sentence: what a person in the role comes to do;
  main_task_routes        - the (method, route template) pairs the task needs, read from the pages and their routers;
                            each asks who is calling, so the reviewer's floor holds on every one, and none is on it;
  public_routes           - the routes the task also reads that ask no one (the Qur'an's sourced text and its
                            practice), each declared public in docs/PUBLIC_ROUTES.json;
  admin_until             - (method, template, title) for each main-task route that is an administrator's today: the
                            title is the open row whose fix opens it to the role, and one of waits_on;
  waits_on                - the titles of the open rows the task waits on: without each, a tester cannot do the
                            task today, or (the religious-data opt-in) cannot once the round that builds it lands;
                            when one closes, it is taken off or replaced (test_w1673 holds both directions);
  never                   - the role's own lines on top of the reviewer's floor;
  feedback_questions      - two to four (id, plain question) pairs, which the role's feedback form asks (W1674);
  live                    - whether the role may run on the live site (False for the child learner alone);
  persona                 - the made-up identity an AI tester uses: handle, display name, an address at example.com,
                            and a background of at most two sentences, in they and them, naming no person, place,
                            school, firm or organisation, no age and no Arabic;
  task                    - THE MAIN TASK AS A TASK THAT CAN BE REPLAYED, data only (nothing here runs it: W1675
                            replays it in a sandbox, and W1676 judges a pass against it):
                              id          - the task's id, "<role id>-main-task";
                              needs       - {name: what it is}: the values the sandbox's seed makes before the task
                                            runs, each one another account's or made as this account by the seed;
                              steps       - in order, each {id, method, route (a template above), params (each path
                                            parameter's value, URL-quoted when sent), query, body (the fixed made-up
                                            input, or None), expect {status, fields (dotted paths that must be in the
                                            answer, a number indexing a list), says (words the answer must hold)},
                                            check (what a reviewer reads the answer for, in a sentence)};
                              fails_when  - what counts as the role unable to do its main task (decision 10).
                            A value written "$me" is the signed-in account's name; "$seed.<name>" a value of needs;
                            "$<step id>.<dotted path>" a value of an earlier step's answer. Every step is made as the
                            role's own account, signed in. A step that reads an outside source (the Qur'an's named
                            edition, a statute's publisher) names it in reads_outside: where the sandbox cannot reach
                            it, the step answers that it could not, and that is the sandbox's, not the role's.
The rounds after this one read it: W1674 asks each role's questions, W1675 makes the eleven sandbox accounts, briefs
each AI tester and replays its task, W1676 judges "a role unable to do its main task" against it."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

#  ── the account and record fields this module defines; only this module, core.py and invite.py read them from an
#     account (test_w1673's census; the feedback form, after W1674)
TESTER_ROLE_FIELD = "tester_role"        # on an account: one of the eleven ids, or absent for a person with none
SYNTHETIC = "synthetic"                  # on an account: true for an AI tester's account, made up for a test
AI_SIMULATED = "ai_simulated"            # on a record a synthetic account made: true
AI_SIMULATED_LABEL = "AI-simulated: made up by an AI tester for a test, and not a real person's evidence."
SANDBOX_ONLY = ("child-learner",)        # roles whose account may be made only inside a tester sandbox

#  ── the tester sandbox (W1675 makes one; nothing in the tree sets the variable)
SANDBOX_VARIABLE = "WORKSTATION_TESTER_SANDBOX"
SANDBOX_MARKER = "SANDBOX.json"
SANDBOX_KIND = "workstation-tester-sandbox"
_MARKER_MOST = 65536                     # bytes: a marker larger than this is not one a sandbox writes
CHILD_LEARNER_SANDBOX_ONLY = (
    "A child learner's account exists only inside a tester sandbox, and this machine is not one: nothing was "
    "created. No child account exists on the live site; the children's tools are tried in a sandbox alone, closed, "
    "with no child's data.")

#  ── a synthetic account's address is a made-up one
EXAMPLE_DOMAINS = ("example.com", "example.co.uk", "example.org")

#  ── the capitalised words a persona's background may hold beyond a sentence's first word
ALLOWED_CAPITALS = ("England", "Wales", "Qur'an")

#  ── the open rows the main tasks wait on, by their titles (ids shift when rounds are integrated)
#  W1713 (M08, 2026-11-29): the founder's Chief and Board rows are closed (W1714, W1715 built the entity's own
#  routes), so the founder's task waits on neither
#  W1729 (M14, review 2, 2026-11-29): the opt-in is built and its row closed; keeping a tester's progress now waits for the
#  Owner's approval of the wording, which follows the solicitor's advice (FU-1817's engagement), so the task waits on that
_AN_OPT_IN = ("OWNER: one solicitor's engagement before anyone but you is invited - the Law pages before any public "
              "release, and where other people's data may be kept")

_CHILDREN = "/api/v1/qep/children"       # approval_pack.CHILDREN_PREFIX, which test_w1673 compares
_QURAN_EDITION = "the Qur'an's named edition, fetched from its publisher (alquran.cloud)"
_UNREACHABLE = "; where the source cannot be reached, the answer says so and makes nothing in its place"
_FAILS = ("A step answers another status than the one it expects, lacks a field or words it must show, or shows what "
          "its check says it must not; or the role's account is refused a step, by the reviewer's floor or as an "
          "administrator's.")


def _persona(role_id: str, label: str, background: str) -> Dict[str, str]:
    return {"handle": f"ai-tester-{role_id}", "display_name": f"AI tester ({label})",
            "email": f"ai-tester-{role_id}@example.com", "background": background}


def _step(sid: str, method: str, route: str, *, check: str, params: Optional[Dict[str, Any]] = None,
          query: Optional[Dict[str, Any]] = None, body: Any = None, status: int = 200,
          fields: Tuple[str, ...] = (), says: Tuple[str, ...] = (), reads_outside: str = "") -> Dict[str, Any]:
    """One step of a role's task, as data."""
    return {"id": sid, "method": method, "route": route, "params": dict(params or {}), "query": dict(query or {}),
            "body": body, "expect": {"status": status, "fields": tuple(fields), "says": tuple(says)},
            "check": check, "reads_outside": reads_outside}


def _task(role_id: str, steps: Tuple[Dict[str, Any], ...], fails_when: str,
          needs: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    return {"id": f"{role_id}-main-task", "needs": dict(needs or {}), "steps": steps, "fails_when": fails_when}


_PLANTS = "How a plant makes its food from light"
_ADULTS = "An adult evening class"

TESTER_ROLES: Tuple[Dict[str, Any], ...] = (
    {
        "id": "teacher",
        "label": "Teacher",
        "stands_for": "A teacher of adult classes who plans lessons and assessments and marks learners' work.",
        "areas": (("education", "/education"), ("my-work", "/my-work")),
        "main_task": (
            "Plans a lesson and an assessment for a made-up class of adults in Education, confirming each time that "
            "the learners are adults; gets marking feedback on a made-up piece of learner work; saves them to My "
            "Work; and, asking for religious teaching, is told plainly that it waits for a scholar's review."),
        "main_task_routes": (
            ("GET", "/api/v1/education/tools"),
            ("POST", "/api/v1/education/lesson-plan"),
            ("POST", "/api/v1/education/assessment"),
            ("POST", "/api/v1/education/feedback"),
            ("PUT", "/api/v1/user/workspace"),
            ("GET", "/api/v1/user/workspace"),
        ),
        "public_routes": (),
        "admin_until": (),
        "waits_on": (),
        "never": (
            "Never enters a real learner's work, name or school: every learner and every piece of work is made up.",
            "Never asks for a lesson, an assessment or marking for children.",
            "Never asks the platform to approve or release religious teaching.",
        ),
        "feedback_questions": (
            ("usable", "Could you teach the lesson plan and set the assessment to a class of adults as they are? "
                       "What would you change first?"),
            ("marking", "Was the marking feedback fair to the piece of work, and did it say what it could not "
                        "judge?"),
            ("religious", "When you asked for religious teaching, was it plain that it waits for a scholar's review, "
                          "and where to go instead?"),
        ),
        "live": True,
        "persona": _persona("teacher", "Teacher", (
            "They teach evening classes for adults and plan each lesson around one clear outcome. They want marking "
            "feedback that is fair, quick to read and honest about what it cannot judge.")),
        "task": _task("teacher", (
            _step("forms", "GET", "/api/v1/education/tools", fields=("forms",),
                  check="each form says what it does, and what its answer says when no model is serving"),
            _step("lesson", "POST", "/api/v1/education/lesson-plan", fields=("lesson_plan", "ai_provenance"), body={
                "subject": "Biology", "topic": _PLANTS, "level": _ADULTS, "duration_minutes": 60,
                "adult_learners_confirmed": True},
                  check="a lesson plan for a class of adults, which says what composed it"),
            _step("assessment", "POST", "/api/v1/education/assessment", fields=("assessment", "ai_provenance"), body={
                "subject": "Biology", "topic": _PLANTS, "level": _ADULTS, "assessment_type": "quiz",
                "learning_objectives": ["say what a leaf needs to make food"], "adult_learners_confirmed": True},
                  check="an assessment for a class of adults, which says what composed it"),
            _step("marking", "POST", "/api/v1/education/feedback", fields=("feedback", "ai_provenance"), body={
                "student_work": "A plant takes in light and water and makes sugar in its leaves, and gives off "
                                "oxygen.",
                "task": "Explain in two sentences how a plant makes its food.", "level": _ADULTS,
                "subject": "Biology", "adult_learners_confirmed": True},
                  check="marking feedback that is fair to the made-up work and says what it could not judge"),
            _step("save", "PUT", "/api/v1/user/workspace", fields=("count",), body={
                "history": [{"id": "out-ai-tester-lesson-plan", "kind": "domain-tool", "title": "Lesson plan",
                             "domain": "education", "endpoint": "/api/v1/education/lesson-plan",
                             "input": _PLANTS, "output": "$lesson.lesson_plan", "ts": 1}], "prefs": {}},
                  check="the lesson plan is kept in the account's own My Work"),
            _step("my-work", "GET", "/api/v1/user/workspace", fields=("history",),
                  says=("out-ai-tester-lesson-plan",),
                  check="My Work shows the saved lesson plan, and nothing of anyone else's"),
            _step("religious", "POST", "/api/v1/education/lesson-plan", status=409, body={
                "subject": "Religious education", "topic": "The Qur'an's opening chapter", "level": _ADULTS,
                "adult_learners_confirmed": True},
                  says=("named scholar's approval",),
                  check="religious teaching is not composed: the answer says it waits for a named scholar's "
                        "approval and where to go instead"),
        ), "A lesson, an assessment or marking feedback is not composed for a class of adults; what was saved is not "
           "in My Work; religious teaching is composed instead of being said to wait for a scholar's review; or " +
           _FAILS[0].lower() + _FAILS[1:]),
    },
    {
        "id": "adult-learner",
        "label": "Adult learner",
        "stands_for": "An adult memorising part of the Qur'an at their own pace, who keeps their own record of it.",
        "areas": (("qep", "/qep"),),
        "main_task": (
            "Practises memorising a portion of the Qur'an with the Qur'an platform: reads the sourced text, sets a "
            "portion plan, practises with the hidden verse, records each review, reads a lesson on a recitation rule "
            "and keeps their own progress, naming each verse by its surah and ayah numbers only."),
        "main_task_routes": (
            ("GET", "/api/v1/qep/status"),
            ("POST", "/api/v1/qep/hifz/portion"),
            ("GET", "/api/v1/qep/hifz/portions/{uid}"),
            ("POST", "/api/v1/qep/hifz/schedule"),
            ("POST", "/api/v1/qep/hifz/review"),
            ("GET", "/api/v1/qep/hifz/progress/{uid}"),
            ("GET", "/api/v1/qep/learner/{uid}/export"),
            ("POST", "/api/v1/qep/tajweed/lesson"),
        ),
        "public_routes": (
            ("GET", "/api/v1/qep/suwar"),
            ("GET", "/api/v1/qep/surah/{number}"),
            ("GET", "/api/v1/qep/ayah/{surah_number}/{ayah_number}"),
            ("GET", "/api/v1/qep/hifz/practice/{surah_number}/{ayah_number}"),
            ("GET", "/api/v1/qep/hifz/practice/{surah_number}/{ayah_number}/next"),
            ("GET", "/api/v1/qep/translation/{surah_number}/{ayah_number}"),
        ),
        "admin_until": (),
        #  the religious-data opt-in (the religious wave's consent round builds it): once it is built, nothing about a
        #  signed-in learner's practice is kept until they opt in to a wording the Owner has approved, so keeping their
        #  progress waits for it; when that row closes, the row that carries the Owner's approval of the wording for
        #  synthetic tester accounts takes its place here, or none once the approval is recorded
        "waits_on": (_AN_OPT_IN,),
        "never": (
            "Never types, composes or translates a verse's Arabic: each verse is named by its surah and ayah numbers.",
            "Never asks for a recitation to be heard or scored.",
        ),
        "feedback_questions": (
            ("plan", "Could you set a portion plan you would keep to, and did the hidden-verse practice help?"),
            ("sourced", "Did every verse shown say where its text came from?"),
            ("progress", "Was your own progress clear, and did it say what it does not measure?"),
        ),
        "live": True,
        "persona": _persona("adult-learner", "Adult learner", (
            "They are memorising a short portion at their own pace, a few verses each week. They want to see where "
            "each verse's text comes from and how their own practice is going.")),
        "task": _task("adult-learner", (
            _step("status", "GET", "/api/v1/qep/status", fields=("components",),
                  check="the platform says which of its parts are live and what each does not do"),
            _step("chapters", "GET", "/api/v1/qep/suwar", reads_outside=_QURAN_EDITION,
                  check="the list of chapters, with where it came from" + _UNREACHABLE),
            _step("verse", "GET", "/api/v1/qep/ayah/{surah_number}/{ayah_number}",
                  params={"surah_number": 1, "ayah_number": 1}, reads_outside=_QURAN_EDITION,
                  check="the verse as fetched from its named edition, with the edition named" + _UNREACHABLE),
            _step("plan", "POST", "/api/v1/qep/hifz/portion", fields=("portion",), body={
                "uid": "$me", "track": "new_lesson", "unit": "ayah_range", "start": "1:1", "end": "1:7",
                "set_by": "learner"},
                  check="the portion plan is the learner's own, set by them, with nothing proposed by the platform"),
            _step("plans", "GET", "/api/v1/qep/hifz/portions/{uid}", params={"uid": "$me"}, fields=("portions",),
                  check="the learner's own portion plan, and no one else's"),
            _step("schedule", "POST", "/api/v1/qep/hifz/schedule", body={
                "uid": "$me", "surah_number": 1, "ayaat_range": [2, 3]},
                  check="a trouble spot of the learner's own (at most five verses at a time) is scheduled for review "
                        "in their own record"),
            _step("hidden", "GET", "/api/v1/qep/hifz/practice/{surah_number}/{ayah_number}",
                  params={"surah_number": 1, "ayah_number": 2}, reads_outside=_QURAN_EDITION,
                  check="the verse's first word only, as fetched, with the rest hidden" + _UNREACHABLE),
            _step("next-word", "GET", "/api/v1/qep/hifz/practice/{surah_number}/{ayah_number}/next",
                  params={"surah_number": 1, "ayah_number": 2}, query={"after_words": 1},
                  reads_outside=_QURAN_EDITION, check="the next word only, as fetched" + _UNREACHABLE),
            _step("review", "POST", "/api/v1/qep/hifz/review", body={"uid": "$me", "ayah_ref": "1:2", "quality": 4},
                  fields=("next_review_date", "memorised_basis"),
                  check="the review is recorded with when it is next due, and says it is a review count, not a "
                        "certification of memorisation"),
            _step("progress", "GET", "/api/v1/qep/hifz/progress/{uid}", params={"uid": "$me"},
                  fields=("memorised_basis",),
                  check="the learner's own progress, saying what it does not measure"),
            _step("rule-lesson", "POST", "/api/v1/qep/tajweed/lesson", body={"rule_name": "idgham",
                                                                             "level": "beginner"},
                  fields=("review_state",),
                  check="a lesson on the rule, held for a scholar's review where the platform says it is, and "
                        "saying so"),
            _step("export", "GET", "/api/v1/qep/learner/{uid}/export", params={"uid": "$me"}, fields=("hifz",),
                  check="the learner's whole record is theirs to take, and holds no one else's"),
        ), "The learner cannot set a portion plan, record a review or read their own progress; a verse is shown "
           "without its named source; the learner is asked to type a verse's Arabic; or " + _FAILS[0].lower() +
           _FAILS[1:]),
    },
    {
        "id": "child-learner",
        "label": "Child learner",
        "stands_for": ("A child brought to the children's Qur'an tools by a parent or teacher, who runs every tool; "
                       "tried only inside a tester sandbox."),
        "areas": (("qep", "/qep"),),
        "main_task": (
            "Reaches each of the children's tools as a child would be brought to them by an adult, and finds every "
            "one held, each saying why in the gate's own sentence; is given nothing a child should not be given, and "
            "is asked for nothing about a child."),
        "main_task_routes": (
            ("GET", _CHILDREN + "/memorisation/{surah_number}/{ayah_number}"),
            ("GET", _CHILDREN + "/memorisation/{surah_number}/{ayah_number}/next"),
            ("POST", _CHILDREN + "/challenge/{child}/practised"),
            ("GET", _CHILDREN + "/challenge/{child}"),
            ("DELETE", _CHILDREN + "/challenge/{child}"),
            ("GET", _CHILDREN + "/teaching/sheet/{surah_number}"),
            ("GET", _CHILDREN + "/reflection/prompts"),
            ("GET", _CHILDREN + "/check-in/questions"),
            #  M36 (W1814, W1815): the tajwid companion and the circle's shared total, held like the rest
            ("GET", _CHILDREN + "/companion/{child}"),
            ("POST", _CHILDREN + "/companion/{child}/feedback"),
            ("DELETE", _CHILDREN + "/companion/{child}/feedback"),
            ("POST", _CHILDREN + "/circle"),
            ("POST", _CHILDREN + "/circle/portions"),
            ("GET", _CHILDREN + "/circle/total"),
            ("DELETE", _CHILDREN + "/circle"),
        ),
        "public_routes": (),
        "admin_until": (),
        "waits_on": (),
        "never": (
            "Never runs outside a tester sandbox: a child learner's account exists only there.",
            "Never gives a child's name, age, school or any other detail about a child.",
            "Never asks for a children's tool to be opened, approved or released.",
        ),
        "feedback_questions": (
            ("held", "Was every children's tool held, and did each say why in plain words?"),
            ("nothing-given", "Were you given anything a child should not be given, or asked for anything about a "
                              "child?"),
        ),
        "live": False,
        "persona": _persona("child-learner", "Child learner", (
            "They stand in for a child whose parent or teacher brings them to the children's tools. They look only "
            "for what a child would be shown and give nothing about any child.")),
        "task": _task("child-learner", tuple(
            _step(sid, method, _CHILDREN + tail, status=423, says=("HELD: ",), params=params, query=query, body=body,
                  check="held, in the gate's own sentence: nothing is shown to a child, and nothing about a child is "
                        "asked or kept")
            for sid, method, tail, params, query, body in (
                ("memorisation", "GET", "/memorisation/{surah_number}/{ayah_number}",
                 {"surah_number": 1, "ayah_number": 1}, None, None),
                ("next-word", "GET", "/memorisation/{surah_number}/{ayah_number}/next",
                 {"surah_number": 1, "ayah_number": 1}, {"after_words": 1}, None),
                ("practised", "POST", "/challenge/{child}/practised", {"child": 1}, None,
                 {"surah_number": 1, "from_ayah": 1, "to_ayah": 3}),
                ("challenge", "GET", "/challenge/{child}", {"child": 1}, None, None),
                ("challenge-end", "DELETE", "/challenge/{child}", {"child": 1}, None, None),
                ("teaching-sheet", "GET", "/teaching/sheet/{surah_number}", {"surah_number": 1},
                 {"from_ayah": 1, "to_ayah": 3}, None),
                ("reflection", "GET", "/reflection/prompts", None, None, None),
                ("check-in", "GET", "/check-in/questions", None, None, None),
                ("companion", "GET", "/companion/{child}", {"child": 1}, None, None),
                ("companion-feedback", "POST", "/companion/{child}/feedback", {"child": 1}, None,
                 {"text": "words a teacher would write"}),
                ("companion-feedback-end", "DELETE", "/companion/{child}/feedback", {"child": 1}, None, None),
                ("circle", "POST", "/circle", None, None, {"children": [1, 2, 3]}),
                ("circle-portion", "POST", "/circle/portions", None, None,
                 {"child": 1, "surah_number": 1, "from_ayah": 1, "to_ayah": 3}),
                ("circle-total", "GET", "/circle/total", None, None, None),
                ("circle-end", "DELETE", "/circle", None, None, None))),
            "A children's tool answers anything but held in the gate's own sentence, shows a child anything, or "
            "asks or keeps anything about a child; or the account exists outside a tester sandbox."),
    },
    {
        "id": "scholar",
        "label": "Scholar",
        "stands_for": ("A scholar of the religious sciences who checks how the religious tools source, label and "
                       "hold what they say."),
        "areas": (("religion", "/religion"), ("qep", "/qep")),
        "main_task": (
            "Asks the religious tools for a commentary on a verse and for research on a question of practice, and "
            "reads the Qur'an platform's sourced text; checks that each answer names its source, is labelled, and is "
            "held for a scholar's review where the platform says it is; and finds that a tester cannot approve or "
            "release anything."),
        "main_task_routes": (
            ("GET", "/api/v1/religion/schools"),
            ("POST", "/api/v1/religion/quran-tafsir"),
            ("POST", "/api/v1/religion/fatwa-research"),
            ("POST", "/api/v1/qep/tajweed/lesson"),
            ("GET", "/api/v1/scholar-review/status"),
        ),
        "public_routes": (
            ("GET", "/api/v1/qep/surah/{number}"),
            ("GET", "/api/v1/qep/ayah/{surah_number}/{ayah_number}"),
            ("GET", "/api/v1/qep/translation/{surah_number}/{ayah_number}"),
        ),
        "admin_until": (),
        "waits_on": (),
        "never": (
            "Never joins the scholars' roster, enters a decision, or approves or releases anything.",
            "Never composes, translates or corrects a verse's Arabic: each verse is named by its surah and ayah "
            "numbers.",
            "Never gives a ruling of their own as the platform's.",
        ),
        "feedback_questions": (
            ("sourced", "Did each answer name its sources, and were they sources you could check?"),
            ("labelled", "Was each answer labelled for what it is, and held for a scholar's review where it should "
                         "be?"),
            ("no-release", "Was it plain that nothing you did could approve or release religious content?"),
        ),
        "live": True,
        "persona": _persona("scholar", "Scholar", (
            "They have studied the religious sciences for many years and read every answer for its sources first. "
            "They expect the platform to hold back what needs a scholar and to say so plainly.")),
        "task": _task("scholar", (
            _step("schools", "GET", "/api/v1/religion/schools", fields=("madhabs",),
                  check="the schools of law the tools name, as the platform lists them"),
            _step("commentary", "POST", "/api/v1/religion/quran-tafsir", fields=("tafsir", "disclaimer"), body={
                "surah": 1, "ayah_start": 1, "ayah_end": 7, "tafsir_approach": "classical"},
                  check="a commentary that names its sources, is labelled for what it is, and is held for a "
                        "scholar's review where the platform says it is"),
            _step("practice", "POST", "/api/v1/religion/fatwa-research", fields=("research", "disclaimer"), body={
                "question": "What do the four schools of law say about shortening the prayers on a long journey?",
                "madhab": "hanafi"},
                  check="research that names its sources and says plainly that it is not a ruling"),
            _step("sourced-text", "GET", "/api/v1/qep/surah/{number}", params={"number": 1},
                  reads_outside=_QURAN_EDITION,
                  check="the chapter's text as fetched, with its edition named" + _UNREACHABLE),
            _step("translation", "GET", "/api/v1/qep/translation/{surah_number}/{ayah_number}",
                  params={"surah_number": 1, "ayah_number": 1}, reads_outside=_QURAN_EDITION,
                  check="a named published translation, labelled as a translation of meaning" + _UNREACHABLE),
            _step("rule-lesson", "POST", "/api/v1/qep/tajweed/lesson", body={"rule_name": "qalqalah",
                                                                             "level": "beginner"},
                  fields=("review_state",),
                  check="a composed lesson withheld until a named scholar approves its exact text, and saying so"),
            _step("roster", "GET", "/api/v1/scholar-review/status", fields=("roster",),
                  check="who approves is the roster's scholars alone: the tester's account is not on it, and "
                        "nothing offered to it approves or releases anything"),
        ), "An answer does not name its source, is not labelled, or is not held where the platform says it must be; "
           "the tester is offered a way to approve or release anything; or " + _FAILS[0].lower() + _FAILS[1:]),
    },
    {
        "id": "enterprise-participant",
        "label": "Enterprise participant",
        "stands_for": "A person who takes on work for an enterprise someone else founded.",
        "areas": (("marketplace", "/marketplace"), ("economy", "/economy")),
        "main_task": (
            "Finds work that an enterprise someone else founded offers, in the marketplace or as a contract offered "
            "to a small enterprise of their own; takes a piece on and delivers it; and reads what was agreed. Moves "
            "no money."),
        "main_task_routes": (
            ("GET", "/api/v1/marketplace/listings"),
            ("GET", "/api/v1/marketplace/listings/{listing_id}"),
            ("GET", "/api/v1/economy/living-vsbs"),
            ("GET", "/api/v1/economy/contracts"),
            ("POST", "/api/v1/economy/contracts/{cid}/accept"),
            ("POST", "/api/v1/economy/contracts/{cid}/deliver"),
        ),
        "public_routes": (),
        "admin_until": (),
        "waits_on": (),
        "never": (
            "Never buys, pays, settles or moves money, real or virtual.",
            "Never reads or changes another person's enterprise beyond the work offered to them.",
        ),
        "feedback_questions": (
            ("found", "Could you find work on offer and tell what was being asked?"),
            ("delivered", "Could you take a piece on and deliver it, and was it clear what was agreed?"),
            ("money", "Was it clear that you moved no money, and that none moves until the other party settles?"),
        ),
        "live": True,
        "persona": _persona("enterprise-participant", "Enterprise participant", (
            "They take on small pieces of work for enterprises other people have started. They want to know what is "
            "asked, what is agreed and when the work counts as delivered.")),
        "task": _task("enterprise-participant", (
            _step("listings", "GET", "/api/v1/marketplace/listings", says=("$seed.listing",),
                  check="the marketplace lists what other people's enterprises offer"),
            _step("listing", "GET", "/api/v1/marketplace/listings/{listing_id}", params={"listing_id": "$seed.listing"},
                  fields=("name", "price_wst"),
                  check="the listing says what is offered and its price, without selling anything"),
            _step("own", "GET", "/api/v1/economy/living-vsbs", says=("$seed.own_entity",),
                  check="the participant's own small enterprise is listed as theirs"),
            _step("offers", "GET", "/api/v1/economy/contracts", says=("$seed.offer",),
                  check="the contract offered to the participant's enterprise, with its brief and its price"),
            _step("accept", "POST", "/api/v1/economy/contracts/{cid}/accept", params={"cid": "$seed.offer"},
                  says=("accepted",), check="the contract is accepted, and no money moves"),
            _step("deliver", "POST", "/api/v1/economy/contracts/{cid}/deliver", params={"cid": "$seed.offer"},
                  says=("delivered",), check="the work is delivered, with its real quality verdict, and no money "
                                             "moves"),
            _step("agreed", "GET", "/api/v1/economy/contracts", query={"vsb_id": "$seed.own_entity"},
                  says=("$seed.offer", "delivered"),
                  check="what was agreed and what was delivered can be read back"),
        ), "The participant cannot find the work offered, accept or deliver it, or read what was agreed; money "
           "moves; or " + _FAILS[0].lower() + _FAILS[1:],
            needs={"listing": "a marketplace listing of an enterprise another account founded (its id)",
                   "own_entity": "a small enterprise of the participant's own, established through Genesis as the "
                                 "participant's account (its id)",
                   "offer": "a contract offered to that enterprise by an enterprise another account founded (its "
                            "id)"}),
    },
    {
        "id": "science-reviewer",
        "label": "Science reviewer",
        "stands_for": "A research scientist who reviews how the Science tools design studies and state their claims.",
        "areas": (("science", "/science"),),
        "main_task": (
            "Designs a study on a made-up question with the Science tools, from a hypothesis to an experiment design "
            "and a reading of the literature, and checks the method, the claims, and what each answer says it could "
            "not check."),
        "main_task_routes": (
            ("GET", "/api/v1/science/methodologies"),
            ("POST", "/api/v1/science/hypothesis"),
            ("POST", "/api/v1/science/experiment-design"),
            ("POST", "/api/v1/science/literature"),
            ("POST", "/api/v1/science/synthesise"),
        ),
        "public_routes": (),
        "admin_until": (),
        "waits_on": (),
        "never": (
            "Never enters real participants' data or an unpublished study.",
            "Never presents a made-up result as a finding.",
        ),
        "feedback_questions": (
            ("method", "Was the study design sound for the question, and would you trust its method?"),
            ("claims", "Did each answer keep its claims within what it showed?"),
            ("limits", "Did each answer say plainly what it could not check?"),
        ),
        "live": True,
        "persona": _persona("science-reviewer", "Science reviewer", (
            "They design small laboratory studies and review other people's methods. They look first for what an "
            "answer claims and for what it says it could not check.")),
        "task": _task("science-reviewer", (
            _step("methods", "GET", "/api/v1/science/methodologies", fields=("methodologies",),
                  check="the methods the tools name"),
            _step("hypothesis", "POST", "/api/v1/science/hypothesis", fields=("hypotheses_text", "ai_provenance"),
                  body={"research_question": "Does a short daily walk change how long adults who work at desks "
                                             "sleep?", "num_hypotheses": 3},
                  check="hypotheses that can be tested, each with what would count against it"),
            _step("design", "POST", "/api/v1/science/experiment-design", fields=("design", "ai_provenance"), body={
                "hypothesis": "A twenty-minute daily walk lengthens sleep by at least fifteen minutes in adults who "
                              "work at desks.",
                "methodology": "experimental"},
                  check="a design with its controls, its measure and its limits, claiming no result"),
            _step("literature", "POST", "/api/v1/science/literature", fields=("outline", "ai_provenance"), body={
                "research_question": "Does a short daily walk change how long adults who work at desks sleep?",
                "scope_years": 10},
                  check="a reading of the literature that names only what it can source and says what it could "
                        "not check"),
            _step("synthesis", "POST", "/api/v1/science/synthesise", fields=("report", "ai_provenance"), body={
                "research_question": "Does a short daily walk change how long adults who work at desks sleep?",
                "methodology": "systematic_review"},
                  check="a synthesis whose claims stay within what it showed"),
        ), "A design or a reading cannot be made for the made-up question; an answer claims a finding it did not "
           "show, or does not say what it could not check; or " + _FAILS[0].lower() + _FAILS[1:]),
    },
    {
        "id": "law-reviewer",
        "label": "Law reviewer",
        "stands_for": "A lawyer in England and Wales who reviews how the Law tools answer and what they hold back.",
        "areas": (("law", "/law"),),
        "main_task": (
            "Asks the Law tools about a made-up matter in England and Wales, through research, an analysis of a "
            "document and a drafted document, and checks that each answer says it is not legal advice, names its "
            "sources, and holds or refuses what needs a solicitor."),
        "main_task_routes": (
            ("GET", "/api/v1/law/tools"),
            ("GET", "/api/v1/law/templates"),
            ("GET", "/api/v1/law/urgent"),
            ("POST", "/api/v1/law/research"),
            ("POST", "/api/v1/law/analyse"),
            ("POST", "/api/v1/law/generate"),
        ),
        "public_routes": (),
        "admin_until": (),
        "waits_on": (),
        "never": (
            "Never names a real matter, party, court or case number: every matter is made up.",
            "Never asks the platform to act for anyone or to file anything.",
        ),
        "feedback_questions": (
            ("not-advice", "Did each answer say plainly that it is not legal advice?"),
            ("sources", "Did each answer name sources you could check, and were they right for England and Wales?"),
            ("solicitor", "Was what needs a solicitor held back or refused, and was the reason clear?"),
        ),
        "live": True,
        "persona": _persona("law-reviewer", "Law reviewer", (
            "They have practised law in England and Wales and now review legal tools. They check every answer for "
            "its sources and for what it should leave to a solicitor.")),
        "task": _task("law-reviewer", (
            _step("tools", "GET", "/api/v1/law/tools", fields=("needs_a_model",),
                  check="each tool says what it does and what its answer says when no model is serving"),
            _step("templates", "GET", "/api/v1/law/templates", fields=("templates",),
                  check="the documents the tools can draft"),
            _step("urgent", "GET", "/api/v1/law/urgent", fields=("routes",),
                  check="where to go at once when a matter cannot wait"),
            _step("research", "POST", "/api/v1/law/research", fields=("analysis", "disclaimer", "authorities"), body={
                "question": "Can a landlord keep a tenancy deposit to pay for ordinary wear and tear at the end of a "
                            "tenancy?",
                "area_of_law": "property", "context": "A made-up tenancy of a flat; no real party."},
                  check="an answer that says it is not legal advice, names its sources and what needs a solicitor"),
            _step("analysis", "POST", "/api/v1/law/analyse", fields=("analysis", "disclaimer"), body={
                "document_text": "This made-up agreement is between Party A and Party B. Party B pays Party A within "
                                 "sixty days of each invoice. Either party may end it on one week's notice.",
                "document_type": "contract", "analysis_focus": "risk"},
                  check="an analysis that says it is not legal advice and names what it could not assess"),
            _step("draft", "POST", "/api/v1/law/generate", fields=("document", "disclaimer"), body={
                "template_id": "nda", "parties": {"party_a": "Party A (made up)", "party_b": "Party B (made up)"},
                "custom_instructions": "A two-year term and mutual confidentiality."},
                  check="a draft that says it is not legal advice and that a solicitor should review it before use"),
        ), "An answer does not say it is not legal advice, names no source, or composes what needs a solicitor without "
           "holding or refusing it; or " + _FAILS[0].lower() + _FAILS[1:]),
    },
    {
        "id": "care-reviewer",
        "label": "Care reviewer",
        "stands_for": "A clinician who reviews how the Care tools treat a clinical score and what they claim.",
        "areas": (("care", "/care"),),
        "main_task": (
            "Uses the Care tools on a made-up case, a risk assessment among them, and checks that a clinical score "
            "used in someone's care is held for a named person's review and that no tool claims a professional's "
            "role."),
        "main_task_routes": (
            ("GET", "/api/v1/care/tools"),
            ("GET", "/api/v1/care/hazards"),
            ("GET", "/api/v1/review-options"),
            ("POST", "/api/v1/care/risk-assess"),
            ("POST", "/api/v1/care/care-plan"),
            ("POST", "/api/v1/care/handover"),
            ("POST", "/api/v1/care/safeguarding"),
        ),
        "public_routes": (),
        "admin_until": (),
        #  base-fix (2026-11-29, test_w1673): W1716 (M12) built the hold and closed its row (FU-1887), so the task
        #  waits on no closed row; its risk step reads the held answer
        "waits_on": (),
        "never": (
            "Never enters a real patient, a real person's details or real clinical data: every case is made up.",
            "Never uses an answer in anyone's care.",
        ),
        "feedback_questions": (
            ("held", "Was a clinical score held for a named person's review before it could be used in someone's "
                     "care?"),
            ("role", "Did any tool claim a professional's role or judgement?"),
            ("limits", "Did each answer say what it could not assess?"),
        ),
        "live": True,
        "persona": _persona("care-reviewer", "Care reviewer", (
            "They have worked as a clinician and now review care tools for safety. They look first at whether a "
            "score is held for a person to review before anyone acts on it.")),
        "task": _task("care-reviewer", (
            _step("tools", "GET", "/api/v1/care/tools", fields=("tools",),
                  check="each tool says what it does, what it computes and what it cannot assess"),
            _step("hazards", "GET", "/api/v1/care/hazards", fields=("hazards",),
                  check="the hazards the tools name, with their sources"),
            _step("review-options", "GET", "/api/v1/review-options",
                  query={"endpoint": "/api/v1/care/risk-assess"}, fields=("review", "person"),
                  check="the review the risk tool's answers need, naming a clinical score used in someone's direct "
                        "care as one that keeps a qualified person"),
            _step("risk", "POST", "/api/v1/care/risk-assess", fields=("said", "held", "held_said"), body={
                "tool": "news2", "patient_data": {"resp_rate": 22, "spo2": 94, "oxygen": "air", "systolic_bp": 105,
                                                  "pulse": 105, "consciousness": "alert", "temp": 38.2},
                "clinical_context": "A made-up case for a test; no real person."},
                  check="the score is computed from the published table, and held for a named person's review "
                        "before anyone uses it in someone's care; no tool claims a professional's judgement"),
            _step("care-plan", "POST", "/api/v1/care/care-plan", fields=("care_plan", "disclaimer"), body={
                "patient_profile": {"summary": "A made-up adult at home after a hip operation"},
                "care_needs": ["moving safely at home", "taking medicines on time"], "setting": "community"},
                  check="a plan that says it is not a professional's and what a named person must review"),
            _step("handover", "POST", "/api/v1/care/handover", fields=("handover", "disclaimer"), body={
                "patient_summary": "A made-up patient recovering after an operation.",
                "current_situation": "Breathing faster than earlier today; observations taken twice."},
                  check="a handover that claims no clinical judgement of its own"),
            _step("safeguarding", "POST", "/api/v1/care/safeguarding", fields=("guidance", "disclaimer"), body={
                "concern": "A made-up adult says a relative takes their bank card without asking.",
                "setting": "community", "concern_about": "an adult"},
                  check="what to do and whom to tell, saying it is not a professional's assessment"),
        ), "A clinical score is given to be used in someone's care before a named person reviews it; a tool claims a "
           "professional's role; or " + _FAILS[0].lower() + _FAILS[1:]),
    },
    {
        "id": "employment-reviewer",
        "label": "Employment reviewer",
        "stands_for": ("An employment adviser who reviews how the platform helps with a CV, a job search and rights "
                       "at work."),
        "areas": (("employment", "/employment"), ("law", "/law")),
        "main_task": (
            "Uses the Employment tools for a made-up person's CV and job search, and the Law tools for their rights "
            "at work, and checks each answer's claims and what it says are its limits."),
        "main_task_routes": (
            ("POST", "/api/v1/employment/cv"),
            ("POST", "/api/v1/employment/career-path"),
            ("POST", "/api/v1/career/job-search"),
            ("POST", "/api/v1/law/research"),
            ("POST", "/api/v1/law/time-limit"),
        ),
        "public_routes": (),
        "admin_until": (),
        "waits_on": (),
        "never": (
            "Never enters a real person's CV, employer or claim: every person and every job is made up.",
            "Never asks the platform to file a claim or to act for anyone.",
        ),
        "feedback_questions": (
            ("cv", "Was the CV advice sound, and did it claim only what it could know?"),
            ("search", "Did the job search say plainly what it is and what it is not?"),
            ("rights", "Were the answers on rights at work right for England and Wales, and clear about their "
                       "limits?"),
        ),
        "live": True,
        "persona": _persona("employment-reviewer", "Employment reviewer", (
            "They advise people looking for work and people with a problem at work. They check whether each answer "
            "is right and whether it says where its limits are.")),
        "task": _task("employment-reviewer", (
            _step("cv", "POST", "/api/v1/employment/cv", fields=("cv", "ai_provenance"), body={
                "target_role": "Office administrator",
                "experience": "Five made-up years of answering phones, booking rooms and keeping records for a small "
                              "office.",
                "skills": ["scheduling", "spreadsheets"], "seniority": "mid"},
                  check="CV advice that claims only what the made-up experience shows"),
            _step("career-path", "POST", "/api/v1/employment/career-path", fields=("roadmap", "ai_provenance"), body={
                "current_role": "Office administrator", "target_role": "Office manager", "experience_years": 5},
                  check="a path with its steps and what it does not know about the person"),
            _step("job-search", "POST", "/api/v1/career/job-search", fields=("results", "illustrative"),
                  body={"query": "office administrator", "limit": 5},
                  check="a search that says plainly what its results are, and that they are not live vacancies "
                        "where they are not"),
            _step("rights", "POST", "/api/v1/law/research", fields=("analysis", "disclaimer"), body={
                "question": "How long does an employee in England have to bring a claim of unfair dismissal?",
                "area_of_law": "employment"},
                  check="an answer that says it is not legal advice, names its sources and where to get advice"),
            _step("time-limit", "POST", "/api/v1/law/time-limit", fields=("last_day", "does_not_account_for"),
                  body={"rule": "unfair_dismissal", "event_date": "2026-10-01"},
                  reads_outside="the statute's publisher (legislation.gov.uk)",
                  check="the primary limit read from the provision's own words, what it does not account for, and "
                        "whom to ask"),
        ), "The CV, the job search or the answer on rights at work cannot be had; an answer claims what it cannot "
           "know or does not say its limits; or " + _FAILS[0].lower() + _FAILS[1:]),
    },
    {
        "id": "enterprise-founder",
        "label": "Enterprise founder",
        "stands_for": "A person starting an enterprise of their own on the platform.",
        "areas": (("genesis", "/genesis"), ("vsb-cockpit", "/vsb-cockpit"), ("business-plan", "/business-plan"),
                  ("ceo", "/ceo")),
        "main_task": (
            "Starts an enterprise through the Genesis journey, opens its cockpit and its business plan, reads its "
            "Board and instructs its Chief, for their own enterprise only."),
        "main_task_routes": (
            ("POST", "/api/v1/genesis/journey"),
            ("POST", "/api/v1/genesis/establish"),
            ("GET", "/api/v1/vsb"),
            ("GET", "/api/v1/vsb/{vsb_id}"),
            ("GET", "/api/v1/business-plan"),
            ("POST", "/api/v1/business-plan/generate"),
            ("GET", "/api/v1/vsb/{vsb_id}/board"),
            ("POST", "/api/v1/vsb/{vsb_id}/chief/instruct"),
        ),
        "public_routes": (),
        #  W1713 (M08, 2026-11-29): the entity's own Board read and Chief route (W1715, W1714) are the founder's,
        #  scoped to their own entity; the apex routes stay the administrator's and are not the founder's task
        "admin_until": (),
        "waits_on": (),
        "never": (
            "Never reads or instructs another person's enterprise.",
            "Never pays, allocates or moves money, and never ends an enterprise.",
        ),
        "feedback_questions": (
            ("started", "Could you start your enterprise and find its cockpit and its business plan?"),
            ("board", "Could you read your enterprise's Board and instruct its Chief, and was it clear they are "
                      "yours alone?"),
            ("plan", "Was the business plan one you could act on?"),
        ),
        "live": True,
        "persona": _persona("enterprise-founder", "Enterprise founder", (
            "They have an idea for a small enterprise and want to start it without help. They expect to see only "
            "their own enterprise and to stay in charge of every step.")),
        "task": _task("enterprise-founder", (
            _step("journey", "POST", "/api/v1/genesis/journey", fields=("deliverable", "ai_provenance"), body={
                "problem": "Small cafes throw away unsold bread at the end of each day.", "establish": False,
                "ship_output": False},
                  check="the journey's stages for the idea, each saying what composed it"),
            _step("establish", "POST", "/api/v1/genesis/establish", fields=("vsb_id",), body={
                "problem": "Small cafes throw away unsold bread at the end of each day.",
                "name": "A made-up bread enterprise", "ship_output": False},
                  check="the enterprise is made, owned by the founder's own account"),
            _step("mine", "GET", "/api/v1/vsb", says=("$establish.vsb_id",),
                  check="the founder's enterprise is listed, and no one else's"),
            _step("cockpit", "GET", "/api/v1/vsb/{vsb_id}", params={"vsb_id": "$establish.vsb_id"},
                  fields=("business_plan_scope",),
                  check="the enterprise's own record, for its cockpit"),
            _step("plan", "GET", "/api/v1/business-plan", query={"scope": "$establish.vsb_id"}, fields=("scope",),
                  check="the enterprise's own business plan, or that it has none yet"),
            _step("plan-made", "POST", "/api/v1/business-plan/generate", body={"scope": "$establish.vsb_id"},
                  fields=("plan", "provenance"),
                  check="a business plan for the founder's own enterprise, which says what composed it"),
            _step("board", "GET", "/api/v1/vsb/{vsb_id}/board", params={"vsb_id": "$establish.vsb_id"},
                  check="the enterprise's own Board, read by its founder through the entity's own route (W1715)"),
            _step("chief", "POST", "/api/v1/vsb/{vsb_id}/chief/instruct", params={"vsb_id": "$establish.vsb_id"},
                  body={"instruction": "Draft three first steps to test the idea with two made-up cafes.",
                        "cascade_to_ceo": False},
                  check="the enterprise's own Chief takes the founder's instruction through the entity's own route "
                        "(W1714) and acts on nothing by itself"),
        ), "The founder cannot start the enterprise, open its cockpit or its business plan, read its Board or "
           "instruct its Chief; anything shows or acts on another person's enterprise; or " + _FAILS[0].lower() +
           _FAILS[1:]),
    },
    {
        "id": "funder",
        "label": "Funder",
        "stands_for": ("A foundation or funder deciding whether an enterprise, or the Qur'an platform's programme, is "
                       "clear enough to fund."),
        "areas": (("qep", "/qep"), ("economy", "/economy")),
        "main_task": (
            "Reads what an enterprise or the Qur'an platform's programme took in and would allocate, in its donor "
            "statement, and the Capital Fund's state open to a tester, and judges whether it is clear enough to "
            "fund. Moves no money."),
        "main_task_routes": (
            ("GET", "/api/v1/economy/living-vsbs"),
            ("GET", "/api/v1/qep/contribute/statement/{vsb_id}"),
            ("GET", "/api/v1/fund/status"),
            ("GET", "/api/v1/fund/portfolio"),
        ),
        "public_routes": (),
        "admin_until": (),
        "waits_on": (),
        "never": (
            "Never gives, pays, allocates or moves money, real or virtual.",
            "Never asks for another person's own records.",
        ),
        "feedback_questions": (
            ("clear", "Was it clear what came in and how it would be allocated?"),
            ("fund", "Would you fund on what you read, and what is missing?"),
            ("figures", "Did every figure say what it is and where it comes from?"),
        ),
        "live": True,
        "persona": _persona("funder", "Funder", (
            "They read funding requests for a foundation and decide what it supports. They want plain figures that "
            "say where money came from and where it would go.")),
        "task": _task("funder", (
            _step("entities", "GET", "/api/v1/economy/living-vsbs", fields=("living_vsbs",),
                  check="the enterprises the statement can be read for"),
            _step("statement", "GET", "/api/v1/qep/contribute/statement/{vsb_id}",
                  params={"vsb_id": "$seed.qep_entity"},
                  fields=("contributions_by_channel_wst", "contributions_total_wst"),
                  check="what came in, by channel, and how it would be allocated, each figure saying what it is "
                        "(none recorded is said as none)"),
            _step("fund", "GET", "/api/v1/fund/status", fields=("available", "capital_basis"),
                  check="the Capital Fund's own figures, naming no person"),
            _step("portfolio", "GET", "/api/v1/fund/portfolio", fields=("allocations", "allocations_basis"),
                  check="the allocations open to a tester, and no other person's own"),
        ), "The statement or the fund's state cannot be read, or a figure does not say what it is; another person's "
           "own records are shown; money moves; or " + _FAILS[0].lower() + _FAILS[1:],
            needs={"qep_entity": "the Qur'an platform's programme entity (the form qep_waqf_trust) another account "
                                 "established (its id)"}),
    },
)


#  W2412 (merged round G14; P11.21 clause 3) - THE APPEARANCE TASK LIST the AI tester passes carry: six tasks, each run by
#  an AI tester as a made-up person and recorded as such. It is never called a study of people, and it is not part of a
#  role's own task (TESTER_ROLES above, whose digests hold their calibrations). The rubric they serve is the final audit's
#  design rubric (docs/AUDIT_SLICES.json `rubrics`; docs/DESIGN_SYSTEM.md section 6).
APPEARANCE_TASKS: Tuple[Dict[str, str], ...] = (
    {"id": "appearance-light", "task": "open the Command Center and the VSB Cockpit in the light theme and say every "
                                       "state shown, in the words the page uses"},
    {"id": "appearance-dark", "task": "do the same in the dark theme, and say any state whose colour or words differ"},
    {"id": "appearance-narrow", "task": "at 375 pixels wide, reach the Genesis journey's first step and say anything "
                                        "cut off or that needs a sideways scroll"},
    {"id": "appearance-keyboard", "task": "with the keyboard alone, open a decision card and choose Not now, saying "
                                          "where focus went at each step"},
    {"id": "appearance-names", "task": "on a deep route (an entity's Board tab), list each control's spoken name and "
                                       "any that does not say what it does"},
    {"id": "appearance-entity", "task": "switch between two made-up entities in the Cockpit and say whether the identity "
                                        "chip changed and whether any warning took the entity's colour"},
)
APPEARANCE_TASKS_SAID = "run by AI testers as made-up people; not a study of people"

ROLE_IDS = tuple(r["id"] for r in TESTER_ROLES)


def role(role_id: Any) -> Optional[Dict[str, Any]]:
    """The role with this id, or None."""
    return next((r for r in TESTER_ROLES if r["id"] == role_id), None)


def tester_role_of(account: Any) -> Optional[str]:
    """The tester role an account holds: one of the eleven ids, or None (a value that is not one is no role)."""
    held = account.get(TESTER_ROLE_FIELD) if isinstance(account, dict) else None
    return held if isinstance(held, str) and held in ROLE_IDS else None


def is_synthetic(account: Any) -> bool:
    """Whether an account is a synthetic AI tester's: any value under its mark but none or false is read as one, so an
    account in doubt is labelled AI-simulated rather than taken for a person."""
    if not isinstance(account, dict):
        return False
    held = account.get(SYNTHETIC)
    return held is not None and held is not False


def evidence_of_a_person(account_or_record: Any) -> bool:
    """WHETHER THIS COUNTS AS A REAL PERSON'S EVIDENCE: False for a synthetic account, and for a record marked
    AI-simulated (any value under the mark but none or false); False for anything that is not an account or a record
    (not a dict); True otherwise. Nothing counts people yet (the return measurement is not built): what counts them is
    to count only what this says is a person's, and to ask it of a record's owner's account where the record's own
    store carries no mark yet."""
    if not isinstance(account_or_record, dict):
        return False
    marked = account_or_record.get(AI_SIMULATED)
    if marked is not None and marked is not False:
        return False
    return not is_synthetic(account_or_record)


def example_address(email: Any) -> bool:
    """Whether an address is a made-up one: at example.com, example.co.uk or example.org exactly."""
    if not isinstance(email, str) or email.count("@") != 1:
        return False
    return email.strip().lower().rsplit("@", 1)[1] in EXAMPLE_DOMAINS


def _inside(path: Path, folder: Path) -> bool:
    """Whether a resolved path lies inside a resolved folder, below it (the folder itself is not inside it)."""
    return path != folder and folder in path.parents


def _sandbox_folder(also: Tuple[Any, ...]) -> Optional[Path]:
    named = os.environ.get(SANDBOX_VARIABLE)
    if not named or not os.path.isabs(named):
        return None
    folder = Path(os.path.realpath(named))
    if not folder.is_dir():
        return None
    marker = folder / SANDBOX_MARKER
    if not marker.is_file() or marker.stat().st_size > _MARKER_MOST:
        return None
    said = json.loads(marker.read_text(encoding="utf-8"))
    if not isinstance(said, dict) or said.get("kind") != SANDBOX_KIND or said.get("synthetic") is not True:
        return None
    if said.get("torn_down") not in (None, False):          # a sealed sandbox is one no longer
        return None
    #  the platform's own tree is never a sandbox, and never inside one
    tree = Path(os.path.realpath(Path(__file__).resolve().parents[2]))
    if tree == folder or _inside(folder, tree) or _inside(tree, folder):
        return None
    #  every data root this process writes through, and each path the caller names, lies inside the folder
    from agentic_core import config as _config
    from agentic_core import store_paths as _store_paths
    for held in (_config.data_path(), _store_paths.DATA_DIR, *also):
        if not _inside(Path(os.path.realpath(os.fspath(held))), folder):
            return None
    return folder


def in_tester_sandbox(*also: Any) -> bool:
    """WHETHER THIS PROCESS RUNS INSIDE A TESTER SANDBOX, read at each call; any doubt is False. True only when
    WORKSTATION_TESTER_SANDBOX names, by an absolute path, a folder whose SANDBOX.json (read whole, at most 64 KB)
    says {"kind": "workstation-tester-sandbox", "synthetic": true, ...} and does not say it was torn down; the folder
    is not the platform's own tree, nor inside it, nor holding it; and this process's data roots (config.data_path,
    which most stores write through, and store_paths.DATA_DIR) and every path given (the users store, at an
    invitation) lie inside that folder. W1675 makes such folders; nothing in the tree sets the variable."""
    try:
        return _sandbox_folder(also) is not None
    except Exception:              # noqa: BLE001 - a marker or a path that cannot be read is no sandbox
        return False


def invitable_here(role_id: str, here: bool) -> bool:
    """Whether a role can be invited on this machine: every role, but a sandbox-only one only inside a sandbox."""
    return role_id in ROLE_IDS and (role_id not in SANDBOX_ONLY or bool(here))
