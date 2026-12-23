/**
 * W-OUT (FU-3360) - THE QUR'AN TEXT ROUTES, STOOD IN FOR THE BROWSER CHECKS: THEY ASK NO OUTSIDE SOURCE.
 *
 * The backend's text routes (GET /api/v1/qep/suwar, /surah/{n}, /ayah/{s}/{a}, /translation/{s}/{a}) read the Qur'an
 * text provider cache-first. A browser check started on an empty store made the backend ask the provider on every load
 * of /qep, /religion?tab=qep and /qep-religion: outward from a check, and a 503 wherever the provider is not reachable,
 * which failed the smoke and the appearance checks for a reason that is not the page's. The product is unchanged: the
 * backend still asks its source on the Owner's machine. In the checks' own browser only, these four routes are
 * answered from the app's own captured answers (QEPStudio.fixture.json, QEPReligionHub.fixture.json: placeholder words,
 * no Qur'an text, nothing composed here), and a reference no capture holds is answered with the captured "source not
 * reached" answer (a 503, so a check still reports a page that asks for a verse nobody captured). None of these
 * requests reaches the backend, so the backend asks the provider nothing. Every other request goes to the backend.
 */
import { readFileSync } from 'node:fs';

const SRC = new URL('../apps/workstation-superapp/src/', import.meta.url);
const read = (p) => JSON.parse(readFileSync(new URL(p, SRC), 'utf-8'));

//  the backend routes that ask the provider (agentic_core/religious_domain/api.py)
export const TEXT_ROUTE = /^\/api\/v1\/qep\/(suwar|surah\/\d+|ayah\/\d+\/\d+|translation\/\d+\/\d+)$/;

export function capturedAnswers() {
  const studio = read('components/QEPStudio.fixture.json');
  const hub = read('pages/domains/QEPReligionHub.fixture.json');
  return {
    unreached: hub.unavailable,
    byPath: {
      '/api/v1/qep/suwar': studio.suwar,
      '/api/v1/qep/surah/1': studio.surah_1,
      '/api/v1/qep/surah/2': studio.surah_2,
      '/api/v1/qep/ayah/1/2': studio.ayah_1_2,
      '/api/v1/qep/ayah/1/3': studio.ayah_1_3,
      '/api/v1/qep/ayah/1/4': studio.ayah_1_4,
      '/api/v1/qep/translation/1/2': studio.translation_1_2,
      '/api/v1/qep/translation/1/3': studio.translation_1_3,
      '/api/v1/qep/ayah/2/1': hub.verse,
    },
  };
}

//  the answer the checks' browser gives for one request, or null when the request goes to the backend
export function answerFor(method, pathname, answers) {
  if (method !== 'GET' || !TEXT_ROUTE.test(pathname)) return null;
  return answers.byPath[pathname] || answers.unreached;
}

//  stands the text routes in on a Playwright browser context (or page); returns the paths it answered
export async function standInQuranText(target) {
  const answers = capturedAnswers();
  const answered = [];
  await target.route('**/api/v1/qep/**', (route) => {
    const u = new URL(route.request().url());
    const a = answerFor(route.request().method(), u.pathname, answers);
    if (!a) return route.fallback();
    answered.push(u.pathname);
    return route.fulfill({ status: a.status, contentType: 'application/json', body: JSON.stringify(a.body) });
  });
  return answered;
}
