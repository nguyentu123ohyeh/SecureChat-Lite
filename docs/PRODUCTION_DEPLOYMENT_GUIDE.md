# Hướng dẫn triển khai production · SecureChat Lite

## Điều kiện mở triển khai

Trạng thái hiện tại **NO-GO**. Chỉ thực hiện khi chủ dữ liệu phê duyệt mô hình mã hóa, audit đóng các điểm chặn, thử tải và độ trễ đạt target nhân sự, recovery/escrow và cảnh báo được diễn tập, đồng thời có change ticket và cửa sổ bảo trì. Quy trình này dành cho một môi trường production tách riêng từ staging.

## Chuẩn bị release và máy đích

1. Ghi commit nguồn và SHA-256 ứng dụng. Tải gói candidate qua kênh nội bộ, so SHA-256 gói và từng entry theo `SHA256SUMS`, đối chiếu `RELEASE.json` và `apps/web/dist/release.json`. Wheelhouse, Python và công cụ pip phải dùng lock/hashes đã phê duyệt và đã kiểm advisory. Ghi lại SBOM runtime.
2. Dùng service account riêng không có quyền đăng nhập từ xa. Cấp thư mục release chỉ đọc cho tài khoản dịch vụ. Đặt SQLite, kho uploads và backup dưới /var/lib riêng. Config quyền chặt, bí mật do hệ thống quản lý khóa cấp. Khởi tạo DB trống bằng Alembic, đối chiếu schema, và xác minh quyền tối thiểu trước khi bật proxy.
3. Tạo khóa dữ liệu và backup riêng qua CLI keyring. Escrow khóa backup tách quyền, ngoài máy chủ. Khi dùng Push, cấp VAPID P-256 riêng. Tách dữ liệu, thông tin đăng nhập kiểm thử, certificate và Push subscription staging khỏi production.
4. NGINX có certificate hợp lệ cho miền được duyệt, HTTP chuyển HTTPS theo thiết kế ACME. Firewall chỉ mở SSH theo chính sách quản trị, 80 nếu dùng ACME và 443 HTTPS. Backend nghe `127.0.0.1:18080`. Proxy WSS phải chuyển đúng Upgrade và Origin. Tin header forwarding chỉ từ proxy loopback tin cậy.
5. Cấu hình ClamAV Unix socket, group bổ sung đúng cho unit và chế độ quét required. Xác minh chữ ký, logrotate, journal retention, backup timer và certificate renewal. Đăng ký cảnh báo health, lỗi ứng dụng, timer, certificate, ổ đĩa và RAM. Gửi thử tới người trực vận hành.

## Cấu hình mẫu yêu cầu thay miền và đường dẫn đã duyệt

    SECURECHAT_ENVIRONMENT=production
    SECURECHAT_SQLITE_PATH=/var/lib/securechat-lite/securechat.sqlite3
    SECURECHAT_UPLOADS_PATH=/var/lib/securechat-lite/uploads
    SECURECHAT_DATA_KEY_FILE=/etc/securechat-lite/keys/data.json
    SECURECHAT_WEB_ORIGINS='["https://chat.example.invalid"]'
    SECURECHAT_ATTACHMENT_SCANNING=required
    SECURECHAT_CLAMAV_SOCKET=/run/clamav/clamd.ctl

Gắn khóa backup qua systemd credential riêng cho unit backup/restore. Cấp `SECURECHAT_PUSH_KEY_FILE` chỉ nếu Push được phê duyệt. CSP và exact CORS origin phải khớp miền thật. Chế độ production khóa API docs. Frontend dùng bản build production. Mẫu staging cũ có chế độ quét thử khác.

## Tạo tài khoản và mở lưu lượng

1. Khởi tạo một Admin bằng `python -m app.cli` trong phiên tương tác, theo tham số `--help` của release. Chỉ người được duyệt làm quản trị. Không mở tự đăng ký.
2. Cấu hình NGINX, unit và timer theo mẫu đã review cho miền đích. Kiểm tra `nginx -t`, `alembic check`, schema, health, TLS, WSS và ACL. Chỉ dùng dữ liệu tổng hợp trước GO. Restore cách ly một backup thật của môi trường đích để kiểm chứng cấu hình khóa.
3. Khi đủ cổng nghiệm thu, cấp tài khoản nhân viên theo danh sách duyệt, mặc định Member. Gửi mật khẩu khởi tạo qua kênh nội bộ bảo mật, yêu cầu đổi mật khẩu sau đăng nhập và hướng dẫn cài PWA. Ghi audit việc tạo tài khoản, không ghi mật khẩu.
4. Cutover có backup ngay trước, dừng ghi theo khung đã duyệt, lưu bản config/symlink hiện hành, chuyển nguyên tử và tiến hành smoke. Đặt người trực và thời hạn quan sát. Với lỗi health, schema, ACL, mất dữ liệu hoặc vượt ngưỡng chất lượng, thực hiện [quy trình rollback](DISASTER_RECOVERY_GUIDE.md).

[Đánh giá readiness](PRODUCTION_READINESS_REPORT.md) · [Quản trị](ADMIN_GUIDE.docx) · [Hướng dẫn người dùng](USER_GUIDE.docx).
## Trạng thái tại Day 19 · 18/12/2026

Quyết định hiện tại **NO-GO production**. Chờ chốt chính sách E2EE, ngưỡng tải và đo p95, công cụ cài đặt đã vá ở môi trường đích, cảnh báo đến người trực và diễn tập phục hồi trên máy thay thế. Các patch lab SQLite/lịch sử chỉ để tái lập thí nghiệm. Dùng cẩm nang phục hồi và checklist bàn giao cho các ca cần người xác minh.
