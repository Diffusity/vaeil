# Profile Summary review and targeted corrections

Issue #45 adds private review, correction and explicit publication of a Profile Summary. Review exposed a Block privacy regression. An authenticated test observed a newly approved summary in a previously accepted Match after Block. Checking the associated Conversation in the shared Match view removes the summary from both list and repeated acceptance responses.

A three-answer interview also exposed truncation of the oldest topic. Generation now takes a sentence from each effective answer. The Member selects an original interview answer to replace and reviews the revised draft before publishing. Corrections stay in the private transcript and retain the other interview topics.

Six SQLite cases covering summary and interview behavior passed, along with the two-answer Chromium browser journey, TypeScript checks and the production build. The six corresponding PostgreSQL cases were skipped locally.
The final standard local Python suite passed 759 tests and skipped 169 PostgreSQL variants. The updated browser correction test passed in Edge.

Follow-up review exposed a dead end when two answers contained identifying details. The new HTTP case failed with 400 on the first safe correction. Valid corrections now save privately across requests while unsafe remaining inputs prevent publication. The focused summary suite passed five SQLite cases after the fix.
