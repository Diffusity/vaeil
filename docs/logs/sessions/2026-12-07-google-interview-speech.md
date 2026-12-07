# Google Cloud voice interview practice

The user requested Google Cloud Text-to-Speech and Speech-to-Text for interview simulations. The controls run within the approved Member's private interview when `VAEIL_GOOGLE_SPEECH=1`. The separate public walkthrough remains a simulation. This availability decision changes when the user requests a public voice flow and a corresponding provider configuration.

Text-to-speech receives the generic prompt without previous answers. Microphone capture stops after 30 seconds, and audio is sent only when the Member chooses Transcribe recording. The server limits concurrent provider requests and checks the input type and byte count. The result enters the existing answer field only after Member review. Voice attempts do not create transcript entries or audio records.

TypeScript, the production frontend build, Ruff, nine focused Python cases, and the Chrome consent and transcription flow passed. Seven PostgreSQL variants were skipped locally. No Google Cloud credentials were configured for an end-to-end provider call, and this branch was not deployed.
