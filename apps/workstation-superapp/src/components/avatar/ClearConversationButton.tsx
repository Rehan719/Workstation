// G58 (FU-2703; P5.14 clause 6, W1797) - CLEARING A CONVERSATION IS ASKED BY ITS WORDS. A conversation cleared from the
// server is not brought back, so the clear waits for CONVERSATION_WORDS typed back through AskPerson, and the hook sends
// what was typed as `confirm` (DELETE /api/v1/avatar/session/{session_id}); the server refuses anything else (409).
// Drawn by the conversation panel and by the Output column alike.
import React, { useState } from 'react';
import { AskPerson } from '../AskPerson';
import { CONVERSATION_WORDS } from '../../lib/deleteWords';

export const ClearConversationButton: React.FC<{
  onClear: (asked: { confirm: string }) => void;
  className?: string;
  children: React.ReactNode;
  label?: string;
}> = ({ onClear, className, children, label }) => {
  const [asking, setAsking] = useState(false);
  return (
    <>
      <button type="button" onClick={() => setAsking(true)} aria-label={label} title={label} className={className}
        data-testid="clear-conversation">
        {children}
      </button>
      {asking && (
        <div className="fixed inset-x-4 bottom-24 z-50 max-w-md mx-auto">
          <AskPerson question="Clear this conversation?" kind="confirmation"
            options={[
              { id: 'delete', label: 'Clear it', differs: 'the conversation is removed here and from the server',
                undo: 'it cannot be undone: the server keeps nothing of it to bring back' },
              { id: 'keep', label: 'Keep it', differs: 'nothing changes', undo: 'there is nothing to undo', recommended: true },
            ]}
            typeBack={{ optionId: 'delete', text: CONVERSATION_WORDS, label: `Type "${CONVERSATION_WORDS}" to clear it` }}
            onChoose={id => { setAsking(false); if (id === 'delete') onClear({ confirm: CONVERSATION_WORDS }); }} />
        </div>
      )}
    </>
  );
};
