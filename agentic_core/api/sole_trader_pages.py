"""W1692 (P5.9) - the GOV.UK pages the sole-trader pack reads its figures from, as read on 2026-11-28, and nothing else.

Every rate, threshold and deadline the pack shows is a record here carrying the page it was read from and the date
it was read, with the page's own words. A page that could not be read is kept as NOT READ, with why, and carries no
figure: nothing here is written from memory. The dates "first_published" and "last_updated" are the ones GOV.UK's own
content record gives for the page (there, a page's last update is its last major change).

Read on 2026-11-28 through GOV.UK's content API (www.gov.uk/api/content/...), which serves each page's own text:
- the trading allowance: Tax-free allowances on property and trading income;
- the self-employment (short) pages (SA103S): the publication page, which lists the form and its notes; the form and
  the notes themselves are PDF files on assets.publishing.service.gov.uk, which this session's network refused on
  2026-11-28, and the expense categories are the ones GOV.UK's guide Expenses if you're self-employed names, read the
  same day. W1693: the form for the tax year 2025 to 2026 was read that day by the Owner's local session, on the
  Owner's own machine, which reported its box numbers and their labels (in short) by kind; those are recorded below
  as reported, with the pack's own mapping of each category to its box. Review 1: the notes were read the same day by
  the same session, with a PDF text tool, which reported by kind what they say beside the boxes; recorded as
  reported, beside those boxes;
- registering for Self Assessment: Check how to register for Self Assessment, and the Self Assessment tax returns
  guide's parts Who must send a tax return and Registering for Self Assessment;
- the Self Assessment deadlines: the Self Assessment tax returns guide's part Deadlines, which states them for the
  tax year 2025 to 2026 only;
- the National Insurance rates for the self-employed: Rates and allowances: National Insurance contributions (the
  tax years 2025 to 2026 and 2026 to 2027), and the guide Self-employed National Insurance rates (2026 to 2027).
The pack computes no tax: it carries these figures, compares the ledger's totals with the thresholds, and says what
the pages say."""

READ_ON = "2026-11-28"
TAX_YEARS = ("2025-26", "2026-27")

_ASSET_REFUSED = ("the file is on assets.publishing.service.gov.uk, which this session's network refused on "
                  "2026-11-28, so it was not read and nothing is said from it")
#  W1693 - the form for 2025 to 2026 was read by the Owner's local session (on the Owner's own machine), which reported
#  the box numbers and their labels by kind on 2026-11-28 (about 11:00 UK); this session's network refused the file's
#  host again that day (CONNECT 403), so the labels below are the local session's, in short, not the form's own words
LOCAL_SESSION = "the Owner's local session"
_FORM_READ = ("read on the Owner's own machine by the Owner's local session on 2026-11-28, which reported the box "
              "numbers and their labels, in short, by kind; this session's network refused the file's host again that "
              "day, so the labels are as reported, not the form's own words")
#  review 1 - the notes for 2025 to 2026 were read the same day by the same session, with a PDF text tool on the
#  Owner's own machine (its report of about 14:30 UK), which reported by kind what they say beside the boxes
_NOTES_READ = ("read on the Owner's own machine by the Owner's local session on 2026-11-28 with a PDF text tool, which "
               "reported by kind what the notes say beside the boxes; this session's network refused the file's host "
               "that day, so what they say is recorded as reported")

PAGES = {
    "trading-allowance": {
        "title": "Tax-free allowances on property and trading income",
        "url": "https://www.gov.uk/guidance/tax-free-allowances-on-property-and-trading-income",
        "first_published": "2017-04-07", "last_updated": "2019-05-08", "status": "READ", "read_on": READ_ON},
    "short-pages": {
        "title": "Self Assessment: self-employment (short) (SA103S)",
        "url": "https://www.gov.uk/government/publications/self-assessment-self-employment-short-sa103s",
        "first_published": "2014-04-23", "last_updated": "2026-04-06", "status": "READ", "read_on": READ_ON},
    "short-pages-form-2025-26": {
        "title": "Self-employment (short) (2026), the form for the tax year 2025 to 2026",
        "url": "https://assets.publishing.service.gov.uk/media/69c12ae013101e9908704a53/SA103S-2026.pdf",
        "status": "READ", "read_on": READ_ON, "read_by": LOCAL_SESSION, "how": _FORM_READ,
        "dates": "a file the publication page lists, with no date of its own"},
    "short-pages-notes-2025-26": {
        "title": "Self employment (short) notes (2026), for the tax year 2025 to 2026",
        "url": "https://assets.publishing.service.gov.uk/media/69ce15395cf899414a0bc69f/SA103S_Notes_2026.pdf",
        "status": "READ", "read_on": READ_ON, "read_by": LOCAL_SESSION, "how": _NOTES_READ,
        "dates": "a file the publication page lists, with no date of its own"},
    "expenses-guide": {
        "title": "Expenses if you're self-employed",
        "url": "https://www.gov.uk/expenses-if-youre-self-employed",
        "first_published": "2014-08-07", "last_updated": "2024-11-08", "status": "READ", "read_on": READ_ON},
    "register": {
        "title": "Check how to register for Self Assessment",
        "url": "https://www.gov.uk/register-for-self-assessment",
        "first_published": "2020-11-18", "last_updated": "2020-11-18", "status": "READ", "read_on": READ_ON},
    "who-must-send": {
        "title": "Self Assessment tax returns: Who must send a tax return",
        "url": "https://www.gov.uk/self-assessment-tax-returns/who-must-send-a-tax-return",
        "first_published": "2012-07-03", "last_updated": "2024-11-05", "status": "READ", "read_on": READ_ON},
    "deadlines": {
        "title": "Self Assessment tax returns: Deadlines",
        "url": "https://www.gov.uk/self-assessment-tax-returns/deadlines",
        "first_published": "2012-07-03", "last_updated": "2024-11-05", "status": "READ", "read_on": READ_ON},
    "ni-rates": {
        "title": "Rates and allowances: National Insurance contributions",
        "url": ("https://www.gov.uk/government/publications/rates-and-allowances-national-insurance-contributions/"
                "rates-and-allowances-national-insurance-contributions"),
        "first_published": "2016-10-20", "last_updated": "2026-04-06", "status": "READ", "read_on": READ_ON},
    "ni-guide": {
        "title": "Self-employed National Insurance rates",
        "url": "https://www.gov.uk/self-employed-national-insurance-rates",
        "first_published": "2012-07-03", "last_updated": "2015-02-10", "status": "READ", "read_on": READ_ON},
}

