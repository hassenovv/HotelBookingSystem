# ER diagram

```mermaid
erDiagram
  ROOM_TYPES ||--o{ ROOMS : defines
  ROOMS ||--o{ BOOKINGS : "assigned to"
  USERS ||--o{ BOOKINGS : makes
  BOOKINGS ||..o{ EMAIL_OUTBOX : "logical link, not enforced"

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
  EMAIL_OUTBOX {
    int email_id PK
    int booking_id FK "not enforced by the database"
    text to_email
    text subject
    text sent_at
  }
  IDEMPOTENCY_KEYS {
    text idem_key PK
    text response
    text created_at
  }
```

![ER diagram](img/er-diagram.png)

Original diagram image from the Data task: [`src/frontend/assets/er-diagram.jpg`](../src/frontend/assets/er-diagram.jpg).

Six tables in total. Four are the business model (room_types, rooms, users, bookings). Two are helper tables: `idempotency_keys` (same request twice gives the same answer, no second booking) and `email_outbox` (every confirmation e-mail the server "sent"; its `booking_id` is a logical foreign key that the database does not enforce).

## Rules in the database
- `bookings_no_overlap` trigger: a second active booking for the same room and overlapping dates is refused.
- `CHECK (check_out_date > check_in_date)` and `CHECK (status IN (...))`.
- `email` is unique (case-insensitive); foreign keys are switched on.
- Known gap: the trigger runs on INSERT only, so an UPDATE of dates can bypass it (found by our database tests, see `docs/TESTING.md`).
