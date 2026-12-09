# Testing and open bugs

Four test suites. All of them use a temporary database, so the real data is never touched. The "BUG" probes **fail on purpose**: each one shows a real bug that is documented and **not fixed yet**.

| Suite | Command | What it checks | Last result (9 Dec 2026) |
|-------|---------|----------------|--------------------------|
| API | `node --test src/backend/tests/api.test.js` | 20 tests of the HTTP API (validation, price, double booking, idempotency, cancel) + 4 bug probes | 20 passed, 4 probes fail |
| Database | `node --test src/backend/tests/db.test.js` | 20 tests of tables, constraints, trigger, foreign keys + 4 bug probes | 20 passed, 4 probes fail |
| Browser (frontend) | `python3 src/frontend/tests/frontend_test.py` | 20 tests in real Chrome + 8 probes | 23 of 28 passed (5 probes fail) |
| End to end | `python3 e2e/e2e_test.py` | 19 journeys: browser, server and database file checked together | 16 of 19 passed (3 findings) |

Browser and end-to-end tests need Python 3, Playwright and Chrome. More detail on the API tests: [`reports/BACKEND_TEST_REPORT.md`](reports/BACKEND_TEST_REPORT.md).

## Open bugs (16, none fixed yet)

| ID | Where | Problem |
|----|-------|---------|
| API-1 | server | JSON `null` or a non-string field in the body gives HTTP 500 instead of 422 |
| API-2 | server | A malformed URL (bad percent-encoding) gives HTTP 500 |
| API-3 | server | `room_type_id: "abc"` books a room of any type |
| API-4 | server | Replaying a request after the booking was cancelled returns the old answer "CONFIRMED" |
| DB-1 | schema | The no-overlap trigger runs on INSERT only, so an UPDATE of the dates can create an overlap |
| DB-2 | schema | A negative `total_price` is accepted |
| DB-3 | schema | Date strings are not validated (any text is accepted) |
| DB-4 | schema | `email_outbox.booking_id` has no foreign key |
| FE-A | booking page | Enter key does nothing on steps 1 and 2 and starts the payment check in the background |
| FE-B | booking page | A past date in the URL is accepted |
| FE-E | staff page | Reset dialog says data is "in this browser" although it is on the server |
| FE-G | booking page | A card of all zeros passes the Luhn check |
| FE-H | booking page | One-character names (valid in many languages) are rejected |
| E2E-1 | booking page | After paying on a 375 px phone the confirmation page is wider than the screen (CSS `grid-template-columns: 1fr` should be `minmax(0, 1fr)`) |
| E2E-2 | docs page | Same cause: the page is 451 px wide on a 375 px phone |
| E2E-3 | staff page | The "100 test bookings" button runs in browser memory; it says "saved in the database" but the real database gets 0 rows |

## Not covered
Payment and e-mail are simulated. Only Chrome was used. The staff page has no login: anyone can press "Reset all data".
