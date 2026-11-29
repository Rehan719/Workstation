"""W1692 (P5.9) - the GOV.UK pages the sole-trader pack reads its figures from, as read on 2026-11-28, and nothing else.

Every rate, threshold and deadline the pack shows is a record here carrying the page it was read from and the date
it was read, with the page's own words. A page that could not be read is kept as NOT READ, with why, and carries no
figure: nothing here is written from memory. The dates "first_published" and "last_updated" are the ones GOV.UK's own
content record gives for the page (there, a page's last update is its last major change).

Read on 2026-11-28 through GOV.UK's content API (www.gov.uk/api/content/...), which serves each page's own text:
- the trading allowance: Tax-free allowances on property and trading income;
- the self-employment (short) pages (SA103S): the publication page, which lists the form and its notes; the form and
  the notes themselves are PDF files on assets.publishing.service.gov.uk, which this session's network refused on
  2026-11-28, so neither was read: the box each figure goes in is NOT READ, and the expense categories are the ones
  GOV.UK's guide Expenses if you're self-employed names, read the same day;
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
        "status": "NOT READ", "tried_on": READ_ON, "why": _ASSET_REFUSED},
    "short-pages-notes-2025-26": {
        "title": "Self employment (short) notes (2026), for the tax year 2025 to 2026",
        "url": "https://assets.publishing.service.gov.uk/media/69ce15395cf899414a0bc69f/SA103S_Notes_2026.pdf",
        "status": "NOT READ", "tried_on": READ_ON, "why": _ASSET_REFUSED},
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

#  which box of the short pages each figure goes in: the form and its notes were not read (above)
SHORT_PAGES = {
    "2025-26": {"status": "NOT READ", "form": "short-pages-form-2025-26", "notes": "short-pages-notes-2025-26",
                "why": ("the form and its notes for the tax year 2025 to 2026 were not read (" + _ASSET_REFUSED
                        + "), so no box number is given")},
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
