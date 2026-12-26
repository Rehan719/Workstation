"""G121 (P18.14 clauses 1-2; chartered as wave 4b's touch census) - WHAT EACH REGULATORY ROW TOUCHES, AS DATA.

    python scripts/touch_census.py --check   # exit 1 with every problem; 2 when either register holds no row
    python scripts/touch_census.py write     # each row's holds and touches, its release item's words, the census
                                             # record and the release matrix, all from the holds' census facts

Before this round each row of docs/REGULATORY_APPLICABILITY.json said which holds it touches in prose (`touches`), and
the prose was stale: the Online Safety row named six user-to-user holds and missed H55, H58, H59, H64, H65 and H67.
Now each hold of docs/HOLDS_REGISTER.json carries its census facts (`census`: shares_between_people, data_classes and
activities, each true fact with its reason, read from what the hold does: its what, its routes and its release
condition), and each row's `holds` is DERIVED from them by the row's rule (RULES), with `every` for a row that touches
every hold (an outside person's data, a jurisdiction, or any part a child is likely to use) and `surfaces` for what no
hold holds. The row's `touches` and its release item's `holds` words are rendered from those fields.

THE RULES:
  (1) every hold has its census facts; a word in its own text that says it shares between people, is a child's,
      health, law, money or religious (DETECT) is either a fact of its census or declined with a reason (`not`);
  (2) each row's `holds` is exactly what its rule derives (a disagreeing hand edit is red), and never less than the
      prose of 24 Dec named (FLOOR): the census only ever ADDS touches;
  (3) each row's touches and its release item's words are the rendering. G123 (P18.14 clause 3, on the Owner's word,
      decision 1 of the wave 4 replan): a regulatory item whose row does not touch every hold names, as its hold_ids,
      the row's holds and every hold one of them gates (each hold's own items' hold_ids, to a fixed point: a hold that
      releases only with another is held with it), and no hold escapes a row that touches it (escapes(), asked of
      agentic_core/holds.py's own item_gates); an every-hold row's item, and every supply-chain and activation item,
      keeps hold_ids empty, so it still gates EVERY hold (B1, FU-2310);
  (4) an item of docs/BEFORE_PUBLIC_RELEASE.json that carries a hold's `what` says built as that hold does (H15);
  (5) a supply-chain item that names an npm package of docs/DEPENDENCY_AUDIT.json carries the audit's words
      (AUDIT_WORDS, G136a: one source); one whose words are not the audit's is a finding, with its row of
      docs/FOLLOWUPS.json (FINDINGS) when it has one; nothing is signed off or closed here: the sign-off is the Owner's;
  (6) docs/TOUCH_CENSUS.json and docs/RELEASE_MATRIX.md are this script's rendering, never edited by hand.
No rule here decides a legal question: a touch says a professional's answer is asked for that hold, never that an
obligation applies or does not. Nothing sets a switch, releases a hold or sends anything anywhere.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
HOLDS = DOCS / "HOLDS_REGISTER.json"
REGISTER = DOCS / "REGULATORY_APPLICABILITY.json"
RELEASE_LIST = DOCS / "BEFORE_PUBLIC_RELEASE.json"
SCHOLAR = DOCS / "SCHOLAR_REVIEW_LIST.json"
AUDIT = DOCS / "DEPENDENCY_AUDIT.json"
FOLLOWUPS = DOCS / "FOLLOWUPS.json"
CENSUS = DOCS / "TOUCH_CENSUS.json"
MATRIX = DOCS / "RELEASE_MATRIX.md"

SHARES = "shares_between_people"
#  G170 (FU-3107, the Owner's word of 2026-12-26, "agree with the three corrections"): three classes the vocabulary
#  lacked. Each class says what it means (DATA_CLASS_SAID), and the Owner's page prints it.
DATA_CLASS_SAID: Dict[str, str] = {
    "identity_contact": "who a person is and how to reach them: a name, an email or postal address, an account and its "
                        "sign-in records",
    "religious": "a person's religious practice or belief",
    "health": "a person's health or care",
    "children": "a child's own account, learning or safety",
    "recording": "a recording of a person's voice",
    "location": "where a person is, or where an event is",
    "posted_words": "words a person writes for others to read, or in private",
    "money": "money: prices, balances, pay, debts, gifts and what a person or business owes or earns",
    "family": "family life: a partner, a relative, a child, a home shared or a relationship ended",
    "criminal_matters": "an offence alleged, charged or proved, against anyone the words name",
}
DATA_CLASSES = tuple(DATA_CLASS_SAID)
ACTIVITIES = ("care", "law", "money:virtual-wst", "money:charging", "money:sale", "money:held-for-another",
              "money:investment", "money:real")
WHY_NEEDED = (SHARES, "religious", "health", "children") + ACTIVITIES    # a fact that drives a row says why
CENSUS_KEYS = (SHARES, "data_classes", "activities", "why", "not")
ROW_FIELDS = ("holds", "every", "surfaces", "basis")

#  Each row: the facts that put a hold in it. A row not here is a problem (a new row is placed by a round).
RULES: Dict[str, tuple] = {
    "uk-osa-user-to-user": (SHARES,),
    "uk-childrens-code": ("children",),
    "uk-dp-fee": (),
    "uk-dp-dpia": ("religious", "health", "children"),
    "uk-dp-complaints": (),
    "uk-care-intended-purpose": ("care", "health"),
    "uk-law-reserved": ("law",),
    "uk-money-simulated-wst": ("money:virtual-wst",),
    "uk-money-subscription": ("money:charging", "money:real"),
    "uk-money-marketplace": ("money:sale", "money:real"),
    "uk-money-custody": ("money:held-for-another", "money:real"),
    "uk-money-investment": ("money:investment", "money:real"),
    "uk-money-tokenisation": ("money:real",),
    "uk-money-swf": ("money:real",),
    "uk-incorporation-trigger-1": ("money:real", "money:charging", "money:sale"),
    "eu-ai-act": (),
    "eu-cyber-resilience": (),
    "uk-consumer-terms": (),        # G123 - the consumer row the core's gate names: any account under the terms
    #  G178 (FU-9330, under the Owner's standing ruling to go with the recommendations) - six rules no row named
    "uk-device-storage-and-marketing": (),
    "uk-dp-transfers-abroad": (),
    "uk-equality-accessibility": (),
    "eu-dp-and-online-platforms": (),
    "uk-platform-seller-reporting": ("money:sale", "money:real"),
    "uk-gifts-and-fundraising": ("money:held-for-another", "money:real"),
}
#  The rows that touch every hold: an outside person's data, a jurisdiction, any part a child is likely to use
EVERY = ("uk-childrens-code", "uk-dp-fee", "uk-dp-complaints", "eu-ai-act", "eu-cyber-resilience", "uk-consumer-terms",
         "uk-device-storage-and-marketing", "uk-dp-transfers-abroad", "uk-equality-accessibility",
         "eu-dp-and-online-platforms")
#  What the prose of 24 Dec named (REGULATORY_APPLICABILITY.json before G121): the census never names less
FLOOR: Dict[str, tuple] = {
    "uk-osa-user-to-user": ("H11", "H12", "H14", "H28", "H32", "H44"),
    "uk-childrens-code": ("H01", "H02", "H03", "H17", "H24"),
    "uk-dp-dpia": ("H07",),
    "uk-care-intended-purpose": ("H07",),
    "uk-money-simulated-wst": ("H18", "H26", "H31", "H36", "H38"),
    "uk-money-subscription": ("H25",),
    "uk-money-marketplace": ("H25", "H38"),
    "uk-money-custody": ("H25",),
    "uk-money-investment": ("H20", "H25"),
    "uk-money-tokenisation": ("H25",),
    "uk-money-swf": ("H25",),
    "uk-incorporation-trigger-1": ("H25",),
}
#  A word in a hold's own text (what, routes, release condition) and the fact it asks about
DETECT: Dict[str, re.Pattern] = {
    "shares": re.compile(r"(?i)\b(circles?|channels?|boards?|(?-i:posts?)|messages?|moderat\w*|rsvp|events?|"
                         r"shar(?:e|ed|es|ing)|members?|institutions?|educators?|live|meetings?|translators?|"
                         r"listings?|screeners?|by people|guardian)\b"),
    "children": re.compile(r"(?i)\b(child\w*|guardian|under 13|parental)\b"),
    "health": re.compile(r"(?i)\b(wellbeing|health|clinical|medical|care)\b"),
    "law": re.compile(r"(?i)\b(law|legal|rights)\b"),
    "money": re.compile(r"(?i)\b(wst|pric\w*|pay|payments?|sale|donations?|donor|money|charg\w*|revenue|capital|"
                        r"funds?|marketplace|purchase|interest)\b"),
    "religious": re.compile(r"(?i)(qur|qep|scholar|\bduas?\b|ayat|tajwid|prayer|deeds|fitrah|religious|recitation|"
                            r"memoris|islam)"),
}
#  G137b (FU-3107; the Owner's ruling of 2026-12-25, "follow recommendations") - FOUR FIELDS OF EACH ROW, DRAFTED.
#  Each row carries its intended purpose, customer group, data classes and decision owner, each DRAFTED here from the
#  census and the platform's own records, with its status (DRAFTED) and the source it was drawn from; the Owner
#  confirms or corrects each in one pass (docs/OWNER_CONFIRM_REGULATORY_FIELDS.md, rendered here). Nothing here marks
#  a field confirmed: CONFIRMED stands only with the Owner's dated record (owner_record: kind, digest, on), made by a
#  person at their own session (agentic_core/holds.py confirm_field, owner_ids.person_refusal). The gate reads a field
#  only once confirmed (holds.confirmed_fields), and today it reads none: a drafted field changes no hold's answer.
PURPOSE_FIELDS = ("intended_purpose", "customer_group", "data_classes", "decision_owner")
DRAFTED = "drafted, awaiting the Owner's confirmation"
CONFIRMED = "confirmed by the Owner"
FIELD_KEYS = ("value", "status", "source")
CONFIRMED_KEYS = FIELD_KEYS + ("owner_record",)
CONFIRM_PAGE = DOCS / "OWNER_CONFIRM_REGULATORY_FIELDS.md"
#  G170 (FU-3107; the Owner's words of 2026-12-26: "agree with the three corrections, further research and make best
#  recommendations for each") - WHAT A ROW'S PAGES AND ACCOUNTS KEEP BEYOND ANY HOLD. The data classes were the touched
#  holds' alone, so the Law pages (which no hold holds) read as religious only and no row said that an account holds a
#  name. Each place below says its classes with the reason, read from the code; a row takes the places ROW_PLACES gives
#  it; a row that touches every hold takes every place. The fields stay derived: a class is added here, never typed.
PLACES: Dict[str, Dict[str, str]] = {
    "an account": {
        "identity_contact": "an account is kept under its name and, when invited, its email address, with its sign-in "
                            "records (agentic_core/auth/invite.py, agentic_core/auth/core.py)"},
    "the Law pages": {
        "identity_contact": "a document's parties are typed by name and address (agentic_core/api/law.py, parties)",
        #  G170 review - said of what is KEPT: the urgent routes and the refused own-case question keep nothing
        "health": "a document pasted in, or a question, may turn on illness, injury or disability; what the three Law "
                  "forms are sent is kept with its owner while sign-in is on (agentic_core/api/kept.py)",
        "money": "a contract, a wage claim and a debt are about money",
        "family": "a document pasted in, or a question, may be about a relationship, a home or a child; kept the same way",
        "criminal_matters": "a document pasted in, or a question, may name an offence; kept the same way"},
    "Care's tools": {
        "identity_contact": "a care plan and a handover may name the person cared for (agentic_core/api/care.py)",
        "health": "a care plan, a handover and a published score are about a person's health",
        "children": "a care plan or a handover may be for a child; a safeguarding concern said to be about a child is "
                    "answered with the children's route and is not kept",
        "family": "a care plan and a safeguarding concern speak of relatives and carers",
        "criminal_matters": "a safeguarding concern may say that someone was abused"},
    #  G170 review - the holds' own census names neither (FU-9332), and the code keeps both
    "sharing and reporting": {
        "family": "the guardian link keeps which adult is a child's parent or guardian "
                  "(agentic_core/auth/child_accounts.py)",
        "criminal_matters": "a report to a moderator may allege harassment, hate or another wrong against a person "
                            "(agentic_core/religious_domain/moderation.py)"},
    "a marketplace listing": {
        "posted_words": "a seller writes a listing's name and description for others to read "
                        "(agentic_core/api/marketplace.py)"},
    "the Owner's own business": {
        "identity_contact": "a sole trader's own name and address are stated on business papers "
                            "(companies-act-2006-business-names)"},
}
ROW_PLACES: Dict[str, tuple] = {
    "uk-osa-user-to-user": ("an account", "sharing and reporting", "a marketplace listing"),
    "uk-dp-dpia": ("an account", "the Law pages", "Care's tools", "sharing and reporting"),
    "uk-care-intended-purpose": ("an account", "Care's tools"),
    "uk-law-reserved": ("an account", "the Law pages"),
    "uk-money-simulated-wst": ("an account",),
    "uk-money-subscription": ("an account",),
    "uk-money-marketplace": ("an account", "a marketplace listing"),
    "uk-money-custody": (), "uk-money-investment": (), "uk-money-tokenisation": (), "uk-money-swf": (),
    "uk-incorporation-trigger-1": ("the Owner's own business",),
    "uk-platform-seller-reporting": ("an account", "a marketplace listing"),
    "uk-gifts-and-fundraising": ("an account",),
}
#  Nothing of these is offered: the row is there so it stays switched off (the Owner's second correction)
NOT_OFFERED = ("uk-money-custody", "uk-money-investment", "uk-money-tokenisation", "uk-money-swf",
               "uk-platform-seller-reporting", "uk-gifts-and-fundraising")
NOT_OFFERED_SAID = "not offered; the row is here so it stays switched off until advice is taken: "


#  The classes a drafted row may never lack, whatever the tables above say: the Owner's third correction names the ten
#  rows that cover accounts, and the first says what a person's legal papers can hold
NEEDS: Dict[str, tuple] = {rid: ("identity_contact",) for rid in (
    "uk-osa-user-to-user", "uk-childrens-code", "uk-dp-fee", "uk-dp-dpia", "uk-dp-complaints", "uk-money-subscription",
    "uk-money-marketplace", "eu-ai-act", "eu-cyber-resilience", "uk-consumer-terms",
    "uk-device-storage-and-marketing", "uk-dp-transfers-abroad", "eu-dp-and-online-platforms",
    "uk-platform-seller-reporting", "uk-gifts-and-fundraising")}
NEEDS["uk-law-reserved"] = ("religious", "health", "money", "family", "criminal_matters")


def places_of(rid: str) -> tuple:
    return tuple(PLACES) if rid in EVERY else ROW_PLACES.get(rid, ())


#  Each row's purpose, customers and decision owner: (the words, what they were read from beside the row itself). The
#  sources are ids of docs/SOURCES.json, each read with a date, or files of the tree.
PURPOSE: Dict[str, tuple] = {
    "uk-osa-user-to-user": (
        "to let people share words, recordings, listings and events with each other: circles, organisation and entity "
        "channels, Ask a Scholar by people, community boards and events, live sessions, shared research work and "
        "marketplace listings; all of these but the listings are held at launch",
        "gov-online-safety-act-explainer; the holds the row touches"),
    "uk-childrens-code": (
        "to offer the children's tools (held at launch), and any other part of the service a child is likely to use, "
        "even one meant for adults", "ico-childrens-code-3; gov-duaa-data-protection-changes"),
    "uk-dp-fee": (
        "to keep and use personal data of people other than the Owner: account holders, and the people they write about",
        "dp-charges-regulations-2018; gov-data-protection-your-business"),
    "uk-dp-dpia": (
        "to keep a person's religious practice, health, voice recordings, private writing and location, children's "
        "records, and what is typed into the Law and Care pages, so that the person's own tools work",
        "uk-gdpr-article-35; gov-data-protection-overview; agentic_core/api/kept.py"),
    "uk-dp-complaints": (
        "to take a complaint from anyone who says their personal data was misused, look into it and tell them the "
        "outcome; no page is made for such a complaint yet (the nearest are a claim about an answer and a support ticket)",
        "gov-duaa-data-protection-changes; agentic_core/api/where_help.py"),
    "uk-care-intended-purpose": (
        "to give general wellbeing and care information, to set out what a person types as a care plan, a handover or a "
        "safeguarding note, and to work out one published score (NEWS2), which is held when it is for someone's care; "
        "not meant to diagnose or to choose a treatment",
        "mhra-samd-intended-purpose; agentic_core/api/care.py; agentic_core/care/hold.py"),
    "uk-law-reserved": (
        "to give general legal information, guided steps and first drafts that a person prepares for themselves or their "
        "business and takes to a solicitor; not legal advice, and nothing is filed or signed for anyone",
        "lsa-2007-s12; lsa-2007-sch2; agentic_core/api/law.py"),
    "uk-money-simulated-wst": (
        "to let people use virtual WST, a practice currency with no real value, inside the platform only; it is not sold "
        "for money or paid out as money", "uksi-2011-99-electronic-money; the hold H25, real money, off"),
    "uk-money-subscription": (
        "planned, and switched off at launch: to charge for a subscription, with an established payment provider taking "
        "the payment", "dmcca-2024-part-4-chapter-2; fca-payment-services-and-e-money"),
    "uk-money-marketplace": (
        "to show one person's or business's listing to others and let them buy it, in virtual WST only at launch; a sale "
        "for real money is switched off", "gov-cma-unfair-commercial-practices; fca-commercial-agent-exclusion"),
    "uk-money-custody": (
        NOT_OFFERED_SAID + "holding real money for another person or entity",
        "fca-payment-services-and-e-money; the hold H25, real money, off"),
    "uk-money-investment": (
        NOT_OFFERED_SAID + "inviting anyone to invest, or describing an entity's capital, funds or returns as an "
        "investment; the capital fund shown today is practice money",
        "fsma-2000-s21-s235; agentic_core/api/capital_fund.py"),
    "uk-money-tokenisation": (
        NOT_OFFERED_SAID + "recording units or shares of an entity as tokens; no unit or share is recorded so today",
        "uksi-2026-102-cryptoassets; fca-new-cryptoasset-regime"),
    "uk-money-swf": (
        NOT_OFFERED_SAID + "pooling the entities' funds in one shared fund (the plans call it a sovereign wealth fund); "
        "it is not built", "fsma-2000-s21-s235"),
    "uk-incorporation-trigger-1": (
        "to run the business as a sole trader, and to form a company when the first agreed milestone (trigger 1) is "
        "reached; both are switched off at launch", "gov-become-a-sole-trader; gov-limited-company-formation"),
    "eu-ai-act": (
        "not offered in the EU today: to offer the platform's AI features (chat, drafting, and scoring or marking a "
        "learner's practice) to an EU audience", "ec-ai-act-questions-and-answers"),
    "eu-cyber-resilience": (
        "not offered in the EU today: to offer the platform's software, the installable web apps it makes and the service "
        "behind them to an EU audience", "eu-cyber-resilience-act-2024-2847; ec-cyber-resilience-act-summary"),
    "uk-consumer-terms": (
        "to let a person hold an account and use the platform's core under its terms, as a consumer; nothing is charged "
        "in real money at launch", "cra-2015-part-2; cra-2015-part-1-chapter-3"),
    "uk-device-storage-and-marketing": (
        "to keep a person signed in, and to keep their settings, recent pages, drafts, results and offline copy on their "
        "own device; nothing kept there is for advertising or for counting visits, and no marketing message is sent",
        "docs/PRIVACY_FACTS.json; gov-duaa-pec-factsheet; gov-direct-marketing"),
    "uk-dp-transfers-abroad": (
        "to run the platform on a rented machine, set to be in the United States, where its accounts, records and daily "
        "copies would be kept; and, only when switched on or pressed, to use an outside AI model, sign-in, record search, the reciter's "
        "audio or the browser's own dictation", "docs/DEPLOYMENT.md; gov-uk-us-data-bridge-factsheet"),
    "uk-equality-accessibility": (
        "to offer the platform to the public so that disabled people can use it, and to treat people fairly whatever "
        "their disability, religion, sex, age or race", "gov-equality-act-service-providers-disability"),
    "eu-dp-and-online-platforms": (
        "not offered in the EU today: to keep the personal data of people in the EU, and to let them post, share and sell "
        "to each other", "ec-digital-services-act; gov-using-personal-data-eu"),
    "uk-platform-seller-reporting": (
        NOT_OFFERED_SAID + "collecting sellers' tax details and reporting their sales to HMRC; every sale today is in "
        "virtual WST, and no tax detail is asked for", "gov-hmrc-check-digital-platform-operator"),
    "uk-gifts-and-fundraising": (
        NOT_OFFERED_SAID + "taking gifts of real money, or telling buyers that part of a price goes to charity; the gifts "
        "built today are in virtual WST and are held from the public",
        "charity-commission-cc20; agentic_core/economy/qep_trust.py"),
}
PURPOSE_SOURCE = "the row's activity and obligation class (docs/REGULATORY_APPLICABILITY.json)"
ADULTS = "adults (18 or over) in the UK"
NO_CHILD = "a child is not a customer while the children's tools are held (decision E1)"
EU_ONLY = "adults in the EU, only once the Owner's release manifest names an EU audience"
DATA_PEOPLE = (f"everyone whose personal data is kept, customer or not: {ADULTS} with an account, and people they write "
               f"about who have none (a client, a patient, a relative); {NO_CHILD}, but a child may be written about",
               "gov-data-protection-your-business; uk-gdpr-article-35")
NOBODY = (f"no one: it is not offered. If it ever were: {ADULTS}, businesses, and anyone who reads an invitation to it",
          "fsma-2000-s21-s235; fca-payment-services-and-e-money")
#  Who a rule reaches is often wider than who the customers are: each says both
CUSTOMERS: Dict[str, tuple] = {
    "uk-osa-user-to-user": (
        f"{ADULTS} who post, read or reply; {NO_CHILD}, but the rule also asks whether a child is likely to use the "
        "service; and people written about or reported who hold no account", "gov-online-safety-act-explainer"),
    "uk-childrens-code": (
        f"any child likely to use the service, invited or not, with a parent, guardian or teacher; the customers today "
        f"are {ADULTS}, and {NO_CHILD}; no age is asked for when an account is made",
        "ico-childrens-code-3; gov-duaa-data-protection-changes; agentic_core/auth/core.py"),
    "uk-dp-fee": DATA_PEOPLE,
    "uk-dp-dpia": DATA_PEOPLE,
    "uk-dp-complaints": DATA_PEOPLE,
    "uk-care-intended-purpose": (
        f"{ADULTS} who use the tools: people keeping their own wellbeing record, carers and care workers; and the person "
        "cared for, who is often not the customer", "mhra-samd-intended-purpose; agentic_core/api/care.py"),
    "uk-law-reserved": (
        "adults (18 or over) in England and Wales, for themselves or their business; people in Scotland and Northern "
        "Ireland can open the same pages, and the rules there differ; and people named in the papers who are not customers",
        "lsa-2007-s12; gov-cma-unregulated-legal-services; agentic_core/legal/time_limits.py"),
    "uk-money-simulated-wst": (
        f"{ADULTS} with an account: buyers, sellers, givers and the owners of entities",
        "the holds the row touches"),
    "uk-money-subscription": (
        f"no one is charged today; later, {ADULTS} buying for themselves (consumers), and people buying for a business, "
        "whom the consumer rules may treat differently",
        "dmcca-2024-part-4-chapter-2; gov-cma-unfair-commercial-practices"),
    "uk-money-marketplace": (
        f"{ADULTS}: buyers, and sellers, who may be a business or a private person selling now and then",
        "gov-cma-unfair-commercial-practices; gov-hmrc-selling-on-a-digital-platform"),
    "uk-money-custody": NOBODY, "uk-money-investment": NOBODY, "uk-money-tokenisation": NOBODY, "uk-money-swf": NOBODY,
    "uk-incorporation-trigger-1": (
        f"no customers of its own: it is about the Owner's own business; {ADULTS} and businesses who buy from it or "
        "supply it are told who they are dealing with", "companies-act-2006-business-names; gov-become-a-sole-trader"),
    "eu-ai-act": (
        f"no one today; later, {EU_ONLY}, with organisations there that use the AI and people its answers are about; "
        f"{NO_CHILD}", "ec-ai-act-questions-and-answers"),
    "eu-cyber-resilience": (
        f"no one today; later, {EU_ONLY}, and businesses there; {NO_CHILD}", "ec-cyber-resilience-act-summary"),
    "uk-consumer-terms": (
        f"{ADULTS} using it wholly or mainly for themselves; a person using it mainly for a business is a customer but may "
        f"not be a consumer; {NO_CHILD}", "cra-2015-part-2; gov-cma-unfair-commercial-practices"),
    "uk-device-storage-and-marketing": (
        f"anyone who opens the platform in a browser, signed in or not, customer or not: {ADULTS}; {NO_CHILD}, but a "
        "child may share the device", "gov-duaa-pec-factsheet; gov-direct-marketing"),
    "uk-dp-transfers-abroad": DATA_PEOPLE,
    "uk-equality-accessibility": (
        f"every member of the public who uses it or tries to, whether or not they pay: {ADULTS}; {NO_CHILD}; Northern "
        "Ireland has equality law of its own", "gov-equality-act-service-providers-disability"),
    "eu-dp-and-online-platforms": (
        f"no one today; later, {EU_ONLY}, with the people they write about and the sellers and businesses there; "
        f"{NO_CHILD}", "ec-digital-services-act"),
    "uk-platform-seller-reporting": (
        f"no one: it is not offered. If it ever were: {ADULTS} and businesses who sell in the marketplace; not their "
        "buyers", "gov-hmrc-check-digital-platform-operator; gov-hmrc-collect-seller-information"),
    "uk-gifts-and-fundraising": (
        f"no one: it is not offered. If it ever were: {ADULTS} who give, buyers told of a gift to charity, and the "
        "charities named", "charity-commission-cc20"),
}
CUSTOMER_SOURCE = ("the row's jurisdiction, and the adults-only launch with the children's tools held (decisions E1 "
                   "and E2, the basis of the row uk-childrens-code)")
DATA_SOURCE = ("the census's data classes (docs/HOLDS_REGISTER.json, each hold's census) of the holds the row touches"
               ", every hold for an every-hold row; and what the row's pages and accounts keep beyond any hold "
               "(scripts/touch_census.py PLACES)")
CONTROLLER = ("the Owner, as the data controller (the one who decides how people's data is used, on whom the rule puts the "
              "duty); whoever the row names as professional advises and does not decide",
              "dp-charges-regulations-2018, regulation 2; uk-gdpr-article-35; gov-duaa-data-protection-changes")
TRADER = ("the Owner, as the trader who makes the contract with the customer, if the rule applies; the professional the row "
          "names advises",
          "cra-2015-part-2; dmcca-2024-part-4-chapter-2")
NEVER_BEFORE = ("the Owner alone may decide to offer it, and only after a solicitor's advice and any permission the "
                "regulator requires", "fca-payment-services-and-e-money; fsma-2000-s21-s235; fca-new-cryptoasset-regime")
#  Who decides, a role and never a name: where a rule puts a duty on a role, the role is said
DECIDES: Dict[str, tuple] = {
    "uk-osa-user-to-user": (
        "the Owner, as the provider of the service, on whom the rule puts the duty if it applies; the professional the "
        "row names advises", "gov-online-safety-act-explainer"),
    "uk-childrens-code": CONTROLLER,
    "uk-dp-fee": ("the Owner, as the data controller, who registers and pays if the fee is due; the row names no "
                  "professional", "dp-charges-regulations-2018, regulation 2"),
    "uk-dp-dpia": CONTROLLER,
    "uk-dp-complaints": CONTROLLER,
    "uk-care-intended-purpose": (
        "the Owner, as the maker who says what each tool is for, with the professional the row names advising; a score for "
        "someone's care is released only by the clinical reviewer named for it",
        "uksi-2002-618-medical-devices-reg2; agentic_core/care/hold.py"),
    "uk-law-reserved": (
        "the Owner, who runs the pages and answers for them, with a solicitor advising; a reserved legal activity may be "
        "carried on only by a person entitled to do it", "lsa-2007-sch2 (section 14)"),
    "uk-money-simulated-wst": ("the Owner, whose platform keeps the virtual WST; the professional the row names advises",
                               "uksi-2011-99-electronic-money"),
    "uk-money-subscription": TRADER,
    "uk-money-marketplace": (
        "the Owner, as the operator of the marketplace, with the professional the row names advising; each seller answers "
        "for their own listing as well", "gov-cma-unfair-commercial-practices"),
    "uk-money-custody": NEVER_BEFORE, "uk-money-investment": NEVER_BEFORE, "uk-money-tokenisation": NEVER_BEFORE,
    "uk-money-swf": NEVER_BEFORE,
    "uk-incorporation-trigger-1": (
        "the Owner, in person, as the sole trader; once a company is formed, its directors",
        "gov-become-a-sole-trader; gov-limited-company-formation"),
    "eu-ai-act": (
        "the Owner, in the part the rule calls the provider if it applies, with the professional the row names advising; "
        "an organisation that uses them has duties of its own", "ec-ai-act-questions-and-answers"),
    "eu-cyber-resilience": (
        "the Owner, in the part the rule calls the manufacturer (the one who markets the software under their own name) if "
        "it applies, with the professional the row names advising", "ec-cyber-resilience-act-summary"),
    "uk-consumer-terms": TRADER,
    "uk-device-storage-and-marketing": (
        "the Owner, as the one who runs the website and would send any message, on whom the rule puts the duty if it "
        "applies; the professional the row names advises",
        "gov-duaa-pec-factsheet; gov-direct-marketing"),
    "uk-dp-transfers-abroad": (
        "the Owner, as the data controller, who chooses where the data is kept, and checks each company abroad before it "
        "receives any if the rule applies; the professional the row names advises", "gov-uk-us-data-bridge-factsheet"),
    "uk-equality-accessibility": (
        "the Owner, as the provider of the service, on whom the rule puts the duty if it applies; the professional the "
        "row names advises", "gov-equality-act-service-providers-disability"),
    "eu-dp-and-online-platforms": (
        "the Owner, in the parts the rules call the controller of the data and the provider of the platform if they apply, "
        "with the professional the row names advising",
        "ec-digital-services-act"),
    "uk-platform-seller-reporting": (
        "the Owner alone may decide to offer real sales, and only after advice; the duty to report is then the platform "
        "operator's if it applies", "gov-hmrc-check-digital-platform-operator"),
    "uk-gifts-and-fundraising": (
        "the Owner alone may decide to take gifts of real money, and only after a solicitor's advice; a charity's own "
        "trustees decide for the charity", "charity-commission-cc20"),
}
OWNER_SOURCE = ("docs/REGULATORY_APPLICABILITY.json changed_by (a row's status moves only on the Owner's dated "
                "record) and the row's professional")


def data_classes(row_id: str, touched: List[Dict[str, Any]]) -> List[str]:
    """The touched holds' classes with those of the row's places, in the vocabulary's order; an unknown class is kept
    last, so that a hold's bad class is hold_problems' finding and never a crash here."""
    got = {c for h in touched for c in (h.get("census") or {}).get("data_classes") or []}
    got |= {c for p in places_of(row_id) for c in PLACES[p]}
    return [c for c in DATA_CLASSES if c in got] + sorted(got - set(DATA_CLASSES))


def drafted_fields(row: Dict[str, Any], holds: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """The four fields as drafted for one row, from the census and the platform's own records."""
    rid = str(row.get("id"))
    touched = holds if rid in EVERY else [h for h in holds if h.get("id") in set(row.get("holds") or [])]

    def said(table: Dict[str, tuple], source: str) -> Dict[str, Any]:
        value, read = table.get(rid, ("", ""))
        return {"value": value, "status": DRAFTED, "source": source + (f"; and {read}" if read else "")}
    where = places_of(rid)
    return {
        "intended_purpose": said(PURPOSE, PURPOSE_SOURCE),
        "customer_group": said(CUSTOMERS, CUSTOMER_SOURCE),
        "data_classes": {"value": data_classes(rid, touched), "status": DRAFTED,
                         "source": DATA_SOURCE + (f": {', '.join(where)}" if where else ": none")},
        "decision_owner": said(DECIDES, OWNER_SOURCE),
    }


