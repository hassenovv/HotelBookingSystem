/* Backend test suite: 20 tests. Run:  node --test src/backend/tests/api.test.js
   Starts a real server on a free port with a temporary database, so the
   real hotel.db is never touched. Needs Node.js 22.5+ (no npm packages). */
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { spawn } = require('node:child_process');
const path = require('node:path');
const os = require('node:os');
const fs = require('node:fs');
const http = require('node:http');

const PORT = 3900 + Math.floor(Math.random() * 90);
const BASE = 'http://localhost:' + PORT;
const DB = path.join(os.tmpdir(), 'hotel-test-' + process.pid + '.db');
let child;

function iso(offset) { const d = new Date(); d.setDate(d.getDate() + offset); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 10); }
let keyN = 0;
function body(over) {
  return Object.assign({
    guest: { first_name: 'Aigerim', last_name: 'Nurlanova', email: 'a' + (++keyN) + '@test.kz', phone_number: '+7 701 111 2233' },
    room_type_id: 1, check_in_date: iso(10), check_out_date: iso(12),
    payment_token: 'tok_4242_abc', idempotency_key: 'k-' + process.pid + '-' + keyN, special_requests: ''
  }, over || {});
}
async function api(method, url, data, raw) {
  const r = await fetch(BASE + url, { method, headers: { 'Content-Type': 'application/json' }, body: raw !== undefined ? raw : (data ? JSON.stringify(data) : undefined) });
  const text = await r.text(); let json = null; try { json = JSON.parse(text); } catch (e) { /* not json */ }
  return { status: r.status, json, text };
}
const post = (u, d, raw) => api('POST', u, d, raw);
const get = (u) => api('GET', u);

test.before(async () => {
  child = spawn(process.execPath, [path.join(__dirname, '..', 'server.js')], { env: Object.assign({}, process.env, { PORT: String(PORT), DB_FILE: DB }), stdio: 'ignore' });
  for (let i = 0; i < 50; i++) { try { const r = await fetch(BASE + '/api/health'); if (r.ok) return; } catch (e) { /* wait */ } await new Promise(r => setTimeout(r, 100)); }
  throw new Error('server did not start');
});
test.after(() => { child.kill(); for (const s of ['', '-wal', '-shm']) try { fs.unlinkSync(DB + s); } catch (e) { /* ignore */ } });

/* ---- basic endpoints ---- */
test('01 health: returns ok and table counts', async () => {
  const r = await get('/api/health');
  assert.equal(r.status, 200); assert.equal(r.json.status, 'ok');
  assert.equal(r.json.database.tables.rooms, 40); assert.equal(r.json.database.tables.room_types, 3);
});
test('02 room-types: 3 types with prices 90/150/260', async () => {
  const r = await get('/api/room-types');
  assert.deepEqual(r.json.map(t => t.price_per_night), [90, 150, 260]);
});
test('03 unknown endpoint: 404 JSON', async () => {
  const r = await get('/api/nope'); assert.equal(r.status, 404); assert.equal(r.json.code, 'NOT_FOUND');
});

/* ---- availability / dates ---- */
test('04 availability: counts and total price', async () => {
  const r = await get('/api/availability?in=' + iso(40) + '&out=' + iso(43));
  assert.equal(r.status, 200); assert.equal(r.json.nights, 3);
  assert.equal(r.json.types[0].total_price, 270);
});
test('05 availability: check-out before check-in is rejected (422)', async () => {
  const r = await get('/api/availability?in=' + iso(10) + '&out=' + iso(9)); assert.equal(r.status, 422);
});
test('06 availability: past check-in is rejected', async () => {
  const r = await get('/api/availability?in=' + iso(-3) + '&out=' + iso(2)); assert.equal(r.status, 422);
  assert.ok(r.json.fields.check_in_date);
});
test('07 availability: stay longer than 30 nights is rejected', async () => {
  const r = await get('/api/availability?in=' + iso(5) + '&out=' + iso(40)); assert.equal(r.status, 422);
});
test('08 availability: impossible date 2026-02-30 is rejected', async () => {
  const r = await get('/api/availability?in=2030-02-30&out=2030-03-02'); assert.equal(r.status, 422);
});

/* ---- booking creation ---- */
test('09 create booking: 201, CONFIRMED, price from server, email written', async () => {
  const b = body({ total_price: 1 });                       // a fake price from the browser must be ignored
  const r = await post('/api/bookings', b);
  assert.equal(r.status, 201); assert.equal(r.json.status, 'CONFIRMED'); assert.equal(r.json.total_price, 180);
  const mail = await get('/api/tables/email_outbox');
  assert.ok(mail.json.some(m => m.booking_id === r.json.booking_id && m.to_email === b.guest.email));
});
test('10 create booking: validation errors return 422 with field names', async () => {
  const r = await post('/api/bookings', body({ guest: { first_name: 'A', last_name: '', email: 'bad', phone_number: '12' } }));
  assert.equal(r.status, 422);
  for (const f of ['first_name', 'last_name', 'email', 'phone_number']) assert.ok(r.json.fields[f], f);
});
test('11 create booking: missing payment token / idempotency key are rejected', async () => {
  const r = await post('/api/bookings', body({ payment_token: 'card-4242', idempotency_key: '' }));
  assert.equal(r.status, 422); assert.ok(r.json.fields.payment); assert.ok(r.json.fields.idempotency_key);
});
test('12 payment declined (card …0002): 402 and the room is released', async () => {
  const d = { check_in_date: iso(60), check_out_date: iso(62) };
  const before = (await get('/api/availability?in=' + d.check_in_date + '&out=' + d.check_out_date)).json.types[0].available;
  const r = await post('/api/bookings', body(Object.assign({ payment_token: 'tok_0002_x' }, d)));
  assert.equal(r.status, 402);
  const after = (await get('/api/availability?in=' + d.check_in_date + '&out=' + d.check_out_date)).json.types[0].available;
  assert.equal(after, before);
});
test('13 payment timeout (card …9995): 202 PENDING and the room stays held', async () => {
  const d = { check_in_date: iso(70), check_out_date: iso(71) };
  const before = (await get('/api/availability?in=' + d.check_in_date + '&out=' + d.check_out_date)).json.types[0].available;
  const r = await post('/api/bookings', body(Object.assign({ payment_token: 'tok_9995_x' }, d)));
  assert.equal(r.status, 202); assert.equal(r.json.status, 'PENDING');
  const after = (await get('/api/availability?in=' + d.check_in_date + '&out=' + d.check_out_date)).json.types[0].available;
  assert.equal(after, before - 1);
});

