# Aim and objectives

## Problem
A small hotel with 40 rooms takes bookings by phone and writes them in a paper book. Receptionists make mistakes, two guests can get the same room, and guests cannot book at night.

## Aim
Build a hotel booking website with a backend and a database, so that a guest can choose dates and a room, pay by card, and receive a confirmation, and so that staff see all bookings in one place and double bookings are impossible.

## Objectives (SMART)
| # | Objective | How we measure it | Status |
|---|-----------|-------------------|--------|
| 1 | A guest can search free rooms for chosen dates | `GET /api/availability` shows free rooms per type | Done |
| 2 | A guest can book and pay online in under 3 minutes | 3-step form; end-to-end test E2E-01 | Done (payment simulated) |
| 3 | One room can never be booked twice for the same dates | 50 parallel requests save exactly 1 booking (E2E-13); database trigger `bookings_no_overlap` | Done |
| 4 | The price is set by the server, not by the browser | E2E-10 changes the price in the request; the saved price is still correct | Done |
| 5 | A failed payment leaves no booking and frees the room | E2E-06 (declined card) | Done |
| 6 | A guest can find and cancel a booking by e-mail | E2E-03, E2E-04 | Done |
| 7 | Staff see, filter, confirm and cancel bookings | Staff panel (`staff.html`) | Done (no login yet) |
| 8 | The system is tested in a real browser against the real database | `e2e/e2e_test.py`, 19 journeys, report in `docs/reports/E2E_TEST_REPORT.pdf` | Done; 3 findings documented |

## Users
- **Guests** book and pay online.
- **Receptionists** see and change bookings.
- **Hotel manager** needs one place with all bookings and no double bookings.

## Scope
In scope: guest booking website, booking database, staff panel, simulated payment and e-mail.
Out of scope: mobile app, connection to other booking sites, real payment provider, user accounts.