def draft_problems() -> List[str]:
    """G170 - the draft tables name every row of the census once, each class a place keeps is a word of the vocabulary
    with its reason, and every row of NOT_OFFERED says so."""
    out: List[str] = []
    if not all(s.strip() for s in DATA_CLASS_SAID.values()):
        out.append("a data class says nothing of what it means (DATA_CLASS_SAID)")
    for name, table in (("PURPOSE", PURPOSE), ("CUSTOMERS", CUSTOMERS), ("DECIDES", DECIDES)):
        if set(table) != set(RULES):
            out.append(f"{name} does not draft exactly the census's rows: {', '.join(sorted(set(table) ^ set(RULES)))}")
    if set(ROW_PLACES) | set(EVERY) != set(RULES) or set(ROW_PLACES) & set(EVERY):
        out.append("ROW_PLACES and EVERY do not place each row of the census once")
    for p, kept in PLACES.items():
        for c, why in kept.items():
            if c not in DATA_CLASSES or not why.strip():
                out.append(f"{p}: {c} is not a class of the vocabulary, or has no reason")
    for rid, ps in ROW_PLACES.items():
        for p in ps:
            if p not in PLACES:
                out.append(f"{rid}: {p} is not a place of PLACES")
    for rid in NOT_OFFERED:
        if not PURPOSE.get(rid, ("",))[0].startswith(NOT_OFFERED_SAID):
            out.append(f"{rid}: its purpose does not say it is not offered")
    return out