/* ---- concurrency / idempotency ---- */
test('14 same idempotency key twice: one booking, same id', async () => {
  const b = body({ check_in_date: iso(80), check_out_date: iso(81) });
  const [x, y] = await Promise.all([post('/api/bookings', b), post('/api/bookings', b)]);
  assert.equal(x.json.booking_id, y.json.booking_id);
  const again = await post('/api/bookings', b); assert.equal(again.json.replayed, true);
});
test('15 race: 50 parallel requests for ONE room -> exactly 1 saved', async () => {
  const d = { room_id: 40, room_type_id: undefined, check_in_date: iso(90), check_out_date: iso(92) };
  const res = await Promise.all(Array.from({ length: 50 }, () => post('/api/bookings', body(d))));
  assert.equal(res.filter(r => r.status === 201).length, 1);
  assert.equal(res.filter(r => r.status === 409).length, 49);
});
test('16 back-to-back stays: check-out day = next check-in day is allowed', async () => {
  const room = { room_id: 39, room_type_id: undefined };
  const a = await post('/api/bookings', body(Object.assign({ check_in_date: iso(100), check_out_date: iso(102) }, room)));
  const b = await post('/api/bookings', body(Object.assign({ check_in_date: iso(102), check_out_date: iso(104) }, room)));
  assert.equal(a.status, 201); assert.equal(b.status, 201);
});

/* ---- my bookings / cancel / staff ---- */
test('17 cancel: frees the room, second cancel gives 409, unknown id 404', async () => {
  const r = await post('/api/bookings', body({ room_id: 38, room_type_id: undefined, check_in_date: iso(110), check_out_date: iso(112) }));
  const c1 = await post('/api/bookings/' + r.json.booking_id + '/cancel');
  assert.equal(c1.status, 200); assert.equal(c1.json.status, 'CANCELLED');
  assert.equal((await post('/api/bookings/' + r.json.booking_id + '/cancel')).status, 409);
  assert.equal((await post('/api/bookings/999999/cancel')).status, 404);
  const again = await post('/api/bookings', body({ room_id: 38, room_type_id: undefined, check_in_date: iso(110), check_out_date: iso(112) }));
  assert.equal(again.status, 201);
});
test('18 my bookings: lookup by e-mail is case-insensitive', async () => {
  const b = body({ check_in_date: iso(120), check_out_date: iso(121) });
  await post('/api/bookings', b);
  const r = await get('/api/bookings?email=' + encodeURIComponent(b.guest.email.toUpperCase()));
  assert.equal(r.json.bookings.length, 1);
});
test('19 SQL injection in e-mail is harmless', async () => {
  const r = await get('/api/bookings?email=' + encodeURIComponent("x'; DROP TABLE bookings;--@a.co"));
  assert.ok(r.status === 200 || r.status === 422);
  assert.equal((await get('/api/tables/bookings')).status, 200);
});
test('20 static files: path traversal and hidden files are blocked', async () => {
  for (const u of ['/../backend/hotel.db', '/..%2fbackend%2fserver.js', '/.env']) assert.equal((await get(u)).status, 404, u);
  assert.equal((await get('/index.html')).status, 200);
});

/* ---- extra checks that reveal bugs (they assert the CORRECT behaviour; failing = bug) ---- */
test('BUG-1 body "null" / non-string guest fields must give 4xx, not 500', async () => {
  assert.equal((await post('/api/bookings', null, 'null')).status < 500, true, 'JSON null');
  const r = await post('/api/bookings', body({ guest: { first_name: 12, last_name: 'Nur', email: 'n1@test.kz', phone_number: 7011112233 } }));
  assert.equal(r.status < 500, true, 'numeric guest fields -> ' + r.status);
});
test('BUG-2 malformed URL encoding must give 400/404, not 500', async () => {
  const r = await get('/%E0%A4%A'); assert.ok(r.status < 500, 'status ' + r.status);
});
test('BUG-3 invalid room_type_id must not fall back to "any room type"', async () => {
  const r = await post('/api/bookings', body({ room_type_id: 'abc', check_in_date: iso(130), check_out_date: iso(131) }));
  assert.ok(r.status >= 400 && r.status < 500, 'status ' + r.status + ' ' + (r.json && r.json.room_type));
});
test('BUG-4 idempotent replay must not return a stale CONFIRMED after cancel', async () => {
  const b = body({ check_in_date: iso(140), check_out_date: iso(141) });
  const r = await post('/api/bookings', b);
  await post('/api/bookings/' + r.json.booking_id + '/cancel');
  const replay = await post('/api/bookings', b);
  assert.notEqual(replay.json.status, 'CONFIRMED', 'replay says ' + replay.json.status + ' but booking is CANCELLED');
});
