# Rủi ro còn lại và điều kiện nghiệm thu

**Day 12.** N05 và N07 PASS cả sau reboot, N03 có thêm bằng chứng từ Linux. Kernel cập nhật đã chạy, xác thực SSH qua host key đã ghim thành công. Các mục mở gồm mã hóa ở lớp volume, điện thoại thật, retention, kho recovery ngoài VPS và cảnh báo vận hành. Certbot đã gia hạn mô phỏng và timer đã tự khởi động. [Báo cáo triển khai](../DAY12_DEPLOYMENT_REPORT.md) · [Retest VPS](SECURITY_RETEST_RESULTS.md)

E2EE vẫn **OPEN**. Tiến trình backend được cấp quyền có thể giải mã tin nhắn và tệp. Chủ dự án cần quyết định riêng trước khi tiếp nhận dữ liệu thật hoặc mở cho nhân viên. [Báo cáo bảo mật Day 12](FINAL_SECURITY_REPORT.md)

**Day 11.** N03 PASS cho vòng đời upload mới. Staging không tham chiếu được cách ly sau crash; dữ liệu được tham chiếu phục hồi và giữ nguyên. Quarantine legacy không chạy ngầm. Các dòng dưới ghi lịch sử Day 10, ngoại trừ trường hợp đã cập nhật rõ. [Phục hồi](ATTACHMENT_RECOVERY.md) · [Quyết định Day 11](DAY11_FINAL_FIX_REPORT.md)

| Finding | Trạng thái Day 10 | Điều kiện còn thiếu và người quyết định |
| --- | --- | --- |
| SC-01, SC-06 | Đã gia cố và thử cục bộ | Dev và vận hành xác minh CSP, nguồn ảnh, Origin và WSS trên vhost thật. |
| SC-02, SC-09 | Đã gia cố ở ứng dụng | Vận hành xác minh IP tin cậy, giới hạn reverse proxy, retention journal và cảnh báo. |
| SC-03 | PASS trên SQLite thay thế | Chủ dữ liệu duyệt migration thật và retention plaintext cũ. Vận hành kiểm ACL, ổ đĩa và nơi lưu hai bộ khóa trên VPS. |
| SC-04 | PARTIAL | Adapter scanner tùy chọn và trạng thái clean/blocked đã kiểm cục bộ bằng mock. Chờ ClamAV thật với quyền socket, chữ ký mới, chính sách tệp đã có và tài nguyên được cấp. |
| SC-05 | PARTIAL | WebSocket một worker xác minh gần biên phát. Frame đã gửi, nằm trong buffer, nội dung đã tới thiết bị hoặc stream HTTP đã được chấp thuận có thể tiếp tục. Chủ dự án xác nhận giới hạn này phù hợp. |
| SC-07 | Mã hóa và xác thực cục bộ PASS | Xác minh backup định kỳ, nguồn bundle, quyền ghi kho, giữ khóa recovery tách quyền và diễn tập restore tại máy đích. |
| SC-08 | Đã khắc phục vòng đời upload mới | Crash được kiểm chứng trước/sau commit và sau liên kết. Lease ngăn recovery cạnh tranh. Chủ dữ liệu duyệt quota, retention và xử lý orphan legacy nếu có trước dữ liệu thật. |
| SC-10 | OPEN | Server có khả năng giải mã. Giữ E2EE như yêu cầu độc lập và duyệt thiết kế xác minh thiết bị, nhóm, nhiều thiết bị, thay đổi thành viên và khôi phục khóa. [Đánh giá E2EE](E2EE_ASSESSMENT.md) |
| SC-11 | PARTIAL | Bộ package local được quét. Cần chốt dependency về bản release Linux thực tế, kiểm hash và lưu bằng chứng phát hành. |
| SC-12 | FIXED cục bộ | Production từ chối khởi động nếu SQLite chưa tạo hoặc sai revision, và health kiểm tra kết nối. Cần nghiệm thu qua systemd và reverse proxy khi có VPS. |

## 19 mục từng chưa chạy

