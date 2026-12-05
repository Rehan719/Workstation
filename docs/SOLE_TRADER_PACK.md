# The sole-trader pack (W1692 and W1693)

Prepared, checked, not advice: the Owner is responsible for every figure entered with HMRC, and nothing is filed by the platform.

The Owner runs as a sole trader first, with no company now (the Owner's ruling of 2026-11-28, recorded in
`docs/business/FORMATION_WORKPACK.md`). The pack prepares and checks; the Owner alone signs in, submits, pays and
verifies identity with HMRC, and no session files anything. It computes no tax.

## Where it runs (the Owner's ruling of 2026-11-28, decision 11)

- The pack runs on the Owner's own local install, and its records stay on the Owner's machine.
- Its routes (`/api/v1/sole-trader/...`, `agentic_core/api/sole_trader.py`) answer only when the machine runs with
  sign-in off and is not a production deployment, the Owner's own single-person install, or when the machine runs
  with sign-in on and its own setting `SOLE_TRADER_PACK_ENABLED` holds the word true; and then only to the
  administrator's account, which is the Owner's.
- The setting is off by default and is set nowhere in this repository. On the public server sign-in is on, so the pack
  is off there unless the Owner sets the machine's own setting to the word true; a test sets it only in its own
  process.
- A production deployment with sign-in off never serves the pack, whatever the setting says (review 2). Every image
  this repository builds runs with `ENVIRONMENT` production (the Dockerfile, both compose files and `render.yaml`), and
  `render.yaml` and the local compose file run it with sign-in off, where every caller would be taken for the Owner.
  To use the pack from such an image, turn sign-in on and then the setting.
- With sign-in on, a caller who is not signed in is refused first (401), as every route that asks who is calling
  refuses one; then, with the setting off, every route answers 404 with a sentence, to anyone signed in; with the
  setting on, an account that is not the administrator's is answered 403 with a sentence.

## The records

- They are kept under the data root, in a folder of their own: `data/sole_trader_pack/ledger.json` with the default
  data root (`DATA_DIR`), written whole by the tree's atomic write helper under the store's lock. The folder is ignored
  by git (`.gitignore`), and no record of the pack is ever in the repository or the register.
