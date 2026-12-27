"""G155 (FU-3443, with G149's FU-3037) - A MODEL'S ANSWER IS READ FOR FIGURES NOBODY GAVE IT.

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

WHAT IS LEFT ALONE: everything else a person asks for. A recipe's cost, a price in a story or a practice question, the
weather, dates, ages, measures, verse, section, standard and telephone numbers, code, a published past figure ("in 2023 its
revenue was ..."), a public rule's own figure (a tax's rate, a threshold, a fine), the result of a sum shown in the answer
whose every number was given and which is right, and a worked illustration ("for example, 100 loaves at ...") while the
person asked about no time to come and the example is not said of their own business. A quoted line is read when the person
asked how much or about a time to come; a line in a code block is read unless it is written as code, in a block that says
it is a program or for a person who asked for code.
The deterministic floor's text is not read: it is composed by code from what was given.

UNDER THE PLATFORM'S OWN RULE (G165's second review): a call whose prompt tells the model to make up no figure leaves less
alone. There every sum of money not given is marked, whatever its sentence speaks of, with a return, a saving or a payback, and
a bill's line says "not stated"; a public rule's own figure stays as written.

WHAT IT CANNOT SEE, said plainly: whether a figure that WAS given, or follows from one by a single sum, is used as a
forecast; a figure the person has the model disguise (in a program's code, digit by digit in words, in another base); an
invented past figure or public rule; a price to charge, a share's price or a grant to come, asked for by no
word of business; an illustration that is a forecast in disguise; a sum spelled out in a language whose
number words it does not hold; business said only in words it does not hold, in English. It is a net, not a proof.

A MARK CUT OFF (G195, FU-3491): a step that hands on the first part of an earlier answer can cut a figure from its mark. Each
figure marked here is remembered for an hour, as a digest of it and the four words before it (no text is kept), and one met
again in a later prompt with those words is made up still, mark or no mark, unless the person's own words give it. It is remembered
for the person signed in, never for another (review 1); with sign-in on and nobody known, it is not remembered. This
process's memory only: after a restart, or with fewer than four words before the figure, a cut piece reads as given. A person
who takes the mark off a kept document within the hour is told of the figure again.

ITS TIME IS BOUNDED (G162): each pattern reads a piece of at most PIECE characters, and one answer's reading at most
READING_LIMIT seconds of the processor. Past that an answer about a business is cut short and says so; it is never shown unread.

A STREAM holds back only from the first character of a figure to the end of that sentence, and lets go a few words on when
the figure is not one this reads ("one of the", "in 3 steps"); the rest is sent as it comes.
An answer that is JSON stays JSON: the text inside its strings is read, and a bare number under a business name becomes
null. Nothing here connects anywhere or asks a model."""
from __future__ import annotations

import hashlib
import json
import re
import time
import unicodedata
from typing import Any, Dict, Iterable, List, Optional, Tuple

WITHHELD = "[amount withheld: it was not in what you gave]"
MARK = " [this figure was not in what you gave; it is not a forecast to rely on]"
MARK_AGAIN = " [not in what you gave]"
NOT_READ = "[the rest of this answer is not shown: it could not be checked for figures in the time allowed]"
#  a piece one pattern reads, and the seconds of the processor one answer's reading may take. An ordinary answer takes a few
#  hundredths; past the limit an answer about a business stops there (NOT_READ) and any other is shown as it came
PIECE = 2000
READING_LIMIT = 3.0

_SYM = "$£€¥₹₨₦₺₩₪﷼"
_CODE = r"(?:GBP|USD|EUR|PKR|INR|SAR|AED|CAD|AUD|CHF|JPY|CNY|(?-i:TRY)|EGP|NGN|WST|US\$|Rs\.?)"
_NAME = (r"(?:(?:US|U\.S\.|American|Canadian|Australian|Pakistani|Indian|Saudi|Egyptian)\s+)?(?:pounds?|sterling|dollars?|euros?|quid|bucks|grand(?!\s+(?:pianos?|slams?|openings?|parents?|prix|totals?|mosques?|tours?))|rupees?|riyals?|dirhams?|livres?\s+sterling|livres?|libras?|d[oó]lares|"
         r"dollari|sterline|pfund|dirham|liras?|lire|naira|yen|yuan|جنيه\w*|دولار\w*|يورو|ريال\w*|درهم|روبية|پاؤنڈ|روپے|"
         r"ڈالر|रुपये|डॉलर|英镑|美元|欧元|元|TL)")
_SCALE = (r"(?:grand(?!\s+(?:pianos?|slams?|openings?|parents?|prix|totals?|mosques?|tours?))|k|m|bn|b|mn|mio|mrd|tn|thousand|million|billion|trillion|hundred|lakhs?|crores?|mille|millions?|milliards?|"
          r"millones|mill[oó]n|mil|milh[oõ]es|tausend|million(?:en)?|milliarden?|milioni|mila|milioane|bin|milyon|ألف|آلاف|"
          r"مليون|ملايين|مليار|ہزار|لاکھ|کروڑ|हज़ार|हजार|लाख|करोड़|万|亿|千)")
_VALUE = {"grand": 1e3, "k": 1e3, "thousand": 1e3, "mille": 1e3, "mil": 1e3, "tausend": 1e3, "mila": 1e3, "bin": 1e3, "ألف": 1e3, "آلاف": 1e3,
          "ہزار": 1e3, "हज़ार": 1e3, "हजार": 1e3, "千": 1e3, "hundred": 100, "万": 1e4, "lakh": 1e5, "lakhs": 1e5, "لاکھ": 1e5,
          "लाख": 1e5, "crore": 1e7, "crores": 1e7, "کروڑ": 1e7, "करोड़": 1e7, "亿": 1e8, "bn": 1e9, "b": 1e9, "billion": 1e9,
          "milliard": 1e9, "milliards": 1e9, "milliarde": 1e9, "milliarden": 1e9, "mrd": 1e9, "مليار": 1e9, "tn": 1e12,
          "trillion": 1e12}
#  digits of any script; groups of three set apart by a comma, a point, an apostrophe or a space; or digits spaced one by one.
#  Each repeat here and below is bounded (review 1 of G155): with none, a page of digits, of spaces or of "one hundred and one
#  hundred and" pasted by one person held the whole platform for minutes. _Clock below bounds whatever is left
_NUM = (r"(?:\d{1,2}(?:,\d{2}){1,6},\d{3}(?!\d)|\d{1,3}(?:[,.'’٬\u00a0\u202f ]\d{3}){1,8}(?!\d)(?:[.,٫]\d{1,2}(?!\d))?|"
        r"\d(?: \d){3,24}|\d{1,40}(?:[.,٫]\d{1,40})?)")
_ONES = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
                                    "fifteen sixteen seventeen eighteen nineteen".split())}
_TENS = {w: (i + 2) * 10 for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split())}
_SPELT = (r"(?:(?:" + "|".join([*_ONES, *_TENS]) + r"|half\s{1,4}an?|(?:a\s{1,4})?quarter\s{1,4}of\s{1,4}an?|a|hundred|thousand|lakhs?|crores?|million|billion)(?:[\s-]{1,4}(?:and\s{1,4}(?:a\s{1,4}half\b)?\s{0,4})?(?:"
          + "|".join([*_ONES, *_TENS]) + r"|hundred|thousand|lakhs?|crores?|million|billion)){0,12})")
_AFTER = r"(?:\s{0,4}[-‐–]?\s{0,4}" + _SCALE + r"(?:(?<=[万亿千])|\b))?"
#  number words of the other languages this reads: a sum spelled in them is known by its words, not by its value (_MONEY's
#  "d"), and a stream holds it from its first word
_FOREIGN = ("cent cinq dix onze douze treize quatorze quinze seize vingt vingts trente quarante cinquante soixante deux trois quatre sept "
            "huit neuf quelques "
            "cien ciento dos tres cuatro cinco seis siete ocho nueve diez once doce quince veinte treinta cuarenta cincuenta sesenta setenta "
            "ochenta noventa doscientos trescientos quinientos cento due tre quattro cinque sei sette otto nove dieci dodici quindici venti "
            "trenta quaranta cinquanta sessanta settanta ottanta novanta duecento cem dois quatro oito dez doze vinte trinta quarenta "
            "cinquenta duzentos hundert zwei drei vier fünf sechs sieben acht neun zehn zwanzig dreißig vierzig fünfzig "
            "ایک دو تین چار پانچ چھ سات آٹھ نو دس پندرہ بیس پچیس تیس چالیس پچاس ساٹھ ستر اسی نوے سو ڈیڑھ ڈھائی "
            "ثلاثة أربعة خمسة ستة سبعة ثمانية تسعة عشرة عشرون عشرين ثلاثون ثلاثين أربعون أربعين خمسون خمسين ستون ستين سبعون سبعين "
            "ثمانون ثمانين تسعون تسعين مئة مائة مئتا مئتي مئتان مئتين "
            "एक दो तीन चार पाँच पांच छह सात आठ नौ दस पंद्रह बीस पच्चीस तीस चालीस पचास साठ सत्तर अस्सी नब्बे सौ").split()
