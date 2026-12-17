#!/usr/bin/env python3
"""Chạy thử index.html trong Chrome không giao diện với số liệu THẬT tải về lúc kiểm tra.
Số liệu VN được tải trước rồi trả cho trang (VNDirect chặn trình duyệt không giao diện; không giả user-agent).
Binance gọi trực tiếp. Chạy: python3 kiem-tra/kiem_tra_trang.py [đường_dẫn_index.html]
Ảnh chụp lưu ở /tmp/kiem-tra-anh/. Mã thoát 1 nếu có lỗi."""
import asyncio, json, os, sys, threading, time, urllib.request, pathlib
from playwright.async_api import async_playwright

HTML = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).parent.parent / 'index.html').resolve()
OUT = pathlib.Path('/tmp/kiem-tra-anh'); OUT.mkdir(exist_ok=True)
CACHE = {}
DA_TRA = set()  # các URL đã trả cho trang (qua route)
_KHOA, _KHOA_CHUNG = {}, threading.Lock()

def fetch(url):
    # Khoá theo URL: yêu cầu thứ hai chờ yêu cầu đầu tải xong rồi lấy đúng bản trong CACHE,
    # không tải bản thứ hai (trong phiên sổ lệnh đổi liên tục → báo lỗi giả – issue #12).
    with _KHOA_CHUNG: k = _KHOA.setdefault(url, threading.Lock())
    with k:
        if url not in CACHE:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (kiem-tra bang-gia)'})
            with urllib.request.urlopen(req, timeout=30) as r: CACHE[url] = r.read()
    return CACHE[url]

loi, ghi = [], []
def ok(cond, ten, chi_tiet=''):
    (ghi if cond else loi).append(f"{'✅' if cond else '❌'} {ten}{': ' + chi_tiet if chi_tiet else ''}")

# ---- Đối chiếu số HIỂN THỊ với số liệu gốc (bắt lỗi đơn vị ×10 / ×1000 trong index.html) ----
VPS = 'https://bgapidatafeed.vps.com.vn/'
BN = 'https://data-api.binance.vision'
DOC_O = """sel => { const o = {}; document.querySelectorAll(sel + ' .kv').forEach(e => o[e.querySelector('span').innerText.trim()] = e.querySelector('b').innerText.trim());
  document.querySelectorAll(sel + ' .cd').forEach(e => o['cd:' + e.querySelector('span').innerText.trim()] = [e.querySelector('b').innerText.trim(), (e.querySelector('small') || {}).innerText || '']); return o }"""

def so(s):
    """Lấy số đầu tiên trong chuỗi hiển thị, bỏ dấu phẩy nghìn."""
    import re
    m = re.search(r'-?[\d,]+(?:\.\d+)?', s or '')
    return float(m.group().replace(',', '')) if m else None

def ty_txt(v):  # cùng quy tắc làm tròn với hàm ty() trong index.html
    return f'{v / 1e12:.2f} nghìn tỷ' if abs(v) >= 1e12 else f'{v / 1e9:.{1 if abs(v) >= 1e10 else 2}f} tỷ'

def bang(ten, hien, mong, sai=0.0):
    good = hien is not None and mong is not None and abs(hien - mong) <= sai
    n = lambda x: f'{x:,.0f}' if float(x).is_integer() else f'{x:,}'
    ok(good, ten, f'trang {n(hien)} / gốc {n(mong)}' if hien is not None and mong is not None else f'trang {hien} / gốc {mong}')

async def cho_tab(pg, t, can=(), cho_toi=15000):
    """Bấm tab rồi CHỜ CÓ ĐIỀU KIỆN tới khi nội dung không còn "Đang tải" và có đủ các chữ trong `can`
    (thay cho chờ cố định 1,5 giây gây báo lỗi giả – issue #6). Trả (đạt, nội dung tab)."""
    await pg.click(f'[data-tab="{t}"]')
    try:
        await pg.wait_for_function("""([sel, can]) => { const e = document.querySelector(sel); if (!e) return false;
            const x = e.innerText.toLowerCase(); return !x.includes('đang tải') && can.every(c => x.includes(c.toLowerCase())) }""",
            arg=[f'#p_{t}', list(can)], timeout=cho_toi)
        dat = True
    except Exception: dat = False
    return dat, await pg.inner_text(f'#p_{t}')

