#!/usr/bin/env python3
"""Kiểm tra các nguồn số liệu mà index.html dùng: còn chạy, đúng định dạng, đơn vị khớp nhau, dữ liệu còn mới.
Chạy: python3 kiem-tra/kiem_tra_nguon.py [--json ket_qua.json]
Mã thoát 0 = đạt hết, 1 = có lỗi (LOI), cảnh báo (CANH_BAO) không làm thoát lỗi."""
import json, sys, time, urllib.request, datetime as dt

UA = 'Mozilla/5.0 (kiem-tra bang-gia)'
TZ = dt.timezone(dt.timedelta(hours=7))
now = dt.datetime.now(TZ)
res = []

def get(url, timeout=25):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Origin': 'null'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        cors = r.headers.get('Access-Control-Allow-Origin')
        return json.loads(r.read().decode('utf-8')), cors

def ghi(muc, trang_thai, chi_tiet):
    res.append({'muc': muc, 'trang_thai': trang_thai, 'chi_tiet': chi_tiet})

def kiem(muc, fn):
    try:
        fn()
    except Exception as e:
        ghi(muc, 'LOI', f'{type(e).__name__}: {e}')

def phien_mo():
    return now.weekday() < 5 and (9 * 60 <= now.hour * 60 + now.minute <= 15 * 60)

T = int(time.time())
dchart = lambda sym, res_, days: f'https://dchart-api.vndirect.com.vn/dchart/history?resolution={res_}&symbol={sym}&from={T - days * 86400}&to={T + 86400}'
FI = 'https://api-finfo.vndirect.com.vn/v4/'
VPS = 'https://bgapidatafeed.vps.com.vn/'
BN = 'https://data-api.binance.vision'
ctx = {}

def c_dchart():
    for sym in ['VNINDEX', 'VN30', 'HNX', 'HPG']:
        j, cors = get(dchart(sym, 'D', 15))
        assert j.get('s') == 'ok' and all(k in j for k in 'tohlcv'), f'{sym}: thiếu trường t/o/h/l/c/v'
        if cors != '*': ghi('VNDirect dchart CORS', 'LOI', f'{sym}: Access-Control-Allow-Origin={cors!r}, trình duyệt sẽ bị chặn')
        last = dt.datetime.fromtimestamp(j['t'][-1], TZ)
        age = (now.date() - last.date()).days
        if age > 4: ghi(f'VNDirect dchart {sym}', 'CANH_BAO', f'nến ngày mới nhất là {last.date()}, cũ {age} ngày')
        bad = [i for i in range(len(j['t'])) if not (j['l'][i] <= min(j['o'][i], j['c'][i]) and j['h'][i] >= max(j['o'][i], j['c'][i]) and j['c'][i] > 0)]
        if bad: ghi(f'VNDirect dchart {sym}', 'LOI', f'{len(bad)} nến sai quan hệ thấp ≤ mở/đóng ≤ cao')
        ctx['d_' + sym] = j
    ghi('VNDirect dchart (nến ngày)', 'DAT', f"VNINDEX đóng {ctx['d_VNINDEX']['c'][-1]}, HPG {ctx['d_HPG']['c'][-1]} (nghìn đồng)")
    j, _ = get(dchart('HPG', '1', 6))
    assert j.get('s') == 'ok' and len(j['t']) > 100, 'nến 1 phút HPG quá ít'
    ghi('VNDirect dchart (nến phút)', 'DAT', f"{len(j['t'])} nến 1 phút")

def c_search():
    r, _ = get('https://dchart-api.vndirect.com.vn/dchart/search?query=HPG&limit=10')
    assert isinstance(r, list) and any(x.get('symbol') == 'HPG' for x in r), 'không tìm thấy HPG'
    assert all(k in r[0] for k in ('symbol', 'description', 'exchange', 'type')), 'thiếu trường kết quả tìm'
    ghi('VNDirect tìm mã', 'DAT', f'{len(r)} kết quả cho HPG')