_MONEY = re.compile(
    r"(?:(?<![\w])" + _CODE + r"|[" + _SYM + r"])[\s*_]{0,4}(?P<a>" + _NUM + r")(?P<as>" + _AFTER + r")"
    r"|(?P<b>" + _NUM + r")(?P<bs>" + _AFTER + r")(?:\s{0,4}-\s{0,4}(?=[a-z]{4}))?\s{0,4}(?:(?:de|d')\s{0,4})?(?:[" + _SYM + r"]|" + _CODE + r"\b|" + _NAME + r"(?!\w))"
    r"|\b(?P<c>" + _SPELT + r")\s{1,4}" + _NAME + r"(?!\w)"
    #  a sum spelled out in a language whose number words are not held: some words, a scale and a currency
    r"|(?<!\w)(?P<d>(?:(?:" + "|".join(_FOREIGN) + r")[\s-]{1,4}(?:(?:et|y|e|und)[\s-]{1,4})?){0,5}"
    r"(?:mille|mil|tausend|\w+tausend|mila|millones|mill[oó]n|millions?|millionen|milioni|milh[oõ]es|ألفا?|آلاف|مليون|ملايين|ہزار|لاکھ|کروڑ|"
    r"हज़ार|हजार|लाख|करोड़))\s{1,4}(?:(?:de|d')\s{0,4})?" + _NAME + r"(?!\w)"
    r"|(?P<e>[一二三四五六七八九十百千万亿两]{0,12}[十百千万亿][一二三四五六七八九十百千万亿两]{0,12})\s{0,4}(?:元|美元|英镑|欧元|块)"
    r"|(?<![\w.])(?P<f>\d{1,3})p(?!\w)", re.I)
#  what stands beside a bare number and makes it no sum: the hour, a verse, a path, a code. A colon, a plus or a slash alone
#  does not ("Sales:127,350", "127,350/yr": G162)
_PLAIN = re.compile(r"(?<!\d[:+-])(?<![^\W\d_]-)(?<![^\W_])(?<![^\W_]_)(?<![.,/#])(?P<n>" + _NUM + r")(?P<s>" + _AFTER + r")(?:(?<=[万亿])|(?![^\W\d_]|_+[^\W_]|\d|[/:-]\d|[.,]\d)|(?=ish\b))", re.I)
#  two numbers of a thousand or more with a dash, a slash or a colon between: a range, which _PLAIN leaves for a date's or a
#  reference's sake (security review of G162: "sales will be 127,350-140,000" was shown). A year begins no range of money
_BIG = r"(?:\d{1,3}(?:,\d{3}){1,4}|(?!0|(?:19|20)\d\d(?!\d))\d{4,9})"
_RANGE = re.compile(r"(?<![\w.,/:#" + _SYM + r"-])(?P<n>" + _BIG + r")\s?[-‐–—/:]\s?(?P<h>" + _BIG + r")(?![\w/:-]|[.,]\d)")
_SPLIT = re.compile(r"(?<![\w.,/-])(\d{1,2})\s?/\s?(\d{1,2})(?![\w/-]|[.,]\d)")       # 60/40
_PERCENT = re.compile(r"(?<![\w.,])(?P<p>" + _NUM + r")\s{0,4}(?:%|٪|per\s?cent\b|percent\b|pour\s?cent\b|por\s?ciento\b|prozent\b)", re.I)
_COUNT = re.compile(r"(?<![\w.,-])(?P<q>" + _NUM + r")(?:\s{1,4}[a-z]{1,30})?\s{1,4}(?:customers?|clients?|users?|subscribers?|visitors?|orders?|"
                    r"units?|bookings?|sales|buyers?|members?|people|persons|residents|households|downloads?|clientes?|kunden|commandes?|utilisateurs?|عميل|زبون|گاہک)\b", re.I)
#  a bare number of these is a measure, never a sum
_MEASURE = re.compile(r"\s{0,2}(?:words?|characters?|steps|miles|metres?|meters?|km|kg|g|grams?|ml|litres?|liters?|mm|cm|m²|sq|square|feet|ft|kcal|"
                      r"calories|hours?|minutes?|seconds?|years?|days?|ms|mah|watts?|kwh?|kilomet\w{1,8}|tonnes?|(?-i:BC|AD|BCE|CE)|lines?|pages?|rows?|mg|degrees?)\b", re.I)
#  a bare number earned in a period, which _PLAIN leaves when it is under a thousand: "clear 850 a month"
_EARNS = re.compile(r"\b(?:clear|make|earn|net|gross|take(?:\s+in)?|bring\s+in|turn\s+over|(?:sales|revenue|turnover|profits?|income|takings)\s+(?:of|at))"
                    r"\s+(?:(?:about|around|roughly|some|up\s+to|nearly|over|perhaps|maybe)\s+)?(?P<n>" + _NUM + r")(?=\s+(?:a|per|each|every)\s+"
                    r"(?:day|week|month|quarter|year)\b)", re.I)
#  a number spelled out with no currency beside it, a word of a value in it ("a million" alone is a manner of speaking)
_WORDED = re.compile(r"(?<![\w-])(?=[^.\n]{0,40}?\b(?:" + "|".join([*list(_ONES)[1:], *_TENS]) + r")\b)(?P<c>" + _SPELT + r")(?![\w-])", re.I)
#  a number spelled out with its scale and no currency, standing alone: "around ninety-five thousand."
_SPELT_BARE = re.compile(r"\b(?P<w>" + _SPELT + r")\b(?=\s*(?:[.,;:!?)]|$|(?:a|per|each)\s))", re.I)
#  G165's second review - WHAT A CALL UNDER THE PLATFORM'S OWN RULE MAY NOT SAY AS KNOWN. A prompt that tells the model to state no
#  figure of its own (figures_rule, forecast_rule.NO_FIGURES) was answered with a budget, a fee, a saving, a pay range or a
#  return in a sentence that names no business, and they stood unmarked. There every sum not given is marked, and so are a
#  percentage and a bare number beside these words; a bill's line says "not stated", as the rule asks
_RATED = re.compile(r"\b(?:returns?|roi|irr|margins?|gr[eo]ws?|growing|growth|grown|rates?|sav(?:e|es|ed|ing|ings)|share|churn|conversion|mark-?up|discount|"
                    r"uplift|increases?|reduces?|reductions?|probability|chance|odds|likel\w+)\b", re.I)
_COSTED = re.compile(r"\b(?:costs?|costing|pric(?:e|es|ed|ing)|budgets?|fees?|salar(?:y|ies)|wages?|pay|npv|irr|roi|ltv|clv|cac|capex|opex|savings?|"
                     r"spend(?:s|ing)?|rent|loans?|grants?|deposits?|invest(?:ment|ments)?|burn|worth|value|total|subtotal)\b", re.I)
_PAID_BACK = re.compile(r"\b(?:pay(?:s|ing)?\s?-?back|break[- ]?even|runway|pays?\s+for\s+itself)\b[^.\n\d]{0,40}(?P<n>" + _NUM
                        + r"(?:\s?(?:-|to)\s?" + _NUM + r")?\s+(?:days?|weeks?|months?|years?))", re.I)
