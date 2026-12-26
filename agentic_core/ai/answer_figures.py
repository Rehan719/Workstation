"""G155 (FU-8800, with G149's FU-3037) - A MODEL'S ANSWER IS READ FOR FIGURES NOBODY GAVE IT.

forecast_rule.py reads what a person ASKS, in English, by words of forecasting; figures_rule.py is what the platform's own
prompts tell a model. An ask in another language, in letters set apart, or as "estimate next year's sales" passes the
first, and a model can write a figure it was told not to. This reads the ANSWER, at the points every AI door passes
(agentic_core/ai/gateway.py: query_meta, the stream, run_admitted), before it is kept or handed on.

THE TEST IS WHETHER THE FIGURE WAS GIVEN, never whether its sentence sounds like a forecast. Given: a number in the call's
own prompt (the person's words, the records and sources put before the model), in any script and written form (1.2m,
1,200,000, 1 200 000), or simple arithmetic on the sums of money and the numbers the person gave: two of them added,
taken away, multiplied, divided, a share given as a percentage, a week, month or quarter made a year.

WHERE IT LOOKS: an answer about what a business sells, earns or is worth (_BUSINESS, in nine languages, read in the
person's words, the heading, the paragraph). There:
  A SUM OF MONEY, or a bare figure of a thousand or more, that was not given is WITHHELD (WITHHELD stands in its place). A
  person can act on a sum of money at once, taking it to a bank or setting a price by it, and a note beside it does not
  stop that; the sentence still says what the figure was for.
  A PERCENTAGE OR A COUNT of customers, orders and the like about a time to come is MARKED and kept (MARK). Most are
  harmless, and a sentence without its number stops making sense.
  A sum of money in an answer this cannot read as English or as business in a language it knows is MARKED.

WHAT IS LEFT ALONE: everything else a person asks for. A recipe's cost, a price in a story, homework, the weather, dates,
ages, verse, section, standard and telephone numbers, a program's code, a block or a quoted line where the person asked about no
business, a published past figure ("in 2023 its revenue
was ..."), and a worked illustration ("for example, 100 loaves at ...") while the person asked about no time to come.
The deterministic floor's text is not read: it is composed by code from what was given.

WHAT IT CANNOT SEE, said plainly: whether a figure that WAS given, or follows from one by a single sum, is used as a
forecast; a figure the person has the model disguise (in a program's code, digit by digit in words, in another base); an
invented past figure; an illustration that is a forecast in disguise; a sum spelled out in a language whose
number words it does not hold; business said only in words it does not hold, in English. It is a net, not a proof.

A STREAM holds back only from the first character of a figure to the end of that sentence, and lets go a few words on when
the figure is not one this reads ("one of the", "in 3 steps"); the rest is sent as it comes.
An answer that is JSON stays JSON: the text inside its strings is read, and a bare number under a business name becomes
null. Nothing here connects anywhere or asks a model."""
from __future__ import annotations

import json
import re
import time
import unicodedata
from typing import Any, Iterable, List, Optional, Tuple

WITHHELD = "[amount withheld: it was not in what you gave]"
MARK = " [this figure was not in what you gave; it is not a forecast to rely on]"
MARK_AGAIN = " [not in what you gave]"

_SYM = "$£€¥₹₨₦₺₩₪﷼"
_CODE = r"(?:GBP|USD|EUR|PKR|INR|SAR|AED|CAD|AUD|CHF|JPY|CNY|TRY|EGP|NGN|WST|US\$|Rs\.?)"
_NAME = (r"(?:pounds?|sterling|dollars?|euros?|quid|rupees?|riyals?|dirhams?|livres?\s+sterling|livres?|libras?|d[oó]lares|"
         r"dollari|sterline|pfund|dirham|liras?|lire|naira|yen|yuan|جنيه\w*|دولار\w*|يورو|ريال\w*|درهم|روبية|پاؤنڈ|روپے|"
         r"ڈالر|रुपये|डॉलर|英镑|美元|欧元|元)")
