// M37 (W1822; P5.12 clause 3, rendered) - what Education says it did not check is read where a person reads it: in the
// text saved to My Work and in the md and txt downloads, not only in an answer's fields.
//
// Each Education form's answer carries what was not checked: an assessment's answer key and mark scheme that nobody
// checked, a subject the religion screen did not flag (and cannot clear), a curriculum's framework of which only the name
// is held. Mounted: the real DomainTool, as the Education page holds each form, signed in (a made-up token in the shape
// the sign-in hands out), against the answers the four Education routes gave on a fresh store with no model serving,
// and their tier cards' reads (DomainTool.education.fixture.json, captured by w1822_capture.py; made-up adult courses
// only). Each form is run, its answer saved to My Work, and downloaded as md and as txt; each text is read whole.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import captured from './DomainTool.education.fixture.json';
import { DomainTool, DomainField } from './DomainTool';
import { clearToken, setToken } from '../lib/auth';

const HISTORY = 'ws_output_history_v1';
//  a token in the shape the sign-in hands out, for one made-up account; nothing here checks a signature
const TOKEN = `w1822-made-up-head.${btoa(JSON.stringify({ sub: 'w1822-teacher', uid: 'w1822-uid', type: 'access' }))
  .replace(/=+$/, '')}.w1822-made-up-signature`;

//  the lines each answer must carry in the text that is read, copied and saved: the router's own sentences
const SCREEN = "Not reviewed as religious teaching content: this platform's subject screen did not flag it. The screen cannot certify a subject as secular - it can only flag one.";
const ANSWER_KEY = 'the answer key and mark scheme were checked by nobody';
const FRAMEWORK = "Framework: only this framework's NAME is held: none of its content is in this platform, so nothing below was checked against it";

type Key = keyof typeof captured.answers;
const asText = (v: unknown) => (Array.isArray(v) ? v.join('\n') : String(v ?? ''));
const FORMS: Record<Key, { title: string; resultKey: string; submit: string; fields: DomainField[]; lines: string[] }> = {
  lesson_plan: { title: 'Lesson Plan Generator', resultKey: 'lesson_plan', submit: 'Generate lesson plan', lines: [SCREEN],
    fields: [{ name: 'subject', label: 'Subject', type: 'text' }, { name: 'topic', label: 'Topic', type: 'textarea' },
      { name: 'level', label: 'Level', type: 'text' }, { name: 'duration_minutes', label: 'Duration (minutes)', type: 'number' },
      { name: 'special_needs', label: 'Needs to plan for (do not name a pupil)', type: 'textarea' }] },
  curriculum: { title: 'Curriculum Designer', resultKey: 'curriculum', submit: 'Design curriculum', lines: [SCREEN, FRAMEWORK],
    fields: [{ name: 'subject', label: 'Subject', type: 'text' }, { name: 'level', label: 'Level', type: 'text' },
      { name: 'duration_weeks', label: 'Duration (weeks)', type: 'number' }, { name: 'framework', label: 'Framework', type: 'text' },
      { name: 'learning_objectives_count', label: 'Learning objectives', type: 'number' }] },
  assessment: { title: 'Assessment Builder', resultKey: 'assessment', submit: 'Build assessment', lines: [SCREEN, ANSWER_KEY],
    fields: [{ name: 'subject', label: 'Subject', type: 'text' }, { name: 'topic', label: 'Topic', type: 'text' },
      { name: 'level', label: 'Level', type: 'text' }, { name: 'assessment_type', label: 'Type', type: 'text' },
      { name: 'learning_objectives', label: 'Learning objectives (one per line)', type: 'list' }] },
  feedback: { title: 'Marking & Feedback', resultKey: 'feedback', submit: 'Mark & give feedback', lines: [SCREEN],
    fields: [{ name: 'student_work', label: "Student's work", type: 'textarea' }, { name: 'task', label: 'Task / question', type: 'textarea' },
      { name: 'subject', label: 'Subject', type: 'text' }, { name: 'level', label: 'Level', type: 'text' },
      { name: 'tone', label: 'Feedback tone', type: 'text' }] },
};

function serve(key: Key) {
  const a = captured.answers[key];
  const review: Record<string, unknown> = captured.review;
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const body = url === `/api/v1/review-options?endpoint=${encodeURIComponent(a.route)}` ? review[a.route]
      : url === '/api/v1/native-ai/status' ? captured.status : {};
    return { ok: true, status: 200, statusText: '', json: async () => body };
  }));
  const posted = vi.spyOn(axios, 'post').mockImplementation(async (url: string) => {
    if (url === a.route) return { status: 200, data: a.body } as never;
    throw new Error(`not served in this test: POST ${url}`);
  });
  //  each download's Blob, read back as the person's file would be
  const files: Blob[] = [];
  Object.defineProperty(URL, 'createObjectURL', { configurable: true, value: (b: Blob) => { files.push(b); return 'blob:w1822'; } });
  Object.defineProperty(URL, 'revokeObjectURL', { configurable: true, value: () => undefined });
  return { posted, files };
}

const read = (b: Blob) => new Promise<string>((done, fail) => {
  const r = new FileReader();
  r.onload = () => done(String(r.result));
  r.onerror = () => fail(r.error);
  r.readAsText(b);
});

describe('each Education answer carries what was not checked in its saved and downloaded text', () => {
  beforeEach(() => { localStorage.clear(); setToken(TOKEN); });
  afterEach(() => { clearToken(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

  for (const key of Object.keys(FORMS) as Key[]) {
    it(`${key}: My Work's record and the md and txt downloads hold the lines`, async () => {
      const f = FORMS[key];
      const a = captured.answers[key];
      const asked: Record<string, unknown> = a.asked;
      const { posted, files } = serve(key);
      render(<MemoryRouter><DomainTool title={f.title} description="what it does" endpoint={a.route} resultKey={f.resultKey}
        submitLabel={f.submit} adultLearners fields={f.fields.map(x => ({ ...x, default: asText(asked[x.name]) }))} /></MemoryRouter>);
      fireEvent.click(screen.getByRole('button', { name: new RegExp(f.submit.replace(/[&]/g, '\\$&')) }));
      await waitFor(() => expect(posted).toHaveBeenCalledTimes(1));
      await waitFor(() => expect(screen.getByTestId('tool-result-text').textContent).toContain(SCREEN));
      // W1976 (F06) - the answer carries its review tier where the answer is, in the server's words
      const review = (a.body as { ai_provenance: { review: { label: string; basis: string } } }).ai_provenance.review;
      await waitFor(() => expect(screen.getByTestId('domain-review-tier').textContent).toBe(`Review: ${review.label} — ${review.basis}.`));
      //  the answer's own text is what the route gave; every line below is read in what a person keeps of it
      const answerText = String((a.body as Record<string, unknown>)[f.resultKey]);
      const kept = JSON.parse(localStorage.getItem(HISTORY) ?? '[]');
      expect(kept).toHaveLength(1);
      const saved = String(kept[0].output);
      expect(saved).toContain(answerText);
      fireEvent.click(screen.getByRole('button', { name: 'Download as MD' }));
      fireEvent.click(screen.getByRole('button', { name: 'Download as TXT' }));
      expect(files.map(b => b.type)).toEqual(['text/markdown', 'text/plain']);
      const [md, txt] = await Promise.all(files.map(read));
      for (const text of [saved, md, txt]) {
        for (const line of f.lines) expect(text).toContain(line);
      }
      //  the answer's own text says them too, so a copy of the text alone keeps them
      for (const line of f.lines) expect(answerText + String((a.body as Record<string, unknown>).disclaimer)).toContain(line);
    });
  }
});