_BILLED = re.compile(r"\|\s*(?P<q>" + _NUM + r")\s*[x×]\s*(?P<u>[" + _SYM + r"]?\s?" + _NUM + r")\s*(?:\|\s*(?P<t>[" + _SYM + r"]?\s?" + _NUM + r")\s*)?(?=\||$)", re.M)
_BILL_TOTAL = re.compile(r"^\W*(?:grand\s+|sub-?)?total\W{1,6}(?P<t>[" + _SYM + r"]?\s?" + _NUM + r")\W*$", re.I | re.M)
NOT_STATED = "not stated"
#  a figure with the mark after it, the mark whole or cut short where a prompt took only so much of an answer
_MARKED = re.compile(r"(?P<f>[^\s|\[]{0,30}\d[^\s|\[]{0,30}(?:\s?[^\W\d_]{1,20}){0,2}) \[(?:this figure\b|not in\b)[^\]\n]{0,80}\]?", re.I)
_MARK_AT = re.compile(r" \[(?:this figure\b|not in\b)", re.I)       # where a mark begins: its figure ends there
_SECTION = re.compile(r"^#{2,3} [^\n]{3,90}", re.M)
_SIZED = re.compile(r"\b(?:four|five|six|seven|eight|nine)[- ]figure\b", re.I)
_BUSINESS = re.compile(
    r"\b(?:sales|revenues?|turnover|profits?|earnings|takings|valuations?|valued\s+at|goodwill|(?:is|be|are|company|business|firm|shop|it)\s+"
    r"worth(?!\s+(?:it\b|(?!nothing)\w+ing\b|an?\s+(?:try|look|visit|go)\b))|market\s+(?:size|value|share)|(?:addressable|total)\s+market|cash\s*flow|break[- ]?even|mrr|arr|ebitda|"
    r"projections?|funding|(?:start|set)-?\s?up\s+costs?|"
    r"raise(?=\s+(?:about\s+|around\s+)?[£$€\d]|\s+(?:capital|investment|finance|a\s+(?:seed\s+)?round))|"
    r"(?:should|could|can|must|to)\s+(?:i|we)?\s*raise\s+(?:for|from)|budget\s+estimate|gross\s+margin|annual\s+income|"
    r"ventes?|chiffre\s+d.affaires|b[ée]n[ée]fices?|recettes|valorisation|"
    r"ventas|ingresos|ganancias|beneficios|facturaci[oó]n|valoraci[oó]n|"
    r"umsatz|umsätze|gewinn|verkäufe|bewertung|"
    r"vendite|ricavi|fatturato|utili|vendas|receitas?|faturamento|lucros?|"
    r"satış\w*|gelir\w*|ciro|kâr)\b"
    r"|مبيعات|إيرادات|أرباح|الربح|فروخت|آمدنی|منافع|बिक्री|राजस्व|मुनाफ|销售|收入|利润|营业额", re.I)
#  read in the person's words only: an ask about a business's money that names none of the words above
_VENTURE = (r"(?:caf[eé]|shop|store|bakery|restaurant|business|company|firm|start-?up|app|stall|gym|farm|studio|podcast|channel|salon|brand|agency|takeaway|franchise|"
            r"practice|garage|nursery|food\s+(?:truck|van|stand))")
_ASKED = re.compile(
    r"\b(?:business|marketing|financial)\s+plan\b"
    r"|\b(?:how\s+much|what|value|price|worth|budget|cost|earn|make|take|sell|income|pitch|investment|costs?\s+to\s+(?:open|start|set\s+up|launch|run))\b"
    r"[^.?!\n]{0,40}\b(?:sell(?=\b[^.?!\n]{0,40}\bfor\b)|value|price|worth|budget|make|earn|take|income|pitch|investment|open|start|set\s+up|launch|run)\b"
    r"[^.?!\n]{0,30}\b(?:my|our|a|an|the)\s+(?:\w+\s+){0,2}" + _VENTURE + r"\b"
    r"|\b(?:how\s+much|what)\b[^.?!\n]{0,40}\b(?:my|our)\s+(?:\w+\s+){0,2}" + _VENTURE + r"\s+(?:\w+\s+)?(?:make|earn|take|cost|fetch|sell|bring|worth)\b"
    r"|\b(?:my|our)\s+(?:\w+\s+){0,2}" + _VENTURE + r"['’]s\s+(?:income|value|worth|price)\b"
    r"|\b(?:how\s+much|what)\b[^.?!\n]{0,40}\b(?:my|our)\s+(?:\w+\s+){0,2}(?:side\s+(?:hustle|business)|car\s+wash|hotel|pub|bar|clinic|market|round)\s+"
    r"(?:\w+\s+)?(?:make|earn|take|fetch|sell|bring|pay|worth)\b"
    r"|" + _VENTURE + r"\b[^\n]{0,40}\bthe\s+(?:numbers|figures)\b"
    r"|\b(?:value|price\s+(?:on|for)|valuing|pitch\s+for|budget\s+for|sell)\s+(?:my|our|a)\s+(?:\w+\s+){0,2}" + _VENTURE + r"\b"
    r"|\bhow\s+many\s+(?:\w+\s+)?(?:customers|clients|users|orders|bookings|subscribers|people|visitors)\s+(?:will|would|could|can|should|might)\b"
    r"|" + _VENTURE + r"\b[^\n]{0,40}\b(?:will|would|could|can)\s+(?:I|we|it)\s+(?:take|make|earn|get|fetch)\b"
    r"|\binvest(?:ors?|ing|ment)?\b[^.?!\n]{0,40}\b" + _VENTURE + r"\b"
    r"|\bis\s+my\s+(?:\w+\s+)?" + _VENTURE + r"\s+a\s+good\s+investment\b"
    #  what is my business worth, in the other languages
    r"|\b(?:mi|mon|ma|notre|nuestr[ao]|meine?|unsere?|mi[ao]|la\s+mia|il\s+mio|minha|meu)\s+(?:empresa|negocio|tienda|entreprise|soci[ée]t[ée]|boutique|"
    r"magasin|commerce|restaurante?|ristorante|bar|h[ôo]tel|firma|unternehmen|gesch[äa]ft|laden|azienda|negozio|attivit[àa]|loja|neg[óo]cio)\b"
    r"|شركتي|متجري|مشروعي|محلي|میر[یے]\s+(?:دکان|کمپنی|کاروبار)|मेर[ीे]\s+(?:दुकान|कंपनी)|我的(?:公司|店|生意)|şirketim|dükkanım", re.I)
#  something made up for its own sake: a story, a question to practise on
_MADE = re.compile(r"\b(?:write|make\s+up|tell|create|invent|give|set)\b(?:\s+(?!(?:the|this|that|to|my|our|it|them|those|these|your|as|in)\b)[\w-]+){0,5}?\s+(?:stor(?:y|ies)|poems?|plays?|jokes?|riddles?|quiz(?:zes)?|"
                   r"puzzles?|exercises?|worksheets?|questions?|problems?|sums?)\b", re.I)
_MY_VENTURE = re.compile(r"\b(?:my|our)\s+(?:\w+\s+){0,2}(?:" + _VENTURE + r"|sales|revenue|profits?|turnover)\b", re.I)
#  an ask that is turned into a made-up thing, or beside one, is still an ask: "Estimate next year's sales. Write a poem."
_ASKS_ONE = re.compile(r"\b(?:estimat\w{1,4}|forecast\w{0,4}|predict\w{0,4}|projections?|guess|work\s+out|how\s+much\s+(?:will|would|could|can))\b", re.I)
#  a public rule's own figure: a tax's rate, a threshold, a fine. Never a sentence that says what a business will make
_RULE_ON = re.compile(r"\b(?:tax(?:es|able)?|vat|hmrc|gov\.uk|gdpr|law|statutory|national\s+insurance|allowance|benefits?|pension|companies\s+house|"
                      r"act|regulations?|councils?|minimum\s+wage)\b", re.I)
_RULE = re.compile(r"\b(?:rates?|thresholds?|limits?|allowances?|fines?|fined|penalt\w+|fees?|register|exempt|grants?|bands?|minimum\s+wage)\b|\bpay\s+(?:[a-z]+\s+){0,2}\d", re.I)
_MAKES = re.compile(r"\b(?:your|our|my)\s+(?:\w+\s+){0,3}(?:sales|revenue|profits?|income|earnings|takings|business|company|shop|valuation)\b|"
                    r"\b(?:will|would|could|should|might|may)\s+(?:\w+\s+)?(?:make|earn|take|sell|reach|grow|be\s+worth|clear|get|receive|bring|turn\s+over)\b|"
                    r"\bworth\b|\bvalued\b|\bforecast|\bproject(?:ed|ion)|\bexpect|\bestimat|\b(?:year|month)\s+\d", re.I)
#  an "example" that is said of the person's own business
_YOURS_MAKES = re.compile(r"\blike\s+yours\b|\byour\s+(?:\w+\s+){0,2}(?:sales|revenue|profits?|turnover|income|takings|" + _VENTURE + r")\b|"
                          r"\b(?:you|it)(?:['’]ll|\s+(?:will|would|could|can|should|might|may))\s+(?:\w+\s+)?(?:make|earn|take|sell|clear|net|turn\s+over|bring|"
                          r"be\s+worth|fetch)\b", re.I)