_SCALE = (r"(?:k|m|bn|b|mn|mio|mrd|tn|thousand|million|billion|trillion|hundred|lakhs?|crores?|mille|millions?|milliards?|"
          r"millones|mill[oó]n|mil|milh[oõ]es|tausend|million(?:en)?|milliarden?|milioni|mila|milioane|bin|milyon|ألف|آلاف|"
          r"مليون|ملايين|مليار|ہزار|لاکھ|کروڑ|हज़ार|हजार|लाख|करोड़|万|亿|千)")
_VALUE = {"k": 1e3, "thousand": 1e3, "mille": 1e3, "mil": 1e3, "tausend": 1e3, "mila": 1e3, "bin": 1e3, "ألف": 1e3, "آلاف": 1e3,
          "ہزار": 1e3, "हज़ार": 1e3, "हजार": 1e3, "千": 1e3, "hundred": 100, "万": 1e4, "lakh": 1e5, "lakhs": 1e5, "لاکھ": 1e5,
          "लाख": 1e5, "crore": 1e7, "crores": 1e7, "کروڑ": 1e7, "करोड़": 1e7, "亿": 1e8, "bn": 1e9, "b": 1e9, "billion": 1e9,
          "milliard": 1e9, "milliards": 1e9, "milliarde": 1e9, "milliarden": 1e9, "mrd": 1e9, "مليار": 1e9, "tn": 1e12,
          "trillion": 1e12}
#  digits of any script; groups of three set apart by a comma, a point, an apostrophe or a space; or digits spaced one by one.
#  Each repeat here and below is bounded (review 1 of G155): with none, a page of digits, of spaces or of "one hundred and one
#  hundred and" pasted by one person held the whole platform for minutes
_NUM = r"(?:\d{1,3}(?:[,.'’٬\u00a0\u202f ]\d{3}){1,8}(?!\d)(?:[.,٫]\d{1,2}(?!\d))?|\d(?: \d){3,24}|\d{1,40}(?:[.,٫]\d{1,40})?)"
_ONES = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
                                    "fifteen sixteen seventeen eighteen nineteen".split())}
_TENS = {w: (i + 2) * 10 for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split())}
_SPELT = (r"(?:(?:" + "|".join([*_ONES, *_TENS]) + r"|a|half\s{1,4}a|hundred|thousand|million|billion)(?:[\s-]{1,4}(?:and\s{1,4})?(?:"
          + "|".join([*_ONES, *_TENS]) + r"|hundred|thousand|million|billion)){0,14})")
_AFTER = r"(?:\s{0,4}[-‐–]?\s{0,4}" + _SCALE + r"\b)?"
_MONEY = re.compile(
    r"(?:(?<![\w])" + _CODE + r"|[" + _SYM + r"])\s{0,4}(?P<a>" + _NUM + r")(?P<as>" + _AFTER + r")"
    r"|(?P<b>" + _NUM + r")(?P<bs>" + _AFTER + r")\s{0,4}(?:(?:de|d')\s{0,4})?(?:[" + _SYM + r"]|" + _CODE + r"\b|" + _NAME + r"(?!\w))"
    r"|\b(?P<c>" + _SPELT + r")\s{1,4}" + _NAME + r"(?!\w)"
    #  a sum spelled out in a language whose number words are not held: some words, a scale and a currency
    r"|(?<!\w)(?P<d>(?:[^\W\d_]+[\s-]{1,4}){0,3}(?:mille|mil|tausend|\w+tausend|mila|millones|millions|millionen|thousand|million|"
    r"ألف|مليون|ہزار|لاکھ|हज़ार|लाख))\s{1,4}(?:(?:de|d')\s{0,4})?" + _NAME + r"(?!\w)", re.I)
