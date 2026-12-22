# Kiến trúc SecureChat Lite

## Xác thực và dữ liệu

Frontend dùng React, TypeScript và Vite. Proxy local chuyển yêu cầu `/api` tới FastAPI. SQLAlchemy quản lý bảng `users` và `sessions`, còn Alembic quản lý phiên bản schema. ID dùng UUID. Thời điểm trong cơ sở dữ liệu được lưu theo UTC để có cùng cách so sánh trên SQLite và PostgreSQL.

Mỗi lần đăng nhập phát hành một token ngẫu nhiên trong cookie HttpOnly, SameSite=Lax. Backend lưu SHA-256 của token, kiểm tra thời hạn, cờ thu hồi và trạng thái hoạt động của tài khoản ở mỗi lần xác thực. Đăng nhập thành công thu hồi phiên do trình duyệt gửi kèm. Đăng xuất thu hồi phiên ở cơ sở dữ liệu và xóa cookie. Các yêu cầu thay đổi phiên từ trình duyệt được kiểm tra theo danh sách origin cho phép.

CLI băm mật khẩu bằng Argon2id và khóa một hàng trong lúc kiểm tra và tạo Admin. Cơ sở dữ liệu điều phối thao tác này khi hai lần chạy CLI trùng thời điểm. Một Admin đã bị khóa vẫn được tính là Admin hiện có.

## Quản trị và nhật ký

API quản trị lấy quyền Admin từ tài khoản gắn với phiên hiện tại. Các yêu cầu ghi quản trị và việc phát hành phiên đăng nhập dùng chung khóa ghi tài khoản. Backend kiểm tra quyền lại sau khi lấy khóa, tuần tự hóa việc khóa hoặc hạ quyền Admin và giữ ít nhất một Admin đang hoạt động. Khi đặt lại mật khẩu trong lúc có đăng nhập đang xử lý, backend kiểm tra lại hash trước khi phát hành phiên mới.

Bảng `admin_audit_events` lưu ID người thực hiện, hành động, ID tài khoản đích, thời điểm UTC, kết quả và mã HTTP. ID có thể trống khi yêu cầu chưa xác thực, thao tác trên danh sách hoặc tài khoản đích chưa được xác định. Thao tác thành công và sự kiện nhật ký được commit cùng nhau. Với thất bại, backend rollback thao tác rồi ghi sự kiện trong giao dịch riêng. Nhật ký dùng các trường cố định và loại trừ nội dung request, mật khẩu và token. Tài khoản được quản lý bằng trạng thái khóa và mở khóa để giữ lịch sử.

## WebSocket và tệp

`/api/ws` kiểm tra origin và cookie phiên trước handshake. Sau khi kết nối, backend kiểm tra lại phiên trước khi xử lý typing, trước mỗi lần gửi sự kiện và định kỳ khi socket đang chờ. Tập người nhận xuất phát từ bảng thành viên. Hub nằm trong bộ nhớ của một worker. Triển khai nhiều worker cần cơ chế phát sự kiện liên tiến trình.

Day 3 lưu từng cuộc trò chuyện cùng hai hàng thành viên trong một giao dịch. Cặp UUID được sắp thứ tự và có ràng buộc duy nhất. Tin nhắn và thời điểm cập nhật hội thoại được commit trước khi hub phát sự kiện. REST dùng cursor theo ID tin nhắn để truy xuất lịch sử, còn frontend hợp nhất dữ liệu REST và WebSocket theo ID để loại trùng. Mã `client_id` dùng cho mỗi lần soạn gửi giúp server nhận ra yêu cầu gửi lại. Nội dung được lưu dưới dạng văn bản trong SQLite và Day 3 chưa triển khai E2EE.

Day 4 dùng chung bảng tin nhắn và hub WebSocket cho chat cá nhân và chat nhóm. `group_info` lưu thông tin nhóm. Mỗi hàng thành viên biểu diễn một kỳ tham gia với `joined_at`, `left_at` và `last_read_at`. Hai chỉ mục duy nhất có điều kiện giữ một kỳ tham gia đang mở cho mỗi tài khoản trong hội thoại và tối đa một Owner đang hoạt động. Việc chuyển quyền cấp Owner mới trong cùng giao dịch hạ vai trò của Owner cũ.

Các truy vấn lịch sử, cursor, đã đọc, tin cuối và số chưa đọc áp dụng mốc tham gia hiện tại của thành viên nhóm. Hub xác minh lại phiên, kỳ tham gia đang mở và thời điểm tin nhắn trước khi phát để chặn cả sự kiện cũ bị trễ đến người vừa tham gia lại. Người đã rời hoặc bị xóa nhận tín hiệu làm mới danh sách theo tài khoản, không chứa ID nhóm. Các tin nhắn và kỳ tham gia trước đó tiếp tục được lưu. Migration Day 4 dừng khi được yêu cầu hạ phiên bản để bảo vệ các bản ghi nhóm.

