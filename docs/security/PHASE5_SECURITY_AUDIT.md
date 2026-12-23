# Phase 5 — Kết quả bảo mật

Kết quả tiếp nối, bao gồm xử lý sự cố UAT và bản đã triển khai, có trong [báo cáo Phase 5.1](../PHASE51_REPORT.md).

Ngày 23/12/2026, UTC+7. Baseline xác minh qua HTTPS và SSH đã ghim host key. Staging [SecureChat Lite](https://151.246.214.55/) trả frontend `5694f35`, backend `6097bf1`, schema `0015_accounts_and_avatars`. Git `origin/main` tại thời điểm kiểm tra là `7ce9256`.

**NO-GO triển khai Phase 5 lên staging và production.** Bản sửa chức năng đã qua lab. Hai cổng P0 còn mở là chuyển SQLite sang chế độ mã hóa toàn bộ một cách có thể phục hồi và hoàn thiện đường gửi, nhận, xác minh khóa, tệp trên hội thoại E2EE thật. VPS được kiểm tra chỉ đọc. Không đổi tài khoản, khóa, cấu hình hoặc dữ liệu đang chạy.

**FAIL** một bước smoke staging để lộ mật khẩu của hai tài khoản Member tổng hợp trong đầu ra công cụ trước khi gửi request đăng nhập. Chưa thu hồi phiên hoặc đổi mật khẩu ở thời điểm lập báo cáo. Chi tiết phạm vi và xử lý trình đọc fixture được lưu trong báo cáo phòng thủ.

| Kiểm soát | Trạng thái | Bằng chứng và phạm vi |
| --- | --- | --- |
| Nội dung legacy tại nơi lưu trữ, khóa backup tách riêng | **PASS** lab | Toàn bộ backend 210/210. Ca `test_encryption.py` đối chiếu marker tổng hợp trong DB, WAL/SHM, tệp và archive. Sai khóa hoặc dữ liệu hỏng bị từ chối. Backend đang có khóa cần thiết để đọc nội dung legacy. |
| Metadata SQLite | **FAIL** staging, **PASS** thí nghiệm chuyển đổi | SQLite thường vẫn lưu metadata. SQLCipher đã sao chép schema và dữ liệu tổng hợp, đọc bằng khóa đúng và từ chối khi thiếu hoặc sai khóa. Engine, backup runtime và rollback trên Linux còn **BLOCKED**. |
| Mã hóa volume | **BLOCKED** | Root filesystem hiện thấy là ext4, swap dạng file; chưa có bằng chứng mã hóa ở lớp volume của nhà cung cấp. |
| OpenMLS | **PASS** relay Chrome và Edge trong lab, **BLOCKED** app | Ca relay ba thiết bị, epoch sau khi loại thành viên và khôi phục bản mã đạt. Composer hiện hữu và tệp vẫn legacy. |
| TOTP/recovery, xác minh thiết bị và thu hồi | **PASS** lab | `test_phase4_accounts.py`, `test_security.py` và `test_admin.py`. Chính sách bắt buộc cho Admin **BLOCKED** vì cần enrollment, recovery và quyền truy cập thay thế đã xác minh. |
| Backend chạy quyền hạn chế | **PASS** kiểm tại VPS | User dịch vụ riêng, loopback, `UMask=0077`, `NoNewPrivileges=yes`, `PrivateTmp=yes`, `ProtectSystem=strict`. |
| Tính toàn vẹn VPS | **PASS** kiểm đọc | SQLite `quick_check=ok`, `foreign_key_violations=0`. Frontend/backend trả trang và health qua HTTPS. |
| Giới hạn core dump | **FIXED** trong template, **FAIL** giá trị unit staging | Staging báo `LimitCORE=infinity`. Hai unit trong repo đặt `LimitCORE=0`. Còn phải kiểm cơ chế thu core toàn host và kết quả cấu hình hiệu lực trên bản phát hành. |
| CVE thư viện và cập nhật VPS | **FAIL** kiểm tra phiên bản | `pip-audit` phát hiện Pillow 13.0.0 và VPS đang cài cùng phiên bản. PyPI index chưa cung cấp 13.1.0 tại thời điểm kiểm tra. SecureChat chỉ mở JPEG, PNG và WebP trong các luồng ảnh đã đọc, chưa thấy dùng `ImageMath`. APT cache hiện liệt kê 85 gói có thể cập nhật, gồm 5 dòng security. [Khuyến cáo của Pillow](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9) |
| Đọc trái quyền, thu hồi, thành viên bị loại | **PASS** lab | Các ca quyền theo người dùng, nhóm, tệp và phiên trong backend, cùng ca Member bị từ chối truy cập quản trị trong trình duyệt. |

## Kịch bản nghiệm thu bảo mật

| Kịch bản | Kết quả thực tế |
| --- | --- |
| 1. DB không kèm khóa | **PARTIAL**. Nội dung legacy đã niêm phong. Metadata trên DB legacy đọc được. Bản SQLCipher tổng hợp từ chối đọc schema khi thiếu khóa. |
| 2. WAL/SHM, backup, upload, log | **PASS** marker trên các fixture lưu trữ và relay. **NOT TESTED** toàn bộ log, archive và crash dump staging. |
| 3. Ranh giới truy cập máy chủ | **PARTIAL**. Đối chiếu quyền sở hữu khóa dựa trên mã nguồn, config và ca chức năng Worker. VPS có khả năng giải mã nội dung legacy trong vận hành. Kiến trúc ứng dụng E2EE hoàn chỉnh còn **BLOCKED**. |
| 4–7. Account thường, phiên bị thu hồi, thiết bị mới, thành viên bị loại | **PASS** các ca cách ly. |
| 8. Backup đúng/sai khóa và dữ liệu hỏng | **PASS** lab. Restore ứng dụng legacy giữ hội thoại, kiểm SHA-256 của tệp và yêu cầu xác thực mới. |
| 9. Thiết bị hoặc thành viên đổi trong E2EE | **PASS** Chrome và Edge lab cho ca thu hồi relay và epoch kế tiếp. **BLOCKED** đối với quy trình thực tế trong PWA. |
| 10. Offline, restart và reconnect | **PASS** mô phỏng offline/reconnect trên 3 engine và dừng/khởi động lại backend riêng. **NOT TESTED** chuyển Wi‑Fi/4G/5G hoặc restart staging trong Phase 5. |

- [Bảo vệ database](DATABASE_PROTECTION_REPORT.md)
- [OpenMLS và E2EE](E2EE_IMPLEMENTATION_REPORT.md)
- [Quản lý khóa và tài khoản](KEY_MANAGEMENT_REPORT.md)
- [Rà soát phòng thủ và cấu hình VPS](INTRUSION_RESISTANCE_REPORT.md)
- [Sửa lỗi và kết quả chức năng](../PHASE5_FUNCTIONAL_FIX_REPORT.md)
- [Checklist UAT còn mở](../PHASE5_UAT_CHECKLIST.md)
- [Kiến trúc Desktop](../DESKTOP_SECURITY_ARCHITECTURE.md)
