// W1254 - the rule Genesis checks an idea by before it starts, the domain an idea's words point to, and what is kept
// for the person signed in. The two ideas the rule is tried on first are the live site's: the one-liner the Owner's
// report of 2026-11-27 quotes, which Genesis took with no question and registered an enterprise from, and the idea the
// journey route was captured answering (GenesisJourney.fixture.json). Every other idea and every token is made up.
import { afterEach, describe, expect, it } from 'vitest';

import captured from '../pages/synthesis/GenesisJourney.fixture.json';
import {
  IDEA_RULE, forgetGenesis, genesisPerson, ideaCheck, inferDomain, recallGenesis, rememberGenesis, withAnswers,
} from './genesisIdea';

const REPORTED = 'TEST: something to help people';
const tokenFor = (uid: string) => {
  const claims = btoa(JSON.stringify({ sub: 'w1254-made-up-name', uid, type: 'access' }))
    .replace(/=+$/, '').replace(/\+/g, '-').replace(/\//g, '_');
  return `w1254-made-up-head.${claims}.w1254-made-up-signature`;
};

describe('ideaCheck: whether an idea says enough to plan from (W1254)', () => {
  it('the reported one-liner is too thin: three questions, who, what and where, and the rule says why', () => {
    const c = ideaCheck(REPORTED);
    expect(c.thin).toBe(true);
    expect(c.ownWords).toEqual([]);
    expect(c.missing).toEqual(['who', 'what', 'where']);
    expect(c.questions.map(q => q.ask)).toEqual(['Who is it for?', 'What will they get, or pay for?', 'Where will it happen?']);
    expect(IDEA_RULE).toContain('fewer than three words of its own');
    expect(IDEA_RULE).toContain('who it is for, what they will get or pay for, and where');
  });

  it('the idea the journey route was captured answering is enough: no question is asked', () => {
    const c = ideaCheck(captured.request.problem);
    expect(c).toEqual({ thin: false, ownWords: expect.arrayContaining(['neighbourhood', 'tool', 'libraries', 'member']),
                        missing: [], questions: [] });
  });

  it('a label before a colon is not part of the idea, and words that fit any idea are not its own', () => {
    expect(ideaCheck('Draft: something good for everyone').ownWords).toEqual([]);
    expect(ideaCheck('W1254 made up: a lending library of tools for tenants on one estate in Leeds').thin).toBe(false);
  });

  it('asks only what is left out, in the order who, what, where', () => {
    const c = ideaCheck('W1254 made up: a weekly repair club');
    expect([c.thin, c.missing]).toEqual([true, ['who', 'where']]);
    expect(c.questions.map(q => q.key)).toEqual(['who', 'where']);
    //  one aspect left out, with words enough of its own, is not too thin
    expect(ideaCheck('W1254 made up: a weekly repair club for older residents').thin).toBe(false);
  });

  it('an idea too short with nothing left out is asked what it will do', () => {
    const c = ideaCheck('Tutoring schools');
    expect([c.thin, c.missing, c.questions.map(q => q.ask)]).toEqual([true, [], ['What will it do for them?']]);
  });

  it('the answers are added to the idea, one labelled line each, and an empty answer adds nothing', () => {
    const c = ideaCheck(REPORTED);
    expect(withAnswers(REPORTED, c.questions, { who: 'older people living alone', what: '', where: 'one town' }))
      .toBe('TEST: something to help people\nWho it is for: older people living alone\nWhere: one town');
    expect(withAnswers(REPORTED, c.questions, {})).toBe(REPORTED);
  });
});

describe('inferDomain: the domain an idea\'s own words point to, offered and never chosen (W1254)', () => {
  it('names the domain and the words that point to it', () => {
    expect(inferDomain('W1254 made up: after-school tutoring for pupils in maths')).toEqual(
      { domain: 'education', label: 'Education', words: ['pupils', 'tutoring', 'maths'] });
  });

  it('offers none when no word points to a domain, or two point equally', () => {
    expect(inferDomain(REPORTED).domain).toBeNull();
    expect(inferDomain(captured.request.problem).domain).toBeNull();
    expect(inferDomain('W1254 made up: legal help for carers').domain).toBeNull();
  });
});

describe('what is kept for the person signed in (W1254)', () => {
  afterEach(() => {
    localStorage.clear();
  });

  it('keeps the idea, domain, name and result for the account that typed them, and never reads them for another', () => {
    localStorage.setItem('workstation_token', tokenFor('w1254-made-up-uid-a'));
    expect(genesisPerson()).toBe('w1254-made-up-uid-a');
    rememberGenesis({ idea: 'W1254 made up: an idea', domain: 'care', name: 'W1254 Made Up Ltd' });
    rememberGenesis({ resultId: 'out-genesis-w1254' });
    expect(recallGenesis()).toMatchObject({ idea: 'W1254 made up: an idea', domain: 'care', name: 'W1254 Made Up Ltd',
                                            resultId: 'out-genesis-w1254' });
    localStorage.setItem('workstation_token', tokenFor('w1254-made-up-uid-b'));
    expect(recallGenesis()).toBeNull();
    localStorage.setItem('workstation_token', tokenFor('w1254-made-up-uid-a'));
    expect(recallGenesis()?.idea).toBe('W1254 made up: an idea');
    forgetGenesis();
    expect(recallGenesis()).toBeNull();
  });

  it('keeps a journey\'s later news for the account that sent it, after the sign-in was cleared', () => {
    localStorage.setItem('workstation_token', tokenFor('w1254-made-up-uid-a'));
    const by = genesisPerson();
    rememberGenesis({ idea: 'W1254 made up: an idea', running: { recordId: 'out-genesis-w1254', startedAt: 1 } });
    localStorage.removeItem('workstation_token');                 // a session that ended: the sign-in is cleared
    rememberGenesis({ running: null }, by);
    expect(localStorage.getItem('ws_genesis_memory_v1:')).toBeNull();   // nothing was kept for no one
    localStorage.setItem('workstation_token', tokenFor('w1254-made-up-uid-a'));
    expect(recallGenesis()).toMatchObject({ idea: 'W1254 made up: an idea', running: null });
  });

  it('keeps nothing when the stored sign-in cannot be read', () => {
    localStorage.setItem('workstation_token', 'w1254-not-a-token');
    expect(genesisPerson()).toBeNull();
    expect(rememberGenesis({ idea: 'W1254 made up: an idea' })).toBe(false);
    expect(recallGenesis()).toBeNull();
  });
});
