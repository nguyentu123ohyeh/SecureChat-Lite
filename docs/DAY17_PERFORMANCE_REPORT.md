# Day 17 · Báo cáo hiệu suất

## So sánh cùng điều kiện local

Chrome Windows headless, 1280×800, loopback HTTP/WS, hai tài khoản tổng hợp và SQLite cách ly với 1.200 tin nhắn đã mã hóa. Mỗi chỉ số có 20 lượt đo trên từng bản và các phép đo mở trang có 3 lượt làm nóng. Độ trễ mở chat được đo trong cùng tab từ click đến frame đầu tiên sau khi đoạn tin xuất hiện. Các endpoint API được đo riêng đến khi nhận và giải mã JSON. Công cụ `apps/web/tests/day17-perf.mjs` dùng `scripts/run_day13_e2e.py --benchmark`. Kết quả gốc mở chat bằng bộ đo DOM ở `.verification/day17/perf-dom-before.log` và `perf-dom-after.log`.

| Chỉ số | Day 16 p50 / p95 | Day 17 p50 / p95 | Đơn vị |
| --- | --- | --- | --- |
| Mở hội thoại bằng đồng hồ trong trình duyệt | 88,60 / 113,30 | 105,70 / 125,10 | ms |
| Mở danh sách, tính cả tải trang | 215,91 / 328,04 | 226,32 / 308,91 | ms |
| API danh sách hội thoại | 55,5 / 95,4 | 61,3 / 83,6 | ms |
| API lịch sử 40 tin | 26,2 / 32,1 | 28,4 / 49,1 | ms |
| API tìm kiếm | 28,0 / 55,6 | 37,5 / 56,7 | ms |
| Gửi và nhận qua WS, đo bằng trình điều phối | 131,99 / 147,89 | 127,74 / 143,23 | ms |
| Mở menu tin nhắn | 39,77 / 44,52 | 37,20 / 50,07 | ms |
| Hiện gợi ý mention | 20,80 / 24,61 | 21,24 / 25,17 | ms |
| Khoảng cách frame lớn nhất trong mẫu cuộn | 17,5 / 19,9 | 17,7 / 19,2 | ms |
| Thời gian tác vụ renderer theo CDP lúc mở chat | 68,97 / 76,02 | 78,08 / 92,53 | ms |
| Lượt layout của trình duyệt lúc mở chat | 3 / 3 | 4 / 4 | lượt |
| API trước khi tin cuối xuất hiện | 6 / 6 | 6 / 6 | request |
| JS heap sau gửi và cuộn, chưa buộc GC | 41,9 / 52,0 | 42,7 / 52,2 | MiB |

Day 17 tăng 17,1 ms ở p50 và 11,8 ms ở p95 khi mở chat. Cả hai mốc vẫn dưới 179 ms trong phép đo UI nội bộ local. Bản sửa textarea phải đo chiều cao sau khi React render, phù hợp với việc tăng một lượt layout. Chưa đo tách chi phí từng component. Cache giới hạn tệp giúp khi chuyển hội thoại trong cùng trang. Mỗi lượt benchmark mở chat đều khởi động trang mới.

Lặp lại 20 lượt mỗi bản với bộ đếm commit của React. Day 16 dùng 7/7 commit ở p50/p95 và mở chat 97,0/112,2 ms. Day 17 cũng dùng 7/7 commit và mở chat 97,7/124,4 ms. Bộ đếm ghi commit của React root. Số lần thực thi render của từng component chưa được đo. Log `perf-react-before.log` và `perf-react-after.log`.

Lượt đo trước đó dùng đồng hồ ngoài trình duyệt và polling của Playwright. Kết quả mở chat p50/p95 là 163,95/269,28 ms ở Day 16 và 156,62/283,68 ms ở Day 17. Các giá trị này vẫn lưu tại `perf-5b30bfc-before.log` và `perf-5b30bfc-after.log`. Bộ đo trong trình duyệt giảm độ trễ do lịch lấy mẫu của công cụ.

## Đo sau triển khai qua HTTPS staging

`c889789` đạt **p50 138,8 ms và p95 197,3 ms** qua 20 lượt mở cùng một nhóm tổng hợp, với ba lượt làm nóng. Chrome Windows headless dùng viewport 390×844 và đo tới frame đầu tiên sau khi tin xuất hiện. p50 thấp hơn 179 ms. p95 cao hơn 18,3 ms. Số 179/247 ms lịch sử chỉ gồm hai mẫu đơn với quy trình và dữ liệu khác, vì vậy phép đo này chưa xác định được mức thay đổi p95 trên VPS. Bằng chứng tại `perf-staging-c889789.log`.

Lượt chẩn đoán thêm trên cùng nhóm và viewport ghi p50/p95 mở chat **126,8/184,2 ms**, yêu cầu lịch sử **115,9/171,4 ms** và thời gian từ khi yêu cầu lịch sử hoàn tất đến frame **4,4/7,6 ms**. Yêu cầu lịch sử chiếm phần lớn thời gian trong lần đo này. Chưa tách RTT khỏi thời gian xử lý phía máy chủ. Bằng chứng tại `perf-staging-breakdown-c889789.log`.

## Soak và các số liệu còn thiếu

- Soak dùng 1.200 tin nhắn tổng hợp, hồ sơ nhận mô phỏng điện thoại và hai phiên Chromium. Mỗi chu kỳ đưa hồ sơ nhận offline, gửi lặp cùng khóa idempotency từ hồ sơ gửi, khôi phục mạng, phát `pageshow`, kiểm tra nội dung nhận đúng một lần, một socket còn hoạt động và bản nháp còn nguyên. Đo JavaScript heap sau GC mỗi 5 chu kỳ. Môi trường dev chạy HTTP/WS loopback và dùng thời hạn phiên local. Khóa phiên không hoạt động 20 phút được kiểm thử riêng trong backend theo cấu hình staging.
- **PASS local trên `c889789`**. Lần chạy hoàn thành 30/30 chu kỳ trong 3.600.005 ms. Trong cả 30 chu kỳ, phía nhận chỉ thấy một bản tin, giữ bản nháp và chỉ còn một WebSocket hoạt động sau reconnect. Bảy mẫu heap sau GC từ 3,64 MiB ban đầu đến 5,40 MiB cuối kỳ. Năm mẫu cuối nằm trong khoảng 4,94–5,40 MiB. Bằng chứng tại `.verification/day17/soak-c889789.log`.
- 58 mẫu working set ghi nhận Uvicorn 65,9–129,6 MiB và nhóm tiến trình Chrome 603,8–687,1 MiB. CPU tích lũy tăng lần lượt 14,85 và 41,61 giây giữa mẫu đầu và mẫu cuối. Tổng working set Chrome có thể tính lặp vùng nhớ dùng chung. Bằng chứng tại `soak-resources-c889789.jsonl`.
- Cuộn/tìm kiếm trên thiết bị thật, RTT WSS/TLS VPS, số lần render từng component, tốc độ tải thumbnail và so sánh trước/sau trên mạng tương đương còn thiếu số liệu. `LayoutCount` là số lượt layout trình duyệt.
- SQLite local và hồi quy quyền, dữ liệu mã hóa, tệp cũ được mô tả tại [báo cáo hồi quy](DAY17_REGRESSION_REPORT.md).
