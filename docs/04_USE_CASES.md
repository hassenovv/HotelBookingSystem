# Use-case diagram

```mermaid
flowchart LR
  G([Guest])
  R([Receptionist])
  M([Hotel manager])
  PAY([Payment service<br/>simulated])
  MAIL([E-mail service<br/>simulated])

  subgraph System[GrandStay Hotel Booking System]
    UC1((Search free rooms<br/>by dates and type))
    UC2((Book a room))
    UC3((Pay by card))
    UC4((Get confirmation e-mail))
    UC5((Find my bookings<br/>by e-mail))
    UC6((Cancel my booking))
    UC7((View and filter<br/>all bookings))
    UC8((Confirm payment<br/>at the desk))
    UC9((Cancel any booking))
    UC10((See room board<br/>for a date))
    UC11((Run acceptance tests))
  end

  G --- UC1
  G --- UC2
  G --- UC5
  G --- UC6
  UC2 -. include .-> UC3
  UC3 -. include .-> UC4
  UC3 --- PAY
  UC4 --- MAIL
  R --- UC7
  R --- UC8
  R --- UC9
  R --- UC10
  M --- UC7
  M --- UC10
  M --- UC11
```

![Use-case diagram](img/use-case-diagram.png)

| Use case | Actor | Main flow | Failure handled |
|----------|-------|-----------|-----------------|
| Search free rooms | Guest | Choose dates, see free rooms and the price per type | Check-out before check-in, more than 30 nights |
| Book a room | Guest | 3 steps: stay, details, payment | No rooms left: message, nothing charged |
| Pay by card | Guest | Card is checked in the browser; only a token is sent | Declined card: room released. Slow payment: booking stays PENDING |
| Find / cancel my booking | Guest | Type e-mail, press Cancel | Unknown e-mail: "No bookings found" |
| Confirm payment at the desk | Receptionist | Press "Paid at desk" on a PENDING booking | - |
| Run acceptance tests | Manager | "50 guests, 1 room" button | - |
