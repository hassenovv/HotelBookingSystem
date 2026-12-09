/* Database test suite: 20 tests on src/backend/schema.sql + seed/seed.sql (SQLite, in memory).
   Run:  node --test src/backend/tests/db.test.js        (Node.js 22.5+) */
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { DatabaseSync } = require('node:sqlite');

function fresh() {
  const db = new DatabaseSync(':memory:');
  db.exec('PRAGMA foreign_keys = ON;');
  db.exec(fs.readFileSync(path.join(__dirname, '..', 'schema.sql'), 'utf8'));
  db.exec(fs.readFileSync(path.join(__dirname, '..', '..', '..', 'seed', 'seed.sql'), 'utf8'));
  return db;
}
function user(db, email) {
  return Number(db.prepare('INSERT INTO users (first_name,last_name,email,phone_number) VALUES (?,?,?,?)').run('Ai', 'Nur', email || 'a@t.kz', '+7701').lastInsertRowid);
}
function book(db, u, room, cin, cout, status, price) {
  return Number(db.prepare('INSERT INTO bookings (user_id,room_id,check_in_date,check_out_date,total_price,status,created_at) VALUES (?,?,?,?,?,?,?)')
    .run(u, room, cin, cout, price === undefined ? 100 : price, status || 'CONFIRMED', '2030-01-01T00:00:00Z').lastInsertRowid);
}
const q = (db, sql, ...a) => db.prepare(sql).all(...a);

/* ---- structure and seed ---- */
test('01 all 6 tables exist', () => {
  const names = q(fresh(), "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").map(r => r.name).sort();
  assert.deepEqual(names, ['bookings', 'email_outbox', 'idempotency_keys', 'room_types', 'rooms', 'users']);
});
test('02 seed: 3 room types with prices 90 / 150 / 260', () => {
  assert.deepEqual(q(fresh(), 'SELECT price_per_night p FROM room_types ORDER BY 1').map(r => r.p), [90, 150, 260]);
});
test('03 seed: 40 rooms, 14 Standard / 14 Deluxe / 12 Suite', () => {
  const r = q(fresh(), 'SELECT room_type_id t, COUNT(*) n FROM rooms GROUP BY 1 ORDER BY 1').map(x => x.n);
  assert.deepEqual(r, [14, 14, 12]);
});
test('04 seed: no bookings and no users at start', () => {
  const db = fresh();
  assert.equal(q(db, 'SELECT COUNT(*) n FROM bookings')[0].n, 0); assert.equal(q(db, 'SELECT COUNT(*) n FROM users')[0].n, 0);
});
test('05 schema can be applied twice (IF NOT EXISTS)', () => {
  const db = fresh(); db.exec(fs.readFileSync(path.join(__dirname, '..', 'schema.sql'), 'utf8'));
});

/* ---- constraints ---- */
test('06 room_number is UNIQUE', () => {
  assert.throws(() => fresh().prepare("INSERT INTO rooms (room_number,room_type_id) VALUES ('101',1)").run(), /UNIQUE/);
});
test('07 price_per_night must be > 0', () => {
  assert.throws(() => fresh().prepare("INSERT INTO room_types (type_name,price_per_night) VALUES ('Free',0)").run(), /CHECK/);
});
test('08 users.email is UNIQUE and case-insensitive', () => {
  const db = fresh(); user(db, 'John@x.kz'); assert.throws(() => user(db, 'john@X.KZ'), /UNIQUE/);
});
test('09 booking status must be PENDING / CONFIRMED / CANCELLED', () => {
  const db = fresh(); const u = user(db);
  assert.throws(() => book(db, u, 1, '2030-05-01', '2030-05-03', 'DONE'), /CHECK/);
});
test('10 check_out must be after check_in', () => {
  const db = fresh(); const u = user(db);
  assert.throws(() => book(db, u, 1, '2030-05-03', '2030-05-03'), /CHECK/);
});
test('11 foreign keys: booking needs an existing user and room', () => {
  const db = fresh(); const u = user(db);
  assert.throws(() => book(db, 999, 1, '2030-05-01', '2030-05-02'), /FOREIGN KEY/);
  assert.throws(() => book(db, u, 999, '2030-05-01', '2030-05-02'), /FOREIGN KEY/);
});
test('12 cannot delete a room type that still has rooms', () => {
  assert.throws(() => fresh().prepare('DELETE FROM room_types WHERE room_type_id = 1').run(), /FOREIGN KEY/);
});
test('13 NOT NULL: user without first name is refused', () => {
  assert.throws(() => fresh().prepare("INSERT INTO users (last_name,email) VALUES ('N','n@t.kz')").run(), /NOT NULL/);
});

