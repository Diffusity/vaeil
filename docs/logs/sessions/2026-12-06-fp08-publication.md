# New-proposal publication requirements

The user requested the live UI integration, private photos, summary approval, and then the publication gate. The gate uses the approved Member's complete Values Profile, at least six stored private photos, and the existence of an approved Profile Summary when forming new proposals. A replacement draft leaves the previous approval eligible. Existing Match and Conversation access stays governed by their own rules.

The regression in `tests/test_fp08_publication.py` failed before the gate because a candidate with six photos and only a draft could receive a proposal. With the change, the gate refuses both draft-only summaries and collections with five photos. Restoring the sixth photo with an approved summary makes the candidate eligible while an older Match and Conversation remain accessible.

Targeted SQLite verification passed 25 cases across publication, summary, matching, proposal safety, explanation, Conversation safety, and private photos. The 25 corresponding PostgreSQL cases are selected for hosted CI when a disposable PostgreSQL instance is configured. The change has no database migration of its own beyond the prerequisite feature tables.