#  the allowable-expense categories, as the guide's own parts name them (read 2026-11-28); each part is its own page
EXPENSE_CATEGORIES = (
    ("office-property", "Office, property and equipment"),
    ("travel", "Car, van and travel expenses"),
    ("clothing", "Clothing expenses"),
    ("staff", "Staff expenses"),
    ("reselling-goods", "Reselling goods"),
    ("legal-financial", "Legal and financial costs"),
    ("marketing-entertainment-subscriptions", "Marketing and entertainment"),
    ("subscriptions", "Subscriptions"),
    ("training-courses", "Training courses"),
)
EXPENSE_GUIDE_WORDS = ("You can deduct these costs to work out your taxable profit before paying Income Tax as long as "
                       "they’re allowable expenses.")

#  which box of the short pages each figure goes in. W1693: for 2025 to 2026 the form was read (by the Owner's local
#  session, above), so its boxes are READ there, with the pack's mapping (BOX_MAP, below); and its notes (review 1)
SHORT_PAGES = {
    "2025-26": {"status": "READ", "form": "short-pages-form-2025-26", "notes": "short-pages-notes-2025-26",
                "why": ("the form for the tax year 2025 to 2026 was read by the Owner's local session on 2026-11-28 "
                        "(its box numbers and labels, as reported), and its notes the same day (what they say beside "
                        "the boxes, as reported); which box each category goes in is the pack's mapping, read against "
                        "the labels, since the notes explain no box one by one beyond its label")},
    "2026-27": {"status": "NOT READ", "page": "short-pages",
                "why": ("the publication page, read 2026-11-28, lists the form and notes for the tax years up to 2025 "
                        "to 2026 and none for 2026 to 2027, so no box number is given")},
}
SHORT_PAGES_WORDS = ("If you’re self employed, have relatively simple tax affairs and your annual business turnover was "
                     "below the VAT threshold for the tax year, use the SA103S short version of the self-employment "
                     "supplementary pages when filing your SA100 tax return.")

#  the trading allowance and its rule, for each tax year (the page gives it from 6 April 2017 and names no end)
ALLOWANCE_WORDS = (
    "The trading allowance is a tax exemption of up to £1,000 a year for individuals with trading income from: "
    "self-employment",
    "If you use the allowances you can deduct up to £1,000, but not more than the amount of your income.",
    "If your expenses are more than your income it may be beneficial to claim expenses instead of the allowances.",
    "You cannot deduct any other expenses or allowances if you claim the allowances.",
)

FIGURES = {}
for _y in TAX_YEARS:
    FIGURES[(_y, "trading-allowance")] = {
        "what": "The trading allowance", "pence": 100000, "page": "trading-allowance", "words": ALLOWANCE_WORDS[0]}
    FIGURES[(_y, "register-threshold")] = {
        "what": "Gross trading income above which you register for Self Assessment", "pence": 100000,
        "page": "trading-allowance", "words": "gross trading income over £1,000 — register for Self Assessment"}

#  National Insurance for the self-employed, from the rates-and-allowances page's tables 3.1 and 3.2 (read 2026-11-28)
_NI = {
    "2025-26": {"class2-spt": 684500, "class2-week": 350, "class4-lpl": 1257000, "class4-upl": 5027000,
                "class4-main": 6, "class4-upper": 2},
    "2026-27": {"class2-spt": 710500, "class2-week": 365, "class4-lpl": 1257000, "class4-upl": 5027000,
                "class4-main": 6, "class4-upper": 2},
}
_NI_WHAT = {
    "class2-spt": ("Class 2: Small Profits Threshold, a year", "pence",
                   "Small Profits Threshold amount per year"),
    "class2-week": ("Class 2: rate a week (voluntary below the Small Profits Threshold)", "pence", "Rate per week"),
    "class4-lpl": ("Class 4: Lower Profits Limit, a year", "pence",
                   "Self-employed people pay Class 4 National Insurance on profits above the Lower Profits Limit"),
    "class4-upl": ("Class 4: Upper Profits Limit, a year", "pence",
                   "Self-employed people pay a lower rate of Class 4 National Insurance on profits above the Upper "
                   "Profits Limit"),
    "class4-main": ("Class 4: rate between the Lower and Upper Profits Limits", "percent",
                    "Rate between Lower Profits Limit to the Upper Profits Limit"),
    "class4-upper": ("Class 4: rate above the Upper Profits Limit", "percent", "Rate above Upper Profits Limit"),
}
for _y, _vals in _NI.items():
    for _k, _v in _vals.items():
        _what, _unit, _words = _NI_WHAT[_k]
        FIGURES[(_y, _k)] = {"what": _what, _unit: _v, "page": "ni-rates", "words": _words}
