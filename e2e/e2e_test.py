"""End-to-end (E2E) test suite for GrandStay.
A real Chrome browser drives the real website, the real Node server and a real SQLite file.
After every user action we also look INSIDE the database, so each test proves the whole chain:
browser -> HTTP -> server -> database -> back to the browser.

Run from the repo root:   python3 e2e/e2e_test.py
Needs: Python playwright, Node 22.5+, Chrome/Chromium. Uses a temporary database (hotel.db is never touched).
Output: console table, e2e/results.json and screenshots in e2e/shots/.
"""
import os, sys, json, time, sqlite3, tempfile, datetime, subprocess, threading, urllib.request, urllib.error, uuid
from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
HERE = os.path.dirname(os.path.abspath(__file__))
SHOTS = os.path.join(HERE, 'shots'); os.makedirs(SHOTS, exist_ok=True)
PORT = 3871
BASE = f'http://localhost:{PORT}'
DB = os.path.join(tempfile.gettempdir(), 'e2e-test.db')
CHROME = next((p for p in ('/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser') if os.path.exists(p)), None)

def iso(n): return (datetime.date.today() + datetime.timedelta(days=n)).isoformat()

# ---------------------------------------------------------------- server control
SRV = None
def start_server(fresh=False):
    global SRV
    if fresh:
        for s in ('', '-wal', '-shm'):
            try: os.remove(DB + s)
            except OSError: pass
    SRV = subprocess.Popen(['node', os.path.join(ROOT, 'src', 'backend', 'server.js')],
                           env=dict(os.environ, PORT=str(PORT), DB_FILE=DB), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(80):
        try: urllib.request.urlopen(BASE + '/api/health'); return
        except Exception: time.sleep(0.1)
    raise RuntimeError('server did not start')
def stop_server():
    if SRV: SRV.terminate(); SRV.wait()

# ---------------------------------------------------------------- database + api helpers
def q(sql, args=()):
    c = sqlite3.connect(f'file:{DB}?mode=ro', uri=True); c.row_factory = sqlite3.Row
    try: return [dict(r) for r in c.execute(sql, args).fetchall()]
    finally: c.close()
def one(sql, args=()):
    r = q(sql, args); return r[0] if r else None
def api(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method, headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req) as r: return r.status, json.loads(r.read() or b'{}')
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b'{}')
def api_book(email, cin, cout, type_id=1, last4='4242'):
    return api('POST', '/api/bookings', {
        'guest': {'first_name': 'Api', 'last_name': 'Filler', 'email': email, 'phone_number': '+77010000000'},
        'check_in_date': cin, 'check_out_date': cout, 'room_type_id': type_id,
        'payment_token': f'tok_{last4}_{uuid.uuid4().hex[:8]}', 'idempotency_key': str(uuid.uuid4())})

# ---------------------------------------------------------------- UI helpers
def opt_ready(p, v='1'): p.wait_for_selector(f'#room-type option[value="{v}"]', state='attached')
def step1(p, cin, cout, typ='1'):
    p.fill('#check-in', cin); p.fill('#check-out', cout); p.select_option('#room-type', typ)
    p.click('[data-action=next]'); p.wait_for_selector('.step-panel[data-step="2"]:not([hidden])')
def step2(p, first='Aigerim', last='Nurlanova', email='a@test.kz', phone='+7 701 111 2233'):
    p.fill('#first-name', first); p.fill('#last-name', last); p.fill('#email', email); p.fill('#phone', phone)
    p.click('.step-panel[data-step="2"] [data-action=next]'); p.wait_for_selector('.step-panel[data-step="3"]:not([hidden])')
def card(p, number='4242424242424242', exp='12/30', cvc='123'):
    p.fill('#card-name', 'AIGERIM N'); p.fill('#card-number', number); p.fill('#card-exp', exp); p.fill('#card-cvc', cvc)
def book_ui(p, cin, cout, email, typ='1', number='4242424242424242', first='Aigerim'):
    p.goto(BASE + '/booking.html'); opt_ready(p, typ)
    step1(p, cin, cout, typ); step2(p, first=first, email=email); card(p, number); p.click('#pay-btn')
def snap(p, name): p.screenshot(path=os.path.join(SHOTS, name + '.png'), full_page=False)

RESULTS = []   # (id, name, ok, detail, evidence)

