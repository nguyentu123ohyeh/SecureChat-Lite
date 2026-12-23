# Phase 5 — Rà soát phòng thủ

Phạm vi chứng cứ gồm mã, cấu hình hiệu lực đọc qua SSH, kiểm soát quyền với tài khoản tổng hợp và bộ regression đã có. Không có đánh giá xâm nhập thực tế trong đợt này.

| Hạng mục | Trạng thái | Bằng chứng |
| --- | --- | --- |
| Authentication, session, fixation, brute force, enumeration | **PASS** cách ly cho luồng khóa, logout, revoke, rate-limit theo tài khoản và nguồn | `test_auth.py`, `test_security.py`, `test_admin.py`, `test_phase4_accounts.py`. Đánh giá đầy đủ khác biệt phản hồi giữa các trạng thái tài khoản **PARTIAL**. |
| Broken access control/IDOR | **PASS** đối với các đường hiện có trong regression | Tệp, tin nhắn, nhóm, phòng ban và quản trị. Smoke Member xác minh 403 cho API và trang quản trị. Thành viên bị loại không truy cập dữ liệu mới. |
| CSRF và WebSocket origin | **PASS** cách ly | Kiểm origin hợp lệ của browser, xác thực cookie WS, thu hồi phiên cũ và kết nối hết hạn. Staging với chứng chỉ hợp lệ trả handshake 403 cho kết nối ẩn danh. Authenticated WSS staging **NOT TESTED** trong Phase 5. |
| Replay | **PASS** phạm vi kiểm được | Mã xác minh OTP/recovery dùng một lần và retry relay dựa trên ID trong lab. |
| SQL injection | **PARTIAL** rà soát source | ORM bind tham số cho các đường đã kiểm; không có xác nhận độc lập cho mọi truy vấn và đường vận hành. |
| XSS, stored XSS | **PARTIAL** | React render nội dung tin dưới dạng text và CSP staging hạn chế nguồn script. Kiểm đầy đủ các kiểu preview/dialog và WebView chưa thực hiện. |
| SSRF | **PARTIAL** | Rà luồng attachment/preview hiện hành. Chưa xác minh độc lập mọi chỗ backend đọc URL. |
| Path traversal và upload | **PASS** trong các ca file/quyền và xử lý tên đã chạy | Allowlist định dạng, quyền truy cập, dữ liệu lưu bên ngoài webroot và kiểm chứng download byte nguyên vẹn. ClamAV đang active trên VPS. Bộ test upload trong lab có ca mô phỏng scanner. |
| Header và HTTPS | **PASS** kiểm read-only | HTTPS 200 với chứng chỉ được client tin cậy, HSTS, `nosniff`, `no-referrer` và CSP hạn chế nguồn. Health trả OK. |
| UFW, quyền Unix và key file | **PASS** cấu hình đang đọc | UFW active cho 22/80/443. DB không có cổng riêng public. Vùng dữ liệu 0700. Backup key 0600 root. Chưa kiểm mọi ACL/snapshot bên ngoài vùng đang hoạt động. |
| SSH | **PARTIAL** | Host key ghim, root qua socket hiện hành thành công. `PubkeyAuthentication=yes`, `PasswordAuthentication=yes`, `PermitRootLogin=yes`. Cần xác minh đăng nhập độc lập bằng khóa, sudo và đường khôi phục trước khi tắt các quyền hiện tại. |
| Systemd, cập nhật hệ thống | **PARTIAL** | `enabled`, restart khi thất bại, sandbox backend. Core limit hiện FAIL, có thay đổi template nhưng chưa áp dụng. Danh sách gói bảo mật được đối chiếu từ cache APT, không cài cập nhật hoặc restart trong Phase 5. |
| Dependency | **PASS** npm audit 0 cảnh báo. **FAIL** Python audit | 1 advisory Pillow 13.0.0. Đường xử lý ảnh của app giới hạn định dạng và không gọi `ImageMath` theo rà soát source; bản vá 13.1.0 chưa có trên index dùng khi kiểm. [Khuyến cáo upstream](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9) |
| Secrets, Git, archive và Git history | **PARTIAL** | Kiểm diff, vùng file sửa, và tên file nhạy cảm trong refs Git. Kiểm các chữ ký phổ biến của private key, GitHub, AWS và Slack trên các dòng thêm trong lịch sử `apps`, `deploy`, `scripts`, `docs`, 0 trùng mẫu. Các kiểu secret khác, binary, artifact và log vẫn cần kiểm độc lập. |
| Cảnh báo đăng nhập | **PASS** phạm vi ca Phase 4 và regression | `login.notice` trong ứng dụng. Cơ chế giám sát VPS hiện có vẫn đang hoạt động. |

Ưu tiên vận hành tiếp theo là nghiệm thu đường SSH bằng khóa/sudo, kiểm bản restore đang lưu trong vùng dữ liệu, chạy cập nhật trong cửa sổ phù hợp, kiểm cấu hình `systemd-coredump` và xác minh bản Pillow đã vá khi có artifact tin cậy.

## Sự cố trong kiểm thử Phase 5

**FAIL** bảo mật thông tin fixture UAT. Trình đọc JSON của bước smoke staging bị lỗi do BOM và ngoại lệ đã in đầu vào có mật khẩu của hai tài khoản Member tổng hợp trong đầu ra công cụ. Bước này dừng trước khi xác thực. Không đưa giá trị vào tài liệu hoặc Git. Trình đọc fixture trong repo đã được sửa để nhận BOM và dùng thông báo lỗi cố định; ca với marker tổng hợp không hiện lại giá trị đầu vào.
