# V45 ROUNDS PREP - the rounds after the Retry 9 assessment (W1500-W1666)

Dated 2026-11-27, written by W1500 from a read-only design pass against bed24e79 (assessment section 36), its queue
re-read against the coordinator's chain through W1263. A WORKING PLAN, not a claim the work is done: the register
(`docs/FOLLOWUPS.json`) and the plan (`docs/FABLE_DELIVERY_PROMPT.md`) stay the source of truth.

THE OWNER'S DECISIONS: decisions 1-21 of the assessment were accepted 2026-11-27: the Owner answered 'I want to go with your recommendations', each as recommended
(section 36 lists them). Decision 3 is done: the competitor hosts were allowed in the cloud environment on
2026-11-27, by the Owner's approval of the proposal (FU-1988). No round below waits on a decision; a round marked Q
rests on one the Owner has taken.

NUMBERING:
- The coordinator's queue keeps W1203-W1263: W1203, W1209, W1205, W1206 and W1202 have landed, and the rest are
  queued in the chain's order (Stage 0).
- New rounds take W1500-W1666, a block no commit subject, tracked document or scratchpad file used on 2026-11-27.
- The registering round keeps the order and renumbers only a number taken since.
- The mapping from the planning documents' own ids is at the end.
- The rows the rounds close are FU ids: W1500 registered the assessment's rows and replaced each planning key here
  by its FU id (FU-1948 to FU-1988).

EVERY ROUND CARRIES:
- a "State checked" table re-read at its HEAD;
- one spine guard whose blinds are each seen red before it lands;
- a K selector;
- a close through scripts/followups.py;
- one review.

No round sets AUTH_ENABLED, SELF_SERVE_SIGNUP, AI_ALLOW_EXTERNAL or REAL_MONEY_ENABLED in the tree. A test that
needs one on sets it in its own process. No round deletes an entity, composes Qur'anic Arabic, scores a recitation,
reprices a past record or claims compliance.

