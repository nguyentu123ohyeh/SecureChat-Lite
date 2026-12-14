# Day 11 · Sửa lỗi tệp và chuẩn bị staging

**N03 / SC-08 đã được xử lý cho vòng đời upload hiện hành.** Tệp được mã hóa trong staging. Chỉ metadata đã commit mới cho phép công bố hoặc đưa tệp vào backup. Startup phục hồi tệp đã commit, cách ly staging không có tham chiếu và chặn recovery offline trong lúc backend đang giữ lease. Kiểm tra mặc định chỉ đọc. Không có lệnh xóa vĩnh viễn. [Vòng đời, retention và lệnh quản trị](ATTACHMENT_RECOVERY.md)

| Phạm vi | Quyết định |
| --- | --- |
| Phát triển cục bộ | **GO** |
| VPS staging dữ liệu giả | **CONDITIONAL GO**, sau khi được cấp quyền, kiểm kê và xác minh hostname, TLS/WSS, keyring, rollback |
| VPS staging dữ liệu thật | **NO-GO** |
| Nhân viên sử dụng | **NO-GO** |

## Bằng chứng

- Tiến trình con dừng giữa lúc mã hóa, trước commit, sau commit và sau liên kết công bố. Trước commit, blob hoặc scratch chỉ nằm staging và được cách ly. Sau commit, blob vẫn có thể đi vào backup có xác thực. Sau restart, bản tải xuống đúng SHA-256. Recovery lặp lại không di chuyển lại dữ liệu.
- Kiểm thử cạnh tranh xác nhận recovery bị từ chối khi upload đang xử lý, kể cả qua tiến trình thứ hai. Reconciliation chỉ đọc trong chế độ mặc định. Chỉ chọn orphan legacy đủ tuổi để cách ly bằng cờ tường minh. Hồi quy DB lỗi, upload bị ngắt, blob thiếu và xóa logic vẫn chạy.
- TypeScript và Vite production build chạy trong workspace. Chrome và Edge nghiệm thu chat, nhóm, quản trị, preview/download, thu hồi phiên, restart, backup/restore, Light/Dark và mobile. Dữ liệu đều là giả.
- **151/151 test backend baseline và 6/6 ca lifecycle**, cùng **14/14 test độc lập** pass. Lượt tải 16 thành viên lưu 32 tin, giao 512 sự kiện, 0 lỗi, HTTP p95 1.413 ms trên máy thử. Backup/restore khớp checksum 7 tệp và thu hồi 18 phiên. Khả năng tải trên VPS tiếp tục chờ.
- 167 kiểm soát gốc sau retest gồm **149 PASS, 0 FAIL, 15 BLOCKED, 3 NOT TESTED**. N03 là mục đổi trạng thái. E2EE vẫn OPEN, ClamAV thật và VPS/TLS thật vẫn BLOCKED. [Retest](SECURITY_RETEST_RESULTS.md) · [Rủi ro](RESIDUAL_RISKS.md)

## Gói triển khai và toàn vẹn dữ liệu

Gói `securechat-lite-day11.zip` và `securechat-lite-day11.zip.sha256` được lưu trong `.verification/day11/release/`. Manifest `SHA256SUMS` trong archive dùng để kiểm từng tệp sau giải nén. Gói gồm source FastAPI, requirements, Alembic, dist React build cùng origin, mẫu env/Nginx/systemd, lệnh khởi tạo staging, backup/restore và reconciliation. Asset Windows, DB, file upload, keyring, `.env`, venv, test logs và `node_modules` bị loại. [Hướng dẫn triển khai](../DAY11_VPS_DEPLOYMENT_PLAN.md)

Đóng gói bằng allowlist và kiểm có cấu trúc archive, SHA-256 từng thành viên, Python syntax và marker secret thông dụng. Template NGINX/systemd cần xác minh trên Linux đích. [Checklist production](PRODUCTION_SECURITY_CHECKLIST.md)

Không đổi schema Day 11. Kiểm tra bản SQLite thử và bản phục hồi bằng Alembic, integrity và foreign keys. Database mặc định giữ SHA-256 `C5397D82D31203D5D57A654C0BF6D3764817A17BAED90ED82B5B9730B7DA5EA4`. Chỉ tạo backup mới cho dữ liệu test, không ghi đè backup hiện có.

## Phê duyệt chờ chủ dự án

Chờ IP, SSH port/user, fingerprint được xác minh, OS và tài nguyên thực, hostname HTTPS và quyền triển khai staging dữ liệu giả. Chủ dự án cần chốt cách xử lý orphan cũ, quota/retention, scanner và yêu cầu E2EE trước khi dùng dữ liệu thật. FastAPI vẫn giải mã bằng khóa server. Sự cố backend hoặc quyền truy cập vào khóa có thể làm lộ dữ liệu. [Kế hoạch VPS](../DAY11_VPS_DEPLOYMENT_PLAN.md) · [Rollback](../ROLLBACK.md)
