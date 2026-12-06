# Testing

## Match explanation review

`tests/test_fp16_match_explanation.py:13` verifies that opening the explanation leaves both decisions locked, one Member’s acknowledgment stays private, and bilateral acceptance opens a Conversation. The rollout test at `:51` covers an existing acceptance. The regression at `:74` changes a shared profile fact and verifies that an old text version cannot be acknowledged from a second tab, even after the new text has been opened.

## Returning to a pending Match

`frontend/tests/matching.spec.js:56` opens Home in the returning Member’s authenticated browser after their first acceptance. It selects Matches, checks the waiting message, and checks that the Conversation link is absent. After the other Member accepts, both browsers receive a link to the same Conversation. The first run against the shipped UI failed because it had no Home navigation control. The same scenario opens the Match details sheet at `frontend/tests/matching.spec.js:27`, checks its safe text projection, dismisses it with Escape, verifies focus restoration, and submits each independent decision through the sheet.

**Current evidence:** 742 Python tests pass locally: 720 product/domain/application/transport/storage/boundary cases and 22 tooling cases; 152 PostgreSQL variants were skipped locally and are collected for disposable-database CI. T9 browser evidence is below. The22 Python tooling cases include five benchmark-client guard regressions. T1 merged with401 after Windows CI passed on final head `6066868`, preserved by merge commit `4f9ca80`. Windows checks run Ruff, assumption validation and pytest. T1 adds identity/profile/projection, opaque private values and the exact unwrap boundary; T3 supplies only a fictional same-origin HTTP/React demo; T6 admission/session/own-profile APIs and minimal registration/session UI are tested; T7 provides a minimal Conversation reader/composer; T10 adds local anonymous Match display and bilateral Conversation opening; deployed Conversation checks and remaining product flows are pending. **Coverage stays 3 of 6 rules domain-level, 0 of 6 end-to-end. Rule 5 is partial.**

`tests/test_fp08_publication.py:11` covers the new-proposal gate for draft-only summaries and five-photo collections. The same test verifies an existing Match and Conversation remain accessible, and that the sixth stored photo restores eligibility when an approved summary exists.

## How to run

```powershell
.venv\Scripts\python.exe scripts/check.py
```

Pure domain tests use no live provider/database or system clock. Repository tests use owned SQLite or disposable loopback PostgreSQL; browser fixtures seed deliberately old fictional delivery timestamps; exact time-boundary assertions use the injected Clock. Injected Clock tests pin delivery/admission time behavior. Logging tests capture diagnostics; bounded parser/predicate subprocesses enforce generous regression deadlines, not latency claims. The AST tests inspect source for purity and the private extraction boundary. Tooling tests do not increase rule coverage.

## Rules → tests

| # | Rule | Current evidence (`file:line`) | Proven / remaining |
| --- | --- | --- | --- |
| 1 | Invite-only | `tests/test_invite_redemption.py:123`, `:133`, `:138` | Single-use/unknown/invalid Invite refusal; T6 admission/API tests add pre-vetting Invite checks, atomic redemption and role gates; T9 verifies Admin Invite issuance and the single-use flow locally (`tests/test_t9_admin_http.py:10`, `frontend/tests/admin.spec.js:3`). |
| 2 | Vetting never rejects | `tests/test_vetting.py:42`, `:58`, `:64`, `:70`, `:76` | Closed Verdict and safe wrapper; T6 implements human admission decisions; T9 checks the local Admin console; deployed admission evidence and any optional real model remain pending. |
| 3 | Moderated delivery — **partial** | `tests/test_t7_assessment.py:18`, `tests/test_t7_application.py:46`, `tests/test_t7_http.py:26` | Human-review baseline, delivery isolation, retry, release/discard/audit locally verified. T9 verifies the local Admin queues; the deployed complete-rule path is pending. No real-model accuracy claim. |
| 4 | Consensual Reveal — **partial** | `tests/test_t8_reveal.py:32`, `:63`, `:119`; `tests/test_t8_application.py:67`; `tests/test_t8_http.py:18` | Eligibility, actual delivery time, bilateral/withdrawable consent, atomic completion/audit and local UI verified. Deployed complete-rule path remains pending. |
| 5 | Anonymity before Reveal — **partial** | `tests/test_member_identity_red.py:107`, `:119`, `:189`, `:508`; `tests/test_opaque_private_values.py:23`, `:39`, `:144`, `:165`, `:179`; `tests/test_private_unwrap_boundary.py:62` | Exact view shape, graph/serialization canaries, pair isolation, owner checks and opaque scalars/authorized payload. In-memory Conversation state authority is covered by T2 (`tests/test_conversation.py:211`); Explicit storage round trips are covered by T5; T6 covers session/own-profile authority; T7/T8 cover pair-authorized Conversation display, moderated transport and consent locally; T10 pins the anonymous Match payload and cross-pair history. Full deployed privacy checks remain pending. |
| 6 | Age gate | `tests/test_invite_redemption.py:56`, `:61`, `:70`, `:79`, `:93`, `:106`, `:114`, `:152` | 18+ before consume, birthday/leap boundaries and injected Clock; T6 tests age-gated registration/admission integration; deployed flow evidence remains pending. |

