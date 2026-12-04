# Integration draft and proposal safety

Draft PR #76 references #42, #43, #49, #53, #61 and #63. The first hosted run failed in the T11 mutation harness because the Report audit target ceased to be unique after proposal Reports were added. Updated the audit and queue mutation anchors in `2f2099f`. Hosted Windows, container and SQLite/PostgreSQL contract jobs passed on that commit, including the pinned dependencies and standard benchmark tests.

The #53 HTTP regression went red on 404 for proposal Block. An independently reviewed ordering then went red on 409 when final acceptance committed before Block. A pending proposal Block now removes the proposal for both Members and excludes the pair from future Matching. If final acceptance committed first, Block closes that Conversation in the same transaction. The Match sheet exposes Report, Block and dismissal with existing authenticated endpoints and typed audit records.

The browser test first failed on the missing Report control. The completed scenario submits a Report before acceptance, then verifies the Block from a previously open sheet after the other Member accepts. The authenticated contract covers blocking before creation, refusal of later acceptance, another eligible pair continuing to receive proposals, and the Conversation closing in the opposite ordering.