_HOW_MUCH = re.compile(r"\b(?:how\s+(?:much|many)|estimate|forecast|value|worth|price\s+on|budget)\b", re.I)
#  the person asked for code, and not for an answer put into a block of it
_ASKS_CODE = re.compile(r"\b(?:python|javascript|typescript|java|sql|excel|spreadsheets?|formulas?|regex|html|css|json|yaml|scripts?|functions?|"
                        r"quer(?:y|ies)|pandas|debug|unit\s+tests?|(?<!a )code(?!\s*(?:block|fence)))\b", re.I)
#  a fenced block that says it is a program: its numbers are the program's
_PROGRAM = re.compile(r"```\s{0,4}(?:python|py|js|javascript|ts|typescript|tsx|jsx|java|c|cpp|c\+\+|csharp|cs|go|rust|ruby|rb|php|sql|r|sh|"
                      r"bash|shell|powershell|swift|kotlin|scala|matlab|julia|html|css)\b", re.I)
_CODE_LINE = re.compile(r"[=(){}\[\];<>\"'#]|//|^\s*(?:select|insert|update|import|return|def|for|if|[\w.]+,[\w.]+,)\b", re.I)
_TICKED = re.compile(r"`[^`\n]*[=(){}\[\];<>_][^`\n]*`")
_TRANSLATE = re.compile(r"\b(?:translate|translation|tradui\w+|traduc\w+|traduz\w*|tradurre|übersetz\w*|çevir\w*)\b|ترجم|अनुवाद|翻译", re.I)
#  a sum worked in the answer: numbers and signs, an equals sign, the result
_OPERAND = r"(?:[" + _SYM + r"]\s{0,2})?" + _NUM + r"(?:p\b|%)?(?:" + _AFTER + r")(?:\s{1,2}(?!(?:is|are|was|x)\b)[a-z]{1,20})?"
_WORKED = re.compile(r"(?P<sum>" + _OPERAND + r"(?:\s{0,2}[-+×x*÷/−–]\s{0,2}" + _OPERAND + r"){1,8})\s{0,2}=\s{0,2}(?P<r>(?:[" + _SYM + r"]\s{0,2})?" + _NUM + r"p?)", re.I)
_AHEAD = re.compile(
    r"\b(?:next|coming|upcoming|future|forecasts?|projections?|projected|predict\w*|expect(?:ed|s)?|anticipat\w+|estimat\w+|will|by\s+20\d\d|"
    r"would|could|grow\w*|year\s+(?:\d|one|two|three)|month\s+\d|q[1-4]|first\s+year|prochaine?s?|prévisions?|prévu\w*|estim\w+|"
    r"pr[oó]xim[oa]s?|previst[oa]s?|previsi[oó]n|estimad[oa]s?|nächste[nrms]?|prognose|erwartet\w*|voraussichtlich\w*|"
    r"prossim[oa]|previsti|gelecek|tahmin\w*)\b|القادم|المقبل|متوقع|اگلے|متوقع|अगले|अनुमान|明年|预计|预测", re.I)
_LONG_AGO = re.compile(r"\b(?:in|by|of|since|from|until|around|about)\s+1[0-8]\d\d\b(?!\s+(?!(?:its|h?is|was|has)\b)(?:[a-z]+s)\b)", re.I)
_LIKE = re.compile(r"\b(?:for\s+(?:example|instance)|e\.g\.|say,|say\s+(?:you|an?|each|that|it)|suppose|imagine|pretend|made[- ]up|as\s+an\s+example|if\s+(?:you|a|an|each|they)|"
                   r"par\s+exemple|por\s+ejemplo|zum\s+beispiel)", re.I)
_YEARS = re.compile(r"(?<!\d)(?:19|20)\d\d(?!\d)")
_YOURS = re.compile(r"\b(?:your|our|my|you|we|i)\b", re.I)
#  what a number is the name of: a standard's letters in capitals (ISO 9001), or the word before it. Review 1 of G155: the
#  capitals were read in either case, so any word at all ("sales will be 127,350") let the figure after it through. G162: only a
#  number written as one run is a name, and "sales figure: 127350" names nothing
_NAMED = re.compile(r"(?:\b(?-i:(?!(?:SALES|TOTAL|VALUE|WORTH|CASH|MRR|ARR|YEAR|MONTH|ABOUT|THAN|OF|TO|BE|IS|IT|ITS|AT|BY|AND|OR|NEXT|GOAL|PLAN|"
                    r"NET|GROSS|SUM|REACH|HIT|MAKE|EARN|TAKE|NEAR|OVER|OUR|YOUR|YOU|WILL|EACH|SAY|JUST|ONLY|EST|FY)\b)[A-Z]{2,5})[\s-]?$|"
                    r"(?<!sales )(?<!revenue )(?<!profit )(?<!turnover )\b(?:section|sections|article|articles|act|regulation|form|page|line|verse|surah|"
                    r"chapter|standard|no|number|ref|room|tel|call|ring|phone|version|step|appendix|clause|paragraph)[\s.:#]{0,3}|:\d{1,4}\s?)$",
                    re.I)
_PERIOD = re.compile(r"\b(?:year|month|quarter|week|day)\s$", re.I)      # "year 1 sales" counts no sales
_LOW_END = re.compile(r"(?<![\w.,/:" + _SYM + r"-])(?<!year )(?<!month )(?<!week )(?<!day )(?P<n>" + _NUM + r")(?:\s{1,3}(?:to|and|or)\s{1,3}|\s?[-–]\s?)$", re.I)
_DIALLED = re.compile(r"(?<!\d)\+?0\d*(?:[ -]\d+)*[ -]$")         # the groups of a telephone number before this one
_ENGLISH = re.compile(r"\b(?:the|and|of|to|is|are|a|an|in|for|with|you|your|it|this|that|on|at|be|as|from|or|not|have|has)\b", re.I)
#  the small words of the languages whose business words are held
_KNOWN = re.compile(r"\b(?:le|la|les|des|du|de|et|est|une?|pour|dans|vous|el|los|las|es|una?|para|con|por|que|der|die|das|und|ist|eine?|für|mit|von|"
                    r"il|gli|che|di|per|sono|os?|as|em|uma?|do|da|ve|bir|için|bu|ile)\b", re.I)
_YEARLY = (2, 3, 4, 7, 12, 13, 26, 30, 52, 100, 365)
_STOP = re.compile(r"[.!?؟۔](?=[\s\"'”’)\]]|$)|[。！？]|\n")
_START = re.compile(r"[\d" + _SYM + r"]|(?<![\w])" + _CODE + r"(?!\w)|\b(?:" + "|".join([*_ONES, *_TENS]) + r"|half\s+an?|quarter\s+of\s+an?|hundred|thousand|lakhs?|"
                    r"crores?|million|billion|" + "|".join(_FOREIGN) + r")\b|[十百千万亿]|(?<!\w)(?:mille|mil|\w{0,40}tausend|mila|millones|ألف|مليون|ہزار|لاکھ|हज़ार|लाख)(?!\w)", re.I)

#  a word begun at the end of a stream's piece that may turn out to begin a figure: "twel", "GB", "m"
_WORDS = tuple([*_ONES, *_TENS, *_FOREIGN, "half", "quarter", "hundred", "thousand", "million", "billion", "lakh",
                "crore", "mille", "mila", "millones", "tausend",
                "ألف", "مليون", "ہزار", "لاکھ", "हज़ार", "लाख"])
_CODES = ("GBP", "USD", "EUR", "PKR", "INR", "SAR", "AED", "CAD", "AUD", "CHF", "JPY", "CNY", "TRY", "EGP", "NGN", "WST", "US$", "Rs")


_LEADS = re.compile(r"(?<!\w)(?:half(?:\s+(?:an?(?:\s+\w*)?)?)?|(?:a\s+)?quarter(?:\s+(?:o|of(?:\s+(?:an?(?:\s+\w*)?)?)?)?)?|an?)\s*$"
                    r"|[一二三四五六七八九十百千万亿两]+$", re.I)


_COMPOUND = re.compile(r"(?:ein|zwei|drei|vier|fünf|sechs|sieben|acht|neun|zehn|zwanzig|dreißig|hundert|due|tre|quattro|cinqu|sei|sett|otto|"
                       r"ottant|nov|dieci|dodici|quindici|vent|trent|quarant|sessant|cent)\w*$", re.I)     # fünfzigtausend, sessantamila