#  the guide agrees for 2026 to 2027 (read 2026-11-28), in these words
NI_GUIDE_WORDS = ("If your profits are £7,105 or more a year",
                  "Class 2 contributions are treated as having been paid to protect your National Insurance record.",
                  "If your profits are more than £12,570 a year, you must pay Class 4 contributions.",
                  "6% on profits over £12,570 up to £50,270",
                  "2% on profits over £50,270")

#  the deadlines, as the pages state them; a deadline no page read states is NOT READ and carries no date
DEADLINES = {
    "2025-26": (
        {"what": "Tell HMRC you need to complete a return (register for Self Assessment), if you have not sent a "
                 "return before, or registered before but did not need to send one for 2024 to 2025", "date": "2026-10-05",
         "page": "register",
         "words": ("You must tell HM Revenue and Customs (HMRC) by 5 October 2026 if you need to complete a tax return "
                   "for the previous tax year and you have either: not sent a tax return before; registered before but "
                   "did not need to send a tax return for the tax year 2024 to 2025")},
        {"what": "A paper return reaches HMRC", "date": "2026-10-31", "page": "deadlines",
         "words": "HMRC must receive your paper tax return by 11:59pm on 31 October 2026"},
        {"what": "An online return is submitted, if the bill is to be paid through the tax code", "date": "2026-12-30",
         "page": "deadlines",
         "words": ("If you want to pay your Self Assessment bill through your tax code, you must submit it by 11:59pm "
                   "on 30 December 2026.")},
        {"what": "An online return is submitted", "date": "2027-01-31", "page": "deadlines",
         "words": "You must submit your online tax return by 11:59pm on 31 January 2027"},
        {"what": "The tax owed is paid", "date": "2027-01-31", "page": "deadlines",
         "words": "You need to pay your Self Assessment tax by 11:59pm on 31 January 2027"},
        {"what": "A second payment on account, where payments on account are made", "date": None, "page": "deadlines",
         "as_said": "31 July, with no year given",
         "words": ("There is a second payment deadline of 31 July if you make payments towards your bill - these are "
                   "known as ‘payments on account’.")},
    ),
    "2026-27": (
        {"what": "Tell HMRC you need to complete a return (register for Self Assessment), once gross trading income "
                 "is more than £1,000", "date": "2027-10-05", "page": "trading-allowance",
         "derived": "5 October in the tax year after the tax year 2026 to 2027, by the rule the page states",
         "words": ("If your gross income for a tax year is more than £1,000, you must register for Self Assessment by "
                   "5 October in the following tax year.")},
        {"what": "The paper return, the online return and the payment", "date": None, "status": "NOT READ",
         "page": "deadlines",
         "why": ("the deadlines page, read 2026-11-28, states them for the tax year 2025 to 2026 only, so no date is "
                 "given for 2026 to 2027")},
    ),
}


# ── W1693 (P5.9, part 2): the short pages' boxes, the checklist, the deadlines calendar and the company pack ────────
#  Every record below carries the page it was read from and the date it was read (read_on), or the Owner's ruling it
#  rests on, or says NOT READ with why and carries no figure. The pages were read on 2026-11-28 (READ_ON) unless a
#  record says otherwise.

#  THE SHORT PAGES' BOXES for the tax year 2025 to 2026, as the Owner's local session reported them from the form
#  (PAGES["short-pages-form-2025-26"]): each box and its label, in short
SA103S_BOXES_2025_26 = (
    ("9", "turnover"), ("10", "any other business income"), ("10.1", "trading income allowance"),
    ("11", "goods for resale/used"), ("12", "car, van and travel"), ("13", "wages and staff costs"),
    ("14", "rent, rates, power and insurance"), ("15", "repairs and maintenance"),
    ("16", "accountancy, legal and professional fees"), ("17", "interest and bank/card charges"),
    ("18", "phone, fax, stationery and office costs"), ("19", "other allowable expenses"),
    ("20", "total allowable expenses (boxes 11-19)"), ("21", "net profit"), ("22", "net loss"),
)
#  the turnover rule (review 1): in the notes' own words, as the Owner's local session quoted them; the form says the
#  same, as that session reported it earlier the same day
SA103S_BOX20_ONLY = {"what": "Turnover below which the notes say the total expenses may be given in box 20 alone",
                     "pence": 9000000, "page": "short-pages-notes-2025-26",
                     "words": "If your annual turnover was below £90,000, you may just put your total expenses in box 20",
                     "form_as_reported": "turnover below £90,000 may give total expenses in box 20 only"}
