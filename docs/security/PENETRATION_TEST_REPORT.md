# Báo cáo kiểm chứng bảo mật cục bộ

Môi trường Windows cách ly. API dùng SQLite và thư mục upload riêng. Chrome và Edge sử dụng proxy preview loopback `127.0.0.1:5187` và Uvicorn `127.0.0.1:8027`. Kịch bản API độc lập tạo ít nhất năm tài khoản thử, gồm System Admin, Owner nhóm, Group Admin, Member và tài khoản ngoài nhóm. Mật khẩu và cookie được tạo ngẫu nhiên trong bộ nhớ. Trình duyệt chạy dữ liệu giả và các tiến trình thử đã dừng.

## Tổng số và cách đếm

| Nguồn | Tổng | PASS | FAIL | BLOCKED | NOT TESTED |
| --- | ---: | ---: | ---: | ---: | ---: |
| Hồi quy backend | 123 | 123 | 0 | 0 | 0 |
| Kiểm soát độc lập | 14 | 14 | 0 | 0 | 0 |
| Kiểm tra P01–P11 | 11 | 8 | 3 | 0 | 0 |
| Các mục B01–B10, N01–N09 | 19 | 0 | 0 | 10 | 9 |
| **Tổng** | **167** | **145** | **3** | **10** | **9** |

Mỗi testcase trong JUnit được tính một lần, kể cả ca tham số hóa. Kịch bản trình duyệt được tính một ca E2E. Ma trận bao phủ ở cuối dẫn lại cùng bằng chứng. `BLOCKED` là ca cần tái hiện khai thác ngoài phạm vi xác minh phòng thủ. `NOT TESTED` là ca chưa thực hiện hoặc cần hạ tầng khác. `FAIL` thể hiện kiểm soát được đánh giá còn thiếu trong artifact hoặc cấu hình mẫu, còn các ca pytest đã pass toàn bộ.

## Kết quả chạy và bằng chứng

Bằng chứng nằm trong `.verification/security-audit/`. `backend.xml` ghi từng testcase hồi quy. Số lượng theo module là xác thực 11, quản trị 17, chat cá nhân 17, chat nhóm 18, tệp 35 và bảo mật 25.

| Nhóm kiểm tra mới | Kết quả | Bằng chứng |
| --- | --- | --- |
| Không có phiên khi vào API xác thực, Admin, hội thoại, nhóm và giới hạn upload | PASS 5/5 | `controls.xml` |
| System Admin ngoài hội thoại và Member với API quản trị | PASS | `controls.xml` |
| Group Admin quản lý Member trong quyền được giao, Owner mới được phân vai | PASS | `controls.xml` |
| Tải tệp, lịch sử, preview hội thoại và unread count theo kỳ thành viên sau khi thêm lại | PASS | `controls.xml` |
| Argon2id và lưu SHA-256 của token phiên | PASS | `controls.xml` |
| CORS, header chống nhúng và caching của API | PASS | `controls.xml` |
| Đăng nhập phát cookie mới và vô hiệu hóa cookie phiên trước | PASS | `additional.xml` |
| WebSocket khi thiếu phiên hoặc phiên hết hạn | PASS 2/2 | `additional.xml` |
| Preview ảnh hợp lệ yêu cầu xác thực | PASS | `additional.xml` |

| ID | Kiểm tra | Trạng thái | Bằng chứng |
| --- | --- | --- | --- |
| P01 | TypeScript `tsc --noEmit` | PASS | `typescript.log`, mã thoát 0 |
| P02 | Production build Vite vào thư mục cách ly | PASS | `build.log`, `dist/` |
| P03 | Chrome + Edge. Phiên độc lập, phân quyền, realtime, thu hồi, giới hạn login, preview/download, restart và backup/restore | PASS | `browser.log`, 7 tệp khớp SHA-256 và schema restore khớp. Lỗi proxy kết nối trong lúc restart là khoảng dừng đã chủ động tạo. |
| P04 | Advisory npm cho tập dependency đã resolve | PASS | `npm-audit.json`, 0 advisory |
| P05 | Advisory Python cho môi trường hiện tại | PASS | `pip-audit.json`, 42 gói, 0 advisory và 0 bỏ qua |
| P06 | Manifest, lockfile và phiên bản npm trực tiếp đã cài | PASS | `observations.json` |
| P07 | Marker thông dụng của khóa và secret trong source, cấu hình mẫu và bundle | PASS | `observations.json`, 0 mẫu khớp. Đây là phép kiểm tra theo mẫu. |
| P08 | Bí mật nội dung khi chỉ có bản sao DB và restore | FAIL | `observations.json`, tin giả đọc được trong cả hai tệp SQLite. Integrity và khóa ngoại đều qua. |
| P09 | CSP của SPA trong HTML build và mẫu NGINX | FAIL | `observations.json`, không thấy khai báo. CSP tải tệp được kiểm tra riêng. |
| P10 | Database mặc định không đổi | PASS | `observations.json`, SHA-256 giữ nguyên |
| P11 | DACL workspace cách ly của SQLite và uploads không có quyền đọc/ghi cấp cho nhóm rộng | FAIL | `workspace-acl.json`, SQLite và thư mục upload thử đều có ACE `Allow` đọc/ghi dữ liệu cho nhóm rộng, thừa kế DACL. Không quan sát ACE tương tự ở thư mục snapshot và restore được bảo vệ. Phép đo đọc ACL hiện tại, chưa kiểm tra quyền hiệu lực bằng tài khoản Windows khác. |