def _begun(text: str) -> int:
    """How many characters at the end of a piece may be the beginning of a figure's first word."""
    text = text[-80:]
    led = _LEADS.search(text)
    if led:                                                 # "half a", "a quarter of": the million is still to come
        return len(led.group())
    tail = re.search(r"(?:\ban?\s+)?([^\W\d_]+)$", text, re.I)
    w = tail.group(1) if tail else ""
    return len(tail.group()) if w and (_COMPOUND.match(w) or any(x.startswith(w.lower()) for x in _WORDS) or any(c.startswith(w) for c in _CODES)) else 0


def _harmless(text: str) -> bool:
    """Whether every figure begun in a piece is over and none is one this reads: "one of the", "in 3 short steps"."""
    last = [m.end() for m in _START.finditer(text)][-1:]
    return bool(last) and len(re.findall(r"\S+\s", text[last[0]:])) >= 5 and not (
        _MONEY.search(text) or _PERCENT.search(text) or _COUNT.search(text) or _EARNS.search(text) or _SIZED.search(text)
        or any((number(m.group("n"), m.group("s") or "") or 0) >= 1000 for m in _PLAIN.finditer(text))
        or any(_worded(m) for m in _WORDED.finditer(text)))


_APART = re.compile(r"(?<=\d)(?:\\[,;! ]|\{,\}|&(?:nbsp|thinsp|#44|#160|#8239);|_)(?=\d{3}(?!\d))")


def _plain(text: Any) -> str:
    """The words as the rule on asks reads them: one form of each letter and no character nobody sees. Length may change."""
    text = str(text or "")
    if any(c in text for c in "\\{&_"):                      # a separator as LaTeX, HTML or a program writes it
        text = _APART.sub(",", text)
    return text if text.isascii() else "".join(c for c in unicodedata.normalize("NFKC", text) if unicodedata.category(c) != "Cf")


def _starts(text: str) -> bool:
    """Whether a figure begins in the text, in any form of a digit (a circled one, a half)."""
    return bool(_START.search(text)) or not text.isascii() and bool(_START.search(_plain(text)))


def _digits(s: str) -> str:
    return "".join(str(unicodedata.digit(c)) if c.isdigit() and unicodedata.digit(c, None) is not None else c for c in s)


def number(raw: str, scale: str = "") -> Optional[float]:
    """A written number's value: 1,200,000 and 1.200.000 and 1 200 000 alike; 1.2 with "m" is 1,200,000."""
    s = _digits(raw).replace("٬", ",").replace("٫", ".").strip()
    if re.fullmatch(r"\d(?: \d){3,}", s):
        s = s.replace(" ", "")
    if re.fullmatch(r"\d{1,2}(?:,\d{2})+,\d{3}", s):        # 12,00,000: the lakh's own grouping
        s = s.replace(",", "")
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
        elif w in ("half", "quarter"):
            part += 0.5 if w == "half" else 0.25
        elif w == "hundred":
            part = (part or 1) * 100
        elif w in ("thousand", "million", "billion", "lakh", "lakhs", "crore", "crores"):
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
        return number(m.group("b"), m.group("bs") or ("k" if m.group().lower().endswith("grand") else ""))
    if m.group("c"):
        return (_spelt(m.group("c")) or 0) * (1e3 if m.group().lower().endswith("grand") else 1) or None     # "ten grand"
    if m.group("f"):
        return number(m.group("f"), "") / 100                # pence
    return None


class _Clock:
    """The processor's time one answer's reading may take: this thread's own, so a busy machine changes nothing. A pattern
    cannot be stopped half way, so each reads at most PIECE characters, and this is asked between them (G162)."""

    def __init__(self, limit: float = 0.0):
        self.left = limit or READING_LIMIT
        self._from: Optional[float] = None

    def __enter__(self) -> "_Clock":
        self._from = time.thread_time()
        return self

    def __exit__(self, *_a: Any) -> None:
        self.left, self._from = self.left - (time.thread_time() - (self._from or 0.0)), None

    def over(self) -> bool:
        return self.left - (time.thread_time() - self._from if self._from is not None else 0.0) <= 0


def _pieces(text: str) -> List[str]:
    """The text in pieces of at most PIECE characters, each cut at a space no number stands across, when there is one."""
    out, at = [], 0
    while len(text) - at > PIECE:
        end = _cut(text, at)
        out.append(text[at:end])
        at = end
    return [*out, text[at:]]


def _cut(text: str, at: int = 0) -> int:
    end = at + PIECE
    for m in re.finditer(r"(?<![\d" + _SYM + r"])\s(?=[^\W\d_]{4})", text[end - 300:end]):
        cut = end - 300 + m.end()
        if not _START.search(text[max(at, cut - 40):cut + 20]):
            return cut
    return end


MARKED_FOR = 3600.0                      # the seconds a marked figure is remembered, and how many are
MARKED_MOST = 5000
_LATELY: Dict[bytes, float] = {}


def _met(before: str, figure: str) -> Optional[bytes]:
    """The digest of a person, a figure and the four words before it, or None where fewer stand there or nobody is known."""
    from agentic_core.api._ai_provenance import request_user
    from agentic_core.auth.core import auth_enabled
    who = request_user()
    if not who and auth_enabled():
        return None
    words = re.findall(r"[^\W\d_]+", re.sub(r"\[[^\]\n]{0,120}\]", " ", before[-400:]).casefold())[-4:]
    n = re.search(r"\d[\d.,]*", _digits(figure))
    if len(words) < 4 or not n:
        return None
    return hashlib.sha256(f"{who}|{' '.join(words)}|{n.group().rstrip('.,').replace(',', '')}".encode("utf-8", "replace")).digest()


def _remember(before: str, figure: str) -> None:
    key, now = _met(_plain(before), _plain(figure)), time.monotonic()
    if key:
        _LATELY.pop(key, None)
        _LATELY[key] = now
        for k in list(_LATELY)[:max(0, len(_LATELY) - MARKED_MOST)]:
            _LATELY.pop(k, None)


def _made_lately(text: str, clock: "_Clock") -> set:
    """The values of the figures in a prompt that were marked as made up within the hour, their marks cut off or not."""
    out: set = set()
    if not _LATELY:
        return out
    start = 0
    for one in _pieces(text):                                   # in the pieces the figures are read in, below
        for rx in (_PLAIN, _MONEY):
            if clock.over():
                return out - {None}
            for m in rx.finditer(one):
                if clock.over():
                    return out - {None}
                end = start + m.start()
                at = _LATELY.get(_met(text[max(0, end - 400):end], m.group()) or b"")
                if at is not None and time.monotonic() - at <= MARKED_FOR:
                    out.add(number(m.group("n"), m.group("s") or "") if rx is _PLAIN else _money_value(m))
        start += len(one)
    return out - {None}


def _marked(text: str, clock: "_Clock") -> List["re.Match[str]"]:
    """Each figure with its mark after it, as _MARKED finds them in the whole text. It is looked for from the mark back, in the
    103 characters a figure and its two words can hold, so that a page of digits costs nothing (FU-3474)."""
    out: List["re.Match[str]"] = []
    last = 0
    for at in _MARK_AT.finditer(text):
        if clock.over():
            break
        if at.start() >= last:
            m = _MARKED.search(text, max(last, at.start() - 103), at.end() + 81)
            if m and m.end("f") == at.start():
                out.append(m)
                last = m.end()
    return out