**How many rules are tested?** Rules 1, 2 and 6 have existing domain-level evidence; 3/6 domain, 0/6 E2E. Domain privacy improvements do not mark Rule 5 done.

## T1 privacy/profile evidence

- Exact pre-Reveal `{pseudonym, values_profile}` and revealed `{pseudonym, values_profile, legal_name, email, phone}` field/key sets; DOB never enters a Match payload. No photos.
- Profile writes: seven distinct validation failures in order, stable code sets, 1-5 distinct frozenset selections, trimmed NFKC About at 280 code points, no controls/truncation, shared scanner then whole-word self-name checks. See `tests/test_member_identity_red.py:302`, `:309`, `:339`, `:535`, `:665`.
- Own-name tokens use normalized names/email-local parts of length >=3; Pseudonyms use substrings and About whole words. Mark/market accepted; Will/will remains a documented rephraseable false positive. Unicode/casefold/token and long-input evidence: `tests/test_member_identity_red.py:419`, `:442`, `:571`.
- Opaque scalar rendering/equality/native-operation/export tests: `tests/test_opaque_private_values.py:23`, `:39`, `:58`, `:79`, `:90`, `:110`, `:128`. Unhashable values; plain-field constructors wrap without caller hand-wrapping.
- Distinctive DOB canaries include ISO, DMY, MDY, English display, date repr and pickle state/decoded values; positive controls demonstrate actual detection (`tests/test_member_identity_red.py:482`, `:617`). Pre-Reveal tests inspect dict/slots, pickle/roundtrip, asdict, JSON and references. Private records/scalars instead refuse generic export (`:638`). Logs/tracebacks/errors are scanned (`tests/test_opaque_private_values.py:179`).
- Exact unwrap allowlist and deliberately violating fake modules: `tests/test_private_unwrap_boundary.py:62`, `:75`. The guard catches direct loads, aliases and literal getattr; deliberate reflective access/dynamic indirection is not prevented. Allowed code can intentionally extract data; review remains required.

## T1 red/green and mutation evidence

The test-only commit preceded the measured skeleton: 219 failed/106 passed, with 178 direct NotImplementedErrors and 41 assertions (one wrapped a child NotImplementedError). Every passing T1 control was classified in `docs/audit/t1-skeleton-red.md`. Five separate implementation cycles reached 325 green. The approved opaque refinement then showed 39 failed/35 passed against old scalars, including actual native JSON/format leaks, before separate text/date green commits reached **401 passed**. No tests were loosened; wrapper-comparison refinements and full legacy diffs are recorded in `docs/audit/`.

Run `.venv\Scripts\python.exe scripts/check_t1_mutations.py` separately: it temporarily rewrites one fault at a time, rejects collection/setup-error kills and restores exact bytes in finally. Do not run concurrent source-mutating checks. Results table: `docs/audit/t1-mutation-results.md`; raw results: `t1-mutation-results.json`. This does not prove unlisted faults impossible. The existing slice-1/2 mutation tables below are historical baseline evidence, not current counts.

## The leap-day rule

Someone born on 29 February is treated as having their birthday on 28 February in non-leap years. In 2026 (not a leap year) they turn 18 on 2026-02-28, not 2026-03-01. Both dates are tested at `tests/test_invite_redemption.py:93` and `:106`; the clamp is implemented at `src/vaeil/domain/invite.py:73`.

## Identifier detection is heuristic

Rule 5's guarantee is about what the system displays and sends: a Member's real name, photo, or contact details are never shown to a Match outside a Reveal. Detection is a safety net for text Members type. It returns a result — clean, or flagged with a reason — and does not decide delivery; a flagged Message is Escalated by the moderation slice, delivered, and reviewed by an Admin. A clean scan is not proof of anonymity. Known limits:

- numbers spelled out in words, e.g. "nine eight seven six five four three two one zero";
- obfuscations the patterns do not cover;
- identifiers split across multiple Messages;
- false positives: a long numeric string that is not a phone number is still flagged.

The scanner at `src/vaeil/domain/identifiers.py:32` handles email, phone, handle/social hints, supported obfuscated-email patterns, and URLs. It normalizes NFKC and Unicode decimal digits, returns all reasons in enum order, and stores no matched text. It does not detect real names. Pseudonym validation at `src/vaeil/domain/pseudonym.py:33` shares this scanner and the owner-specific predicate at `src/vaeil/domain/self_name.py:11`. T1 also checks owner-specific tokens in Pseudonym claims and About; it is not general name recognition. Claims remain in-memory; atomic database uniqueness is T5.