def field_problems(row: Dict[str, Any], holds: List[Dict[str, Any]]) -> List[str]:
    """A row lacking a field, a field not drafted or confirmed, a confirmed one without the Owner's dated record, and
    a drafted one that is not the census's draft (a stale or hand-made draft) are each red."""
    rid, out = row.get("id"), []
    want = drafted_fields(row, holds)
    for k in PURPOSE_FIELDS:
        f = row.get(k)
        if not isinstance(f, dict):
            out.append(f"{rid}: lacks {k} (drafted for the Owner's confirmation)")
            continue
        if f.get("status") == DRAFTED:
            if k == "data_classes":
                lost = [c for c in NEEDS.get(str(rid), ()) if c not in (f.get("value") or [])]
                if lost:
                    out.append(f"{rid}: its drafted data classes leave out {', '.join(lost)}")
            if set(f) != set(FIELD_KEYS) or f != want[k]:
                out.append(f"{rid}: its drafted {k} is not the census's draft: run scripts/touch_census.py write")
        elif f.get("status") == CONFIRMED:
            rec = f.get("owner_record")
            if set(f) != set(CONFIRMED_KEYS) or not (isinstance(rec, dict) and set(rec) == {"kind", "digest", "on"}
                                                      and re.fullmatch(r"[0-9a-f]{64}", str(rec.get("digest")))
                                                      and re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(rec.get("on")))):
                out.append(f"{rid}: {k} is marked confirmed without the Owner's dated record (owner_record: kind, "
                           "digest, on): only the Owner confirms, at their own session")
            if not f.get("value"):
                out.append(f"{rid}: {k} is confirmed with no value")
        else:
            out.append(f"{rid}: {k} is neither {DRAFTED!r} nor {CONFIRMED!r}")
        if not f.get("value") and f.get("status") == DRAFTED and k != "data_classes":
            out.append(f"{rid}: {k} has no drafted value")
        if CLAIM.search(json.dumps(f.get("value"), ensure_ascii=False)):
            out.append(f"{rid}: {k} claims compliance or that an obligation does not apply")
    return out