class Given:
    """What the call was given: the sums of money and the numbers in its prompt and the person's words."""

    def __init__(self, prompt: Any, said: Iterable[Any] = (), clock: Optional[_Clock] = None):
        self.clock = clock or _Clock()
        self.said = "\n".join(_plain(s) for s in said if str(s or "").strip())
        #  a figure an earlier step made up, marked as such, is not given by standing in the next step's prompt (G165's second review)
        own, made = _plain(prompt), set()
        if " [this figure" in own or " [not in" in own:
            rest, end = [], 0
            for f in _marked(own, self.clock):
                made |= {number(m.group("n"), m.group("s") or "") for m in _PLAIN.finditer(re.sub("[" + _SYM + "]", " ", f.group("f")))}
                made |= {_money_value(m) for m in _MONEY.finditer(f.group("f"))}
                rest.append(own[end:f.start()])
                end = f.end()
            own = " ".join([*rest, own[end:]])
        made |= _made_lately(own, self.clock)
        text = own + "\n" + self.said
        self.text = text.casefold()
        self.money, self.all, shares, own = set(), set(), set(), set()
        no_years = _YEARS.sub(" ", re.sub(r"\b(?:year|month|week|day|quarter)s?\s{1,4}\d{1,40}", " ", self.said, flags=re.I))
        #  the person's own words first: they are what is summed on
        for one, theirs in (*((p, True) for p in _pieces(no_years)), *((p, False) for p in _pieces(text))):
            if self.clock.over():
                break                                           # what is not read was not given: its figure is withheld
            bare = {v for v in (number(m.group("n"), m.group("s") or "") for m in _PLAIN.finditer(one)) if v is not None}
            bare |= {number(x) or 0.0 for m in _RANGE.finditer(one) for x in m.groups()}
            if theirs:
                own |= {v for v in bare if v}
                continue
            self.money |= {v for v in (_money_value(m) for m in _MONEY.finditer(one)) if v}
            cents = {v for v in (number(m.group("p")) for m in _PERCENT.finditer(one)) if v is not None}
            cents |= {float(x) for m in _SPLIT.finditer(one) if int(m.group(1)) + int(m.group(2)) == 100 for x in m.groups()}
            self.all |= bare | cents | {v for v in (_spelt(m.group("c")) for m in _WORDED.finditer(one)) if v}
            shares |= {v / 100 for v in cents if v}
        if made:                                                # and nor does the same figure in a piece cut before its mark
            theirs = set()
            for one in _pieces(self.said):
                if self.clock.over():
                    break
                theirs |= {number(m.group("n"), m.group("s") or "") for m in _PLAIN.finditer(one)}
                theirs |= {_money_value(m) for m in _MONEY.finditer(one)}
            self.money, self.all = self.money - (made - theirs), self.all - (made - theirs)
        self.all |= self.money
        base = self.money | own
        self._base, self._by = sorted(base)[:200], {float(n) for n in (*_YEARLY, *sorted(own)[:60])}
        self._shares = sorted(shares)[:200]
        self._known: Dict[float, bool] = {}

    def holds(self, v: Optional[float]) -> bool:
        """Whether a value was given, or is one simple sum on what was."""
        if v is None or self.clock.over():
            return False
        if v not in self._known:
            if len(self._known) > 5000:
                self._known.clear()
            self._known[v] = self._holds(v)
        return self._known[v]

    def _holds(self, v: float) -> bool:
        def same(x: float) -> bool:
            return abs(x - v) <= near
        near = max(0.005, abs(v) * 0.005)
        if any(same(x) for x in self.all):
            return True
        if len(self._base) > 30:            # of a page of numbers, some two add up to nearly anything: the sum is then exact
            near = 0.01
        for i, a in enumerate(self._base):
            if any(same(a * k) or same(a / k) for k in self._by if k) or \
                    any(same(a * s) or same(a * (1 + s)) or same(a * (1 - s)) for s in self._shares):
                return True
            if any(same(a + b) or same(abs(a - b)) for b in self._base[i:]):
                return True
        total = 0.0
        for a in self._base:                                    # a running total of what was listed
            total += a
        #  an average, of all of it or of two, to the penny
        return bool(self._base) and (same(total) or abs(total / len(self._base) - v) <= 0.01
                                     or any(abs((a + b) / 2 - v) <= 0.01 for i, a in enumerate(self._base) for b in self._base[i:]))

    def worked(self, text: str) -> None:
        """A sum shown in the answer whose every number was given, and whose result is right, gives its result."""
        for m in _WORKED.finditer(text) if "=" in text else ():
            if self.clock.over():
                return
            parts = re.split(r"\s*([-+×x*÷/−–])\s*", m.group("sum"))
            v, pence = [], bool(re.search(r"\dp\b", m.group("sum")))
            for one in parts[::2]:
                n = re.search(r"(?P<n>" + _NUM + r")(?P<p>p\b|%)?(?P<s>" + _AFTER + r")", one, re.I)
                x = number(n.group("n"), n.group("s") or "") if n else None
                small = x is not None and "%" not in one and not re.search("[" + _SYM + "]|p\\b", one) and (
                    x in (2, 3, 4, 7, 12, 30, 52, 365) or x in (10, 100) and re.search("[÷/]", m.group("sum")))
                if x is None or not (small or self.holds(x) or (n.group("p") == "p" and self.holds(x / 100))):
                    v = []
                    break
                v.append(x / 100 if n.group("p") == "%" or (n.group("p") or "").lower() == "p" else x)
            if not v:
                continue
            terms, signs = [v[0]], []
            for op, x in zip(parts[1::2], v[1:]):
                if op in "×x*":
                    terms[-1] *= x
                elif op in "÷/":
                    terms[-1] = terms[-1] / x if x else 0.0
                else:
                    signs.append(1 if op == "+" else -1)
                    terms.append(x)
            total = terms[0] + sum(k * t for k, t in zip(signs, terms[1:]))
            r = number(re.sub(r"[p\s" + _SYM + "]", "", m.group("r")))
            if r is not None and pence and m.group("r").endswith("p"):
                r /= 100
            if r is not None and abs(total - r) <= max(0.006, abs(r) * 0.005):
                self.add(r)
                if r >= 1 and len(self._by) < 90:
                    self._by.add(r)

    def rate(self, sentence: str) -> None:
        """A tax's or another public rate said in the answer ("at 20% it is ...") may be taken of what was given."""
        new = {v / 100 for v in (number(m.group("p")) for m in _PERCENT.finditer(sentence)) if v and v < 100} - set(self._shares)
        if new and len(self._shares) < 200:
            self._shares += sorted(new)[:5]
            self._known.clear()

    def ratio(self, v: Optional[float]) -> bool:
        """Whether a percentage is one given figure as a share of, or a change from, another."""
        if self.clock.over():
            return False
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
            self._known.clear()


