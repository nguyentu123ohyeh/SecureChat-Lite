# Rollback SecureChat Lite

Ghi rõ release, revision Alembic, origin, proxy, cây DB/uploads, bộ khóa và thời điểm snapshot trong biên bản thay đổi. Kiểm tra bundle và diễn tập restore trước cửa sổ bảo trì. Bản mặc định trong workspace chưa chuyển sang Day 9 hoặc Day 10.

## Day 12 · Lần triển khai staging đầu tiên

Ghi quy tắc firewall VPS và nhà cung cấp, listener, unit, vhost và đường dẫn đã có trước khi thay đổi. Giữ phiên SSH ban đầu và xác minh phiên thứ hai sau mọi thay đổi firewall. Nếu staging mới lỗi, ngừng tuyến riêng SecureChat và dừng unit app/timer đã cài. Hoàn nguyên các thay đổi SecureChat theo bản ghi, chạy `nginx -t` trước khi reload và kiểm lại SSH cùng các vhost đang phục vụ. Lưu ZIP, keyring, database, uploads, bundle và log cần thiết theo quyền hạn hiện hành. Giữ nguyên bản sao nguồn khi thử restore. [Triển khai](DEPLOYMENT.md) · [Khôi phục cách ly](OPERATIONS.md#backup-và-restore-sqlite)

Day 12 đã lưu ruleset ban đầu trong `/root/securechat-day12/` và giữ link vhost NGINX mặc định trong cùng thư mục. Khi cần dừng staging, ngừng riêng hai vhost `securechat-lite-http`, `securechat-lite-https` và các unit SecureChat. Duy trì quy tắc SSH trong UFW. Snapshot và restore thử nằm dưới `/var/lib/securechat-lite/` với quyền thư mục `0700`.

## Khi triển khai hoặc nâng cấp thất bại

1. Ngừng nhận lưu lượng người dùng ở tuyến SecureChat và dừng riêng `securechat-lite.service`. Giữ nguyên vhost và dịch vụ khác. Lưu log tối thiểu và sao chụp có bảo vệ dữ liệu hiện tại để đối soát.
2. Kiểm revision và khả năng đọc format ciphertext. `0007_attachment_scans` có chốt schema ở production và không có Alembic downgrade tại chỗ. Day 9 không áp dụng hàng rào scanner của Day 10. Kế hoạch quay lui về Day 9 phải giữ đường tệp đóng nếu chính sách yêu cầu quét, cho tới khi chủ dự án phê duyệt biện pháp tương đương.
3. Nếu có lỗi schema hoặc đã thay đổi format, restore snapshot tương thích vào một thư mục mới bằng CLI của release đã tạo backup. Chỉ dùng bộ DB và uploads cùng snapshot, cùng các khóa liên quan. Với snapshot trước Day 9, dùng release legacy và cặp dữ liệu cũ theo quy trình kiểm soát. Giữ dữ liệu sau snapshot để đối soát. Không ghi đè snapshot nguồn.
4. Trỏ `current`, DB, uploads, keyring và vhost sang tổ hợp đã xác minh. Chạy `alembic current/check` với release đích, kiểm SQLite integrity/khóa ngoại, kiểm bản tải SHA-256, thử health, log, WSS và phiên cũ bị từ chối khi restore đã thu hồi session. Kiểm tra lại vhost khác trước khi mở lại riêng SecureChat.
5. Ghi khoảng gián đoạn, dữ liệu cần đối soát, phiên bị ảnh hưởng và người chấp thuận mở lại. Trong sự cố khóa, cô lập dữ liệu và quy trình trước khi chọn restore hoặc rotation. Một keyring cũ thiếu khóa đã ghi mới khiến nội dung không giải mã được.

Sau biến cố dừng process lúc upload, chạy `python -m app.storage_audit` khi đã dừng ghi để nhận số liệu orphan/missing. Giữ blob tham chiếu, kể cả tệp gỡ logic, theo retention. Mọi bước cách ly hoặc xóa blob mồ côi cần backup, kiểm lại khóa tham chiếu và phê duyệt chủ dữ liệu. [Vận hành](OPERATIONS.md) · [Quản lý khóa](security/KEY_MANAGEMENT.md)

Trước khi quay từ Day 11 về release cũ, hoàn tất phục hồi staging Day 11 hoặc restore archive đã xác minh vào một thư mục mới. Release cũ chỉ biết blob đã công bố. Giữ nguyên `.quarantine`. Khi mở lại từ restore, giữ cặp database/upload của chính lần restore và kiểm session bị thu hồi. [Vòng đời tệp](security/ATTACHMENT_RECOVERY.md)