async def doi_chieu_vn(pg, sym):
    dat, txt = await cho_tab(pg, 'ov', ['GIAO DỊCH', 'Giá khớp'])
    if not dat: ok(False, f'{sym}: tab ov chưa có "Giá khớp" (dữ liệu VPS) sau 15 giây', txt[:80].replace('\n', ' · '))
    url = VPS + 'getliststockdata/' + sym
    # Chỉ đối chiếu với ĐÚNG byte trang đã nhận (đọc sau khi tab ov đã có "Giá khớp") – issue #12
    if url not in DA_TRA or url not in CACHE: return ok(False, f'{sym}: trang chưa nhận số liệu VPS để đối chiếu', url)
    try: q = json.loads(CACHE[url])[0]
    except Exception as e: return ok(False, f'{sym}: đọc số liệu VPS để đối chiếu', str(e))
    o = await pg.evaluate(DOC_O, '#p_ov')
    bang(f'{sym} Giá khớp = VPS lastPrice', so(o.get('Giá khớp')), round(float(q['lastPrice']), 2))
    bang(f'{sym} Tham chiếu = VPS r', so(o.get('Tham chiếu')), round(float(q['r']), 2))
    ts = (o.get('Trần / Sàn') or '').split('/')
    bang(f'{sym} Trần = VPS c', so(ts[0]), round(float(q['c']), 2))
    bang(f'{sym} Sàn = VPS f', so(ts[1] if len(ts) > 1 else ''), round(float(q['f']), 2))
    bang(f'{sym} Khối lượng = lot × 10', so(o.get('Khối lượng')), round(float(q['lot']) * 10))
    nb, ns = o.get('cd:NN mua', ['', '']), o.get('cd:NN bán', ['', ''])
    bang(f'{sym} NN mua = fBVol × 10', so(nb[0]), round(float(q['fBVol']) * 10))
    bang(f'{sym} NN bán = fSVolume × 10', so(ns[0]), round(float(q['fSVolume']) * 10))
    for ten, sub, k in [('NN mua', nb[1], 'fBValue'), ('NN bán', ns[1], 'fSValue')]:
        mong = ty_txt(float(q[k]) * 1000)
        ok(sub.strip() == mong, f'{sym} Giá trị {ten} = {k} × 1000', f'trang "{sub.strip()}" / gốc "{mong}"')
    bang(f'{sym} Room NN còn = fRoom × 10', so(o.get('Room NN còn')), round(float(q['fRoom']) * 10))
    dat, txt = await cho_tab(pg, 'ob', ['KHỚP LỆNH'])
    if not dat: ok(False, f'{sym}: tab ob vẫn chưa có dữ liệu VPS sau 15 giây', txt[:80].replace('\n', ' · '))
    rows = await pg.evaluate("() => [...document.querySelectorAll('#p_ob table.ob tr')].slice(0, 1).map(r => [...r.cells].map(c => c.innerText.trim()))")
    r1 = rows[0] if rows else ['', '', '', '']
    for ten, txt, k in [('Dư mua bước 1 = KL g1 × 10', r1[0], 'g1'), ('Dư bán bước 1 = KL g4 × 10', r1[3] if len(r1) > 3 else '', 'g4')]:
        kl = float((str(q.get(k) or '0|0').split('|') + ['0'])[1] or 0) * 10
        bang(f'{sym} {ten}', so(txt) or 0.0, round(kl))

async def doi_chieu_btc(pg):
    await cho_tab(pg, 'ov', ['GIAO DỊCH 24 GIỜ', 'Giá'])
    o = await pg.evaluate(DOC_O, '#p_ov')
    hien = so(o.get('Giá'))
    try:
        with urllib.request.urlopen(BN + '/api/v3/ticker/24hr?symbol=BTCUSDT', timeout=20) as r: goc = float(json.loads(r.read())['lastPrice'])
    except Exception as e: return ok(False, 'BTC: đọc giá Binance để đối chiếu', str(e))
    lech = abs(hien - goc) / goc * 100 if hien else 100
    ok(lech < 0.5, 'BTC Giá lệch < 0,5% so với Binance ticker/24hr', f'trang {hien:,} / Binance {goc:,} (lệch {lech:.3f}%)' if hien else f'trang {o.get("Giá")!r}')

