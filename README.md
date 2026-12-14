# SecureChat Lite

Ứng dụng chat nội bộ với chat cá nhân, chat nhóm realtime, gửi tệp riêng tư và quản trị tài khoản. Quản trị viên đầu tiên được tạo qua CLI.

## Chạy local trên Windows

Dùng PowerShell với Node.js 22.12+ hoặc 24, npm và Python 3.13+ trên Windows để tạo thư mục khóa có ACL private. Day 9 dùng Python 3.14.

Từ thư mục gốc, cài các dependency vào môi trường riêng của dự án.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r apps/api/requirements-dev.txt
npm.cmd --prefix apps/web ci
```

Backend từ Day 9 yêu cầu keyring data. Cấp khóa cho môi trường mới theo [hướng dẫn quản lý khóa](docs/security/KEY_MANAGEMENT.md), rồi khai báo đường dẫn tuyệt đối `SECURECHAT_DATA_KEY_FILE` và `SECURECHAT_BACKUP_KEY_FILE` trong `.env` private. Với dữ liệu đã có, tạo bản thay thế theo [quy trình migration](docs/security/ENCRYPTION_MIGRATION.md) trước khi mở backend mới.

Trong cửa sổ backend, áp dụng migration, tạo Admin và khởi động FastAPI. CLI yêu cầu nhập hai lần mật khẩu do bạn chọn, từ 12 ký tự, và ẩn nội dung nhập.

```powershell
Set-Location apps/api
..\..\.venv\Scripts\python.exe -m alembic upgrade head
..\..\.venv\Scripts\python.exe -m app.cli bootstrap-admin --username admin --display-name "Quản trị viên"
..\..\.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000 --ws websockets-sansio --ws-max-size 4096
```

Trong cửa sổ thứ hai, từ thư mục gốc, chạy frontend.

```powershell
npm.cmd --prefix apps/web run dev
```

Mở [SecureChat Lite](http://127.0.0.1:5173) và đăng nhập bằng tài khoản vừa tạo. Backend cung cấp [kiểm tra trạng thái](http://127.0.0.1:8000/api/health) và [OpenAPI UI ở chế độ development](http://127.0.0.1:8000/docs). SQLite mặc định tại `data/securechat.sqlite3`.

## Quản trị tài khoản

Với cơ sở dữ liệu Day 1 đã có Admin, chạy `alembic upgrade head` trong `apps/api` trước khi khởi động backend. Migration Day 2 bổ sung bảng nhật ký quản trị và giữ lại người dùng cùng các phiên hiện có.

Đăng nhập bằng Admin, mở menu tài khoản và chọn **Quản trị tài khoản**. Tại đây có thể tìm theo tên đăng nhập hoặc tên hiển thị, tạo và chỉnh sửa tài khoản, khóa/mở khóa, thu hồi phiên và đặt lại mật khẩu. Mật khẩu tạo mới hoặc đặt lại phải có ít nhất 12 ký tự. Khi khóa, đổi vai trò hoặc đặt lại mật khẩu, backend thu hồi toàn bộ phiên của tài khoản. Mở khóa cho phép đăng nhập mới bằng mật khẩu hiện tại.

Các API dưới đây yêu cầu phiên Admin hợp lệ.

| Phương thức | Đường dẫn | Thao tác |
| --- | --- | --- |
| `POST` | `/api/admin/users` | Tạo tài khoản. Vai trò mặc định là Member. |
| `GET` | `/api/admin/users` | Danh sách tài khoản, hỗ trợ `search`, `offset` và `limit`. |
| `GET` | `/api/admin/users/{id}` | Chi tiết tài khoản. |
| `PATCH` | `/api/admin/users/{id}` | Cập nhật tên đăng nhập, tên hiển thị hoặc vai trò. |
| `POST` | `/api/admin/users/{id}/lock` | Khóa tài khoản và thu hồi phiên. |
| `POST` | `/api/admin/users/{id}/unlock` | Mở khóa tài khoản. |
| `POST` | `/api/admin/users/{id}/revoke-sessions` | Thu hồi toàn bộ phiên. |
| `POST` | `/api/admin/users/{id}/reset-password` | Đặt lại mật khẩu và thu hồi phiên. |

## Cấu hình

Development chạy được bằng cấu hình mặc định. Có thể chép `.env.example` thành `.env` ở thư mục gốc để đổi cấu hình. Cả FastAPI, Alembic và CLI đều dùng cùng nguồn cấu hình. Biến môi trường của tiến trình có ưu tiên cao hơn giá trị trong `.env`.

| Biến | Mục đích |
| --- | --- |
| `SECURECHAT_ENVIRONMENT` | `development` hoặc `production`. |
| `SECURECHAT_SQLITE_PATH` | Đường dẫn tuyệt đối hoặc tương đối từ thư mục gốc. |
| `SECURECHAT_UPLOADS_PATH` | Thư mục lưu tệp riêng tư. Mặc định là `data/uploads`. |
| `SECURECHAT_MAX_UPLOAD_BYTES` | Dung lượng tối đa của mỗi tệp. Mặc định 26.214.400 byte, tương đương 25 MiB. |
| `SECURECHAT_MAX_UPLOAD_FILES` | Số tệp tối đa trong một lần gửi. Mặc định 3. |
| `SECURECHAT_DATABASE_URL` | Để trống khi dùng SQLite theo đường dẫn trên. Production hỗ trợ SQLite lưu trên đĩa hoặc URL SQLAlchemy bắt đầu bằng `postgresql+psycopg://`. |
| `SECURECHAT_SESSION_HOURS` | Thời hạn phiên cố định, mặc định 24 giờ, phạm vi 1–168 giờ. |
| `SECURECHAT_WEB_ORIGINS` | Mảng JSON chứa origin frontend được phép. Cập nhật giá trị này nếu đổi cổng hoặc tên máy frontend. |
| `SECURECHAT_DEV_API_TARGET` | Đích proxy Vite khi chạy local. Cập nhật nếu đổi cổng API. |
| `VITE_API_BASE_URL` | Để trống khi dùng proxy Vite hoặc phục vụ API cùng origin. Đặt URL gốc HTTPS của API nếu build frontend cho hai origin. |