FIELD_SAID = {"intended_purpose": "What it is for:", "customer_group": "Who it reaches:",
              "data_classes": "Kinds of personal data:", "decision_owner": "Who decides:"}


def confirm_md(reg: Dict[str, Any]) -> str:
    """The Owner's one-sitting list: one line per row with its four values, and the place to confirm or correct."""
    L = ["# For the Owner: confirm or correct four fields of each regulatory row", "",
         "Rendered by `scripts/touch_census.py write` from `docs/REGULATORY_APPLICABILITY.json`; not edited by hand. "
         "On the Owner's ruling of 2026-12-25 (FU-3107, \"follow recommendations\"), each row's intended purpose, "
         "customer group, data classes and decision owner were DRAFTED by AI from the touch census and the "
         "platform's own records, and drafted again on 2026-12-26 with the Owner's three corrections and the official "
         "pages read that day (G170); six more rows were added and drafted the same day (G178). None is confirmed: confirming is the Owner's own act. Information for the Owner, "
         "not advice.", "",
         "## How to confirm", "",
         "- Read each line below. For each row, say \"confirmed\" or give the corrected words for any field.",
         "- Confirmation is made by the Owner, signed in at their own session (`agentic_core/holds.py` "
         "`confirm_field`, which refuses a model, a loop principal, a machine name, an MCP client and an issued key: "
         "`owner_ids.person_refusal`), and kept as the Owner's dated record (kind, digest, day) on the field. The place is "
         "the Change Control page, \"A regulatory row's drafted fields\": each field is confirmed as shown or corrected "
         "there with sign-in on (`agentic_core/ops/regulatory_fields.py`); a records round carries it into the register.",
         "- Until a field is confirmed the release gate does not read it: a drafted field changes no hold's answer.",
         "", "## The rows (intended purpose; customer group; data classes; decision owner)", ""]
    for r in reg.get("rows") or []:
        vals = []
        for k in PURPOSE_FIELDS:
            f = r.get(k) or {}
            v = f.get("value")
            v = ", ".join(v) if isinstance(v, list) else str(v or "")
            mark = "" if f.get("status") == DRAFTED else f" [{f.get('status')}]"
            vals.append(f"*{FIELD_SAID[k]}* " + (v or "none named by the census") + mark)
        L.append(f"- [ ] **{r['id']}** ({r['jurisdiction']}): " + "; ".join(vals) + ".")
    L += ["", "## What each data class means", ""] + [f"- {c}: {s}." for c, s in DATA_CLASS_SAID.items()]
    L += ["", "## What a row's pages and accounts keep beyond any hold", ""]
    L += [f"- {p}: " + "; ".join(f"{c} ({why})" for c, why in kept.items()) + "." for p, kept in PLACES.items()]
    L += ["", "## Sources of each draft", "", "Each field's own source is on its row in the register and on the Change "
          "Control page; a source named by its id is a row of `docs/SOURCES.json`, with its page and the day it was read.",
          "",
          f"- intended purpose: {PURPOSE_SOURCE}.", f"- customer group: {CUSTOMER_SOURCE}.",
          f"- data classes: {DATA_SOURCE}.", f"- decision owner (a role, never a name): {OWNER_SOURCE}."]
    return "\n".join(L) + "\n"


