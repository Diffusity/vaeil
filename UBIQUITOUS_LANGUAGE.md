# Ubiquitous Language

The words the product is about. Same format as the IT643 labs; this file is part of the project evaluation, so its `Named in code at` citations must match reality — docs that don't match the code are graded as absent. Keep in sync with `GLOSSARY.md`; rules in `docs/agents/domain.md`. Human edits win — never silently rename a term that people actually use.

## Access

| Term | Definition | Aliases to avoid | Named in code at |
| ---- | ---------- | ---------------- | ---------------- |
| **Invite** | A code that grants its holder the right to apply for membership; Vaeil is invite-only. Admin-issued in the MVP; Member-issued Invites are a planned extension. | invitation, referral code, signup code | `src/vaeil/domain/invite.py:33` |
| **Applicant** | A person who has redeemed an Invite and is being vetted; not yet a Member. | user, candidate, signup | `src/vaeil/domain/applicant.py:9` |
| **Member** | A vetted person admitted to the platform — an Approved Applicant at the verdict, a NeedsReview Applicant when an Admin approves. | user, account, player | `src/vaeil/domain/member.py:9` — complete-profile projection input; T6 admission authority at `src/vaeil/application/admission.py:87`; admitted principal may precede complete Onboarding |
| **Admin** | The human operator; every rejection of an Applicant is an Admin decision, and the Admin oversees safety reviews. | moderator, staff, superuser | `src/vaeil/domain/authentication.py:10`, `src/vaeil/application/admission.py:166`, `frontend/src/AdminConsole.tsx:49` — Invite issuance and Admin console |
| **Pseudonym** | The name a Member chooses during Onboarding and is shown under before a Reveal; platform-unique after normalization, fixed once set, and must never be a Personal identifier. It is 3-20 letters, digits, underscores or hyphens, starts with a letter, and cannot impersonate staff through a reserved name and must pass the owner-specific self-name check. | alias, username, handle | `src/vaeil/domain/pseudonym.py:29`, `:71`; owner-specific checks at `src/vaeil/domain/self_name.py:11`; atomic normalized unique index at `src/vaeil/adapters/persistence.py:61` |

## Onboarding & vetting

| Term | Definition | Aliases to avoid | Named in code at |
| ---- | ---------- | ---------------- | ---------------- |
| **Vetting** | The AI's assessment of an Applicant before admission. | screening, background check | `src/vaeil/domain/vetting.py:24` |
| **Verdict** | The outcome of Vetting: Approved or NeedsReview. The AI never rejects. | decision, score, result | `src/vaeil/domain/vetting.py:10` |
| **Values Profile** | A Member's structured self-description: relationship intent, life stage, one to five distinct interests and one to five distinct values from fixed lists for complete profiles, communication style, pace and lifestyle, and at most one about field of up to 280 characters, built through Onboarding. | bio, profile, personality test | `src/vaeil/domain/profile.py:95`, `:150` — complete factory; private drafts at `:159`, T6 own-profile API and H1 form implemented, `frontend/src/ProfileForm.tsx:52` |
| **Onboarding** | The structured-form process in which a Member builds a Values Profile; the conversational LLM version is stretch scope. | setup, intake, signup flow | `src/vaeil/domain/profile.py:159`, `src/vaeil/application/admission.py:219` — private draft/complete-profile API; H1 form at `frontend/src/ProfileForm.tsx:52` implemented |

## Matching

| Term | Definition | Aliases to avoid | Named in code at |
| ---- | ---------- | ---------------- | ---------------- |
| **Match** | A pairing of two Members proposed for anonymous Conversation; its Conversation opens when both Members accept, and a declined Match is never proposed again. A Member has at most one pending Match, and a pair already introduced through a Conversation is not proposed again. | introduction, pairing, date | `src/vaeil/domain/matching.py:48`, `src/vaeil/application/matching.py:73` |
| **Icebreaker** | A short, AI-written opening line offered to a Match to help start the Conversation. | prompt, opener, pickup line | _(absent)_ |
| **Profile Summary** | A Member-reviewed description drawn from their private interview. The draft stays private until the Member approves that version for their Matches. A Block closes that pair’s access to the summary. | transcript, Values Profile | `src/vaeil/domain/summary.py:20`, `src/vaeil/application/matching.py:68` |
| **Engagement Threshold** | The condition that makes a pair eligible to be offered a Reveal: at least 20 delivered Messages, including Escalated, at least 5 delivered by each Member, and at least 72 elapsed hours since the first delivered Message; Withheld does not count. | milestone, quota | `src/vaeil/domain/reveal.py:64` |