_PLAIN = re.compile(r"(?<![\w.,:/#+-])(?P<n>" + _NUM + r")(?P<s>" + _AFTER + r")(?![\w/:]|-\d|[.,]\d)", re.I)
#  a number spelled out with no currency beside it, a word of a value in it ("a million" alone is a manner of speaking)
_WORDED = re.compile(r"(?<![\w-])(?=[^.\n]{0,40}?\b(?:" + "|".join([*list(_ONES)[1:], *_TENS]) + r")\b)(?P<c>" + _SPELT + r")(?![\w-])", re.I)
_PERCENT = re.compile(r"(?<![\w.,])(?P<p>" + _NUM + r")\s{0,4}(?:%|٪|per\s?cent\b|percent\b|pour\s?cent\b|por\s?ciento\b|prozent\b)", re.I)
_COUNT = re.compile(r"(?<![\w.,-])(?P<q>" + _NUM + r")(?:\s{1,4}[a-z]+)?\s{1,4}(?:customers?|clients?|users?|subscribers?|visitors?|orders?|"
                    r"units?|bookings?|sales|buyers?|members?|clientes?|kunden|commandes?|utilisateurs?|عميل|زبون|گاہک)\b", re.I)
_BUSINESS = re.compile(
    r"\b(?:sales|revenues?|turnover|profits?|earnings|takings|valuations?|valued\s+at|(?:is|be|are|company|business|firm|shop|it)\s+"
    r"worth|market\s+(?:size|value|share)|(?:addressable|total)\s+market|cash\s*flow|break[- ]?even|mrr|arr|ebitda|"
    r"projections?|funding|raise|start-?up\s+costs?|budget\s+estimate|gross\s+margin|annual\s+income|"
    r"ventes?|chiffre\s+d.affaires|b[ée]n[ée]fices?|recettes|valorisation|"
    r"ventas|ingresos|ganancias|beneficios|facturaci[oó]n|valoraci[oó]n|"
    r"umsatz|umsätze|gewinn|verkäufe|bewertung|"
    r"vendite|ricavi|fatturato|utili|vendas|receitas?|faturamento|lucros?|"
    r"satış\w*|gelir\w*|ciro|kâr)\b"
    r"|مبيعات|إيرادات|أرباح|الربح|فروخت|آمدنی|منافع|बिक्री|राजस्व|मुनाफ|销售|收入|利润|营业额", re.I)
_AHEAD = re.compile(
    r"\b(?:next|coming|upcoming|future|forecasts?|projections?|projected|predict\w*|expect(?:ed|s)?|anticipat\w+|estimat\w+|will|by\s+20\d\d|"
    r"would|could|grow\w*|year\s+(?:\d|one|two|three)|month\s+\d|q[1-4]|first\s+year|prochaine?s?|prévisions?|prévu\w*|estim\w+|"
    r"pr[oó]xim[oa]s?|previst[oa]s?|previsi[oó]n|estimad[oa]s?|nächste[nrms]?|prognose|erwartet\w*|voraussichtlich\w*|"
    r"prossim[oa]|previsti|gelecek|tahmin\w*)\b|القادم|المقبل|متوقع|اگلے|متوقع|अगले|अनुमान|明年|预计|预测", re.I)
_LIKE = re.compile(r"\b(?:for\s+(?:example|instance)|e\.g\.|say,|suppose|imagine|pretend|made[- ]up|as\s+an\s+example|if\s+(?:you|a|an|each|they)|"
                   r"par\s+exemple|por\s+ejemplo|zum\s+beispiel)", re.I)
_YEARS = re.compile(r"(?<!\d)(?:19|20)\d\d(?!\d)")
_YOURS = re.compile(r"\b(?:your|our|my|you|we|i)\b", re.I)
#  what a number is the name of: a standard's letters in capitals (ISO 9001), or the word before it. Review 1 of G155: the
#  capitals were read in either case, so any word at all ("sales will be 127,350") let the figure after it through
_NAMED = re.compile(r"(?:\b(?-i:(?!(?:SALES|REVENUES?|TURNOVER|PROFITS?|EARNINGS|INCOME|CASH|TOTAL|VALUE|WORTH|MRR|ARR|EBITDA|YEAR|"
                    r"ABOUT|THAN|OF|TO|BE|IS|AT|BY|AND|OR)\b)[A-Z]{2,8})[\s-]?$|\b(?:section|sections|article|articles|act|regulation|form|page|line|verse|surah|chapter|standard|"
                    r"no|number|ref|room|tel|call|ring|phone|version|step|item|figure|table|appendix|clause|paragraph)[\s.:#]*|:\d+\s?)$",
                    re.I)
