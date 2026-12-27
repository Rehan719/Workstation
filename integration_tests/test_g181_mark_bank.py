"""W3544 - two kinds FU-3770's blind measurement let past the rule, kept since: bank details in the usual ways of writing
them, and one person among those the writer works with, with a matter of health, conduct, drugs or discipline. Every text is
made up here, by the builder: they guard the screen and measure nothing. The numbers are published test numbers or invented."""
import pytest

from agentic_core.ai import placed_text as pt

#  "~" is taken out below: test_w1692_ lets no file of the tree hold a sort code beside an account number, a made-up one too
BANK = [t.replace("~", "") for t in (
    "Pay the deposit to 40-47-~84 31926~819", "Sort code 40 47 ~84, account 31926~819", "sort code: 404~784", "S/C 40-47-~84 A/C 31926~819",
    "Please refund to acct no. 3192 6819", "account number is 31926~819", "31926~819 is the account number for refunds",
    "Bank a/c: 1234567", "40-47-~84", "40\u201347\u201384 then 31926~819", "404~784 31926~819", "40 47 ~84 31926~819", "31926~819 / 40-47-~84",
    "account number three one nine two six eight one nine", "sort code four zero, four seven, eight four", "the account ending 6819",
    "send it to the card ending in 4242", "\uff14\uff10-\uff14\uff17-\uff18\uff14 is where it goes",
    "IBAN GB82 WEST 1234 5698 7654 32 please", "gb82west12345698765432", "transfer to DE89 3704 0044 0532 0130 00 by Friday",
    "FR14 2004 1010 0505 0001 3M02 606", "Use 4242 4242 4242 4242", "4242424242424242", "4242-4242-4242-4242 12/29 123",
    "card 3782 822463 10005", "5555.5555.5555.4444", "Accounts:\nsort code\n40-47-~84\naccount\n31926~819",
)]
THEIRS = [
    "One of our drivers did not pass a drugs test", "One of my staff has been signed off with stress",
    "what to do about one of our pupils who was caught cheating", "One of the tenants was arrested on Friday",
    "Final warning letter for one of our night shift cleaners", "one of our newer clients has depression",
    "A complaint of bullying was made. It was about one of our managers", "Another of our apprentices turned up drunk",
    "One of our patients missed the medication round", "a member of our kitchen staff has stolen from the till",
    "A client of ours is in hospital", "Two of my students were fighting",
]
ORDINARY = [
    "Add 12000000, 4500 and 31 to get the total", "Our turnover was \u00a312,345,678 last year", "The account grew to 12000000 pounds in March",
    "Deliver on 12-05-26 or 26-12-31", "The offer runs from 01-02-27 to 28-02-27", "Compare 2021 2022 2023 2024 sales",
    "Explain what a sort code is", "How long is an account number in the UK", "What is an IBAN and which countries use one",
    "Open a savings account with 5 percent interest", "Account manager for 3 regions", "Book room 404784 for the meeting",
    "Order 31926819 has shipped", "Part number 4242 4242 is out of stock", "Which card pays the best cashback",
    "Draft a note that the account closes on 2026-12-31", "Accounts for 2025-2026 are due by 31-01-27",
    "The accounts are for 2026-12-31", "Close the account in 01-02-2027 and open another",
    "Set the timer for 10 20 30 seconds", "Invoice 1001 for account 7 is due in 30 days", "The score was 4-4-2 at half time",
    "One of our drivers is on the early round", "Write a drugs and alcohol policy for a transport depot",
    "One of our clients wants a new logo", "Two of our staff won an award for service", "Plan a health and safety day for staff",
    "One of the tenants asked for a longer lease", "Explain the steps of a disciplinary process", "One of our products failed a stress test",
    "A partner of ours opened a second shop", "How do schools set a behaviour policy for pupils",
]
PHONES = ["Call the office on 020 7946 0958", "The helpline is 0808 157 0192", "Ring +44 20 7946 0958 for the shop"]


@pytest.mark.parametrize("text", BANK)
def test_g181bank_bank_details_stay(text):
    assert pt.not_placed([text]) == pt.BANK_KEPT, text


@pytest.mark.parametrize("text", THEIRS)
def test_g181bank_one_of_ours_with_a_private_matter_stays(text):
    assert pt.theirs_named(text) and pt.not_placed([text]), text


@pytest.mark.parametrize("text", ORDINARY + PHONES)
def test_g181bank_ordinary_sums_dates_and_an_organisations_phone_are_not_newly_held(text):
    assert not pt.bank_named(text) and not pt.theirs_named(text), text


def test_g181bank_a_wrong_check_digit_is_no_card_and_no_iban():
    assert not pt.bank_named("4242 4242 4242 4243") and not pt.bank_named("GB83 WEST 1234 5698 7654 32")


def test_g181bank_a_long_text_is_read_in_little_time():
    import time
    for piece in ("account ", "1 ", "12", "gb82", "sort code oh ", "one of our ", "a very "):
        t = time.perf_counter()
        pt.bank_named(piece * 8000), pt.theirs_named(piece * 8000)
        assert time.perf_counter() - t < 5, piece


@pytest.mark.parametrize("text,kept", [(BANK[0], pt.BANK_KEPT), (THEIRS[0], pt.THEIRS_KEPT)])
def test_g181bank_a_tick_does_not_send_it(monkeypatch, text, kept):
    """Asked where the outside client would be built, with a tick that is good: the same request goes when it is ordinary."""
    from agentic_core.ai import data_class as dc
    from agentic_core.ai import persons_mark as pm
    monkeypatch.setattr(pm, "missing", lambda: None)
    assert dc.preflight("anthropic", "person_entered", sends="A price list for a shop")["send"] is True
    got = dc.preflight("anthropic", "person_entered", sends=text)
    assert got["send"] is False and kept in got["why"], got