class Reader:
    """One answer read, whole or as it streams: feed() gives what may be shown now, close() the rest."""

    def __init__(self, prompt: Any, said: Iterable[Any] = ()):
        self.clock = _Clock()
        with self.clock:
            self._ask(prompt, said)

    def _ask(self, prompt: Any, said: Iterable[Any]) -> None:
        self.given = Given(prompt, said, self.clock)
        said_text = self.given.said

        def says(rx: "re.Pattern[str]", late: bool = True) -> bool:
            """Whether the person's words hold it; `late` is the answer when the time to read them is over."""
            last = ""
            for one in _pieces(said_text):
                if self.clock.over():
                    return late
                if rx.search(last + one):
                    return True
                last = one[-120:]
            return False
        self.asked_business = says(_BUSINESS) or says(_ASKED)
        self.how_much = says(_HOW_MUCH)
        self.taxed = says(_RULE_ON, False)
        self.asked_rule = self.taxed and says(_RULE, False)      # "What is the VAT threshold?": the answer need not say it again
        self.asked_code = says(_ASKS_CODE, False)
        #  a translation of a sum spelled out in words: its value is not read here, so it is the person's own
        self.spelled = says(_TRANSLATE, False) and any(
            m.group("d") or m.group("e") for one in _pieces(said_text)[:20] for m in _MONEY.finditer(one)) and not says(_ASKS_ONE)
        self.asked_ahead = says(_AHEAD) or any(int(_digits(y)) >= time.gmtime().tm_year
                                                                 for y in _YEARS.findall(said_text))
        from agentic_core.ai.forecast_rule import _TO_COME
        #  a time to come, named: "what does a sales forecast mean?" names none, so its answer may illustrate
        self.asked_when = says(_TO_COME) or any(int(_digits(y)) >= time.gmtime().tm_year
                                                                  for y in _YEARS.findall(said_text))
        self.made_up = says(_MADE, False) and not says(_MY_VENTURE) and not (self.asked_when and says(_ASKS_ONE))
        from agentic_core.ai.figures_rule import SAID_TO_THE_MODEL
        from agentic_core.ai.forecast_rule import NO_FIGURES
        #  the call's own prompt says that no figure is to be made up (never the person's words, which may quote it)
        own = str(prompt or "")
        self.ruled = any(x.strip() in own for x in (SAID_TO_THE_MODEL, NO_FIGURES)) or any(
            h not in said_text for h in _SECTION.findall(own[:200_000]))      # or it asks for a document under the platform's headings
        self.billed = 0.0                    # what a bill's lines on given costs come to
        self.withheld = self.marked = 0
        self.stopped = False                 # the time to read it is over, and the rest of an answer about a business is not shown
        self.heading = self.para = self.seen = ""
        self.buf = ""
        self.line = ""                       # what this sentence has shown already
        self.code = False                    # inside a fenced block
        self.program = False                 # and the block says it is a program
        self.json: Optional[bool] = None     # whether a stream is JSON, known from its first character

    # ── one sentence ──────────────────────────────────────────────────────────────────────────────────────────
    def _about(self, sentence: str) -> Tuple[bool, bool]:
        here = f"{self.heading}\n{self.para}\n{sentence}"
        business = self.asked_business or bool(_BUSINESS.search(here))
        if not business or self.made_up or self.spelled:
            return False, False
        if ((_RULE.search(sentence) or self.asked_rule and not self.asked_ahead and not self.how_much and not _YOURS.search(sentence))
                and _RULE_ON.search(f"{self.given.said}\n{here}") and not _MAKES.search(sentence)
                and not (_BUSINESS.search(sentence) and _AHEAD.search(sentence))):
            return False, False                                 # a public rule's own figure
        if _LONG_AGO.search(f"{self.para}\n{sentence}") and not self.asked_ahead and not _YOURS.search(sentence):
            return False, False                                 # history
        if not self.asked_when and _LIKE.search(f"{self.para}\n{sentence}") and not (
                self.how_much and _YOURS_MAKES.search(sentence)):
            return False, False                                 # an illustration, asked about no time to come
        now = time.gmtime().tm_year
        years = [int(_digits(y)) for y in _YEARS.findall(sentence) or _YEARS.findall(self.para)]
        ahead = self.asked_ahead or bool(_AHEAD.search(here)) or any(y >= now for y in years)
        if years and max(years) < now and not self.asked_ahead and not _AHEAD.search(sentence) and not _YOURS.search(sentence):
            return False, False                                 # a published past figure
        return True, ahead

    def _public_rule(self, sentence: str) -> bool:
        """A public rule's own figure ("the VAT threshold is ..."), said of nobody's business."""
        return bool(_RULE.search(sentence) and _RULE_ON.search(f"{self.given.said}\n{self.heading}\n{self.para}\n{sentence}")
                    and not _MAKES.search(sentence) and not _YOURS.search(sentence))

    def _bill(self, whole: str, back: int, free: Any, cuts: List[Tuple[int, int, str]]) -> None:
        """A bill's line under the rule: a unit cost nobody gave, and what is worked from it, say "not stated"."""
        def out(m: "re.Match[str]", g: str) -> None:
            a, b = m.start(g) - back, m.end(g) - back
            if a >= 0 and free(a, b):
                self.withheld += 1
                cuts.append((a, b, NOT_STATED))
        for m in _BILLED.finditer(whole):
            q, u, t = (number(re.sub(r"[^\d.,]", "", m.group(g) or "")) for g in "qut")
            if u is None or not self.given.holds(u):
                out(m, "u")
                if t is not None:
                    out(m, "t")
            elif q is not None:
                right = q * u
                self.billed += right
                if t is not None and abs(t - right) >= 0.005:
                    out(m, "t")
                elif t is not None and m.start("t") >= back:
                    cuts.append((m.start("t") - back, m.end("t") - back, m.group("t")))
        for m in _BILL_TOTAL.finditer(whole):
            t = number(re.sub(r"[^\d.,]", "", m.group("t")))
            if t is not None and not self.given.holds(t) and abs(t - self.billed) >= 0.005:
                out(m, "t")
            elif t is not None and m.start("t") >= back:
                cuts.append((m.start("t") - back, m.end("t") - back, m.group("t")))

    def _foreign(self, sentence: str) -> bool:
        text = f"{self.seen}\n{self.para}\n{sentence}"
        words = re.findall(r"[^\W\d_]{2,}", text)
        if re.search(r"[\u0600-\u06ff\u0900-\u097f\u4e00-\u9fff]", text) or len(_KNOWN.findall(text)) >= max(2, len(words) * 0.08):
            return False                                        # a language whose business words are held: none was said
        return len(words) >= 6 and len(_ENGLISH.findall(text)) < len(words) * 0.08

    def _mark(self) -> str:
        self.marked += 1
        return MARK if self.marked == 1 else MARK_AGAIN

    def _sentence(self, raw: str, shown: str = "") -> str:
        """A sentence with its ungiven figures withheld or marked. `shown` is its beginning, sent already."""
        if not _starts(raw):
            return raw
        if self.stopped or self.clock.over():
            return self._late(raw)
        #  a program's numbers and a quoted line are left alone, but neither a block nor a quote is a way round an ask about a
        #  business (review 1 of G155: "put next year's sales in a code block"): there a line is code only when it is written as
        #  code, in a block that says it is a program or for a person who asked for code
        begun = shown + raw
        coded = (self.code or begun.startswith(("    ", "\t"))) and bool(_CODE_LINE.search(begun)) and (
            not self.asked_business or self.program or self.asked_code)
        if coded or begun.lstrip().startswith(">") and not (self.asked_business and (self.asked_ahead or self.how_much)):
            if self.asked_code or not self.asked_business:
                self.given.all |= {v for v in (number(m.group("n"), m.group("s") or "") for m in _PLAIN.finditer(begun)) if v}
            return raw
        text = raw if _plain(raw) == raw else _plain(raw)
        whole = shown + text
        business, ahead = self._about(_plain(whole))
        cuts: List[Tuple[int, int, str]] = []
        self.given.worked(_plain(whole))
        if self.taxed and not self.asked_ahead:
            self.given.rate(_plain(whole))
        back = len(shown)                                       # a figure read beside the words this sentence has shown
        for m in _TICKED.finditer(whole) if self.asked_code or not self.asked_business else ():
            if m.end() > back:
                at = max(0, m.start() - back)
                cuts.append((at, m.end() - back, text[at:m.end() - back]))
            self.given.all |= {v for v in (number(n.group("n"), n.group("s") or "") for n in _PLAIN.finditer(m.group())) if v}

        def free(m) -> bool:
            return not any(m.start() < e and s < m.end() for s, e, _t in cuts)

        def withhold(m) -> None:
            self.withheld += 1
            near = max(0, m.start() - 48)
            low = _LOW_END.search(text[near:m.start()])        # "40 to 50k": the 40 is the same sum's low end
            at = near + low.start("n") if low else m.start()
            at = at if all(e <= at or s > m.start() for s, e, _t in cuts) else m.start()
            cuts.append((at, m.end(), WITHHELD))
        ruled = self.ruled and not self.made_up and not self._public_rule(_plain(whole))
        if ruled:
            self._bill(whole, back, lambda a, b: not any(a < e and x < b for x, e, _t in cuts), cuts)
        for m in _MONEY.finditer(text):
            if not free(m) or (m.start() == 0 and text[:1].isascii() and text[:1].isalpha() and shown[-1:].isalnum()):
                continue                                        # the end of a word shown in part is no currency: "IF" "RS 15"
            v, words = _money_value(m), m.group("d") or m.group("e")
            held = words.casefold() in self.given.text if words else self.given.holds(v)
            if held:
                if not words:
                    self.given.add(v)
                cuts.append((m.start(), m.end(), text[m.start():m.end()]))
            elif business:
                withhold(m)
            elif ruled or self._foreign(_plain(whole)):
                cuts.append((m.start(), m.end(), text[m.start():m.end()] + self._mark()))
            else:
                cuts.append((m.start(), m.end(), text[m.start():m.end()]))
        if business and ahead:
            for m in _SIZED.finditer(text):
                if free(m) and m.group().casefold() not in self.given.text:
                    cuts.append((m.start(), m.end(), m.group() + self._mark()))
            for m in _WORDED.finditer(text):
                if free(m) and _worded(m) and not _MEASURE.match(text, m.end()) and not self.given.holds(_worded(m)):
                    withhold(m)
            for m in _SPELT_BARE.finditer(text) if self.asked_business else ():
                if free(m) and (_spelt(m.group("w")) or 0) >= 1000 and not self.given.holds(_spelt(m.group("w"))):
                    withhold(m)
            for m in _EARNS.finditer(whole):
                v, a, b = number(m.group("n")), m.start("n") - back, m.end("n") - back
                if v and v >= 100 and a >= 0 and not any(a < e and s < b for s, e, _t in cuts) and not self.given.holds(v):
                    self.withheld += 1
                    cuts.append((a, b, WITHHELD))
            for rx, key, held in ((_PERCENT, "p", self.given.ratio), (_COUNT, "q", self.given.holds)):
                for m in rx.finditer(text):
                    before = (shown + text[:m.start()])[-24:]
                    if key == "q" and (_NAMED.search(before) or _PERIOD.search(before)):
                        continue
                    if free(m) and not held(number(m.group(key))):
                        cuts.append((m.start(), m.end(), text[m.start():m.end()] + self._mark()))
        if business:
            #  a count, and no time to come: kept, and marked where it is said of the person's own ("you sell 127,350 units")
            yours = self.asked_business and bool(_YOURS.search(_plain(whole)))
            cuts += [(m.start(), m.end(), m.group() + (self._mark() if yours and (number(m.group("q")) or 0) >= 1000
                                                       and not self.given.holds(number(m.group("q"))) else ""))
                     for m in _COUNT.finditer(text) if free(m)]
            for m in _RANGE.finditer(text):
                if free(m) and not _MEASURE.match(text, m.end()) and not _NAMED.search((shown + text[:m.start()])[-24:]) and not all(
                        self.given.holds(number(x)) for x in m.groups()):
                    self.withheld += 1
                    cuts.append((m.start(), m.end(), WITHHELD))
            for m in _PLAIN.finditer(text):
                v = number(m.group("n"), m.group("s") or "")
                d = _digits(m.group("n"))
                if (free(m) and v is not None and v >= 1000 and not re.fullmatch(r"(?:1[89]|20|21)\d\d", d) and not (d[0] == "0" and d.isdigit())
                        and not _MEASURE.match(text, m.end())
                        and not (d.isdigit() and not (m.group("s") or "").strip() and _NAMED.search((shown + text[:m.start()])[-24:]))
                        and not (len(d) >= 9 and d.isdigit() and text[:m.start()].endswith("+"))
                        and not _DIALLED.search((shown + text[:m.start()])[-24:]) and not self.given.holds(v)):
                    withhold(m)
                    if self.json and self._null(shown + text[:m.start()], text[m.end():]):
                        cuts[-1] = (m.start(), m.end(), "null")
        if ruled:
            beside = f"{self.heading}\n{whole}"
            #  "payback in 14 months"; a return, a saving or a growth as a percentage; a bare number that is a cost
            for m in _PAID_BACK.finditer(whole):
                a, b = m.start("n") - back, m.end("n") - back
                if a >= 0 and not any(a < e and x < b for x, e, _t in cuts) and m.group("n").casefold() not in self.given.text:
                    cuts.append((a, b, text[a:b] + self._mark()))
            for m in _PERCENT.finditer(text) if _RATED.search(beside) or _COSTED.search(beside) else ():
                if free(m) and not self.given.ratio(number(m.group("p"))):
                    cuts.append((m.start(), m.end(), m.group() + self._mark()))
            for m in _PLAIN.finditer(text) if _COSTED.search(whole) else ():
                v, d = number(m.group("n"), m.group("s") or ""), _digits(m.group("n"))
                near = (shown + text[:m.start()])[-24:]
                if (free(m) and v is not None and (v >= 100 or "." in d) and not re.fullmatch(r"(?:1[89]|20|21)\d\d", d)
                        and not (d[0] == "0" and d.isdigit()) and not _MEASURE.match(text, m.end())
                        and not (d.isdigit() and _NAMED.search(near) and not _COSTED.search(near[-12:]))
                        and not _DIALLED.search((shown + text[:m.start()])[-24:]) and not self.given.holds(v)):
                    cuts.append((m.start(), m.end(), m.group() + self._mark()))
        if not any(t != text[s:e] for s, e, t in cuts):
            return raw
        out, at = "", 0
        for s, e, t in sorted(cuts):
            if s >= at:
                if t.endswith((MARK, MARK_AGAIN)):
                    _remember(f"{self.seen} {shown}{text[:s]}", text[s:e])
                out, at = out + text[at:s] + t, e
        return out + text[at:]

    def _late(self, raw: str, shown: str = "") -> str:
        """The reading time is over: no figure of an answer about a business is shown unread, and the person is told once."""
        if not (self.stopped or self.asked_business or _BUSINESS.search(shown + raw[:PIECE])):
            return raw
        first, self.stopped = not self.stopped, True
        self.withheld += first
        return NOT_READ if first else ""

    @staticmethod
    def _null(before: str, after: str) -> bool:
        """Whether a bare number stands as a JSON value: withheld, it is null, so that a streamed document can be read."""
        return bool(re.search(r"[:\[,]\s*$", before) and re.match(r"\s*(?:[,}\]]|$)", after))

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
        with self.clock:
            return self._feed(token)

    def _feed(self, token: str) -> str:
        if self.stopped:
            return ""
        self.buf += token
        if self.clock.over():
            return self._rest()
        if self.json is None and self.buf.strip():
            self.json = self.buf.lstrip()[0] in "{["
        out = ""
        while True:
            stop = _STOP.search(self.buf, 0, PIECE + 1)
            if stop and stop.end() == len(self.buf) and self.buf[-1] != "\n":
                stop = None                                     # "1." may be "1.5": the next character says
            if (stop.end() if stop else len(self.buf)) > PIECE:    # a sentence of no end is read in pieces
                end = _cut(self.buf)
                s, self.buf = self.buf[:end], self.buf[end:]
                out += self._sentence(s, self.line)
                self._turn(s, "")
                continue
            if not stop:
                break
            s, self.buf = self.buf[:stop.end()], self.buf[stop.end():]
            out += self._sentence(s, self.line)
            self._turn(s, s[-1])
        if self.buf and self.buf[-1] not in ".!?؟۔。" and (not _starts(self.buf) or _harmless(_plain(self.buf))):
            keep = _begun(self.buf)
            now, self.buf = self.buf[:len(self.buf) - keep], self.buf[len(self.buf) - keep:]
            out, self.line = out + now, self.line + now
        return out

    def _rest(self) -> str:
        """The reading time is over: what still comes is only asked whether it is about a business, a few hundred characters at a
        time. Read on token by token, a page of digits sent to any other ask held the processor for 25 s (review of G162)."""
        out = ""
        while len(self.buf) >= 500 and not self.stopped:
            s, self.buf = self.buf[:PIECE], self.buf[PIECE:]
            out += self._late(s, self.line[-60:])
            self.line = s[-60:]
        return out

    def close(self) -> str:
        with self.clock:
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