## Conversation & safety

| Term | Definition | Aliases to avoid | Named in code at |
| ---- | ---------- | ---------------- | ---------------- |
| **Conversation** | The private exchange between the two Members of a Match, anonymous until Reveal and open for chat until Block; it occupies the active slot only while neither Revealed nor Blocked. | chat, DM, thread | `src/vaeil/domain/conversation.py:36`, `:54`, `:58`; T7 messaging is included in deployed T9; T11 Block is local for review |
| **Message** | A single contribution to a Conversation, moderated before delivery. | text, line, post | `src/vaeil/domain/messaging.py:127`, `src/vaeil/application/messaging.py:58` |
| **Withheld** | A Message not delivered, with a reason. Technical failure permits retry or explicit submission for Admin review; a model flag queues review automatically and prevents same-text resend. Pending review is not delivery; an Admin release or discard is audited. | blocked (see **Block**), filtered, rejected | `src/vaeil/domain/messaging.py:38`, `:44`, `:101`; review application at `src/vaeil/application/messaging.py:93` |
| **Personal identifier** | A real name, email address, phone number, or social handle that ties text to a Member's identity; pre-Reveal moderation checks for identifiers heuristically. | PII, personal data, doxxing | `src/vaeil/domain/identifiers.py:11` and `:32` — implemented reason types and scanner; general name detection is not provided; owner-specific self-name checks implemented; T7 moderation is included in deployed T9; live pair verification remains pending |
| **Escalated** | A Message approved by safety moderation, including audited human release, but identifier-flagged before Reveal; delivered, queued for Admin review and audited. The Admin decision closes the queue item without retracting delivery. | flagged, suspicious, quarantined | `src/vaeil/domain/messaging.py:78`, `src/vaeil/application/messaging.py:150` |
| **Reveal** | The event that ends anonymity: both Members' identities become known to each other. | unmask, unlock | `src/vaeil/domain/reveal.py:83`, `src/vaeil/application/reveal.py:42` |
| **Reveal Consent** | A Member's agreement to a Reveal. Both are required; either can be withdrawn until the Reveal happens; a completed Reveal is irreversible. | opt-in, approval | `src/vaeil/domain/reveal.py:40`, `:83` |
| **Block** | An action available at any time; it ends the Conversation and prevents any future Match between the pair. After a Reveal the Reveal stands and both Members can still Report. | unmatch, ban | `src/vaeil/domain/conversation.py:99`; `src/vaeil/application/safety.py:29` — transactional Block and audit |
| **Report** | A typed reason a Member submits about the other participant in a Conversation. It stays available after Block. Each participant can submit one Report per Conversation for an Admin decision. | complaint, flag | `src/vaeil/domain/safety.py:28`, `src/vaeil/application/safety.py:40` |
| **Audit log** | An append-only record of invite redemption, Verdicts, escalation, Reveal, Block, Report, and Admin approve/reject decisions on admissions and queue items. No analytics. | event log, history, analytics | `src/vaeil/domain/repository.py:53`, `src/vaeil/adapters/persistence.py:415`; T6 emits Invite/Vetting/human-admission events; T7 emits Message release/discard/escalation; T8 emits Reveal completion; T9 records Escalated decisions; T11 emits Block and Report events |

## Relationships

