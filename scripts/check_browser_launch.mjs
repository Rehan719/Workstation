/**
 * G80 (FU-3005, P3.30) - THE BROWSER CHECKS' OWN CHROMIUM CONNECTS NOWHERE OUTSIDE THIS MACHINE.
 *
 * W-OUT measured it: with the Qur'an text routes stood in and the backend asking nothing, the appearance checks'
 * headless Chromium still sent CONNECT requests for its own account and component-update hosts through the
 * environment's proxy (6 on one run of the 68 loads). Nothing of the product, but nothing in a check connects outward.
 * Playwright already starts Chromium with its background networking off; that did not stop them. So the three checks
 * (browser_smoke.mjs, appearance_smoke.mjs, qep_journey.mjs) launch it through checkBrowserLaunch:
 *   - its proxy is a closed port on this machine (NO_WAY_OUT), named on its command line, so the environment's proxy
 *     is never read and anything Chromium asks of another machine is refused there; the checked app on this machine
 *     (localhost, 127.0.0.1, ::1) is reached directly (BYPASS: Playwright sends even this machine's own addresses
 *     through a launch's proxy unless they are named);
 *   - and its background services are switched off by name as well (QUIET_ARGS).
 * CHROME_PATH still names a browser to use instead of Playwright's.
 */

//  a port nothing serves (the suite's dead proxy is the same port: integration_tests/conftest.py SUITE_DEAD_PROXY)
export const NO_WAY_OUT = 'http://127.0.0.1:47';

//  this machine's own names, reached without the proxy
export const BYPASS = 'localhost,127.0.0.1,[::1]';

export const QUIET_ARGS = [
  '--disable-background-networking',
  '--disable-component-update',
  '--disable-sync',
  '--disable-domain-reliability',
  '--disable-client-side-phishing-detection',
  '--disable-default-apps',
  '--no-pings',
  '--no-service-autorun',
];

//  the launch options for a check's browser: the caller's own arguments kept, the quiet ones added, the proxy closed
export function checkBrowserLaunch(opts = {}) {
  const args = [...(opts.args || [])];
  for (const a of QUIET_ARGS) if (!args.includes(a)) args.push(a);
  return {
    ...opts,
    args,
    proxy: { server: NO_WAY_OUT, bypass: BYPASS },
    ...(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {}),
  };
}