Chỉ đặt cấu hình công khai trong biến có tiền tố `VITE_` vì Vite nhúng chúng vào bundle. Git bỏ qua cấu hình local, cơ sở dữ liệu, tệp tải lên và các thư mục dependency.

## Kiểm thử

Chạy từ thư mục gốc.

```powershell
Push-Location apps/api
..\..\.venv\Scripts\python.exe -m pytest -q
..\..\.venv\Scripts\python.exe -m alembic check
Pop-Location
npm.cmd --prefix apps/web run build
```

## Chat cá nhân

Tìm nhân viên theo username hoặc tên hiển thị trong thanh bên rồi chọn một tài khoản để mở hội thoại. SecureChat lưu lịch sử trước khi phát sự kiện realtime. Người nhận có thể xem lịch sử sau khi đăng nhập lại.

| Phương thức | Đường dẫn | Nội dung |
| --- | --- | --- |
| `GET` | `/api/users/search?q=...` | Tối đa 20 tài khoản đang hoạt động. Truy vấn trống trả danh sách rỗng. |
| `POST` | `/api/conversations/direct` | Mở hoặc tìm lại cuộc trò chuyện với `user_id`. |
| `GET` | `/api/conversations` | Danh sách, tin nhắn cuối và số tin chưa đọc của người đăng nhập. |
| `GET` | `/api/conversations/{id}/messages` | Lịch sử tăng dần theo thời gian. Dùng `next_before` làm `before` để tải trang cũ. |
| `POST` | `/api/conversations/{id}/messages` | Gửi `content` dài tối đa 4.000 ký tự. Frontend gửi `client_id` để gửi lại an toàn khi chưa nhận được phản hồi. |
| `POST` | `/api/conversations/{id}/read` | Đánh dấu đã đọc đến `message_id`. |
| WebSocket | `/api/ws` | Nhận `message.new` và `conversation.updated`, gửi và nhận `typing.start` và `typing.stop`. |

