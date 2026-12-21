# Day 22 · E2EE và migration

## Phần đã triển khai trong ứng dụng

- Đăng ký và quản lý thiết bị ở mục Ứng dụng và thông báo khi bật `SECURECHAT_E2EE_DEVICE_ENROLLMENT`. Thiết bị tạo khóa Ed25519 không xuất được trong browser. Khóa công khai và chữ ký được gửi qua API. Chữ ký ràng buộc đăng ký vào tài khoản, thiết bị và phạm vi phiên. Hồ sơ đăng ký trên máy chủ chưa chứng minh người dùng phía bên kia đã xác minh danh tính thiết bị.
- Relay thử nghiệm bật qua `SECURECHAT_E2EE_CIPHERTEXT_RELAY` cùng cờ đăng ký. Chấp nhận MLS 1.0 PrivateMessage dạng application, group ID khớp UUID hội thoại và AAD công khai trống. Relay kiểm hình dạng, nguồn gửi, thiết bị còn hiệu lực, quyền hội thoại, dấu thời gian thành viên và idempotency. MLS Worker ở đầu nhận kiểm xác thực bản mã khi giải mã. [RFC 9420](https://www.rfc-editor.org/rfc/rfc9420.html)
- Cả hai cờ tắt mặc định và backend từ chối bật trong cấu hình production khi các endpoint còn ở giai đoạn lab. Legacy tiếp tục dùng cơ chế và API đã phát hành. Relay trả lỗi khi thiếu quyền, khóa hoặc frame hợp lệ. Luồng relay có đường truyền riêng với định dạng ciphertext rõ ràng.

## Phần còn thiếu trước khi bật hội thoại E2EE

1. Xác minh khóa thiết bị ngoài băng, ràng buộc khóa MLS vào danh tính đã được xác minh, chống ghi đè và kiểm tra pin khi thiết bị mới xuất hiện.
2. Lưu trạng thái MLS đã mã hóa ở thiết bị. Commit state, số thứ tự xử lý và bản gửi lại theo giao dịch bền vững. Hỗ trợ reconnect và gói bản mã đến sai thứ tự. Khôi phục cùng thiết bị hoặc qua thiết bị đã xác minh theo chính sách khóa. Fixture hiện mất state MLS khi Worker dừng.
3. Truyền Welcome, Proposal và Commit có thứ tự theo đúng quyền hội thoại, đóng quyền gửi khi membership và epoch lệch nhau. Trong fixture, kênh test trao đổi tín hiệu điều khiển và cung cấp sẵn khóa công khai đã đối chiếu.
4. Khi hội thoại đã chuyển E2EE, composer và backend từ chối API legacy cho tin mới. Dùng trạng thái lỗi có thể thử lại cho trường hợp không mã hóa được. Giữ lịch sử legacy trong phạm vi quyền cũ. Hoàn thiện các chức năng bị ảnh hưởng và ca thiết bị thật trong checklist.
5. Đưa khóa tệp vào envelope MLS, dùng công cụ mã hóa phía thiết bị đã thẩm định và backend lưu ciphertext. Kiểm tệp trước khi mã hóa và sau giải mã theo khả năng nền tảng. ClamAV chỉ quét legacy. Giữ Push chung theo mặc định.

## Áp dụng và phục hồi khi được phê duyệt

1. Chốt manifest, snapshot có xác minh restore, đối chiếu schema và kiểm dữ liệu legacy. Chỉ thử migration trên bản sao cách ly trước khi có phê duyệt staging.
2. `0012_encryption_devices` thêm bảng khóa công khai thiết bị, bảng ciphertext và index. Duy trì dữ liệu, quyền và cột hiện có. Triển khai backend và frontend đồng bộ, rồi kiểm tra lại khóa ngoại, số hàng, từng tệp và release.
3. Thử mở giới hạn với dữ liệu tổng hợp sau khi đạt các điều kiện ở trên. Khôi phục ciphertext từ backup và mở bằng một thiết bị có state được khôi phục hợp lệ. Xác minh mất hoặc thu hồi thiết bị theo đúng chính sách lịch sử.
4. Khi cần rollback sau khi relay đã có dữ liệu, dừng ghi mới và giữ lại bản sao đã mã hóa có đủ dữ liệu và phiên bản schema mới. Downgrade Alembic xóa bảng mới và chỉ dùng trong lab trống hoặc khi đã có quy trình phục hồi dữ liệu được phê duyệt. Giữ snapshot baseline để quay lại bản legacy nếu cần.
