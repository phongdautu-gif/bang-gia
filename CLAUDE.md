# Bảng giá trực tiếp – quy trình hai vai

Trang `index.html` là biểu đồ kiểu TradingView cho chứng khoán Việt Nam và tiền số (một file, thư viện lightweight-charts nhúng sẵn).
Người dùng: anh Hải Trần. Trả lời và ghi chép bằng tiếng Việt.

Link chạy thật: https://raw.githack.com/phongdautu-gif/bang-gia/main/index.html
(nếu GitHub Pages đã bật: https://phongdautu-gif.github.io/bang-gia)

## Nguồn số liệu trang đang dùng

| Nguồn | Dùng cho | Quy ước đơn vị |
| --- | --- | --- |
| VNDirect dchart `dchart-api.vndirect.com.vn/dchart/history`, `/search` | Nến cổ phiếu, chỉ số, phái sinh; tìm mã | Giá nghìn đồng, khối lượng cổ phiếu |
| VNDirect finfo `api-finfo.vndirect.com.vn/v4/` (`stocks`, `foreigns`, `proprietary_trading`, `stock_prices`) | Danh sách mã, khối ngoại, tự doanh, giá trị khớp | Giá trị đồng |
| VPS `bgapidatafeed.vps.com.vn/getliststockdata`, `/getliststocktrade` | Bảng giá trong phiên, bước giá, khớp lệnh, mua/bán chủ động | `lot`, `fBVol`, `fSVolume`, `fRoom`, dư mua/bán × 10 = cổ phiếu; `fBValue`, `fSValue` × 1000 = đồng; `side` B/S |
| Binance `data-api.binance.vision` (REST) và `data-stream.binance.vision` (WebSocket) | Coin | Giá USDT; cột 9/10 của nến = mua chủ động |

Mọi nguồn phải trả `Access-Control-Allow-Origin: *`, nếu không trình duyệt sẽ chặn.

## Bộ kiểm tra dùng chung

- `python3 kiem-tra/kiem_tra_nguon.py` – nguồn còn chạy, đúng trường, đúng đơn vị, dữ liệu còn mới. Mã thoát 1 = có LỖI.
- `python3 kiem-tra/kiem_tra_trang.py` – mở `index.html` trong Chrome không giao diện với số liệu thật tải lúc chạy, kiểm các tab, Alden, tìm mã, giao diện điện thoại, lỗi JavaScript. Ảnh ở `/tmp/kiem-tra-anh/`.
- Không giả user-agent trình duyệt để vượt chặn của VNDirect; script đã tải số liệu trước rồi trả cho trang.

## Vai 1 – Người theo dõi & chỉnh lý số liệu

1. Đọc các PR đang mở có nhãn `can-sua`: làm theo yêu cầu của người kiểm tra trước tiên, đẩy bản sửa lên đúng nhánh của PR đó, bình luận đã sửa gì, gỡ nhãn `can-sua`.
2. Chạy `kiem_tra_nguon.py` rồi `kiem_tra_trang.py`.
3. Nếu có LỖI do nguồn đổi định dạng/đơn vị/địa chỉ, hoặc lỗi trong `index.html`: sửa tối thiểu trong `index.html` (và bộ kiểm tra nếu chính nó sai), trên nhánh `theo-doi/YYYYMMDD-HHMM`, chạy lại cả hai bộ kiểm tra cho đến khi đạt, rồi mở PR vào `main` với nhãn `theo-doi`. Mô tả PR ghi: lỗi gì, bằng chứng (số liệu, mã lỗi), đã sửa gì, kết quả kiểm tra sau khi sửa.
4. Không bao giờ đẩy thẳng lên `main`. Không đổi quy tắc của phương pháp Alden, không thêm tính năng mới ngoài phạm vi sửa lỗi số liệu.
5. Nguồn chỉ lỗi tạm thời (mạng, 5xx, hết giờ) → chạy lại một lần; vẫn lỗi thì ghi vào nhật ký, không sửa code.
6. Luôn bình luận kết quả lần chạy vào issue #1 "Nhật ký theo dõi số liệu" (dán bảng kết quả, ngắn gọn).

## Vai 2 – Người kiểm tra

1. Với mỗi PR đang mở có nhãn `theo-doi` và không có nhãn `can-sua`: đọc toàn bộ diff, kiểm tra lập luận và bằng chứng trong mô tả, tự chạy lại cả hai bộ kiểm tra trên nhánh PR, so số liệu hiển thị với nguồn gốc (ít nhất 2 mã cổ phiếu và BTC).
2. Đạt hết và diff chỉ sửa đúng lỗi đã nêu → gắn nhãn `da-kiem-tra`, bình luận tóm tắt đã kiểm những gì và kết quả. KHÔNG tự gộp vào `main`: anh Hải bấm Merge trên GitHub để đưa lên trang thật.
3. Có vấn đề → bình luận trên PR, liệt kê từng lỗi cụ thể: file, dòng, hiện tượng, cách kiểm lại, kết quả mong đợi; gắn nhãn `can-sua`. Không tự sửa thay người theo dõi.
4. Dù không có PR, vẫn chạy cả hai bộ kiểm tra trên `main` và kiểm tra link chạy thật trả về trang (HTTP 200). Nếu `main` lỗi mà chưa có PR nào xử lý → mở issue mô tả lỗi, gắn nhãn `can-sua`, để người theo dõi sửa ở lần chạy sau.
5. Rà cả bộ kiểm tra: nếu thấy nó bỏ sót trường hợp hoặc kết luận sai, ghi yêu cầu bổ sung (issue nhãn `can-sua`).
6. Luôn bình luận kết quả vào issue #2 "Nhật ký kiểm tra".

## Lệnh GitHub dùng được trong phiên tự động

Chỉ dùng REST theo kho (`gh api repos/phongdautu-gif/bang-gia/...`): `pulls`, `pulls/N/files`, `issues`, `issues/N/comments`, `issues/N/labels`. Không gọi `pulls/N/merge`: chỉ anh Hải gộp vào `main`. Không dùng GraphQL (`gh pr ...`, `gh issue ...` không chạy). Hai vai cùng tài khoản nên không dùng review "Request changes" của GitHub; dùng bình luận + nhãn `can-sua` (cần sửa) hoặc `da-kiem-tra` (đã đạt, chờ anh Hải gộp).

Đẩy nhánh: `git -c push.negotiate=true push -u origin <nhánh>`. Ký commit bằng `-c user.name=phongdautu-gif -c user.email=phongdautu-gif@users.noreply.github.com`.
