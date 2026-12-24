# G97 blinds

Each defect put back in a copy of the tree at the round's commit, its guard run (-n 0), the bytes restored.
All 21 went red.

- B1 an arrival skips the trusted-surface guard: `test_w3321_an_arrival` RED (KeyError: 'page')
- B2 an arrival is drawn whatever the validator says: `test_w3321_an_arrival` RED (AssertionError: ('a2a', 'forbidden_prop', {'ok': True, 'source': 'a2a', 'refusals': [], 'actions': [], ...}))
- B3 a message member not known is ignored: `test_w3321_the_messages` RED (AssertionError: ('a2a', 'unknown_key', {'ok': True, 'source': 'a2a', 'refusals': [], 'actions': [], ...}, [{'v)
- B4 an A2A arrival is read with the listener's switch off: `test_w3321_with_a_switch` RED (AssertionError: assert (['schema'] == ['off'])
- B5 an outside surface is drawn while the schema is absent: `test_w3321_with_a_switch` RED (assert (not True))
- B6 the page's iframe may run scripts as this origin: `test_w3321_the_sandbox` RED (assert (1 == 1 and None))
- B7 the sandbox page writes the sender's text unescaped: `test_w3321_the_sandbox` RED (assert ('1 &lt; 2 &amp; &quot;quoted' in '<!doctype html><html><head><meta charset="utf-8"><meta http-equiv="C)
- B8 a surface the schema refuses passes: `test_g97_fu2909_` RED (assert (not True))
- B9 a reference outside the release is passed over: `test_g97_fu2909_` RED (AssertionError: the surface was ok with a reference to another host)
- B10 a release the register refuses reads as pending: `test_g97_fu2909_` RED (assert (not True))
- B11 perform runs a step on anything: `test_g97_fu2911_an_unadmitted` RED (Failed: DID NOT RAISE Refused)
- B12 the step runs outside admit.run: `test_g97_fu2911_an_unadmitted` RED (Failed: DID NOT RAISE Refused)
- B13 the admission order's refusal is passed over: `test_g97_fu2911_an_unadmitted` RED (AssertionError: Regex pattern did not match.)
- B14 any signed-in person presses: `test_g97_fu2911_the_press` RED (Failed: DID NOT RAISE Refused)
- B15 a live key is taken: `test_w3327_any_key` RED (Failed: DID NOT RAISE Refused)
- B16 the recording is opened before the key is read: `test_w3327_any_key` RED (assert [1, 1, 1, 1, 1, 1, ...] == [])
- B17 a request not recorded is answered: `test_w3327_it_answers` RED (AssertionError: assert ({'id': 'pi_st...t': 1250, ...} == {'id': 'pi_st...t': 1250, ...})
- B18 the module can open a connection: `test_w3327_it_answers` RED (AssertionError: {'__future__', 'agentic_core.api.v310.payments', 'agentic_core.interop.commerce', 'json', 'os')
- B19 the switch is on unless told off: `test_w3327_the_switch` RED (Failed: DID NOT RAISE Refused)
- B20 the switch is not protected: `test_w3327_the_switch` RED (AssertionError: assert ('PROCESSOR_SANDBOX' in {'A2A_ENTITIES', 'A2A_LISTEN', 'A2A_OUTBOUND', 'A2A_PUSH', 'ACP)
- B21 the platform's own surfaces may name an acting id: `test_g97_fu2911_an_unadmitted` RED (AssertionError: assert ['action_trusted'] == ['action_unmapped'])
- B22 a recording that does not say its basis is read: `test_w3327_it_answers` RED (Failed: DID NOT RAISE Refused)
- B23 a recording holding a person's record is read: `test_w3327_it_answers` RED (Failed: DID NOT RAISE Refused)

B15 to B20 were run again, all red, after the adapter moved to agentic_core/adapters/.

First pass: B9 and B11 stayed green. B9's defect was written wrongly (it caught a class the library does not raise) and
was rewritten. B11 was a real gap: admit.run's own revalidation refused every forged admission, so perform()'s own check
was never the thing that refused. The guard now also hands perform() a REAL admission of another act (the task's own),
which admit.run would run; B11 is red on it.
