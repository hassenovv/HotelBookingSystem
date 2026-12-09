# ER diagram

```mermaid
erDiagram
  ROOM_TYPES ||--o{ ROOMS : defines
  ROOMS ||--o{ BOOKINGS : "assigned to"
  USERS ||--o{ BOOKINGS : makes

  ROOM_TYPES {
    int room_type_id PK
    text type_name UK
    numeric price_per_night
  }
  ROOMS {
    int room_id PK
    text room_number UK
    int room_type_id FK
    text room_notes
  }
  USERS {
    int user_id PK
    text first_name
    text last_name
    text email UK
    text phone_number
  }
  BOOKINGS {
    int booking_id PK
    int user_id FK
    int room_id FK
    text check_in_date
    text check_out_date
    numeric total_price
    text status "PENDING, CONFIRMED, CANCELLED"
    text special_requests
    text created_at
  }
```

Original diagram image from the Data task: [`src/frontend/assets/er-diagram.jpg`](../src/frontend/assets/er-diagram.jpg).

Two helper tables are not part of the business model: `idempotency_keys` (same request twice gives the same answer, no second booking) and `email_outbox` (every confirmation e-mail the server "sent").

## Rules in the database
- `bookings_no_overlap` trigger: a second active booking for the same room and overlapping dates is refused.
- `CHECK (check_out_date > check_in_date)` and `CHECK (status IN (...))`.
- `email` is unique (case-insensitive); foreign keys are switched on.
- Known gap: the trigger runs on INSERT only, so an UPDATE of dates can bypass it (found by our database tests, see `docs/reports/DB_TEST_REPORT.pdf`).