- An **Invite** is issued by an **Admin** (Member-issued Invites are a planned extension) and is redeemed by a single **Applicant**; an under-18's **Invite** stays unused.
- An **Applicant** becomes a **Member** at the Approved **Verdict**; a NeedsReview **Applicant** becomes a **Member** when an **Admin** approves.
- A **Match** pairs exactly two **Members**; a declined **Match** opens no **Conversation** and the pair is never proposed again.
- A **Conversation** holds many **Messages**; each **Message** is sent by one of its two **Members**.
- A **Member** has at most one active **Conversation** (not Revealed and not Blocked); Reveal frees the slot for new **Matches** but that **Conversation** stays open for chat until **Block**. Identifier escalation stops there; safety moderation and Reporting continue.
- An **Escalated** **Message** is delivered, enters the Admin review queue, and is recorded in the audit log.
- Identifier detection is per **Conversation**: **Personal identifiers** in a **Message** are **Escalated** only before that **Conversation**'s **Reveal**; afterwards they stop being **Escalated**, though safety moderation continues.
- A **Report** enters the Admin review queue.
- A **Reveal** is offered only once the **Engagement Threshold** is met, and requires **Reveal Consent** from both **Members**.
- A **Block** ends a **Conversation** and prevents any future **Match** between the pair; after a **Reveal** the **Reveal** stands and both **Members** can still **Report**.
- Before a **Reveal**, a **Member** appears only as a **Pseudonym**; a **Pseudonym** must never be a **Personal identifier** — a taken or identifier-like one is rejected and the **Member** picks another.

## Example dialogue

> **Developer:** An Applicant redeems an Invite — does the AI decide whether they get in?
> **Expert:** It gives a Verdict — Approved or NeedsReview. It can never reject. Every rejection is an Admin decision.
> **Developer:** When can a pair Reveal?
> **Expert:** Only once they've met the Engagement Threshold — 20 delivered Messages, at least 5 delivered by each Member, and 72 hours since the first delivered Message — and only with both Reveal Consents. Escalated counts; Withheld does not. Either can withdraw consent until Reveal happens.
> **Developer:** Can one of them force it?
> **Expert:** Never. Neither the AI nor a Member can force a Reveal or expose an identity.
> **Developer:** What if someone types their phone number before the Reveal?
> **Expert:** Identifier detection cannot approve safety. Under the human-review baseline the Message is Withheld until explicit review submission and Admin release. After safety approval or release, pre-Reveal identifier flags make it Escalated: delivered, queued for the Admin and audited. A safety flag or technical failure still withholds it.
> **Developer:** What stops someone from just using their real name as a Pseudonym?
> **Expert:** The implemented scanner rejects supported email, phone, and handle patterns. The self-name check also rejects a Pseudonym containing a token of that Member's own real name or email local part. It is not general name detection, and unfamiliar forms can still be missed. Once set, a Pseudonym is fixed.
> **Developer:** And if someone blocks after a Reveal?
> **Expert:** The Conversation ends, the pair is never rematched, and the Reveal stands. Both can still Report.

## Flagged ambiguities

Resolved — winners recorded (kept here as findings):
1. **Match vs Introduction** — two words for one concept. Winner: **Match**; "Introduction" is an alias to avoid.
2. **Applicant → Member timing** — Winner: at the Approved Verdict; a NeedsReview Applicant becomes a Member when an Admin approves.
3. **Block timing** — the spec said "after a Reveal". Winner: Block is available any time; post-Reveal the Reveal stands and Reporting remains possible.
4. **Invite issuer** — Winner: Admin-issued in the MVP; the model carries an issuer so Member-issued Invites are a later, non-breaking extension.
5. **Escalation reviewer** — Winner: an Admin, via the review queue.
6. **Match acceptance** — Winner: both Members must accept; a declined Match is never proposed again.

## Code drift

| Canonical term | Called in code | Location | Note |
| -------------- | -------------- | -------- | ---- |

Slices 1-2 implement Invite, Applicant, Vetting, Verdict, identifier scanning, and Pseudonym claims. T1 adds Member, Values Profile, the self-name check, and pair-scoped identity views. T2 adds in-memory Conversation lifecycle/state authority; T3/T4 supply the fictional transport and T5 implements persistent normalized uniqueness; T6 adds authenticated admission/session/own-profile transport; isolated restart survival is verified, T7 Conversation transport is implemented locally; T10 adds anonymous Match transport locally; deployed pair checks remain pending. Rule 5 stays partial. The self-name check is implemented, but general real-name detection is not promised; see `DESIGN.md` for the heuristic limits.
