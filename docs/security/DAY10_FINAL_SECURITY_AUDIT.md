# Kiểm toán bảo mật cuối và quyết định trước triển khai

Day 10 kiểm thử SecureChat Lite trên Windows loopback và dữ liệu giả. **167 kiểm soát gốc gồm 148 PASS, 1 FAIL, 15 BLOCKED và 3 NOT TESTED.** So với Day 9, N03 đã được thử và phát hiện một orphan mã hóa. N04–N08 chuyển sang BLOCKED vì phải thực hiện trên VPS. Mười phép tái hiện khai thác gốc vẫn BLOCKED. [Chi tiết và lý do từng mục](RESIDUAL_RISKS.md)

| Phạm vi | Quyết định | Cơ sở |
| --- | --- | --- |
| A. Phát triển cục bộ | **GO** | 138 hồi quy + 13 test Day 10 pass, 14 kiểm soát độc lập pass, E2E và restore pass. N03 được ghi nhận như rủi ro vận hành để xử lý trước dữ liệu thật. |
| B. VPS staging với dữ liệu giả | **CONDITIONAL GO** | Cần quyền/host được duyệt, tài nguyên đủ, SQLite và khóa riêng, reverse proxy HTTPS/WSS, kế hoạch rollback và kết quả kiểm kê. Đây là điều kiện để tiến hành staging, chưa có PASS trên VPS. |
| C. VPS staging với dữ liệu thật | **NO-GO** | Chưa có bằng chứng VPS về TLS/WSS, ACL, recovery, backup định kỳ hoặc scanner đã nghiệm thu. Chưa duyệt cutover/retention và yêu cầu E2EE. |
| D. Nhân viên sử dụng chính thức | **NO-GO** | Chờ nghiệm thu staging thực, giải quyết điều kiện bảo vệ dữ liệu thật, đánh giá tương thích E2EE và quyết định phê duyệt của chủ dự án. |

## Xác minh và thay đổi

- **SC-12.** Trước Day 10, factory có thể mở SQLite chưa tạo schema và health tĩnh vẫn báo `ok`. Production nay yêu cầu tệp SQLite có sẵn, đúng revision `0007_attachment_scans`, bảng và cột quét có thật, keyring hợp lệ và không còn hàng tin nhắn legacy. Ca thiếu tệp, schema cũ, revision đánh dấu nhầm, thiếu khóa, tin nhắn legacy và schema đủ đều kiểm tra bằng TestClient. Health dùng lệnh đọc kết nối.
- **SC-04.** Bổ sung ClamAV Unix socket tùy chọn. Khi cần quét, nội dung ở vùng nhận trong bộ nhớ, chỉ công bố sau clean. Bị từ chối hoặc lỗi scanner không tạo blob/tin, và tệp cũ chưa clean trả `423` khi tải/preview. Mock xác nhận phản hồi và cả đường thay đổi quyền. Daemon thật vẫn chờ.
- **SC-08/N03.** Tiến trình riêng dùng provider để lưu một blob giả, dừng ngay trước bước ghi metadata. Blob mã hóa còn trên đĩa. Lệnh `app.storage_audit` xác định đúng 1 orphan mà không sửa dữ liệu. Chưa có chính sách xóa tự động, nên N03 ghi **FAIL**.
- **Mã hóa và quyền.** Các ca live DB/WAL/SHM, blob, archive, khóa thiếu/sai và rotation, AEAD context, ACL trước giải mã, phiên/role/nhóm và realtime được chạy lại. FastAPI có thể giải mã bằng khóa runtime. Operator có khóa hoặc backend bị xâm phạm có thể đọc nội dung. SQLite live còn metadata và UI có thể giữ dữ liệu đã nhận. E2EE là yêu cầu còn mở, không có khả năng thu hồi dữ liệu đã giao tới thiết bị.

## Bằng chứng nghiệm thu

`backend-final.xml` ghi 151/151 pass và `independent.xml` ghi 14/14 pass. TypeScript và Vite build pass. Chrome/Edge với ba tài khoản giả xác nhận đăng nhập/đăng xuất, quản trị, direct/nhóm, typing/unread, upload/preview/download, revoke, reconnect, restart, mobile mô phỏng và Light/Dark. CLI backup/restore khớp SHA-256 của 7 tệp và thu hồi 18 phiên trên bản thử. Lỗi proxy ngắn trong log thuộc lượt chủ động restart, ngoài cửa sổ đo tải.

**Tải cục bộ.** 16 Member, hai đợt gửi đồng thời, 32 tin lưu, 512 lượt giao WebSocket và 0 lỗi. Hai đợt mất 3,72 giây. HTTP p50 736 ms, p95 1.581 ms, max 1.608 ms. Worker Uvicorn dùng 4,31 giây CPU, tương đương trung bình 115,9% của một lõi với thread nội bộ, và đỉnh working set 107,1 MiB trên 36 mẫu. Các con số áp dụng cho workload này trên máy thử, chưa xác định ngưỡng tải VPS, scan hay upload đồng thời lớn.

Alembic nâng bản sao mặc định `0005` → `0007`. Schema, SQLite `integrity_check` và `foreign_key_check` pass, gồm cả bản restore có dữ liệu. npm và 44 gói Python đã cài ghi nhận 0 advisory tại thời điểm quét. Tồn dư kiểm tra theo mẫu secret là 0. SHA-256 của SQLite mặc định giữ nguyên trước và sau, không chạm dữ liệu thật. Các archive tạo vào thư mục mới. Repo chưa có commit và chưa có file khóa được ghi vào Git.

## Bàn giao và phê duyệt

- Tệp code chính gồm `app/main.py`, `core/config.py`, `api/attachments.py`, `services/attachments.py`, `services/scanner.py`, `models/attachment.py`, `app/storage_audit.py`, migration `0007` và `tests/test_readiness.py`. Frontend dùng bundle với giao diện hiện có.
- Bằng chứng ở `.verification/day10/`, gồm JUnit, log Chrome/Edge, `load.json`, kiểm SQLite, audit dependency và SHA-256. [Kết quả chi tiết](SECURITY_RETEST_RESULTS.md) · [Checklist production](PRODUCTION_SECURITY_CHECKLIST.md)
- Chủ dự án còn phải duyệt VPS/SSH, chứng chỉ, cấu hình firewall/proxy, cutover real data và rollback, ngân sách/scan tệp, retention và tình trạng yêu cầu E2EE. [Kế hoạch Day 11](../DAY11_VPS_DEPLOYMENT_PLAN.md) · [Rollback](../ROLLBACK.md) · [Đánh giá E2EE](E2EE_ASSESSMENT.md)
