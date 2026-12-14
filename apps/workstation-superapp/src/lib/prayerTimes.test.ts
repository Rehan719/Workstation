// G50 (W1913; P6.6 clause 5) - the device's prayer-time arithmetic, held to the reference
// (agentic_core/religious_domain/worship/prayer_times.py calculate(): test_g50 reads this table and checks every row
// against it). A null is a time the sun cannot reach by that method at that latitude on that date. Places are made up
// as numbers only; nothing is looked up.
import { describe, expect, it } from 'vitest';
import { calculate, clock, PRAYERS, readPlace, type Method } from './prayerTimes';

const METHODS: Record<string, Method> = {
  mwl: { method_id: 'mwl', name: 'Muslim World League', fajr_angle: 18, isha_angle: 17, isha_minutes: null },
  isna: { method_id: 'isna', name: 'Islamic Society of North America', fajr_angle: 15, isha_angle: 15, isha_minutes: null },
  egypt: { method_id: 'egypt', name: 'Egyptian General Authority of Survey', fajr_angle: 19.5, isha_angle: 17.5, isha_minutes: null },
  makkah: { method_id: 'makkah', name: 'Umm al-Qura University, Makkah', fajr_angle: 18.5, isha_angle: null, isha_minutes: 90 },
  karachi: { method_id: 'karachi', name: 'University of Islamic Sciences, Karachi', fajr_angle: 18, isha_angle: 18, isha_minutes: null },
};

type Row = [[number, number, number, number, number, number, string, number], Record<string, string | null>];
const TABLE: Row[] = [
  [[2026, 3, 20, 21.4225, 39.8262, 3, 'makkah', 1], { fajr: '05:09', sunrise: '06:25', dhuhr: '12:28', asr: '15:53', maghrib: '18:32', isha: '20:02' }],
  [[2026, 6, 21, 51.5, -0.13, 1, 'mwl', 1], { fajr: null, sunrise: '04:43', dhuhr: '13:02', asr: '17:25', maghrib: '21:22', isha: null }],
  [[2026, 12, 13, 40.71, -74.0, -5, 'isna', 2], { fajr: '05:49', sunrise: '07:11', dhuhr: '11:50', asr: '14:48', maghrib: '16:29', isha: '17:51' }],
  [[2026, 1, 15, 30.04, 31.24, 2, 'egypt', 1], { fajr: '05:21', sunrise: '06:52', dhuhr: '12:04', asr: '14:58', maghrib: '17:17', isha: '18:39' }],
  [[2026, 9, 1, 24.86, 67.0, 5, 'karachi', 2], { fajr: '04:55', sunrise: '06:13', dhuhr: '12:32', asr: '17:03', maghrib: '18:51', isha: '20:09' }],
  [[2026, 6, 21, 64.1, -21.9, 0, 'mwl', 1], { fajr: null, sunrise: '02:56', dhuhr: '13:29', asr: '18:22', maghrib: '00:03', isha: null }],
  [[2026, 12, 21, -33.87, 151.21, 11, 'mwl', 1], { fajr: '03:56', sunrise: '05:41', dhuhr: '12:53', asr: '16:38', maghrib: '20:05', isha: '21:43' }],
];

describe('prayer times on the device (G50, W1913)', () => {
  it('matches the reference for every row of the table', () => {
    for (const [[y, m, d, lat, lng, off, mid, factor], want] of TABLE) {
      const t = calculate(y, m, d, { lat, lng, offsetHours: off }, METHODS[mid], factor);
      const got: Record<string, string | null> = {};
      for (const p of PRAYERS) got[p] = clock(t[p]);
      expect(got).toEqual(want);
    }
  });

  it('reads a typed place strictly and says why one is not read', () => {
    expect(readPlace('51.5', '-0.13', '1')).toEqual({ lat: 51.5, lng: -0.13, offsetHours: 1 });
    expect(typeof readPlace('north', '0', '0')).toBe('string');
    expect(typeof readPlace('95', '0', '0')).toBe('string');
    expect(typeof readPlace('10', '200', '0')).toBe('string');
    expect(typeof readPlace('10', '20', '15')).toBe('string');
  });

  it('says a time it cannot calculate as null, never a made-up one', () => {
    const t = calculate(2026, 6, 21, { lat: 64.1, lng: -21.9, offsetHours: 0 }, METHODS.mwl, 1);
    expect(t.fajr).toBeNull();
    expect(clock(t.fajr)).toBeNull();
  });
});