The expanded detection cases begin at `tests/test_identifier_detection.py:85`: phone formats and threshold boundaries, handle/URL classification, obfuscation, ordinary-number guards, deterministic reasons, long input, and reason-only results. Pseudonym normalization, format boundaries, reserved names, repeat claims, and a format-valid identifier are covered from `tests/test_pseudonyms.py:77`.

## Historical mutation checks (slice 2 baseline)

Run `.venv\Scripts\python.exe scripts/check_slice2_mutations.py`. Each mutation is applied alone and restored in a `finally` block; pytest exit code 1 is required. Results on the 85 slice-2 cases (rerun after the scanner performance fix):

| Mutation | Result |
|---|---|
| Remove phone | 16 failed, 69 passed |
| Remove email | 3 failed, 82 passed |
| Remove handle | 6 failed, 79 passed |
| Remove obfuscated email | 8 failed, 77 passed |
| Remove URL | 5 failed, 80 passed |
| Threshold 10 to 9 | 2 failed, 83 passed |
| Threshold 10 to 11 | 13 failed, 72 passed |
| Remove casefold | 6 failed, 79 passed |
| Remove Pseudonym NFKC | 2 failed, 83 passed |
| Remove identifier check | 1 failed, 84 passed |
| Remove fixed-once guard | 2 failed, 83 passed |
| Remove reserved-name check | 5 failed, 80 passed |

All mutations were restored; the full suite returned to **107 passed**, including the purity guards.

## Mutation checks (slice 1)

After the suite was green, I broke three guards one at a time; each made at least one test fail:

| Mutation | Failing test(s) |
|----------|-----------------|
| Age boundary `>=` → `>` in `src/vaeil/domain/invite.py` | `test_turning_eighteen_today_is_allowed`, `test_leap_day_birthday_turns_eighteen_on_feb_28_in_non_leap_years` |
| Removed the single-use guard in `src/vaeil/domain/invite.py` | `test_redeeming_an_already_redeemed_invite_is_refused` |
| Propagated the LLM error instead of returning NeedsReview in `src/vaeil/domain/vetting.py` | `test_port_error_fails_closed_to_needs_review`, `test_port_timeout_fails_closed_to_needs_review` |

Each mutation was reverted and the full suite returned to green.

## The weak test

`tests/test_domain_purity.py:106` (`test_domain_does_not_read_the_system_clock`) is the weakest test in the suite. It is a static AST check: it catches direct calls (and common import aliases) to `datetime.now()`, `date.today()`, and `time.time()`, but it does not follow indirection such as `today = date.today; today()` or `getattr(datetime, "today")()`. It is a guardrail, not a sandbox. The Clock port and review remain the real protection; the test only makes the obvious bypass visible.

The injected-clock test at `tests/test_invite_redemption.py:152` is no longer weak. The fake date is 2000-01-01 and the birth date is 1990-01-01: the fake clock says 10, while every real date after 2008 says adult. The fake and real outcomes can never converge, so a `date.today()` implementation always fails it.

## Punctuation-heavy input regression

`tests/test_identifier_detection.py:147` scans 100 KB of dot- or hyphen-separated clean text in a subprocess with a three-second deadline. Both cases timed out before the fix; after restricting obfuscated-email matching to token starts, direct scans took about 0.04 seconds each and both subprocess tests pass. The deadline includes process startup and is deliberately generous; it catches repeated suffix scanning, rather than enforcing a tight benchmark.

## Synthetic model evaluation: statistical limitation

No accuracy results yet. Parth attests Vatsal and Nevil reviewed all non-English labels without disagreements and approves English/all labels; returned sheets and actual review dates are unavailable. The unchanged40-case set is frozen at76e915a3a7b2c915de5ee027bbad24b440a6e532, tag labels-v1-reviewed-2026-11-07. Changed development/edge fixtures require a separate review and freeze. Each task has only ten review-required cases. Zero unsafe approvals out of ten is weak evidence: even under an ideal independent-binomial assumption, the one-sided 95% upper bound is 1 - 0.05**(1/10), approximately 25.9%. These hand-selected, overlapping-category and language examples are not an independent representative sample, so even that calculation cannot establish general safety. This is a demo gate, not a safety claim. Report per-task/per-language confusion counts, failures and errors, model alone and with deterministic scanner/rules. No post-freeze relabelling/re-running to improve scores: report full-set and case-excluded results side by side if Parth objects later. See docs/research/local-model-benchmark-rubric.md. Rule coverage is unchanged. The benchmark-client merge baseline was406; T2 added46 domain cases for its452 baseline; T3 adds11 HTTP cases for463 Python tests without altering frozen T1 tests.

## Measured runtime experiment — separate from product tests

