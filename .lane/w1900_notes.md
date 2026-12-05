# W1900 builder's notes: second factor, admin console, tester-record key, sign out everywhere

## What was built

**Second factor (P6.1 clause 1)**: `agentic_core/auth/second_factor.py` (new), hooks in `agentic_core/auth/core.py`.
- An authenticator app's time-based codes (RFC 6238/4226 with hmac and hashlib only). Codes are 6 digits on 30 s steps, accepted one step either side. A code reused in its step is refused, because the last step used is stored. No SMS, email or outside service is involved.
- The secret is kept encrypted (Fernet) with `second_factor.key`, beside the JWT secret.
- Enrolling is opt-in for every account except a viewer (a viewer writes nothing, W686). It is required for an administrator's account and for one on the scholar roster.
- Enrolment works as follows:
  - `POST /api/v1/auth/second-factor/enrol` shows the secret once.
  - `POST .../confirm` takes a right code and answers ten recovery codes once, with `shown_once`. The codes are kept as SHA-256 and each works once.
  - Confirming ends every sign-in the account held.
  - `GET .../status` answers only a count of codes left, never a code, secret or hash.
- Sign-in for an enrolled account:
  - The password step (`POST /api/v1/auth/token`) answers a 401 with `second_factor_needed` and a five-minute step token. That token is refused as a bearer anywhere else.
  - `POST .../verify` (public, declared in `docs/PUBLIC_ROUTES.json`) takes the step token and a code or a recovery code, and only then hands out the pair. It shares the sign-in's attempt limits, keyed by name and by address.
- An administrator's or rostered scholar's account with no factor reaches only its enrolment, `/me` and sign-out-everywhere (`core._refuse_until_second_factor`), by token and by API key alike. An API key is made only in a verified sign-in.
- **Lock-out path**: `python -m agentic_core.auth.second_factor reset NAME`, on the machine. It asks for the name again, clears the factor, ends every sign-in and records the act. From the console, an administrator resets only a non-administrator's factor. Nobody resets an administrator's factor over HTTP.
- **Frontend**:
  - `Login.tsx` has a code step: nothing is sent until a code is typed, and "Use a recovery code" is offered. An account that must enrol is sent to `/settings?security=enrol`.
  - `components/SecurityPanel.tsx` is new and sits in Settings. It shows status, enrol (secret shown once), confirm, recovery codes shown once and held in the panel's state only, and sign out everywhere.

**Admin console (P6.2 clause 1)**: `agentic_core/api/qep_admin.py` (new, `/api/v1/qep/admin`), and `pages/qep/AdminConsole.tsx` (new, `/admin-console`, linked from Accounts).
- **Accounts and roles**: no secret or hash is shown. A role change is audited. Roles go to user, viewer or reviewer only, never to or from an administrator. The roles of review, child and synthetic accounts are never changed.
- **Suspension**: reversible and done under the administrator's name. It ends every sign-in and removes nothing, and sign-in then says so with the date. API keys are kept but refused while it lasts.
- **Settings**: a fixed list of keys (platform_name, default_language, notice). None is a switch or a release, and any other key is refused.
- **Audit history**: the append-only `admin_actions.jsonl`. Each act is written under the users lock before the change itself. It holds who, on whom, what, before, after and when, and never a secret, hash or code.
- **Who may use it**: only an administrator reads or acts. A reviewer's account is refused the reads with `REVIEWER_READS_NOT`, and the five acts are in `core.REVIEWER_REFUSED`. A user's, a viewer's and a child's account are refused. Another person's name answers like an unknown one (W324). With sign-in off, the reads say so and every act is refused (409).
- Retention: `second_factor.json` is erased by account id. `admin_actions.jsonl` is erased by replacing the person's name, so each act is kept. Both are in `retention.ERASERS` and `docs/RETENTION_REGISTER.json`.

**Rider: the tester-record key (FU-2098)**, `core.tester_labels`, `labelled` and `labelled_models`.
- Every list and count over the stores the reviewer-record mark covers now says which records a tester made, and that they are AI-simulated. That covers projects (list and stats), deliverables, change control, marketplace listings, ingestion uploads, synthesis history and business plans.
- A record whose tester account is gone is still said AI-simulated (in doubt).
- A list holding no tester's record answers exactly as before.

**Rider: sign out everywhere (FU-2056)**: Settings' security panel offers W1710's route with sign-in on. It says what the route ends and what it keeps, asks once, renders the route's own answer, then sends the person to sign in.

**Rows**:
- Registered by title: FU-2200 (high, tier 1, P6.1) and FU-2201 (medium, tier 2, P6.2).
- Closed by W1900: FU-2200, FU-2201, FU-2098 and FU-2056, each with an "Its title: ..." close note naming its guards.
- `FABLE_DELIVERY_PROMPT.md` and the living plan were re-rendered.

**Guards** (appended to `integration_tests/test_mvp_spine.py`):
- `test_w1900_a_second_factor_guards_sign_in_and_the_admin_console_acts_only_under_the_admins_name_and_removes_nothing` (L1-L9)
- `test_w1900_a_testers_records_are_said_ai_simulated_on_every_list_and_count_that_reads_the_stores_fu1991_covers`
- `test_w1900_settings_offers_sign_out_everywhere_saying_what_it_ends_and_keeps_in_the_routes_own_words`
- Rendered tests: `Login.test.tsx` (code step), `Settings.test.tsx` (security panel), `pages/qep/AdminConsole.test.tsx` (new).

