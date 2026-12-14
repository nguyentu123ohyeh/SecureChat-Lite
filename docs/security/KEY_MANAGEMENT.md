# Quản lý khóa SecureChat Lite

Backend cần `SECURECHAT_DATA_KEY_FILE`. CLI backup/restore cần thêm `SECURECHAT_BACKUP_KEY_FILE` với khóa riêng. Biến môi trường chứa **đường dẫn tuyệt đối**. Keyring JSON có phiên bản, mục đích, ID đang ghi và khóa cũ để đọc. ID là fingerprint rút gọn của khóa ngẫu nhiên 256 bit. Server trả phản hồi lỗi chung nếu bản mã không xác thực. Startup từ chối keyring thiếu, lỗi quyền hoặc thiếu ID đã được lưu trong bảng tin nhắn. Không đặt khóa vào log, source, Git, API, biến Vite hoặc gói backup.

## Cấp mới và luân chuyển

Chỉ cấp keyring đầu tiên cho môi trường mới hoặc cho lần chuyển đổi từ dữ liệu legacy. Trên Windows dùng Python 3.13+ để tạo thư mục khóa private, hoặc cấp ACL private trước khi chạy nếu runtime cũ hơn. CLI kiểm tra ACL hoặc mode thư mục và tệp. Nó tạo tệp mới độc quyền và in trạng thái.

```powershell
# Chạy từ apps/api. Thay đường dẫn mẫu bằng thư mục riêng cho môi trường.
..\..\.venv\Scripts\python.exe -m app.core.keyring data D:\SecureChat-Lite\keys\data.json
..\..\.venv\Scripts\python.exe -m app.core.keyring backup D:\SecureChat-Lite\keys\backup.json
..\..\.venv\Scripts\python.exe -m app.core.keyring data D:\SecureChat-Lite\keys\data-next.json --previous D:\SecureChat-Lite\keys\data.json
```

Đổi cấu hình sang file mới sau khi bảo toàn bản recovery của cả hai thế hệ. Restart dịch vụ để nhận khóa ghi mới. Test đọc lại tin/tệp cũ và ghi tin/tệp mới. Dùng cùng quy trình với `backup` khi luân chuyển khóa snapshot. Luân chuyển đổi khóa cho lần ghi sau, dữ liệu và bản sao cũ tiếp tục cần khóa đã dùng. Chỉ loại khóa sau khi đã tái mã hóa hoặc hết hạn mọi dữ liệu và bản sao dùng khóa đó, có kết quả restore xác minh. Quay lui bằng keyring vẫn chứa **cả khóa cũ và mới** nếu có dữ liệu đã ghi sau luân chuyển.

## VPS và phục hồi khóa

Đặt khóa ứng dụng trong thư mục riêng mode `0700`, tệp `0600` thuộc user dịch vụ, nằm ngoài webroot, SQLite, uploads và release. Dành khóa backup cho danh tính vận hành backup có quyền đọc dữ liệu và khóa data theo nhu cầu. Nếu dùng systemd Credentials, xác minh quyền trên thư mục được tạo cho dịch vụ và truyền đường dẫn qua biến cấu hình, không truyền giá trị khóa.

Lưu bản recovery ngoại tuyến của cả hai keyring ở kho mã hóa do người vận hành được ủy quyền quản lý. Tách quyền truy cập các bản recovery và kho bundle. Ghi lại mục đích, ID, thế hệ, chủ sở hữu và ngày xác minh restore. Khi khôi phục, đưa bản recovery vào thư mục riêng mới, đặt ACL/mode, cấu hình đường dẫn rồi thử restore cách ly. Giữ khóa phục hồi trước khi luân chuyển và diễn tập sai khóa hoặc mất khóa bằng dữ liệu giả.

Mất hết bản sao của một khóa khiến nội dung đã dùng khóa đó không thể phục hồi. Backend bị xâm phạm có thể đọc nội dung mà khóa runtime cho phép. Nếu nghi lộ khóa, cô lập backend, đánh giá dữ liệu ảnh hưởng, cấp thế hệ mới và xử lý bản cũ theo quy trình sự cố. Quyền trên máy đích vẫn cần nghiệm thu riêng. [Migration và rollback](ENCRYPTION_MIGRATION.md)