The [27 October report](docs/research/local-model-runtime-results-2026-10-27.md) records native Windows Ollama0.40.11 CPU and verified Vulkan offload. All three authorized models completed32 warm attempts at each concurrency1/2 and600-second sustained runs on each backend:384 warm attempts, six cold calls and3976 sustained calls, with zero request/shape failures. Model/prompt digests, raw synthetic timings, actual concurrent-request overlap, placement and cleanup evidence are in [the artifacts](docs/research/benchmarks/2026-10-27/). An interrupted setup-overlap attempt is retained and excluded with its reason. Cold means runtime-unloaded, not a purged OS cache; no temperature measurement or safety-accuracy pass is claimed.

The reproducible Windows-only client is `scripts/benchmark_ollama_runtime.py`; live measurement is intentionally outside normal CI/test runs and requires a fresh authorized deadline plus AC/Best Performance/no-sleep checks. Pre-run checks covered schema/duplicate-key refusal, nearest-rank p95, retained failures and exact-owned-process cleanup. Post-measurement review added five no-model unit cases in `tests/test_runtime_benchmark.py`: occupied-port refusal, exited-child/wrong-owner readiness, absolute stream deadline and auxiliary JSON deadline. Real fake-HTTP trickling reproduced the timeout defect before its fix; no model samples were rerun or edited. These unit cases run in ordinary Windows CI and contribute only tooling coverage. **At the benchmark-client merge: 406 tests; Rule 5 remains partial.** Parth confirms Vatsal and Nevil reviewed the non-English labels without disagreements; Parth approved English and all labels. This is his attestation recorded on 7 November, not returned sheets or independently observed review dates. Vetting input is now the application note; T6 note-only boundary/privacy tests now exist; no model accuracy is inferred. No accuracy run has occurred.

## T2 Conversation evidence

46 new domain cases in `tests/test_conversation.py`; no existing T1/slice1/slice2 test changed. Slot conflicts/atomic refusal at :9 and :125; lifecycle truth table/immutable snapshots :34; Reveal slot release :46; either-party Block and unordered permanent exclusion :60; outsider refusal :77; invalid construction :104; duplicate IDs :111; restore monotonicity :154, slot refusal :164 and permanent-pair refusal :179; projection/canary integration :211. T1 retains the independent pure projection test; T2's sequence Reveals A-B before opening A-C. These prove state/policy inputs, not delivery, Report handling, consent eligibility or HTTP authorization. Rule 5 remains partial; 3/6 domain, 0/6 E2E unchanged.

Run selected mutations alone: `.venv/Scripts/python.exe scripts/check_t2_mutations.py`. T2 merge-time run: **19/19 killed**, all behavioral failures with source bytes restored (SHA256 `249feb443e0edf99cf2015d0d34b13c188ba8a3e44a090d82168ff3564792624`). Mutation table and red/green run counts: `docs/audit/t2-evidence.md`. Do not run this writer alongside normal tests or other source writers. No Python static typechecker is configured; no Python typechecking result is claimed. Annotated production signatures, Ruff, runtime shape tests and purity/unwrap architecture guards provide the current checks.

## T3 local walking skeleton

`tests/test_web.py:7` pins the exact anonymous response through FastAPI, not a copied JSON fixture; :24 covers health/missing-build feedback, :36 query refusal, :46 unknown API/registration routes, :55 private fixture canaries in body/headers. No old test changed or unwrap site added. `frontend/tests/demo.spec.js:3` crosses real browser -> FastAPI -> domain projection -> authorized encoder; :16 tests held-request loading, :27 HTTP failure/retry, :36 malformed-success refusal. All browser runs are local/synthetic; this is limited transport evidence, not full Rule5 auth/display enforcement or a six-rule E2E pass. Rule5 partial;3/6 domain,0/6 full-rule E2E unchanged.

Frontend TypeScript is checked by `npm.cmd run typecheck --prefix frontend`. Python has no configured static typechecker. Vite production build and Playwright browser tests run on Windows CI; tests use Chromium in CI and installed Edge locally. The dependency versions are pinned in pyproject/frontend package files; npm lockfile freezes its transitive tree. Starlette currently warns that its httpx TestClient integration is deprecated; the11 HTTP cases pass unchanged, and no warning is suppressed. No real model/runtime or database is used. See `docs/audit/t3-evidence.md` for red/green and fresh-clone evidence.

## T5 shared SQL contract

`tests/test_repository_contract.py:50` tests explicit private Member round trips; :71/:104 normalized ownership/concurrent uniqueness; :94 all existing candidate policy categories. :137/:161/:177/:193/:218 cover persisted pair projection, monotonic restoration, permanent Block and concurrent active-slot/stale-transition conflicts. :259/:284/:298 pin atomic commit/rollback, :316 database UPDATE/DELETE refusal, :338 immutable event IDs, :355 typed payload shape/required Admin decision kinds. :379/:401/:411 cover opaque durable sessions/export refusal; :426/:438 safe configuration/SQL diagnostics; :452/:470 failed/committed unit refusal; :482 default local SQLite.