GATE COLUMN:
- R: on the retest path (the Owner's ruling of 2026-11-27);
- Q: rests on an Owner decision of the assessment, taken on 2026-11-27 (none waits);
- A: an Owner act;
- X: an outside party;
- P: a publisher's page, which the session's network may refuse (the 17 hosts of decision 3 were allowed on
  2026-11-27).

A round marked CARRIED is built by the staged round it names and is sized at nothing.

LANES:
- L1, AI fabric and the CEO;
- L2, stores and governance;
- L3, sign-in, privacy and release;
- L4, pages and journeys;
- L5, QEP and the children's tools;
- L6, split by item: L6a Law (P5.18-P5.20), L6b economy and pricing (P5.2, P5.8, P5.9), L6c Care, Education and
  GMP (P5.12, P5.13, P5.15);
- Rec, records.

Every round lands through the chain, one at a time.

GATES:
- G-R, the retest: the R rounds landed and deployed, and the Owner's walk of findings 1-10 finds none again
  (decision 8).
- G-X, the external model: W1242, W1242c and W1258 deployed, then the Owner's acts.
- G-I, the invited stage: the solicitor engaged, W1540, and G-R.
- G-P, the pricing effective date: decisions 1-5 (taken 2026-11-27), W1626-W1635 green, then W1636, the day model C
  opens to new entities (decision 4).
- G-$, any charge: outside this programme.
- G-A, the final audit: every Phase 5 build item closed and W1661-W1663 landed; in December.

## The rounds

**Stage 0 - the coordinator's queue, built and staged; these keep their own numbers (31 rounds, 7.75-15.5 rounds to land).** In the chain's order: W1201, W1206b, W1196, W1199, W1193d, W1210, W1195b, W1234, W1235, W1236, W1237*, W1259, W1238*, W1239*, W1240*, W1241*, W1242*, W1242b*, W1242c*, W1251*, W1253*, W1254*, W1256*, W1257*, W1255*, W1260, W1250, W1258, W1262, W1263, W1261. An asterisk marks a round on the retest path. W1203, W1209, W1205, W1206 and W1202 have landed and are not counted; each queued round's content was read from its own message on 2026-11-27.

**V44 rounds scheduled and not built, numbers kept (22 rows, 22.25-34):** W1211 (FU-1848, P3.30, 1-1.5, L1); W1212 (FU-1849, P3.30, 1-1.5, L2); W1213 (FU-1850, P3.30, 1-1.5, L2); W1214 (FU-1856, FU-1857, P2.41, 1.5-2.25, L2); W1215 (FU-1865, P3.30, 1-1.5, L2); W1216 (FU-1868, P5.18, 1.5-2.25, L6); W1217 (FU-1869, P5.1, 1.5-2.25, L4); W1218 (FU-1859, P4.2, 1-1.5, L3); W1219 (FU-1860, P4.2, 1-1.5, L3); W1220 (FU-1870, P5.10, 1-1.5, L2); W1221 (FU-1870, P5.10, 1-1.5, L2); W1222 (FU-1871, P4.1, 1-1.5, L2); W1223 (FU-1861, P4.5, 1-1.5, L3); W1224 (FU-1878, P4.2, 1-1.5, L3); W1225 (FU-1862, P4.2, 1-1.5, L3); W1226 (FU-1862, P4.2, 1-1.5, L3); W1227 (FU-1863, P4.2, 1-1.5, L3); W1228 (FU-1863, FU-1959, P4.2, 1.25-1.75, L3); W1229 (FU-1854, P3.30, 1-1.5, L2); W1230 ((FU-1843's dependency), P3.32, 0.5-1, L1); W1231 (FU-1868, P5.18, 0.5-1, L6); W1516 (FU-1974, P4.2, 0.5-1, L3/L4).


**Phase A - records (lane Rec): 2 rounds, 2.5-3**

| W-id | From | Title | Item | Rows | Size | Lane | After | Gate |
|---|---|---|---|---|---|---|---|---|
| W1500 | E W1243 (re-scoped) | Retry 9 and the pricing directive assessed (assessment section 36); the assessment's rows registered; the A/B/C evidence table mapped onto existing provenance fields | RECORDS | the assessment's rows FU-1948 to FU-1988 | 1.5-2 | Rec | W1193d, W1234, W1236, W1259 | - |
| W1501 | new (rulings 2026-11-27) | The Owner's rulings of 2026-11-27 recorded where the work reads them (pricing hypothesis, external model, data classes, contact hold, solicitor, credentials, restore drill, TEST records) | RECORDS | FU-1839, FU-1817, FU-1124 notes | 1 | Rec | W1500 | - |

**Phase B - the live site (most rows on the retest path): 5 rounds, 3-4**

| W-id | From | Title | Item | Rows | Size | Lane | After | Gate |
|---|---|---|---|---|---|---|---|---|
| W1502 | E W1244 (M8) | The release image holds every file a route loads: census of runtime file loads against the Dockerfile's COPY list, session_forecast.py included | P4.5 | FU-1951 | 0.5-1 | L3 | W1251 | R |
| W1503 | E W1245 (M8) | A refresh token is retired on use and on a password change (FU-1897's server legs) | P4.1 | FU-1897 | 1-1.5 | L3 | W1253, W1202 | R |
| W1504 | E W1246 (S3) | Genesis asks a second, explicit confirmation before establishing when every stage was floor-served | P5.1 | FU-1952 | 0.5 | L4 | W1254, W1242c | R |
| W1505 | E W1247 | Four small live-site defects: Anatomy [object Object], Education duration, /coe Generate Insight, Religion Dialogue | P5.1 | FU-1948, FU-1949 | 1 | L4 | - | R |
| W1506 | E W1248 | CARRIED by staged W1257, nothing left: Plain words first, technical labels behind a closed details fold, on Native AI, Agent Hub, Genesis and the Governance Method tab | P5.1 | none (its finding was built by staged W1257; no row registered) | 0 | L4 | W1203, W1242b, W1504 | R |

**Phase C - the AI fabric (P3.32, P4.2): 9 rounds, 8-13**

| W-id | From | Title | Item | Rows | Size | Lane | After | Gate |
|---|---|---|---|---|---|---|---|---|
| W1507 | new (H S4, B finding 2) | A caller's prefer_external never puts an external model ahead of a running in-house model on the query path | P3.32 | FU-1953 | 0.5-1 | L1 | W1242, W1210 | - |
| W1508 | E W1251 + F W1300 (M3, M7) | Every remaining AI journey declares what it carries by one per-domain rule; religion, care and the legal matter never leave; one census guard | P4.2 | FU-1937 | 1.5-2 | L1 | W1239-W1242c, W1210 | - |
| W1509 | new (ruling 4) | CARRIED by staged W1261, nothing left: Education may use the external model only after the person confirms adult learners and no child's data; otherwise the floor | P4.2 | FU-1945 (closed by W1261) | 0 | L1 | W1508 | - |
| W1510 | E W1252 | Studio, Forge and the domain-tool form say plainly when no model answered; the floor's internal notes and lens names stay out of answers | P4.2 | FU-1938, FU-1939, FU-1940, FU-1950 | 1.5-2 | L1+L4 | W1508, W1242b, W1238 | R |
| W1511 | E W1253 | The fabric page draws a form's tier, the floor's note and the gate's refusal | P3.32 | FU-1826, FU-1828, FU-1829 | 2-3 | L1 | W1209, W1212 | - |
| W1512 | E W1249 (S16) | Serving by the OLLAMA_MODEL name is said as configured and unpromoted; the licence family from the licence text read | P3.32 | FU-1954 | 1 | L1 | W1203, W1210, W1211, W1242 | Q |
| W1513 | E W1254 | The AI CEO's stated reasoning is labelled as stated, not a trace | P3.32 | FU-1955 | 0.5 | L1 | W1196, W1241, W1211 | - |
| W1514 | E W1255 (conditional, S16) | Per-journey evaluation sets, pinned; the run is the Owner's; each candidate's licence text read first; not now, revisited when a local model is chosen (decision 11) | P3.32 | - | 0-2 | L1 | W1203 | Q |
| W1515 | E W1256 | The Native AI page rendered for P3.32's blocks; P3.32's completion record | P3.32 | P3.32 | 1-1.5 | L1 | W1196, W1230, W1203, W1209, W1511-W1513 | - |

**Phase D - stores, adaptation and isolation inside the entity: 12 rounds, 11.5-20**

| W-id | From | Title | Item | Rows | Size | Lane | After | Gate |
|---|---|---|---|---|---|---|---|---|
| W1517 | E W1257 | The nine stores written in place are written whole, by replace | P3.30 | FU-1912 to FU-1920 | 1.5-2 | L2 | W1210, W1196, W1235 | - |
| W1518 | E W1259 | FU-1851: three read-modify-writes take the store's lock | P5.10 | FU-1851 | 1-2 | L2 | W1209, W1213, W1517 | - |
| W1519 | E W1260 | The document-control ledger is anchored outside its file; a failed save after a seal says so | P3.30 | FU-1964, FU-1965 | 1-1.5 | L2 | W1205, W1206, W1517 | - |
| W1520 | E W1261 | A Change Control decision binds to the digest of the body read | P3.30 | FU-1956 | 1 | L2 | W1218, W1220, W1222 | - |
| W1521 | E W1262 | Regulator reachability census (bundled with W1229) | P3.30 | FU-1957 | 1 | L2 | W1229 | - |
| W1522 | E W1263 | Each genome-ledger block keeps the genome as it stood | P3.30 | FU-1297 | 1-2 | L2 | W1210 | - |
| W1523 | E W1264 | Rendered QEP disclosures | P3.30 | (P3.30 clause) | 1 | L5 | W1236 | - |
| W1524 | E W1265 | Rendered Genesis gate list and Cockpit review-gates panel; PARTIAL disclosures census | P3.30 | (P3.30 clauses) | 1-4 | L4 | W1506 | - |
| W1525 | E W1266 | P2.40 and P2.41 rendered legs (FU-970, FU-969, FU-1136) | P2.40+P2.41 | (P2 clauses) | 1-2 | L4 | W1214 | - |
| W1526 | F W1302 | The C-Suite debate record belongs to one entity and one person | P4.1 | FU-1968 | 0.5-1 | L1 | W1196 | - |
| W1527 | F W1303 | A GMP record is its maker's; the lock covers the whole read-modify-write | P4.1 | FU-1969 | 0.5-1 | L6 | - | - |
| W1528 | F W1304 (S14) | The deliverables store is read whole or refused, written under its lock, capped per owner, and a signed version is never dropped | P5.10 | FU-1970 | 1-1.5 | L2 | - | - |

**Phase E - sign-in readiness and the invited-stage pre-flight: 15 rounds, 14.5-24.5**

| W-id | From | Title | Item | Rows | Size | Lane | After | Gate |
|---|---|---|---|---|---|---|---|---|
| W1529 | E W1267 | The boot reads the users store strictly | P4.1 | FU-1834 | 1-2 | L3 | W1503 | - |
| W1530 | E W1268 | With CORS_ORIGINS unset, writes only from the platform's own origins | P4.1 | FU-1855 | 0.5-1 | L3 | W1202 | - |
| W1531 | E W1269 | An unknown name takes as long as a wrong password; a refused signup counts | P4.1 | FU-1894, FU-1895 | 1 | L3 | W1529 | - |
| W1532 | E W1270 | The stream socket takes the sign-in token | P4.1 | FU-1896 | 1 | L3 | W1202, W1503 | - |
| W1533 | E W1271 | Records owned by account id, not name | P4.1 | FU-1891 | 1.5-2.5 | L3 | W1225, W1531 | - |
| W1534 | E W1272 | Planted instructions change nothing; P5.18 clause 7; no conformance claim | P4.1 | FU-1958 | 1-1.5 | L3 | W1508, W1242 | - |
| W1535 | E W1273 | Password reset by an administrator's command over SSH | P4.1 | FU-1931 | 0.5-1 | L3 | W1529 | Q |
| W1536 | E W1274 | A clinical score used in direct care is held for a person | P4.2 | FU-1887 | 1-2 | L6 | - | Q |
| W1537 | E W1275 | The four invited-stage exceptions mapped and driven | P4.2 | (P4.2 clause) | 1 | L3 | W1536, W1218, W1219 | - |
| W1538 | E W1276 | The children's gate gains a dated Owner release record, closed by default | P5.21 | FU-1929 | 1-2 | L5 | - | - |
| W1539 | E W1277 | A religious-data opt-in record before any production audio; texts to the solicitor | P5.17 | FU-1930 | 1 | L5 | W1236, W1234 | X |
| W1540 | E W1278 | The sign-in readiness round | P4.1 | (P4.1 clauses) | 2-4 | L3 | W1529-W1535, W1203, W1222, W1202 | - |
| W1541 | E W1279 | The P4.1 and P4.2 record rounds | P4.1 | P4.1, P4.2 | 0-2 | Rec | W1540, W1537 | A |
| W1542 | F W1306 | The founder decides whether their own entity may be tended | P4.1 | FU-1971 | 0.5-1 | L4 | W1218 | - |
| W1543 | F W1309 | The isolation census, record-id routes and process-wide stores | P4.1 | FU-1972 | 1.5 | L3 | W1526, W1527 | - |

**Phase F - release: 3 rounds, 1.5-4**

| W-id | From | Title | Item | Rows | Size | Lane | After | Gate |
|---|---|---|---|---|---|---|---|---|
| W1544 | E W1280 | A CI job builds the image, boots it at 1g and polls /health, five routes and /care/tools | P4.5 | - | 0.5-1 | L3 | W1502, W1235 | R |
| W1545 | E W1281 | Development and beta channels: deferred by ruling until the invited stage (decision 12), the ruling recorded | P4.5 | - | 0-2 | L3 | - | Q |
| W1546 | E W1282 | P4.5's completion record | P4.5 | P4.5 | 1 | Rec | W1223, W1544, the Owner's FU-1288 restore | A |

**Phase G - the domains, the entity's people and money, and pricing: 93 rounds, 99.25-175**

| W-id | From | Title | Item | Rows | Size | Lane | After | Gate |
|---|---|---|---|---|---|---|---|---|
| W1547 | E W1283 (M2) | Written recall: the similarity shown at the check and never stored (QEP decision 10); the typed-recall coverage row; the positive source-host check | P5.17 | FU-1960 | 1-1.5 | L5 | W1236 | - |
| W1548 | E W1284 | No model-written Arabic reaches the scholar's queue or a learner | P5.17 | FU-1961 | 0.5-1 | L5 | W1547 | - |
| W1549 | E W1285 | R1: each answer carries its source's credit, register row and passage id | P5.17 | FU-1921, FU-1908, FU-1910 | 1 | L5 | W1548 | - |
| W1550 | E W1286 | R7: a named demo learner left out of counts; a content-role label on every QEP answer | P5.17 | FU-1927 | 1 | L5 | - | - |
| W1551 | E W1287 (M2) | R2: edition and layout correspondence, layout source as ruled (QEP decision 4) | P5.17 | FU-1922 | 1 | L5 | - | P |
| W1552 | E W1288 (M2) | R3: typed recall from the hidden-verse card; a similar-verse drill that judges nothing; 'my teacher set this' as ruled (decision 5) | P5.17 | FU-1923 | 1 | L5 | - | - |
| W1553 | E W1289 | R5: reference listening, reciter and riwayah stated; the listen journey rendered | P5.17 | FU-1925 | 1.5 | L5 | - | A |
| W1554 | E W1290 | The Arabic is never voiced by a synthesised voice | P5.17 | (P5.17 piece 3) | 1-2 | L5 | W1196 | - |
| W1555 | E W1291 | R4: an adult memorisation journey at 375px and desktop, keyboard only | P5.17 | FU-1924 | 1 | L5 | - | - |
| W1556 | E W1292 | R6 'hear yourself': record, replay, discard on the device; no score, no upload | P5.17 | FU-1926 | 2-3 | L5 | - | X |
| W1557 | E W1293 (M2) | R8: practice history after sign-in, kept as facts, no similarity stored (decision 10) | P5.17 | FU-1928 | 1 | L5 | W1540 | - |
| W1558 | E W1294 | FU-1067's private test on granted adult recordings | P5.17 | FU-1067 | 1-3 | L5 | - | X |
| W1559 | E W1295 | Teaching: a first slice of a circle, facts-only teacher view | P5.17 | FU-1934 | 2-6 | L5 | W1540 | X |
| W1560 | E W1296 | Competitions: a personal challenge against one's own past; no placings for children | P5.17 | - | 1-4 | L5 | - | X |
| W1561 | E W1297 | Ld: a lesson record schema and reviewer tracks, no content | P5.17 | FU-1932 | 1 | L5 | - | - |
| W1562 | E W1298 | Le: an offline pack of the Tanzil text; high contrast; reminders | P5.17 | FU-1933 | 1-1.5 | L5 | - | - |
| W1563 | E W1299 | Lh: lessons about the verse shown only once approved | P5.17 | FU-1936 | 1 | L5 | - | X |
| W1564 | E W1300 | P5.17's completion record | P5.17 | P5.17 | 0-1 | Rec | the rounds above or their gated statement | - |
| W1565 | E W1301 | P5.20 clause 3 strict: matched character for character | P5.20 | FU-1885 | 1 | L6 | - | - |
| W1566 | E W1302 | Clause 1: official guidance on request from GOV.UK's content API | P5.20 | - | 1 | L6 | - | P |
| W1567 | E W1303 | Clause 1: one judgment on request from Find Case Law | P5.20 | - | 1-2 | L6 | - | P |
| W1568 | E W1304 | Clause 4 widened: SIs, regulations, codes, neutral citations | P5.20 | - | 1-2 | L6 | - | - |
| W1569 | E W1305 | Clause 5 completed: the routed own-case answer | P5.20 | - | 1-2 | L6 | - | - |
| W1570 | E W1306 | Clause 7 completed: each expectation row names its test | P5.20 | - | 1 | L6 | - | P |
| W1571 | E W1307 | Every work shown is a register row (Pickthall) | P5.20 | FU-1889 | 0.5-1 | L5 | - | P |
| W1572 | E W1308 | Commentary on request, under the Quran Foundation's terms | P5.20 | FU-1081 | 2.5-3 | L5 | - | X |
| W1573 | E W1309 | Screening before a scholar reads; it never approves | P5.20 | - | 2-3 | L5 | - | X |
| W1574 | E W1310 | P5.20's completion record | P5.20 | P5.20 | 0-1 | Rec | - | - |
| W1575 | E W1311 | Education clause 8: routes out read at their pages, each nation stated | P5.12 | - | 1-2 | L6 | - | P |
| W1576 | E W1312 | Clause 4: seven framework rows read or retired | P5.12 | - | 1-2 | L6 | - | P |
| W1577 | E W1313 | The rendered half of clauses 3, 5 and 6 | P5.12 | - | 1-2 | L4 | W1505 | - |
| W1578 | E W1314 | Clause 1: free text handed as material | P5.12 | - | 1.5-3 | L6 | W1195b | - |
| W1579 | E W1315 | The boundary guard and P5.12's completion record | P5.12 | P5.12 | 1-2 | L6 | - | - |
| W1580 | E W1316 | Care RW1: urgent routes from the one list, each step quoted | P5.13 | - | 1-2 | L6 | - | P |
| W1581 | E W1317 | RW2: the urgent box drawn first | P5.13 | FU-1824 | 1 | L4 | - | - |
| W1582 | E W1318 | RW3: nothing only a clinician may say is composed at the risk door | P5.13 | FU-1886 | 1-2 | L6 | W1536 | - |
| W1583 | E W1319 | RW4 and RW5; Care texts read their source's date | P5.13 | FU-1900 | 1.5-2.5 | L6 | - | - |
| W1584 | E W1320 | The stricter reply form; a planted case's other reasons said (before the Owner's second Care run) | P5.15 | FU-1831 part 1, FU-1830 | 1.5-2 | L6 | - | - |
| W1585 | E W1321 | NEWS2 table reuse read against its terms; the Law research tier | P5.15 | FU-1822, FU-1827 | 1-2 | L6 | - | P |
| W1586 | E W1322 | An administrator's route runs the reviewer and writes the clause-2 record | P5.15 | FU-1819 | 1-2 | L6 | - | - |
| W1587 | E W1323 | Clause 8; whether the reviewing model is the composing one | P5.15 | FU-1898, FU-1899 | 2-3 | L6 | - | - |
| W1588 | E W1324 | After the Owner's second run: merge, close FU-1831; P5.15's record | P5.15 | FU-1831 | 1.5-2 | L6 | the Owner's run | A |
| W1589 | E W1325 | A reserved document asked for in other words | P5.18 | FU-1903 | 1-2 | L6 | W1195b | - |
| W1590 | E W1326 | Clause 8: a true sentence naming the execution rows | P5.18 | - | 0.5-1 | L6 | - | - |
| W1591 | E W1327 | Clause 5, the right to occupy | P5.18 | - | 2-4 | L6 | - | - |
| W1592 | E W1328 | Clause 6, equipment arrangements | P5.18 | - | 2-4 | L6 | - | - |
| W1593 | F W1308 | An agreement or asset may say which entity it concerns, never as a party | P5.18 | FU-1973 | 0.5-1 | L6 | - | - |
| W1594 | E W1329 | P5.18's completion record | P5.18 | P5.18 | 0.5-1 | Rec | W1216, W1231, W1534 and the P5.18 rounds | - |
| W1595 | E W1330 | P5.19: sources read or named-not-read; simulated labels; completion | P5.19 | FU-1079, FU-1888 | 1.5-3 | L6 | - | P |
| W1596 | E W1331 | Clauses 1-2: return, and a changed pack reopens review | P5.21 | - | 1-2 | L5 | W1538 | - |
| W1597 | E W1332 | Tool 6: a circle's shared total, numbered children only, built and held | P5.21 | - | 1-2 | L5 | - | - |
| W1598 | E W1333 | Tajwid companion part 1: each rule a person's text; no Arabic typed by the platform | P5.21 | - | 1-2 | L5 | - | - |
| W1599 | E W1334 | Companion part 2: record and listen on the device; no machine score | P5.21 | - | 1-2 | L5 | - | - |
| W1600 | E W1335 | Screens for the five built tools, held behind the gate | P5.21 | - | 1-2 | L5 | - | - |
| W1601 | E W1336 | P5.21's completion record | P5.21 | P5.21 | 0.5-1 | Rec | - | - |
| W1602 | E W1337 | P5.14 clause 1's door and finish step | P5.14 | - | 1-2 | L2 | - | - |
| W1603 | E W1338 | P5.14: pin clause 2; render clause 3; A16 | P5.14 | - | 1.5-3 | L4 | - | - |
| W1604 | E W1339 | P5.14 clause 5: every edit refuses a field it does not take | P5.14 | - | 1-2 | L2 | W1213 | - |
| W1605 | E W1340 | P5.14 clause 6: acts that cannot be undone go through AskPerson; nothing new deletable | P5.14 | - | 1-2 | L4 | - | - |
| W1606 | E W1341 | P5.14 clause 6: the decision cards | P5.14 | - | 1-2 | L4 | - | - |
| W1607 | E W1342 | P5.14 clause 7 designed; constraints census; the one-list census | P5.14 | - | 2-4 | L2 | - | - |
| W1608 | E W1343 | P5.14: the lessons batch's record, read back once the Owner files it | P5.14 | FU-1907 | 0.5-1 | Rec | W1234 | A |
| W1609 | E W1344 | P5.14's completion record | P5.14 | P5.14 | 0.5-1 | Rec | - | - |
| W1610 | E W1345 | P5.8: seats, the record and the route | P5.8 | - | 1-2 | L6 | W1219 | - |
| W1611 | E W1346 | P5.8: seats on the cockpit | P5.8 | - | 1-2 | L4 | - | - |
| W1612 | E W1347 | P5.8: pay runs composed, refused or held (virtual) | P5.8 | - | 1-2 | L6 | - | - |
| W1613 | E W1348 | P5.8: pay runs released through Change Control and posted | P5.8 | - | 1.5-3 | L6 | W1520 | - |
| W1614 | E W1349 | P5.8: the DPIA research drafted for the solicitor | P5.8 | - | 0.5-1 | Rec | - | X |
| W1615 | E W1350 | P5.8: wellbeing as a person's own record, never scored | P5.8 | - | 1.5-3 | L6 | W1540 | X |
| W1616 | E W1351 | P5.8's completion record | P5.8 | P5.8 | 0.5-1 | Rec | - | - |
| W1617 | E W1352 | P5.9 clause 3: correction by reversal | P5.9 | - | 1-2 | L6 | - | - |
| W1618 | E W1353 | P5.9 clause 1: the financial profile, declared and not verified | P5.9 | - | 1-2 | L6 | - | - |
| W1619 | E W1354 | P5.9 clause 2: invoices as records in virtual WST | P5.9 | - | 1-2 | L6 | - | - |
| W1620 | E W1355 | P5.9 clause 2: settlement through a no-threshold hold | P5.9 | - | 1.5-3 | L6 | W1520 | - |
| W1621 | E W1356 | P5.9 clause 4: what is owed and when | P5.9 | - | 1-2 | L6 | - | - |
| W1622 | E W1357 | P5.9 clause 5: funding records in the ruled order | P5.9 | - | 1-2 | L6 | - | - |
| W1623 | E W1358 | P5.9 clause 6: the read-only view; completion | P5.9 | P5.9 | 2-4 | L6 | - | - |
| W1624 | E W1360 | P5.2: a priced deliverable sold in virtual WST; P5.2's completion record (after the pricing rounds) | P5.2 | (P5.2 pieces) | 2-4 | L6 | W1627 | - |
| W1625 | E W1361 (M4, S11, S12) | The pricing assessment recorded in section 36 (not docs/business): the competitor register labelled NOT READ AT SOURCE, the six models, three ASSUMED scenarios, the reversal of the subscription decline stated | P5.2 | FU-1980 | 1-1.5 | Rec | W1500 | P |
| W1626 | G W1400 (M5) | The price catalogue: one versioned file holding today's ruled terms; the old names derived from it (an AST leg proves it) | P5.2 | FU-1944 | 1.25-1.5 | L6 | nothing in this programme | - |
| W1627 | G W1401 | Every record made under a price names its version; legacy records read as UNRECORDED, read as v1 (carries F W1305) | P5.2 | FU-1944 | 1 | L6 | W1626, W1216, W1217 | - |
| W1628 | G W1402 | The quote engine, in integer pence; the Genesis price built by it | P5.2 | FU-1944 | 1-1.5 | L6 | W1627 | - |
| W1629 | G W1403 | The fee, the generation price and the formula become modes; v1 byte-identical | P5.2 | FU-1944 | 1 | L6 | W1628 | - |
| W1630 | G W1404 (S15) | Usage per entity per UTC month by model class, from the one producer; both Haiku 5.5 bands | P5.2 | FU-1975 | 1-1.5 | L2 | W1210, W1211 | - |
| W1631 | G W1405 (M6) | The pricing page, estimator and Genesis panel, read-only; no operating price shown to anyone but an administrator until P5.5 is amended in words | P5.2 | FU-1976 | 1-1.5 | L4 | W1628, W1201 | - |
| W1632 | G W1406 | The cockpit's terms and usage panel, and the Owner's catalogue view | P5.2 | FU-1976 | 1 | L4 | W1630, W1631, W1218 | - |
| W1633 | G W1407 (S7) | Model C entered as v2, owner-ruled 2026-11-27 as a hypothesis, no effective date; seen by administrators only | P5.2 | FU-1944 | 0.5-1 | L6 | W1629, W1625; the 2026-11-27 ruling (met) | - |
| W1634 | G W1408 (S5) | Billable months on a test catalogue: a month counts if the entity was operable at any time in it; the choice record | P5.2 | FU-1977 | 1-1.5 | L6 | W1633 | - |
| W1635 | G W1409 (S6) | The fair-use ceiling sends an entity's own work to the floor; an unreadable tally fails closed to the floor | P3.32 | FU-1978 | 1 | L1 | W1242, W1630 | - |
| W1636 | G W1410 (M6) | The effective date recorded as the day this round lands (decision 4); v2 open to new entities; v1 kept; P5.5 as amended in words by W1501 (decision 2) | P5.2 | FU-1944 | 0.5-1 | L6 | W1634, W1635, W1501 | Q |
| W1637 | G W1411 | What the catalogue would bill, administrators only, labelled HYPOTHETICAL | P5.2 | FU-1976 | 0.5 | L6 | W1632 | - |
| W1638 | G W1412 | Reconciliation and the rollback drill (read-only script) | P5.2 | FU-1979 | 0.5-1 | L6 | W1627 | - |
| W1639 | G W1413 | The pricing completion census: no literal, no payments import, no Domain imports pricing | P5.2 | FU-1944 | 0.5 | L6 | W1626-W1638 | - |

**Phase H - P5.1, one tenant measured, and the entity's own integration: 14 rounds, 10.5-20.5**

| W-id | From | Title | Item | Rows | Size | Lane | After | Gate |
|---|---|---|---|---|---|---|---|---|
| W1640 | E W1363 | Fixture-capture scripts tracked under scripts/round_tools/ | P5.1 | FU-1963 (RTR-1) | 1 | L4 | - | - |
| W1641 | E W1364 | The blinds tool restores on SIGTERM; test_w708's restores use monkeypatch | P5.1 | FU-1966, FU-1967 (RTR-5, RTR-6) | 1 | L4 | - | - |
| W1642 | E W1365 | FU-301 diagnosed; FU-417, FU-1071, FU-1072, FU-1085 closed as not reproduced | P5.1 | FU-301, FU-417, FU-1071, FU-1072, FU-1085 | 1-4 | L4 | - | - |
| W1643 | E W1366 | FU-399: classify the spine tests that read a .tsx | P5.1 | FU-399 | 0-1 | L4 | - | - |
| W1644 | E W1367 | FU-399: convert by reach, part 1 | P5.1 | FU-399 | 0-1.5 | L4 | - | - |
| W1645 | E W1368 | FU-399: convert by reach, part 2 | P5.1 | FU-399 | 0-1.5 | L4 | - | - |
| W1646 | E W1369 | CARRIED by staged W1256, nothing left: The Synthesis Studio offers a start without an ingest | P5.1 | none (its finding was built by staged W1256; no row registered) | 0 | L4 | W1510 | R |
| W1647 | F W1301 (M3) | An established entity's pending sections composed once a model serves, by the per-domain rule; the floor never writes them | P5.1 | FU-1983 | 1.5 | L4 | W1508, W1217 | - |
| W1648 | F W1307 | The Cockpit's Domains tab: every Domain free, the records that concern the entity, each tool's tier | P5.1 | FU-1981 | 1-1.5 | L4 | W1527, W1593, W1219 | - |
| W1649 | F W1310 | An objective asks the Instrument Cell what would deliver it, and the founder runs it | P5.1 | FU-1981 | 1 | L4 | - | - |
| W1650 | new (H S13) | Between entities: the marketplace, internal contracts and the capital fund read for isolation; rows registered | P5.1 | FU-1982 | 0.5-1 | L2 | W1543 | - |
| W1651 | E W1370 + F W1311 | The one-tenant journey guard, and every legal form (10) and domain (6) as two people, read back from every store | P5.1 | (P5.1 piece 1) | 1.5-2.5 | L4 | W1217, W1504, W1624 | - |
| W1652 | E W1371 | The journey's summary, stage by stage | P5.1 | (P5.1 piece 2) | 1-2 | L4 | - | - |
| W1653 | E W1372 | P5.1's completion record | P5.1 | P5.1 | 1 | Rec | - | - |

**Phase I - P5.10, then the final audit (P5.22): 13 rounds, 12.5-27.5**

| W-id | From | Title | Item | Rows | Size | Lane | After | Gate |
|---|---|---|---|---|---|---|---|---|
| W1654 | E W1373 | BOUNDARY: 'ISO 9001-aligned' and the clause mappings removed from served text | P5.10 | FU-1884 | 1 | L2 | - | - |
| W1655 | E W1374 | Clause 1 at every audit; clause 2's guard | P5.10 | - | 1-3 | L2 | - | - |
| W1656 | E W1375 | Clause 3 hotspot, part 1: one source per fact (vsb.py, genesis.py) | P5.10 | FU-991 | 1-2.5 | L2 | W1216, W1217, W1519 | - |
| W1657 | E W1376 | Clause 3 hotspot, part 2 (GenesisJourney.tsx) | P5.10 | FU-991 | 1-2.5 | L2 | - | - |
| W1658 | E W1377 | Clause 6: pages rendered from the journey's state | P5.10 | FU-992 | 1-2 | L4 | - | - |
| W1659 | E W1378 | Clause 8: the triage rule | P5.10 | - | 1-2 | Rec | - | - |
| W1660 | E W1379 | FU-1036 moved or closed; FU-1060 measured; P5.10's record | P5.10 | FU-1036, FU-1060 | 0.5-1.5 | Rec | - | - |
| W1661 | E W1380 | FU-993 calibration kit: planted defects and false findings | P5.22 | FU-993 | 1-2 | L2 | - | - |
| W1662 | E W1381 | FU-993: a two-assessor mode | P5.22 | FU-993 | 1-2 | L2 | - | - |
| W1663 | E W1382 | FU-993: the rates script | P5.22 | FU-993 | 1 | L2 | - | - |
| W1664 | E W1383 | The ledger renderer, the local boot path, the instrument's blinds | P5.22 | FU-1901 | 1-4 | Rec | the calibration rounds | - |
| W1665 | E W1384 | The floor-configuration run: census, partition, 29 slices | P5.22 | FU-1086 | 1-2 | Rec | every Phase 5 build item closed (December) | - |
| W1666 | E W1385 | Join the configurations, edition 18, close FU-1086 | P5.22 | FU-1086 | 1-2 | Rec | the Owner's local run or its dated reason | A |

## The mapping table

Every id the three planning documents of the Retry 9 checks used (E, the rounds; F, the VSB entity; G, the pricing
architecture), and the merged W-id that carries it.

| Document | Its id | Merged W-id |
|---|---|---|
| E | W1243 | W1500 |
| E | W1244 | W1502 |
| E | W1245 | W1503 |
| E | W1246 | W1504 |
| E | W1247 | W1505 |
| E | W1248 | W1506 |
| E | W1249 | W1512 |
| E | W1251 | W1508 |
| E | W1252 | W1510 |
| E | W1253 | W1511 |
| E | W1254 | W1513 |
| E | W1255 | W1514 |
| E | W1256 | W1515 |
| E | W1257 | W1517 |
| E | W1259 | W1518 |
| E | W1260 | W1519 |
| E | W1261 | W1520 |
| E | W1262 | W1521 |
| E | W1263 | W1522 |
| E | W1264 | W1523 |
| E | W1265 | W1524 |
| E | W1266 | W1525 |
| E | W1267 | W1529 |
| E | W1268 | W1530 |
| E | W1269 | W1531 |
| E | W1270 | W1532 |
| E | W1271 | W1533 |
| E | W1272 | W1534 |
| E | W1273 | W1535 |
| E | W1274 | W1536 |
| E | W1275 | W1537 |
| E | W1276 | W1538 |
| E | W1277 | W1539 |
| E | W1278 | W1540 |
| E | W1279 | W1541 |
| E | W1280 | W1544 |
| E | W1281 | W1545 |
| E | W1282 | W1546 |
| E | W1283 | W1547 |
| E | W1284 | W1548 |
| E | W1285 | W1549 |
| E | W1286 | W1550 |
| E | W1287 | W1551 |
| E | W1288 | W1552 |
| E | W1289 | W1553 |
| E | W1290 | W1554 |
| E | W1291 | W1555 |
| E | W1292 | W1556 |
| E | W1293 | W1557 |
| E | W1294 | W1558 |
| E | W1295 | W1559 |
| E | W1296 | W1560 |
| E | W1297 | W1561 |
| E | W1298 | W1562 |
| E | W1299 | W1563 |
| E | W1300 | W1564 |
| E | W1301 | W1565 |
| E | W1302 | W1566 |
| E | W1303 | W1567 |
| E | W1304 | W1568 |
| E | W1305 | W1569 |
| E | W1306 | W1570 |
| E | W1307 | W1571 |
| E | W1308 | W1572 |
| E | W1309 | W1573 |
| E | W1310 | W1574 |
| E | W1311 | W1575 |
| E | W1312 | W1576 |
| E | W1313 | W1577 |
| E | W1314 | W1578 |
| E | W1315 | W1579 |
| E | W1316 | W1580 |
| E | W1317 | W1581 |
| E | W1318 | W1582 |
| E | W1319 | W1583 |
| E | W1320 | W1584 |
| E | W1321 | W1585 |
| E | W1322 | W1586 |
| E | W1323 | W1587 |
| E | W1324 | W1588 |
| E | W1325 | W1589 |
| E | W1326 | W1590 |
| E | W1327 | W1591 |
| E | W1328 | W1592 |
| E | W1329 | W1594 |
| E | W1330 | W1595 |
| E | W1331 | W1596 |
| E | W1332 | W1597 |
| E | W1333 | W1598 |
| E | W1334 | W1599 |
| E | W1335 | W1600 |
| E | W1336 | W1601 |
| E | W1337 | W1602 |
| E | W1338 | W1603 |
| E | W1339 | W1604 |
| E | W1340 | W1605 |
| E | W1341 | W1606 |
| E | W1342 | W1607 |
| E | W1343 | W1608 |
| E | W1344 | W1609 |
| E | W1345 | W1610 |
| E | W1346 | W1611 |
| E | W1347 | W1612 |
| E | W1348 | W1613 |
| E | W1349 | W1614 |
| E | W1350 | W1615 |
| E | W1351 | W1616 |
| E | W1352 | W1617 |
| E | W1353 | W1618 |
| E | W1354 | W1619 |
| E | W1355 | W1620 |
| E | W1356 | W1621 |
| E | W1357 | W1622 |
| E | W1358 | W1623 |
| E | W1360 | W1624 |
| E | W1361 | W1625 |
| E | W1363 | W1640 |
| E | W1364 | W1641 |
| E | W1365 | W1642 |
| E | W1366 | W1643 |
| E | W1367 | W1644 |
| E | W1368 | W1645 |
| E | W1369 | W1646 |
| E | W1370 | W1651 |
| E | W1371 | W1652 |
| E | W1372 | W1653 |
| E | W1373 | W1654 |
| E | W1374 | W1655 |
| E | W1375 | W1656 |
| E | W1376 | W1657 |
| E | W1377 | W1658 |
| E | W1378 | W1659 |
| E | W1379 | W1660 |
| E | W1380 | W1661 |
| E | W1381 | W1662 |
| E | W1382 | W1663 |
| E | W1383 | W1664 |
| E | W1384 | W1665 |
| E | W1385 | W1666 |
| F | W1300 | W1508 |
| F | W1301 | W1647 |
| F | W1302 | W1526 |
| F | W1303 | W1527 |
| F | W1304 | W1528 |
| F | W1306 | W1542 |
| F | W1307 | W1648 |
| F | W1308 | W1593 |
| F | W1309 | W1543 |
| F | W1310 | W1649 |
| F | W1311 | W1651 |
| G | W1400 | W1626 |
| G | W1401 | W1627 |
| G | W1402 | W1628 |
| G | W1403 | W1629 |
| G | W1404 | W1630 |
| G | W1405 | W1631 |
| G | W1406 | W1632 |
| G | W1407 | W1633 |
| G | W1408 | W1634 |
| G | W1409 | W1635 |
| G | W1410 | W1636 |
| G | W1411 | W1637 |
| G | W1412 | W1638 |
| G | W1413 | W1639 |

Not carried as their own rounds: E W1359 -> carried by G W1400 + W1401 (merged W1626, W1627); E W1362 -> replaced by G W1407-W1410; F W1300 -> merged into W1508; F W1305 -> replaced by G W1401 (W1627); F W1311 -> merged into W1651.

Dated 2026-11-29 (W1739, merged round M23): W1730-W1739 carry V45's W1510, W1511, W1519, W1524, W1528, W1581-W1585 in part, W1642, W1643, W1660 and V44's W1213, W1217, W1220, W1221, so none is built twice: W1730 carries W1511; W1731 W1510; W1732 two rows of W1584 and W1585; W1733 W1581, W1582 and a row of W1583; W1734 W1528 and V44's W1213; W1735 W1519; W1736 V44's W1217; W1737 V44's W1220 and W1221; W1738 W1524 and W1643; W1739 W1642 and W1660.