#  The findings: a release item whose register disagrees with it, and the open row that carries it
FINDINGS: Dict[str, str] = {
    "a critical advisory open on the npm package tinypool": "FU-3110",
    "a critical advisory open on the npm package vitest": "FU-3111",
}
UNSCOPED_KINDS = ("regulatory", "supply_chain", "activation")
CLAIM = re.compile(r"(?i)\b(?:complian(?:t|ce)|complies|certified|lawful|exempt(?:ion)?|not (?:required|applicable)|"
                   r"does not apply)\b")


def _read(p: Path) -> Any:
    return json.loads(p.read_text(encoding="utf-8"))


def _num(h: str) -> int:
    return int(h[1:])


def hold_text(r: Dict[str, Any]) -> str:
    site = r.get("site")
    asked = site.get("asked_by", "") if isinstance(site, dict) else ""
    return " ".join((str(r.get("what") or ""), str(r.get("opens_to_the_public_when") or ""), str(asked)))


def facts(r: Dict[str, Any]) -> set:
    c = r.get("census") or {}
    return ({SHARES} if c.get(SHARES) is True else set()) | set(c.get("data_classes") or []) | set(
        c.get("activities") or [])


def _has(detector: str, f: set) -> bool:
    if detector == "shares":
        return SHARES in f
    if detector == "money":
        return bool({a for a in f if a.startswith("money")})
    if detector == "health":
        return bool({"health", "care"} & f)
    return detector in f


