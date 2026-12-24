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

//  G80 review 1 - a switch of the caller's that would take the closed proxy away. Playwright puts the caller's own
//  arguments AFTER its --proxy-server and --proxy-bypass-list, and Chromium keeps the last of a switch it is given twice,
//  so a caller's '--proxy-server=...' (or '--proxy-bypass-list=*', '--no-proxy-server') sent the browser straight to
//  the environment's proxy, which carried its sign-in requests outward; ignoreDefaultArgs drops the proxy switches too.
//  Each is refused, not quietly dropped.
export const PROXY_SWITCH = /^--(no-proxy-server|proxy-server|proxy-bypass-list|proxy-pac-url|proxy-auto-detect|winhttp-proxy-resolver)(=|$)/i;

//  the launch options for a check's browser: the caller's own arguments kept, the quiet ones added, the proxy closed
export function checkBrowserLaunch(opts = {}) {
  if (opts.ignoreDefaultArgs) throw new Error('checkBrowserLaunch: ignoreDefaultArgs would drop the closed proxy');
  const taken = (opts.args || []).filter((a) => PROXY_SWITCH.test(String(a)));
  if (taken.length) throw new Error(`checkBrowserLaunch: a check's own proxy switch would take the closed proxy away: ${taken.join(' ')}`);
  const args = [...(opts.args || [])];
  for (const a of QUIET_ARGS) if (!args.includes(a)) args.push(a);
  return {
    ...opts,
    args,
    proxy: { server: NO_WAY_OUT, bypass: BYPASS },
    ...(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {}),
  };
}

/**
 * G80 review 1 - WEBRTC'S UDP DOES NOT GO THROUGH A PROXY. A page that names a STUN or TURN server (an
 * RTCPeerConnection's iceServers) had Chromium look its name up and send it UDP straight from this machine, the closed
 * proxy never asked (measured: STUN binding requests to the named addresses and a DNS query for the named host).
 * Chromium's --force-webrtc-ip-handling-policy is not honoured by this build, so every context of a check's browser
 * gets PEERS_STAY_HERE first: a peer connection is made, and re-configured, with no ICE server, so it gathers only
 * this machine's own candidates (the app's own LiveMeeting and live room already ask for none, so they behave as
 * before). keepPeersHere wraps the browser's newContext (browser.newPage goes through it too).
 * NOT COVERED: an iframe's window created and read before the script has run in it.
 */
export function PEERS_STAY_HERE() {
  const Native = globalThis.RTCPeerConnection;
  if (typeof Native !== 'function' || Native.__peersStayHere) return;
  const none = (cfg) => Object.assign({}, cfg || {}, { iceServers: [] });
  const setConfiguration = Native.prototype.setConfiguration;
  function RTCPeerConnection(cfg, ...rest) {
    if (!new.target) throw new TypeError("Failed to construct 'RTCPeerConnection': Please use the 'new' operator");
    return Reflect.construct(Native, [none(cfg), ...rest], new.target === RTCPeerConnection ? Native : new.target);
  }
  RTCPeerConnection.prototype = Native.prototype;
  Object.defineProperty(RTCPeerConnection, '__peersStayHere', { value: true });
  for (const k of Object.getOwnPropertyNames(Native)) {
    if (!(k in RTCPeerConnection)) try { RTCPeerConnection[k] = Native[k]; } catch (e) { /* a fixed property */ }
  }
  Object.defineProperty(Native.prototype, 'constructor', { value: RTCPeerConnection, writable: true, configurable: true });
  if (setConfiguration) {
    Object.defineProperty(Native.prototype, 'setConfiguration', {
      value: function (cfg) { return setConfiguration.call(this, none(cfg)); }, writable: true, configurable: true,
    });
  }
  globalThis.RTCPeerConnection = RTCPeerConnection;
  if ('webkitRTCPeerConnection' in globalThis) globalThis.webkitRTCPeerConnection = RTCPeerConnection;
}

export function keepPeersHere(browser) {
  const newContext = browser.newContext.bind(browser);
  browser.newContext = async (...a) => {
    const ctx = await newContext(...a);
    await ctx.addInitScript(PEERS_STAY_HERE);
    return ctx;
  };
  return browser;
}