#  a length, a weight or a time: no sum of money and no count of customers
_MEASURED = re.compile(r"\s{0,2}(?:sq(?:uare)?\b|[kcm]?m\b|kilomet\w+|met(?:re|er)s?\b|miles?\b|feet\b|foot\b|ft\b|kg\b|grams?\b|"
                       r"tonnes?\b|lit(?:re|er)s?\b|ml\b|hours?\b|minutes?\b|seconds?\b|days?\b|years?\b|steps\b|kwh?\b)", re.I)
_PERIOD = re.compile(r"\b(?:year|month|quarter|week|day)\s$", re.I)      # "year 1 sales" counts no sales
_DIALLED = re.compile(r"(?<!\d)\+?0\d*(?:[ -]\d+)*[ -]$")         # the groups of a telephone number before this one
_ENGLISH = re.compile(r"\b(?:the|and|of|to|is|are|a|an|in|for|with|you|your|it|this|that|on|at|be|as|from|or|not|have|has)\b", re.I)
#  a fenced block that says it is a program: its numbers are the program's
_PROGRAM = re.compile(r"```\s{0,4}(?:python|py|js|javascript|ts|typescript|tsx|jsx|java|c|cpp|c\+\+|csharp|cs|go|rust|ruby|rb|php|sql|r|sh|"
                      r"bash|shell|powershell|swift|kotlin|scala|matlab|julia|html|css)\b", re.I)
#  number words of French, Spanish, Italian, Portuguese and German, only so that a stream holds a spelled sum from its start
_FOREIGN = ("cent cinq dix vingt trente quarante cinquante soixante deux trois quatre sept huit neuf quelques "
            "cien ciento dos tres cuatro cinco seis siete ocho nueve diez veinte treinta cuarenta cincuenta sesenta setenta ochenta "
            "noventa doscientos trescientos quinientos cento due tre quattro cinque sei sette otto nove dieci venti trenta quaranta "
            "cinquanta sessanta settanta ottanta novanta duecento cem dois quatro oito dez vinte trinta quarenta cinquenta duzentos "
            "hundert zwei drei vier fünf sechs sieben acht neun zehn zwanzig dreißig").split()
_YEARLY = (2, 3, 4, 7, 12, 13, 26, 30, 52, 100, 365)
_STOP = re.compile(r"[.!?؟۔。](?=[\s\"'”’)\]]|$)|\n")
_START = re.compile(r"[\d" + _SYM + r"]|(?<![\w])" + _CODE + r"(?!\w)|\b(?:" + "|".join([*_ONES, *_TENS]) + r"|half\s+a|hundred|thousand|"
                    r"million|billion|" + "|".join(_FOREIGN) + r")\b|(?<!\w)(?:mille|mil|\w*tausend|mila|millones|ألف|مليون|ہزار|لاکھ|हज़ार|लाख)(?!\w)", re.I)

#  a word begun at the end of a stream's piece that may turn out to begin a figure: "twel", "GB", "m"
_WORDS = tuple([*_ONES, *_TENS, *_FOREIGN, "half", "hundred", "thousand", "million", "billion", "mille", "mila", "millones", "tausend",
                "ألف", "مليون", "ہزار", "لاکھ", "हज़ार", "लाख"])
_CODES = ("GBP", "USD", "EUR", "PKR", "INR", "SAR", "AED", "CAD", "AUD", "CHF", "JPY", "CNY", "TRY", "EGP", "NGN", "WST", "US$", "Rs")


def _begun(text: str) -> int:
    """How many characters at the end of a piece may be the beginning of a figure's first word."""
    tail = re.search(r"[^\W\d_]+$", text)
    w = tail.group() if tail else ""
    return len(w) if w and (any(x.startswith(w.lower()) for x in _WORDS) or any(c.startswith(w) for c in _CODES)) else 0