def detected(r: Dict[str, Any]) -> List[str]:
    t = hold_text(r)
    return [k for k, rx in DETECT.items() if rx.search(t)]


def hold_problems(holds: List[Dict[str, Any]]) -> List[str]:
    out: List[str] = []
    for r in holds:
        hid, c = r.get("id"), r.get("census")
        if not isinstance(c, dict) or set(c) != set(CENSUS_KEYS):
            out.append(f"{hid}: has no census facts ({', '.join(CENSUS_KEYS)}): a hold says what it does")
            continue
        if not isinstance(c[SHARES], bool):
            out.append(f"{hid}: {SHARES} is not true or false")
        bad = [x for x in c["data_classes"] if x not in DATA_CLASSES] + [
            x for x in c["activities"] if x not in ACTIVITIES]
        if bad:
            out.append(f"{hid}: {', '.join(map(str, bad))} is not a census class or activity")
        f = facts(r)
        why, no = c["why"], c["not"]
        for k in sorted(f & set(WHY_NEEDED)):
            if not str(why.get(k) or "").strip():
                out.append(f"{hid}: {k} without its reason")
        for k in sorted(set(why) - f):
            out.append(f"{hid}: a reason for {k}, which is not a fact of its census")
        hits = detected(r)
        for d in hits:
            if not _has(d, f) and not str(no.get(d) or "").strip():
                out.append(f"{hid}: its own words read as {d} ({DETECT[d].search(hold_text(r)).group(0)!r}) and its "
                           f"census neither has it nor says why not")
        for d in sorted(set(no) - set(hits)):
            out.append(f"{hid}: declines {d}, which nothing in its own words reads as (a stale reason)")
        for d in sorted(set(no) & set(hits)):
            if _has(d, f):
                out.append(f"{hid}: both has {d} and declines it")
        if CLAIM.search(json.dumps(c, ensure_ascii=False)):
            out.append(f"{hid}: its census claims compliance or an exemption: a census claims nothing")
    return out


def derive(holds: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, str]]]:
    """Each row's touched holds, with the fact and reason that put each there."""
    out: Dict[str, List[Dict[str, str]]] = {}
    for rid, want in RULES.items():
        got = []
        for r in sorted(holds, key=lambda x: _num(x["id"])):
            f = facts(r)
            hit = [k for k in want if k in f]
            if hit:
                why = (r.get("census") or {}).get("why") or {}
                got.append({"hold": r["id"], "fact": hit[0], "reason": str(why.get(hit[0]) or "")})
        out[rid] = got
    return out


def render_touches(row: Dict[str, Any]) -> str:
    parts = []
    if row.get("every"):
        parts.append("every hold")
    if row.get("holds"):
        parts.append(("and in particular " if row.get("every") else "") + ", ".join(row["holds"]))
    parts += list(row.get("surfaces") or [])
    text = "; ".join(parts) if parts else "no hold"
    return f"{text}: {row['basis']}" if row.get("basis") else text


def apply(reg: Dict[str, Any], holds: List[Dict[str, Any]]) -> Dict[str, Any]:
    d = derive(holds)
    for row in reg.get("rows") or []:
        if row.get("id") in RULES:
            row["holds"] = [x["hold"] for x in d[row["id"]]]
            row["every"] = row["id"] in EVERY
            row["touches"] = render_touches(row)
    for row in reg.get("rows") or []:                      # G137b (FU-3107) - drafted, never over a confirmed field
        for k, f in drafted_fields(row, holds).items():
            if (row.get(k) or {}).get("status") != CONFIRMED:
                row[k] = f
    return reg


def census_record(reg: Dict[str, Any], holds: List[Dict[str, Any]], bpr: Dict[str, Any]) -> Dict[str, Any]:
    d = derive(holds)
    rows = [{"id": r["id"], "jurisdiction": r["jurisdiction"], "status": r["status"], "every": r["id"] in EVERY,
             "touches": [{"hold": x["hold"], "because": x["fact"], "reason": x["reason"]} for x in d[r["id"]]],
             "surfaces": list(r.get("surfaces") or [])}
            for r in reg.get("rows") or [] if r.get("id") in RULES]
    per_hold = []
    for h in sorted(holds, key=lambda x: _num(x["id"])):
        c = h.get("census") or {}
        per_hold.append({"hold": h["id"], SHARES: c.get(SHARES), "data_classes": c.get("data_classes"),
                         "activities": c.get("activities"),
                         "rows": [r["id"] for r in rows if r["every"] or h["id"] in {x["hold"] for x in r["touches"]}],
                         "declined": c.get("not")})
    by_row = {r["release_item"]: r["id"] for r in reg.get("rows") or []}
    unscoped = []
    for i in bpr.get("items") or []:
        if i.get("kind") in UNSCOPED_KINDS:
            rid = by_row.get(i["what"])
            unscoped.append({"what": i["what"], "kind": i["kind"], "hold_ids": list(i.get("hold_ids") or []),
                             "gates_today": ("its hold_ids (G123: the row's holds and the holds they gate)"
                                             if i.get("hold_ids") else "every hold (hold_ids empty: B1, FU-2310)"),
                             "census_would_name": ("every hold" if rid is None or rid in EVERY else
                                                   [x["hold"] for x in d[rid]])})
    return {"about": ("G121 (P18.14 clauses 1-2): the touch census, rendered by scripts/touch_census.py from each "
                      "hold's census facts in docs/HOLDS_REGISTER.json and the rules of the script; not edited by "
                      "hand. A touch says a professional's answer is asked for that hold; it decides no legal "
                      "question. G123: each regulatory item of a row that does not touch every hold is scoped to "
                      "the row's holds and the holds they gate; every other unscoped item still gates every hold."),
            "rows": rows, "holds": per_hold, "unscoped_items": unscoped, "findings": findings(bpr)}


#  G136a (FU-3110, FU-3111) - ONE SOURCE: a supply-chain item that names an npm package of docs/DEPENDENCY_AUDIT.json
#  carries the audit's words, rendered here (AUDIT_WORDS: its advisories, its scope, its fix and the audit's status), so
#  the list can no longer say "open through vitest 5" while the audit says fixed. A finding is now an item whose words
#  are not the audit's rendering (write brings them; --check is red until then). The item's own status is untouched:
#  it moves to signed off only by the Owner's dated record.
AUDIT_WORDS = ("advisories", "scope", "fix", "audit_status")
NPM_ITEM = re.compile(r"a critical advisory open on the npm package (\S+)$")


