# Phase 5.1 — Kết quả triển khai và nghiệm thu

Ngày 23/12/2026 (UTC+7). [Staging](https://151.246.214.55/) đã chạy frontend **254b7514334a57a774f485613463b6c14a38583c**, backend **6097bf1a9208b2e7e4f698b008279a6c955f67a3**, schema **0015_accounts_and_avatars**. Service worker khớp SHA-256 của bản build. NGINX, HTTPS, WSS, đăng nhập Member và từ chối API Admin đã xác minh từ ứng dụng thật. Count và hash năm nhóm bảng người dùng, hội thoại, thành viên, tin nhắn, attachment giống nhau trước/sau cập nhật frontend. Không triển khai production.

| Mục | Kết quả |
| --- | --- |
| Sự cố hai UAT | **PASS** reset đúng phạm vi, phiên và mật khẩu cũ bị từ chối, xác minh mật khẩu mới, WSS và DPAPI. |
| A017/A040 | **FIXED** và đã lên staging. Full Chrome regression trên artifact release đạt; Chrome, Edge, WebKit legacy đã đạt trong lab với cùng logic frontend. |
| A021/A096/A117/B016/B017/A004 | **PASS** cách ly. Typing hết hạn, reconnect nhận tin bỏ lỡ, @all theo vai trò, hai theme giữ qua reload, URL ẩn danh không mở timeline. |
| Avatar và thiết bị | **PASS** các đường phân quyền backend và hai thiết bị trong lab. Phase 4 đã có profile, quản lý và thu hồi thiết bị, xác minh TOTP/recovery, passcode. Thiết bị thật cần checklist rút gọn. |
| SQLCipher | **PASS** Windows lab và Ubuntu VPS cách ly cho migrate, khóa, restart, backup/restore. **BLOCKED** cắt chuyển DB staging cho tới khi diễn tập đầy đủ credential vận hành và rollback sau ghi mới. |
| E2EE thực tế | **BLOCKED**. Relay OpenMLS có bằng chứng lab. Chưa có luồng chat/tệp E2EE hoàn chỉnh, đồng bộ khóa và recovery; WebKit chưa đạt. |
| Hạ tầng và dependency | **FIXED** core limit backend/backup, 12 cảnh báo pip đã hết sau nâng 25.1.1 lên 26.3. **FAIL** Pillow 13.0.0 còn advisory, PyPI chưa có bản vá 13.1.0; đường bị ảnh hưởng không được gọi trong mã xử lý ảnh đã rà. |
| Thiết bị thật và reboot | **NOT TESTED** iPhone/Android trong Phase 5.1; chưa reboot VPS. |

### Rollback đã chuẩn bị

Script kích hoạt frontend đã giữ artifact 5694f35 tại thư mục dự phòng cùng release. Dùng release helper với mode rollback, ứng viên 254b751 và baseline 5694f35, qua SSH có host key ghim. Helper xác minh hai revision rồi đổi nguyên tử document root; frontend cũ giữ sẵn bundle. Sau rollback kiểm release.json, hash service worker, login, WSS và NGINX. Không rollback mật khẩu UAT đã lộ. Drop-in giới hạn core của Phase 5.1 nằm riêng dưới các unit SecureChat. Khi phải quay lại cấu hình unit, gỡ đúng drop-in đó và daemon-reload. Đổi hard limit của tiến trình đang chạy đòi hỏi quyền thích hợp hoặc một lần restart có lịch. Rollback pip bằng wheel đã xác minh chỉ khi thật sự cần và chấp nhận mở lại các cảnh báo cũ.

**GO staging cho frontend và hardening độc lập đã kiểm. NO-GO production và NO-GO phát hành E2EE/SQLCipher staging trong đợt này.**

- [SQLCipher và rollback dữ liệu](security/PHASE51_SQLCIPHER_REPORT.md)
- [OpenMLS, E2EE và WebKit](security/PHASE51_E2EE_REPORT.md)
- [Quản lý khóa](security/PHASE51_KEY_MANAGEMENT.md)
- [Xử lý sự cố UAT](security/PHASE51_UAT_INCIDENT.md)
- [Kháng xâm nhập và dependency](security/PHASE51_INTRUSION_RESISTANCE.md)
- [Checklist UAT](PHASE51_UAT_CHECKLIST.md)
