# Day 20 · Runner và soak 50 người dùng

Ngày 19/12/2026 (UTC+7). Bằng chứng Day 19 giữ riêng. Lượt đủ 120 phút của Day 19 đạt workload và SQLite nhưng phần dừng runner của Python 3.14.5 có 50 lỗi WinError 10054. Log gốc không bị lọc. [Bằng chứng Day 19](evidence/day19/soak-120m-20261218.json)

Runner mới dừng Uvicorn bằng tín hiệu qua tệp trong thư mục chạy cách ly, chờ lifespan và exit code. DB integrity được kiểm sau khi backend thoát. Dùng task group để hủy và chờ các peer trong batch khi một tác vụ hỏng. Cleanup kiểm lỗi ở reader, HTTP client và callback event loop. Tách 50 thiết bị hoạt động khỏi 50 tài khoản chỉ được seed. Keep-alive client 2,5 giây, ngắn hơn mặc định 5 giây của backend.

Đã kiểm SHA-256 gói Python 3.14.11 chính thức trong thư mục riêng. Bytecode của callback Proactor trên bản này có xử lý `ConnectionError` và vẫn đóng socket. [Bản phát hành CPython](https://www.python.org/downloads/release/python-31411/) · [Changelog CPython](https://docs.python.org/3.14/whatsnew/changelog.html)

Đối chứng vẫn gặp timeout đọc lịch sử khi dùng pool cũ. `NullPool` đơn lẻ đạt workload 50, gồm gửi đồng thời qua 10 nhóm, retry cùng ID, 50 lượt đọc lịch sử đồng thời, 3 upload/download kiểm hash và reconnect toàn bộ. Giữ cấu hình journal và timeout SQLite hiện hành, giữ khóa SQL và xác thực lại sau khóa. Chưa có bằng chứng cần WAL hoặc hàng đợi gửi cho mốc 50 với candidate này.

Ba chu kỳ shutdown thực tế trên Windows đã **PASS**, mỗi lượt 50 người dùng, 1.233 tin tính cả 1.200 tin seed, 3 tệp, 0 task client hoặc thread còn lại, 0 lỗi stderr, backend thoát mã 0 và cổng TCP ngừng lắng nghe. Ca lỗi một tác vụ xác minh tác vụ đồng cấp được hủy và chờ trước khi trả lỗi. Đây là regression ngắn. Linux chưa chạy lại Day 20.

## Soak 120 phút của candidate

**PASS** với 7.200,194 giây liên tục, 552 vòng, 5.520 lượt gửi, 22.080 mẫu nhận, 81 tệp kiểm SHA-256 và 27 lần reconnect 50 phiên. SQLite có 6.801 hàng tin và 81 tệp khớp với workload.

Runner xác nhận cả 50 client đã đóng, 0 task và 0 thread tồn đọng, 0 lỗi callback. Uvicorn chạy xong lifespan và thoát mã 0, không còn connection hoặc request task. Đã kiểm cổng loopback đóng sau đó. Stderr của runner và tiến trình lấy mẫu đều trống.

Candidate cố định ở `dbea52b5482caf5f2d41b5eae1672d43b32bd9f5`. SHA-256 archive `548e582cafdca559b795b55f5cf9a046afcecb081c04d9a07c3f293229cd2799`.

| Thao tác | Mẫu | p50 (ms) | p95 (ms) | p99 (ms) |
| --- | ---: | ---: | ---: | ---: |
| Gửi | 5.520 | 415,5 | 1.020,98 | 1.267,56 |
| Nhận realtime | 22.080 | 472,42 | 1.073,99 | 1.329,3 |
| Lịch sử | 1.380 | 201,42 | 330,5 | 417,64 |
| Upload | 81 | 149,31 | 321,84 | 342,39 |
| Download | 81 | 134,9 | 259,6 | 282,81 |
| Reconnect | 27 | 205,8 | 426,59 | 461,81 |

232 mẫu tài nguyên, khoảng hở tối đa 31,68 giây. Working set 130,07–153,74 MiB, mẫu đầu/cuối 135,76/136,24 MiB. CPU tích lũy tăng 1.108,83 giây CPU. TCP established 52–65, gồm HTTP và WebSocket. Kết quả thuộc Windows lab, chưa xác lập năng lực VPS hay độ ổn định của E2EE.

[Bằng chứng 120 phút](evidence/day20/soak-120m-20261219.json). Log gốc và checksum lưu tại `.verification/day20/soak-dbea52b/`.
