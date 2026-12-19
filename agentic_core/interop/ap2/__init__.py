"""Phase 17, AP2 mandates (merged round G35: W3328, AP-29, P17.28), in simulation, on stand-in test roots.

  sdjwt.py     SD-JWT issue, present and verify, strictly (ES256 only, never none; disclosures; key binding; audience;
               nonce and replay; expiry).
  trust.py     stand-in TEST ROOTS only, clearly labelled (no real root is accepted: P17.44 is an outside engagement);
               a person's key and the closer's key, under data/ (0600, untracked).
  mandates.py  the four v0.2 kinds; a person's open mandate is signed only through the trusted surface's route
               (agentic_core/api/ap2_surface.py) with a person's exact ap2.mandate.sign (HIGH); an agent only proposes
               a cart; v0.1 refused; a mandate never widens what the person approved.
  closer.py    the deterministic signer of closed hops: not model-callable (an AST guard).
Nothing here connects, publishes or moves money. Importing this package imports nothing."""