The same contract runs against file SQLite and disposable PostgreSQL18 in CI. Fixtures refuse non-loopback Postgres URLs and create/drop isolated test databases; production Neon is never a routine fixture. Fixed timestamp inputs and no live model. These are infrastructure checks, not a newly completed product rule.

New exact unwrap site: `src/vaeil/adapters/persistence.py:141`; existing three sites retained. `tests/test_private_unwrap_boundary.py:89` rejects wrong mapper functions/modules. Generic private serialization remains refused.

Run `python scripts/mutate_persistence.py` alone. Final matrix at19ccb9e:13/13SQLite,13/13PostgreSQL and1/1sharedAST mutations killed; normal contracts passed after exact source restoration. CIrun43081827304. Results: docs/audit/t5-mutations-both-databases.json; readable table: docs/audit/t5-mutation-results.md. Supplementary T2mutations19/19 and Slice2mutations12/12 also killed after policy extraction. An isolated Neon fixture survived a Render restart on14November; see docs/audit/t5-deployed-survival-2026-11-14.md. Rule5 stays partial.

Final review regression: `tests/test_repository_contract.py:495` refuses SQLite INSERT OR REPLACE and PostgreSQL conflict-update replacement at the raw storage boundary. The prior guards alone were bypassable on SQLite; the new duplicate-ID insert guard closes that gap.
## T4 readiness and container preparation

15new cases in `tests/test_readiness.py`: HTTP matrix/outage isolation:25; cache/deadline/env redaction:43,:68,:92; workerCLI verifiedTLS/read-only/cleanup:105,:145; actual stalled interpreter killed/reaped:161; image asset directory:191; cache expiry/concurrent refusal:202,:223. Full local480Python+4browser evidence and review/red runs are in docs/audit/t4-evidence.md. No old tests or unwrap site changed. Linux CI builds the nonroot Docker image and probes real HTML/assets/API/outage under512MiB/0.1CPU; that is not proof of Render/Neon quota fit or coldstart. T4 is live: real HTML/assets, anonymous payload, health and verified-TLS database readiness smoke passed on11November at4ce56bd. First measured readiness200 took5.504s after raising the approved worker budget to10s. The production deadline is pinned at:43; :161 injects3s solely to preserve the existing strict actual-child cleanup bound. Healthy/outage/recovery smoke and owner continuity are verified. The Render cold start and first database readiness probe passed on 6 December. Free RAM graphs are unavailable. Rule5partial,3/6domain0/6complete-ruleE2E unchanged.




## T6 authentication/admission evidence

`tests/test_t6_note.py:10` pins note-only model input and redacted Applicant diagnostics; :38/:56 cover trim/NFKC20–500 boundaries, combining/emoji, controls/scanner and safe errors; :66 whole-word false positives; :74 no invalid-note model call. The six existing Vetting behavior tests retain their assertions; only fake argument annotations and the Applicant fixture note changed. Rejection remains unrepresentable in Verdict.

`tests/test_t6_passwords.py:8` tests real salted stdlib scrypt/no silent normalization, :21/:27 length boundaries, :35 malformed format/cost, :40 one-worker/no-queue concurrency, :57 a frozen independent reference, :65 use of constant-time comparison. Password randomness is the adapter behavior under test, not a random expected oracle. The fixed vector was generated outside the application adapter using stdlib scrypt; its expected hash is a literal. Parameter basis: [OWASP Password Storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html),N2^17/r8/p1. This is vetted-library use, not homemade crypto or an accuracy/safety claim.

`tests/test_t6_application.py:67` covers pending restrictions/live role reload and audit; :105 exact24-hour expiry/logout; :125 age before consumption/model; :139 timeout/unreachable/busy/malformed failures; :146 terminal human rejection; :163 clean/prompt-injection notes stay NeedsReview on the runtime human baseline; :171 forged Admin role refusal; :185 audit-failure rollback; :213/:236 concurrent Invite/Admin decisions; :263 pre-vetting unknown-Invite refusal. The same real-transaction tests run against SQLite and disposable PostgreSQL. Fake credentials/time/tokens/model isolate external ports; no live LLM or production DB.

`tests/test_t6_profiles.py:25` covers private draft -> complete -> update without identity/Pseudonym replacement; :48 shared write checks; :57 non-admitted refusal; :70 taken-name retry. Draft candidates are not claimed until completion; T10 selects only complete profiles. Existing complete-profile/purity tests stay unchanged. `tests/test_t6_http.py:22` pins session-cookie flags, private response/log canaries and logout; :44 client authority refused; :53 safe validation errors; :64 CSRF; :75 Admin note-only queue/decision and exact own encoding; :102 no public model switch; :110 safe rephrase guidance. `frontend/tests/admission.spec.js:3` exercises real registration/session API on an owned temporary SQLite fixture, pending403 and logout; :28 tests rephrase/retry. Existing four browser cases stay intact. This is a component flow, not six full-rule E2E completion.