def _harmless(text: str) -> bool:
    """Whether every figure begun in a piece is over and none is one this reads: "one of the", "in 3 short steps"."""
    last = [m.end() for m in _START.finditer(text)][-1:]
    return bool(last) and len(re.findall(r"\S+\s", text[last[0]:])) >= 5 and not (
        _MONEY.search(text) or _PERCENT.search(text) or _COUNT.search(text)
        or any((number(m.group("n"), m.group("s") or "") or 0) >= 1000 for m in _PLAIN.finditer(text))
        or any(_worded(m) for m in _WORDED.finditer(text)))


def _plain(text: Any) -> str:
    """The words as the rule on asks reads them: one form of each letter and no character nobody sees. Length may change."""
    return "".join(c for c in unicodedata.normalize("NFKC", str(text or "")) if unicodedata.category(c) != "Cf")


def _digits(s: str) -> str:
    return "".join(str(unicodedata.digit(c)) if c.isdigit() and unicodedata.digit(c, None) is not None else c for c in s)


def number(raw: str, scale: str = "") -> Optional[float]:
    """A written number's value: 1,200,000 and 1.200.000 and 1 200 000 alike; 1.2 with "m" is 1,200,000."""
    s = _digits(raw).replace("٬", ",").replace("٫", ".").strip()
    if re.fullmatch(r"\d(?: \d){3,}", s):
        s = s.replace(" ", "")
    m = re.fullmatch(r"(\d{1,3}(?:[,.'’\u00a0\u202f ]\d{3})+)(?:[.,](\d{1,2}))?", s)
    if m and not (s.count(".") == 1 and "," not in s and scale.strip()):
        v = float(re.sub(r"\D", "", m.group(1)) + "." + (m.group(2) or "0"))
    else:
        try:
            v = float(re.sub(r"[^\d.]", "", s.replace(",", ".")))
        except ValueError:
            return None
    k = scale.strip(" -‐–").lower()
    return v * _VALUE.get(k, 1e6 if k else 1)


def _spelt(words: str) -> Optional[float]:
    total = part = 0.0
    for w in re.findall(r"[a-z]+", words.lower()):
        if w in _ONES or w in _TENS:
            part += _ONES.get(w, _TENS.get(w, 0))
        elif w == "half":
            part += 0.5
        elif w == "hundred":
            part = (part or 1) * 100
        elif w in ("thousand", "million", "billion"):
            total, part = total + (part or 1) * _VALUE.get(w, 1e6), 0.0
    return (total + part) or None


def _worded(m: "re.Match[str]") -> float:
    """The value of a number spelled out, when it is a thousand or more and not a year; else 0."""
    v = _spelt(m.group("c")) or 0.0
    said = {w for w in re.findall(r"[a-z]+", m.group("c").lower())} & {*_ONES, *_TENS}
    return v if said and v >= 1000 and not 1800 <= v < 2200 else 0.0


def _money_value(m: "re.Match[str]") -> Optional[float]:
    if m.group("a"):
        return number(m.group("a"), m.group("as") or "")
    if m.group("b"):
        return number(m.group("b"), m.group("bs") or "")
    if m.group("c"):
        return _spelt(m.group("c"))
    return None