#  WHAT THE NOTES SAY beside the boxes (review 1), as the Owner's local session reported them: they explain no box one by
#  one beyond its label on the form, and add these
NOTES_SAY_2025_26 = {
    "10.1": "if the trading income allowance is claimed, boxes 11 to 20 are left empty",
    "12": "car, van and travel after private use; the notes add only the business share of car running costs",
    "19": "client entertaining is not an allowable expense",
    "20": "the total of boxes 11 to 19",
}
NOTES_GENERAL_2025_26 = {
    "coverage": "the notes do not explain boxes 11 to 19 one by one: each box covers what its label on the form says",
    "not_allowable": "entertaining, depreciation and a sole trader's own drawings are not allowable expenses",
    "detail": "the notes give the detail in Helpsheet 222, which the pack has NOT READ",
}
#  THE PACK'S MAPPING of each of its categories to the form's boxes, read against the form's labels (as reported) and
#  the guide's parts (read 2026-11-28); the notes (review 1) explain no box one by one beyond its label
BOX_MAP = {
    "income": (("9",), "the pack's one income category, the trade's takings, against box 9's label (turnover); the "
                       "pack keeps no category for any other business income (box 10)"),
    "office-property": (("14", "15", "18"),
                        "the guide's part names stationery and phone bills (box 18's label), rent, rates, power and "
                        "insurance costs (box 14's) and repairs and maintenance of business premises and equipment "
                        "(box 15's)"),
    "travel": (("12",), "box 12's label (car, van and travel); the notes add only the business share of car running "
                        "costs"),
    "clothing": (("19",), "the form's labels name no clothing, so other allowable expenses"),
    "staff": (("13",), "box 13's label (wages and staff costs)"),
    "reselling-goods": (("11",), "box 11's label (goods for resale/used)"),
    "legal-financial": (("14", "16", "17"),
                        "the guide's part names accountancy, legal and other professional fees (box 16's label), bank, "
                        "overdraft and credit card charges and interest (box 17's) and insurance policies, which of "
                        "the form's labels only box 14's names"),
    "marketing-entertainment-subscriptions": (("19",), "the form's labels name no marketing, so other allowable "
                                                       "expenses; the notes say client entertaining is not an "
                                                       "allowable expense"),
    "subscriptions": (("19",), "the form's labels name no subscriptions, so other allowable expenses"),
    "training-courses": (("19",), "the form's labels name no training, so other allowable expenses"),
}
BOX_MAPPING_SAID = ("The pack's mapping of its categories to the form's boxes, read against the form's labels as the "
                    "Owner's local session reported them and against the guide's parts; the notes, read the same day, "
                    "explain no box one by one beyond its label, so the mapping stays the pack's own and the Owner "
                    "checks each line against the form.")
#  review 2 - a category's own sentence and a group's: Office, property and equipment and Legal and financial costs
#  share box 14, so each one's total is given with the other's for boxes 14 to 18 at once, not for its own boxes alone
BOX_SPLIT_SAID = ("This category spans more than one of the form's boxes and the pack does not split it: its total is "
                  "given together with that of any other category that shares one of those boxes, for all their boxes "
                  "at once, for the Owner to divide by the lines' descriptions.")
BOX_GROUP_SAID = {
    "one": ("This category spans more than one of the form's boxes and the pack does not split it: its total is given "
            "for these boxes together, for the Owner to divide by the lines' descriptions."),
    "several": ("These categories share {shared} between the boxes they span, and the pack does not split a category: "
                "their total is given for these boxes together, for the Owner to divide by the lines' descriptions."),
}


def _box_groups():
    """The expense boxes the pack can give a figure for: boxes joined by a category that spans them are one group,
    whose total is given for its boxes together. Each expense category is in exactly one group."""
    groups = []
    for slug, _title in EXPENSE_CATEGORIES:
        boxes, cats = set(BOX_MAP[slug][0]), {slug}
        for g in [g for g in groups if g[0] & boxes]:
            groups.remove(g)
            boxes |= g[0]
            cats |= g[1]
        groups.append((boxes, cats))
    order = [b for b, _label in SA103S_BOXES_2025_26]
    return tuple((tuple(sorted(b, key=order.index)), tuple(s for s, _t in EXPENSE_CATEGORIES if s in c))
                 for b, c in sorted(groups, key=lambda g: min(order.index(x) for x in g[0])))


BOX_GROUPS = _box_groups()
SHORT_PAGES["2025-26"].update(labels=dict(SA103S_BOXES_2025_26), map={k: v[0] for k, v in BOX_MAP.items()},
                              reasons={k: v[1] for k, v in BOX_MAP.items()}, mapping=BOX_MAPPING_SAID,
                              split=BOX_SPLIT_SAID, group=BOX_GROUP_SAID, notes_say=NOTES_SAY_2025_26,
                              notes_general=NOTES_GENERAL_2025_26)