def audit_words(e: Dict[str, Any]) -> Dict[str, Any]:
    """The words an item carries for its audit entry `e`, the audit's own, rendered by the audit's own writer
    (scripts/dependency_audit.py release_item: the scope and the fix it names); a package the audit records fixed says
    so, with the audit's date and its own evidence (`done`). Nothing is added that the audit lacks."""
    if str(ROOT / "scripts") not in sys.path:
        sys.path.insert(0, str(ROOT / "scripts"))
    import dependency_audit as da                       # the audit's writer: one rendering of an item's words
    ids = [str(a.get("id")) for a in e.get("advisories") or [] if isinstance(a, dict)]
    base = da.release_item("npm", str(e.get("package")), ids, e)
    fixed = e.get("status") == "fixed"
    return {"advisories": ids, "scope": base["scope"],
            "fix": (f"fixed in the lock ({e.get('fixed_on')}): " + str(e.get("done") or "").strip() if fixed
                    else base["fix"]),
            "audit_status": str(e.get("status") or "")}


def _audit_entries() -> Optional[Dict[str, Dict[str, Any]]]:
    try:
        audit = _read(AUDIT)
    except (OSError, ValueError):
        return None
    return {e.get("package"): e for e in audit.get("entries") or [] if isinstance(e, dict)}


SCAN_ITEM = "the Python advisories a local scan leaves open in the release image"


def _scan_words() -> Optional[Dict[str, Any]]:
    """The words the Python item carries: scripts/dependency_audit.py local_scan_item over the record's local scan."""
    try:
        scan = _read(AUDIT).get("python_local_scan")
    except (OSError, ValueError):
        return None
    if not scan:
        return None
    if str(ROOT / "scripts") not in sys.path:
        sys.path.insert(0, str(ROOT / "scripts"))
    import dependency_audit as da
    it = da.local_scan_item(scan)
    return {k: it[k] for k in da.SCAN_WORDS + ("where",)}


def findings(bpr: Dict[str, Any]) -> List[Dict[str, str]]:
    entries = _audit_entries()
    if entries is None:
        return [{"what": "docs/DEPENDENCY_AUDIT.json could not be read whole", "row": ""}]
    out = []
    for i in bpr.get("items") or []:
        if i.get("kind") != "supply_chain" or i.get("status") == "signed off":
            continue
        m = NPM_ITEM.match(str(i.get("what")))
        e = entries.get(m.group(1)) if m else None
        if e is None:
            #  G137a (FU-3102): the Python item carries the audit's local scan's words, rendered by the audit's writer
            scan_words = _scan_words() if i.get("what") == SCAN_ITEM else None
            if scan_words and any(i.get(k) != scan_words[k] for k in scan_words):
                out.append({"what": i["what"], "list_says": str(i.get("audit_status") or "open"),
                            "audit_says": "its python_local_scan", "done": "", "row": "FU-3102",
                            "left_to": "scripts/dependency_audit.py --local-scan brings the item's words to the "
                                       "audit's; the Owner's sign-off of the item; nothing is closed here"})
            continue
        want = audit_words(e)
        if any(i.get(k) != want[k] for k in AUDIT_WORDS):
            out.append({"what": i["what"], "list_says": str(i.get("audit_status") or "open"),
                        "audit_says": f"{e.get('status')} ({e.get('fixed_on')})",
                        "done": str(e.get("done") or "")[:120], "row": FINDINGS.get(i["what"], ""),
                        "left_to": "scripts/touch_census.py write brings the item's words to the audit's; the "
                                   "Owner's sign-off of the item; nothing is closed here"})
    return out


def matrix_md(rec: Dict[str, Any]) -> str:
    L = ["# The release matrix: what each regulatory row touches", "",
         "Rendered by `scripts/touch_census.py` from `docs/HOLDS_REGISTER.json` (each hold's census facts) and "
         "`docs/REGULATORY_APPLICABILITY.json`; not edited by hand. Information for the Owner, not advice: a touch "
         "says a professional's answer is asked for that hold, never that an obligation applies or does not. G123: "
         "each regulatory item of `docs/BEFORE_PUBLIC_RELEASE.json` whose row does not touch every hold names the "
         "row's holds and the holds they gate; an every-hold row's item names none and gates every hold, and the "
         "gate (`agentic_core/holds.py`) reads the row again before it trusts an item's hold ids.", "",
         "## By row", "", "| Row | Jurisdiction | Status | Every hold | Holds | Also |", "| --- | --- | --- | --- | --- | --- |"]
    for r in rec["rows"]:
        L.append(f"| {r['id']} | {r['jurisdiction']} | {r['status']} | {'yes' if r['every'] else 'no'} | "
                 f"{', '.join(x['hold'] for x in r['touches']) or '-'} | {'; '.join(r['surfaces']) or '-'} |")
    L += ["", "## By hold", "", "| Hold | Shares between people | Data classes | Activities | Rows (beside every-hold rows) |",
          "| --- | --- | --- | --- | --- |"]
    every = {r["id"] for r in rec["rows"] if r["every"]}
    for h in rec["holds"]:
        own = [x for x in h["rows"] if x not in every]
        L.append(f"| {h['hold']} | {'yes' if h[SHARES] else 'no'} | {', '.join(h['data_classes']) or '-'} | "
                 f"{', '.join(h['activities']) or '-'} | {', '.join(own) or '-'} |")
    L += ["", "## Findings", ""]
    for f in rec["findings"]:
        L.append(f"- {f['what']}: the list says {f['list_says']}, the dependency audit says {f['audit_says']} "
                 f"({f['row']}); {f['left_to']}.")
    if not rec["findings"]:
        L.append("- none")
    return "\n".join(L) + "\n"


def own_gates(bpr_items: List[Dict[str, Any]], holds: List[Dict[str, Any]],
              scholar_items: Optional[List[Dict[str, Any]]] = None) -> Dict[str, set]:
    """Each hold's own items' hold_ids (the holds that release only with it)."""
    by_what = {h.get("what"): h.get("id") for h in holds}
    out: Dict[str, set] = {}
    for i in list(bpr_items) + list(scholar_items or []):
        hid = by_what.get(i.get("what"))
        if hid is not None:
            out.setdefault(hid, set()).update(i.get("hold_ids") or [])
    return out


def scoped(row: Dict[str, Any], own: Dict[str, set]) -> List[str]:
    """G123 - a regulatory item's hold_ids: [] for an every-hold row, else its holds closed under the holds they gate."""
    if row.get("every") is not False:
        return []
    got = set(row.get("holds") or [])
    while True:
        more = set(got)
        for h in got:
            more |= own.get(h, set())
        if more == got:
            return sorted(got, key=_num)
        got = more


def escapes(reg: Dict[str, Any], hold_ids: List[str], items: List[Dict[str, Any]],
            derived: Dict[str, List[Dict[str, str]]]) -> List[str]:
    """G123 - each (row, hold) the census DERIVES (from the holds' facts, not the row's own list), whose row's release
    item, open, would NOT refuse the hold by the gate's own rule (agentic_core/holds.py item_gates over this matrix):
    none may escape. A row the census places among the every-hold rows touches every hold."""
    sys.path.insert(0, str(ROOT))
    from agentic_core import holds as H
    table = {h: {"id": h} for h in hold_ids}
    matrix = {r["id"]: r for r in reg.get("rows") or [] if isinstance(r, dict) and "id" in r}
    by_item = {i.get("what"): i for i in items}
    out = []
    for r in matrix.values():
        it = by_item.get(r.get("release_item"))
        if it is None:
            if r.get("status") not in H.MATRIX_RESOLVED:
                out.append(f"{r['id']}: unresolved and its release item is not on the list")
            continue
        g = H.item_gates({**it, "status": H.AWAITING}, table, matrix)
        touched = set(hold_ids) if (r.get("every") is not False or r["id"] in EVERY) else (
            {x["hold"] for x in derived.get(r["id"], [])} | set(r.get("holds") or []))
        lost = sorted(touched - (set(hold_ids) if g is None else g), key=_num)
        if lost:
            out.append(f"{r['id']}: {', '.join(lost)} escape the row's release item")
    return out


