# Home review and Match details

Parth requested the local commit, review against T11, browser verification and the proposed Match details journey. The reviewed Home commit is `fbf33a6`, compared with `c1f857c`. Both existing Match tests passed on that commit.

## Standards

The review identified four issues. Switching tabs discarded a private unsaved profile draft, signing out preserved the previous Member’s tab, test citations had drifted, and the branch carried an outdated full-product matching assumption. Two browser assertions reproduced the navigation defects. The profile editor now remains mounted after the first visit within a Member session. On sign-out and expiry, the application clears the Member tab. Updated TESTING.md and assumption A050 distinguish the approved future ranking policy from the current implementation.

## Spec

The review identified two issues. Matches disappeared during the return slide and the header arrow could sign someone out unexpectedly. The outgoing pane now remains visible and inert while sliding, and the header action reads Sign out. The assistant remains future work. The visual check at 457 × 1016 verified both directions of the 200 ms transition and the reduced-motion presentation.

## Match details

The first browser run failed looking for the pending Match’s details button. A Member can now open a modal bottom sheet, read the partner’s pseudonym and approved Values Profile, and accept or decline. Escape restores focus to the initiating row. The 240 ms transition follows the saved Figma recommendation sheet. The artwork reference had no live pending Match, so this sheet uses real Vaeil fields and decision actions in that layout.

The two-browser regression verifies one-sided acceptance, return to Home and the waiting state, followed by mutual acceptance and the shared Conversation link. A separate check injected one failed decline, retried against the real decision endpoint and verified the declined state. The TypeScript check, Vite build, Ruff, assumption validation and Python suite passed with 742 tests passing and 152 PostgreSQL variants skipped.

All 38 browser tests passed on the final build using Edge and a disposable database on an isolated local port.
