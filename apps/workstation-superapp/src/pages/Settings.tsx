import React, { useEffect, useState } from 'react';
import { browserHears, HEARD_ELSEWHERE } from '../lib/browserSpeech';   // G185 (FU-3512)
import { REALMS as CANON_REALMS, DOMAINS as CANON_DOMAINS, REALM_MEANS } from '../lib/taxonomy';
import { Card, Button } from '@workstation/ui';
import { Check, Trash2, User, Settings as SettingsIcon } from 'lucide-react';
import { interfaceLanguages, useT } from '../lib/i18n';
import { getPrefs, setPrefs, clearPrefs, LANGUAGES, type UserPrefs } from '../lib/userPrefs';
import { coverageFor, applyDocumentDirection } from '../lib/i18n';
import { clearWorkspaceEverywhere, HISTORY_WORDS } from '../lib/outputHistory';
import { DataComplaintLink } from '../components/DataComplaintLink';   // G176 (FU-3489)
import { AskPerson } from '../components/AskPerson';   // W1797 (G14): the two acts that cannot be undone ask first
import { signInNow, stillSignedIn } from '../lib/outputHistory';   // W1700 - the sign-in this page was loaded for
import { SignInChanged } from '../components/SignInChanged';   // W1700 - said when another tab's sign-in stops an act
import { errorMessage } from '../lib/api';   // W980 (FU-399 part 13)
import AvatarClearancePanel from '../components/AvatarClearancePanel';
import ProtectedEntitiesPanel from '../components/ProtectedEntitiesPanel';
import InvitePanel from '../components/InvitePanel';   // W1671 - shown to administrators only
import NotificationPreferences from '../components/NotificationPreferences';   // W2205 - the person's notice settings
import SecurityPanel from '../components/SecurityPanel';   // W1900 - a second factor, and sign out everywhere
import { OutsideSignInLink } from '../components/OutsideSignIn';   // G58 (FU-2862) - held (H10)
import LearnerDeviceSettings from '../components/qep/LearnerDeviceSettings';   // W1776 (M29) - contrast and a reminder (hold H27)
import LearningGoalSetting from '../components/qep/LearningGoalSetting';   // W1906 (P6.3) - the stated goal (held)
import StatedSettings from '../components/StatedSettings';   // G47 (W1903, P6.2 clause 4) - settings from what is stated (held)
import { useIdentity } from '../lib/useIdentity';   // W2407 first-impression pass: who is signed in
import { seesAdminPages } from '../lib/roles';
import {
  PROFILE_FIELDS, MAX_FIELD_CHARS, EMPTY_PROFILE,
  getProfile, putProfile, clearProfile, PROFILE_WORDS, type UserProfile,
} from '../lib/userProfile';

// §17.1 canonical realms × domains — kept consistent with Genesis.
const REALMS = [...CANON_REALMS];   // §17.1 (W321)
const DOMAINS = [...CANON_DOMAINS];

// §9 — System Settings: real preferences (display name, defaults, adaptive UI) that personalise the
// experience. Signed in, they are saved to the user's own server-side workspace and follow them
// across devices; in auth-off single-user mode they live in this browser only.
// W505 (P2.3 / FU-168) — the SAME reading DictateButton uses to decide whether it can run at all.
// Read here rather than assumed, so Settings cannot promise a capability the browser does not have.
const dictationAvailable = browserHears();   // G185 (FU-3512): lib/browserSpeech.ts, the one file that opens it

