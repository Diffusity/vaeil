# Match explanation review

Merged PR #76 at `01134fd` after confirming its green checks and exact head. Confirmed #53 and #63 on master and closed both issues. The other four slice issues remain open.

For #54, the first authenticated test failed when the server accepted a decision before any explanation review. The browser test separately failed because Accept Match was enabled. The first implementation gated decisions on individual acknowledgment. Review found that an explanation could retain a shared value after the partner removed it. The regression returned 204 for acknowledgment of stale text before the fix.

The final API derives the text from current shared Values Profile fields and binds acknowledgment to the version displayed. A stale request must reopen the explanation. Legacy decisions remain valid, and both Members still decide independently. Voice is tracked in #55.
Final local verification passed: 754 Python tests, 43 tracked Edge browser tests, Ruff, assumptions, TypeScript and Vite build. The 164 PostgreSQL variants were skipped locally. The repository-contract workflow includes the new explanation tests for hosted verification.