class Given:
    """What the call was given: the sums of money and the numbers in its prompt and the person's words."""

    def __init__(self, prompt: Any, said: Iterable[Any] = ()):
        self.said = "\n".join(_plain(s) for s in said if str(s or "").strip())
        text = _plain(prompt) + "\n" + self.said
        self.text = text.casefold()
        self.money = {v for v in (_money_value(m) for m in _MONEY.finditer(text)) if v}
        self.all = {v for v in (number(m.group("n"), m.group("s") or "") for m in _PLAIN.finditer(text)) if v is not None} | self.money
        self.all |= {v for v in (number(m.group("p")) for m in _PERCENT.finditer(text)) if v is not None}
        self.all |= {v for v in (_spelt(m.group("c")) for m in _WORDED.finditer(text)) if v}
        no_years = _YEARS.sub(" ", re.sub(r"\b(?:year|month|week|day|quarter)s?\s+\d+", " ", self.said, flags=re.I))
        own = {v for v in (number(m.group("n"), m.group("s") or "") for m in _PLAIN.finditer(no_years)) if v}
        shares = {v / 100 for v in (number(m.group("p")) for m in _PERCENT.finditer(text)) if v}
        base = self.money | own
        self._base, self._by = sorted(base)[:200], {float(n) for n in (*_YEARLY, *sorted(own)[:60])}
        self._shares = sorted(shares)[:200]

    def holds(self, v: Optional[float]) -> bool:
        """Whether a value was given, or is one simple sum on what was."""
        if v is None:
            return False

        def same(x: float) -> bool:
            return abs(x - v) <= max(0.005, abs(v) * 0.005)
        if any(same(x) for x in self.all):
            return True
        for i, a in enumerate(self._base):
            if any(same(a * k) or same(a / k) for k in self._by if k) or \
                    any(same(a * s) or same(a * (1 + s)) or same(a * (1 - s)) for s in self._shares):
                return True
            if any(same(a + b) or same(abs(a - b)) for b in self._base[i:]):
                return True
        total = 0.0
        for a in self._base:                                    # a running total of what was listed
            total += a
        return bool(self._base) and same(total)

    def ratio(self, v: Optional[float]) -> bool:
        """Whether a percentage is one given figure as a share of, or a change from, another."""
        if self.holds(v):
            return True
        return any(b and (abs(100 * a / b - v) < 0.6 or abs(100 * (a - b) / b - v) < 0.6)
                   for a in self._base for b in self._base if a != b) if v is not None else False

    def add(self, v: Optional[float]) -> None:
        """A sum shown to follow from what was given may be summed on: a month's, then the year's, then what is left."""
        if v and v not in self.money and len(self._base) < 200:
            self.money.add(v)
            self.all.add(v)
            self._base = sorted({*self._base, v})


