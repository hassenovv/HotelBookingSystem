# Backend Test Report

**Project:** GrandStay hotel booking, backend (`backend/server.js`, SQLite)
**Test file:** `backend/tests/api.test.js` (Node built-in test runner, no npm packages)
**Run:** `node --test backend/tests/api.test.js`
**Method:** each run starts a real server on a free port with a temporary database, then sends real HTTP requests. The real `hotel.db` is never touched.

## Summary

| | Count |
|---|---|
| Planned tests | 20 |
| Passed | 20 |
| Extra tests written to expose bugs | 4 |
| Failed (= bugs found) | 4 (3 main + 1 extra) |

## The 20 tests (all pass)

| # | Area | What is checked |
|---|---|---|
| 01 | Health | `/api/health` returns ok, 40 rooms, 3 types |
| 02 | Room types | prices 90 / 150 / 260 |
| 03 | Routing | unknown endpoint gives 404 JSON |
| 04 | Availability | counts and total price for 3 nights = 270 |
| 05 | Dates | check-out before check-in gives 422 |
| 06 | Dates | check-in in the past gives 422 |
| 07 | Dates | stay over 30 nights gives 422 |
| 08 | Dates | impossible date (30 Feb) gives 422 |
| 09 | Booking | 201, CONFIRMED, price taken from the server (fake browser price ignored), email row written |
| 10 | Validation | bad name, e-mail, phone give 422 with field names |
| 11 | Validation | missing payment token and idempotency key give 422 |
| 12 | Payment | card ...0002 declined: 402, room released |
| 13 | Payment | card ...9995 timeout: 202 PENDING, room stays held |
| 14 | Idempotency | the same key twice gives one booking, replay flagged |
| 15 | Concurrency | 50 parallel requests for one room: 1 saved, 49 refused (409) |
| 16 | Dates | check-out day = next check-in day is allowed |
| 17 | Cancel | frees the room; second cancel 409; unknown id 404 |
| 18 | My bookings | e-mail lookup is case-insensitive |
| 19 | Security | SQL injection in e-mail is harmless |
| 20 | Security | path traversal and hidden files are blocked (404) |

## Bugs found

### BUG-1 (Medium): server crashes with 500 on unexpected JSON types
- **Where:** `validateCreate()` and `reserve()` in `server.js`.
- **How to reproduce:** `POST /api/bookings` with body `null`, or with `"first_name": 12` or a numeric `phone_number`.
- **Actual:** HTTP 500 `SERVER_ERROR` (`TypeError: Cannot read properties of null` / `g.first_name.trim is not a function`).
- **Expected:** HTTP 422 with a field error.
- **Cause:** the validator uses `String(...)` for length checks, but `reserve()` later calls `.trim()` on the raw value, and `validateCreate` reads `body.check_in_date` without checking that `body` is an object.
- **Fix:** at the top of `validateCreate` reject non-objects; convert guest fields with `String(x).trim()` once and use the converted values.

### BUG-2 (Low): malformed URL gives 500
- **Where:** `serveStatic()`.
- **How to reproduce:** `GET /%E0%A4%A`
- **Actual:** HTTP 500 (`decodeURIComponent` throws `URIError`).
- **Expected:** 400 or 404.
- **Fix:** wrap `decodeURIComponent` in try/catch and return 400.

### BUG-3 (Medium): invalid `room_type_id` books a room of any type
- **Where:** `reserve()` calls `freeRooms(Number(body.room_type_id), ...)`, and `freeRooms` uses `typeId || null`.
- **How to reproduce:** `POST /api/bookings` with `"room_type_id": "abc"`.
- **Actual:** HTTP 201, a Standard room is booked, because `NaN || null` becomes "no filter".
- **Expected:** 422 "Choose a room type." The same applies to a non-existent id such as 999, which now gives 409 "no rooms" instead of 422/404.
- **Fix:** validate that `room_type_id` is a positive integer that exists in `room_types`.

### BUG-4 (Low/Medium): idempotent replay returns a stale status
- **Where:** `createBooking()` replays the stored response from `idempotency_keys`.
- **How to reproduce:** create a booking, cancel it, then send the same request (same key) again.
- **Actual:** the response says `CONFIRMED` with `replayed: true`, while the booking is CANCELLED.
- **Expected:** the replay should show the current status (or the key should be rejected).
- **Fix:** on replay, re-read the booking by id with `getBookingRow()` and return its current state.

## Other observations (not tested as bugs, by design for a demo)
- Staff endpoints (`/api/staff/reset`, `/api/staff/seed`) and `/api/tables/*` have no login, so anyone who reaches the server can wipe data or read all guest e-mails. Acceptable for a demo, must be protected in production.
- `GET /api/bookings?email=` and `POST /api/bookings/:id/cancel` need no authentication (anyone who knows an e-mail or booking number can see or cancel).
- A booking left PENDING after a payment timeout holds the room forever; there is no expiry job.
- The 700 ms payment delay and email are simulated.