| ID | Day 10 | Kiểm tra thay thế an toàn và lý do còn mở |
| --- | --- | --- |
| B01 | BLOCKED | Chạy hồi quy giới hạn theo username, nguồn và restart. Tái hiện vượt cơ chế nằm ngoài phạm vi phòng thủ. |
| B02 | BLOCKED | Hồi quy app bỏ qua forwarded header không tin cậy. NGINX thật và ranh giới IP nguồn phải xác minh trên VPS theo sơ đồ triển khai được cấp quyền. |
| B03 | BLOCKED | Kiểm tra đổi cookie khi đăng nhập, thiếu/hết hạn/thu hồi phiên. Tái hiện chiếm phiên dùng cookie lấy được nằm ngoài phạm vi phòng thủ. |
| B04 | BLOCKED | Kiểm thử role, owner, ID đối tượng, System Admin ngoài nhóm và thu hồi quyền. Tái hiện khai thác leo quyền ngoài các ca từ chối nằm ngoài phạm vi. |
| B05 | BLOCKED | Kiểm thử CORS/Origin và request không có metadata tin cậy. Tái hiện khai thác CSRF ngoài phạm vi phòng thủ. |
| B06 | BLOCKED | Kiểm thử Origin và cookie không hợp lệ hoặc đã thu hồi trước reconnect. Không chạy kịch bản hijacking. |
| B07 | BLOCKED | Chrome/Edge xác minh văn bản với marker HTML vô hại và CSP chặn ảnh khác origin. Không dùng mã thực thi để thử khai thác XSS. |
| B08 | BLOCKED | Rà tham số SQLAlchemy và chạy hồi quy request validation. Không phát triển payload SQL injection. |
| B09 | BLOCKED | Hồi quy mẫu vô hại, MIME/chữ ký, kích thước và scanner mock. Không chế tạo tệp active hoặc đa định dạng để vượt validation. |
| B10 | BLOCKED | Kiểm soát phòng thủ dùng thứ tự xác định giữa pending event và commit quyền. Tái hiện tình huống lọt nội dung nằm ngoài phạm vi khai thác. Stream HTTP đang được cấp quyền có giới hạn đã công bố. |
| N01 | NOT TESTED | Phản hồi sai mật khẩu/tài khoản không tồn tại và nhánh Argon2 giả đã rà. Chưa thực hiện đo username timing chuyên biệt. |
| N02 | NOT TESTED | Đã chạy tải an toàn 16 thành viên, 32 tin và 512 lượt nhận. Không suy ra ngưỡng cạn tài nguyên hoặc tải VPS. |
| N03 | PASS | Tiến trình con dừng giữa mã hóa, trước commit, sau commit và sau liên kết. Tệp trước commit không công bố và được cách ly. Tệp đã commit phục hồi đúng checksum khi restart. |
| N04 | BLOCKED | Windows ACL đã chạy lại. Quyền người dùng dịch vụ, volume, dung lượng và backup trên VPS chờ máy đích. |
| N05 | BLOCKED | Browser local đã thử proxy preview và kiểm thử ASGI với cookie production. Chứng chỉ, TLS/WSS, nâng cấp proxy và header trên VPS chờ máy đích. |
| N06 | BLOCKED | Mobile 390 × 844 mô phỏng pass. Điện thoại thật và máy tính ở mạng thật cần địa chỉ HTTPS staging. |
| N07 | BLOCKED | Mock scan clean, rejected, lỗi và reply không đầy đủ. Python Windows ở máy thử không có `socket.AF_UNIX`. Daemon, signatures, socket và giới hạn tài nguyên thực chờ cài đặt đã duyệt. |
| N08 | BLOCKED | Đã chạy CLI backup/restore và kiểm dữ liệu, telemetry dev. Lịch chạy, rotation, cảnh báo, kho backup và quy trình retention trên VPS chờ nghiệm thu. |
| N09 | NOT TESTED | Browser bảo vệ ảnh khác origin với loopback vô hại và URL legacy fallback. Không tạo lưu lượng đến host bên ngoài để đo tác động thật. |

Số liệu kiểm toán không bảo đảm mọi đường khai thác đã được thử. [Bằng chứng retest](SECURITY_RETEST_RESULTS.md) · [Quyết định Day 10](DAY10_FINAL_SECURITY_AUDIT.md)
