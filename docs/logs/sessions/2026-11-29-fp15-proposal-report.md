# FP15 proposal Report, first HTTP slice

29 November 2026. Issue #53, based on aca98b8. The authorized authenticated HTTP seam reproduced a 404 when a participant reported a pending proposal before any decision or explanation. Expected a 201 receipt and a private, pending Admin queue row. Red commit 69ebb6a. The approved first slice adds an independent Match Report table so existing Conversation Reports retain their stored shape and HTTP representation. Participant and Admin checks use the current session, and Report creation and audit commit together.

The new scenario and the five existing SQLite T11 scenarios passed with the socket-free local ASGI runner. Ruff and TypeScript passed. The PostgreSQL service, complete browser flow and permanent Block race remain unverified. The Member controls and pre-Conversation Block belong to later slices.
