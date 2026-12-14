# Thiết kế mã hóa để review trước Day 9

**SC-03 vẫn OPEN về plaintext.** Day 8 xử lý DACL. Nội dung SQLite và bundle hiện vẫn đọc được bởi danh tính có quyền. Không chạy migration mã hóa trong Day 8.

| Lớp | Phạm vi | Giới hạn |
| --- | --- | --- |
| Mã hóa tại nơi lưu trữ | Volume có mã hóa nếu hạ tầng sẵn có và backup được mã hóa cho các recipient phục hồi đã duyệt | Khi volume mở hoặc khóa backup được cấp, danh tính có quyền vẫn đọc được dữ liệu. |
| Mã hóa cấp ứng dụng | Tin nhắn và nội dung tệp nằm dưới dạng ciphertext trong DB/kho. FastAPI giải mã sau ACL để phục vụ giao diện | Backend giữ khả năng giải mã và telemetry vẫn phải tránh plaintext. Metadata, kích thước, thời điểm và thành viên cần mô hình lộ lọt riêng. |
| E2EE | Chỉ thiết bị được phép nắm khóa nội dung. Server chuyển và lưu ciphertext | Đòi hỏi giao thức phân phối khóa, xác minh thiết bị, quản lý nhóm, danh sách thu hồi và phục hồi từ client. |

## Phương án mã hóa cấp ứng dụng

- **Tin nhắn.** Dùng AEAD đã có trong thư viện `cryptography` như `AESGCM`, với key ID, version thuật toán và nonce được quản lý theo hướng dẫn thư viện. Associated data ràng buộc dữ liệu với ID tin nhắn và hội thoại bất biến cùng phiên bản định dạng. Các đường lịch sử, last-message, idempotency và WebSocket giải mã qua cùng biên sau ACL. Không lặp nonce trên cùng khóa. Chốt cơ chế lưu và rotation trong review thiết kế. [cryptography AEAD](https://cryptography.io/en/latest/hazmat/primitives/aead/)
- **Tệp.** Dùng API mã hóa luồng có xác thực đã được triển khai bởi thư viện như libsodium `secretstream`, qua binding được review. Xác minh từng phần và dấu kết thúc, ràng buộc với attachment ID, kiểm tra checksum ciphertext và dọn staging khi lỗi. Kiểm định định dạng và antivirus thực hiện trước công bố. Bản preview được giải mã trong stream đã cấp quyền. Đánh giá riêng metadata tên, MIME và SHA-256 plaintext vì có thể lộ nội dung suy đoán. [libsodium secretstream](https://doc.libsodium.org/secret-key_cryptography/secretstream)
- **Backup.** Giữ logic snapshot/manifest hiện có bên trong một bundle được mã hóa và xác thực bằng công cụ/định dạng được review như age. Backup định danh khóa phục hồi riêng, và xác thực nguồn phát hành bằng chữ ký hoặc kho có quyền ghi bất biến. Giới hạn plaintext tạm vào staging riêng với quyền chặt, không ghi ra thư mục chung và không log khóa. Kiểm `integrity_check`, `foreign_key_check`, checksum, schema và revoke session trong restore thử. [age](https://github.com/FiloSottile/age)

## Quản lý khóa, migration và recovery

1. Tách khóa live và khóa backup/restore. Lưu khóa trong cơ chế credential của hệ điều hành hoặc kho offline do chủ dự án kiểm soát, ngoài repo, bundle và log. Chỉ truyền qua file descriptor hoặc tệp runtime có ACL hạn chế. Không tái sử dụng khóa Argon2id hay token cookie làm khóa mã hóa.
2. Chuẩn bị key ID hoạt động và key ID chỉ đọc cho giai đoạn luân chuyển. Ghi dữ liệu mới bằng khóa hiện hành. Đọc bản mã cũ theo key ID. Luân chuyển bằng batch có checkpoint, xác minh dữ liệu rồi mới ngừng dùng khóa cũ. Giữ bản sao khóa phục hồi trước khi thu hồi khóa còn phục vụ bản lưu.
3. Migration chỉ thực hiện sau khi review. Chụp snapshot cách ly, chạy Alembic thêm trường phiên bản và bản mã, chuyển từng batch có thể tiếp tục, kiểm báo cáo số lượng, đối chiếu quyền lịch sử và checksum. Ghi blob mới trước đổi tham chiếu. Không ghi đè bản gốc trong lần thử. Chốt kế hoạch xử lý SQLite pages, WAL, tệp staging và bundle plaintext cũ theo retention đã duyệt. Schema migration tự nó không xóa dấu vết plaintext.
4. Diễn tập lỗi giữa batch, sai/mất khóa, bản sao hỏng, restore khóa cũ và rotation đang dở. Điều kiện đóng SC-03 gồm DB và bundle chứa dữ liệu thử không đọc được nếu thiếu khóa, mà restore bằng đúng khóa vẫn giữ dữ liệu và ACL. Dừng phát hành khi recovery chưa được chứng minh.

## Khả năng E2EE

Matrix Rust SDK và vodozemac là ứng viên để đánh giá. vodozemac triển khai Olm/Megolm và có audit công khai độc lập của Least Authority cho phiên bản được đánh giá. Audit thư viện không bao phủ tích hợp SecureChat. Python/FastAPI có thể tiếp tục là transport, nhưng React cần hỗ trợ khóa theo thiết bị, xác minh danh tính, chuyển/rotation khóa nhóm khi rời hoặc bị xóa, backup khóa phía client và mã hóa tệp. Định danh session và mô hình sự kiện hiện tại chưa cung cấp các bảo đảm đó. Cần PoC tích hợp có review giao thức và UX trước khi quyết định giữ transport hiện tại hay dùng giao thức Matrix hoàn chỉnh. Nếu E2EE là yêu cầu bắt buộc, phương án mã hóa máy chủ chỉ là lớp bổ sung và yêu cầu E2EE vẫn OPEN. [Matrix SDK](https://matrix-org.github.io/matrix-rust-sdk/) · [Audit công khai](https://matrix.org/blog/2022/05/16/independent-public-audit-of-vodozemac-a-native-rust-reference-implementation-of-matrix-end-to-end-encryption/)