def _dump(d: Any) -> str:
    return json.dumps(d, indent=1, ensure_ascii=False) + "\n"


def problems(reg: Dict[str, Any], hreg: Dict[str, Any], bpr: Dict[str, Any],
             fus: Optional[Dict[str, Any]] = None, rendered: Optional[Dict[str, str]] = None,
             scholar: Optional[List[Dict[str, Any]]] = None) -> List[str]:
    holds = hreg.get("holds") or []
    if scholar is None:
        scholar = (_read(SCHOLAR) or {}).get("items") or []
    out = hold_problems(holds) + draft_problems()
    ids = {h.get("id") for h in holds}
    d = derive([h for h in holds if isinstance(h.get("census"), dict)])
    rows = {r.get("id"): r for r in reg.get("rows") or []}
    for rid in sorted(set(rows) - set(RULES)):
        out.append(f"{rid}: a row with no rule of the census (place it in RULES)")
    for rid in RULES:
        r = rows.get(rid)
        if r is None:
            out.append(f"{rid}: a rule of the census names no row")
            continue
        miss = [k for k in ROW_FIELDS if k not in r]
        if miss:
            out.append(f"{rid}: lacks {', '.join(miss)}")
            continue
        want = [x["hold"] for x in d[rid]]
        if r["holds"] != want:
            lost, extra = sorted(set(want) - set(r["holds"]), key=_num), sorted(set(r["holds"]) - set(want))
            out.append(f"{rid}: its holds are not the census's" + (f" (missing {', '.join(lost)})" if lost else "")
                       + (f" (not derived: {', '.join(extra)})" if extra else ""))
        if [h for h in r["holds"] if h not in ids]:
            out.append(f"{rid}: names a hold the register does not hold")
        for h in FLOOR.get(rid, ()):
            if h not in want:
                out.append(f"{rid}: the census no longer touches {h}, which the row named before: it only ever adds")
        if r["every"] is not (rid in EVERY):
            out.append(f"{rid}: every is {r['every']}, and the census says {rid in EVERY}")
        if not isinstance(r["surfaces"], list) or not isinstance(r["basis"], str):
            out.append(f"{rid}: surfaces is not a list or basis not a sentence")
        elif r["touches"] != render_touches(r):
            out.append(f"{rid}: its touches are not rendered from its fields")
        out += field_problems(r, [h for h in holds if isinstance(h.get("census"), dict)])     # G137b (FU-3107)
    items = {i.get("what"): i for i in bpr.get("items") or [] if isinstance(i, dict)}
    for r in rows.values():
        it = items.get(r.get("release_item"))
        if it is not None and it.get("holds") != r.get("touches"):
            out.append(f"{r.get('id')}: its release item's holds are not the row's touches")
    own = own_gates(list(items.values()), holds, scholar)
    by_item = {r.get("release_item"): r for r in rows.values()}
    for i in items.values():
        r = by_item.get(i.get("what")) if i.get("kind") == "regulatory" else None
        want = scoped(r, own) if r is not None else []
        if i.get("kind") in UNSCOPED_KINDS and i.get("hold_ids") != want:
            out.append(f"{i['what']}: its hold_ids are not "
                       + (f"its row's holds and the holds they gate ({', '.join(want)})" if want else
                          "empty (it gates every hold)"))
    for p in escapes(reg, sorted(ids, key=lambda x: _num(str(x))), list(items.values()), d):
        out.append(f"a hold escapes a row that touches it: {p}")
    by_what = {h.get("what"): h for h in holds}
    for i in items.values():
        h = by_what.get(i.get("what"))
        if h is not None and i.get("built") is not h.get("built"):
            out.append(f"{h['id']}: its release item says built {i.get('built')}, its hold says {h.get('built')}")
    rows_fu = {x.get("id"): x for x in (fus or {}).get("items") or []} if fus is not None else None
    for f in findings(bpr):
        if not f["row"]:
            out.append(f"{f['what']}: {f['audit_says']} in the dependency audit, open on the list, and no row of "
                       "FOLLOWUPS carries it (add it to FINDINGS)")
        elif rows_fu is not None and (rows_fu.get(f["row"]) or {}).get("status") != "open":
            out.append(f"{f['what']}: its finding row {f['row']} is not an open row of docs/FOLLOWUPS.json")
    if rendered is not None:
        rec = census_record(reg, [h for h in holds if isinstance(h.get("census"), dict)], bpr)
        if rendered.get("census") != _dump(rec):
            out.append("docs/TOUCH_CENSUS.json is not the rendering: run scripts/touch_census.py write")
        if rendered.get("matrix") != matrix_md(rec):
            out.append("docs/RELEASE_MATRIX.md is not the rendering: run scripts/touch_census.py write")
        if "confirm" in rendered and rendered.get("confirm") != confirm_md(reg):                # G137b (FU-3107)
            out.append("docs/OWNER_CONFIRM_REGULATORY_FIELDS.md is not the rendering: run scripts/touch_census.py write")
    return out


def write() -> int:
    hreg, reg, bpr = _read(HOLDS), _read(REGISTER), _read(RELEASE_LIST)
    bad = hold_problems(hreg["holds"])
    if bad:
        for p in bad:
            print(f"PROBLEM - {p}")
        return 1
    reg = apply(reg, hreg["holds"])
    touches = {r["release_item"]: r["touches"] for r in reg["rows"]}
    by_item = {r["release_item"]: r for r in reg["rows"]}
    own = own_gates(bpr["items"], hreg["holds"], _read(SCHOLAR).get("items") or [])
    for i in bpr["items"]:
        if i.get("kind") == "regulatory" and i["what"] in touches:
            i["holds"] = touches[i["what"]]
            i["hold_ids"] = scoped(by_item[i["what"]], own)        # G123 - the item gates its row's holds
    entries = _audit_entries() or {}
    for i in bpr["items"]:                                      # G136a - the audit's words, one source
        m = NPM_ITEM.match(str(i.get("what"))) if i.get("kind") == "supply_chain" else None
        if m and m.group(1) in entries:
            i.update(audit_words(entries[m.group(1)]))
    rec = census_record(reg, hreg["holds"], bpr)
    for p, text in ((REGISTER, _dump(reg)), (RELEASE_LIST, _dump(bpr)), (CENSUS, _dump(rec)), (MATRIX, matrix_md(rec)),
                    (CONFIRM_PAGE, confirm_md(reg))):
        p.write_bytes(text.encode("utf-8"))
    print("written: the rows' holds and touches, the release items' words, the census and the matrix")
    return 0


def _maybe(p: Path) -> Optional[str]:
    return p.read_text(encoding="utf-8") if p.is_file() else None


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="the touch census (G121)")
    ap.add_argument("cmd", nargs="?", default="check", choices=["check", "write"])
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    if not (_read(HOLDS).get("holds") and _read(REGISTER).get("rows")):
        print("examined nothing: the holds register or the regulatory register holds no row")
        return 2
    if a.cmd == "write" and not a.check:
        return write()
    got = problems(_read(REGISTER), _read(HOLDS), _read(RELEASE_LIST), _read(FOLLOWUPS),
                   {"census": _maybe(CENSUS), "matrix": _maybe(MATRIX), "confirm": _maybe(CONFIRM_PAGE)})
    for p in got:
        print(f"PROBLEM - {p}")
    print("ok" if not got else f"{len(got)} problem(s)")
    return 1 if got else 0


if __name__ == "__main__":
    sys.exit(main())
