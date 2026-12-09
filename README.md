# GrandStay Hotel Booking System

| | |
|---|---|
| **Lecture time** | Thursday |
| **Practice group** | 4 (group name: TODO) |
| **Team number** | TODO |
| **Project name** | GrandStay Hotel Booking System |
| **Course** | Introduction to Information Systems, KBTU |

## Team

| Student ID | GitHub username | Contribution |
|------------|-----------------|--------------|
| 25B150379 | hassenovv | Backend (Node.js API, SQLite, payment/e-mail simulation) and research |
| TODO | TODO | Quality assurance and presentation |
| TODO | TODO | Database creation and documentation |
| TODO | TODO | Frontend and UI design |

> Every member must commit from their own GitHub account. The first commits of this branch were prepared with an AI assistant and must be re-committed by the team members under their own accounts (see `AI_USAGE.md`).

## What the system does

A small hotel (40 rooms, 3 room types) used to take bookings by phone and paper. GrandStay is a hotel booking website with a real backend and database:

- a guest searches free rooms by dates, books in 3 steps, pays by card and gets a confirmation;
- the price is calculated on the server; the card number never leaves the browser (only a token is sent);
- double booking is blocked twice: in the server transaction and by a database trigger;
- staff see, filter, confirm and cancel bookings, and see a room board for any date;
- a failed payment leaves nothing behind; a slow payment leaves the booking PENDING.

Payment and e-mail are **simulated** (no real money, e-mail text is saved in the `email_outbox` table).

## How to run

Needs **Node.js 22.5 or newer** (built-in SQLite). No `npm install`, no passwords, no API keys.

```bash
git clone <this repo> && cd <repo folder>
git checkout exam-final-base
node src/backend/server.js          # or ./start-server.sh (Mac/Linux), start-server.bat (Windows)
```

Open http://localhost:3000. Proof of the connection frontend, backend and database: http://localhost:3000/connection.html.
The database file is created automatically on first start from `src/backend/schema.sql` and the seed data (`seed/seed.sql`). To change the port or the database file, copy `.env.example` to `.env` and start with `node --env-file=.env src/backend/server.js`.

## Status of the 4 demo components

| Component | Status | What exists / what is missing |
|-----------|--------|-------------------------------|
| 5+ functions | Works | Search free rooms, book (3 steps), pay (simulated), My bookings by e-mail, cancel, staff table with filter, confirm "paid at desk", room board, acceptance tests, live connection proof. **Missing:** user registration / login / profile. |
| Multi-language | **Missing** | English only. |
| Search | Partial | Search of free rooms by dates and room type, and bookings by e-mail. No text search across several data types. |
| Admin panel | Partial | Staff panel: read, filter, confirm, cancel. **Missing:** create / edit / delete of rooms and room types, login and role-based access. |

## Repository structure

```
README.md  AI_USAGE.md  .env.example  .gitignore
src/
  frontend/    the website (HTML, CSS, vanilla JavaScript) + browser tests
  backend/     server.js (HTTP API), schema.sql (tables + trigger) + unit/API tests
seed/          seed.sql: starting data (3 room types, 40 rooms)
e2e/           end-to-end test suite (browser + server + database)
docs/          aim and objectives, competitors, SWOT, use cases, ER diagram, test reports, team guide
```

## Documents (docs/)

1. [Aim and objectives](docs/01_AIM_AND_OBJECTIVES.md)
2. [Competitor analysis](docs/02_COMPETITOR_ANALYSIS.md)
3. [SWOT](docs/03_SWOT.md)
4. [Use-case diagram](docs/04_USE_CASES.md)
5. [ER diagram](docs/05_ER_DIAGRAM.md)
6. Test reports: [`docs/reports/`](docs/reports/) (backend, database, frontend, end-to-end)

## Tests

```bash
node --test src/backend/tests/api.test.js          # API: 20 tests + 4 bug probes
node --test src/backend/tests/db.test.js           # database: 20 tests + 4 bug probes
python3 src/frontend/tests/frontend_test.py        # browser: 20 tests + 8 probes (needs Playwright + Chrome)
python3 e2e/e2e_test.py                            # end to end: 19 journeys (needs Playwright + Chrome)
```

All tests use a temporary database. The bug probes **fail on purpose**: they document real, still open bugs (13 in the first three reports, 3 more in the end-to-end report).
