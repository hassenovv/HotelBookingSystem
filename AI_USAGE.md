# AI usage

## Tools
- **Claude** (Anthropic, chat assistant with a coding environment). Used by Khassen Iliyas (GitHub: hassenovv). No other AI tool is recorded here.
- Other team members: **TODO, each member adds their own AI use here.**

## What Claude was used for
| Area | What Claude did | Files |
|------|-----------------|-------|
| Website and backend | Wrote the first version of the hotel website (HTML, CSS, JavaScript), the Node.js server with SQLite, the schema with the anti-double-booking trigger, the idempotency keys and the simulated payment | `src/frontend/`, `src/backend/server.js`, `src/backend/schema.sql`, `seed/seed.sql` |
| Tests | Wrote four test suites: API (20), database (20), browser (20 + probes), end-to-end (19) | `src/backend/tests/`, `src/frontend/tests/`, `e2e/` |
| Bug hunting | Wrote extra probes to look for bugs and documented 16 findings | `docs/TESTING.md` |
| Reports | Drafted the test reports with screenshots and simple-language summaries (kept outside the repository) | `docs/TESTING.md` |
| Documents | Drafted the aim and objectives, competitor table, SWOT, use-case and ER diagrams (text and Mermaid) from our earlier course reports | `docs/01_...` to `docs/05_...` |
| Presentation | Drafted the 7-slide deck, speaker text and answers to likely questions (not in this repo) | not in repo |
| Repository | Moved the code into the exam layout (`src/`, `seed/`, `.env.example`, `.gitignore`), wrote README text | whole repo |

## What was checked
- Every test suite was **run**, not only written. Results of the last run after the restructuring: API 20 passed (+4 failing bug probes), database 20 passed (+4 failing probes), browser 23 of 28 (the 5 failing are bug probes), end-to-end 16 of 19 (3 documented findings).
- Bug claims were verified by running them. One description was wrong at first (frontend bug about the Enter key): it was checked again by script and corrected.
- The end-to-end suite reads the real SQLite file after each browser action, so a passing test shows data really was saved, not only that the screen said so. It also found that the staff button "100 test bookings" runs in browser memory and not on the server.
- The CSS cause of the two phone-width bugs was confirmed by injecting the fix in the browser.
- Competitor figures (commission, price) come from public sources listed in `docs/02_COMPETITOR_ANALYSIS.md`; they were not checked with the companies.

## What was changed or is still open
- 16 bugs are **documented but not fixed** (see `docs/TESTING.md`).
- Missing for the final demo: multi-language UI, login and roles, admin CRUD for rooms, text search. See the status table in `README.md`.
- The first commits on this branch have the AI assistant as author. For grading, each member must commit from their own GitHub account.

## Team review (to be filled in by the team)
- What each member read and understood before submitting: TODO
- What each member changed by hand: TODO
- What each member would explain in the defense (two code pieces): TODO