Exact fifth unwrap: `src/vaeil/adapters/authentication.py:48`; four existing sites retained. `tests/test_private_unwrap_boundary.py:100` rejects wrong login functions/modules. `tests/test_t6_runtime.py:5` separates the runtime local age date from UTC session timestamps with a fixed boundary; no real-clock oracle. Remote repository TLS refusal/verified roots are pinned by `tests/test_t6_repository.py:97` through a fake driver connection, not production networking.

Run mutation writers alone: `python scripts/mutate_admission.py`, then normal checks. Final local T6 matrix45/45killed; old T5 local14/14killed; exact source restoration verified. The final two-database matrix runs in CI before review completion. Full matrix/targets: docs/audit/t6-mutation-results.md; raw evidence: docs/audit/t6-mutations.json. Rule5partial;3/6domain,0/6complete-ruleE2E unchanged. No T6 deployment or real-model moderation is claimed.

Additional T6 gates: `tests/test_t6_application.py:277` pins NFKC/casefold login; :285 proves KDF work releases the repository lock. `tests/test_t6_http.py:123` checks safe409 email conflict and rollback/retry. `tests/test_t6_profiles.py:83` pins stored-note exclusion through both recipient projections and explicit JSON. Concrete H1 request/response semantics: docs/specs/t6-profile-http-contract.md.

Fresh PR24 review added `tests/test_t6_http.py:142` (six registration fields) and :155 (About) for JSON-escaped lone surrogates. Safe400 must precede writes, preserve the Invite/draft, and never echo canaries. Shared transport validation leaves frozen T1 profile policies unchanged.

## H1 structured profile browser evidence

`frontend/tests/profile.spec.js:34` draft save/reload; :61 completion/update with no repeated Pseudonym and unsafe About retained/rephrased; :87 four malformed response cases and real-API retry; :103 pending/rejected access; :118 revoked-session401; :129 taken-name correction; :147 storage error/input retention/private DOM+console/localStorage canaries; :172 emoji280/281 and NFKC normalization without browser truncation. The original H1 suite had13new plus6existing browser cases; T7 and the two stale-profile-expiry regressions bring the combined suite to28; final restored run is recorded in the PR/session log. TypeScript/build green. Full Python615passed86explicitPGskips31.49seconds, Ruff/assumptions/purity green; no domain/audit/HTTP code changed, no frozen test weakening. Browser fixtures use owned tempSQLite and audited synthetic admission via existing Admin APIs; production has no seeded test Invite/Member switch. Failure injections are HTTP boundary cases, not substitutes for the real-API positive path. Rule5partial;3/6domain,0/6full-ruleE2E unchanged. No H1 deployment claimed. Red/green and review evidence: docs/audit/h1-handoff.md.

`frontend/tests/profile.spec.js:191` holds an old Applicant session snapshot until after a successful Member login. The editor must remain visible; this killed the stale-restoration mutation after review. Four targeted frontend mutations all killed, source bytes verified restored; artifact docs/audit/h1-mutations.json.


## T7 Message/human-review evidence

`tests/test_t7_assessment.py:18` pins all identifier categories and per-Conversation Reveal; :29 all Withheld reasons/invalid verdicts; :42 invalid text/no echo; :52 normalized2000-code-point boundaries/chat whitespace; :57 participant/Block policy. Scanner still decides reasons only. No live inference or accuracy claim.

`tests/test_t7_repository.py:32` canonical roundtrip/SQLINFO canary/undelivered exclusion; :52 frozen/slotted/copy/pickle/asdict/JSON/state refusal; :63 request uniqueness; :79 review lock/terminal delivery; :110 rollback; :123 independent SQL writer proves both unique constraints. The same contract runs on SQLite/PostgreSQL; production is never a test target.

`tests/test_t7_application.py:46` human baseline/replay/one audited release/actual delivery time; :73 model NeedsReview/no normalized resend/provenance; :90 Escalated/post-Reveal chat; :111 forged roles/pair/key collision; :131 typed failures; :141 concurrent cross-instance replay outside a write lock; :169 Block during moderation; :184 human Escalation; :198 sender/Conversation/case scope; :217 matching manual review locks disable actions; :231 competing decisions; :255 audit-failure rollback; :286 Blocked release/discard; :303 independent private view types/export; :325 matching review claim created during an external call prevents late approval.

`tests/test_t7_http.py:26` recipient sees no pending body before explicit review/release; :53 client authority/model/Reveal inputs refused; :60 cookie/role/Origin and non-disclosing404; :77 validation before model/storage; :89 pending admission refusal. `tests/test_t7_runtime.py:15` proves demo-only failure configuration never enables approval. Existing exact five private extraction sites and purity guards remain unchanged.