Việc quét advisory chỉ tra kho advisory công khai cho tên và phiên bản dependency. Không có lưu lượng kiểm thử ứng dụng ra VPS hoặc hệ thống ngoài.

## Hạng mục chưa có kết quả thực nghiệm

| ID | Hạng mục | Trạng thái |
| --- | --- | --- |
| B01 | Tái hiện vượt giới hạn đăng nhập theo đối tượng hoặc nguồn | BLOCKED |
| B02 | Tái hiện giả mạo IP qua toàn bộ ranh giới reverse proxy | BLOCKED |
| B03 | Tái hiện chiếm phiên qua fixation hoặc cookie chiếm đoạt | BLOCKED |
| B04 | Tái hiện khai thác leo quyền hoặc BOLA sau các test từ chối thông thường | BLOCKED |
| B05 | Tái hiện tình huống khai thác CSRF qua một origin không được phép | BLOCKED |
| B06 | Tái hiện Cross-Site WebSocket Hijacking | BLOCKED |
| B07 | Tái hiện stored, reflected hoặc DOM XSS bằng mã hoạt động | BLOCKED |
| B08 | Tái hiện SQL injection bằng đầu vào khai thác | BLOCKED |
| B09 | Tái hiện vượt bộ phân loại tệp bằng nội dung hoạt động hoặc tệp đa định dạng | BLOCKED |
| B10 | Tái hiện phát nội dung trái phép trong cửa sổ cạnh tranh gửi/xóa hoặc thu hồi | BLOCKED |
| N01 | Thử đo khác biệt thời gian để phân biệt username | NOT TESTED |
| N02 | Kiểm tải WebSocket/HTTP hoặc tính dung lượng có thể gây cạn máy | NOT TESTED |
| N03 | Kiểm tra orphan khi máy hoặc process chết đúng cửa sổ trước commit | NOT TESTED |
| N04 | Quyền hệ điều hành, mã hóa volume, dung lượng và backup trên VPS | NOT TESTED |
| N05 | TLS/WSS, chứng chỉ, reverse proxy, cookie và header trên VPS thật | NOT TESTED |
| N06 | Desktop/mobile trên mạng hoặc thiết bị thật qua HTTPS | NOT TESTED |
| N07 | Antivirus triển khai, cập nhật mẫu, lỗi scanner và quy trình cách ly tệp | NOT TESTED |
| N08 | Telemetry, retention và sự toàn vẹn của kho backup tại môi trường đích | NOT TESTED |
| N09 | Lưu lượng từ trình duyệt ra host ảnh nhóm bên ngoài và tác động thực tế | NOT TESTED |

## Ma trận bao phủ theo phạm vi ban đầu

| Phạm vi | Kết quả xác minh và giới hạn |
| --- | --- |
| Authentication và session | PASS với API ẩn danh, login sai và `429`, phản hồi username sai/không tồn tại, cookie đổi sau login, thời hạn phiên, từ chối phiên cũ sau logout/khóa/reset/đổi role, và rà soát cờ cookie production trên ASGI. CSRF và XFF không tin cậy PASS ở lớp ứng dụng. Tấn công vào login, IP tại proxy thật và đánh giá timing xem B01–B05, N01, N05. |
| Admin và phân quyền | PASS với từ chối Member, cập nhật role ngoài quyền, account ID, payload ngoài schema, Admin cuối cùng và khóa đồng thời. PASS với System Admin ngoài hội thoại trực tiếp và nhóm. B04 là phạm vi tái hiện leo quyền ngoài các kiểm soát từ chối đã chạy. |
| Tin nhắn và nhóm | PASS với sender do server gán, quyền gửi/đọc/đánh dấu đã đọc, giới hạn thời điểm tham gia, mất quyền sau khi xóa, lịch sử sau khi thêm lại, unread, preview và idempotency. B10 là cửa sổ cạnh tranh chưa tái hiện. |
| WebSocket | PASS với thiếu phiên, phiên hết hạn và đã thu hồi, Origin ngoài danh sách hoặc trùng lặp, typing ngoài nhóm, event theo membership, frame quá giới hạn, số socket và reconnect. Đã rà rate của typing trong source. B06 và N02 ghi phạm vi chưa thực nghiệm. |
| Tệp | PASS trong tập mẫu vô hại và hồi quy sẵn có với truy cập ẩn danh, ACL, filename/path, kiểm định MIME/chữ ký/đuôi, size, số lượt upload đồng thời, timeout, gỡ tệp, và metadata không lộ khóa đọc. Hồi quy cleanup khi lưu DB lỗi pass. B09, N03 và N07 là ca chưa thực nghiệm. |
| Frontend và API | PASS với CORS giới hạn, request validation, JSON size, phản hồi không echo dữ liệu validation, anti-frame cho API và cờ production ở test cách ly. Theo mã, React hiển thị text, route theo hash tĩnh, query dựa vào SQLAlchemy hoặc tham số bind. `P09` FAIL cho CSP SPA. B07, B08 và N05 ghi giới hạn xác minh. |
| Database, storage và backup | PASS với Argon2id, băm token, SQLite integrity/FK, restore chứa đủ dữ liệu, lỗi checksum bị từ chối và phiên cũ bị vô hiệu. `P08` FAIL về bí mật dữ liệu ở bản sao đọc được. Quyền hạ tầng và vận hành xem N04, N08. |
| Dependency và secret | PASS cho advisory được tra ở lần audit, so khớp lockfile npm và marker secret đã chọn. Cách resolve phiên bản Python cho lần triển khai tương lai là SC-11. |