def c_finfo():
    j, cors = get(FI + 'stocks?q=type:STOCK,ETF~status:LISTED&fields=code,type,floor,shortName,companyName&size=5000')
    n = len(j['data'])
    if cors != '*': ghi('VNDirect finfo CORS', 'LOI', f'Access-Control-Allow-Origin={cors!r}')
    if n < 1200: ghi('VNDirect danh sách mã', 'LOI', f'chỉ có {n} mã (thường ~1.500)')
    else: ghi('VNDirect danh sách mã', 'DAT', f'{n} mã niêm yết')
    f, _ = get(FI + 'foreigns?q=code:HPG&sort=tradingDate:desc&size=5')
    need = ('tradingDate', 'buyVol', 'sellVol', 'buyVal', 'sellVal', 'netVal', 'currentRoom', 'totalRoom')
    miss = [k for k in need if k not in f['data'][0]]
    if miss: ghi('VNDirect khối ngoại', 'LOI', 'thiếu trường ' + ', '.join(miss))
    else: ghi('VNDirect khối ngoại', 'DAT', f"phiên {f['data'][0]['tradingDate']}, ròng {f['data'][0]['netVal'] / 1e9:.1f} tỷ")
    ctx['fr'] = f['data']
    p, _ = get(FI + 'proprietary_trading?q=code:HPG&sort=date:desc&size=5')
    if not p['data'] or 'netVal' not in p['data'][0] or 'date' not in p['data'][0]: ghi('VNDirect tự doanh', 'LOI', 'thiếu dữ liệu hoặc trường netVal/date')
    else: ghi('VNDirect tự doanh', 'DAT', f"phiên {p['data'][0]['date']}")
    s, _ = get(FI + 'stock_prices?q=code:HPG&sort=date:desc&size=3')
    d0 = s['data'][0]
    for k in ('date', 'nmVolume', 'nmValue', 'ptVolume', 'close'):
        if k not in d0: ghi('VNDirect giá phiên', 'LOI', f'thiếu trường {k}')
    dd = ctx.get('d_HPG')
    if dd:
        last = dt.datetime.fromtimestamp(dd['t'][-1], TZ).date().isoformat()
        if last == d0['date'] and d0['nmVolume']:
            diff = abs(dd['v'][-1] - d0['nmVolume']) / d0['nmVolume']
            ghi('Đối chiếu khối lượng dchart ↔ finfo (HPG)', 'DAT' if diff < .02 else 'CANH_BAO', f'lệch {diff * 100:.2f}% ({dd["v"][-1]:,} vs {d0["nmVolume"]:,})')

CHO_LAY_LAI = 45  # giây chờ trước khi lấy lại hai nguồn khi lệch trong phiên

def doi_chieu_don_vi(muc, cap, ten_a, ten_b):
    """cap(lan) trả (giá trị VPS đã nhân hệ số, giá trị VNDirect). Lần 0 dùng số đã lấy.
    Ngoài phiên: lệch ≥ 5% là LOI. Trong phiên: lệch ≥ 5% thì chờ rồi lấy lại cả hai nguồn;
    vẫn lệch mà tỉ lệ trong 0,7–1,3 là hai nguồn lệch nhịp (CANH_BAO), ngoài khoảng đó là sai đơn vị (LOI)."""
    a, b = cap(0)
    diff = abs(a - b) / max(1, b)
    ct = f'{ten_a} = {a:,.0f}, {ten_b} = {b:,.0f} (lệch {diff * 100:.1f}%)'
    if diff < .05: return ghi(muc, 'DAT', ct)
    if not phien_mo(): return ghi(muc, 'LOI', ct)
    time.sleep(CHO_LAY_LAI)
    a, b = cap(1)
    diff, ti_le = abs(a - b) / max(1, b), a / max(1, b)
    ct += f'; lấy lại sau {CHO_LAY_LAI} giây: {ten_a} = {a:,.0f}, {ten_b} = {b:,.0f} (lệch {diff * 100:.1f}%, tỉ lệ {ti_le:.2f})'
    if diff < .05: ghi(muc, 'DAT', ct)
    elif .7 <= ti_le <= 1.3: ghi(muc, 'CANH_BAO', ct + ' – hai nguồn lệch nhịp cập nhật, không phải sai đơn vị')
    else: ghi(muc, 'LOI', ct + ' – tỉ lệ ngoài 0,7–1,3, nghi sai đơn vị')