export const Settings: React.FC = () => {
  //  P3.6 clause (1) — this surface reads the translation; the fallback is the English it used to hardcode
  const { t } = useT();
  const [prefs, setLocal] = useState<UserPrefs>(() => getPrefs());
  //  W2407 first-impression pass (2026-12-05; the page audit's B6) - the protected-entities record is the Owner's
  //  (GET /api/v1/economy/protected-entities answers 403 to any account but the administrator's, and with sign-in off
  //  the one person): its panel is drawn, and its read sent, only once the session says one of those. Like every act
  //  of this page (W1700), it stays the panel of the person the page was loaded for: a later sign-in elsewhere does not
  //  take it away mid-act, and the panel's own check refuses to send anything under another person's sign-in
  const identity = useIdentity();
  const [ownersRecord, setOwnersRecord] = useState(false);
  useEffect(() => { if (seesAdminPages(identity)) setOwnersRecord(true); }, [identity]);
  const [saved, setSaved] = useState(false);

  // §4.2 (W428) — the explicit profile. Server-stored under the caller's owner id, so unlike the
  // browser-local prefs above it follows the person rather than the machine.
  const [profile, setProfile] = useState<UserProfile>(EMPTY_PROFILE);
  // W577 (FU-298) — a blank form is what this page shows whether the person never filled one in or
  // their stored profile could NOT BE READ. Saving over the second is how the first becomes true,
  // and the save button sits right below the sentence that says nothing is saved.
  const [profIncomplete, setProfIncomplete] = useState<string | null>(null);
  const [preamble, setPreamble] = useState('');
  const [profBusy, setProfBusy] = useState(false);
  const [profSaved, setProfSaved] = useState(false);
  const [profErr, setProfErr] = useState('');
  //  W980 (FU-399 part 13) - the profile's READ can fail, and that is not a profile never filled in
  const [profReadErr, setProfReadErr] = useState('');
  //  W1700 - THE PERSON THIS PAGE WAS LOADED FOR. Its forms are read for whoever is signed in when it opens (the
  //  preferences from this browser, the profile from the server). A page left open while another tab of this browser
  //  signs in as someone else (the tabs share this storage, and this page is told nothing) saved them for whoever was
  //  signed in when a button was clicked: the last person's profile into the next person's account, their preferences
  //  into the next person's browser store (which the next push sends to that account's workspace), and Delete profile
  //  and Clear preferences & history removed the next person's. Each act now asks first, before anything is sent or
  //  written, whether the person signed in now is the one this page was loaded for (lib/outputHistory.ts's
  //  stillSignedIn: the same token, or one issued to the same account, read through lib/sameSignIn.ts); when not, it
  //  does nothing and says why beside its button, with a link that reloads the page.
  const [loadedFor] = useState(signInNow);
  const [refusedAt, setRefusedAt] = useState<'prefs' | 'profile' | 'data' | null>(null);
  const [asking, setAsking] = useState<'profile' | 'data' | null>(null);   // W1797 (G14)
  const stillTheirs = (at: 'prefs' | 'profile' | 'data'): boolean => {
    const theirs = stillSignedIn(loadedFor);
    setRefusedAt(theirs ? null : at);
    return theirs;
  };

  useEffect(() => {
    //  W980 (FU-399 part 13) - A READ THAT FAILED IS SAID. getProfile answered null for a refusal and for an
    //  unreachable server alike, and the page then said "Nothing saved" over a profile it could not read, with Save
    //  beneath it. It throws now, with the server's status and reason.
    getProfile().then(r => {
      setProfile({ ...EMPTY_PROFILE, ...r.profile });
      setProfIncomplete(r.profile_is_incomplete ? (r.store_incomplete ?? '') : null);
      setPreamble(r.preamble_preview || '');
      setProfReadErr('');
    }).catch(e => setProfReadErr(errorMessage(e)));
  }, []);

  const saveProfile = async () => {
    if (!stillTheirs('profile')) return;   // W1700 - first, before the form is sent
    setProfBusy(true); setProfErr('');
    try {
      const r = await putProfile(profile);
      // Show the preamble the SERVER built, not one recomputed here — the server trims and
      // neutralises, so a locally-rendered preview could differ from what is actually sent.
      setPreamble(r?.preamble_preview || '');
      setProfReadErr('');   // W980 - what is stored is now what this form saved
      setProfSaved(true); setTimeout(() => setProfSaved(false), 1800);
    } catch (e) {
      setProfErr(errorMessage(e));   // a failed save never renders as saved; W980 - with the server's reason
    } finally {
      setProfBusy(false);
    }
  };

  const update = (patch: Partial<UserPrefs>) => { setLocal(p => ({ ...p, ...patch })); setSaved(false); };
  const save = () => {
    if (!stillTheirs('prefs')) return;   // W1700 - first, before the preferences are written
    setPrefs(prefs); applyDocumentDirection(prefs.language); setSaved(true); setTimeout(() => setSaved(false), 1800);
  };

  return (
    <div className="space-y-8 pb-16 max-w-2xl">
      <header>
        <p className="text-xs font-black uppercase tracking-[0.3em] text-accent mb-2 flex items-center gap-2"><SettingsIcon size={12} /> Workstation IDBO</p>
        <h1 className="text-4xl @[640px]:text-5xl font-black tracking-tight text-ink uppercase italic">{t('settings.title', 'System Settings')}</h1>
        <p className="text-ink-muted font-bold mt-2 leading-relaxed">
          Personalise your experience. Signed in, these preferences are saved to your account and follow you
          across devices; in single-user mode they are saved in this browser.
        </p>
      </header>

      <Card className="p-8 space-y-6">
        <h3 className="text-sm font-black text-ink uppercase tracking-wide flex items-center gap-2"><User size={16} className="text-accent" /> Profile & defaults</h3>

        <div>
          <label htmlFor="pref-name" className="text-xs font-semibold text-ink-muted">Display name</label>
          <input id="pref-name" value={prefs.displayName ?? ''} onChange={e => update({ displayName: e.target.value })}
            placeholder="How should we greet you? (e.g. your name)"
            className="block w-full mt-1.5 text-sm bg-overlay border border-subtle rounded-xl p-3 text-ink-secondary" />
          <p className="text-xs text-ink-muted mt-1">Used to greet you on the Command Center.</p>
        </div>

        <div className="grid grid-cols-1 @[440px]:grid-cols-2 gap-5">
          <div>
            <label htmlFor="pref-realm" className="text-xs font-semibold text-ink-muted">Default realm</label>
            <select id="pref-realm" value={prefs.defaultRealm ?? ''} onChange={e => update({ defaultRealm: e.target.value || undefined })}
              className="block w-full mt-1.5 text-xs font-black uppercase bg-surface border border-subtle rounded-lg text-ink-secondary px-3 py-2.5">
              <option value="">No default</option>
              {REALMS.map(r => <option key={r} value={r}>{r}</option>)}
            </select>
            {/* W654 (FU-656) - what the choice changes, and where: Genesis and the domain tools alike */}
            <p data-testid="realm-means" className="text-xs text-ink-muted mt-1">
              {prefs.defaultRealm && REALM_MEANS[prefs.defaultRealm] ? `${REALM_MEANS[prefs.defaultRealm]} ` : ''}
              The realm is passed to Genesis journeys and to every domain tool. It changes how a result is written only when a model is serving; a result composed by the structured floor is the same for every realm.
            </p>
          </div>
          <div>
            <label htmlFor="pref-domain" className="text-xs font-semibold text-ink-muted">Default domain</label>
            <select id="pref-domain" value={prefs.defaultDomain ?? ''} onChange={e => update({ defaultDomain: e.target.value || undefined })}
              className="block w-full mt-1.5 text-xs font-black uppercase bg-surface border border-subtle rounded-lg text-ink-secondary px-3 py-2.5">
              <option value="">No default</option>
              {DOMAINS.map(d => <option key={d} value={d}>{d}</option>)}
            </select>
          </div>
        </div>
        <p className="text-xs text-ink-muted">Defaults pre-seed a new Genesis journey (you can always change them there).</p>

        <div>
          <label htmlFor="pref-lang" className="text-xs font-semibold text-ink-muted">Language</label>
          <select id="pref-lang" value={prefs.language ?? 'en-US'} onChange={e => update({ language: e.target.value })}
            className="block w-full @[440px]:w-72 mt-1.5 text-xs font-black bg-surface border border-subtle rounded-lg text-ink-secondary px-3 py-2.5">
            {/* P3.6 clause (3) — DERIVED from the dictionaries that exist, not a hard-coded twelve.
                Seven of the twelve had no dictionary, so choosing them changed nothing but the stored
                preference. Add a dictionary and the option appears here with nothing else to remember. */}
            {interfaceLanguages(LANGUAGES).map(l => <option key={l.code} value={l.code}>{l.label}</option>)}
          </select>
          {/* §14 (W370) — state coverage from the REAL dictionaries, not a blanket claim. The old
              text said interface translation "depends on the external AI accelerant", which was
              inaccurate: Arabic, French, Spanish and Urdu are translated in-house today. */}
          <p className="text-xs text-ink-muted mt-1.5 leading-relaxed">
            {/* W505 (P2.3 deliverable 5 / FU-168) — this said, in emerald, "Voice dictation works in your
                language." unconditionally, for every language. The platform sets `rec.lang` on the
                BROWSER's Web Speech API and nothing more; whether recognition exists at all is a property
                of the browser (see dictationAvailable above, which reads the same constructor
                DictateButton needs), and which languages it supports is the browser and OS's business —
                not measured here, and not ours to promise. The identifier is deliberately not repeated in
                this comment: a guard requiring a token can be satisfied by a comment naming it. */}
            {dictationAvailable ? (
              <span className="text-ink-muted">
                Voice dictation is done by <span className="font-bold">your browser</span>, in your chosen
                language. Whether your browser recognises it is its own capability.{' '}
              </span>
            ) : (
              <span className="text-warn font-bold">
                Your browser does not provide speech recognition, so voice dictation is unavailable here.{' '}
              </span>
            )}
            {(() => {
              const cov = coverageFor(prefs.language);
              if (cov.hasDict) return (
                <span className="text-ok font-bold">
                  The interface is translated ({cov.keys} strings){cov.rtl ? ', and the layout switches to right-to-left' : ''}.{' '}
                </span>
              );
              return (
                <span className="text-warn font-bold">
                  The interface is not translated into this language yet — it stays in English.{' '}
                </span>
              );
            })()}
            Translation covers interface chrome, not every screen, and AI-generated content is still produced
            in English — the in-house engine reasons in English.
          </p>
        </div>

        {/* P3.6 clause (3) + OWNER RULING 2026-10-05 — DICTATION, AS ITS OWN CONTROL. The interface list
            above is trimmed to the languages this platform can actually translate; dictation is a
            different capability with a different limit (the browser's own speech recognition), so it
            keeps the wider list. Nothing was taken away by trimming the interface. */}
        <div>
          <label htmlFor="pref-dictation-lang" className="text-xs font-semibold text-ink-muted">Dictation language</label>
          <select id="pref-dictation-lang" value={prefs.dictationLanguage ?? prefs.language ?? 'en-US'}
            onChange={e => update({ dictationLanguage: e.target.value })}
            className="block w-full @[440px]:w-72 mt-1.5 text-xs font-black bg-surface border border-subtle rounded-lg text-ink-secondary px-3 py-2.5">
            {LANGUAGES.map(l => <option key={l.code} value={l.code}>{l.label}</option>)}
          </select>
          <p className="text-xs text-ink-muted mt-1.5 leading-relaxed">
            Wider than the interface list on purpose: this platform translates its own interface into
            {' '}{interfaceLanguages(LANGUAGES).length} language(s), and dictation is limited by your
            browser's speech recognition rather than by us. Whether recognition exists at all, and which
            languages it covers, is your browser and operating system's business — we set the language on
            it and nothing more. {dictationAvailable && <span data-testid="settings-voice-where">{HEARD_ELSEWHERE} It is not offered on
            the pages of faith, children, care or law.</span>}
          </p>
        </div>

        {/* §9 (W357) — REAL adaptive-UI controls: these genuinely change the interface (font
            scale enlarges rendering; guided mode + tone are SAVED and displayed but drive nothing yet
            — W493/FU-154). */}
        <div className="grid grid-cols-1 @[440px]:grid-cols-3 gap-4 pt-2 border-t border-slate-800/60">
          <div>
            <label htmlFor="pref-font" className="text-xs font-semibold text-ink-muted">Text size</label>
            <select id="pref-font" value={prefs.fontScale ?? 'standard'} onChange={e => update({ fontScale: e.target.value as any })}
              className="block w-full mt-1.5 text-xs font-black bg-surface border border-subtle rounded-lg text-ink-secondary px-3 py-2.5">
              <option value="standard">Standard</option>
              <option value="large">Large (accessible)</option>
            </select>
          </div>
          <div>
            <label htmlFor="pref-guided" className="text-xs font-semibold text-ink-muted">Guidance</label>
            <select id="pref-guided" value={(prefs.guidedMode !== false) ? 'on' : 'off'} onChange={e => update({ guidedMode: e.target.value === 'on' })}
              className="block w-full mt-1.5 text-xs font-black bg-surface border border-subtle rounded-lg text-ink-secondary px-3 py-2.5">
              <option value="on">Guided mode</option>
              <option value="off">Advanced (less hand-holding)</option>
            </select>
          </div>
          <div>
            <label htmlFor="pref-tone" className="text-xs font-semibold text-ink-muted">Tone</label>
            <select id="pref-tone" value={prefs.tone ?? 'encouraging'} onChange={e => update({ tone: e.target.value as any })}
              className="block w-full mt-1.5 text-xs font-black bg-surface border border-subtle rounded-lg text-ink-secondary px-3 py-2.5">
              <option value="encouraging">Encouraging</option>
              <option value="neutral">Neutral</option>
            </select>
          </div>
        </div>
        {/* W493 (FU-154, sweep S10.5, C4) - "drive the affordances shown on the domain hubs" was not
            true: only the hub badges read guidance and tone. Text size genuinely applies app-wide. */}
        <p className="text-xs text-ink-muted" data-testid="prefs-effect-basis">On save, text size takes effect across the whole app. Guidance and tone are saved and shown on the domain hubs, but nothing yet changes with them — no affordance is gated on guidance and no request carries the tone.</p>

        {/* G185 (FU-3513, FU-3514) - the two pages anyone may read without an account */}
        <p className="flex flex-wrap gap-x-5 gap-y-2 text-sm">
          <a href="/kept-in-your-browser" className="text-accent underline">What this browser keeps, how to clear it, and whether it keeps your recent pages</a>
          <a href="/accessibility" className="text-accent underline">Accessibility: what is hard to use, and how to tell us</a>
        </p>

        {/* W1776 (M29) - high contrast and a practice reminder, saved with the preferences below */}
        <LearnerDeviceSettings prefs={prefs} update={update} />
        {/* W1906 (P6.3 clause 5) - the learner's stated goal, from a fixed list, saved with the preferences below */}
        <LearningGoalSetting prefs={prefs} update={update} />
        {/* G47 (W1903, P6.2 clause 4) - settings worked out from the four things the adult states, held (H57) */}
        <StatedSettings prefs={prefs} update={update} />

        <div className="flex items-center gap-3 flex-wrap">
          <Button type="button" onClick={save} className="bg-accent text-accent-ink flex items-center gap-2 text-xs">
            {saved ? <><Check size={14} /> Saved</> : 'Save preferences'}
          </Button>
          {/* W-tour — re-run the onboarding tour on demand (it auto-runs once for new visitors) */}
          <Button type="button" onClick={() => window.dispatchEvent(new CustomEvent('ws:start-tour'))}
            className="bg-surface text-ink-secondary text-xs">Take the tour</Button>
        </div>
        {refusedAt === 'prefs' && <SignInChanged />}
      </Card>

      {/* §4.2 (W428) — "understand the person". Nothing about the user reached any prompt, and
          there was no field to enter anything. This is that field, and it is deliberately explicit:
          the platform never infers a profile from your activity. */}
      <Card className="p-8 space-y-4">
        <div>
          <h3 className="text-sm font-black text-ink uppercase tracking-wide">About you</h3>
          {/* W490 (sweep S6.4, C7) — THE PRIVACY CLAIM MUST BE TRUE OF THE WHOLE PLATFORM, not just
              of this card. "Nothing is inferred from your activity" was written about the profile and
              read as a statement about everything: two surfaces DO use recall of your prior
              interactions — the AI-CEO chat and the avatar — and every interaction is written to a
              tenant-scoped memory store this page's delete button does not clear. Generation itself
              stopped using recall in W489; saying so is only honest if the exceptions are named. */}
          <p className="text-xs text-ink-muted leading-relaxed mt-1 max-w-3xl">
            Used to shape what the platform generates for you. This profile is only what you type here,
            it is never drawn from anyone else's, and you can see exactly what it sends below and
            delete it at any time.
          </p>
          {/* (refutation) The first cut of this replaced one false claim with another: it said every
              interaction is "stored under your account", but a call only lands in your namespace when
              it threads your id, and most do not — they land in the SHARED platform namespace, which
              recall reads for every tenant. Saying less, and saying it truly. */}
          <p className="text-xs text-ink-muted leading-relaxed mt-1 max-w-3xl" data-testid="recall-disclosure">
            What the platform generates for you — documents, plans, blueprints, deliverables — does not
            draw on earlier conversations. Two conversational surfaces do: the
            <span className="text-ink-muted"> AI CEO chat</span> and the
            <span className="text-ink-muted"> avatar</span> recall earlier interactions to keep a thread.
          </p>
          {/* W496 (FU-258) — the leak this caveat warned about is closed at the mechanism: a completion
              written with no account id now lands in an UNATTRIBUTED namespace that recall never reads,
              for any account, so a call site that forgets to thread an id cannot leak. Most call sites
              still do not thread one, which is why the recall those two surfaces get is thinner than it
              could be — an enhancement, not a leak. The caveat says what is now true. */}
          <p className="text-xs text-ink-muted leading-relaxed mt-1 max-w-3xl" data-testid="recall-scope-caveat">
            Interactions are written to a memory store. A call that carries your account id is stored
            under your account and only you can recall it; a call that carries none is stored
            unattributed, and <span className="text-ink-muted">nothing unattributed is ever recalled</span> —
            not by you, not by anyone else on this installation. Most internal calls carry no id, so the
            two surfaces above recall less than everything you have typed. Deleting this profile does not
            clear that store.
          </p>
        </div>
        {PROFILE_FIELDS.map(f => (
          <label key={f.key} className="flex flex-col gap-1">
            <span className="text-xs font-semibold text-ink-muted">{f.label}</span>
            <textarea
              value={profile[f.key]} rows={2} maxLength={MAX_FIELD_CHARS}
              aria-label={f.label}
              onChange={e => { setProfile({ ...profile, [f.key]: e.target.value }); setProfSaved(false); }}
              placeholder={f.hint}
              className="bg-overlay border border-subtle rounded-xl p-2.5 text-xs text-ink resize-y" />
          </label>
        ))}
        {profErr && <p role="alert" className="text-xs font-bold text-danger">{profErr}</p>}
        {preamble
          ? (
            <div>
              <p className="text-xs font-semibold text-ink-muted mb-1">
                Exactly what is added to your prompts
              </p>
              <pre className="text-xs text-ink-muted bg-overlay border border-subtle rounded-xl p-3 whitespace-pre-wrap">{preamble}</pre>
            </div>
          )
          : profReadErr
            ? <p role="alert" data-testid="profile-unread"
                 className="text-xs font-bold px-2 py-1 rounded bg-warn/20 text-warn">
                Your stored profile could not be read — {profReadErr}. This form does not show what is saved, so
                nothing here says whether a profile reaches your prompts, and saving now would replace it.
              </p>
          : profIncomplete !== null
            ? <p data-testid="profile-store-incomplete" title={profIncomplete || undefined}
                 className="text-xs font-bold px-2 py-1 rounded bg-warn/20 text-warn">
                Your stored profile could not be read in full, so this form may not show what you
                saved. Saving now would replace it — reload before you edit.
              </p>
            : <p className="text-xs text-ink-muted font-semibold">Nothing saved — no profile is added to your prompts.</p>}
        <div className="flex flex-wrap gap-3">
          <Button type="button" onClick={saveProfile} disabled={profBusy}>
            {profSaved ? <><Check size={14} /> Saved</> : 'Save profile'}
          </Button>
          <Button type="button" variant="outline" disabled={profBusy || !preamble}
            onClick={() => setAsking(asking === 'profile' ? null : 'profile')}
            className="text-xs border-subtle text-ink-muted">
            <Trash2 size={14} /> Delete profile
          </Button>
        </div>
        {/* W1797 (G14; P5.14 clause 6) - asked through the one shape and held for the words typed back */}
        {asking === 'profile' && (
          <AskPerson question="Delete your profile?" kind="confirmation"
            options={[{ id: 'delete', label: 'Delete it', differs: 'your profile is removed from the server and no longer reaches your prompts', undo: 'it cannot be undone: you would write it again' },
                      { id: 'keep', label: 'Keep it', differs: 'nothing changes', undo: 'nothing to undo', recommended: true }]}
            typeBack={{ optionId: 'delete', text: PROFILE_WORDS, label: `Type "${PROFILE_WORDS}" to delete it` }}
            onChoose={async id => {
              setAsking(null);
              if (id !== 'delete') return;
              if (!stillTheirs('profile')) return;   // W1700 - first, before the profile is deleted
              setProfBusy(true); setProfErr('');
              try { await clearProfile(PROFILE_WORDS); setProfile(EMPTY_PROFILE); setPreamble(''); }
              catch (e) { setProfErr(errorMessage(e)); }   // W980 - with the server's reason
              finally { setProfBusy(false); }
            }} />
        )}
        {refusedAt === 'profile' && <SignInChanged />}
      </Card>

      <Card className="p-8 space-y-4">
        <AvatarClearancePanel />
      </Card>

      {/* P3.30 r5 (Owner ruling 2026-10-11) - the protected-entities record; the Owner names their own here */}
      {ownersRecord && (
      <Card className="p-8 space-y-4">
        <ProtectedEntitiesPanel />
      </Card>
      )}

      {/* W1900 - the security panel: a second factor (recovery codes shown once) and sign out everywhere */}
      <SecurityPanel />
      {/* G58 (FU-2862) - link an outside sign-in: drawn only when the server says it is open (hold H10) */}
      <OutsideSignInLink />

      {/* W1671 - the invite page: an administrator invites a person and is shown their single-use link once */}
      <InvitePanel />

      {/* W2205 - the person's own notice settings (each kind off until switched on, a quiet period, a daily digest);
          drawn only for a signed-in session */}
      <NotificationPreferences />

      <Card className="p-8 space-y-4 border-subtle">
        <h3 className="text-sm font-black text-ink uppercase tracking-wide">Your data</h3>
        <p className="text-xs text-ink-muted leading-relaxed">
          Signed in, your preferences and <span className="text-ink-secondary">My Work</span> history are saved to
          your own account and follow you across devices; in single-user mode they live only in this browser.
          Clearing removes both copies.
        </p>
        <p className="text-sm"><DataComplaintLink to="/data-complaint" /></p>
        <Button type="button" onClick={() => setAsking(asking === 'data' ? null : 'data')}
          variant="outline" className="text-xs border-subtle text-ink-muted w-fit">
          <Trash2 size={14} /> Clear preferences & history
        </Button>
        {/* W1797 (G14; P5.14 clause 6) - asked through the one shape and held for the words typed back */}
        {asking === 'data' && (
          <AskPerson question="Clear your preferences and history?" kind="confirmation"
            options={[{ id: 'clear', label: 'Clear them', differs: 'your preferences and My Work history are removed from this browser and from your account', undo: 'it cannot be undone: they are kept nowhere else' },
                      { id: 'keep', label: 'Keep them', differs: 'nothing changes', undo: 'nothing to undo', recommended: true }]}
            typeBack={{ optionId: 'clear', text: HISTORY_WORDS, label: `Type "${HISTORY_WORDS}" to clear them` }}
            onChoose={id => { setAsking(null); if (id !== 'clear') return; if (!stillTheirs('data')) return; clearPrefs(); void clearWorkspaceEverywhere(HISTORY_WORDS); setLocal({}); }} />
        )}
        {refusedAt === 'data' && <SignInChanged />}
      </Card>
    </div>
  );
};
