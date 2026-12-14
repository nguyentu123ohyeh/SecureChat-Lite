# Báo cáo mã hóa và bảo vệ dữ liệu Day 9

Day 9 triển khai mã hóa cấp ứng dụng cho nội dung tin nhắn trực tiếp/nhóm và tệp. Backup dùng khóa riêng. Trên bản mã hóa đã kiểm chứng, P08 chuyển từ FAIL sang PASS. SQLite mặc định giữ nguyên SHA-256 và vẫn ở trạng thái legacy. [Kết quả retest](SECURITY_RETEST_RESULTS.md)

## Kiến trúc và quyết định an toàn

- Tin nhắn dùng PyNaCl/libsodium XChaCha20-Poly1305, nonce ngẫu nhiên 192 bit và định dạng có version/key ID. AAD gắn bản mã với ID tin nhắn và hội thoại. UI, lịch sử, last-message, idempotency và realtime chỉ nhận nội dung sau quyền hiện có. Backend từ chối plaintext trên đường đọc.
- Tệp và archive dùng libsodium `secretstream` với khung có xác thực và dấu kết thúc. Upload được phân tích MIME/chữ ký và giữ byte tạm trong bộ nhớ trong giới hạn hiện có. Blob ghi xuống staging đã mã hóa. Khi download/preview, xác minh đầy đủ trước khi gửi rồi giải mã stream sau ACL. Tin/tệp hỏng trả lỗi chung, dữ liệu đang truyền tuân theo biên HTTP Day 8. [PyNaCl](https://pynacl.readthedocs.io/en/latest/) · [libsodium secretstream](https://doc.libsodium.org/secret-key_cryptography/secretstream)
- Keyring nạp từ tệp private. Lần cấp mới và luân chuyển phải chủ động và dùng đường dẫn riêng. Định dạng backup xác thực bằng khóa tách biệt. Boot, restore và HTTP có lỗi chung phù hợp với khóa thiếu/sai hoặc hỏng bản mã. [Quản lý khóa](KEY_MANAGEMENT.md)
- Metadata như tài khoản, vai trò, thành viên, timestamps, tên tệp, MIME, kích thước, SHA-256 plaintext của tệp, khóa lưu trữ ngẫu nhiên và trạng thái đã đọc tiếp tục nằm trong SQLite. Archive mã hóa toàn bộ snapshot nên cũng che metadata của phần đã đóng gói. Truy cập runtime qua backend vẫn đi qua auth và authorization cũ.
- Đổi khóa ghi mà giữ khóa cũ tránh mất khả năng đọc lịch sử. Copy legacy là nguồn phục hồi và chỉ đọc. SQLite thay thế được tạo lại để giảm dấu vết ở free pages. Dữ liệu backup legacy và thiết bị SSD không có bảo đảm xóa an toàn. [Migration và rollback](ENCRYPTION_MIGRATION.md)

## Kiểm chứng

- `pytest` backend bao gồm 132 test đã có và 6 ca mới về DB/WAL/SHM, blob/backup, khóa thiếu/sai và rotation, thay đổi/truncation bản mã, lỗi restore và migration bị gián đoạn. Chạy riêng 14 test bảo mật độc lập.
- TypeScript và Vite production build pass. Chrome và Edge pass với route chat, quyền nhóm, file/preview, restart, phiên, CSP, theme và giao diện mobile mô phỏng. CLI phục hồi 7 tệp, 58.255 byte, checksum đầy đủ và thu hồi phiên trong đích. [Backup và restore](ENCRYPTED_BACKUP_RESTORE.md)
- Bản sao DB mặc định nâng `0005` → `0006`, rồi chuyển offline. `alembic check`, SQLite integrity và khóa ngoại pass. Bộ synthetic lịch sử riêng xác minh tài khoản, chat cá nhân/nhóm, quyền và tệp sau di chuyển, lỗi trước công bố vẫn giữ nguồn, và lần thử lại thành công. Day 9 giữ schema hiện có.

## Phạm vi thay đổi

- Backend `core/config.py`, `core/keyring.py`, `core/encryption.py`, `main.py`, `services/chat.py`, `services/attachments.py`, `services/storage.py`, `services/upload_form.py`, `api/attachments.py`, `backup.py`, `encrypt_legacy.py` và requirements.
- Test `tests/conftest.py`, `test_encryption.py`, `test_attachments.py`, `test_groups.py`, `test_security.py`. Kịch bản và bằng chứng mới ở `.verification/day9/`, tách khỏi dữ liệu mặc định.
- Cấu hình và tài liệu `.env.example`, `.gitignore`, README, kiến trúc, triển khai/vận hành và tám tài liệu bàn giao bảo mật Day 9. Giao diện giữ nguyên thiết kế.

## Điều kiện còn chờ

Ảnh hưởng bộ nhớ upload mặc định tối đa khoảng 300 MiB plaintext payload đồng thời trước overhead khi cả 4 slot nhận 3 tệp 25 MiB. Điều chỉnh slot theo tài nguyên khi triển khai. Bộ nhớ và swap của hệ điều hành vẫn thuộc mô hình bảo vệ máy chủ. Live DB/attachments phụ thuộc quyền thư mục, backup và recovery khóa. Tính sẵn sàng của VPS, TLS/WSS và quyền Linux chưa được nghiệm thu. Antivirus và E2EE chưa triển khai. [Đánh giá E2EE](E2EE_ASSESSMENT.md) · [Antivirus](ANTIVIRUS_PLAN.md)