def c_vps():
    q, cors = get(VPS + 'getliststockdata/HPG')
    q = q[0]
    if cors != '*': ghi('VPS CORS', 'LOI', f'Access-Control-Allow-Origin={cors!r}')
    need = ('r', 'c', 'f', 'lastPrice', 'lot', 'openPrice', 'highPrice', 'lowPrice', 'avePrice', 'fBVol', 'fSVolume', 'fBValue', 'fSValue', 'fRoom', 'g1', 'g4')
    miss = [k for k in need if k not in q]
    if miss: ghi('VPS bảng giá', 'LOI', 'thiếu trường ' + ', '.join(miss)); return
    ok = float(q['f']) <= float(q['r']) <= float(q['c'])
    ghi('VPS bảng giá', 'DAT' if ok else 'LOI', f"tham chiếu {q['r']}, trần {q['c']}, sàn {q['f']}, khớp {q['lastPrice']}, KL lô {q['lot']}")
    # đơn vị: index.html giả định lot×10 = cổ phiếu, fBValue×1000 = đồng
    dd = ctx.get('d_HPG')
    if dd and float(q['lot']) > 0:
        last = dt.datetime.fromtimestamp(dd['t'][-1], TZ).date()
        if last == now.date() or not phien_mo():
            def cap_lot(lan):
                qq = q if lan == 0 else get(VPS + 'getliststockdata/HPG')[0][0]
                vv = dd['v'][-1] if lan == 0 else get(dchart('HPG', 'D', 15))[0]['v'][-1]
                return float(qq['lot']) * 10, vv
            doi_chieu_don_vi('Đơn vị VPS (lot × 10 = cổ phiếu)', cap_lot, 'lot×10', 'dchart')
    fr = ctx.get('fr')
    if fr and (fr[0]['tradingDate'] == now.date().isoformat() or not phien_mo()) and fr[0]['buyVol']:
        def cap_nn(lan):
            qq = q if lan == 0 else get(VPS + 'getliststockdata/HPG')[0][0]
            ff = fr[0] if lan == 0 else get(FI + 'foreigns?q=code:HPG&sort=tradingDate:desc&size=5')[0]['data'][0]
            return float(qq['fBVol']) * 10, ff['buyVol']
        doi_chieu_don_vi('Đơn vị VPS khối ngoại (fBVol × 10)', cap_nn, 'fBVol×10', 'VNDirect buyVol')
    t, _ = get(VPS + 'getliststocktrade/HPG')
    sides = {x.get('side') for x in t}
    if t and not sides & {'B', 'S'}: ghi('VPS khớp lệnh', 'LOI', f'trường side không còn B/S: {sides}')
    else: ghi('VPS khớp lệnh', 'DAT', f'{len(t)} lệnh, side = {sorted(s for s in sides if s)}')
    if t and float(q['lot']) > 0:
        sv = sum(x['lastVol'] for x in t)
        diff = abs(sv - float(q['lot'])) / float(q['lot'])
        ghi('Đối chiếu tổng khớp ↔ KL phiên (VPS)', 'DAT' if diff < .1 else 'CANH_BAO', f'lệch {diff * 100:.1f}%')

def c_binance():
    k, cors = get(BN + '/api/v3/klines?symbol=BTCUSDT&interval=4h&limit=5')
    if cors != '*': ghi('Binance CORS', 'LOI', f'Access-Control-Allow-Origin={cors!r}')
    assert len(k[-1]) >= 11, 'nến Binance thiếu cột (cần cột 9, 10 cho mua chủ động)'
    age_h = (time.time() * 1000 - k[-1][0]) / 3.6e6
    ghi('Binance nến 4H', 'DAT' if age_h < 8 else 'LOI', f'BTC {float(k[-1][4]):,.2f}, nến mới nhất cách {age_h:.1f} giờ')
    m, _ = get(BN + '/api/v3/ticker/24hr?type=MINI')
    usdt = [x for x in m if x['symbol'].endswith('USDT')]
    ghi('Binance danh sách coin', 'DAT' if len(usdt) > 200 else 'LOI', f'{len(usdt)} cặp USDT')
    d, _ = get(BN + '/api/v3/depth?symbol=BTCUSDT&limit=5')
    ok = d['bids'] and d['asks'] and float(d['bids'][0][0]) < float(d['asks'][0][0])
    ghi('Binance sổ lệnh', 'DAT' if ok else 'LOI', f"mua {d['bids'][0][0]} / bán {d['asks'][0][0]}")

for name, fn in [('VNDirect dchart', c_dchart), ('VNDirect tìm mã', c_search), ('VNDirect finfo', c_finfo), ('VPS', c_vps), ('Binance', c_binance)]:
    kiem(name, fn)

loi = [r for r in res if r['trang_thai'] == 'LOI']
md = [f'### Kiểm tra nguồn số liệu – {now:%d/%m/%Y %H:%M} (giờ VN)', '', '| Mục | Kết quả | Chi tiết |', '| --- | --- | --- |']
md += [f"| {r['muc']} | {'✅ Đạt' if r['trang_thai'] == 'DAT' else '⚠️ Cảnh báo' if r['trang_thai'] == 'CANH_BAO' else '❌ Lỗi'} | {r['chi_tiet']} |" for r in res]
md += ['', f'**Tổng: {sum(r["trang_thai"] == "DAT" for r in res)} đạt, {sum(r["trang_thai"] == "CANH_BAO" for r in res)} cảnh báo, {len(loi)} lỗi.**']
print('\n'.join(md))
if '--json' in sys.argv:
    json.dump({'thoi_gian': now.isoformat(), 'ket_qua': res}, open(sys.argv[sys.argv.index('--json') + 1], 'w'), ensure_ascii=False, indent=1)
sys.exit(1 if loi else 0)