#  THE PAGES PART 2 READS, beside PAGES (which are the summary's): each READ on 2026-11-28 unless it says otherwise.
#  The ICO's pages and legislation.gov.uk's show no date of their own of the kind GOV.UK's content record gives, so
#  each says what it shows instead.
_ICO = "https://ico.org.uk/for-organisations/data-protection-fee/"
_CA06 = "https://www.legislation.gov.uk/ukpga/2006/46/section/"
_CA06_DATES = "the version legislation.gov.uk serves, valid from 2026-07-16"
DUE_PAGES = {
    "ico-fee": {"title": "Data protection fee (the ICO)", "url": _ICO, "status": "READ", "read_on": READ_ON,
                "dates": "the page shows no date of its own"},
    "ico-fee-guide": {"title": "Guide to the data protection fee (the ICO)", "url": _ICO + "data-protection-fee/",
                      "status": "READ", "read_on": READ_ON, "dates": "the page shows no date of its own"},
    "ico-fee-changes": {"title": "Changes to the data protection fee (the ICO)",
                        "url": _ICO + "changes-to-the-data-protection-fee/", "status": "READ", "read_on": READ_ON,
                        "dates": "the page shows no date of its own"},
    "ico-register": {"title": "Register (the ICO's data protection fee)", "url": _ICO + "register/", "status": "READ",
                     "read_on": READ_ON, "dates": "the page shows no date of its own"},
    "sole-trader-name": {"title": "Become a sole trader: Choose your business name",
                         "url": "https://www.gov.uk/become-sole-trader/choose-your-business-name",
                         "first_published": "2012-07-03", "last_updated": "2015-02-09", "status": "READ",
                         "read_on": READ_ON},
    "sole-trader-register": {"title": "Become a sole trader: Register as a sole trader",
                             "url": "https://www.gov.uk/become-sole-trader/register-sole-trader",
                             "first_published": "2012-07-03", "last_updated": "2015-02-09", "status": "READ",
                             "read_on": READ_ON},
    "ca2006-s1200": {"title": "Companies Act 2006, section 1200: Application of this Chapter", "url": _CA06 + "1200",
                     "status": "READ", "read_on": READ_ON, "dates": _CA06_DATES},
    "ca2006-s1201": {"title": "Companies Act 2006, section 1201: Information required to be disclosed",
                     "url": _CA06 + "1201", "status": "READ", "read_on": READ_ON, "dates": _CA06_DATES},
    "ca2006-s1202": {"title": "Companies Act 2006, section 1202: Disclosure required: business documents etc",
                     "url": _CA06 + "1202", "status": "READ", "read_on": READ_ON, "dates": _CA06_DATES},
    "ca2006-s1204": {"title": "Companies Act 2006, section 1204: Disclosure required: business premises",
                     "url": _CA06 + "1204", "status": "READ", "read_on": READ_ON, "dates": _CA06_DATES},
    "ch-fees": {"title": "Companies House fees",
                "url": "https://www.gov.uk/government/publications/companies-house-fees/companies-house-fees",
                "first_published": "2019-06-17", "last_updated": "2026-09-25", "status": "READ", "read_on": READ_ON},
    "tm-fees": {"title": "Trade mark forms and fees",
                "url": ("https://www.gov.uk/government/publications/trade-mark-forms-and-fees/"
                        "trade-mark-forms-and-fees"),
                "first_published": "2016-10-20", "last_updated": "2026-07-23", "status": "READ", "read_on": READ_ON},
    "ct-online-closed": {"title": "Filing company accounts and tax returns if you previously used the HMRC online service",
                         "url": ("https://www.gov.uk/guidance/"
                                 "closure-of-the-service-to-file-your-company-accounts-and-tax-return"),
                         "first_published": "2025-03-06", "last_updated": "2026-04-01", "status": "READ",
                         "read_on": READ_ON},
    #  read by W1149 for the formation workpack (docs/business/FORMATION_WORKPACK.md), not again by this round
    "limited-company": {"title": "Set up a private limited company", "url": "https://www.gov.uk/limited-company-formation",
                        "first_published": "2012-07-03", "last_updated": "2025-02-03", "status": "READ",
                        "read_on": "2026-11-20", "read_by": "W1149, for docs/business/FORMATION_WORKPACK.md",
                        "plain_read_by": "an earlier session, for the Owner's own notes on forming a company"},
    #  review 1: decision 9's other half is of a personal kind, kept privately and not written in the tree (W1696's
    #  words, which land first), so its subject is named nowhere here
    "own-check": {"title": "What the Owner's own check before any trading income covers (decision 9)",
                  "plain_title": "What the Owner's own check before any trading income covers",
                  "status": "NOT READ", "tried_on": READ_ON, "url": None,
                  "why": ("the check is of a personal kind and kept privately: no page on it was read by the pack, and "
                          "nothing of it or of the Owner's circumstances is written here, so it was not read and nothing "
                          "is said of it")},
    "ecr2002-reg6": {"title": ("The Electronic Commerce (EC Directive) Regulations 2002, regulation 6: General "
                               "information to be provided by a person providing an information society service"),
                     "url": "https://www.legislation.gov.uk/uksi/2002/2013/regulation/6", "status": "READ",
                     "read_on": READ_ON, "dates": "the version legislation.gov.uk serves, valid from 2026-05-07"},
    "ecr2002-definitions": {"title": "What the 2002 regulations count as an information society service",
                            "status": "NOT READ", "tried_on": READ_ON, "url": None,
                            "why": ("the regulations' own definitions were not read by the pack, so it was not read "
                                    "whether the platform's site is such a service, and nothing is said of it")},
    "company-deadlines": {"title": "A company's filing deadlines (accounts, confirmation statement, CT600)",
                          "status": "NOT READ", "tried_on": READ_ON, "url": None,
                          "why": ("no page on a company's filing deadlines was read by the pack, so it was not read "
                                  "and no date is given")},
}

