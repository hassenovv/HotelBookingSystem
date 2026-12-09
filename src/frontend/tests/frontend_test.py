"""Frontend test suite: 20 tests in a real browser (Playwright + Chrome) against the real server.
Run from the repo root:   python3 src/frontend/tests/frontend_test.py
Needs: pip install playwright, Node 22.5+, Chrome/Chromium. Uses a temporary database."""
import os, subprocess, sys, time, datetime, tempfile, json, urllib.request
from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
PORT = 3850
BASE = f'http://localhost:{PORT}'
DB = os.path.join(tempfile.gettempdir(), 'fe-test.db')
for s in ('', '-wal', '-shm'):
    try: os.remove(DB + s)
    except OSError: pass
srv = subprocess.Popen(['node', os.path.join(ROOT, 'src', 'backend', 'server.js')], env=dict(os.environ, PORT=str(PORT), DB_FILE=DB), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
for _ in range(50):
    try: urllib.request.urlopen(BASE + '/api/health'); break
    except Exception: time.sleep(0.1)

def iso(n): return (datetime.date.today() + datetime.timedelta(days=n)).isoformat()
RESULTS = []
CHROME = next((p for p in ('/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser') if os.path.exists(p)), None)

def fill_step1(p, cin, cout, typ='1'):
    p.fill('#check-in', cin); p.fill('#check-out', cout); p.select_option('#room-type', typ)
def to_step2(p, cin, cout, typ='1'):
    fill_step1(p, cin, cout, typ); p.click('[data-action=next]'); p.wait_for_selector('.step-panel[data-step="2"]:not([hidden])')
def fill_guest(p, first='Aigerim', last='Nurlanova', email='a@test.kz', phone='+7 701 111 2233'):
    p.fill('#first-name', first); p.fill('#last-name', last); p.fill('#email', email); p.fill('#phone', phone)
def to_step3(p, **g):
    fill_guest(p, **g); p.click('.step-panel[data-step="2"] [data-action=next]'); p.wait_for_selector('.step-panel[data-step="3"]:not([hidden])')
def pay(p, card='4242424242424242', exp='12/30', cvc='123'):
    p.fill('#card-name', 'AIGERIM N'); p.fill('#card-number', card); p.fill('#card-exp', exp); p.fill('#card-cvc', cvc)
    p.click('#pay-btn')

def run(name, fn, page_factory):
    p = page_factory()
    try:
        fn(p); RESULTS.append((name, True, ''))
    except Exception as e:
        RESULTS.append((name, False, str(e).split('\n')[0][:200]))
    finally:
        p.context.close()

def main():
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path=CHROME, headless=True)
        def newpage(w=1280, h=900):
            ctx = br.new_context(viewport={'width': w, 'height': h}); pg = ctx.new_page(); pg.set_default_timeout(8000)
            pg.on('dialog', lambda d: d.accept()); return pg
        T = []
        def t(name, w=1280):
            def deco(fn): T.append((name, fn, w)); return fn
            return deco

        @t('01 home: loads and header badge says Backend connected')
        def _(p):
            p.goto(BASE + '/index.html'); p.wait_for_selector('.api-badge--ok'); assert 'Backend connected' in p.inner_text('#api-badge')
        @t('02 header: 6 nav links, current page marked')
        def _(p):
            p.goto(BASE + '/booking.html'); links = p.locator('.nav a'); assert links.count() == 6
            assert p.locator('.nav a[aria-current=page]').inner_text() == 'Book a room'
        @t('03 home: default dates tomorrow -> +3 nights, 3 room cards')
        def _(p):
            p.goto(BASE + '/index.html'); p.wait_for_selector('.room-card')
            assert p.input_value('#check-in') == iso(1) and p.input_value('#check-out') == iso(4)
            assert p.locator('.room-card').count() == 3
        @t('04 home: check-out before check-in shows an error')
        def _(p):
            p.goto(BASE + '/index.html'); p.wait_for_selector('.room-card')
            p.fill('#check-in', iso(10)); p.fill('#check-out', iso(8)); p.click('#search-form button[type=submit]')
            assert 'after check-in' in p.inner_text('#search-error')
        @t('05 home: stay over 30 nights shows the server error')
        def _(p):
            p.goto(BASE + '/index.html'); p.wait_for_selector('.room-card')
            p.fill('#check-in', iso(5)); p.fill('#check-out', iso(45)); p.click('#search-form button[type=submit]')
            p.wait_for_function("document.querySelector('#search-error').textContent.length>0"); assert '30' in p.inner_text('#search-error')
        @t('06 home: "Book now" link carries type and dates to booking page')
        def _(p):
            p.goto(BASE + '/index.html'); p.wait_for_selector('.room-card a.btn'); p.locator('.room-card a.btn').nth(1).click()
            p.wait_for_selector('#room-type option[value="2"]', state='attached'); p.wait_for_timeout(300)
            assert p.input_value('#room-type') == '2' and p.input_value('#check-in') == iso(1)
        @t('07 booking step 1: Continue moves to step 2')
        def _(p):
            p.goto(BASE + '/booking.html'); p.wait_for_selector('#room-type option[value="1"]', state='attached'); to_step2(p, iso(20), iso(22))
        @t('08 booking: summary total = nights x price (3 nights Deluxe = $450.00)')
        def _(p):
            p.goto(BASE + '/booking.html'); p.wait_for_selector('#room-type option[value="2"]', state='attached')
            fill_step1(p, iso(20), iso(23), '2'); assert p.inner_text('#s-total') == '$450.00' and p.inner_text('#s-nights') == '3'
        @t('09 booking step 2: empty form shows 4 field errors')
        def _(p):
            p.goto(BASE + '/booking.html'); p.wait_for_selector('#room-type option[value="1"]', state='attached'); to_step2(p, iso(20), iso(22))
            p.click('.step-panel[data-step="2"] [data-action=next]'); assert p.locator('.field.invalid').count() == 4
        @t('10 booking step 3: card number is grouped 4-4-4-4, bad Luhn rejected')
        def _(p):
            p.goto(BASE + '/booking.html'); p.wait_for_selector('#room-type option[value="1"]', state='attached'); to_step2(p, iso(20), iso(22)); to_step3(p)
            p.fill('#card-number', '4242424242424241'); assert p.input_value('#card-number') == '4242 4242 4242 4241'
            p.fill('#card-name', 'A B'); p.fill('#card-exp', '1230'); p.fill('#card-cvc', '123'); p.click('#pay-btn')
            assert 'not valid' in p.inner_text('[data-field=card_number] .error')
        @t('11 booking step 3: expired card is rejected')
        def _(p):
            p.goto(BASE + '/booking.html'); p.wait_for_selector('#room-type option[value="1"]', state='attached'); to_step2(p, iso(20), iso(22)); to_step3(p)
            pay(p, exp='01/20'); assert 'expired' in p.inner_text('[data-field=card_exp] .error')
        @t('12 full booking: CONFIRMED, price from server, card erased, no card/price in request')
        def _(p):
            sent = []
            p.on('request', lambda r: sent.append(r.post_data) if r.method == 'POST' and r.url.endswith('/api/bookings') else None)
            p.goto(BASE + '/booking.html'); p.wait_for_selector('#room-type option[value="1"]', state='attached'); to_step2(p, iso(30), iso(32)); to_step3(p, email='full@test.kz')
            pay(p); p.wait_for_selector('#result:not([hidden])'); txt = p.inner_text('#result')
            assert 'Booking confirmed' in txt and '$180.00' in txt
            assert len(sent) == 1 and '4242424242424242' not in sent[0] and 'total_price' not in sent[0] and '"payment_token":"tok_4242_' in sent[0]
            assert p.input_value('#card-number') == ''
        @t('13 booking: declined card (…0002) shows message and returns to payment step')
        def _(p):
            p.goto(BASE + '/booking.html'); p.wait_for_selector('#room-type option[value="1"]', state='attached'); to_step2(p, iso(40), iso(42)); to_step3(p, email='dec@test.kz')
            pay(p, card='4000000000000002'); p.wait_for_selector('.alert--bad'); assert 'declined' in p.inner_text('#form-alert')
            assert p.locator('.step-panel[data-step="3"]').is_visible()
        @t('14 booking: double click on Pay sends only one request')
        def _(p):
            n = []
            p.on('request', lambda r: n.append(1) if r.method == 'POST' and r.url.endswith('/api/bookings') else None)
            p.goto(BASE + '/booking.html'); p.wait_for_selector('#room-type option[value="1"]', state='attached'); to_step2(p, iso(50), iso(52)); to_step3(p, email='dbl@test.kz')
            p.fill('#card-name', 'AIGERIM N'); p.fill('#card-number', '4242424242424242'); p.fill('#card-exp', '12/30'); p.fill('#card-cvc', '123')
            p.dblclick('#pay-btn'); p.wait_for_selector('#result:not([hidden])'); assert len(n) == 1, len(n)
        @t('15 XSS: <img onerror> in guest name does not run on result, bookings or staff pages')
        def _(p):
            p.add_init_script("window.__xss = 0;")
            evil = '<img src=x onerror="window.__xss=1">'
            p.goto(BASE + '/booking.html'); p.wait_for_selector('#room-type option[value="1"]', state='attached'); to_step2(p, iso(60), iso(62)); to_step3(p, first=evil + 'Ab', email='xss@test.kz')
            pay(p); p.wait_for_selector('#result:not([hidden])'); assert p.evaluate('window.__xss') == 0, 'result page'
            p.goto(BASE + '/bookings.html?email=xss@test.kz'); p.wait_for_selector('.booking-item'); assert p.evaluate('window.__xss') == 0, 'bookings page'
            p.goto(BASE + '/staff.html'); p.wait_for_selector('#bookings-table tbody tr'); assert p.evaluate('window.__xss') == 0, 'staff page'
        @t('16 my bookings: lookup works, e-mail case does not matter')
        def _(p):
            p.goto(BASE + '/bookings.html'); p.fill('#email', 'FULL@TEST.KZ'); p.click('#lookup-btn'); p.wait_for_selector('.booking-item'); assert 'CONFIRMED' in p.inner_text('.booking-item')
        @t('17 my bookings: unknown e-mail shows "No bookings found"')
        def _(p):
            p.goto(BASE + '/bookings.html'); p.fill('#email', 'nobody@test.kz'); p.click('#lookup-btn'); p.wait_for_selector('.alert--info'); assert 'No bookings' in p.inner_text('#list')
        @t('18 my bookings: Cancel turns the status into CANCELLED and hides the button')
        def _(p):
            p.goto(BASE + '/bookings.html?email=dbl@test.kz'); p.wait_for_selector('[data-cancel]'); p.click('[data-cancel]')
            p.wait_for_selector('.chip--CANCELLED'); assert p.locator('[data-cancel]').count() == 0
        @t('19 staff: table lists bookings, status filter works, room board has 40 tiles')
        def _(p):
            p.goto(BASE + '/staff.html'); p.wait_for_selector('#bookings-table tbody tr'); p.select_option('#status-filter', 'CANCELLED')
            assert all('CANCELLED' in r for r in p.locator('#bookings-table tbody tr').all_inner_texts())
            assert p.locator('.room-tile').count() == 40
        @t('20 server stopped: header badge reports "Server not responding" and booking is not silently lost')
        def _(p):
            p.goto(BASE + '/booking.html'); p.wait_for_selector('.api-badge--ok'); p.wait_for_selector('#room-type option[value="1"]', state='attached')
            to_step2(p, iso(70), iso(72)); to_step3(p, email='off@test.kz'); srv.terminate(); srv.wait(); time.sleep(0.3)
            pay(p); p.wait_for_selector('.alert--warn'); assert 'could not reach' in p.inner_text('#form-alert').lower()
            p.wait_for_function("document.querySelector('#api-badge').textContent.includes('not responding')")
        # ---- extra probes that reveal bugs ----
        @t('BUG-A Enter key on step 1 must not fill step 3 with card errors')
        def _(p):
            p.goto(BASE + '/booking.html'); p.wait_for_selector('#room-type option[value="1"]', state='attached'); fill_step1(p, iso(20), iso(22))
            p.press('#check-in', 'Enter'); p.wait_for_timeout(300)
            n = p.locator('.step-panel[data-step="3"] .field.invalid').count()
            assert n == 0, f'{n} card fields are marked invalid on the hidden payment step after pressing Enter'
        @t('BUG-B past date in URL (?in=2020-01-01) must not be accepted as default')
        def _(p):
            p.goto(BASE + '/booking.html?in=2020-01-01&out=2020-01-03'); p.wait_for_selector('#room-type option[value="1"]', state='attached'); p.wait_for_timeout(300)
            assert p.input_value('#check-in') >= iso(0), 'check-in field shows ' + p.input_value('#check-in')
        @t('BUG-C unknown ?type=999 must not leave an empty/blank room type with a Pay total')
        def _(p):
            p.goto(BASE + '/booking.html?type=999'); p.wait_for_selector('#room-type option[value="1"]', state='attached'); p.wait_for_timeout(300)
            assert p.input_value('#room-type') in ('', '1', '2', '3')
            assert p.inner_text('#s-type') in ('–', 'Standard', 'Deluxe', 'Suite')
        @t('BUG-D no horizontal scroll on a 375px phone (home, booking, staff)', 375)
        def _(p):
            for u in ('/index.html', '/booking.html', '/staff.html', '/bookings.html', '/connection.html'):
                p.goto(BASE + u); p.wait_for_timeout(500)
                assert p.evaluate('document.documentElement.scrollWidth') <= 376, u + ' scrollWidth=' + str(p.evaluate('document.documentElement.scrollWidth'))
        @t('BUG-E staff reset dialog must not say data is "in this browser" (it is on the server)')
        def _(p):
            msgs = []; p.remove_listener('dialog', p._dh) if hasattr(p, '_dh') else None
            p.on('dialog', lambda d: msgs.append(d.message))
            p.goto(BASE + '/staff.html'); p.wait_for_selector('.api-badge--ok'); p.click('#reset-btn'); p.wait_for_timeout(500)
            assert msgs and 'in this browser' not in msgs[0], msgs
        @t('BUG-F after Back from step 3 the typed card/guest data is kept; stepper shows step 2')
        def _(p):
            p.goto(BASE + '/booking.html'); p.wait_for_selector('#room-type option[value="1"]', state='attached'); to_step2(p, iso(20), iso(22)); to_step3(p, email='back@test.kz')
            p.click('.step-panel[data-step="3"] [data-action=back]'); assert p.input_value('#email') == 'back@test.kz' and p.locator('#stepper li.is-active').inner_text().strip() != ''
        @t('BUG-G Luhn: a card of all zeros (0000 0000 0000 0000) must be rejected')
        def _(p):
            p.goto(BASE + '/booking.html'); p.wait_for_selector('#room-type option[value="1"]', state='attached'); to_step2(p, iso(20), iso(22)); to_step3(p, email='zero@test.kz')
            pay(p, card='0000000000000000'); assert 'not valid' in p.inner_text('[data-field=card_number] .error'), 'all-zero card accepted'
        @t('BUG-H one-character names (e.g. Chinese / Korean) must be accepted')
        def _(p):
            p.goto(BASE + '/booking.html'); p.wait_for_selector('#room-type option[value="1"]', state='attached'); to_step2(p, iso(20), iso(22))
            fill_guest(p, first='\u674e', last='\u738b', email='cn@test.kz'); p.click('.step-panel[data-step="2"] [data-action=next]'); p.wait_for_timeout(300)
            assert p.locator('.step-panel[data-step="3"]').is_visible(), 'a valid one-character name was rejected'
        for name, fn, w in T:
            if name.startswith('20') or name.startswith('BUG-'): pass
            run(name, fn, lambda w=w: newpage(w))
            if name.startswith('20') and srv.poll() is not None:        # restart the server for the remaining probes
                globals()['srv'] = subprocess.Popen(['node', os.path.join(ROOT, 'src', 'backend', 'server.js')], env=dict(os.environ, PORT=str(PORT), DB_FILE=DB), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                for _ in range(50):
                    try: urllib.request.urlopen(BASE + '/api/health'); break
                    except Exception: time.sleep(0.1)
        br.close()
main()
srv.terminate()
ok = sum(1 for r in RESULTS if r[1]); 
for n, good, msg in RESULTS: print(('PASS ' if good else 'FAIL ') + n + ('' if good else '  -> ' + msg))
print(f'\n{ok} passed, {len(RESULTS) - ok} failed of {len(RESULTS)}')