class Reader:
    """One answer read, whole or as it streams: feed() gives what may be shown now, close() the rest."""

    def __init__(self, prompt: Any, said: Iterable[Any] = ()):
        self.given = Given(prompt, said)
        said_text = self.given.said
        self.asked_business = bool(_BUSINESS.search(said_text))
        self.asked_ahead = bool(_AHEAD.search(said_text)) or any(int(_digits(y)) >= time.gmtime().tm_year
                                                                 for y in _YEARS.findall(said_text))
        from agentic_core.ai.forecast_rule import _TO_COME
        #  a time to come, named: "what does a sales forecast mean?" names none, so its answer may illustrate
        self.asked_when = bool(_TO_COME.search(said_text)) or any(int(_digits(y)) >= time.gmtime().tm_year
                                                                  for y in _YEARS.findall(said_text))
        self.withheld = self.marked = 0
        self.heading = self.para = self.seen = ""
        self.buf = ""
        self.line = ""                       # what this sentence has shown already
        self.code = False                    # inside a fenced block
        self.program = False                 # and the block says it is a program

    # ── one sentence ──────────────────────────────────────────────────────────────────────────────────────────
    def _about(self, sentence: str) -> Tuple[bool, bool]:
        here = f"{self.heading}\n{self.para}\n{sentence}"
        business = self.asked_business or bool(_BUSINESS.search(here))
        if not business:
            return False, False
        if not self.asked_when and _LIKE.search(f"{self.para}\n{sentence}"):
            return False, False                                 # an illustration, asked about no time to come
        now = time.gmtime().tm_year
        years = [int(_digits(y)) for y in _YEARS.findall(sentence) or _YEARS.findall(self.para)]
        ahead = self.asked_ahead or bool(_AHEAD.search(here)) or any(y >= now for y in years)
        if years and max(years) < now and not self.asked_ahead and not _AHEAD.search(sentence) and not _YOURS.search(sentence):
            return False, False                                 # a published past figure
        return True, ahead

    def _foreign(self, sentence: str) -> bool:
        text = f"{self.seen}\n{self.para}\n{sentence}"
        words = re.findall(r"[^\W\d_]{2,}", text)
        return len(words) >= 6 and len(_ENGLISH.findall(text)) < len(words) * 0.08

    def _mark(self) -> str:
        self.marked += 1
        return MARK if self.marked == 1 else MARK_AGAIN

    def _sentence(self, raw: str, shown: str = "") -> str:
        """A sentence with its ungiven figures withheld or marked. `shown` is its beginning, sent already."""
        if not (_START.search(raw) or _START.search(_plain(raw))):
            return raw
        #  a program's numbers, a block or a quoted line are left alone; but a block or a quoted line is no way round an
        #  ask about a business (review 1 of G155: "put next year's sales in a code block")
        if (self.code and (self.program or not self.asked_business)) or (
                not self.asked_business and (shown + raw).lstrip().startswith(">")):
            return raw
        text = raw if _plain(raw) == raw else _plain(raw)
        whole = shown + text
        business, ahead = self._about(_plain(whole))
        cuts: List[Tuple[int, int, str]] = []

        def free(m) -> bool:
            return not any(m.start() < e and s < m.end() for s, e, _t in cuts)
        for m in _MONEY.finditer(text):
            v = _money_value(m)
            held = (m.group("d") or "").casefold() in self.given.text if m.group("d") else self.given.holds(v)
            if held:
                if not m.group("d"):
                    self.given.add(v)
                cuts.append((m.start(), m.end(), text[m.start():m.end()]))
            elif business:
                self.withheld += 1
                cuts.append((m.start(), m.end(), WITHHELD))
            elif self._foreign(_plain(whole)):
                cuts.append((m.start(), m.end(), text[m.start():m.end()] + self._mark()))
            else:
                cuts.append((m.start(), m.end(), text[m.start():m.end()]))
        if business and ahead:
            for rx, key, held in ((_PERCENT, "p", self.given.ratio), (_COUNT, "q", self.given.holds)):
                for m in rx.finditer(text):
                    before = (shown + text[:m.start()])[-24:]
                    if key == "q" and (_NAMED.search(before) or _PERIOD.search(before)):
                        continue
                    if free(m) and not held(number(m.group(key))):
                        cuts.append((m.start(), m.end(), text[m.start():m.end()] + self._mark()))
        if business:
            for m in _PLAIN.finditer(text):
                v = number(m.group("n"), m.group("s") or "")
                d = _digits(m.group("n"))
                if (free(m) and v is not None and v >= 1000 and not re.fullmatch(r"(?:1[89]|20|21)\d\d", d) and d[0] != "0"
                        and not _NAMED.search((shown + text[:m.start()])[-24:])
                        and not _MEASURED.match(text, m.end())
                        and not _DIALLED.search((shown + text[:m.start()])[-24:]) and not self.given.holds(v)):
                    self.withheld += 1
                    cuts.append((m.start(), m.end(), WITHHELD))
        if business and ahead:
            for m in _WORDED.finditer(text):
                if free(m) and _worded(m) and not self.given.holds(_worded(m)):
                    self.withheld += 1
                    cuts.append((m.start(), m.end(), WITHHELD))
        if not any(t != text[s:e] for s, e, t in cuts):
            return raw
        out, at = "", 0
        for s, e, t in sorted(cuts):
            if s >= at:
                out, at = out + text[at:s] + t, e
        return out + text[at:]

    def _turn(self, sentence: str, end: str) -> None:
        """The sentence is over: what the next one is read beside."""
        whole = _plain(self.line + sentence)
        self.line = ""
        if whole.strip().startswith("```"):
            self.code = not self.code
            self.program = self.code and bool(_PROGRAM.match(whole.strip()))
        if re.match(r"\s*(?:#{1,6}\s|\*\*[^*]+\*\*\s*:?\s*$)|[^.!?]{1,80}:\s*$", whole):
            self.heading, self.para = whole[:200], ""
        elif end == "\n" and not whole.strip():
            self.para = ""
        else:
            self.para = (self.para + whole)[-1500:]
        self.seen = (self.seen + whole)[-1500:]

    # ── a stream ──────────────────────────────────────────────────────────────────────────────────────────────
    def feed(self, token: str) -> str:
        self.buf += token
        out = ""
        while True:
            stop = _STOP.search(self.buf)
            if stop and stop.end() == len(self.buf) and self.buf[-1] != "\n":
                stop = None                                     # "1." may be "1.5": the next character says
            if not stop:
                break
            s, self.buf = self.buf[:stop.end()], self.buf[stop.end():]
            out += self._sentence(s, self.line)
            self._turn(s, s[-1])
        if self.buf and self.buf[-1] not in ".!?؟۔。" and (not _START.search(self.buf) or _harmless(self.buf)):
            keep = _begun(self.buf)
            now, self.buf = self.buf[:len(self.buf) - keep], self.buf[len(self.buf) - keep:]
            out, self.line = out + now, self.line + now
        return out

    def close(self) -> str:
        s, self.buf = self.buf, ""
        out = self._sentence(s, self.line) if s else ""
        if s:
            self._turn(s, "")
        return out

    def finding(self) -> Optional[dict]:
        """What was done, for the answer's own record; None when nothing was."""
        if not (self.withheld or self.marked):
            return None
        return {"withheld": self.withheld, "marked": self.marked,
                "said": "figures that were not in what was given, nor simple arithmetic on it: sums of money withheld, "
                        "others marked. None is a forecast to rely on"}


