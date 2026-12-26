"""PRAYER TIMES FROM A NAMED METHOD AND A PLACE THE LEARNER TYPES, CALCULATED ON THE DEVICE (W1913; P6.6 clause 5; hold
H52).

THE METHODS (METHODS): each a named calculation method with the parameters its body publishes - the sun's angle below
the horizon for Fajr, and for Isha an angle or a fixed number of minutes after Maghrib - and the shadow rule for Asr the
learner chooses (ASR: the standard rule, a shadow equal to the object's length, or the Hanafi rule, twice its length).
Which method is right for a learner is theirs (and their scholar's) to choose: the platform picks none for them and
names the method beside every time it shows. The methods' numbers are entered as they are commonly given for each body,
NOT read from each body's own publication (nothing connects outward; FU-2857), and the answer says so; a person checks
each against its body and a scholar confirms the list before the public sees it (H52's release condition).

THE PUBLISHED FIGURES BESIDE OURS (PUBLISHED; G158, FU-2857): for each method, the register row of its own body's page,
and the figures read so far, each saying whose page they were on, who read it (READ_BY) and when. They change no number of METHODS and
choose nothing: published() says, for each, whether what was read is the same as ours, and where it differs. Only a
person's reading at a publisher's page enters a figure here, never a search result; a scholar still confirms the list.

ON THE DEVICE: the calculation runs in the learner's browser (apps/workstation-superapp/src/lib/prayerTimes.ts), from
the method and a place the learner types as its latitude and longitude, with their clock's offset from UTC. No place
name is looked up (a lookup would send it outward), the device's location is never read, and nothing about the place
or the times is sent to the server or anywhere else: the server's only route here answers the methods. Reminders are
shown on the page while it is open, only when the learner turns them on; no notification service is used.

WHERE A TIME CANNOT BE CALCULATED (the sun does not reach the method's angle at that latitude on that date), the time
is shown as not calculable by that method; no high-latitude adjustment is applied by the platform's own choice.

THE REFERENCE: calculate() below is the same arithmetic as the device's (the sun's declination and the equation of
time from the date, then each time from its angle), kept so test_g50 holds the device's calculation to it.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

#  id -> (name as its body publishes it, Fajr angle, Isha angle or None, Isha minutes after Maghrib or None)
METHODS: Dict[str, Dict[str, Any]] = {
    "mwl": {"name": "Muslim World League", "fajr_angle": 18.0, "isha_angle": 17.0, "isha_minutes": None},
    "isna": {"name": "Islamic Society of North America", "fajr_angle": 15.0, "isha_angle": 15.0,
             "isha_minutes": None},
    "egypt": {"name": "Egyptian General Authority of Survey", "fajr_angle": 19.5, "isha_angle": 17.5,
              "isha_minutes": None},
    "makkah": {"name": "Umm al-Qura University, Makkah", "fajr_angle": 18.5, "isha_angle": None, "isha_minutes": 90},
    "karachi": {"name": "University of Islamic Sciences, Karachi", "fajr_angle": 18.0, "isha_angle": 18.0,
                "isha_minutes": None},
}
#  review 1 - a figure is shown only with the page it was on: the 120 minutes some sites give for Isha in Ramadan was read
#  on sites the record does not name, so it stays with its question (FU-3015) and is not shown as published
FCNA_ROW = "fcna-fajr-isha-angles"
FCNA_SECOND_HAND = "a table on another body's page (the Fiqh Council of North America's): second-hand"
NOT_READ_THERE = "its own page has not been read by a person"
READ_BY = "the Owner's laptop session"
SAME = "the same as ours"
DIFFERENT = "different from ours, which is unchanged until a scholar confirms"
#  method id -> its body's own register row, and each reading: (whose page, own page?, the day read, Fajr angle, Isha
#  angle or None, Isha minutes or None, where or when it applies)
PUBLISHED: Dict[str, Dict[str, Any]] = {
    "mwl": {"row": "mwl-fajr-isha-angles",
            "read": ((FCNA_SECOND_HAND, False, "2026-12-23", 18.0, 17.0, None, "all year"),)},
    "isna": {"row": FCNA_ROW,
             "read": (("the Fiqh Council of North America's own page", True, "2026-12-23", 15.0, 15.0, None,
                       "the USA, all year"),
                      ("the Fiqh Council of North America's own page", True, "2026-12-23", 13.0, 13.0, None,
                       "Canada, all year"))},
    "egypt": {"row": "egypt-survey-fajr-isha-angles",
              "read": ((FCNA_SECOND_HAND, False, "2026-12-23", 19.5, 17.5, None, "all year"),)},
    "makkah": {"row": "umm-al-qura-fajr-isha-times",
               "read": ((FCNA_SECOND_HAND, False, "2026-12-23", 18.5, None, 90, "all year"),)},
    "karachi": {"row": "karachi-fajr-isha-angles", "read": ()},
}
ASR = {"standard": {"name": "the standard rule: a shadow equal to the object's length (plus its noon shadow)",
                    "factor": 1},
       "hanafi": {"name": "the Hanafi rule: a shadow twice the object's length (plus its noon shadow)", "factor": 2}}
SUNRISE_ANGLE = 0.833              # the sun's upper edge at the horizon, with the air's refraction
PRAYERS = ("fajr", "sunrise", "dhuhr", "asr", "maghrib", "isha")
ON_DEVICE = ("calculated on your device from the method you choose and the place you type (its latitude and "
             "longitude, and your clock's offset from UTC); your device's location is never read, no place name is "
             "looked up, and nothing about your place or the times is sent anywhere")
REMINDERS = ("reminders are shown on this page while it is open, and only when you turn them on; no notification "
             "service is used and nothing is sent")
NOT_CALCULABLE = ("not calculable by this method at this latitude on this date (the sun does not reach the method's "
                  "angle); no adjustment is applied for you")
LOCATION = "never read: you type your place"
SENT = "nothing: the server never receives your place"
CHOICE = ("which method and which Asr rule are right for you is yours (and your scholar's) to choose: the platform picks "
          "neither, and names both beside every time it shows")
CONFIRMED = ("the methods' numbers are entered as they are commonly given for each body and have not yet been checked "
             "against each body's own publication; a person checks them and a scholar confirms the list before the "
             "public sees it")


def published(method_id: str) -> Dict[str, Any]:
    """What has been read of a method's published figures, each beside ours. Nothing here changes METHODS."""
    m, p = METHODS[method_id], PUBLISHED[method_id]
    out = []
    for whose, own, on, fajr, isha, minutes, when in p["read"]:
        ours = {"fajr_angle": m["fajr_angle"], "isha_angle": m["isha_angle"], "isha_minutes": m["isha_minutes"]}
        given = {k: v for k, v in (("fajr_angle", fajr), ("isha_angle", isha), ("isha_minutes", minutes)) if v is not None}
        same = all(ours[k] == v for k, v in given.items())
        out.append({"whose": whose, "own_page": own, "read_on": on, "read_by": READ_BY, "source_row": FCNA_ROW, "applies": when, **given, "same_as_ours": same,
                    "said": SAME if same else DIFFERENT})
    return {"row": p["row"], "read": out, "own_page_read": any(x["own_page"] for x in out),
            "said": "" if any(x["own_page"] for x in out) else NOT_READ_THERE}