#  THE OWNER'S RULINGS part 2 rests on (the ruling of 2026-11-28, about 07:30 UK: "I want to go with your
#  recommendations", all fourteen decisions), and R4 of that night (docs/business/FORMATION_WORKPACK.md)
_RULED = "the Owner's ruling of 2026-11-28 (about 07:30 UK), decision "
#  W2704 (an adviser demo) - each ruling's facts in plain words, for the page: the record (ruled, words) stays as ruled,
#  but the page said "decision 8/9", "the outside reviewer", "the AI testers" and a file of the repository to a visitor
_PLAIN_ON = "decided by the Owner on 28 November 2026"
RULINGS = {
    "8": {"ruled": _RULED + "8", "on": "2026-11-28",
          "words": "ICO fee GBP 47 by direct debit before the outside reviewer (not needed for AI testers).",
          "plain": (_PLAIN_ON + ": the ICO fee of £47 is paid by direct debit before a person from outside the project "
                    "reviews the platform")},
    "9": {"ruled": _RULED + "9", "on": "2026-11-28",
          "words": ("Self Assessment: no action until trading income nears GBP 1,000 in a tax year; [its other half, a "
                    "check of the Owner's own before any trading income, is of a personal kind, kept privately and not "
                    "written here]"),
          "plain": (_PLAIN_ON + ": nothing is done about Self Assessment until trading income nears £1,000 in a tax "
                    "year; the Owner's own check before any trading income is personal and kept privately")},
    "11": {"ruled": _RULED + "11", "on": "2026-11-28",
           "words": ("The sole-trader pack runs on the Owner's local install only, records on the Owner's machine; off "
                     "on the public server unless the Owner turns it on."),
           "plain": (_PLAIN_ON + ": this pack runs on the Owner's own computer only and keeps its records there")},
    "R4": {"ruled": "the Owner's ruling R4 of 2026-11-28 (about 01:35 UK), recorded in docs/business/FORMATION_WORKPACK.md",
           "on": "2026-11-28",
           "words": "sole trader first, and no company now. The triggers: a company is formed on the first of these",
           "plain": (_PLAIN_ON + ": trade as a sole trader first, with no company now; a company is formed on the "
                     "first of the four triggers below")},
}
#  W2704 - the page's plain words for the internal ones of a checklist item and an undated event (the record keeps both)
PLAIN_BEFORE_REVIEW = "Before a person from outside the project reviews the platform"
WORKPACK_PLAIN = "the Owner's own notes on forming a company, kept with the project"

