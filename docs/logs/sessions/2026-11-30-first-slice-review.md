# Second review of the integrated first slices

30 November 2026. Reviewed `546b4cc...f7283d5` with independent Standards and Spec passes. GitHub reported #42, #43, #49, #53, #61 and #63 open. The scope was the six approved first cases recorded on 29 November.

## Standards

- Both reviewers reproduced acceptance of an incomplete image or identified the signature-only check. The HTTP regression returned 201 for a PNG header alone. The upload now verifies the image structure and decodes it before writing. A052 records the limits.
- The interview input stayed enabled during an outstanding save, and save completion cleared the value. The browser regression failed on the enabled input. The composer now stays disabled until the request resolves.
- Refreshed shifted citations for admission, Member navigation, Onboarding and the Conversation browser behavior in the graded root documents. Added the five new SQLite/PostgreSQL test modules to the contract job.
- Left a low-priority maintainability finding for #53. Report lookup dispatches by an ID prefix generated for proposal Reports. Existing HTTP tests cover lookup and disposition for both subject types.

## Spec

- Signing out from one tab failed to remove the other tab's draft view. Cross-tab sign-out now clears each active tab's draft and signed-in state. The updated browser regression covers both tabs with the same signed-in session.
- The upload and interview findings above were also raised in the Spec pass. The first-slice behaviors passed after the fixes. Full ticket scope remains recorded in the first-slices session log.

## Project review

747 Python tests passed, 159 PostgreSQL variants skipped, and two existing loopback benchmark tests were deselected after their sandbox failures were reproduced on the baseline. Five focused Chromium cases, Ruff, assumption validation, TypeScript and the production build passed. Local image verification used the preinstalled Pillow 10.4.0. The pinned Pillow 13.0.0 could not be installed in this environment. Remote CI and PostgreSQL remain pending. The branch stays local and the six tickets stay open. A019 keeps approval of the integrated first slices as the gate for the next batch. The deadline remains 7 December at 16:00 IST.