async def main():
    async with async_playwright() as p:
        px = os.environ.get('HTTPS_PROXY') or os.environ.get('https_proxy')
        exe = '/usr/bin/google-chrome' if os.path.exists('/usr/bin/google-chrome') else None
        b = await p.chromium.launch(executable_path=exe, args=['--no-sandbox'], proxy={'server': px} if px else None)
        pg = await b.new_page(viewport={'width': 1440, 'height': 900}, ignore_https_errors=True)
        async def route(r):
            try: body = await asyncio.to_thread(fetch, r.request.url)
            except Exception as e: return await r.fulfill(status=502, body=str(e))
            DA_TRA.add(r.request.url)
            await r.fulfill(status=200, headers={'Access-Control-Allow-Origin': '*', 'Content-Type': 'application/json'}, body=body)
        for pat in ['**/dchart-api.vndirect.com.vn/**', '**/api-finfo.vndirect.com.vn/**', '**/bgapidatafeed.vps.com.vn/**']: await pg.route(pat, route)
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' and 'Failed to load' not in m.text and 'WebSocket' not in m.text and 'ERR_' not in m.text else None)
        await pg.goto(HTML.as_uri()); await pg.evaluate('localStorage.clear()'); await pg.reload(); await pg.wait_for_timeout(5000)
        rows = await pg.locator('#lvn .row').count(); ok(rows >= 5, 'Danh mục cổ phiếu hiện', f'{rows} mã')
        px_txt = await pg.inner_text('#lvn .row .p >> nth=0'); ok(px_txt not in ('–', ''), 'Có giá VN-Index trong danh mục', px_txt)
        cx = await pg.locator('#lcx .row').count(); ok(cx >= 3, 'Danh mục coin hiện', f'{cx} mã')
        lg = await pg.inner_text('#lg'); ok('O ' in lg and 'C ' in lg, 'Chú thích nến có O/H/L/C')
        await pg.screenshot(path=str(OUT / '1-vnindex.png'))
        await pg.click('.row[data-s="HPG"]') if await pg.locator('.row[data-s="HPG"]').count() else None
        await pg.wait_for_timeout(4000)
        # Cổ phiếu: tab ov phải có "Giá khớp" (dữ liệu VPS), không chấp nhận bản dự phòng chỉ có "Điểm hiện tại" – issue #6
        for t, need in [('ov', ['GIAO DỊCH', 'Giá khớp']), ('mf', ['Thanh khoản']), ('ob', ['KHỚP LỆNH']), ('ad', ['Định vị Alden'])]:
            dat, txt = await cho_tab(pg, t, need)
            ok(dat and 'Chưa đủ dữ liệu' not in txt, f'Tab {t} hiển thị', txt[:80].replace('\n', ' · ') + ('' if dat else ' (hết 15 giây chờ)'))
            await pg.screenshot(path=str(OUT / f'2-hpg-{t}.png'))
        await doi_chieu_vn(pg, 'HPG')
        await pg.click('[data-tab="wl"]'); await pg.click('.row[data-s="BTCUSDT"]'); await pg.wait_for_timeout(3000)
        await pg.click('[data-tf="4H"]'); await pg.wait_for_timeout(6000)
        await pg.click('[data-tab="ad"]'); await pg.wait_for_timeout(1500)
        await doi_chieu_btc(pg)
        txt = await pg.inner_text('#p_ad'); ok('Khung 1D' in txt, 'Alden BTC 4H dùng xu hướng 1D', txt[:100].replace('\n', ' · '))
        await pg.screenshot(path=str(OUT / '3-btc-4h-alden.png'))
        # Tìm mã: chờ có điều kiện tới khi có kết quả (tối đa 15 giây) thay chờ cố định 1,5 giây – issue #10
        await pg.click('#qs'); await pg.keyboard.type('hoa phat')
        try:
            await pg.wait_for_function("() => document.querySelectorAll('.sr').length > 0", timeout=15000); het_gio = False
        except Exception: het_gio = True
        first = await pg.locator('.sr b').first.inner_text() if await pg.locator('.sr').count() else ''
        ok(first == 'HPG', 'Tìm "hoa phat" ra HPG đầu tiên', first + (' (hết 15 giây chờ)' if het_gio else '')); await pg.keyboard.press('Escape')
        ctx = await b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, ignore_https_errors=True)
        m = await ctx.new_page()
        for pat in ['**/dchart-api.vndirect.com.vn/**', '**/api-finfo.vndirect.com.vn/**', '**/bgapidatafeed.vps.com.vn/**']: await m.route(pat, route)
        m.on('pageerror', lambda e: errs.append('mobile: ' + str(e)))
        await m.goto(HTML.as_uri()); await m.wait_for_timeout(4000)
        sw = await m.evaluate('[document.documentElement.scrollWidth, innerWidth]'); ok(sw[0] <= sw[1] + 1, 'Điện thoại: không tràn ngang', str(sw))
        await m.screenshot(path=str(OUT / '4-dien-thoai.png'))
        ok(not errs, 'Không có lỗi JavaScript', '; '.join(errs[:5]))
        await b.close()

asyncio.run(main())
print(f'### Chạy thử trang – {time.strftime("%d/%m/%Y %H:%M")}\n')
print('\n'.join(ghi + loi))
print(f'\n**Tổng: {len(ghi)} đạt, {len(loi)} lỗi.** Ảnh chụp: /tmp/kiem-tra-anh/')
sys.exit(1 if loi else 0)