Uvicorn chạy với một worker trong Day 3. Mỗi tài khoản có thể tạo tối đa 20 tin nhắn mới trong 10 giây. Nội dung trong SQLite chưa được mã hóa đầu cuối.

## Chat nhóm

Chạy `alembic upgrade head` trước lần khởi động Day 4. Migration `0004_group_chat` giữ hội thoại cá nhân và thêm thông tin nhóm cùng lịch sử các lần tham gia. Nút **Tạo nhóm** nằm cạnh mục **Nhóm** ở thanh bên. Mở **Thông tin nhóm** để xem người tạo, danh sách thành viên, vai trò và mốc tham gia.

- **Owner** sửa thông tin nhóm, thêm hoặc xóa thành viên, đổi vai trò và chuyển quyền sở hữu. Khi chuyển quyền, Owner cũ trở thành Admin nhóm.
- **Admin nhóm** thêm và xóa Member.
- **Member** xem thông tin nhóm, gửi tin và có thể tự rời nhóm.

Owner phải chuyển quyền trước khi rời nhóm. Mỗi lần được thêm lại tạo một kỳ tham gia mới. API và WebSocket chỉ cấp quyền truy cập tin nhắn từ mốc bắt đầu của kỳ tham gia hiện tại.

| Phương thức | Đường dẫn | Nội dung |
| --- | --- | --- |
| `POST` | `/api/groups` | Tạo nhóm với `name` và tùy chọn `description`, `avatar_url`, `member_ids`. |
| `GET` | `/api/groups` | Liệt kê nhóm của người đăng nhập. |
| `GET`, `PATCH` | `/api/groups/{id}` | Xem chi tiết nhóm hoặc sửa thông tin với quyền Owner. |
| `POST` | `/api/groups/{id}/members` | Thêm `user_id`. Thêm lại một thành viên đang tham gia cho cùng kết quả. |
| `DELETE` | `/api/groups/{id}/members/{user_id}` | Kết thúc kỳ tham gia của người bị xóa. |
| `PATCH` | `/api/groups/{id}/members/{user_id}/role` | Đổi `role`. Giá trị `owner` chuyển quyền sở hữu. |
| `POST` | `/api/groups/{id}/leave` | Kết thúc kỳ tham gia của tài khoản hiện tại. |

Chat nhóm dùng các API gửi, đọc và tải lịch sử của chat cá nhân. WebSocket phát các sự kiện `group.created`, `group.updated`, `group.member_added`, `group.member_removed`, `group.member_left` và `group.member_role_updated` đến người đang có quyền. Tài khoản vừa mất quyền nhận tín hiệu làm mới danh sách riêng, với payload chỉ gồm loại sự kiện.

## Tệp đính kèm

Chạy `alembic upgrade head` để áp dụng `0005_file_attachments`. Trong chat cá nhân hoặc nhóm, chọn biểu tượng đính kèm, chọn tệp và bấm **Gửi tin nhắn**. Có thể thêm lời nhắn và bỏ từng tệp trước khi gửi.

Các định dạng được hỗ trợ gồm PDF, DOC, DOCX, XLS, XLSX, TXT, JPG, JPEG, PNG, WEBP và ZIP. Backend kiểm tra tên, phần mở rộng, MIME và nhận dạng nội dung. TXT hỗ trợ UTF‑8 và UTF‑16 có BOM. Ảnh có thể xem trước, còn tài liệu và ZIP được phục vụ dưới dạng tải xuống. Day 5 chưa có quét antivirus.

| Phương thức | Đường dẫn | Nội dung |
| --- | --- | --- |
| `GET` | `/api/attachments/limits` | Giới hạn dung lượng, số lượng và phần mở rộng được phép. |
| `POST` | `/api/conversations/{id}/attachments` | Gửi multipart với trường lặp `files`, lời nhắn `content` và UUID `client_id` để thử gửi lại cùng một tin. |
| `GET` | `/api/attachments/{id}` | Đọc metadata công khai trong hội thoại. |
| `GET` | `/api/attachments/{id}/download` | Tải xuống bằng phiên có quyền. |
| `GET` | `/api/attachments/{id}/preview` | Xem trước ảnh bằng phiên có quyền. |
| `DELETE` | `/api/attachments/{id}` | Người tải lên có thể gỡ tệp. Lịch sử tin nhắn giữ lại dấu tệp đã gỡ. |

