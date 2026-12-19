# Day 20 · Runner và soak 50 người dùng

Ngày 19/12/2026 (UTC+7). Bằng chứng Day 19 giữ riêng. Lượt đủ 120 phút của Day 19 đạt workload và SQLite nhưng phần dừng runner của Python 3.14.5 có 50 lỗi WinError 10054. Log gốc không bị lọc. [Bằng chứng Day 19](evidence/day19/soak-120m-20261218.json)

Runner mới dừng Uvicorn bằng tín hiệu qua tệp trong thư mục chạy cách ly, chờ lifespan và exit code. DB integrity được kiểm sau khi backend thoát. Dùng task group để hủy và chờ các peer trong batch khi một tác vụ hỏng. Cleanup kiểm lỗi ở reader, HTTP client và callback event loop. Tách 50 thiết bị hoạt động khỏi 50 tài khoản chỉ được seed. Keep-alive client 2,5 giây, ngắn hơn mặc định 5 giây của backend.

Đã kiểm SHA-256 gói Python 3.14.11 chính thức trong thư mục riêng. Bytecode của callback Proactor trên bản này có xử lý `ConnectionError` và vẫn đóng socket. [Bản phát hành CPython](https://www.python.org/downloads/release/python-31411/) · [Changelog CPython](https://docs.python.org/3.14/whatsnew/changelog.html)

Đối chứng vẫn gặp timeout đọc lịch sử khi dùng pool cũ. `NullPool` đơn lẻ đạt workload 50, gồm gửi đồng thời qua 10 nhóm, retry cùng ID, 50 lượt đọc lịch sử đồng thời, 3 upload/download kiểm hash và reconnect toàn bộ. Giữ cấu hình journal và timeout SQLite hiện hành, giữ khóa SQL và xác thực lại sau khóa. Chưa có bằng chứng cần WAL hoặc hàng đợi gửi cho mốc 50 với candidate này.

Ba chu kỳ shutdown thực tế trên Windows đã **PASS**, mỗi lượt 50 người dùng, 1.233 tin tính cả 1.200 tin seed, 3 tệp, 0 task client hoặc thread còn lại, 0 lỗi stderr, backend thoát mã 0 và cổng TCP ngừng lắng nghe. Ca lỗi một tác vụ xác minh tác vụ đồng cấp được hủy và chờ trước khi trả lỗi. Đây là regression ngắn. Linux chưa chạy lại Day 20.

## Soak 120 phút của candidate

**RUNNING** trong lab Windows. Runner PID 9444 bắt đầu ngày 19/12 lúc 09:22 (UTC+7) từ archive cố định của commit `dbea52b5482caf5f2d41b5eae1672d43b32bd9f5`, SHA-256 `548e582cafdca559b795b55f5cf9a046afcecb081c04d9a07c3f293229cd2799`. Log và mẫu tài nguyên nằm tại `.verification/day20/soak-dbea52b/`. Chỉ nghiệm thu sau khi đối chiếu SQLite, lượng tin, reconnect, SHA-256, stdout/stderr và shutdown. Phạm vi lượt này là candidate legacy đã qua hồi quy.