/* ---- double-booking trigger ---- */
test('14 trigger: overlapping active booking is refused', () => {
  const db = fresh(); const u = user(db); book(db, u, 1, '2030-05-01', '2030-05-05');
  assert.throws(() => book(db, u, 1, '2030-05-03', '2030-05-06'), /UNIQUE_VIOLATION/);
});
test('15 trigger: same dates, other room is allowed', () => {
  const db = fresh(); const u = user(db); book(db, u, 1, '2030-05-01', '2030-05-05'); book(db, u, 2, '2030-05-01', '2030-05-05');
});
test('16 trigger: check-out day = next check-in day is allowed', () => {
  const db = fresh(); const u = user(db); book(db, u, 1, '2030-05-01', '2030-05-05'); book(db, u, 1, '2030-05-05', '2030-05-07');
});
test('17 trigger: a CANCELLED booking frees the room', () => {
  const db = fresh(); const u = user(db); book(db, u, 1, '2030-05-01', '2030-05-05', 'CANCELLED'); book(db, u, 1, '2030-05-02', '2030-05-04');
});
test('18 trigger: booking inside a longer stay is refused', () => {
  const db = fresh(); const u = user(db); book(db, u, 1, '2030-05-01', '2030-05-20');
  assert.throws(() => book(db, u, 1, '2030-05-05', '2030-05-06'), /UNIQUE_VIOLATION/);
});

/* ---- idempotency + email tables ---- */
test('19 idempotency_keys: same key cannot be stored twice', () => {
  const db = fresh(); const s = db.prepare("INSERT INTO idempotency_keys VALUES ('k','{}','t')"); s.run();
  assert.throws(() => s.run(), /UNIQUE/);
});
test('20 email_outbox accepts a row and ids auto-increment', () => {
  const db = fresh(); const s = db.prepare("INSERT INTO email_outbox (booking_id,to_email,subject,sent_at) VALUES (?,?,?,?)");
  const a = Number(s.run(1, 'a@t.kz', 's', 't').lastInsertRowid), b = Number(s.run(2, 'b@t.kz', 's', 't').lastInsertRowid);
  assert.equal(b, a + 1);
});

/* ---- extra checks that reveal bugs (assert the CORRECT behaviour; failing = bug) ---- */
test('BUG-1 UPDATE can create a double booking (trigger only covers INSERT)', () => {
  const db = fresh(); const u = user(db);
  book(db, u, 1, '2030-05-01', '2030-05-05', 'CONFIRMED');
  const c = book(db, u, 1, '2030-05-02', '2030-05-04', 'CANCELLED');
  assert.throws(() => db.prepare("UPDATE bookings SET status='CONFIRMED' WHERE booking_id=?").run(c), /UNIQUE_VIOLATION|overlap/i, 'a cancelled booking was re-activated on an occupied room');
});
test('BUG-2 negative or zero total_price is accepted', () => {
  const db = fresh(); const u = user(db);
  assert.throws(() => book(db, u, 1, '2030-05-01', '2030-05-02', 'CONFIRMED', -50), /CHECK/, 'total_price = -50 was saved');
});
test('BUG-3 dates are not validated as dates (any text passes)', () => {
  const db = fresh(); const u = user(db);
  assert.throws(() => book(db, u, 1, 'tomorrow', 'zzz', 'CONFIRMED'), /CHECK/, "check_in 'tomorrow' / check_out 'zzz' were saved");
});
test('BUG-4 email_outbox has no foreign key: e-mail for a non-existent booking is saved', () => {
  const db = fresh();
  assert.throws(() => db.prepare("INSERT INTO email_outbox (booking_id,to_email,subject,sent_at) VALUES (99999,'a@t.kz','s','t')").run(), /FOREIGN KEY/);
});
