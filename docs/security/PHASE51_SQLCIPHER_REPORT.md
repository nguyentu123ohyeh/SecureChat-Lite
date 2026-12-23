# Phase 5.1 — SQLCipher

**PASS trong môi trường cách ly. BLOCKED chuyển database staging.** Driver sqlcipher3 0.7.0, SQLCipher 4.22.0 Community tương thích Python 3.14 và SQLAlchemy. Trên Ubuntu VPS, hệ thống kiểm thử dùng thư mục tạm riêng, không cài driver vào venv đang phục vụ hoặc dùng cơ sở dữ liệu đang hoạt động. Windows chạy toàn bộ backend 213/213. Linux VPS chạy nhóm hồi quy SQLCipher, mã hóa và tài khoản 13/13.

## Đường triển khai

- Chế độ SQLCipher yêu cầu key file nhị phân 32 byte riêng và kết nối có khóa trước khi truy cập schema. Mode runtime chỉ mở file đã tồn tại. Driver lỗi, khóa sai/thiếu, DB plaintext hoặc DB không hợp lệ làm backend từ chối khởi động. Mode legacy vẫn cần cho các môi trường chưa chuyển đổi.
- Công cụ migrate offline xuất sang file thứ hai. Kiểm schema, từng hàng trong từng bảng, integrity, HMAC trang, khóa ngoại và một số PRAGMA metadata trước khi tạo đích đã xác minh. Không ghi đè file đích. Kiểm hồi quy mô phỏng gián đoạn trước khi xuất bản và thành công khi chạy lại. Bản nguồn vẫn dùng được.
- Backup SQLCipher format 2 chụp DB mã hóa, đóng trong archive mã hóa với khóa backup độc lập. Restore kiểm hash, integrity/khóa ngoại, ciphertext và tệp đính kèm; thu hồi phiên phục hồi như legacy. Restore format 2 trong cấu hình legacy bị từ chối. Archive format 1 giữ tương thích với đường legacy, rồi chuyển SQLCipher offline khi cần.
- Ca fixture xác minh DB/WAL/SHM và rollback journal không chứa marker metadata hoặc nội dung tương ứng. Tệp tạm SQLite được cấu hình trong bộ nhớ. Hai lần khởi động app quanh DB đã chuyển và mở lịch sử đạt. Chưa thử reboot VPS hoặc diễn tập vận hành sau ghi mới trên database staging.
- Staging read-only kiểm trước/sau cập nhật frontend có cùng count/hash người dùng, hội thoại, thành viên, tin nhắn và attachment. Inventory hiện thấy một DB SQLite plaintext đang chạy, một bản DB plaintext khác, mười archive backup mã hóa và không có sidecar tại thời điểm đọc, trong vùng dữ liệu/release đã quét. Không xóa bản restore, backup hoặc snapshot.

## Quy trình cutover và rollback

1. Chốt khung bảo trì, kiểm khả năng kết nối SSH thay thế, provision driver đã xác minh, dung lượng trống và key file ngoài thư mục dữ liệu. Chuẩn bị cấu hình credential riêng cho cả backend lẫn job backup. Tất cả đường truy cập phải dùng đúng chế độ.
2. Sao lưu hiện trạng và thử restore trên vùng có quyền riêng. Đối chiếu toàn bộ schema và dữ liệu, mật khẩu/quyền không đổi, nhóm, phòng ban, thư mục, tin nhắn, hash tệp và khả năng đọc. Diễn tập chuyển trên bản sao tương đương, mất tiến trình khi chuyển, restart, reboot sau khi được duyệt và tải thực tế.
3. Dừng ghi trong cửa sổ cắt chuyển. Chạy migrate với file đích mới, xác minh dữ liệu và chỉ sau đó cập nhật đồng thời cấu hình backend và backup. Kiểm lại DB, WSS, xác thực, tệp và lần backup format mới. Cất bản legacy theo chính sách retention có chủ sở hữu và hạn sử dụng.
4. Trước khi mở ghi, rollback bằng cấu hình legacy và bản nguồn đã xác minh. Sau khi mở ghi, giữ bản mã hiện hành và các phát sinh mới. Quay lại app có driver SQLCipher tương thích hoặc thực hiện chuyển bộ dữ liệu mới nhất đã được diễn tập. Không dùng bản cũ để đè dữ liệu đã phát sinh.

Tài liệu chính thức [SQLCipher API](https://www.zetetic.net/sqlcipher/sqlcipher-api/index.html) và [chuyển đổi SQLite plaintext](https://www.zetetic.net/sqlcipher/encrypting-plaintext-databases/).