def main():
    start_server(fresh=True)
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path=CHROME, headless=True)
        def page(w=1280, h=900):
            ctx = br.new_context(viewport={'width': w, 'height': h}); pg = ctx.new_page(); pg.set_default_timeout(10000)
            pg.on('dialog', lambda d: d.accept()); return pg
        tests = []
        def t(tid, name, w=1280):
            def deco(fn): tests.append((tid, name, fn, w)); return fn
            return deco
        S = {}    # shared state between journeys

        # ============================================================ J1 guest journey
        @t('E2E-01', 'Guest journey: search -> choose room -> details -> pay -> CONFIRMED (and the row is in the database)')
        def _(p, ev):
            cin, cout = iso(20), iso(22)
            p.goto(BASE + '/index.html'); p.wait_for_selector('.room-card')
            p.fill('#check-in', cin); p.fill('#check-out', cout); p.click('#search-form button[type=submit]')
            p.wait_for_function("document.querySelectorAll('.room-card').length===3")
            p.locator('.room-card a.btn').nth(1).click()                              # Deluxe
            p.wait_for_url('**/booking.html*'); opt_ready(p, '2'); p.wait_for_timeout(300)
            assert p.input_value('#room-type') == '2' and p.input_value('#check-in') == cin, 'search choices were not carried to the form'
            p.click('[data-action=next]'); p.wait_for_selector('.step-panel[data-step="2"]:not([hidden])')
            step2(p, email='guest1@e2e.kz'); card(p); snap(p, 'e01_payment'); p.click('#pay-btn')
            p.wait_for_selector('#result:not([hidden])'); txt = p.inner_text('#result'); snap(p, 'e01_confirmed')
            assert 'Booking confirmed' in txt and '$300.00' in txt, txt[:200]
            b = one("SELECT b.*, u.email, r.room_number FROM bookings b JOIN users u USING(user_id) JOIN rooms r USING(room_id) WHERE u.email='guest1@e2e.kz'")
            assert b and b['status'] == 'CONFIRMED' and b['total_price'] == 300 and b['check_in_date'] == cin, b
            mail = one('SELECT * FROM email_outbox WHERE booking_id=?', (b['booking_id'],))
            assert mail and mail['to_email'] == 'guest1@e2e.kz', 'no confirmation e-mail row'
            S['b1'] = b['booking_id']
            ev.append(f"DB bookings #{b['booking_id']}: room {b['room_number']}, {b['check_in_date']} -> {b['check_out_date']}, total {b['total_price']}, status {b['status']}")
            ev.append(f"DB email_outbox: '{mail['subject']}' to {mail['to_email']}")

        @t('E2E-02', 'Card number never reaches the database (whole DB file searched for the card number)')
        def _(p, ev):
            blob = b''
            for s in ('', '-wal'):
                try: blob += open(DB + s, 'rb').read()
                except OSError: pass
            assert b'4242424242424242' not in blob and b'4242 4242 4242 4242' not in blob, 'full card number found in the database file'
            ev.append(f'Searched {len(blob):,} bytes of the database file for 4242424242424242: not found')
            ev.append('Only the one-time token is sent (tok_4242_...); the browser erases the field after paying')

        @t('E2E-03', 'The booking is visible to the guest ("My bookings") and to staff (dashboard)')
        def _(p, ev):
            p.goto(BASE + '/bookings.html'); p.fill('#email', 'GUEST1@e2e.kz'); p.click('#lookup-btn'); p.wait_for_selector('.booking-item')
            assert 'CONFIRMED' in p.inner_text('.booking-item'); snap(p, 'e03_my_bookings')
            p.goto(BASE + '/staff.html'); p.wait_for_selector('#bookings-table tbody tr')
            assert 'guest1@e2e.kz' in p.inner_text('#bookings-table').lower() or 'Aigerim' in p.inner_text('#bookings-table'); snap(p, 'e03_staff')
            ev.append("'My bookings' (e-mail typed in capitals) shows the CONFIRMED booking; staff table lists it too")

        @t('E2E-04', 'Guest cancels online: status CANCELLED in the database and the room is free again')
        def _(p, ev):
            before = api('GET', f'/api/availability?in={iso(20)}&out={iso(22)}')[1]['types'][1]['available']
            p.goto(BASE + '/bookings.html?email=guest1@e2e.kz'); p.wait_for_selector('[data-cancel]'); p.click('[data-cancel]')
            p.wait_for_function("(document.querySelector('.booking-item')||{textContent:''}).textContent.includes('CANCELLED')"); snap(p, 'e04_cancelled')
            assert one('SELECT status FROM bookings WHERE booking_id=?', (S['b1'],))['status'] == 'CANCELLED'
            after = api('GET', f'/api/availability?in={iso(20)}&out={iso(22)}')[1]['types'][1]['available']
            assert after == before + 1, (before, after)
            ev.append(f'DB status of booking #{S["b1"]}: CANCELLED; Deluxe rooms free for those dates {before} -> {after}')

        @t('E2E-05', 'Re-booking the same dates after a cancel works (cancelled booking does not block the room)')
        def _(p, ev):
            book_ui(p, iso(20), iso(22), 'guest1@e2e.kz', typ='2'); p.wait_for_selector('#result:not([hidden])')
            assert 'Booking confirmed' in p.inner_text('#result')
            rows = q("SELECT status FROM bookings WHERE user_id=(SELECT user_id FROM users WHERE email='guest1@e2e.kz') ORDER BY booking_id")
            assert [r['status'] for r in rows] == ['CANCELLED', 'CONFIRMED'], rows
            ev.append('DB for this guest: CANCELLED, CONFIRMED (same guest reused, no duplicate user row)')
            assert one("SELECT COUNT(*) n FROM users WHERE email='guest1@e2e.kz'")['n'] == 1

        # ============================================================ J2 payment failures
        @t('E2E-06', 'Declined card (...0002): guest sees the message, NOTHING is saved, no e-mail, room released')
        def _(p, ev):
            n0 = one('SELECT COUNT(*) n FROM bookings')['n']; m0 = one('SELECT COUNT(*) n FROM email_outbox')['n']
            book_ui(p, iso(30), iso(32), 'declined@e2e.kz', number='4000000000000002'); p.wait_for_selector('.alert--bad'); snap(p, 'e06_declined')
            assert 'declined' in p.inner_text('#form-alert').lower()
            assert one('SELECT COUNT(*) n FROM bookings')['n'] == n0, 'a booking was left behind'
            assert one('SELECT COUNT(*) n FROM email_outbox')['n'] == m0, 'an e-mail was sent for a failed payment'
            ev.append(f'DB bookings before/after: {n0}/{n0}; email_outbox before/after: {m0}/{m0}')
            av = api('GET', f'/api/availability?in={iso(30)}&out={iso(32)}')[1]['types'][0]
            assert av['available'] == av['total_rooms']; ev.append(f"Standard rooms free for those dates: {av['available']} of {av['total_rooms']} (room released)")

        @t('E2E-07', 'Slow payment (...9995): booking stays PENDING, no e-mail; staff "Paid at desk" -> CONFIRMED + e-mail')
        def _(p, ev):
            book_ui(p, iso(40), iso(42), 'pending@e2e.kz', number='4000000000009995'); p.wait_for_selector('#result:not([hidden])')
            txt = p.inner_text('#result'); snap(p, 'e07_pending'); assert 'PENDING' in txt.upper(), txt[:200]
            b = one("SELECT b.* FROM bookings b JOIN users u USING(user_id) WHERE u.email='pending@e2e.kz'")
            assert b['status'] == 'PENDING' and one('SELECT COUNT(*) n FROM email_outbox WHERE booking_id=?', (b['booking_id'],))['n'] == 0
            ev.append(f"DB: booking #{b['booking_id']} PENDING, 0 e-mails (guest told: not charged twice)")
            p.goto(BASE + '/staff.html'); p.wait_for_selector(f'[data-confirm="{b["booking_id"]}"]'); p.click(f'[data-confirm="{b["booking_id"]}"]')
            p.wait_for_function(f"!document.querySelector('[data-confirm=\"{b['booking_id']}\"]')"); snap(p, 'e07_desk_confirmed')
            assert one('SELECT status FROM bookings WHERE booking_id=?', (b['booking_id'],))['status'] == 'CONFIRMED'
            assert one('SELECT COUNT(*) n FROM email_outbox WHERE booking_id=?', (b['booking_id'],))['n'] == 1
            ev.append('After "Paid at desk": DB status CONFIRMED and 1 e-mail row')

        # ============================================================ J3 safety
        @t('E2E-08', 'Sold-out dates: all 14 Standard rooms taken -> the website refuses a 15th guest, database unchanged')
        def _(p, ev):
            cin, cout = iso(50), iso(52)
            for i in range(14):
                st, r = api_book(f'fill{i}@e2e.kz', cin, cout); assert st == 201, (st, r)
            n0 = one("SELECT COUNT(*) n FROM bookings WHERE status<>'CANCELLED' AND check_in_date=?", (cin,))['n']; assert n0 == 14
            p.goto(BASE + '/booking.html'); opt_ready(p, '1')
            p.fill('#check-in', cin); p.fill('#check-out', cout); p.select_option('#room-type', '1'); p.wait_for_timeout(600)
            p.click('[data-action=next]'); p.wait_for_timeout(500)
            if p.locator('.step-panel[data-step="2"]').is_visible():       # the form let us through: the server must refuse
                step2(p, email='late@e2e.kz'); card(p); p.click('#pay-btn'); p.wait_for_selector('.alert--bad')
            snap(p, 'e08_soldout')
            msg = (p.inner_text('#avail-note') + ' ' + p.inner_text('#form-alert')).lower()
            assert any(w in msg for w in ('no room', 'no rooms', 'sold', 'not available', 'sorry', 'fully')), msg
            n1 = one("SELECT COUNT(*) n FROM bookings WHERE status<>'CANCELLED' AND check_in_date=?", (cin,))['n']
            assert n1 == 14, n1
            assert one("SELECT COUNT(*) n FROM users WHERE email='late@e2e.kz'")['n'] == 0, 'a guest row was created for a refused booking'
            ev.append(f"Message on screen: \"{msg.strip()[:90]}\"")
            ev.append(f'DB active bookings for {cin}: {n0} before, {n1} after')

        @t('E2E-09', 'Two browsers pay for the LAST room at the same time: exactly one wins, no double booking')
        def _(p, ev):
            cin, cout = iso(60), iso(62)
            for i in range(13):
                assert api_book(f'last{i}@e2e.kz', cin, cout)[0] == 201
            pa, pb = page(), page()
            for pg, mail in ((pa, 'racer_a@e2e.kz'), (pb, 'racer_b@e2e.kz')):
                pg.goto(BASE + '/booking.html'); opt_ready(pg, '1'); step1(pg, cin, cout); step2(pg, email=mail); card(pg)
            pa.click('#pay-btn'); pb.click('#pay-btn')          # both click within milliseconds
            for pg in (pa, pb):
                pg.wait_for_function("!document.querySelector('#result').hidden || document.querySelector('#form-alert .alert--bad')")
            outcomes = [('ok' if 'Booking confirmed' in pg.inner_text('#result') and not pg.locator('#result').is_hidden() else 'refused') for pg in (pa, pb)]
            snap(pa, 'e09_browser_a'); snap(pb, 'e09_browser_b')
            for pg in (pa, pb): pg.context.close()
            assert sorted(outcomes) == ['ok', 'refused'], outcomes
            rooms = q("SELECT room_id, COUNT(*) n FROM bookings WHERE status<>'CANCELLED' AND check_in_date=? GROUP BY room_id HAVING n>1", (cin,))
            total = one("SELECT COUNT(*) n FROM bookings WHERE status<>'CANCELLED' AND check_in_date=?", (cin,))['n']
            assert not rooms and total == 14, (rooms, total)
            ev.append(f'Browser A: {outcomes[0]}, browser B: {outcomes[1]}')
            ev.append(f'DB: {total} active bookings for 14 rooms, rooms with more than one booking: {len(rooms)}')

        @t('E2E-10', 'Price tampering: a request edited in the browser to say total_price=1 is ignored, server price is saved')
        def _(p, ev):
            seen = {}
            def tamper(route):
                body = json.loads(route.request.post_data); body['total_price'] = 1; body['price_per_night'] = 1; seen['sent'] = body
                route.continue_(post_data=json.dumps(body))
            p.route('**/api/bookings', lambda r: tamper(r) if r.request.method == 'POST' else r.continue_())
            book_ui(p, iso(70), iso(73), 'tamper@e2e.kz', typ='3'); p.wait_for_selector('#result:not([hidden])')
            b = one("SELECT b.total_price FROM bookings b JOIN users u USING(user_id) WHERE u.email='tamper@e2e.kz'")
            assert seen.get('sent', {}).get('total_price') == 1 and b['total_price'] == 780, b
            ev.append('Request changed in flight to total_price = 1')
            ev.append(f"DB total_price saved: {b['total_price']} (3 nights x Suite 260)")

        @t('E2E-11', 'XSS: a script in the guest name is shown as text on every page and stored harmlessly')
        def _(p, ev):
            p.add_init_script('window.__x=0;'); evil = '<img src=x onerror="window.__x=1">'
            book_ui(p, iso(80), iso(82), 'xss@e2e.kz', first=evil + 'Ab'); p.wait_for_selector('#result:not([hidden])')
            assert p.evaluate('window.__x') == 0
            for url, sel in (('/bookings.html?email=xss@e2e.kz', '.booking-item'), ('/staff.html', '#bookings-table tbody tr')):
                p.goto(BASE + url); p.wait_for_selector(sel); assert p.evaluate('window.__x') == 0, url
            snap(p, 'e11_xss_staff')
            ev.append('Script text stored as plain text; it did not run on the result, My bookings or staff pages')

        @t('E2E-12', 'Server restart: all data is still there (it is saved in the database file, not in memory)')
        def _(p, ev):
            n0 = one('SELECT COUNT(*) n FROM bookings')['n']
            stop_server(); start_server()
            p.goto(BASE + '/bookings.html?email=pending@e2e.kz'); p.wait_for_selector('.booking-item'); snap(p, 'e12_after_restart')
            assert 'CONFIRMED' in p.inner_text('.booking-item')
            assert one('SELECT COUNT(*) n FROM bookings')['n'] == n0
            ev.append(f'Server process stopped and started again; {n0} bookings still in the DB; guest still sees the booking')

        # ============================================================ J4 staff tools + integrity
        @t('E2E-13', 'Staff page: the "50 guests, 1 room" button runs against the real server and saves exactly 1 booking')
        def _(p, ev):
            n0 = one('SELECT COUNT(*) n FROM bookings')['n']
            p.goto(BASE + '/staff.html'); p.wait_for_selector('#race-btn'); p.click('#race-btn')
            p.wait_for_selector('.test-box--ok', timeout=60000); txt = p.inner_text('#test-out'); snap(p, 'e13_race')
            assert '1 booking saved' in txt and 'Acceptance criterion passed' in txt, txt[:300]
            n1 = one('SELECT COUNT(*) n FROM bookings')['n']
            assert n1 == n0 + 1, f'real database changed by {n1 - n0}, expected exactly 1'
            last = one('SELECT status FROM bookings ORDER BY booking_id DESC LIMIT 1')
            ev.append('Screen says: "1 booking saved" + "Acceptance criterion passed"')
            ev.append(f"DB bookings {n0} -> {n1} (exactly one row from 50 requests); test booking afterwards: {last['status']}")

        @t('E2E-14', 'Staff page "100 test bookings": the screen says "saved in the database" - are 100 rows really in the database?')
        def _(p, ev):
            n0 = one('SELECT COUNT(*) n FROM bookings')['n']
            p.goto(BASE + '/staff.html'); p.wait_for_selector('#load-btn'); p.click('#load-btn')
            p.wait_for_function("document.querySelector('#test-out .test-box')", timeout=120000)
            p.wait_for_function("!document.querySelector('#load-btn').disabled", timeout=120000); txt = p.inner_text('#test-out'); snap(p, 'e14_load')
            n1 = one('SELECT COUNT(*) n FROM bookings')['n']
            ev.append(f'Screen: "{txt.splitlines()[1] if len(txt.splitlines()) > 1 else txt[:60]}" and "found in the database"')
            ev.append(f'Real database file: {n0} bookings before, {n1} after (difference {n1 - n0})')
            assert '100 saved, 0 lost' in txt, txt[:300]
            assert n1 - n0 == 100, f'screen claims 100 saved in the database, but the real database got {n1 - n0} new rows (the test runs in browser memory)'

        @t('E2E-15', 'Real load: 100 guests book at the same time through the real API: 100 saved in the database, 0 lost')
        def _(p, ev):
            from concurrent.futures import ThreadPoolExecutor
            n0 = one('SELECT COUNT(*) n FROM bookings')['n']; t0 = time.time()
            def job(i):
                cin = iso(120 + (i % 10) * 2); return api_book(f'load{i}@e2e.kz', cin, iso(121 + (i % 10) * 2))[0]
            with ThreadPoolExecutor(50) as ex: codes = list(ex.map(job, range(100)))
            secs = time.time() - t0; n1 = one('SELECT COUNT(*) n FROM bookings')['n']
            ok = sum(c == 201 for c in codes)
            assert ok == 100 and n1 - n0 == 100, (ok, n1 - n0, sorted(set(codes)))
            ev.append(f'100 real HTTP requests sent in parallel (50 at a time): {ok} answered 201 CONFIRMED in {secs:.1f} s')
            ev.append(f'Real database file: {n0} -> {n1} bookings (difference {n1 - n0}), 0 lost')

        @t('E2E-16', 'Database health after everything above: no overlapping bookings, integrity check ok, foreign keys ok')
        def _(p, ev):
            overlap = q("""SELECT a.booking_id x, b.booking_id y FROM bookings a JOIN bookings b
                           ON a.room_id=b.room_id AND a.booking_id<b.booking_id AND a.status<>'CANCELLED' AND b.status<>'CANCELLED'
                           AND a.check_in_date<b.check_out_date AND b.check_in_date<a.check_out_date""")
            assert not overlap, overlap[:3]
            c = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
            ic = c.execute('PRAGMA integrity_check').fetchone()[0]; fk = c.execute('PRAGMA foreign_key_check').fetchall(); c.close()
            assert ic == 'ok' and not fk, (ic, fk)
            n = one('SELECT COUNT(*) n FROM bookings')['n']; u = one('SELECT COUNT(*) n FROM users')['n']
            ev.append(f'{n} bookings and {u} guests checked: 0 overlapping pairs, integrity_check = {ic}, foreign_key_check rows = {len(fk)}')

        @t('E2E-17', 'Phone (375 px wide): full journey works and the page does not scroll sideways', w=375)
        def _(p, ev):
            book_ui(p, iso(90), iso(92), 'phone@e2e.kz'); p.wait_for_selector('#result:not([hidden])'); snap(p, 'e16_phone')
            assert 'Booking confirmed' in p.inner_text('#result')
            assert p.evaluate('document.documentElement.scrollWidth') <= 376, p.evaluate('document.documentElement.scrollWidth')
            assert one("SELECT status FROM bookings b JOIN users u USING(user_id) WHERE u.email='phone@e2e.kz'")['status'] == 'CONFIRMED'
            ev.append('Booked from a 375 px screen; DB row CONFIRMED; no horizontal scroll')

        @t('E2E-18', 'Phone (375 px wide): every page fits the screen without sideways scrolling', w=375)
        def _(p, ev):
            bad = []
            for u in ('/index.html', '/booking.html', '/bookings.html', '/staff.html', '/docs.html', '/connection.html'):
                p.goto(BASE + u); p.wait_for_timeout(600); w = p.evaluate('document.documentElement.scrollWidth')
                ev.append(f'{u}: page width {w}px' + ('  <-- too wide' if w > 376 else ''))
                if w > 376: bad.append(f'{u} is {w}px wide'); snap(p, 'e17_' + u.strip('/').replace('.html', ''))
            assert not bad, '; '.join(bad)

        @t('E2E-19', 'Staff "Reset all data" empties bookings and guests in the database')
        def _(p, ev):
            p.goto(BASE + '/staff.html'); p.wait_for_selector('#reset-btn'); p.click('#reset-btn'); p.wait_for_timeout(1500); snap(p, 'e17_reset')
            n = one('SELECT COUNT(*) n FROM bookings')['n']; u = one('SELECT COUNT(*) n FROM users')['n']
            assert n == 0 and u == 0, (n, u)
            assert one('SELECT COUNT(*) n FROM rooms')['n'] == 40, 'rooms must stay'
            ev.append('DB after reset: bookings 0, guests 0, rooms still 40')

        # ---------------------------------------------------------------- run
        for tid, name, fn, w in tests:
            pg = page(w=w); ev = []; t0 = time.time()
            try:
                fn(pg, ev); RESULTS.append(dict(id=tid, name=name, ok=True, detail='', evidence=ev, secs=round(time.time() - t0, 1)))
            except Exception as e:
                try: snap(pg, 'FAIL_' + tid.replace('-', '_'))
                except Exception: pass
                RESULTS.append(dict(id=tid, name=name, ok=False, detail=str(e).split('\n')[0][:300], evidence=ev, secs=round(time.time() - t0, 1)))
            finally:
                try: pg.context.close()
                except Exception: pass
            r = RESULTS[-1]; print(('PASS ' if r['ok'] else 'FAIL ') + r['id'] + '  ' + r['name'] + (('\n      -> ' + r['detail']) if r['detail'] else ''), flush=True)
        br.close()
    stop_server()
    json.dump(RESULTS, open(os.path.join(HERE, 'results.json'), 'w'), indent=1)
    ok = sum(r['ok'] for r in RESULTS); print(f'\n{ok}/{len(RESULTS)} passed'); return 0 if ok == len(RESULTS) else 1

if __name__ == '__main__':
    sys.exit(main())