- The ledger is append-only. A line keeps its date, its description and its amount in integer pence; a bank export's
  other columns are not read into it, and a sort code and account number written together in a description, or a UK
  IBAN, are masked before the line is kept (the account's last four digits stay). An entry is never edited or
  deleted: a wrong entry is answered by a reversal entry, and the line then waits for the Owner's category again.
- Receipts are not stored by the platform: an entry carries a note only, where the Owner says where the receipt is kept.

## What part 1 does

- The ledger, from a bank's CSV export: the header row and its columns are found by their names (a date, a
  description and an amount, or a date, a description, a paid-in and a paid-out column), and a file the pack cannot
  read whole is refused with a sentence and nothing written. A debit/credit column beside an unsigned amount gives
  the money's direction (DR paid out, CR paid in). Refused, among others: a row whose cells do not line up with the
  header row (a figure such as 1,234.56 written without quotes splits into two cells), a totals or balance row (the
  ledger keeps every line it is given, so such a row is removed from the file first), a sign inside brackets, and an
  amount of £1,000,000,000 or more. Refused too (review 2): a money cell of one to three whole digits followed by a
  cell of exactly three digits, in a row of any width (1,234.56 written without quotes, where a bank leaves off an
  empty last cell; export with quoted amounts or without the balance column), a line not yet settled (a pending
  block, or a status column's pending, declined or reverted), a currency other than GBP, a fee in a column of its own,
  a time given in a zone, and a space inside a figure other than between groups of three digits. Debit/Credit marks
  give the direction under a column of any name.
- What the import read is said with its answer: the date order (day/month/year is a UK bank's, and a month-first
  export whose days are all 12 or under is read day first, so the answer says the earliest and the latest date and
  that each would read month first too), and which sign was read as paid in (above nought, as a bank's account
  writes it, or the debit/credit column, or the paid-in and paid-out columns). A card's export that writes a
  purchase above nought is read the account's way, so each such purchase shows as paid in: each line says its
  direction on the page.
- Each line waits until the Owner confirms its category: income, one of the allowable-expense categories, personal,
  or a transfer between the Owner's own accounts. Nothing is guessed, and nothing unconfirmed is counted. Each confirm
  step shows the line's date and amount with its direction; the confirmation sends them, the route holds them against
  the line's own, and its answer says them again with what the entry does to the summary.
- The Self Assessment self-employment summary, for a chosen tax year (6 April to 5 April): the totals of the confirmed
  entries per category, the trading allowance compared with the actual expenses (both profits shown, the lower named,
  the choice the Owner's), the thresholds compared with the totals, each by its page's own test (more than, for
  registering and Class 4; at or above, for Class 2), and the deadlines. The totals tie back to the
  ledger in integer pence, summed over the entries and over the lines, and a ledger whose two sums differ is not shown.
- The page is in the Owner's area of the app: Sole trader, in the sidebar's System group, shown to the administrator
  (and with sign-in off), at `/sole-trader`.

## The pages its figures were read from, on 2026-11-28

Every rate, threshold and deadline is a record in `agentic_core/api/sole_trader_pages.py` with the page it was read
from, the date it was read and the page's own words.

- Tax-free allowances on property and trading income: the trading allowance, £1,000, and its rule; registering above
  £1,000 of gross trading income, by 5 October after the tax year. Read.
- Self Assessment: self-employment (short) (SA103S), the publication page. Read. The form and its notes for the tax
  year 2025 to 2026 are files on assets.publishing.service.gov.uk, which this session's network refused, and the
  expense categories are those of the guide below. The page lists no form for 2026 to 2027. W1693: the form for 2025
  to 2026 was read on 2026-11-28 by the Owner's local session, on the Owner's own machine, which reported its box
  numbers and their labels, in short; the pack records them as reported. The notes were read the same day by the
  same session, with a PDF text tool; what they say beside the boxes is recorded as reported.
- Expenses if you're self-employed, and its parts: the allowable-expense categories. Read.
- Check how to register for Self Assessment, and Self Assessment tax returns (who must send a return, registering, the
  deadlines). Read. The deadlines are stated there for the tax year 2025 to 2026 only; for 2026 to 2027 they are NOT
  READ, apart from registering, which the trading allowance page's rule gives.
- Rates and allowances: National Insurance contributions (2025 to 2026 and 2026 to 2027), and Self-employed National
  Insurance rates (2026 to 2027). Read.

## Part 2 (W1693)

The same gate and the same sentence; nothing in part 2 writes, files, pays or sends anything.

- The short pages' boxes, for the tax year 2025 to 2026 only (the form read, as above): box 9 turnover, box 10 any
  other business income, box 10.1 the trading income allowance, boxes 11 to 19 the expenses, box 20 their total, box
  21 net profit and box 22 net loss. The summary names each category's boxes by the pack's own mapping, read against
  the form's labels as reported and the guide's parts (the notes, read the same day, explain no box one by one
  beyond its label), and lists the boxes with their figures on each basis, with what the notes say beside boxes
  10.1, 12, 19 and 20: with the actual expenses, and with the trading allowance
  (box 10.1, and no expense, as the allowance page says). Two categories span several boxes (Office, property and
  equipment: boxes 14, 15 and 18; Legal and financial costs: boxes 14, 16 and 17), so boxes 14 to 18 are given their
  total together, for the Owner to divide. A year whose confirmed income is below nought (refunds above the takings)
  gives box 9, the turnover, no figure, since no page read says how such a year is entered; boxes 21 and 22 stay the
  summary's profit. The notes' rule ("If your annual turnover was below £90,000, you may just
  put your total expenses in box 20") is compared with the income. The notes also say that entertaining, depreciation
  and a sole trader's own drawings are not allowable, and give the detail in Helpsheet 222 (NOT READ). Any other tax
  year: NOT READ, and no box is named.
- The checklist the Owner works through (`GET /api/v1/sole-trader/checklist`): the ICO data protection fee (before the
  outside reviewer, by the Owner's ruling of 2026-11-28, decision 8; £52 for tier 1 and £5 off by direct debit, read
  on the ICO's own pages that day; the ICO publishes what a registration gives, except where it says otherwise); the
  business-name disclosure (GOV.UK's Become a sole trader, and sections 1200, 1201, 1202 and 1204 of the Companies Act
  2006, read that day: under a name other than the Owner's own surname, the Owner's name and an address for documents
  on the business's letters, orders, invoices, receipts and demands, in writing on request, and on a notice at
  premises customers reach; and regulation 6 of the Electronic Commerce Regulations 2002, read that day: a site that
  is an information society service makes available the provider's name, geographic address and contact details, an
  e-mail address among them; whether the platform's site is one, by the regulations' definitions, NOT READ);
  registering for Self Assessment by 5 October after the tax year whose gross trading income is more than £1,000, with
  the ledger's confirmed income for each year compared; and the Owner's own check before any trading income (decision
  9's other half: of a personal kind and kept privately, so the pack reads nothing for it and nothing of it or of the
  Owner's circumstances is written). The checklist keeps no tick.
- The deadlines calendar (`GET /api/v1/sole-trader/calendar`): the dates the pages gave for 2025 to 2026 (registering
  5 October 2026, a paper return 31 October 2026, an online return for the tax code 30 December 2026, an online return
  31 January 2027, the payment 31 January 2027), each with its page and the date it was read, said as passed or to
  come on the machine's date; the second payment on account (31 July, with no year given) and the rulings' events
  undated; registering for 2026 to 2027 by the allowance page's rule (5 October 2027, derived); the other 2026 to 2027
  deadlines and every other year NOT READ. It is read on the page only: the platform sends no reminder.
- The company pack, drafted and held (`GET /api/v1/sole-trader/company-pack`): what incorporating would take, from
  `docs/business/FORMATION_WORKPACK.md` (steps 6 to 9 of the in-house route, and its contents), each cost with the
  page it was read from on 2026-11-28 (Companies House's fees: incorporation online £100, the confirmation statement
  £50; the UK IPO's fees: TM16 £60; HMRC's online service for a company's accounts and return closed on 31 March
  2026), a company's own deadlines NOT READ; held behind the four triggers of the Owner's ruling R4, with the trigger
  check the Owner reads (none hit, as recorded on 2026-11-28; the ledger's confirmed income said for the first). The
  platform acts on none of it.
- The page: below the summary on Sole trader, the calendar, the checklist and the company pack, each read again when
  the ledger is.
