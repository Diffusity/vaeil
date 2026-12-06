# Same-origin submission walkthrough

The user requested the interactive UI on the existing submission URL. Render showed the T11 merge `c1f857c` as the live revision. The release branch adds the walkthrough to that revision so it can be deployed independently of unreleased backend work.

The application serves `/demo` from its own build. The Vaeil home page links to it and still exposes the original application. The walkthrough uses browser memory and fictional data. The route's content policy forbids API calls and form submissions. Resetting or reloading clears the session.

Local TypeScript and frontend build checks passed. Ruff, assumption validation, and the Python suite passed with 742 tests and 152 skips. The browser regression covers the public entry, Match explanation gate, mutual acceptance, simulated delivery, reset, and return to the main application.
