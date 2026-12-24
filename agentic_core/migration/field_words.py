"""THE ONE PAY AND PERFORMANCE REFUSAL LIST (merged round G89: FU-2847 and FU-2850; P16.25).

Two writers refuse a pay or performance field by its NAME, naming the field and never its value: the named products'
field refusal (migration/products.py name_refusal, G39 W3117) and BM-11's people and seat writers
(org/imported_people.py migration_field_refusal, G38 W3112). Each held its own word list; this module is the one list
both read (FU-2847), and the one reading of a field's name:

  words      a name's words (snake, kebab, camel and spaced) and each pair of neighbours run together;
  folded     compatibility forms folded (NFKC), invisible format characters removed, letters drawn like Latin ones
             (Cyrillic and Greek) read as the Latin letter, accents dropped (review 1 of G39);
  readings   the folded name, and (FU-2850) the same with each DIGIT DRAWN LIKE A LETTER read as that letter
             (0 o, 1 i or l, 3 e, 4 a, 5 s, 7 t), only inside a run of letters and digits that holds a letter: so
             "s4lary", "p4y" and "r3ligion" are read as salary, pay and religion, while a number standing alone
             ("2026", "line 1") is never read as letters;
  stems      long enough to name only these fields, read inside a glued name ("basesalary", "performancescore").

PEOPLE ONLY: "gross" and "net" name pay on a person's record, and "review" a performance review; on an invoice or an
order they are amounts and states, so the products' refusal does not read them (pay_or_performance(people=True) does).
The messages stay each writer's own. Nothing here reads a value, calls a model or reaches the network."""
from __future__ import annotations

import re
import unicodedata
from typing import List, Optional

PAY_WORDS = ("salary", "salaries", "salaried", "pay", "paid", "payroll", "payrate", "payslip", "wage", "wages", "rate",
             "rates", "hourly", "remuneration", "compensation", "bonus", "bonuses", "stipend", "earnings", "overtime",
             "commission")
PERFORMANCE_WORDS = ("performance", "rating", "ratings", "rated", "appraisal", "appraisals", "score", "scores",
                     "ranking", "rank", "kpi", "grade", "productivity")
#  pay and performance only on a person's record: an invoice's gross and net are amounts, a ticket's review a state
PEOPLE_PAY_WORDS = ("gross", "net")
PEOPLE_PERFORMANCE_WORDS = ("review", "reviews")
PAY_STEMS = ("salar", "payroll", "payslip", "payrate", "paygrade", "wages", "remunerat", "compensation", "stipend",
             "hourlyrate", "overtime")
PERFORMANCE_STEMS = ("performance", "appraisal", "perfscore", "perfrating", "productivity")
#  letters drawn like Latin ones (Cyrillic and Greek), read as the Latin letter: "ѕalary" is a salary field
LOOKALIKES = str.maketrans("аеіјорсухѕԁһӏԛԝ" "αεικνορτυχ" "АВЕНІЈКМОРСТУХЅ" "ΑΒΕΗΙΚΜΝΟΡΤΥΧΖ",
                           "aeijopcyxsdhlqw" "aeiknoptux" "ABEHIJKMOPCTYXS" "ABEHIKMNOPTYXZ")
#  FU-2850: digits drawn like letters; 1 is read both ways (i and l)
#  review 1 of G89: and the signs drawn like letters ("$alary", "p@y"), read the same way inside a run
DIGIT_LETTERS = (str.maketrans("013457$@", "oieastsa"), str.maketrans("013457$@", "oleastsa"))
_RUN = re.compile(r"[A-Za-z0-9$@]+")


def field_words(name: str) -> List[str]:
    """A name's words and each pair of neighbours run together (snake, kebab, camel and spaced names)."""
    w = re.sub(r"([a-z])([A-Z])", r"\1_\2", str(name))
    parts = [x for x in re.split(r"[^a-z0-9]+", w.lower()) if x]
    #  review 1 of G89: letters spelled out one by one ("P A Y", "k_p_i") are read as the word they spell
    spelt, run = [], []
    for x in parts + [""]:
        if len(x) == 1:
            run.append(x)
            continue
        if len(run) > 1:
            spelt.append("".join(run))
        run = []
    return parts + [a + b for a, b in zip(parts, parts[1:])] + spelt


def folded(name: str) -> str:
    """The name as the refusals read it: compatibility forms folded (NFKC), invisible format characters removed,
    letters drawn like Latin ones read as Latin, accents dropped."""
    s = unicodedata.normalize("NFKC", str(name))
    s = "".join(c for c in s if unicodedata.category(c) != "Cf").translate(LOOKALIKES)
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c))


def _digits_as_letters(s: str, table: dict) -> str:
    def one(m: "re.Match[str]") -> str:
        run = m.group(0)
        if not any(c.isalpha() for c in run) or not any(c.isdigit() or c in "$@" for c in run):
            return run
        #  review 2 of G89: the letters keep their case, so a camel name's words still split ("myP4y" reads
        #  "myPay": my, pay); a run in capitals reads its digits as capitals ("P4Y" reads "PAY")
        out = run.translate(table)
        return out.upper() if run.upper() == run else out
    return _RUN.sub(one, s)


def readings(name: str) -> List[str]:
    """The folded name, then (FU-2850) each reading with its digits drawn like letters read as letters (once per
    reading of 1), without repeats."""
    f = folded(name)
    out = [f]
    for t in DIGIT_LETTERS:
        d = _digits_as_letters(f, t)
        if d not in out:
            out.append(d)
    return out


def pay_or_performance(name: str, *, people: bool = False) -> Optional[str]:
    """"pay", "performance" or None: what a field of this name is, read by its words and, for the long stems, inside a
    glued name, under every reading. people: the people writers' words too (gross, net, review)."""
    pay = PAY_WORDS + (PEOPLE_PAY_WORDS if people else ())
    perf = PERFORMANCE_WORDS + (PEOPLE_PERFORMANCE_WORDS if people else ())
    for f in readings(name):
        words = field_words(f)
        glued = re.sub(r"[^a-z0-9]+", "", f.lower())
        if any(w in pay for w in words) or any(s in glued for s in PAY_STEMS):
            return "pay"
        if any(w in perf for w in words) or any(s in glued for s in PERFORMANCE_STEMS):
            return "performance"
    return None
