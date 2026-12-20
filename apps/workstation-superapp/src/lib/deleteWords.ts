// G58 (FU-2703; P5.14 clause 6, W1797) - THE FIXED WORDS A DELETE THAT CANNOT BE UNDONE ASKS TYPED BACK, as the server
// asks them (agentic_core/api/_irreversible.py: CONVERSATION_WORDS, NOTE_WORDS, ENTRY_WORDS, FEEDBACK_WORDS; the kept
// questions' are in components/KeptQuestions.tsx). Each page asks through AskPerson and sends what was typed as
// `confirm`; the server refuses (409, nothing changed) anything else.
export const CONVERSATION_WORDS = 'clear this conversation';
export const NOTE_WORDS = 'delete this note';
export const ENTRY_WORDS = 'delete this entry';
export const FEEDBACK_WORDS = 'delete the feedback';
export const FILE_WORDS = 'delete this file';
