# Backup và restore có xác thực

`app.backup create` tạo thư mục mới chứa `backup.scbackup`. SQLite snapshot và các blob mã hóa được đóng gói cùng manifest bên trong tar, rồi mã hóa và xác thực luồng bằng keyring `backup`. Keyring `data` xác minh nội dung đang lưu trước đóng gói. Kho backup không chứa file khóa. CLI hiện dành cho SQLite trên đĩa.

Chạy từ `apps/api` sau khi cài dependency và đặt đường dẫn DB, uploads, khóa data và khóa backup. Hai thư mục đích phải mới và có thư mục cha riêng tư sẵn có.

```powershell
..\..\.venv\Scripts\python.exe -m app.backup create ..\..\data\backups\snapshot-01
..\..\.venv\Scripts\python.exe -m app.backup restore ..\..\data\backups\snapshot-01 ..\..\data\backups\restore-01
```

Restore đọc archive theo luồng trong staging riêng, xác minh dấu kết thúc và thẻ xác thực, tên entry và checksum, SQLite integrity và khóa ngoại, nội dung tin nhắn và SHA-256 tệp sau giải mã. Chỉ công bố kết quả sau xác minh, thu hồi mọi phiên chưa thu hồi trong DB phục hồi và ghi `manifest.json` ở bước cuối. Nếu đích đã có hoặc triển khai trước đó dở dang, dùng tên mới. Không trỏ dịch vụ vào đích thiếu manifest. Snapshot nguồn giữ nguyên và tài khoản phải đăng nhập lại trên bản phục hồi.

Trong diễn tập, đối chiếu schema bằng `alembic check`, đăng nhập, đọc lịch sử và kiểm tra SHA-256 một tệp tải xuống. Giữ bản gốc cùng keyring trong các kho tách quyền. Người nắm khóa backup có thể tạo một archive hợp lệ, vì vậy vẫn cần quản lý quyền ghi và nguồn bản sao. Giữ bản backup plaintext cũ ở nơi được bảo vệ theo chính sách lưu giữ đã duyệt. Định dạng backup cũ phải được xử lý bằng quy trình legacy có kiểm soát. [Quản lý khóa](KEY_MANAGEMENT.md) · [Migration](ENCRYPTION_MIGRATION.md)
