# Phase 5 — Khóa, thiết bị và tài khoản

| Khóa hoặc thông tin | Trạng thái | Nơi sở hữu và cách vận hành |
| --- | --- | --- |
| Password | **ALREADY IMPLEMENTED** | Backend lưu hash Argon2. Session sử dụng cookie HttpOnly, Secure ở cấu hình production, cùng cơ chế thu hồi trên server. Duy trì lựa chọn session bền vững theo từng thiết bị. |
| Khóa dữ liệu legacy | **ALREADY IMPLEMENTED** | Keyring server dùng để mở nội dung bản ghi và blob. Giữ riêng vùng cấu hình và quyền đọc giới hạn. Server backend vẫn là một bên được tin cậy để xử lý bản rõ legacy. |
| Khóa backup | **PASS** lab | Gói archive chỉ mở khi dùng khóa backup đúng. Restore để đọc nội dung legacy còn cần các khóa dữ liệu còn tham chiếu. Unit nhận khóa backup qua systemd credential. Đã thấy file khóa backup mode 0600, chủ root trên VPS. |
| Khóa bọc khóa và khóa DB | **BLOCKED** vận hành | SQLCipher lab dùng khóa tạm. Chưa có KEK/DEK độc lập và quy trình cấp khóa SQLCipher trên VPS. |
| Thiết bị và mã phục hồi đăng nhập | **PASS** lab | Xem và đổi tên thiết bị, thu hồi từng phiên hoặc các phiên khác, xác minh thiết bị mới bằng TOTP/recovery và kiểm dùng một lần. Cảnh báo phiên mới trong ứng dụng đã có. |
| MFA bắt buộc cho Admin/nhân viên | **BLOCKED** áp dụng | Chuẩn bị đăng ký TOTP khi còn phiên xác thực, mã recovery một lần, kiểm đăng nhập thiết bị thứ hai và xác nhận phương thức quản trị thay thế. Sau khi roster bắt buộc đã đủ và có đường recovery, mới thực thi bắt buộc cho tài khoản quản trị. Giữ phiên hợp lệ hiện tại theo chính sách và báo người dùng trước thời điểm áp dụng. |
| Passcode, tự khóa và ẩn thông báo | **ALREADY IMPLEMENTED**, **PARTIAL** nghiệm thu | Chính sách khóa cục bộ và ẩn nội dung Push đã có. Ca trên thiết bị thật và chuyển nền cần thêm bằng chứng. |
| WebAuthn/passkey | **BLOCKED** | Chưa tích hợp. Cần chốt hostname, RP ID, origin và recovery, thử Chrome/Edge/iOS/Android trên cấu hình triển khai được duy trì. |
| E2EE device signing và MLS state | **PARTIAL** | Có enrollment và khóa không xuất trong lab. Chưa có xác minh danh tính đầu cuối, lưu MLS state qua restart hoặc trải nghiệm khôi phục thiết bị trong ứng dụng. |
| Khóa bản nháp | **PASS** phạm vi trình duyệt lab | AES-GCM với khóa Web Crypto không xuất và gắn scope tài khoản. Migration bản nháp legacy dùng khóa cũ chỉ để đọc trước khi lưu lại theo định dạng mới. Nhãn bản nháp lấy từ trạng thái đã xác thực giải mã và hiển thị chữ «Bản nháp». |

## Vòng đời khóa

1. Lập bảng mục đích, key ID, phạm vi, owner và nơi cấp phát. Khóa mới có ID mới và lưu ngoài repo, vùng public và thư mục snapshot dữ liệu. Phương án KEK phải tách quyền hoặc thiết bị lưu giữ khỏi dữ liệu bản mã. Lưu cùng người dùng/runtime có toàn quyền đọc cả hai lớp không tạo ranh giới tin cậy độc lập.
2. Rotate khóa dữ liệu theo quy trình đã kiểm thử của keyring bằng bản sao cách ly. Dùng khóa mới cho ghi mới và giữ các khóa còn được tham chiếu cho đọc dữ liệu cũ. Chỉ thu hồi khóa cũ sau khi kiểm dữ liệu đang dùng và các backup còn trong retention có thể khôi phục.
3. Rotate khóa backup độc lập. Gắn mã khóa với từng thế hệ archive. Kiểm restore một bản mới và một bản lịch sử trên nơi cách ly. Duy trì bản recovery đã niêm phong dưới quyền vận hành có xác minh, không dùng tài liệu hoặc log để truyền secret.
4. Diễn tập mất một thiết bị và mất toàn bộ thiết bị riêng biệt. Recovery tài khoản xác thực danh tính để mở phiên mới. Quy trình recovery dữ liệu E2EE phải yêu cầu thiết bị đã xác minh hoặc recovery material đã được cấp từ trước. Khi không đủ yếu tố phục hồi, báo rõ giới hạn của lịch sử mã hóa.
5. Đối chiếu audit chỉ ghi ID hoạt động, thời điểm, kết quả và dấu vết rotation. Chưa áp dụng rotation khóa staging trong Phase 5.