**Blinds**:
- `.lane/blinds_w1900.py` has 17 (the brief's lines plus the riders).
- `.lane/blinds_w1900_vitest.py` has 7.
- Each restores its file byte for byte, and `--dry` checks every blind's text is in the tree once.

## Decisions for the reviewers

1. **The test-only switch.** `second_factor.REQUIRED_ENFORCED` is True in the product. About 60 older guards sign in as an administrator with no factor. An autouse conftest fixture turns enforcement off by monkeypatch for every test whose name does not start with `test_w1900_`, and `retention_drive.py` does the same inside its own subprocess. The W1900 guard asserts the switch is True. Nothing is set in the tree's environment.
2. **The password step answers 401 `second_factor_needed`, not 200.** An older client that reads `access_token` from a 200 is never handed an undefined token.
3. **Confirming enrolment ends every sign-in.** The tokens held before carry no `sf` claim.
4. **A holder cannot remove their own factor from a page.** The reset (on the machine, or from the console for a non-administrator) is the only way. A stolen session therefore cannot strip the factor.
5. **A viewer cannot enrol.** W686 refuses every viewer write, and enrolling is a write.
6. **A reviewer's account neither reads nor acts in the console.** The brief forbids a reviewer acting. W1672 also holds that a reviewer reads only its own records, and the console lists other people's accounts and acts, so the reads are refused too (`REVIEWER_READS_NOT`). FU-2201's acceptance line was worded to match.
7. **What the console never changes.** It never grants or removes the administrator role, never changes the role of review, child or synthetic accounts, and never resets an administrator's factor. An administrator is made, and reset, on the machine.
8. **With sign-in off, the token route skips the factor.** There is no account to guard in single-user mode.
9. **A tester's record whose account is gone is said AI-simulated.** In doubt, a record is not taken for a real user's evidence.
10. **A list with no tester's record answers unchanged.** No key is added, so old clients and pins see no difference.
11. **Suspension keeps API keys and refuses them while it lasts.** Nothing is removed. Lifting the suspension restores them.
12. **The frontend tests use answers written in the routes' shape, not captured ones.** The shipped store has sign-in off, and these pages need it on. Each test says so in its header.
13. **Pins moved on purpose, each with a dated comment ("moved on purpose 2026-12-05: W1900 ...")**:
    - W1672: the reviewer-refused census goes from 45 to 50.
    - W1710: the census of tolerant-read callers gains `tester_labels`, and the FU-2056 row is now done by W1900.
    - W1673: `qep_admin.py` is declared as a reader of a tester's fields.
    - W1950: the /me key set gains `second_factor`.
    - W683: the public write routes gain `/second-factor/verify`.
    - W692: `public_that_write` goes from 4 to 5.
    - W1719: the recipe "username" is added.
    - `Sidebar.reviewer.fixture.json`'s /me bodies gain `second_factor` in the route's shape, and the INDEX entry lists W1900.
14. **`./pages/qep` joins the platform slice** of `docs/AUDIT_SLICES.json` (W970/W977).

## Checks

| command | result |
|---|---|
| `pytest -k "test_w1900_"` (3 guards) | 3 passed |
| `python .lane/blinds_w1900.py` (17 blinds, run as 1-8, 8-12, 1-7 + 13-17) | 17 RED, each at its own assertion; tree restored (`--dry` ok) |
| `python .lane/blinds_w1900_vitest.py` (7 blinds) | 7 RED; tree restored |
| `pytest -k` census: w1730, w469, w749, w1746, w1738 (after `page_guard_census.py --write`), w1696, w959, w1719, w1716, w970, w977, w967 | all passed (16 incl. W1900's) |
| `pytest -k` w499, w909, w1143_no_document, w868, w2400, w2401, w1819, w1672, w1198, w1711, w1750, w1950, w686, w1710 | 16 passed |
| `pytest -k` K line: w1717, w1075, w692, w943, w1958, w683, w693 | 14 passed |
| `pytest -k test_w1673_` | FAILED, base red: `agentic_core/api/science.py` (W2300, untouched here) is an undeclared reader. It fails the same way on a clean export of HEAD. |
| `pytest -k test_w1769_` | FAILED, environment: pytest 9.1.1's `MonkeyPatch.undo()` leaves a bound method in an instance's `__dict__`. A bare class reproduces it with no repo code, and the result depends on test order. |
| `python scripts/followups.py check` | ok, 1698 rows, 242 plan items |
| `python scripts/literal_outcomes.py` | ok, 831 handlers |
| `python scripts/readme_figures.py --check` | ok |
| `python -m agentic_core.privacy_facts --check` | ok, 7 facts |
| `python scripts/quran_content_scan.py` | ok, no new unclassified Arabic run |
| `python scripts/page_guard_census.py --check` / `--write` | ok / written |
| `python scripts/auth_perimeter.py` | 0 undecided |
| `npm ci` (with the CA and onnxruntime-CUDA-skip env) | ok |
| vitest per touched file (Login, Settings, AdminConsole, Accounts, Sidebar) `--no-cache --no-file-parallelism` | 5 files, 36 tests passed; re-run after last comment edits: 4 files, 31 passed |
| full vitest suite, once | 263 files, 1378 tests passed |
| `npx tsc --noEmit` | exit 0 |
| `npx vite build` | built; its git-ignored `dist/` was removed afterwards, because a built `dist/` mounts `/{full_path:page}` and turns W1719 red |
| grep for FU ids in new code and served text | none, except the rider row's exact title, which the guard finds the row by |