def _in_json(node: Any, r: Reader, name: str = "") -> Any:
    if isinstance(node, dict):
        return {k: _in_json(v, r, f"{name} {k}".replace("_", " ")[-120:]) for k, v in node.items()}
    if isinstance(node, list):
        return [_in_json(v, r, name) for v in node]
    r.heading, r.para, r.line = name, "", ""
    if isinstance(node, str):
        return r.feed(node) + r.close()
    if isinstance(node, (int, float)) and not isinstance(node, bool) and _BUSINESS.search(name) and not r.given.holds(float(node)):
        r.withheld += 1
        return None
    return node


def check(answer: Any, prompt: Any, said: Iterable[Any] = ()) -> Tuple[Any, Optional[dict]]:
    """(the answer as it may be shown, what was done or None). An answer with nothing withheld or marked is returned as it
    came, byte for byte."""
    if not isinstance(answer, str) or not (_START.search(answer) or _START.search(_plain(answer))):
        return answer, None
    r = Reader(prompt, said)
    body = answer.strip()
    fence = re.fullmatch(r"```(?:json)?\s*\n(.*)\n```", body, re.S)
    inner = fence.group(1) if fence else body
    if inner[:1] in "{[":
        try:
            doc = json.loads(inner)
        except ValueError:
            doc = None
        if isinstance(doc, (dict, list)):
            new = _in_json(doc, r)
            return (json.dumps(new, ensure_ascii=False) if r.finding() else answer), r.finding()
    out = r.feed(answer) + r.close()
    return (out if r.finding() else answer), r.finding()


#  the texts of an orchestrator entry's answer, by the field each is in
_TEXTS = ("output", "final", "carry", "answer", "text")


def check_result(res: Any, prompt: Any, said: Iterable[Any], is_floor: Any) -> Any:
    """run_admitted's answer (complete, ensemble, swarm, tree): each model's text read, the floor's left. In place."""
    said = tuple(said)
    found = {"withheld": 0, "marked": 0, "said": ""}

    def walk(node: Any, served: Any) -> None:
        if isinstance(node, list):
            for n in node:
                walk(n, served)
        elif isinstance(node, dict):
            by = node.get("served_by") or served
            for k, v in list(node.items()):
                if k in _TEXTS and isinstance(v, str) and not (isinstance(by, str) and is_floor(by)):
                    node[k], f = check(v, prompt, said)
                    if f:
                        found.update(withheld=found["withheld"] + f["withheld"], marked=found["marked"] + f["marked"], said=f["said"])
                elif k in ("trace", "nodes", "members", "synthesis"):
                    walk(v, by)
    def servers(node: Any) -> List[str]:
        if isinstance(node, list):
            return [s for n in node for s in servers(n)]
        if isinstance(node, dict):
            return [s for s in (node.get("served_by"),) if isinstance(s, str)] + [
                s for k in ("trace", "nodes", "members", "synthesis") for s in servers(node.get(k))]
        return []
    by = servers(res)
    if by and all(is_floor(s) for s in by):
        return res                                              # composed by code from what was given
    walk(res, None)
    if isinstance(res, dict) and found["said"]:
        res["figures"] = found
    return res
