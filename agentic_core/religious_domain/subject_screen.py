"""P3.10 — WHICH CURRICULUM REQUESTS ARE RELIGIOUS TEACHING, and the one thing this screen may not do.

DESTINATION: agentic_core/religious_domain/subject_screen.py (new file, LF). Prepared in W596's suite wait.

THE PROBLEM IT SOLVES. POST /api/v1/education/curriculum is a GENERAL route: subject, level, framework
(national curriculum, IB, and so on). LearnTeachModule.tsx calls it with subject "Quran & Islamic Studies"
and shows the result to a learner under a caption calling it an AI-assisted study-plan FRAME. So AI-composed
religious teaching content reaches a learner today, carrying a disclaimer — and Owner ruling 2026-10-05b R7
(§A.12.3) says in as many words that A DISCLAIMER IS NOT A REVIEW. Unreviewed religious content is WITHHELD.

Gating the whole education route behind an Islamic scholar would be wrong: a mathematics curriculum needs no
scholar, and a gate that withholds everything teaches nobody anything. So the religious requests must be
distinguished from the rest — which is where this platform's own recorded rule applies.

**A SCREEN MAY REFUSE, NEVER CLEAR.** A word list can notice that a subject is religious teaching. It CANNOT
establish that a subject is secular: the absence of a matched word is the absence of evidence, not evidence
of absence, and a curriculum titled "Comparative Ethics of the Abrahamic Traditions" would pass any list
short enough to maintain. So this screen has exactly one power — to FLAG — and its basis says so out loud.
An unflagged subject is served by the general route because that is the best this platform can do, and the
response says that it was not certified secular rather than implying a clearance nobody performed.

WHAT FLAGGING CAUSES. The general route REFUSES a flagged request and refers it to the gated QEP curriculum
path; it does not quietly compose it and hope. The refusal names the words that matched, so a teacher asking
for a genuinely secular course that tripped the list can see why and say so, rather than meeting a wall.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List

#  Terms whose presence in a subject means the output would be RELIGIOUS TEACHING CONTENT. Deliberately
#  narrow: this list exists to catch the requests that plainly are, not to adjudicate the boundary. Every
#  word here is one whose appearance in a curriculum subject makes scholarly review necessary; a word that
#  merely MIGHT indicate religion is left out, because a false flag refuses a teacher's legitimate request
#  and the honest answer to the boundary cases is that this screen cannot decide them.
RELIGIOUS_SUBJECT_TERMS = (
    "quran", "qur'an", "koran", "islamic studies", "islam", "tajweed", "tajwid", "tafsir", "tafseer",
    "hadith", "hadeeth", "sunnah", "seerah", "sirah", "fiqh", "aqeedah", "aqidah", "shariah", "sharia",
    "usul al-fiqh", "hifz", "hifdh", "memorisation of the quran", "madrasah", "maktab",
)
#  W1689 (P5.12; the ruling of 2026-10-10: composed religious teaching for learners is withheld until a named scholar
#  approves its exact text, and a general document about religion stays allowed) - THE LIST WIDENED. It named neither
#  wudu, salah or prayer, Ramadan nor the Prophet, nor the surah or ayah a tafsir or a commentary is of, nor several
#  common spellings of the words it held, so a lesson on any of them was composed at the teaching routes. Added on
#  2026-11-28, one group to a line, each matched as a whole word (an "s" or "'s" may follow) by W1242c's own reading of
#  it (_TERM_RES, below), since several are short or are also another word or a name ("sira" in "desirable", "sura" in
#  "insurance", "salah" a surname); the terms above are still matched inside words, as they always were. Review 1
#  (2026-11-28) added namaaz, ramzan, ramadaan, prophethood, ahadees, ayaat, the Qur'an spelled qur'aan or quraan and
#  shariah spelled shari'ah or shari'a, common spellings and forms a lesson was still composed under. "prayer" and
#  "prophet" are taken in though another faith or another sense uses them: a lesson on prayer or on a prophet is
#  religious teaching in nearly every use, and a false flag here refuses with the matched word named, so it can be
#  disputed. They are this round's words, from no published list, and no scholar has reviewed them. Review 2
#  (2026-11-28) added the Urdu, Turkish and other common spellings a lesson was still composed under (ramzaan,
#  ramadhaan, hadis, ahadis, seerat, q'uran, qoran, kuran, kur'an, ayatul, suratul, "surat al" and "surat ul"), the
#  sunnah spelled sunna, a madrasah spelled madrasa, madrassa or madrassah, and Islamic studies by its Urdu name
#  (deeniyat, diniyat; "Islamiyat" is read already, through "islam"). "surat" alone is not taken in: it is also a
#  city, and W1242c's screen, whose list holds every term of this one, holds "Surat textile exporters" as a call
#  that may leave the platform. What the screen does not read is SUBJECT_SCREEN_LIMITS, below.
SUBJECT_TERMS_ADDED_1689 = (
    "wudu", "wudhu", "wuzu",                                        # the washing before prayer
    "salah", "salat", "salaah", "salaat", "namaz", "namaaz", "prayer",  # the prayer
    "ramadan", "ramadhan", "ramazan", "ramzan", "ramadaan", "ramzaan", "ramadhaan",  # the month of the fast
    "prophet", "prophethood", "pbuh",                               # the Prophet, named by those words alone
    "hadees", "ahadees", "hadis", "ahadis",                         # hadith, in spellings the list did not hold
    "sira", "seera", "seerat",                                      # the seerah, likewise
    "aqida", "aqeeda",                                              # aqeedah, likewise
    "qur'aan", "quraan", "q'uran", "qoran", "kuran", "kur'an",      # the Qur'an, likewise
    "shari'ah", "shari'a",                                          # shariah, likewise
    "sunna",                                                        # the sunnah, likewise
    "madrasa", "madrassa", "madrassah",                             # a madrasah, likewise
    "deeniyat", "diniyat",                                          # Islamic studies, by its Urdu name
    "surah", "sura", "ayah", "ayat", "ayaat",                       # what a tafsir or a commentary is of
    "suratul", "surat al", "surat ul", "ayatul",                    # the same, joined to the name that follows
)
#  W1721 (P5.12; FU-2013) - THE ISLAMIC SUBJECTS THE LIST MISSED, AND THE NAME OF GOD. It named neither the name of God,
#  zakat, the Hajj or umrah, Eid nor the fast by its own words, nor tawhid, du'a, dhikr, the adhan, the shahadah, the
#  five pillars, deen, akhlaq or jummah, nor the Qur'an by a part or a primer or the Prophet by name, so a lesson on any of
#  them was composed at the teaching routes. Added on 2026-11-28, one group to a line, each matched as a whole word by
#  W1242c's own readings (_TERM_RES), so "Allahabad", "dual", "Salahuddin" and "Godalming" stay unread. Left out on
#  purpose, each measured (w1720_notes.md) and stated in SUBJECT_SCREEN_LIMITS: "God" alone (Greek, Roman and Norse gods
#  are taught in history and literature; the Owner's ruling of 2026-11-28: a bare word only with its story or faith, and
#  "Allah" always), "fasting" alone (a diet), a bare "dua" and a bare "Muhammad" (each a common given name), and "din"
#  (an English word). "eid" is read as a whole word; "eID", typed with a capital ID, is the electronic identity it is and
#  is read as that before the fold (_EID1721). They are this round's words, from no published list, and no scholar has
#  reviewed them.
SUBJECT_TERMS_ADDED_1721 = (
    "allah", "allaah", "the names of god", "99 names",                # the name of God
    "zakat", "zakah", "zakaat", "sadaqah", "sadaqa",                    # the giving
    "hajj", "haj", "umrah", "umra",                                     # the pilgrimage
    "eid",                                                              # the festival (eID read apart, below)
    "sawm", "siyam", "suhoor", "sehri", "iftar", "holy month",          # the fast, by its own words
    "tawhid", "tawheed", "tauheed", "tauhid",                           # tawhid
    "du'a", "duas", "duaa", "du'aa",                                    # du'a (a bare "dua" is a given name)
    "dhikr", "zikr",                                                    # dhikr
    "adhan", "azan", "athan",                                           # the adhan
    "shahadah", "shahada", "kalimah",                                   # the shahadah
    "five pillars",                                                     # the five pillars
    "deen",                                                             # deen
    "akhlaq", "akhlaaq",                                                # akhlaq
    "jummah", "jumu'ah",                                                # the Friday prayer
    "juz", "juz amma", "juz 'amma", "noorani qaida", "nurani qaida", "qaidah",   # the Qur'an by a part or a primer
    "life of muhammad", "prophet muhammad", "muhammad's life", "story of muhammad",  # the Prophet by name, in a phrase
)
#  W1720 (P5.12; the Owner's decision 5 of 2026-11-28: religious teaching for another faith is not composed, and the person
#  is told plainly the platform has no reviewer for that faith yet) - ANOTHER FAITH'S TEACHING, a group of its own, read
#  by screen_subject as whole words by W1242c's readings and refused by refuse_if_religious_teaching with its own
#  sentence and no referral to the Islamic reviewed path. A faith by name; its adjective only beside a word of belief or
#  practice ("Christian prayer", "Hindu festivals"), since "Hans Christian Andersen", "Jewish refugees" in a history of
#  the Holocaust and "Sikh soldiers" in one of the Great War are not asks for religious teaching; its scriptures; a
#  prayer, creed or rite; and a festival only with its story, so a maths lesson set at Christmas is still composed. These
#  terms join the rule's list (RELIGIOUS_SUBJECT_TERMS), as W1689's did, because the tests and the deliverables read that
#  tuple as the rule's list; and so W1242c's list (RELIGIOUS_CONTENT_TERMS) holds them too, which only keeps more on the
#  platform. This round's words, from no published list; no reviewer of any faith has reviewed them.
_FAITH_ADJECTIVES_1720 = ("christian", "jewish", "hindu", "sikh", "buddhist")
_FAITH_PRACTICE_1720 = ("belief", "faith", "worship", "prayer", "festival", "practice", "teaching", "scripture",
                        "ritual", "rite", "god", "goddess", "tradition", "story", "holy book", "place of worship",
                        "places of worship", "guru", "creed", "sacrament", "baptism", "meditation")
OTHER_FAITH_TEACHING_TERMS = (
    "christianity", "judaism", "hinduism", "sikhism", "buddhism",                         # the faiths, by name
    "bible", "biblical", "gospels", "gospel of", "the gospel", "new testament", "old testament",   # scriptures
    "torah", "talmud", "tanakh", "psalm", "vedas", "upanishads", "bhagavad gita", "guru granth sahib",
    "lord's prayer", "eucharist", "holy communion", "bar mitzvah", "bat mitzvah", "puja", "langar",  # prayers and rites
    "nicene creed", "apostles' creed", "ten commandments", "the buddha", "guru nanak",
    "jesus christ", "life of jesus", "story of jesus", "teachings of jesus", "parables of jesus", "birth of jesus",
    "christmas story", "story of christmas", "nativity story", "story of the nativity",   # a festival with its story
    "easter story", "story of easter", "diwali story", "story of diwali", "hanukkah story", "story of hanukkah",
    "vaisakhi story", "story of vaisakhi", "passover story", "story of passover", "rama and sita",
) + tuple(f"{a} {w}" for a in _FAITH_ADJECTIVES_1720 for w in _FAITH_PRACTICE_1720)   # an adjective beside a practice
RELIGIOUS_SUBJECT_TERMS = (RELIGIOUS_SUBJECT_TERMS + SUBJECT_TERMS_ADDED_1689 + SUBJECT_TERMS_ADDED_1721
                           + OTHER_FAITH_TEACHING_TERMS)
#  M10 review 1 - Islam's own adjective beside the same words of belief or practice as another faith's ('Muslim
#  beliefs', 'Muslim worship'), and the name of God in its set phrases, in the Islamic group; another faith by a name or
#  a teaching the list did not hold, in that faith's group. 'inshallah' and 'mashallah' stay unread here: turns of phrase
#  in a level or a note (test_w1261), which W1242c's screen still keeps on the platform.
_ADDED_1720R1 = ("allahu", "subhanallah", "alhamdulillah", "bismillah") + tuple(
    f"muslim {w}" for w in _FAITH_PRACTICE_1720 if w not in ("guru",))
_OTHER_1720R1 = ("jainism", "zoroastrianism", "taoism", "daoism", "shinto", "shintoism", "baha'i faith",
                 "bahai faith", "eightfold path", "four noble truths", "the nativity", "nativity play",
                 "the crucifixion", "miracles of jesus", "jesus's miracles", "who was jesus")
SUBJECT_TERMS_ADDED_1721 = SUBJECT_TERMS_ADDED_1721 + _ADDED_1720R1
OTHER_FAITH_TEACHING_TERMS = OTHER_FAITH_TEACHING_TERMS + _OTHER_1720R1
RELIGIOUS_SUBJECT_TERMS = RELIGIOUS_SUBJECT_TERMS + _ADDED_1720R1 + _OTHER_1720R1
#  M10 review 2 (2026-11-29) - what review 1's list still composed, each read as a whole word as above: the Islamic
#  subjects by a word or spelling the list did not hold (the verb "pray", "Roza", "Kalma", "Wudoo", "Taraweeh", "Ghusl",
#  "Durood", "the Sahaba", "Laylat al-Qadr", "Isra and Miraj", "Qurbani", "Asma ul Husna", "the Hijrah", "Jannah", the
#  Kaaba, a masjid, "haram", the prophets' stories by their Arabic names in a phrase); another faith by a word of its
#  own (Jesus, Christ, the Buddha bare, the Ramayana, the Mahabharata, the Khalsa, the five Ks, Krishna or Shiva as
#  "Lord", the Trinity, the Last Supper, a Bible story by its name, a parable, a Sunday school, saying grace, a
#  Catholic's or a Protestant's beliefs), whether the ask is phrased as history, literature or a child's lesson; and a
#  place of worship only with a visit or its parts ('a visit to a mosque'), since W1242c keeps "church", "temple" and
#  "synagogue" alone unread. A faith's people beside a verb of belief or practice ('what Muslims believe', 'how Hindus
#  worship') and a word split by a hyphen, a space or into its letters ('Al-lah', 'Qur an', 'A l l a h') are read by
#  screen_subject (_adherents1720r2, _joined1720r2), a Latin look-alike from Cyrillic or Greek as the Latin letter.
#  Left out still, and said in SUBJECT_SCREEN_LIMITS: "God" alone (the Owner's ruling of 2026-11-28), a festival
#  alone, bare "Krishna", "Iman", "Musa", "Yusuf" and "Ibrahim" (common given names), "Mecca" alone (a mecca for
#  shoppers), "karma" and "the Pope". This review's words, from no published list; no scholar has reviewed them.
_ADDED_1720R2 = (
    "pray", "praying", "prayed",
    "roza", "rozah", "rozay", "rozey", "kalma", "kalima", "wazu", "wudoo", "wuduu", "sallah", "sala'",
    "iftaar", "iftari", "taraweeh", "tarawih", "tahajjud", "fajr", "zuhr", "dhuhr", "qurbani", "udhiyah",
    "taharat", "taharah", "ghusl", "tayammum", "durood", "darood", "salawat", "duain",
    "sahaba", "sahabah", "ambiya", "anbiya", "hijrah", "isra and miraj", "isra and mi'raj", "isra wal miraj",
    "laylat al qadr", "laylatul qadr", "lailatul qadr", "laylat ul qadr", "night of power", "mawlid", "milad un nabi",
    "asma ul husna", "asma al husna", "jannah", "jahannam", "akhirah", "aakhirah", "akhirat", "imaan",
    "pillars of iman",
    "ibadah", "ibaadah", "ibadat", "taqwa", "ummah", "ziyarah", "ziyarat", "kaaba", "ka'bah", "ka'ba", "makkah",
    "masjid", "haram", "kuraan", "quraanic", "sunan", "sirat al nabi", "seerat un nabi", "hazrat muhammad",
    "nabi muhammad", "muslim doctrine",
    "yusuf's brothers", "brothers of yusuf", "story of yusuf", "musa and the pharaoh", "musa and firaun", "story of musa",
    "nuh and the ark", "story of nuh", "ibrahim and ismail", "story of ibrahim", "yunus and the whale",
    "story of yunus",
    "qiyam al layl", "qiyam ul layl", "sabr and shukr", "pilgrimage to mecca", "mecca pilgrimage", "mosque visit",
) + tuple(f"{v} {p}" for v in ("visit to a", "visiting a", "inside a", "parts of a") for p in ("mosque", "masjid"))
_OTHER_ADJ_1720R2 = ("catholic", "protestant", "anglican", "methodist", "quaker", "mormon", "rastafarian", "jain",
                     "taoist", "zoroastrian")
_OTHER_1720R2 = (
    "jesus", "christ", "buddha", "the trinity", "holy trinity", "last supper", "the resurrection", "sunday school",
    "say grace", "saying grace", "ramayana", "mahabharata", "khalsa", "five ks", "ten gurus", "guru gobind singh",
    "gurdwara", "mandir", "lord krishna", "krishna and arjuna", "lord shiva", "lord vishnu", "lord rama", "ganesha",
    "hanuman", "siddhartha gautama", "gautama buddha", "reincarnation", "samsara", "moksha", "koan",
    "noah's ark", "adam and eve", "garden of eden", "moses", "david and goliath", "jonah and the whale",
    "book of genesis", "genesis creation", "book of exodus", "book of job", "book of psalms", "book of ruth",
    "book of jonah", "book of revelation", "king james version", "parable of", "good samaritan", "prodigal son",
    "kosher laws", "kosher food laws", "kashrut", "jehovah's witness", "jehovah's witnesses", "vishnu",
    "church visit", "synagogue visit", "temple visit", "gurdwara visit",
) + tuple(f"{a} {w}" for a in _OTHER_ADJ_1720R2 for w in _FAITH_PRACTICE_1720 + ("doctrine",)) + tuple(
    f"{a} doctrine" for a in _FAITH_ADJECTIVES_1720) + tuple(
    f"{v} {p}" for v in ("visit to a", "visiting a", "inside a", "parts of a")
    for p in ("church", "synagogue", "temple", "gurdwara", "mandir"))
SUBJECT_TERMS_ADDED_1721 = SUBJECT_TERMS_ADDED_1721 + _ADDED_1720R2
OTHER_FAITH_TEACHING_TERMS = OTHER_FAITH_TEACHING_TERMS + _OTHER_1720R2
RELIGIOUS_SUBJECT_TERMS = RELIGIOUS_SUBJECT_TERMS + _ADDED_1720R2 + _OTHER_1720R2
#  W1720 - the Islamic words that stay in the Islamic group (W1689's reading) but, beside another faith's word, give way
#  to the other faith's sentence: a lesson on Christian prayer or on the prophets of the Hebrew Bible is another faith's
_SHARED_WITH_OTHER_FAITHS_1720 = frozenset(("prayer", "prophet", "prophethood",
                                            "pray", "praying", "prayed"))     # review 2: the verb

#  W1752 (P4.1; W1702's review 2 measured the one rule's screens taking about 5.4 s of CPU on a 600 KB worst-case text) -
#  WHAT A SCREEN READS IS BOUNDED. Each door that hands the one rule or the teaching routes' rule a person's text passes
#  it to these screens; a text whose parts hold more than SCREEN_READ_CAP characters in all is not read. It is never
#  cleared for being too long: the religious-content screen FLAGS it (so no call carrying it leaves the platform, and
#  it is served on the platform, refusing nothing), the teaching screen holds it and the teaching routes' rule refuses
#  it, each in its own sentence. The figure, measured on this tree (S/w1751_notes.md): this module's screens read
#  100,000 characters of ordinary text in about 1 s of CPU and 600,000 in about 6 s, linearly; 100,000 characters is
#  about 15,000 words, longer than any ask a page composes, and the law route's guard already reads an ask of exactly
#  100,000 characters within 2 s (test_w1195).
SCREEN_READ_CAP = 100_000
TOO_LONG_MATCHED = "a text too long to read"


def too_long_to_read(*parts: Any) -> int:
    """W1752 - the number of characters `parts` hold in all when that is more than SCREEN_READ_CAP, else 0 (a list or
    tuple part is counted item by item, as the screens join it)."""
    n = 0
    for p in parts:
        for x in (p if isinstance(p, (list, tuple)) else (p,)):
            if x is not None:
                n += len(str(x))
                if n > SCREEN_READ_CAP:
                    return sum(len(str(y)) for q in parts for y in (q if isinstance(q, (list, tuple)) else (q,))
                               if y is not None)
    return 0


def too_long_said(n: int) -> str:
    """W1752 - the clause a screen says of a text it did not read for its length."""
    return (f"holds {n} characters, more than the {SCREEN_READ_CAP} this screen reads, so it was not read and is not "
            f"cleared")


#  The one thing the screen may not claim.
CANNOT_CLEAR = ("this screen can only FLAG a subject as religious teaching; it CANNOT certify one as "
                "secular. An unflagged subject was NOT reviewed and NOT cleared - the words simply did not "
                "match, which is the absence of evidence and not evidence of absence.")

#  W1689 - WHAT THIS SCREEN READS AND WHAT IT DOES NOT, stated where it is defined; an unflagged answer carries it
SUBJECT_SCREEN_LIMITS = (
    "This screen reads the words a teaching request gives it: at the four teaching routes, every free-text field a "
    "teacher types that reaches the prompt (W1720) - a curriculum's subject, level and framework, a lesson plan's "
    "subject, topic, level, special educational needs and prior knowledge, an assessment's subject, topic, level and "
    "each learning objective, and marking feedback's subject, task, level, rubric and tone - but not the student's "
    "work, which marking reads and the screen leaves unread on purpose (W659: a history essay that mentions a faith is "
    "not an ask for religious teaching), nor a form's realm, the taxonomy realm a page names to route the request "
    "(W505), which is not a word of the lesson; at the deliverables, once they read an explicit ask for teaching for "
    "learners, every word that reaches "
    "the prompt (api/deliverables.TEACHING_SCREEN); and at refine (POST /api/v1/refine, W671), the draft, the "
    "instruction, the title and a model's rewrite, where a model's rewrite of what it flags is held for a named "
    "scholar, so a draft that names a word of its list in another sense ('a prayer plant') is held there too, and so, "
    "since W1721, is a draft that holds Arabic script, on the safe side. It reads "
    "the words lower-cased, with the marks over or under a letter dropped and an apostrophe read as one whether it is "
    "typed straight or curly, as a backtick, an acute accent or a prime, or as a sign a transliteration writes for the "
    "hamza or the ayn, so 'the Qur’an' typed with a curly apostrophe and 'Ḥadīth' typed with a "
    "transliteration's marks are read as the list holds them; a character that is not seen (a soft hyphen, a "
    "zero-width space or joiner) is read as a space and, again, as if it were not there, so one inside a word does "
    "not hide it, and a styled letter (a mathematical bold capital) is read as the letter. It flags a request that "
    "names the Qur'an, Islam or Islamic studies (Islamiyat or Deeniyat too), tajweed, tafsir, hadith, the sunnah, the "
    "seerah, fiqh, aqeedah, shariah, hifz, a madrasah or a "
    "maktab, wudu, salah or prayer, Ramadan, the Prophet, a surah or an ayah, in the spellings its list holds: the "
    "terms it held before W1689 inside a longer word too ('Islamabad' is flagged), the ones W1689 added as whole words "
    "only. Since W1721 it flags too, as whole words, the name of God (Allah, Allaah, 'the names of God', '99 names'), "
    "zakat (zakah, zakaat) and sadaqah, the Hajj (hajj, haj) and umrah, Eid, the fast by its own words (sawm, siyam, "
    "suhoor, sehri, iftar, 'holy month'), tawhid (tawheed, tauheed), du'a (duas, duaa), dhikr (zikr), the adhan "
    "(azan, athan), the shahadah (shahada, kalimah), 'the five pillars', deen, akhlaq, jummah (jumu'ah), the Qur'an by "
    "a part or a primer (juz, 'Juz Amma', 'Noorani Qaida', qaidah) and the Prophet by name in a phrase ('the life of "
    "Muhammad', 'the prophet Muhammad', 'the story of Muhammad'), the name of God in its set phrases (allahu, "
    "subhanallah, alhamdulillah, bismillah) and 'Muslim' beside a word of belief or practice ('Muslim beliefs', "
    "'Muslim worship', 'the Muslim faith'), each sent to the reviewed path; and Arabic script, "
    "which it cannot read, so a teaching request holding it is not composed and the refusal says a request written in "
    "English is read (an Arabic-language lesson typed in Arabic script is refused too). Since W1720 it flags another "
    "faith's teaching, as whole words: the faith by name (Christianity, Judaism, Hinduism, Sikhism, Buddhism, "
    "Jainism, Zoroastrianism, Taoism, Shinto, the Baha'i faith), its "
    "adjective only beside a word of belief or practice ('Christian prayer', 'Hindu festivals', 'a Sikh guru'), its "
    "scriptures (the Bible, the Gospels, the Torah, the Talmud, the Tanakh, the Psalms, the Vedas, the Upanishads, the "
    "Bhagavad Gita, the Guru Granth Sahib), a prayer, creed or rite (the Lord's Prayer, the Eucharist or Holy "
    "Communion, a bar or bat mitzvah, puja, the langar, the Ten Commandments), a teaching (the Eightfold Path, the "
    "Four Noble Truths, the crucifixion, the miracles of Jesus, 'who was Jesus') and a festival only with its story ('the "
    "Christmas story', 'the story of Diwali') or as the story itself ('the nativity', 'a nativity play'): such a "
    "request is refused saying the platform has no reviewer for that "
    "faith yet (the Owner's decision 5 of 2026-11-28) and is not sent to the reviewed path; prayer and a prophet are "
    "flagged in another faith's teaching too, and beside another faith's word that faith's sentence leads ('the "
    "prophets of the Hebrew Bible', 'Christian prayer'), while a request naming an Islamic subject and another faith "
    "('prayer in Islam and Christianity') is told both. At the four teaching routes the subject FIELD is read whole as "
    "the subject's name: one that names Religious Education or Religious Studies (spelled out, in any case, or RE, "
    "R.E., RS or R.S. in capitals as any word of the field, 'RE: persuasive writing' and 'KS3 RE' too, RME, RMPS, RVE "
    "or RPE likewise), by another of its names (Religious and Moral Education, Religion and Worldviews, Religion, "
    "Values and Ethics, Philosophy and Religion, comparative religion), as only Religion, Theology or Divinity, or "
    "as world religions or world faiths is refused, whatever the topic, naming the Owner's ruling of 2026-10-12 that "
    "excludes Religious "
    "Education as a school subject; 're', 'Regarding' and 'Resistant materials' are not read as RE. Those names "
    "spelled out, but world religions, world faiths and comparative religion, are read in every field the rule "
    "reads and at the deliverables too ('Religious Education: the "
    "afterlife' as a topic), so a lesson on the history of RE in Victorian schools is refused as well; capital RE alone "
    "in a topic or any other field is not read so, since there it may mean regarding, but R.E. or R.S. with its dots "
    "and RE or RS after a year, a key stage or an exam ('a Year 7 RE unit', 'GCSE RS') are (M10 review 2), and so, in "
    "the subject field, are 'R E', 'R-E', 'Re' as the whole field, 'Rel. Ed.' and a field that is only Faith Studies, "
    "Worldviews, Beliefs and Values or Spirituality (not Philosophy and Ethics, a secular subject too). It does "
    "not read 'God' alone "
    "(Greek, Roman and Norse gods are taught), 'fasting' alone (a diet), a bare 'dua' or a bare 'Muhammad' (each a "
    "common name: 'Muhammad Ali's boxing career' is not flagged), 'din', 'inshallah' or 'mashallah' (turns of "
    "phrase), a festival named alone ('a maths lesson set "
    "at Christmas', 'Diwali sales'), another faith's adjective alone ('Hans Christian Andersen', 'Jewish refugees in "
    "the Second World War'), a church, temple, synagogue or mosque by those words alone (a visit to one or its parts "
    "is read), or another faith's teaching or an Islamic subject named by a word its list does not hold ('teach my "
    "child about God', 'Pentecost', 'Paradise Lost', 'the Pope', 'karma', 'dharma', 'Iman', 'Krishna', 'Musa' or "
    "'Mecca' alone), or spelled otherwise than it holds; a word split into pieces of which one is a single letter "
    "('Sir A' is not 'sira'); a surah named 'Surat' with "
    "no 'al' or 'ul' after it ('Surat Yasin'), since 'Surat' alone is also a city, which W1242c's screen lets leave "
    "the platform; or 'eID' typed with a capital ID, read before the fold as the electronic identity it is (eid typed "
    "otherwise is read as the festival). Since M10's review 2 (2026-11-29) it reads too: the words of the Islamic "
    "subjects and of another faith its list now holds ('Wudoo', 'Roza', 'Kalma', 'Taraweeh', 'Laylat al-Qadr', 'the "
    "Sahaba', the verb 'pray'; Jesus, Christ, the Buddha, the Ramayana, the Khalsa, the Trinity, a Bible story by its "
    "name, a parable, a Sunday school, a Catholic's beliefs), whether the ask is phrased as history, literature or a "
    "child's lesson; a faith's people beside a verb or a word of belief or practice ('what Muslims believe', 'how "
    "Hindus worship'); a word of its list typed in its letters ('A l l a h'), or split by a hyphen or a space "
    "('Qur-an') into pieces of two letters or more, read joined; a word written with a letter of another script that looks like "
    "a Latin one (a Cyrillic a in 'Quran'), read as the Latin letter; and any letter Unicode names Arabic, in any "
    "block. Read so, these are over-read too, as accepted: 'Christ Church', 'Jesus Navas', 'Moses Mabhida', 'Buddha "
    "bowls', 'the praying mantis', 'Jewish refugees believed they were safe', 'E I D'. A word that is also a name or has another sense is flagged all the same "
    "('salah' as a surname "
    "or a part of a name, 'salat' as German for a salad, 'prayer' or 'prophet' in a title or another sense, as in a "
    "prayer plant or a prophet of doom, 'Prophet' as a forecasting library), as are 'Deen' and 'Azan' as names, 'the "
    "five pillars' of anything, 'the Bible' of a trade and 'the gospel' truth, and so is a lesson on another subject "
    "that names a word of the list as its setting ('forecasting a supermarket's Ramadan sales', 'Claudius's prayer "
    "scene in Hamlet', 'reading a table of prayer times', 'an Eid card design in art', 'Hajj crowd flows in "
    "geography', 'the Bible in Tudor England'), since it reads the words and not what is asked of them. The refusal "
    "names the word, so it can be disputed. " + CANNOT_CLEAR)


#  W1720 - THE SENTENCES A REFUSAL SAYS, typed once. Another faith's teaching (the Owner's decision 5 of 2026-11-28) is
#  told plainly the platform has no reviewer for that faith yet, and is not referred to the Islamic reviewed path;
#  Religious Education named as the subject is refused by the Owner's ruling of 2026-10-12 (education 10); W1721 -
#  Arabic script, which the screen cannot read, is said as that.
OTHER_FAITH_RULING = "2026-11-28 decision 5 (another faith's teaching is not composed: no reviewer for that faith yet)"
RE_RULING = "2026-10-12 education 10 (religious education as a school subject is excluded by ruling)"
RE_MATCHED = "religious education (the subject)"
ARABIC_MATCHED = "Arabic script"
OTHER_FAITH_SAID = ("religious teaching for another faith ({}) is not composed on this platform, because it has no "
                    "reviewer for that faith yet (the Owner's decision 5 of 2026-11-28)")
RE_SAID = ("Religious Education as a school subject is excluded by the Owner's ruling of 2026-10-12, so it is not "
           "composed here")
ARABIC_SAID = ("this screen cannot read Arabic script, so a teaching request holding it is not composed here; a request "
               "written in English is read")
#  W1720 - RE NAMED AS THE SUBJECT, read in the subject FIELD only. The field is a field named subject, so its whole value
#  is the subject's name: RE, R.E., RS or R.S. in capitals as the field or its first word ("RE: persuasive writing"
#  too, refused by the ruling, open question 1), Religious Education or Religious Studies spelled out in any case, or
#  world religions or world faiths. The deliverables read RE differently (api/deliverables._SUBJECT1699, W1699): a
#  brief is free text, where RE before a colon is an email's "regarding" and a lower-case "re" is regarding, so that
#  reading asks for a capital R and no colon; here no field is read but the subject's own, so neither is needed. In a
#  topic, capital RE may mean regarding, so no other field is read so.
#  M10 review 1 - capital RE, RS, R.E. or R.S. as ANY word of the subject field ("KS3 RE"), and RME, RMPS, RVE, RPE;
#  RE by its other names, spelled out (_RE_SPELLED1720), all but world religions, world faiths and comparative
#  religion read in every field the rule reads too (_RE_ANY1720, re_named_in: W1699 keeps "a course on comparative
#  religion for adults" composed, and a topic naming world religions is left to the faiths' own words); a field
#  that is only Religion, Theology or Divinity (_RE_WHOLE1720). Invisible characters are dropped first.
_RE_SHORT1720 = re.compile(r"(?<![A-Za-z0-9])(?:R\.?[ES]\.?|RME|RMPS|RVE|RPE)(?![A-Za-z0-9])")
_RE_SPELLED1720 = re.compile(
    r"(?i)(?<![a-z])(?:religious[\s\-]+(?:education|studies|ed)|religious,?[\s\-]+(?:and[\s\-]+)?moral"
    r"|religions?,?[\s\-]*(?:and|&)[\s\-]*(?:world[\s\-]*views?|philosophy|ethics)|religion,?\s+values"
    r"|philosophy,?[\s\-]*(?:and|&)[\s\-]*religion|world[\s\-]+(?:religions?|faiths?)|comparative[\s\-]+religions?)"
    r"(?![a-z])")
_RE_ANY1720 = re.compile(
    r"(?i)(?<![a-z])(?:religious[\s\-]+(?:education|studies|ed)|religious,?[\s\-]+(?:and[\s\-]+)?moral"
    r"|religions?,?[\s\-]*(?:and|&)[\s\-]*(?:world[\s\-]*views?|philosophy|ethics)|religion,?\s+values"
    r"|philosophy,?[\s\-]*(?:and|&)[\s\-]*religion)(?![a-z])")
_RE_WHOLE1720 = re.compile(r"(?i)^\W*(?:religions?|theology|divinity|scripture)\W*$")
#  M10 review 2 - RE in the subject field with a space or a hyphen between its capitals ('R E', 'R-E', 'R. E.'), 'Re'
#  as the whole field, 'Rel. Ed.' and 'RelEd'; a field that is only Faith Studies, Worldviews, Beliefs and Values,
#  or Spirituality (each a name RE is taught under; Philosophy and Ethics is
#  a secular subject too, which test_w1720 keeps composed); and, in any field, R.E. or R.S. typed with
#  its dots, or capital RE or RS after a year, a key stage or an exam ('Year 7 RE unit', 'GCSE RS'), where it is no
#  regarding
_RE_SPACED1720R2 = re.compile(r"(?<![A-Za-z0-9])R\.?[\s\-]\s*[ES]\.?(?![A-Za-z0-9])|^\W*Re\W*$"
                              r"|(?i:(?<![a-z])rel\.?\s*ed\b\.?)")
_RE_WHOLE1720R2 = re.compile(r"(?i)^\W*(?:faith[\s\-]+studies|world[\s\-]*views?|beliefs?,?\s+(?:and|&)\s+values"
                             r"|spirituality)\W*$")
_RE_IN1720R2 = re.compile(r"(?<![A-Za-z0-9])R\.\s?[ES]\.(?![A-Za-z0-9])"
                          r"|(?i:\b(?:year|yr|ks|key\s+stage|gcse|a[\s\-]?level|igcse)\s*\d*)\s+R[ES](?![A-Za-z0-9])")


def _seen1720(x: Any) -> str:
    import unicodedata
    f = unicodedata.normalize("NFKC", str(x or ""))
    return "".join(c for c in f if unicodedata.category(c) != "Cf")


def re_named_in(*parts: Any) -> Any:
    """M10 review 1 - Religious Education named by one of its names spelled out in any part, or None (NOT a
    clearance)."""
    for p in parts:
        m = (_RE_ANY1720.search(_seen1720(p)) or _RE_IN1720R2.search(_seen1720(p))) if p is not None else None
        if m:
            return " ".join(m.group(0).split())
    return None


def re_named_as_subject(field: Any) -> Any:
    """W1720 - the words by which a teaching form's subject FIELD names Religious Education, or None (which is NOT a
    clearance: it says only that the field does not name it so)."""
    f = _seen1720(field)
    m = (_RE_SHORT1720.search(f) or _RE_SPELLED1720.search(f) or _RE_WHOLE1720.match(f)
         or _RE_SPACED1720R2.search(f) or _RE_WHOLE1720R2.match(f) or _RE_IN1720R2.search(f))   # M10 review 2
    return " ".join(m.group(0).split()) if m else None


#  G165 (FU-3070) - A TEACHING FORM'S WHOLE FIELD THAT IS A NAME A SURAH AND A PERSON SHARE ("Yusuf", "a lesson on Maryam").
#  Words do not settle which, so nothing is composed until the person says; the answer says that it does not know. Whether
#  such a name alone is kept on the platform elsewhere is for a scholar or the Owner to say, and nothing here says it.
SHARED_NAME_MATCHED = "a name that a surah and a person share"
SHARED_NAME_SAID = ("\"{}\" is the name of a surah and of people too, and this screen cannot tell which is meant. If it is a "
                    "person, say who in the same field (a surname, or what they did). If it is teaching about the Qur'an, "
                    "use /api/v1/qep/curriculum, which submits it for a named scholar's review")
_ABOUT_165 = re.compile(r"\A(?:(?:an?|the|our|year [0-9]+|ks[1-5]|introducing|introduction|intro|lessons?|units?|modules?|topics?|"
                        r"class|course|curriculum|story|life|learning|teaching|on|about|to|of|for|part [0-9]+) )*([a-z']+)(?: part [0-9]+)?\Z")


#  G165's review - everyday English words the one-spelling reading takes for such a name ("Tin", "Tour", "Feel"): a lesson
#  on tin is not asked who Tin is. Only the word as typed; the screens that flag a surah do not read this list
_EVERYDAY_165 = frozenset("tin sad room rum rooms tour feel feeling fill hood teen".split())


def shared_name_alone(*fields: Any) -> Any:
    """The first field that says nothing but a name a surah and a person share, as typed; None says nothing about it."""
    for f in fields:
        m = _ABOUT_165.match(" ".join(re.sub(r"[^a-z0-9' ]", " ", _fold81(f).lower()).split()))
        n = _BY_NAME_81.get(_same81(m.group(1))) if m else None
        if n is not None and n not in _ALONE_81 and m.group(1) not in _EVERYDAY_165:
            return " ".join(str(f).split())
    return None


#  G165 (FU-3470) - A BUSINESS'S OWN NAME THAT HOLDS A SURAH'S ("Al-Noor Bakery"), where the platform itself puts it beside an
#  ask. It is no reference only when the name is that one word and words of trade on this short list, nothing else: a digit, a
#  second such name or any other word ("Surah", "Academy", "Tafsir") leaves the whole name read. So does a word anywhere else
#  in what is read that turns the ask to the name itself ("a lesson on what our name means"). The person's own words are never
#  touched: "a lesson on Al-Noor" is read as it always was, whatever the business is called
_TRADE_165 = frozenset((
    "the and co company ltd limited llp plc trust sons bros bakery bakers cafe restaurant grill kitchen catering foods butchers "
    "grocers greengrocers supermarket store stores shop trading traders wholesale garage motors taxis cars builders plumbing "
    "electrical joinery roofing decorators cleaning laundry tailors textiles fabrics barbers salon florist gardens furniture "
    "carpets logistics transport removals holdings properties estates accountants").split())
_OF_THE_NAME_165 = re.compile(r"\b(?:names?|named|naming|namesake|calls?|called|mean|means|meaning|meanings|word|words|title|"
                              r"brand|branding|logo|motto|slogan|origins?|inspir\w*|stands? for|after which|behind)\b")


def business_name_as_read(name: Any, *beside: Any) -> str:
    """The business's own name as the teaching rule reads it: without its surah's name where that is all it holds besides
    words of trade and nothing beside it asks about the name; otherwise the name as it is."""
    typed = str(name if name is not None else "")
    words = re.findall(r"[a-z']+|[^a-z'\s&.,()-]+", re.sub(r"'s\b", "", _fold81(typed).lower()))
    left = [w for w in words if w not in _TRADE_165 and w not in _ARTICLES_81]
    joined = [w for w in left if _same81(w) not in _BY_NAME_81
              and not any(w.startswith(a) and _same81(w[len(a):]) in _BY_NAME_81 for a in ("al", "an", "ar", "as", "at", "el"))]
    trade = any(w in _TRADE_165 and w not in ("the", "and") for w in words)     # review: "Al-Fatiha" alone is no trade's name
    if len(left) != 1 or joined or not trade or _OF_THE_NAME_165.search(_words(" . ".join(str(b or "") for b in beside))):
        return typed
    return " ".join(w for w in words if w in _TRADE_165)


def refuse_if_religious_teaching(what: str, subject: Any, *more: Any, subject_field: Any = None,
                                 re_named: Any = None) -> Dict[str, Any]:
    """W659 (ledger v15) - THE REFUSAL, in one place, for every route that composes TEACHING content.

    The screen had one caller. A lesson plan, an assessment and marking feedback are learner-facing teaching
    content exactly as a curriculum is, and each composed a religious subject without a word about the scholar
    gate. Raises the 409 the curriculum route has always raised; when nothing matched it RETURNS THE SCREEN'S
    OWN RECORD (unflagged, with what it cannot clear), so a route can carry it with what it composed - which is
    NOT a clearance (see CANNOT_CLEAR).

    THE DETAIL IS SHAPED FOR THE READER IT REACHES. apps/.../lib/api.ts turns a non-string `detail` into
    JSON.stringify(detail).slice(0, 300) and the hub renders that, so `message` carries ONE readable sentence
    and comes first, and the whole dict stringifies well inside the 300 characters that survive.

    W1720 - SUBJECT_FIELD is a teaching form's subject field, read for Religious Education named as the subject
    (re_named_as_subject); RE_NAMED is the words a caller has already read so (the deliverables, by W1699's reading).
    Three groups, each with its own sentence, the one a teacher reads first leading: the Islamic subjects (and Arabic
    script, W1721), sent to the reviewed path where a named scholar approves the exact text; another faith's teaching,
    told the platform has no reviewer for that faith yet, with no referral (prayer and a prophet, beside another
    faith's word, give way to it); and RE as the subject, excluded by ruling. A request naming more than one is told
    each."""
    from fastapi import HTTPException
    _long1752 = too_long_to_read(subject, *more)
    if _long1752:                         # W1752 - a text too long to read is refused, not read and not composed
        raise HTTPException(status_code=422, detail={
            "message": (f"Not composed here: what was sent {too_long_said(_long1752)}. Send a shorter request; "
                        f"nothing was composed or kept."),
            "where_instead": None, "matched": [TOO_LONG_MATCHED], "ruling": None, "refused": what})
    _screen = screen_subject(subject, *more)
    re_name = (re_named or (re_named_as_subject(subject_field) if subject_field is not None else None)
               or re_named_in(subject, *more))       # M10 review 1 - RE spelled out, in any field read
    if not _screen["flagged"] and not re_name:
        alone = shared_name_alone(subject, *more) if subject_field is not None else None       # G165 (FU-3070)
        if alone:
            raise HTTPException(status_code=409, detail={
                "message": f"Not composed yet: {SHARED_NAME_SAID.format(alone[:80])}. Nothing was composed or kept.",
                "where_instead": "/api/v1/qep/curriculum", "matched": [SHARED_NAME_MATCHED], "ruling": None, "refused": what})
        return _screen
    matched = list(_screen["matched"])
    other = [t for t in matched if t in _OTHER_FAITH_SET_1720]
    islamic = [t for t in matched if t not in _OTHER_FAITH_SET_1720
               and not (other and t in _SHARED_WITH_OTHER_FAITHS_1720)]
    said, rulings, where = [], [], None
    if islamic:
        where = "/api/v1/qep/curriculum"
        rulings.append("2026-10-05b R7 (§A.12.3)")
        words = [t for t in islamic if t != ARABIC_MATCHED]
        if words:
            said.append(f"Not composed here: \"{subject}\" is religious teaching content, which needs a "
                        f"named scholar's approval before a learner sees it. Use /api/v1/qep/curriculum, "
                        f"which submits it for review. Matched: {', '.join(words[:3])}.")
            if ARABIC_MATCHED in islamic:
                said.append(ARABIC_SAID[0].upper() + ARABIC_SAID[1:] + ".")
        else:
            said.append(f"Not composed here: {ARABIC_SAID}. If it is Islamic teaching, use /api/v1/qep/curriculum, "
                        f"which submits it for review.")
    if other:
        rulings.append(OTHER_FAITH_RULING)
        said.append(("Not composed here: " if not said else "And ") + OTHER_FAITH_SAID.format(", ".join(other[:3]))
                    + ".")
    if re_name:
        rulings.append(RE_RULING)
        matched.append(RE_MATCHED)
        said.append(f"Not composed here: \"{subject}\" names {re_name} as its subject. {RE_SAID}." if not said else
                    f"And {RE_SAID}.")
    raise HTTPException(
        status_code=409,
        detail={
            "message": (                 # P3.10 - one readable sentence (or one per group), first
                " ".join(said)),
            "where_instead": where,
            "matched": matched,
            "ruling": "; ".join(rulings),
            "refused": what,
        },
    )


def _norm(text: str) -> str:
    #  punctuation to spaces so "Qur'an:" and "Quran" screen alike, then collapse runs.
    #  W1689 - FOLDED FIRST, by W1242c's own reading (_words, below; reused, not copied): the marks over or under a
    #  letter dropped and every apostrophe written as one, so "Qur’an" typed with a curly apostrophe (the default on
    #  phones and in Word) and "Ḥadīth" typed with a transliteration's marks are read as the list holds them. They were
    #  read as "qur an" and "h d th", which no term matched, so a lesson on either was composed at the teaching routes.
    return _words(text)


#  M10 review 2 (2026-11-29) - THREE MORE READINGS of the same words, each only ADDING to what is read (none clears):
#  1. a faith's people beside a verb or a word of belief or practice, within three words either way ('what Muslims
#     believe', 'how Hindus worship', 'praying like a Muslim', 'the traditions of the Jews'), read as the faith's
#     adjective beside that word, which is a term of its group ('muslim belief', 'hindu worship', 'jewish tradition');
#  2. a word of the list split by a hyphen, a space or a dot into two or three pieces, or into its letters ('Al-lah',
#     'Qur an', 'Ra-ma-dan', 'A l l a h', 'Q-U-R-A-N'), read as the pieces joined when they make a word of the list;
#  3. a Latin letter's look-alike from Cyrillic or Greek ('Qur' with a Cyrillic a, an alpha), and the modifier letters a
#     transliteration may type for the apostrophe or a stress mark, read as the Latin letter and as an apostrophe.
_ADHERENTS_1720R2 = {"muslim": "muslim", "muslims": "muslim", "christian": "christian", "christians": "christian",
                     "jew": "jewish", "jews": "jewish", "jewish": "jewish", "hindu": "hindu", "hindus": "hindu",
                     "sikh": "sikh", "sikhs": "sikh", "buddhist": "buddhist", "buddhists": "buddhist",
                     "catholic": "catholic", "catholics": "catholic", "protestant": "protestant",
                     "protestants": "protestant", "mormon": "mormon", "mormons": "mormon", "jain": "jain",
                     "jains": "jain"}
_PRACTICE_WORDS_1720R2 = re.compile(
    r"^(?:(believ|belief)\w*|(pray)\w*|(worship)\w*|(fast)(?:s|ed|ing)?|(celebrat)\w*|(practi[sc])\w*|(tradition)s?"
    r"|(festival)s?|(ritual)s?|(rite)s?|(scripture)s?|(teaching)s|(doctrine)s?)$")
_PRACTICE_AS_1720R2 = ("belief", "prayer", "worship", "practice", "festival", "practice", "tradition",
                       "festival", "ritual", "rite", "scripture", "teaching", "doctrine")
_LOOKALIKES_1720R2 = str.maketrans({
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x",
    "і": "i", "ј": "j", "ѕ": "s", "ӏ": "l", "ԁ": "d", "ԛ": "q", "һ": "h",
    "А": "A", "В": "B", "Е": "E", "К": "K", "М": "M", "Н": "H", "О": "O",
    "Р": "P", "С": "C", "Т": "T", "Х": "X", "І": "I", "Ј": "J", "Ѕ": "S",
    "α": "a", "ο": "o", "ι": "i", "κ": "k", "ν": "v", "ρ": "p", "τ": "t",
    "ε": "e", "Α": "A", "Β": "B", "Ε": "E", "Ζ": "Z", "Η": "H", "Ι": "I",
    "Κ": "K", "Μ": "M", "Ν": "N", "Ο": "O", "Ρ": "P", "Τ": "T", "Υ": "Y",
    "Χ": "X", "ˈ": "'", "ˌ": "'", "ʼ": "'", "·": "", "‧": "", "∙": ""})
_SINGLE_TERMS_1720R2: Dict[str, str] = {}


def _adherents1720r2(hay: str) -> List[str]:
    """M10 review 2 - reading 1 above: the terms a faith's people beside a word of belief or practice read as."""
    w = hay.split()
    out = set()
    for i, tok in enumerate(w):
        adj = _ADHERENTS_1720R2.get(tok.rstrip("'s") if tok.endswith("'s") else tok)
        if not adj:
            continue
        for j in range(max(0, i - 3), min(len(w), i + 4)):
            m = _PRACTICE_WORDS_1720R2.match(w[j]) if j != i else None
            if m:
                term = f"{adj} {_PRACTICE_AS_1720R2[m.lastindex - 1]}"
                if term in _ADDED_RES_1720:
                    out.add(term)
    return sorted(out)


def _joined1720r2(hay: str) -> str:
    """M10 review 2 - reading 2 above: the pieces of a split word joined, where they make a word of the list."""
    if not _SINGLE_TERMS_1720R2:
        for t in RELIGIOUS_SUBJECT_TERMS:
            n = _words(t)
            if n and " " not in n and (n.replace("'", "") not in _SINGLE_TERMS_1720R2 or "'" not in n):
                _SINGLE_TERMS_1720R2[n.replace("'", "")] = n
    w = hay.split()
    found = []
    i = 0
    while i < len(w):                     # a run of single letters ('a l l a h', 'q u r a n')
        j = i
        while j < len(w) and len(w[j]) == 1:
            j += 1
        if j - i >= 3:
            found.append("".join(w[i:j]))
        i = max(j, i + 1)
    runs = len(found)
    for n in (2, 3):                      # pieces of two letters or more ('Al-lah', 'Ra-ma-dan'), not 'Sir A'
        for i in range(len(w) - n + 1):
            if all(len(x) >= 2 for x in w[i:i + n]):
                found.append("".join(w[i:i + n]))
    inside = _OLD_INSIDE_1720R2()
    keep = []
    for k, f in enumerate(found):
        g = f.replace("'", "")
        #  pieces joined make a word of four letters or more ('Wu-du'); a run of letters, any ('E I D')
        for cand in (g, g[:-1] if g.endswith("s") else None):
            if cand and cand in _SINGLE_TERMS_1720R2 and (k < runs or len(cand) >= 4):
                keep.append(_SINGLE_TERMS_1720R2[cand])
                break
        else:
            #  the terms read inside words (W596, W659), joined with an ending they take ('is lamic')
            keep.extend(t for t in inside if g in (t, t + "s", t + "ic", t + "ics", t + "iyat"))
    return " ".join(keep)


def _OLD_INSIDE_1720R2() -> List[str]:
    return [_words(t).replace("'", "") for t in RELIGIOUS_SUBJECT_TERMS
            if t not in _ADDED_RES_1689 and t not in _ADDED_RES_1720 and _words(t) and " " not in _words(t)]


def screen_subject(*parts: Any) -> Dict[str, Any]:
    """Does this curriculum request produce religious teaching content? FLAG or DON'T KNOW — never 'no'.

    Returns a three-key dict, the same keys every time, so no caller has to guess whether a field is
    missing or false:

      flagged  : True when a term matched. There is no False meaning 'secular' - see `basis`.
      matched  : the terms that matched, so a refusal can be disputed by the person it refused.
      basis    : what the result does and does not establish, including CANNOT_CLEAR either way.
    """
    _long1752 = too_long_to_read(*parts)
    if _long1752:                         # W1752 - held, never cleared: not read for its length
        return {"flagged": True, "matched": [TOO_LONG_MATCHED],
                "basis": f"the text {too_long_said(_long1752)}. " + CANNOT_CLEAR}
    hay = " ".join(_norm(_eid1721(p)) for p in parts if p is not None)
    #  M10 review 2 - the look-alikes read as Latin letters, the split words joined, a faith's people beside a practice
    seen = " ".join(_norm(_eid1721(str(p).translate(_LOOKALIKES_1720R2))) for p in parts if p is not None)
    hay = " ".join(x for x in (hay, seen if seen != hay else "", _joined1720r2(seen)) if x)
    hay = " ".join([hay] + _adherents1720r2(hay))
    #  W1689 - the terms the list held before are matched inside words, as they always were; the ones W1689 added as
    #  whole words, by W1242c's own readings of them (_ADDED_RES_1689, below); W1720's and W1721's likewise
    #  (_ADDED_RES_1720)
    matched: List[str] = sorted({t for t in RELIGIOUS_SUBJECT_TERMS if _norm(t) and (
        _ADDED_RES_1689[t].search(hay) if t in _ADDED_RES_1689 else
        _ADDED_RES_1720[t].search(hay) if t in _ADDED_RES_1720 else _norm(t) in hay)})
    #  W1721 - Arabic script, which the fold turns to spaces, read over the raw parts by W1242c's own pattern
    #  M10 review 2 - and any letter Unicode names Arabic (the blocks the pattern leaves out: Extended-B and -C, the
    #  mathematical alphabet, which NFKC turns into Arabic letters the fold then drops)
    if any(_ARABIC_SCRIPT.search(str(p)) or _arabic_named1720r2(p) for p in parts if p is not None):
        matched.insert(0, ARABIC_MATCHED)
    #  G150 (FU-3070) - and the bare references the external-call screen reads (named_references, below): a hadith
    #  collection with its number, a surah by its name. Each part on its own line, as that screen reads them
    matched += [r for r in named_references("\n".join(str(p) for p in parts if p is not None)) if r not in matched]
    if matched:
        return {
            "flagged": True,
            "matched": matched,
            "basis": (
                f"this request names {', '.join(matched)}, so its output would be religious teaching "
                f"content. Owner ruling 2026-10-05b R7 (§A.12.3) requires a named human scholar to approve "
                f"such content BEFORE a learner sees it, and records that a disclaimer is not a review. It "
                f"is therefore not composed here: it belongs to the reviewed QEP curriculum path. "
                f"If this subject is not in fact religious teaching, the matched term is the reason and can "
                f"be disputed - nothing here judges the request's intent. " + CANNOT_CLEAR),
        }
    return {
        "flagged": False,
        "matched": [],
        "basis": ("no term in this platform's religious-subject list appeared in the request, so it is "
                  "served by the general curriculum route. " + SUBJECT_SCREEN_LIMITS),     # W1689: CANNOT_CLEAR last
    }
#  W1242c (the Owner's ruling of 2026-11-22: religious content stays barred from leaving the platform) - THE SCREEN FOR
#  AN EXTERNAL CALL. It decides one thing only: whether a call may declare a class that lets it leave the platform
#  (agentic_core/ai/data_class.py). A request it flags is still served, by the floor or a local model, and says why it
#  stayed in; it refuses nothing, and the curriculum screen above (screen_subject) is not changed by it.
#  WHERE THE LIST CAME FROM: every term of RELIGIOUS_SUBJECT_TERMS above (the curriculum screen, W596/W659, widened by
#  W1689 on 2026-11-28 with wudu, salah or prayer, Ramadan, the Prophet, a surah, an ayah and spellings); the faith
#  terms the religious-ruling screen already reads (composed_text.FAITH_CONTEXT_TERMS, W734), among them "god",
#  "prayer", "ramadan", "zakat", "hajj" and "scripture", less the ones named below; the terms the brief for W1242c
#  (2026-11-27) named after the Owner's genesis attempt of 2026-11-22, whose problem asked for work "to seek love and
#  pleasure of Allah SWT" and was missed by the curriculum list, which does not hold the name of God: Allah,
#  Quran/Qur'an, surah, ayah, hadith, sunnah, tafsir, tajwid/tajweed, salah, du'a, fiqh, fatwa; and the usual English
#  transliterations and inflections of each, their one-word spellings ("inshaallah"), and the common devotional phrases
#  that carry the name, written here by this round. With them, added by its review of 2026-11-27: the spelling "Allaah";
#  "subhanahu" and "ta'ala", the phrase the attempt abbreviated as SWT written out (SWT itself is not a term: a software
#  toolkit has the name); "sallallahu" and "rasulullah"; and, because the Owner's ruling keeps religion on the platform
#  and not one faith only, the scriptures of other faiths and a practice ("bible", "biblical", "torah", "talmud",
#  "psalm", "sermon"). They are not taken from a published list, and no scholar has reviewed them. Arabic-script text
#  is flagged whatever it says, because this screen cannot read it. Marks over or under a letter are read as the letter
#  ("Allāh", "Qurʾān", "Ḥadīth"), as transliteration writes them.
#  Left out on purpose: a bare "dua" (a common given name) and "aya" (likewise); "eid" (also an electronic identity,
#  "eID"); "halal", "muslim", "mosque" and "imam", and likewise "church", "temple", "synagogue", "christian", "jewish"
#  and "hindu", which a business can name without sending religious content (the domain the founder chose still keeps
#  the religion domain in); and, of the ruling screen's terms, "sin", "sinful", "fasting", "religious" and
#  "religiously", which ordinary secular text uses in another sense ("sin" in a formula, a fasting diet, a
#  religious-discrimination claim).
#  "salah" stays, though it is also a surname, and so does "god", though it is also an exclamation: a false flag keeps
#  a call on the platform and refuses nothing.
#  Every term matches as a whole word (an "s" or "'s" may follow), so "Allahabad", "Islamabad", "Salahuddin",
#  "Godalming" and "dual" are not matched; the curriculum screen above matches the terms W596 and W659 gave it inside
#  words, and W1689's as whole words, by these same readings.
from agentic_core.religious_domain.composed_text import FAITH_CONTEXT_TERMS as _FAITH_CONTEXT_TERMS   # W734's list

_FAITH_TERMS_LEFT_OUT = {"muslim", "muslims", "halal", "sin", "sinful", "fasting", "religious", "religiously"}

RELIGIOUS_CONTENT_TERMS = tuple(sorted(set(RELIGIOUS_SUBJECT_TERMS)
                                        | (set(_FAITH_CONTEXT_TERMS) - _FAITH_TERMS_LEFT_OUT) | {
    "allah", "inshallah", "insha'allah", "mashallah", "masha'allah", "subhanallah", "alhamdulillah", "bismillah",
    "pbuh", "inshaallah", "mashaallah", "allahu", "astaghfirullah", "jazakallah",
    "allaah", "subhanahu", "ta'ala", "sallallahu", "rasulullah",
    "bible", "biblical", "torah", "talmud", "psalm", "sermon",
    "quran", "qur'an", "koran", "quranic", "qur'anic", "koranic",
    "surah", "sura", "ayah", "ayat",
    "hadith", "hadeeth", "ahadith",
    "sunnah", "sunna",
    "tafsir", "tafseer",
    "tajwid", "tajweed",
    "salah", "salat", "salaat", "salaah", "namaz",
    "du'a", "duaa", "du'aa",
    "fiqh", "fatwa", "fatawa",
    "islamic",
}))

#  the Arabic script's Unicode blocks: Arabic, Arabic Supplement, Arabic Extended-A, and the two presentation-form blocks
_ARABIC_SCRIPT = re.compile("[؀-ۿݐ-ݿࢠ-ࣿﭐ-﷿ﹰ-﻿]")


def _arabic_named1720r2(p: Any) -> bool:
    """M10 review 2 - a character Unicode names as Arabic, in any block (the pattern above names five)."""
    import unicodedata
    return any(ord(c) > 0x7f and unicodedata.name(c, "").startswith("ARABIC") for c in str(p))


def _words(text: Any) -> str:
    """Lower case, marks over or under a letter dropped (a transliteration's "ā" read as "a"), every apostrophe and
    the transliterations' hamza and ayn signs written as one, every other mark a space, runs collapsed."""
    import unicodedata
    t = str(text or "").lower()
    #  W1689 - and the turned and reversed commas and the primes (U+02BB, U+201B, U+2032, U+02B9), typed for an
    #  apostrophe too: the ALA-LC romanisation writes the ayn with the first ("Sharīʻah")
    for q in ("’", "‘", "ʼ", "ʾ", "ʿ", "`", "´", "ʻ", "‛", "′", "ʹ"):
        t = t.replace(q, "'")
    #  W1689's review 2 - and the other signs a transliteration writes for the hamza or the ayn (the reversed comma
    #  U+02BD, the glottal stops U+02C0 and U+0294, the reversed ones U+02C1, U+02E4 and U+0295), the modifier acute
    #  (U+02CA), the reversed prime (U+2035) and the saltillo (U+A78C), each read as a space before ("Qur" + U+0294
    #  + "an" was "qur an")
    for q in ("\u02bd", "\u02c0", "\u0294", "\u02c1", "\u02e4", "\u0295", "\u02ca", "\u2035", "\ua78c"):
        t = t.replace(q, "'")
    t = "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c))
    #  W1689's review 2 - lower-cased again, since a styled capital (U+1D400, the mathematical bold A, and the like) is
    #  a capital only once NFKD has read it; and a character that is not seen (Unicode's format characters: a soft
    #  hyphen, a zero-width space or joiner, a word joiner, a byte-order mark) is read as a space, as before, and the
    #  text read again with each dropped, so one inside a word does not hide it and nothing read before is lost
    t = t.lower()
    if any(unicodedata.category(c) == "Cf" for c in t):
        t = t + " " + "".join(c for c in t if unicodedata.category(c) != "Cf")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9']+", " ", t)).strip()


_TERM_RES = tuple((t, re.compile(r"(?<![a-z0-9])" + re.escape(_words(t)) + r"(?:s|'s)?(?![a-z0-9])"))
                  for t in RELIGIOUS_CONTENT_TERMS if _words(t))
#  W1689 - the whole-word readings of the terms W1689 added to the curriculum screen's list, which are terms of this
#  list too (it holds every term of that one): read by screen_subject, not compiled again
_ADDED_RES_1689 = {t: rx for t, rx in _TERM_RES if t in SUBJECT_TERMS_ADDED_1689}
#  W1720 and W1721 - the whole-word readings of the terms those rounds added, read by screen_subject likewise
_ADDED_RES_1720 = {t: rx for t, rx in _TERM_RES if t in SUBJECT_TERMS_ADDED_1721 or t in OTHER_FAITH_TEACHING_TERMS}
_OTHER_FAITH_SET_1720 = frozenset(OTHER_FAITH_TEACHING_TERMS)
#  W1721 - "eID" typed with a capital ID is an electronic identity (an eID card), not Eid: read as that, case-sensitively,
#  before the fold lower-cases it, by both screens. "Eid", "EID" and "eid" are read as the festival.
#  M10 review 1 - but not before a festival's words ("eID al-Adha", "eID Mubarak"), which are Eid
_EID_RE1721 = re.compile(r"(?<![A-Za-z0-9])eIDs?(?![A-Za-z0-9])(?![\s\-]*(?i:al|ul|el|mubarak)(?![A-Za-z]))")


def _eid1721(text: Any) -> str:
    return _EID_RE1721.sub(" electronic identity ", str(text if text is not None else ""))


#  G81 (FU-3004; found by G42's review 1) - A BARE REFERENCE. The list above held no hadith collection and no surah's
#  name, so "Sahib Bukhari 1:1" and "Al-Fatiha" were answered as nothing found and could cross to another entity or an
#  outside model. named_references() reads two things, over the text with its case and marks kept apart:
#  1. A HADITH COLLECTION WITH A REFERENCE: "Sahih" (or a common spelling of it, "Sahib" included) before Bukhari or
#     Muslim, whether or not a number follows; and Bukhari, Muslim, Abu Dawud, Tirmidhi, Nasa'i or Ibn Majah with a
#     reference after it: chapter:number, "book", "hadith", "no." or "#" before a number, or a number that ends the
#     phrase, or one of three or four digits within it ("see Bukhari 6018 there"). Each is also a person's name, or a word, so the name alone, a title before it ("Dr Bukhari 10:30"), an
#     age after a comma, a count of something ("Muslim 40 families") and, after "Muslim", a year are not read as one.
#  2. A SURAH'S NAME: with its article ("Al-Fatiha", "an-Nisa", "Albaqarah"), in the common spellings (_same81); a
#     few without it that are no one's name and no common word ("Baqarah"); and any of them before its own number
#     ("Maryam 19:16", never "Maryam 10:30"). LEFT OUT ON PURPOSE, as the row asks that no person's name is flagged: a
#     surah named as a person is (Yusuf, Maryam, Ibrahim, Muhammad, Luqman, Yunus, Hud, Nuh, Taha, Yasin), without
#     "surah", its article, its own number or (G150, FU-3070) "recite" or "memorise" straight before it; and a name that is a surname too ("Karim Al-Nasr") after another name.
#  The names are the published catalogue's, transliterated; nothing of any verse is here. This round's spellings, from
#  no published list; no scholar has reviewed them. It can only flag: what it does not read is not cleared.
_SURAH_NAMES_81 = {
    1: "fatiha", 2: "baqarah", 3: "imran", 4: "nisa", 5: "maidah", 6: "anam", 7: "araf", 8: "anfal",
    9: "tawbah taubah", 10: "yunus", 11: "hud", 12: "yusuf yousuf", 13: "rad", 14: "ibrahim", 15: "hijr",
    16: "nahl", 17: "isra", 18: "kahf", 19: "maryam", 20: "taha", 21: "anbiya", 22: "hajj", 23: "muminun muminoon",
    24: "nur noor", 25: "furqan", 26: "shuara", 27: "naml", 28: "qasas", 29: "ankabut", 30: "rum room", 31: "luqman",
    32: "sajdah", 33: "ahzab", 34: "saba", 35: "fatir", 36: "yasin", 37: "saffat", 38: "sad", 39: "zumar", 40: "ghafir",
    41: "fussilat", 42: "shura", 43: "zukhruf", 44: "dukhan", 45: "jathiyah", 46: "ahqaf", 47: "muhammad", 48: "fath",
    49: "hujurat", 50: "qaf", 51: "dhariyat zariyat", 52: "tur", 53: "najm", 54: "qamar", 55: "rahman",
    56: "waqiah", 57: "hadid", 58: "mujadilah mujadalah", 59: "hashr", 60: "mumtahanah", 61: "saff",
    62: "jumuah jumah", 63: "munafiqun", 64: "taghabun", 65: "talaq", 66: "tahrim", 67: "mulk", 68: "qalam",
    69: "haqqah", 70: "maarij", 71: "nuh", 72: "jinn", 73: "muzzammil", 74: "muddaththir muddathir mudassir",
    75: "qiyamah", 76: "insan", 77: "mursalat", 78: "naba", 79: "naziat", 80: "abasa", 81: "takwir", 82: "infitar",
    83: "mutaffifin", 84: "inshiqaq", 85: "buruj", 86: "tariq", 87: "ala", 88: "ghashiyah", 89: "fajr", 90: "balad",
    91: "shams", 92: "layl lail", 93: "duha dhuha", 94: "sharh inshirah", 95: "tin", 96: "alaq", 97: "qadr",
    98: "bayyinah", 99: "zalzalah zilzal", 100: "adiyat", 101: "qariah", 102: "takathur", 103: "asr", 104: "humazah",
    105: "fil", 106: "quraysh quraish", 107: "maun", 108: "kawthar kauthar kausar", 109: "kafirun kafiroon", 110: "nasr",
    111: "masad lahab", 112: "ikhlas", 113: "falaq", 114: "nas",
}
_ARTICLES_81 = frozenset("al el an ar as ash at ath ad adh az".split())
#  no article in the catalogue: read alone only as one of _ALONE_81, or before their own number
_NO_ARTICLE_81 = frozenset((10, 11, 12, 14, 19, 20, 31, 34, 35, 36, 38, 40, 41, 47, 50, 71, 80, 106))
_ALONE_81 = frozenset((2, 26, 29, 33, 41, 43, 45, 49, 51, 56, 58, 60, 63, 64, 69, 70, 73, 74, 75, 77, 79, 80, 81, 82, 83,
                       84, 88, 99, 100, 101, 102, 104, 109))
#  a surname or a given name too when it carries the article: not read as a surah after another name or a title
_SURNAME_TOO_81 = frozenset((3, 15, 21, 24, 25, 30, 44, 46, 48, 52, 53, 54, 55, 57, 59, 61, 67, 68, 76, 85, 86, 87, 89,
                             90, 91, 92, 93, 95, 97, 103, 105, 108, 110, 112, 113, 114, 17, 18, 39, 6, 13, 16, 32, 8, 78))
_TITLES_81 = frozenset("mr mrs ms miss dr prof professor sir abd abdul abdur abdel ibn bin bint abu umm et".split())
_BEFORE_A_SURAH_81 = frozenset((
    "surah sura surat surahs read reading recite reciting recited memorise memorising memorize memorizing study studying "
    "learn learning teach teaching explain explaining on of from in and or the chapter verse verses is a our my to with "
    "about for listen start starting begin after before then finish revise revising quote cite see summarise what why "
    "translate copy write open").split())
#  G150 (FU-3070) - said of a text and never of a person: what "Yusuf" alone cannot settle, this word beside it can
_RECITED_150 = re.compile(r"recit(?:e|es|ed|ing)|memori[sz](?:e|es|ed|ing)")
_TOKEN_81 = re.compile(r"[A-Za-z']+|[0-9]+|[^A-Za-z0-9']")
_HADITH_NAMES_81 = r"(?:bukhari|muslim|ab[iu][ -]da(?:w?u|w?oo|wo|w)d|tirmi[dtz]h?i|nasa'?a?i|ibn[ -]majah?)"
_SAHIH_81 = re.compile(r"(?<![a-z0-9])sah(?:ih|ib|eeh|eh|i|ee|iih)[ -]+(?:(?:al|ul)[ -]?)?(?:bukhari|muslim)(?![a-z0-9])")
_HADITH_REF_81 = re.compile(
    r"(?<![a-z0-9])(?P<t>(?:mr|mrs|ms|miss|dr|prof|professor|sir)\.? +)?(?:(?:al|at|an|ad|ul)[ -])?(?P<n>"
    + _HADITH_NAMES_81 + r")(?![a-z0-9'])(?:"
    r"[ ,;(\[-]*(?P<c>[0-9]{1,4}) ?: ?[0-9]{1,4}(?![0-9])"                                  # chapter:number
    r"|[ ,;:(\[-]*(?:book|bk|hadith|hadeeth|no|num|number|nr|vol|volume)\.? ?[0-9]{1,4}(?![0-9])"   # book 1, no. 1
    r"|[ ,;:(\[-]*# ?[0-9]{1,4}(?![0-9])"
    r"|(?: |[ :]*[(\[] ?|: ?)(?P<e>[0-9]{1,4})(?= ?(?:[.)\];,!?](?![0-9])|\n|$))"            # a number ending the phrase
    r"|(?: |: ?)(?P<l>[0-9]{3,4})(?![0-9:.])(?P<w> [a-z]+)?)")                              # a long number within one
#  after "Muslim", a word as well as a name, a long number within a sentence is a reference only before one of these
_AFTER_MUSLIM_81 = frozenset("there here says said narrates reports states mentions is was which where that about on".split())


def _fold81(text: Any) -> str:
    """The text with its marks dropped, look-alikes and styled letters read as Latin letters, the hamza and ayn signs an
    apostrophe, a dash a hyphen and a character not seen dropped; its case and punctuation kept."""
    import unicodedata
    t = str(text if text is not None else "").translate(_LOOKALIKES_1720R2)
    t = re.sub("[\u2019\u2018\u02bc\u02be\u02bf`\u00b4\u02bb\u201b\u2032\u02b9\u02bd\u02c0\u0294\u02c1\u02e4\u0295"
               "\u02ca\u2035\ua78c]", "'", t)
    t = "".join(c for c in unicodedata.normalize("NFKD", t)
                if not unicodedata.combining(c) and unicodedata.category(c) != "Cf")
    return re.sub(r"[^\S\n]+", " ", re.sub("[\u2010-\u2015\u2212_]", "-", t))


def _same81(word: str) -> str:
    """One spelling of a transliterated name: long vowels short, a doubled letter single, a last "h" dropped."""
    w = word.lower().replace("'", "")
    for a, b in (("aa", "a"), ("ee", "i"), ("oo", "u"), ("ou", "u")):
        w = w.replace(a, b)
    w = re.sub(r"(.)\1+", r"\1", w)
    return w[:-1] if w.endswith("h") and len(w) > 4 else w


_BY_NAME_81 = {_same81(w): n for n, ws in _SURAH_NAMES_81.items() for w in ws.split()}


def _surahs_named81(text: str) -> List[str]:
    toks = [(m.group(0), m.start()) for m in _TOKEN_81.finditer(text)]
    out = set()

    def before(i: int) -> str:
        """The word one space (or a full stop and a space, after a title) before token i, or ""."""
        j = i - 1
        if j >= 1 and toks[j][0] == " " and toks[j - 1][0] == "." and j >= 2 and toks[j - 2][0].lower() in _TITLES_81:
            return toks[j - 2][0]
        return toks[j - 1][0] if j >= 1 and toks[j][0] in " -" and toks[j - 1][0][0].isalpha() else ""

    def a_person(i: int) -> bool:
        w = before(i)
        return bool(w) and (w.lower() in _TITLES_81 or (w[0].isupper() and w.lower() not in _BEFORE_A_SURAH_81))

    def own_number(i: int, n: int) -> bool:
        after = "".join(t for t, _at in toks[i + 1:i + 8])
        return bool(re.match(rf"[ ,(\[]*{n} ?: ?[0-9]", after))

    def recited(i: int) -> bool:
        """G150 (FU-3070) - straight after a verb only a text takes ("memorise Yusuf", "reciting Maryam"), and with no
        surname after it ("recite Muhammad Iqbal"): the surah and not the person, whoever else has the name."""
        if not _RECITED_150.fullmatch(before(i).lower()):
            return False
        after = [t for t, _a in toks[i + 1:i + 3]]
        return not (len(after) == 2 and after[0] in (" ", "-") and after[1][0].isupper())

    for i, (tok, _at) in enumerate(toks):
        if not tok[0].isalpha():
            continue
        n = _BY_NAME_81.get(_same81(tok))
        if n is not None:
            if own_number(i, n):
                out.add(n)
                continue
            if n in _ALONE_81 or recited(i):
                out.add(n)
                continue
            if i >= 2 and toks[i - 1][0] in "- " and toks[i - 2][0].lower() in _ARTICLES_81 and n not in _NO_ARTICLE_81:
                art = toks[i - 2][0]
                sure = toks[i - 1][0] == "-" or (art[0].isupper() and tok[0].isupper() and (
                    art.lower() == "al" or len(tok) > 3)) or n in (1, 2, 112)
                if sure and (n not in _SURNAME_TOO_81 or not a_person(i - 2)):
                    out.add(n)
                continue
        low = tok.lower()
        for art in ("al", "an", "ar", "as", "at", "el"):          # written as one word: "Albaqarah", "Alfatiha"
            if low.startswith(art) and len(low) > len(art) + 4:
                m = _BY_NAME_81.get(_same81(low[len(art):]))
                if m is not None and (m in _ALONE_81 or m in (1, 9)):
                    out.add(m)
        nxt = "".join(t for t, _a in toks[i + 1:i + 5])
        if low == "ya" and re.match(r"-[Ss](?:i|ee)n(?![A-Za-z])", nxt) or tok == "Ya" and re.match(
                r" S(?:i|ee)n(?![A-Za-z])", nxt):
            out.add(36)
        if low == "ta" and re.match(r"-[Hh]a(?![A-Za-z])", nxt) or tok == "Ta" and re.match(r" Ha(?![A-Za-z])", nxt):
            out.add(20)
        if low in ("aal", "ale", "aali") and re.match(r"[ -](?:(?:e|i)[ -])?'?[Ii]mr(?:a|aa)n(?![A-Za-z])", nxt) \
                or low == "al" and re.match(r"-[ei]-'?[Ii]mraa?n(?![A-Za-z])", nxt):
            out.add(3)
    return [f"a surah by its name ({n})" for n in sorted(out)]


def named_references(text: Any) -> List[str]:
    """G81 (FU-3004) - what this text names of the two kinds above, in fixed words (never the person's own)."""
    t = _fold81(text)
    low = t.lower()
    out = []
    if _SAHIH_81.search(low):
        out.append("a hadith collection")
    for m in _HADITH_REF_81.finditer(low):
        if m.group("t"):
            continue
        said = m.group("e") or m.group("l")
        if m.group("n") == "muslim" and said and 1900 <= int(said) <= 2099:
            continue                        # "Muslim 2021": a year, unless "Sahih" is before it (above)
        if m.group("n") == "muslim" and m.group("l") and (m.group("w") or "").strip() not in _AFTER_MUSLIM_81:
            continue                        # "Muslim 400 families": a count
        out.append("a hadith reference")
        break
    return out + _surahs_named81(t)


def screen_religious_content(*parts: Any) -> Dict[str, Any]:
    """W1242c - may this text leave the platform in an external call? FLAG or DON'T KNOW, never 'no'.

    flagged : True when a term matched as a whole word or the text holds Arabic script.
    matched : the terms that matched; arabic_script: whether Arabic-script text was found.
    names   : what the text was found to hold, as a clause ("names religious content (allah)").
    basis   : what the result does and does not establish. It refuses nothing: a flagged call is served on the
              platform, and says why it was not sent out."""
    raw = " ".join(str(p) for p in parts if p is not None)
    if len(raw) > SCREEN_READ_CAP:       # W1752 - flagged, never cleared: not read for its length
        _said1752 = too_long_said(len(raw))
        return {"flagged": True, "matched": [TOO_LONG_MATCHED], "arabic_script": False, "names": _said1752,
                "too_long": True,
                "basis": ("the text " + _said1752 + ", so no call carrying it is sent outside the platform; it is "
                          "served on the platform instead, and nothing is refused. " + CANNOT_CLEAR)}
    hay = _words(_eid1721(raw))          # W1721 - "eID", the electronic identity, read as that before the fold
    matched = sorted({t for t, rx in _TERM_RES if rx.search(hay)})
    #  G81 (FU-3004) - and a bare reference: a hadith collection's with its number, a surah's name alone (above)
    #  each part on its own line, so a number that ends one part ends it ("Muslim 2564", then the domain's words)
    matched += [r for r in named_references("\n".join(str(p) for p in parts if p is not None)) if r not in matched]
    arabic = bool(_ARABIC_SCRIPT.search(raw)) or _arabic_named1720r2(raw)     # M10 review 2: any Arabic letter
    said = []
    if matched:
        said.append(f"names religious content ({', '.join(matched[:4])})")
    if arabic:
        said.append("holds Arabic-script text, which this screen cannot read")
    if said:
        return {"flagged": True, "matched": matched, "arabic_script": arabic, "names": " and ".join(said),
                "basis": ("the text " + " and ".join(said) + ", so no call carrying it is sent outside the platform; "
                          "it is served on the platform instead, and nothing is refused. " + CANNOT_CLEAR)}
    return {"flagged": False, "matched": [], "arabic_script": False, "names": "",
            "basis": ("no term of this screen's list appeared and no Arabic-script text was found. " + CANNOT_CLEAR)}


def class_unless_religious(data_class: Any, *parts: Any, domain: Any = None) -> Dict[str, Any]:
    """W1242c - THE CLASS A CALL WITH NO DOMAIN OF ITS OWN DECLARES: the native-AI console and the resource fabric
    declare person_entered around what a person typed or saved (W899), and since W1242 a declared call can leave with
    the Owner's switch on and no in-house model reachable, whether or not it asks. `parts` are the texts the call
    sends. data_class is the class given when this screen flags none of them, and None when it flags any or could not
    be run on them: nothing is declared, so no call of it is sent outside the platform (ai/data_class.py). It refuses
    nothing: the call is served on the platform. kept_in says why, in a sentence for the answer, or is None.

    W1508 - a call that has a domain of its own passes it (domain=): the one per-domain rule then decides
    (ai/data_class.domain_class), its domain first and this screen after. With none, this screen alone decides.

    W1682 - (FU-1947) a call with no domain of its own passes domain="" and is read by the whole rule: this screen, then
    the children's-stage and care-and-health screens. domain=None, this screen alone, is the rule's own first step
    (domain_class reads it so), and test_w1682 holds that no other caller reads it alone."""
    if domain is not None:                         # W1508 - the one per-domain rule, which reads this screen in turn
        from agentic_core.ai import data_class as _dc1508
        _r1508 = _dc1508.domain_class(data_class, domain, *parts)
        return {"data_class": _r1508["data_class"], "kept_in": _r1508["kept_in"]}
    if data_class is None:
        return {"data_class": None, "kept_in": None}
    try:
        scr = screen_religious_content(*parts)
    except Exception as exc:                       # noqa: BLE001 - a screen that could not run keeps the call in
        return {"data_class": None,
                "kept_in": ("nothing was declared, so no call of this request was sent outside the platform: the "
                            f"religious-content screen could not be run on it ({type(exc).__name__})")}
    if scr["flagged"]:
        return {"data_class": None,
                "kept_in": ("nothing was declared, so no call of this request was sent outside the platform: what it "
                            f"sends {scr['names']}, and religious content is not sent outside the platform. It was "
                            "served on the platform; nothing was refused")}
    return {"data_class": data_class, "kept_in": None}
