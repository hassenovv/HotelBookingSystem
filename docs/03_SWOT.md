# SWOT analysis of GrandStay

| | Helpful | Harmful |
|---|---------|---------|
| **Internal** | **Strengths**<br>- No commission: the hotel keeps all of the price<br>- Double booking is blocked in the database, not only in the website<br>- Price is calculated on the server<br>- No npm packages: easy to run (Node.js 22.5+)<br>- About 80 automated tests (backend, database, frontend, end-to-end) | **Weaknesses**<br>- Payment and e-mail are simulated<br>- No user accounts and no login for staff<br>- English only<br>- No search by text; only search by dates and room type<br>- Known open bugs (see `docs/TESTING.md`) |
| **External** | **Opportunities**<br>- Tourism in Kazakhstan is growing (+12% guests in 2025)<br>- Many bookings still arrive by phone, so a direct channel is missing<br>- Local payment methods could be added<br>- Kazakh and Russian versions would fit local guests | **Threats**<br>- Large marketplaces (Booking.com, Kaspi Travel) already have the guests<br>- Guests may not trust a new small site with card data<br>- Real payment and data-protection rules need work before real use |
