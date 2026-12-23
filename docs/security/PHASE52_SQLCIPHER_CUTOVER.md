# Phase 5.2 — Chuẩn bị chuyển database staging sang SQLCipher

**GO cho diễn tập. NO-GO cho cắt chuyển hiện tại.** Chưa đổi database hoặc bản backend trên VPS.

## Đã kiểm chứng

- Ubuntu VPS chạy unit systemd cách ly, user không đặc quyền, ProtectSystem=strict, PrivateTmp và LimitCORE=0. Khóa được cấp qua LoadCredential. Nguồn khóa được giữ riêng. Đã xác minh không đọc được file nguồn từ user của service.
- Ubuntu hiện trình bày khóa credential root-owned 0440 qua cơ chế ACL trong thư mục 0550 trên mount chỉ đọc. Backend chỉ chấp nhận ngoại lệ này tại đúng CREDENTIALS_DIRECTORY/sqlite-key, với chủ sở hữu, quyền và mount đã kiểm. File khóa cấu hình thủ công vẫn cần quyền riêng tư như trước. SQLCipher tiếp tục từ chối khóa sai, khóa thiếu hoặc database plaintext.
- Unit thử nghiệm ghi dữ liệu tổng hợp rồi khởi động lại có chủ đích, tiếp theo bị dừng đột ngột và tự khởi động theo Restart=on-failure. Đọc được dữ liệu đã ghi qua cả hai lần. Chưa reboot VPS staging.
- Windows chạy 4 ca SQLCipher, Ubuntu chạy 14 ca SQLCipher, mã hóa và tài khoản. Ca mới gửi tin và tệp sau cutover, tạo archive format 2, restore sang thư mục khác rồi xác minh đọc được cả dữ liệu trước/sau chuyển đổi. Schema, đối chiếu từng dòng, integrity khóa ngoại và HMAC trang tiếp tục dùng kiểm soát Phase 5.1. DB/WAL/SHM/journal được so marker. SQLCipher cấu hình SQLite temp store nằm trong bộ nhớ.

## Trước khi cắt chuyển

1. Dùng cửa sổ bảo trì đã được duyệt. Xác minh quyền SSH và đường vào phục hồi, dung lượng và khả năng dừng ghi riêng SecureChat. Lưu một backup có xác minh restore và kiểm khớp dữ liệu trước khi chọn file đích.
2. Provision driver đã kiểm thử. Tạo khóa nguồn riêng ngoài vùng dữ liệu và webroot, quản lý theo quyền root và lưu escrow có kiểm soát. Bật ví dụ drop-in SQLCipher cho cả backend và backup. Bỏ biến trỏ key file cố định khỏi file môi trường dùng chung nếu cấp bằng LoadCredential. Không chuyển key material qua command line, Git hoặc artifact.
3. Chạy app.migrate_sqlcipher offline với SECURECHAT_SQLITE_ENCRYPTION=sqlcipher, đường DB đích mới và SECURECHAT_SQLITE_KEY_FILE trỏ file khóa riêng trong phiên bảo trì. Dùng đường nguồn SQLite cũ làm đối số. Công cụ so schema/từng dòng trước khi tạo đích. Xác minh lại toàn bộ hash tệp, nhóm, phòng ban, thư mục, vai trò và số tài khoản.
4. Thay cấu hình backend/backup đồng bộ. Xác minh startup thiếu khóa bị từ chối trong bản sao, rồi thử login, tin nhắn, WSS, upload/download, backup format 2 và restore. Reboot staging sau khi được duyệt riêng và kiểm service, backup timer, credential và dữ liệu. Không tự xóa DB, archive hay thư mục restore cũ.

## Rollback

Trước khi mở ghi, có thể quay lại cấu hình và bản SQLite nguồn đã xác minh. Sau khi mở ghi, bản nguồn đã cũ. Dùng bản backend tương thích SQLCipher cùng khóa hoặc phục hồi archive format 2 chứa lần ghi mới nhất sang vùng riêng rồi mới đổi cấu hình. Không dùng bản nguồn để đè dữ liệu mới. Quay lại backend legacy trong trường hợp bắt buộc cần quy trình chuyển bộ dữ liệu mới nhất đã được duyệt và diễn tập. Không làm việc này tự động.

[Systemd credentials](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html) · [SQLCipher API](https://www.zetetic.net/sqlcipher/sqlcipher-api/index.html)