Trên Windows mặc định, dữ liệu tệp nằm dưới `D:\SecureChat-Lite\data\uploads`. Tên gốc chỉ lưu trong metadata, còn dữ liệu tệp dùng khóa ngẫu nhiên. Giữ cơ sở dữ liệu và thư mục uploads cùng nhau khi sao lưu hoặc phục hồi.

## Xác thực

- API có `GET /api/health`, `POST /api/auth/login`, `POST /api/auth/logout` và `GET /api/auth/me`. Mật khẩu được băm bằng Argon2id. Trình duyệt nhận cookie HttpOnly, còn cơ sở dữ liệu giữ bản băm token phiên.
- Từ Day 6, chạy `alembic upgrade head` trước khi khởi động bản mới để áp dụng `0006_login_throttle`. Giới hạn đăng nhập được lưu trong cơ sở dữ liệu và vẫn có hiệu lực sau khi khởi động lại. Phản hồi `429` có `Retry-After`.
- [Ghi chú kiến trúc](docs/architecture.md) mô tả nền tảng WebSocket, hợp đồng lưu tệp và cấu hình triển khai tương lai.

| Biến bổ sung | Mặc định và ý nghĩa |
| --- | --- |
| `SECURECHAT_LOGIN_ACCOUNT_ATTEMPTS` | 5 lượt sai hoặc đang xử lý cho mỗi tên đăng nhập đã chuẩn hóa. |
| `SECURECHAT_LOGIN_SOURCE_ATTEMPTS` | 60 lượt cho mỗi địa chỉ nguồn trong một cửa sổ, kể cả lượt thành công. |
| `SECURECHAT_LOGIN_WINDOW_SECONDS` | 300 giây cho một cửa sổ giới hạn. |
| `SECURECHAT_MAX_CONCURRENT_UPLOADS` | 4 upload đồng thời trên một worker. |
| `SECURECHAT_UPLOAD_RECEIVE_TIMEOUT_SECONDS` | 300 giây để nhận dữ liệu multipart. |

## Sao lưu và phục hồi SQLite

Chạy từ `apps/api` với cấu hình SQLite và thư mục upload của nguồn cần sao lưu. Dùng thư mục chứa backup đã được giới hạn quyền đọc và ghi. Hai thư mục đích trong ví dụ phải chưa tồn tại.

```powershell
..\..\.venv\Scripts\python.exe -m app.backup create ..\..\data\backups\snapshot-01
..\..\.venv\Scripts\python.exe -m app.backup restore ..\..\data\backups\snapshot-01 ..\..\data\backups\restore-01
```

Tạo thư mục cha `data/backups` trước khi chạy. Bản backup hoàn tất chứa `backup.scbackup` được mã hóa và xác thực. Restore cần keyring data và backup, xác minh dữ liệu, thu hồi phiên, rồi xuất `securechat.sqlite3`, `uploads/` và `manifest.json` vào thư mục mới. [Backup và restore](docs/security/ENCRYPTED_BACKUP_RESTORE.md)

Chi tiết phạm vi kiểm thử và các việc cần làm trước khi triển khai nằm trong [báo cáo bảo mật Day 6](docs/security-audit-day6.md).

## Triển khai và nghiệm thu Day 7

Xem [triển khai VPS](docs/DEPLOYMENT.md), [vận hành và phục hồi](docs/OPERATIONS.md) và [trạng thái nghiệm thu](docs/FINAL_ACCEPTANCE.md). Phương án mặc định cho nhóm nội bộ dùng một worker Uvicorn, SQLite lưu trên đĩa, uploads riêng và HTTPS cùng origin qua reverse proxy.