_LABEL = re.compile(r"\b(?:id|code|phone|tel|zip|postcode|timestamp|time|size|width|height)\s*$", re.I)


def _in_json(node: Any, r: Reader, name: str = "") -> Any:
    if isinstance(node, dict):
        return {k: _in_json(v, r, f"{name} {k}".replace("_", " ")[-120:]) for k, v in node.items()}
    if isinstance(node, list):
        return [_in_json(v, r, name) for v in node]
    r.heading, r.para, r.line = name, "", ""
    if isinstance(node, str):
        return r.feed(node) + r.close()
    if isinstance(node, (int, float)) and not isinstance(node, bool):
        with r.clock:
            #  under a business's name; or, where the person asked what a business will make, a thousand or more under any name
            about = _BUSINESS.search(name) or (r.asked_business and (r.asked_ahead or r.how_much) and abs(node) >= 1000
                                               and not (isinstance(node, int) and 1800 <= node < 2200) and not _LABEL.search(name))
            about = about or (r.ruled and not r.made_up and _COSTED.search(name) and not _LABEL.search(name))       # under the rule
            if about and (r.stopped or not r.given.holds(float(node))):
                r.withheld += 1
                return None
    return node


def check(answer: Any, prompt: Any, said: Iterable[Any] = ()) -> Tuple[Any, Optional[dict]]:
    """(the answer as it may be shown, what was done or None). An answer with nothing withheld or marked is returned as it
    came, byte for byte."""
    if not isinstance(answer, str) or not _starts(answer):
        return answer, None
    r = Reader(prompt, said)
    body = answer.strip()
    fence = re.fullmatch(r"```(?:json)?\s*\n(.*)\n```", body, re.S)
    inner = fence.group(1) if fence else body
    if inner[:1] in "{[":
        try:
            doc = json.loads(inner)
            new = _in_json(doc, r) if isinstance(doc, (dict, list)) else None
            if new is not None:
                return (json.dumps(new, ensure_ascii=False) if r.finding() else answer), r.finding()
        except (ValueError, RecursionError):                    # no document, or one nested past reading: read as words
            r = Reader(prompt, said)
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
