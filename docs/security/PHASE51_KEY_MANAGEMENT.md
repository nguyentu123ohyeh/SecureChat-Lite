# Phase 5.1 — Quản lý khóa

- **PASS lab.** Key SQLCipher 32 byte nạp từ file riêng tư, tách với keyring dữ liệu bản ghi và khóa backup. Backup từ chối dùng chung key material. Linux kiểm mode key file và từ chối quyền group/other. Tiến trình giữ key trong bộ nhớ vận hành. Bật cơ chế làm sạch bộ nhớ của SQLCipher và dùng memory cho tệp tạm SQLite. Windows lab dùng thư mục synthetic riêng, ACL sản xuất Windows chưa được xem xét.
- **PASS staging.** Hai tài khoản UAT được cấp mật khẩu riêng và ghi vào DPAPI CurrentUser. Trình đọc runner không in lại đầu vào credential. Hạ hard core limit của backend đang chạy và cấu hình persistent cho backend/backup.
- **BLOCKED staging SQLCipher.** Cần nghiệm thu cấp key riêng qua credential của hai unit, escrow bản recovery và lịch retention chung với archive format 2. Những bản backup SQLCipher đã tạo vẫn cần key DB tương ứng, ngoài khóa archive và keyring dữ liệu. Kiểm restore với khóa đời cũ trước khi thu hồi hoặc rotate.
- **BLOCKED E2EE.** Khóa ký thiết bị và state MLS có chức năng riêng. Relay lab chỉ giữ public key và ciphertext. Recovery key, phân phối khóa có xác minh ngoài băng và state bền vững theo thiết bị vẫn là điều kiện trước khi bật E2EE thật.

Giữ các bản rollback và snapshot dưới cùng phạm vi quyền backup. Việc khôi phục quyền truy cập tài khoản và việc khôi phục nội dung E2EE cần được nghiệm thu riêng. Không dùng khóa của server làm recovery bí mật của thiết bị.
