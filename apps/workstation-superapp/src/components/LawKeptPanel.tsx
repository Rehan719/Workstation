// W1745 (merged round M18; P4.2) - the Law page's panel "What is kept of your Law questions": the one component the
// domain pages draw (KeptQuestions.tsx, W1758), on the Law page's own routes (GET/DELETE /api/v1/law/kept).
import React from 'react';
import KeptQuestions from './KeptQuestions';

export default function LawKeptPanel() {
  return <KeptQuestions page="law" title="What is kept of your Law questions" />;
}