#  THE CHECKLIST the Owner works through: nothing on it is done by the platform
CHECKLIST = (
    {"id": "ico-fee", "what": "Pay the ICO data protection fee",
     "when": "Before the outside reviewer; not needed for the AI testers", "ruling": "8",
     "plain_when": PLAIN_BEFORE_REVIEW,
     "how": "On the ICO's own registration service, paid by the Owner by direct debit, each year",
     "figures": (
         {"what": "The fee for tier 1 (micro organisations)", "pence": 5200, "page": "ico-fee-guide",
          "words": "You have a maximum turnover of £632,000 for your financial year or no more than 10 members of "
                   "staff. The fee for tier 1 is £52."},
         {"what": "The discount for paying by direct debit", "pence": 500, "page": "ico-fee-guide",
          "words": "If you choose to pay your fee by direct debit, you will receive an automatic discount of £5 at the "
                   "point of payment."}),
     "derived": {"what": "Tier 1, paid by direct debit", "pence": 4700,
                 "derived": "the tier 1 fee less the direct debit discount, both from the guide: the ruling's GBP 47"},
     "rules": (
         {"page": "ico-fee", "words": "Under the Data Protection (Charges and Information) Regulations 2018, "
                                      "organisations (including sole traders) that use personal information need to "
                                      "pay a data protection fee, unless they are exempt."},
         {"page": "ico-fee-changes", "words": "On Monday 17 February 2025 the cost of the data protection fee "
                                              "increased following a government consultation on proposed changes."},
         {"page": "ico-register", "words": "Use this service to renew your annual data protection fee."},
         {"page": "ico-register", "words": "We will use the information to process your payment and maintain the "
                                           "public register. We will publish all the information you provide, except "
                                           "where we say otherwise."}),
     "not_read": (),
     "platform": "The platform pays nothing and registers nothing: the Owner registers and pays the ICO."},
    {"id": "business-name", "what": "Say the Owner's name and an address on the business's paperwork, when trading "
                                    "under a business name",
     "when": "From the first business letter, order, invoice, receipt or demand for payment under a business name",
     "how": ("A business name is one other than the Owner's own surname, with no addition but a forename or initial "
             "(section 1200, read as the pack paraphrases it). Under one, the Owner's name and an address at which "
             "documents can be served go on the documents section 1202 names, in writing to anyone who asks, and on a "
             "notice at premises customers or suppliers reach; the name must not include the words the GOV.UK page "
             "lists. Where the site is an information society service, it makes available the provider's name, the "
             "geographic address where the provider is established, and details that let the provider be contacted "
             "rapidly and directly, an e-mail address among them (regulation 6(1)(a) to (c) of the 2002 regulations, "
             "the third as the pack paraphrases it)"),
     "figures": (),
     "rules": (
         {"page": "sole-trader-name", "words": "You can trade under your own name, or you can choose another name for "
                                               "your business."},
         {"page": "sole-trader-name", "words": "Sole trader names must not: include ‘limited’, ‘Ltd’, ‘limited "
                                               "liability partnership’, ‘LLP’, ‘public limited company’ or ‘plc’; be "
                                               "offensive; be too similar to another company’s trademarked name"},
         {"page": "sole-trader-name", "words": "You must include your name and business name (if you have one) on "
                                               "official paperwork, for example invoices and letters."},
         {"page": "ca2006-s1200", "words": "This Chapter applies to an individual or partnership carrying on "
                                           "business in the United Kingdom under a business name."},
         {"page": "ca2006-s1201", "words": "The “information required by this Chapter” is— (a) in the case of an "
                                           "individual, the individual's name; ... and, in relation to each person so "
                                           "named, an address at which service of any document relating in any way "
                                           "to the business will be effective."},
         {"page": "ca2006-s1201", "words": "If the individual or partnership has a place of business in the United "
                                           "Kingdom, the address must be in the United Kingdom."},
         {"page": "ca2006-s1202", "words": "A person to whom this Chapter applies must state the information required "
                                           "by this Chapter, in legible characters, on all— (a) business letters, (b) "
                                           "written orders for goods or services to be supplied to the business, (c) "
                                           "invoices and receipts issued in the course of the business, and (d) "
                                           "written demands for payment of debts arising in the course of the "
                                           "business."},
         {"page": "ca2006-s1202", "words": "A person to whom this Chapter applies must secure that the information "
                                           "required by this Chapter is immediately given, by written notice, to any "
                                           "person with whom anything is done or discussed in the course of the "
                                           "business and who asks for that information."},
         {"page": "ca2006-s1204", "words": "A person to whom this Chapter applies must, in any premises— (a) where the "
                                           "business is carried on, and (b) to which customers of the business or "
                                           "suppliers of goods or services to the business have access, display in a "
                                           "prominent position, so that it may easily be read by such customers or "
                                           "suppliers, a notice containing the information required by this "
                                           "Chapter."},
         {"page": "ecr2002-reg6", "words": "A person providing an information society service shall make available "
                                           "to the recipient of the service and any relevant enforcement authority, in "
                                           "a form and manner which is easily, directly and permanently accessible, "
                                           "the following information— (a) the name of the service provider; (b) the "
                                           "geographic address at which the service provider is established;"},
         {"page": "ico-register", "words": "We will publish all the information you provide, except where we say "
                                           "otherwise."}),
     "not_read": ("ecr2002-definitions",),
     "platform": ("The platform files nothing and writes neither the Owner's name nor any address: the Owner writes "
                  "them on the documents, at the address the Owner chooses, and none is kept here.")},
    {"id": "self-assessment", "what": "Register for Self Assessment, once gross trading income in a tax year is more "
                                      "than £1,000",
     "when": "By 5 October after the end of the tax year in which the threshold is passed", "ruling": "9",
     "how": "On HMRC's online service, by the Owner: registering for Self Assessment is how a sole trader registers",
     "figures": (),
     "rules": (
         {"page": "trading-allowance", "words": "If your gross income for a tax year is more than £1,000, you must "
                                                "register for Self Assessment by 5 October in the following tax year."},
         {"page": "register", "words": "You must tell HM Revenue and Customs (HMRC) by 5 October 2026 if you need to "
                                       "complete a tax return for the previous tax year"},
         {"page": "sole-trader-register", "words": "You register as a sole trader by registering for Self "
                                                   "Assessment."}),
     "not_read": (),
     "platform": "The platform registers nothing and files nothing: the Owner registers with HMRC."},
    {"id": "own-check", "what": "The Owner's own check before any trading income (decision 9's other half)",
     "plain_what": "The Owner's own check before any trading income",
     "when": "Before any trading income", "ruling": "9",
     "how": ("Of a personal kind and kept privately: the pack reads nothing for it, and nothing of it or of the Owner's "
             "circumstances is written here"),
     "figures": (), "rules": (), "not_read": ("own-check",),
     "platform": "The platform checks nothing of the Owner's circumstances and keeps no record of them."},
)
CHECKLIST_KEPT = ("The checklist keeps no tick: the Owner works through it and keeps the record of what is done; the "
                  "platform files, registers and pays nothing.")