Day 5 dùng `LocalStorageProvider` qua hợp đồng `ObjectStorage` gồm `save`, `open`, `exists` và `delete`. Backend lưu byte trong kho riêng ngoài frontend, theo khóa ngẫu nhiên chia thư mục bằng tiền tố. SQLite lưu metadata và SHA-256. Adapter Cloudflare R2 có thể triển khai cùng hợp đồng sau này.

Endpoint multipart xác thực trước khi đọc, giới hạn số phần, kích thước từng tệp và kích thước thực tế của request. Day 9 giữ phần đang nhận trong bộ nhớ đến khi kiểm định xong và provider ghi bản mã vào staging. Provider kiểm tra SHA-256 nội dung gốc và công bố blob bằng liên kết tệp nguyên tử. Backend kiểm tra lại phiên và quyền thành viên trước khi commit tin nhắn cùng metadata. Nếu giao dịch bị rollback, backend dọn các blob vừa ghi. Tiến trình bảo trì dọn các tệp staging do ứng dụng tạo và cũ hơn 24 giờ.

Khi đọc metadata, tải hoặc xem trước, backend tra đối tượng cùng tin nhắn và kỳ tham gia hiện tại. Người mới tham gia nhóm chỉ mở được tệp từ mốc họ tham gia. Tệp gỡ được đánh dấu ở metadata và giữ lại byte trên đĩa. Ảnh được phục vụ bằng MIME đã nhận dạng và `nosniff`. Các định dạng còn lại dùng chế độ tải xuống. WebSocket phát `message.new` sau commit và `message.updated` khi gỡ, với metadata không chứa khóa lưu trữ.

Nội dung tin nhắn trong SQLite và blob upload được bảo vệ bằng AEAD của libsodium. Backend sử dụng keyring data sau khi xác minh quyền theo luồng nghiệp vụ. Backup SQLite dùng keyring riêng và mã hóa toàn bộ archive. Metadata live và việc giải mã phía server thuộc mô hình bảo vệ ứng dụng. [Day 9](security/DAY9_ENCRYPTION_REPORT.md)

## Cấu hình triển khai

Cloudflare Pages có thể build từ `apps/web` và phục vụ thư mục `dist`. Backend có thể chạy FastAPI trên VPS với PostgreSQL và driver từ `requirements-production.txt`.

Ở chế độ `production`, backend chấp nhận SQLite lưu trên đĩa hoặc PostgreSQL qua psycopg, yêu cầu origin HTTPS chính xác, bật cờ Secure cho cookie và tắt tài liệu OpenAPI công khai. Nếu web và API nằm ở hai origin, dùng HTTPS trên các hostname cùng site, cấu hình `VITE_API_BASE_URL` và khai báo origin frontend trong `SECURECHAT_WEB_ORIGINS`. Phương án cùng origin định tuyến `/api` qua reverse proxy và hỗ trợ nâng cấp kết nối qua WSS. [Triển khai Day 7](DEPLOYMENT.md)

Day 1–5 kiểm thử local bằng SQLite. PostgreSQL, Cloudflare Pages, R2 và hạ tầng VPS thuộc giai đoạn triển khai sau.

## Phòng ban và thư mục hội thoại

- `departments`, `department_members` và `department_groups` lưu tên, trạng thái lưu trữ, thứ tự, vai trò phòng ban và liên kết đến nhóm đã tồn tại. Một nhân viên hoặc nhóm có thể thuộc nhiều phòng ban. Admin hệ thống thay đổi các liên kết qua API quản trị có xác thực, kiểm tra Origin, khóa ghi và audit. Quản lý phòng ban chỉ có thêm quyền xem danh sách nhân viên của phòng đang hoạt động. Vai trò quản trị nhóm tiếp tục do cơ chế nhóm quản lý.
- `personal_folders` và `personal_folder_conversations` lưu thứ tự và phân loại của riêng từng tài khoản. Một cuộc trò chuyện có thể nằm trong nhiều thư mục. Xóa thư mục chỉ xóa liên kết của thư mục. Tab đang chọn được ghi nhớ theo tài khoản trên trình duyệt.
- API `/api/organization` chỉ trả liên kết nhóm hoặc hội thoại khi người dùng đang có kỳ tham gia mở. API phòng ban và thư mục không sửa kỳ tham gia, quyền đọc lịch sử hay quyền tải tệp. Thay đổi phân loại phát tín hiệu WebSocket tới các tài khoản liên quan, không kèm nội dung. Client tải lại danh mục khi nhận tín hiệu hoặc kết nối lại. Badge dùng số chưa đọc từ danh sách hội thoại hiện có.
- Migration `0013_chat_organization` chỉ bổ sung bảng và chỉ mục. Script staging `deploy/linux/install-organization.sh` diễn tập trên bản restore và chuẩn bị một bản rollback tương thích với schema mới. Rollback đổi artifact frontend/backend và giữ dữ liệu đã phát sinh trên schema mới.