def methods() -> List[Dict[str, Any]]:
    return [{"method_id": k, **v, "published": published(k)} for k, v in METHODS.items()]


def asr_rules() -> List[Dict[str, Any]]:
    return [{"rule_id": k, **v} for k, v in ASR.items()]


def _d(x: float) -> float:
    return math.radians(x)


def _fix(a: float, b: float) -> float:
    a = a - b * math.floor(a / b)
    return a + b if a < 0 else a


def julian(year: int, month: int, day: int) -> float:
    if month <= 2:
        year -= 1
        month += 12
    a = math.floor(year / 100)
    b = 2 - a + math.floor(a / 4)
    return math.floor(365.25 * (year + 4716)) + math.floor(30.6001 * (month + 1)) + day + b - 1524.5


def sun(jd: float):
    """(declination in degrees, equation of time in hours) for a Julian date."""
    d = jd - 2451545.0
    g = _fix(357.529 + 0.98560028 * d, 360)
    q = _fix(280.459 + 0.98564736 * d, 360)
    lam = _fix(q + 1.915 * math.sin(_d(g)) + 0.020 * math.sin(_d(2 * g)), 360)
    e = 23.439 - 0.00000036 * d
    ra = _fix(math.degrees(math.atan2(math.cos(_d(e)) * math.sin(_d(lam)), math.cos(_d(lam)))) / 15, 24)
    decl = math.degrees(math.asin(math.sin(_d(e)) * math.sin(_d(lam))))
    eqt = q / 15 - ra
    return decl, eqt


def calculate(year: int, month: int, day: int, lat: float, lng: float, offset_hours: float, method_id: str,
              asr_rule: str = "standard") -> Dict[str, Optional[float]]:
    """Each time in hours of the learner's clock (None where not calculable), the reference for the device's own."""
    m = METHODS[method_id]
    factor = ASR[asr_rule]["factor"]
    jd = julian(year, month, day) - lng / (15 * 24)

    def noon(t: float) -> float:
        return _fix(12 - sun(jd + t)[1], 24)

    def at_angle(angle: float, t: float, before: bool) -> Optional[float]:
        decl = sun(jd + t)[0]
        x = (-math.sin(_d(angle)) - math.sin(_d(decl)) * math.sin(_d(lat))) / (math.cos(_d(decl)) * math.cos(_d(lat)))
        if x < -1 or x > 1:
            return None
        span = math.degrees(math.acos(x)) / 15
        return noon(t) + (-span if before else span)

    def asr(t: float) -> Optional[float]:
        decl = sun(jd + t)[0]
        angle = -math.degrees(math.atan(1 / (factor + math.tan(_d(abs(lat - decl))))))
        return at_angle(angle, t, False)

    times = {"fajr": at_angle(m["fajr_angle"], 5 / 24, True), "sunrise": at_angle(SUNRISE_ANGLE, 6 / 24, True),
             "dhuhr": noon(12 / 24), "asr": asr(13 / 24), "maghrib": at_angle(SUNRISE_ANGLE, 18 / 24, False),
             "isha": at_angle(m["isha_angle"], 18 / 24, False) if m["isha_angle"] is not None else None}
    shift = offset_hours - lng / 15
    out: Dict[str, Optional[float]] = {k: (None if v is None else v + shift) for k, v in times.items()}
    if m["isha_minutes"] is not None and out["maghrib"] is not None:
        out["isha"] = out["maghrib"] + m["isha_minutes"] / 60
    return out


def clock(hours: Optional[float]) -> Optional[str]:
    """Hours of the clock as HH:MM, to the nearest minute (None stays None)."""
    if hours is None:
        return None
    minutes = int(math.floor(_fix(hours, 24) * 60 + 0.5)) % (24 * 60)
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def about() -> Dict[str, Any]:
    """The route's answer: the methods and the Asr rules, and how the times are made. No place is asked or read."""
    return {"methods": methods(), "asr_rules": asr_rules(), "prayers": list(PRAYERS), "calculated": ON_DEVICE,
            "reminders": REMINDERS, "not_calculable": NOT_CALCULABLE, "choice": CHOICE, "confirmed": CONFIRMED,
            "location": LOCATION, "sent": SENT}
