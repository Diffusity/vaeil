# 2026-12-07 Voice interview deployment

- Published the voice interview build at 9870ea1a63ce0991904fe1b05c3fd55677f9d25e in https://github.com/Diffusity/vaeil/pull/84. GitHub checks started.
- No local Google Cloud application credentials were found. The console asked the account owner to verify their sign-in, so control of that tab was handed over.
- Pending an existing billing-enabled project and usable credentials, then Render configuration, a verified deployment, and a live synthetic voice check. No live configuration was changed.

- After sign-in, Google Cloud showed repoSphere selected and billing disabled on every visible project. The billing page was handed back for account-owner action. The container and secret-scanning checks passed, and the Windows and repository checks were still running. Render configuration and the live site were untouched.

## Groq alternative

- The user requested an alternative provider and an AI coaching API while the Google billing setup was blocked. Groq is opt-in for English voice practice. Consent names the active provider and is bound to it.
- Coaching for the demo uses a fixed fictional example and reads no Member content into the provider request. Revisit the scope if the user approves a provider and data policy for personalized coaching.
- Local results: seven Python checks passed, two PostgreSQL variants skipped, two Chromium scenarios passed, and the frontend build, type check and Ruff passed. Provider requests used fixtures. Render still needs a Groq API key before live verification.

## Live verification and playback recovery

- Render deployed the checked Groq build at f38eb358ad0e03cac24eadd1f9b3cd8f3e26d51c. One fictional Member with no publishable profile received a live coaching suggestion. Groq transcribed a synthetic answer, the endpoint required Groq-specific consent, and the saved transcript stayed empty.
- The live Groq speech request failed. The follow-up provides an opt-in local browser voice for the generic prompt only, and records redacted upstream statuses to make cloud playback failures diagnosable.

- Replaced the device-voice experiment with four bundled generic prompt clips for browsers that lack device speech synthesis. The clips are generated locally with Piper using LJ Speech. The server returns a normal audio response when cloud playback fails. Focused HTTP checks passed against the recordings.