#  THE CALENDAR'S UNDATED ITEMS: what the Owner's rulings put before an event, not on a day
UNDATED = (
    {"what": "The ICO data protection fee is paid", "as_said": "before the outside reviewer", "ruling": "8",
     "plain_as_said": PLAIN_BEFORE_REVIEW[0].lower() + PLAIN_BEFORE_REVIEW[1:]},
    {"what": "The Owner's own check, of a personal kind", "as_said": "before any trading income", "ruling": "9"},
)
CALENDAR_NOT_READ = {"what": "Every deadline of any other tax year", "status": "NOT READ",
                     "why": ("the pages read on 2026-11-28 state the deadlines for the tax year 2025 to 2026 and the "
                             "registering rule only, so no other year's date is given")}
REMINDERS = ("The calendar is read on this page only: the platform sends no reminder, e-mail or notice, and files "
             "nothing.")

#  THE COMPANY PACK, drafted and held: what incorporating would take, from docs/business/FORMATION_WORKPACK.md (W1149,
#  with the Owner's route of 2026-11-28, W1684), its costs read again on their pages on 2026-11-28
WORKPACK = "docs/business/FORMATION_WORKPACK.md"
COMPANY_HELD = ("Drafted and held: the platform acts on none of it, files nothing and pays nothing. A company is formed "
                "only on the first of the four triggers, and then by the Owner.")
COMPANY_TRIGGERS = (
    {"n": 1, "trigger": "A customer's first payment, or an organisation's contract.", "ruling": "R4"},
    {"n": 2, "trigger": "More than a handful of outside users on the legal or care tools.", "ruling": "R4"},
    {"n": 3, "trigger": "Investment, or a partner joining.", "ruling": "R4"},
    {"n": 4, "trigger": "Profits at which a company would pay less tax, modelled in-house.", "ruling": "R4"},
)
TRIGGERS_RECORDED = {"on": "2026-11-28", "recorded": "none of the four is hit",
                     "by": "by W1693, on the Owner's rulings of 2026-11-28"}
TRIGGER_READS = {
    1: "ledger",
    2: "The pack reads nothing for this trigger: the Owner reads it.",
    3: "The pack reads nothing for this trigger: the Owner reads it.",
    4: ("The pack computes no tax, so it cannot say when a company would pay less; the ruling has that modelled "
        "in-house, and this pack does not model it."),
}
COMPANY_TAKES = (
    {"page": "limited-company", "words": ("It is registered before it starts trading, and may then stay dormant. Its "
                                          "directors keep company and accounting records, confirm Companies House's "
                                          "information in a confirmation statement, and file accounts and tax "
                                          "returns; they stay legally responsible even when they hire help."),
     "as_said": "as docs/business/FORMATION_WORKPACK.md (Route 2) gives the page",
     "plain_as_said": "as the Owner's own notes on forming a company give the page"},   # W2704 - the page's words
)
COMPANY_STEPS = (
    {"n": 6, "step": "Incorporation at Companies House, online: the Owner submits, pays and verifies identity.",
     "figures": ({"what": "Incorporation, online", "pence": 10000, "page": "ch-fees",
                  "words": "Incorporation | £100 | £100 | £124 (online, software, paper)"},)},
    {"n": 7, "step": "The confirmation statement, each year: the Owner, online at Companies House.",
     "figures": ({"what": "The confirmation statement, online", "pence": 5000, "page": "ch-fees",
                  "words": ("Confirmation statement fee (with your first statement in the 12 month payment period) | "
                            "£50 | £50 | £110 (online, software, paper)")},)},
    {"n": 8, "step": ("The annual accounts (micro-entity, FRS 105) and the Corporation Tax return (CT600): prepared "
                      "in-house and checked, then filed by the Owner, the accounts at Companies House and the return "
                      "through the cheapest recognised software."),
     "figures": (),
     "rules": ({"page": "ct-online-closed", "words": "The ‘File your accounts and Company Tax Return’ online service "
                                                     "closed on 31 March 2026."},
               {"page": "ct-online-closed", "words": "From 1 April 2026 you should use commercial software to file "
                                                     "annual accounts and Company Tax Returns with HMRC."},
               {"page": "ct-online-closed", "words": "You need to continue to file annual accounts with Companies "
                                                     "House."}),
     "not_read": "the price of a recognised software route: NOT READ, so none is given"},
    {"n": 9, "step": ("The mark's transfer to the company: an IP assignment deed signed by the Owner, then the TM16 "
                      "filed and paid by the Owner at the UK IPO."),
     "figures": ({"what": "Form TM16, to record a change of ownership", "pence": 6000, "page": "tm-fees",
                  "words": "TM16 | Application to record a change of ownership | £60 | April 2026"},)},
)
COMPANY_CONTENTS = (
    ("The micro-entity accounts (FRS 105)", "held: no figure until a company exists; FRS 105 is named by the Owner's "
                                            "direction, and no page on it was read"),
    ("The CT600 figures", "held: none until a company's first accounting period"),
    ("The IP assignment deed", "held: not drafted here; the deed is signed by the Owner, and its text waits for the "
                               "trigger"),
    ("A TM16 checklist", "the form TM16 records the change of ownership, filed and paid by the Owner (step 9)"),
    ("The filing route", "Companies House online (steps 6 and 7); HMRC through commercial software since 1 April 2026 "
                         "(step 8)"),
    ("The confirmation statement", "each year, online, by the Owner (step 7)"),
    ("The deadlines", "NOT READ: no page on a company's filing deadlines was read, so no date is given"),
)
