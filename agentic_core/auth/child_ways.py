"""WHAT A CHILD MAY SAY ABOUT THE PLATFORM ITSELF (G194; FU-3594, FU-3561), in a child's words.

A child who is signed in sees child mode in place of every page, so the two pages open to anyone (a complaint about data,
/data-complaint; what is hard to use, /accessibility) and the page of what a browser keeps were closed to them. The three are on
the child's own screens now (pages/children/ChildWays.tsx), each under the ways to get help, which come first on every child
screen; the coordinator's decision of 27 December 2026 under the Owner's standing ruling.

WHO READS IT. The safeguarding lead and nobody else: a child may write here what they would tell nobody. While no lead is known
nobody can read it, and the child is told that first. It is an open question for the Owner whether that is right (FU-3561).
Nothing here is sent to anyone, no model reads it, and which child wrote it is not kept. English only, as child mode is.

Review 1 of G194: (1) A COMPLAINT ABOUT THE LEAD does not land with the lead. A child ticks that it is about the grown-up who
reads these: the lead is not shown it, and any other administrator reads and answers it, as they do an adult's. Where there is
none, the child is told so before writing. (2) WHAT A CHILD WRITES HERE MAY BE A CONCERN OF HARM, so each one also puts a line
in the safeguarding queue at once (child_accounts.a_child_wrote): the lead is told on every page that one waits. (3) A child
who is being hurt has a button beside Send that takes the same words the concern's way, with who sent them.
"""
from __future__ import annotations

READ_BY = "The grown-up who keeps children safe here reads it. Nobody else here does. We cannot say when they will."
READ_BY_NOBODY = "Tell a grown-up you trust. If you write here, your words are kept, but nobody here can read them yet."
GROWN_UP = "A grown-up you trust can also do this for you, from their own page."
ABOUT_READER = "This is about the grown-up who keeps children safe here."
ABOUT_READER_WHO = ("Then that grown-up is not shown it here. Another grown-up who works here can read it. We cannot say when they "
                    "will. If you feel unsafe, do not wait for us. Tell a grown-up you trust now.")
ABOUT_READER_NOBODY = ("Then that grown-up is not shown it here, and nobody else can read it yet. Do not wait for us. Tell another "
                       "grown-up you trust now, or contact Childline.")
UNSAFE = "Is somebody hurting you, or do you feel unsafe? Press this button instead. It says that it is from you."
UNSAFE_BUTTON = "Tell someone about this"
NOT_FOR_DANGER = "If something has upset you or made you feel unsafe, use the button Tell someone. You can find it at the end of this page."
NO_NAMES = ("You do not need to write your name, where you live or your school. If you press Send, the grown-up who "
            "reads it is not told who you are.")
KEPT_LEAD = "Thank you for telling us. We have kept what you wrote. The grown-up who keeps children safe here can read it."
KEPT_NOBODY = "We have kept what you wrote, but nobody here can read it yet. Please tell a grown-up you trust too."
KEPT_ANOTHER = ("Thank you for telling us. We have kept what you wrote. Another grown-up who works here can read it. The "
                "grown-up it is about is not shown it here.")
KEEP_BOTH = ("Write down this number and this secret code. You need both to read the answer. Keep them safe: anybody who has "
             "both can read the answer too. You can ask a grown-up you trust to help you. We cannot show the code again.")
KEEP_NUMBER = "This is the number of what you wrote. Nobody writes back to you here. You can show the number to a grown-up you trust."
_REFUSED = {
    413: "That is too long for this box. Make it shorter and send it again. It was not kept.",
    422: "Write a few more words, or make it shorter if it is very long. Then press send again. It was not kept.",
    404: "We could not find that number and code. Check both and try again.",
    429: "That is a lot of tries. Wait a little and try again, or ask a grown-up to help you. Nothing was kept.",
}
NOT_KEPT = "We could not keep that just now. Tell a grown-up, and try again later."
_STANDS = {
    "received": "We have it. There is no answer yet.",
    "being looked into": "The grown-up is looking into it. There is no answer yet.",
    "answered": "There is an answer for you.",
    "removed": "What you wrote has been taken away, so there is no answer here.",
}


#  what was decided, for a child: the adult's sentence (data_complaints.OUTCOMES) is not put before one
_DECIDED = {
    "agreed": "You were right about this.",
    "partly_agreed": "You were right about some of it.",
    "not_agreed": "We looked at it. We think we did not get this wrong. If you still feel it is wrong, tell a grown-up you trust.",
    "not_about_data": "Thank you for telling us. This was about something else, so a grown-up explains it here.",
}


def decided(sentence: str) -> str:
    """The child's words for an outcome as the store hands it on; the adult's own sentence never stands in for one."""
    from agentic_core.support.data_complaints import OUTCOMES
    return next((_DECIDED[k] for k, v in OUTCOMES.items() if v == sentence and k in _DECIDED), "")


def said(can_be_read: bool, another_reads: bool = False) -> dict:
    """The words of the three screens, as they stand now."""
    who = READ_BY if can_be_read else READ_BY_NOBODY
    both = {"who": who, "not_for_danger": NOT_FOR_DANGER, "no_names": NO_NAMES, "grown_up": GROWN_UP,
            "unsafe": UNSAFE, "unsafe_button": UNSAFE_BUTTON}
    #  offered only while a lead is known: with none, every administrator is told that it waits and nobody reads it
    about = {"about_reader": ABOUT_READER, "about_reader_who": ABOUT_READER_WHO if another_reads else ABOUT_READER_NOBODY} \
        if can_be_read else {}
    return {
        "my_information": {
            "name": "Tell us if we used something about you in a wrong way",
            "about": "This is for things we know about you: what you wrote here, or what somebody wrote about you.",
            "ask": "What happened? What would you like us to put right?", **both, **about},
        "hard_to_use": {
            "name": "Tell us if something is hard to use",
            "about": "Is something hard to see, hear, read or press? Do you need it in another way? Tell us.",
            "ask": "What is hard for you?", **both},
        "kept_here": {
            "name": "What this device remembers",
            "about": ["This device remembers that you are signed in.",
                      "It may remember how the page looks, such as light or dark.",
                      "It does not keep what you write in these boxes.",
                      "Your grown-up can see the whole list and clear it, on the page called What this browser keeps."]},
    }


def kept(can_be_read: bool, key: bool, another: bool = False) -> dict:
    """`another`: it is about the lead, so whether it can be read is asked of the other administrators."""
    return {"said": (KEPT_ANOTHER if another else KEPT_LEAD) if can_be_read else KEPT_NOBODY, "keep": KEEP_BOTH if key else KEEP_NUMBER}


def stands(state: str) -> str:
    return _STANDS.get(state, _STANDS["received"])


def refused(status: int) -> str:
    return _REFUSED.get(status, NOT_KEPT)