`frontend/tests/conversation.spec.js:51` local real-API sender/recipient/human release, exactly once; :82 checking and new key on confirmed technical retry; :111 inconsistent review retry flags refused; :127 unrelated draft retained on old-attempt review; :140 truthful unavailable actions; :157 ambiguous network retry reuses key; :179 released HTML-like content remains inert. Synthetic fixture uses audited admission and trusted test Conversation setup, not a public bypass. These are local component paths, not complete deployed-rule evidence. H1 browser cases are integrated alongside these T7 cases.

Mutation writers run alone. Reproduce backend faults with `python scripts/mutate_messages.py`; final local/backend+browser tables are in docs/audit/t7-mutation-results.md and raw JSON files. Source bytes restored and normal frontend build regenerated after mutation runs. Initial redundant application-only Block guard removal survived because the pure guard still protected delivery; the category mutation disables canonical Conversation Block policy and is killed. Tests were not loosened. Final shared PostgreSQL matrices and Windows/container/browser CI are required on the PR head.

Rule3 now has partial domain/application/HTTP/local-browser evidence; Rule5 stays partial. Counts remain3/6domain and0/6complete-ruleE2E until the deployed full checks land. Message delivery/model accuracy/safety are not inferred from Vetting-only or fake Approved results.

`frontend/tests/profile.spec.js:214` adds two delayed GET/PUT401 cases: after sign-out/new sign-in the old request cannot remove the new editor or session. Both failed behaviorally before fix2d04057 and passed after generation invalidation; existing assertions retained. See docs/audit/pr29-pr28-review.md for final integrated checks and review findings.

## T8 Reveal evidence

`tests/test_t8_reveal.py:32` pins19/20,4/5per side and just-before/at72hours; `:36` first actual delivery/order; `:44` wrong-pair/sender/duplicate/naive/future evidence; `:63` unilateral/bilateral/withdraw/repeat/irreversibility; `:90` authority/Block/consent shapes; `:106` exact body-free frozen/slotted shapes; `:119` DST71/72elapsed hours without OS timezone-data dependencies.

`tests/test_t8_repository.py:10` durable consent, rollback and committed withdrawal; `:31` outside-pair refusal. `tests/test_t8_application.py:67` exact private canaries/pre/post payloads including optional phone and DOB exclusion, one audit, slot release, persisted completion, A-BthenA-Cisolation and continued safety; `:109` Withheld exclusion/late release; `:127` current role/pair/Block; `:150` audit-failure rollback; `:169` competing transitions; `:202` old creation time cannot replace delivery. Identical SQLite/Postgres cases run against disposable test storage, never production.

`tests/test_t8_http.py:18` exact status/partner keys/noDOB, unilateral/withdrawal/completion; `:45` ineligible409; `:53` session/role/pair/Origin and input-free errors for forged fields. `frontend/tests/reveal.spec.js:16` real-API withdrawal, failed command with no optimistic identity, bilateral completion and refresh; `:49` ineligible action unavailable. All earlier assertions remain. Source restorations precede the normal checks:724passed137explicitlocalPGskips39.14s;30browsercases, TypeScript/build and Ruff/assumptions/purity/AST. See docs/audit/t8-evidence.md for final observed browser/CI outcomes.

Run `python scripts/mutate_reveal.py` alone. Local24/24backend and2/2browser faults killed; readable table docs/audit/t8-mutation-results.md, raw t8-mutations.json/t8-browser-mutations.json. CI repeats13database faults on each database plus10domain/1AST, expected37checks; actual final-head artifact determines the claim. Initial partial-run survivors and stricter committed-withdrawal coverage are disclosed. Rule4 now has partial domain/application/transport evidence; Rule5 stays partial. Completed counts remain3/6domain and0/6complete-ruleE2E until the deployed viva paths pass.

## T9 Admin console evidence

`tests/test_t9_admin_http.py:10` covers Invite issuance, age refusal without consumption, one successful redemption and audited admission approval. `:41` covers Escalated decision idempotence, conflict and unchanged delivery; `:70` covers role, expiry, Origin and duplicate digest refusal; `:101` covers audit rollback and competing decisions. The exact Reveal threshold is checked before and after Escalated resolution at `:146`. Both PostgreSQL CI contract commands include these cases. `frontend/tests/admin.spec.js:3` checks the real browser flow; `:43` holds the initial Message queue response to verify it cannot race a decision refresh.

Local Python: 729 passed, 142 PostgreSQL variants skipped. After review, the Admin browser tests exercise real admission Reject, withheld Release and Discard, and Escalated Approve and Reject (`frontend/tests/admin.spec.js:82`). The delayed Admin 401 after Member sign-in is covered at `:152`. TypeScript, build, Ruff, assumptions, purity and unwrap boundary passed. Removing Invite authorization, omitting the Escalated audit, and breaking resolved-item filtering each failed a focused test. The delayed-queue regression also failed before the UI fix. Rule 5 remains partial; deployed rule counts are unchanged.

