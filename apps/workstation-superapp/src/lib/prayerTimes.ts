//  G50 (W1913; P6.6 clause 5) - PRAYER TIMES CALCULATED ON THE DEVICE, from a named method the learner chooses and a
//  place the learner types (its latitude and longitude, and the clock's offset from UTC). This file reads no location
//  (no geolocation, no address lookup) and sends nothing: it is arithmetic over the numbers typed. It is the same
//  arithmetic as agentic_core/religious_domain/worship/prayer_times.py calculate(), which test_g50 and this file's test
//  hold it to: the sun's declination and the equation of time from the date, then each time from its angle. Where the
//  sun does not reach a method's angle at that latitude on that date the time is null, said as not calculable; no
//  adjustment is chosen for the learner. The methods themselves (names and numbers) come from the server's answer.

export type Method = { method_id: string; name: string; fajr_angle: number; isha_angle: number | null;
  isha_minutes: number | null; published?: Published };
//  G158 (FU-2857) - what has been read of the method's published figures, each beside ours; said, never used below
export type Published = { row: string; said: string; own_page_read: boolean; read: { whose: string; own_page: boolean;
  read_on: string; read_by: string; source_row: string; applies: string; fajr_angle?: number; isha_angle?: number; isha_minutes?: number; said: string }[] };
export type Prayer = 'fajr' | 'sunrise' | 'dhuhr' | 'asr' | 'maghrib' | 'isha';
export const PRAYERS: Prayer[] = ['fajr', 'sunrise', 'dhuhr', 'asr', 'maghrib', 'isha'];
export const SUNRISE_ANGLE = 0.833;
export type Place = { lat: number; lng: number; offsetHours: number };

const rad = (x: number) => (x * Math.PI) / 180;
const deg = (x: number) => (x * 180) / Math.PI;
const fix = (a: number, b: number) => { const r = a - b * Math.floor(a / b); return r < 0 ? r + b : r; };

export function julian(year: number, month: number, day: number): number {
  let y = year; let m = month;
  if (m <= 2) { y -= 1; m += 12; }
  const a = Math.floor(y / 100);
  const b = 2 - a + Math.floor(a / 4);
  return Math.floor(365.25 * (y + 4716)) + Math.floor(30.6001 * (m + 1)) + day + b - 1524.5;
}

export function sun(jd: number): { decl: number; eqt: number } {
  const d = jd - 2451545.0;
  const g = fix(357.529 + 0.98560028 * d, 360);
  const q = fix(280.459 + 0.98564736 * d, 360);
  const lam = fix(q + 1.915 * Math.sin(rad(g)) + 0.020 * Math.sin(rad(2 * g)), 360);
  const e = 23.439 - 0.00000036 * d;
  const ra = fix(deg(Math.atan2(Math.cos(rad(e)) * Math.sin(rad(lam)), Math.cos(rad(lam)))) / 15, 24);
  const decl = deg(Math.asin(Math.sin(rad(e)) * Math.sin(rad(lam))));
  return { decl, eqt: q / 15 - ra };
}

//  each time in hours of the learner's clock, or null where it cannot be calculated by this method
export function calculate(year: number, month: number, day: number, place: Place, method: Method,
  asrFactor: number): Record<Prayer, number | null> {
  const { lat, lng, offsetHours } = place;
  const jd = julian(year, month, day) - lng / (15 * 24);
  const noon = (t: number) => fix(12 - sun(jd + t).eqt, 24);
  const atAngle = (angle: number, t: number, before: boolean): number | null => {
    const { decl } = sun(jd + t);
    const x = (-Math.sin(rad(angle)) - Math.sin(rad(decl)) * Math.sin(rad(lat))) / (Math.cos(rad(decl)) * Math.cos(rad(lat)));
    if (x < -1 || x > 1) return null;
    const span = deg(Math.acos(x)) / 15;
    return noon(t) + (before ? -span : span);
  };
  const asr = (t: number) => {
    const { decl } = sun(jd + t);
    const angle = -deg(Math.atan(1 / (asrFactor + Math.tan(rad(Math.abs(lat - decl))))));
    return atAngle(angle, t, false);
  };
  const raw: Record<Prayer, number | null> = {
    fajr: atAngle(method.fajr_angle, 5 / 24, true), sunrise: atAngle(SUNRISE_ANGLE, 6 / 24, true),
    dhuhr: noon(12 / 24), asr: asr(13 / 24), maghrib: atAngle(SUNRISE_ANGLE, 18 / 24, false),
    isha: method.isha_angle !== null ? atAngle(method.isha_angle, 18 / 24, false) : null };
  const shift = offsetHours - lng / 15;
  const out = {} as Record<Prayer, number | null>;
  for (const p of PRAYERS) out[p] = raw[p] === null ? null : (raw[p] as number) + shift;
  if (method.isha_minutes !== null && out.maghrib !== null) out.isha = out.maghrib + method.isha_minutes / 60;
  return out;
}

//  hours of the clock as HH:MM, to the nearest minute (null stays null)
export function clock(hours: number | null): string | null {
  if (hours === null || !Number.isFinite(hours)) return null;
  const minutes = Math.floor(fix(hours, 24) * 60 + 0.5) % (24 * 60);
  return `${String(Math.floor(minutes / 60)).padStart(2, '0')}:${String(minutes % 60).padStart(2, '0')}`;
}

//  a place as the learner typed it, read strictly: numbers in range, or the reason it was not read
export function readPlace(lat: string, lng: string, offset: string): Place | string {
  const n = (s: string) => (/^\s*[-+]?\d{1,3}(\.\d{1,6})?\s*$/.test(s) ? Number(s) : NaN);
  const a = n(lat); const b = n(lng); const c = n(offset);
  if (!(a > -89 && a < 89)) return 'Type a latitude between -89 and 89 (degrees; north is positive).';
  if (!(b >= -180 && b <= 180)) return 'Type a longitude between -180 and 180 (degrees; east is positive).';
  if (!(c >= -12 && c <= 14)) return "Type your clock's offset from UTC in hours, between -12 and 14 (for example 1 or 5.5).";
  return { lat: a, lng: b, offsetHours: c };
}
