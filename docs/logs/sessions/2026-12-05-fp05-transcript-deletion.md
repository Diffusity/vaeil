# Private interview transcript deletion

The #43 HTTP test returned 405 on deletion before implementation. The browser test reached the existing transcript and failed at the missing deletion control. An approved Member now confirms deletion from their own interview. A generation check prevents a stale answer from restoring deleted content or a stale delete from clearing a restarted interview. The owner can resume from the first question and the other Member’s transcript stays intact.

Verified two browser tests, 752 Python tests, Ruff, assumption validation, TypeScript and the build. PostgreSQL variants were skipped locally. The prior resumable interview is already on master in #76.