## T10 Matching evidence

`tests/test_t10_matching.py:8`, `:20` and `:32` pin exact scores, field isolation, tie-break, descending ranking and fractional rounding. `tests/test_t10_http.py:26` covers authorized batch/anonymous payload/bilateral link; `:71` covers draft, Blocked and declined pair exclusions; `:105`, `:167` and `:224` exercise concurrent batches, failed write rollback, stale slots, repeated acceptance and simultaneous first decisions. The same contract selection runs on both databases before and after mutation checks. `frontend/tests/matching.spec.js:12` opens a real Conversation via both browser sessions, with inert profile text and no private canaries; `:86` covers a late signed-out session response.

Run `python scripts/mutate_matching.py` in an isolated worktree. Eight mutations were detected locally: reverse tie-break, rank lowest score first, allow active Members, ignore Blocked/declined history, open after one acceptance, broaden the partner view and rank incomplete Members. Source restored before the full local run: 737 Python cases passed, 147 disposable PostgreSQL variants skipped locally; all 36 browser tests and TypeScript/build passed. Rule 5 stays partial; this is local evidence, not a deployed Matching claim.

## T11 Block and Report evidence

`tests/test_t11_http.py:24` covers the closed shell, role/pair/Origin and request-shape checks, Report receipt and queue allow-lists, idempotence and typed audit. `:71` races the actual Block and Reveal transitions; `:114` covers audit rollback, simultaneous retries, post-Block release refusal and permanent pair exclusion. `:198` blocks during real moderation orchestration and checks stored delivery, and `:219` proves resolving a Report leaves an open Revealed Conversation open before a separate Block.

`frontend/tests/safety.spec.js:15` holds a send while an actual Block is confirmed, checks that a peer refresh clears obsolete Reveal/chat content, then files an API Report and resolves it using the real Admin console. `:62` checks that a stale Block response cannot sign out a newer Member. Plan B keeps Member Report submission API-only. The updated T9 browser expectation now checks the real empty Report queue rather than the retired unavailable placeholder.

Local Python: 742 passed, 152 PostgreSQL variants skipped. All 38 browser tests, TypeScript/build, Ruff, assumptions, purity and the unwrap guard passed. `python scripts/mutate_safety.py` caught six mutations: no Block audit, stale closed history, no Report audit, mutable terminal decision, resolved Reports still visible, and loss of both Block checks at Message finalization. The single-guard mutation was redundant because domain assessment also refuses a Blocked pair. CI selects T11 on both databases before and after the mutation runs. No deployed T11 verification; Rule 5 stays partial.

## Full-product first slices

`tests/test_private_photos_http.py:20` covers an authenticated owner uploading and viewing a PNG and a second Member receiving no bytes. `tests/test_fp05_interview_http.py:9` covers resume after sign-in, answer-aware questions, replay of the latest submission, refusal of stale turns and transcript isolation. `frontend/tests/interview.spec.js:3` exercises leaving and reopening the interview in Chromium.

`tests/test_fp11_preferences.py:10` covers saving and retrieving private dating cities. `tests/test_fp15_proposal_safety.py:12` covers proposal participant authorization, Report submission, the Admin queue and disposition. `tests/test_conversation_timeline_http.py:12` checks page boundaries, sender-only feedback and Block refusal for both Members. `frontend/tests/conversation.spec.js:12` exercises draft restoration, shared-device sign-out and prevention of sends when the server returns a closed Conversation.

The first five HTTP cases passed on SQLite. The interview journey and two draft journeys passed in Chromium using the bundled application and a disposable in-process ASGI fixture. PostgreSQL cases need the contract CI environment. The restricted shell prevented the two existing loopback benchmark tests from completing on both the baseline and the integration branch.

The second review added three regressions. `tests/test_private_photos_http.py:38` refuses truncated photos before storage and `tests/test_private_photos_http.py:48` checks the decoded pixel limit with a small compressed image. `frontend/tests/interview.spec.js:42` holds a save request open and checks that the input is disabled until it completes. `frontend/tests/conversation.spec.js:210` verifies that sign-out in one tab clears the other open tab's Conversation draft from view. The repository contract job in `.github/workflows/checks.yml` now selects all five first-slice modules against both databases.

## FP07 Profile Summary

The authenticated HTTP cases in `tests/test_fp07_summary.py:10` and `:45` check approval, private drafts, identifier rejection and transcript deletion. The Block case at `:69` requests the Match list and repeats a prior acceptance after a new approval. The multi-answer case at `:97` requests successive corrections and verifies the other topics still appear. The browser journey at `frontend/tests/summary.spec.js:3` selects an answer to correct, reviews the private replacement, approves it and reloads the published version.
