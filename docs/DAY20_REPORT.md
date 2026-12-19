# Day 20 · Hardening và nghiệm thu

Ngày 19/12/2026 (UTC+7). Baseline local và `origin/main` ban đầu trùng `6f62b67c10857f4232b772d29cb4cb021ffa24e8`. Archive checkpoint SHA-256 `24aa99c93ae067bfbd67af0c7a1ffb61344ce8584c48d63b1242729a7bc9c460` lưu cục bộ. Thay đổi có sẵn trong `docs/DAY13_REPORT.md` nằm ngoài phạm vi.

**NO-GO production.** Phạm vi tải chốt 50 người dùng đồng thời với SQLite. Các patch ứng dụng nằm trong candidate cách ly, staging tiếp tục trả bản `6936e6e`.

| Hạng mục | Kết quả |
| --- | --- |
| Truy vấn lịch sử reply | PASS hồi quy quyền đọc và tối đa 8 truy vấn trên fixture. |
| SQLite 50 người | PASS tải ngắn trên `NullPool`, đối chứng gặp lỗi khi đọc đồng thời. |
| Shutdown runner | PASS 3/3 chu kỳ ngắn 50 người, ca hủy task đồng cấp và kết thúc soak. |
| Soak 120 phút candidate | PASS với 7.200,194 giây, 552 vòng và SQLite toàn vẹn. [Bằng chứng 120 phút](evidence/day20/soak-120m-20261219.json). |
| Backup, restore và rollback | PASS lab và restore Linux ngày 19/12. Unit Linux cách ly restart đúng một lần sau SIGKILL. Reboot VPS và khôi phục trên máy thay thế còn BLOCKED. |
| Telegram | PASS probe dương/âm và phân tách quyền. BLOCKED gửi đến quản trị viên vì cần bot/chat đã cấu hình và xác nhận nhận tin. [Hướng dẫn Telegram](DAY20_TELEGRAM_ALERTS.md). |
| E2EE | FAIL hiện trạng, BLOCKED build binding hiện tại. PASS cổng định dạng tệp trong lab, chưa có quét mã độc đã xác minh trên thiết bị. Không thay đổi ClamAV legacy. |
| Hiệu suất | FAIL trên staging. 1/5 lượt p95 dưới 179 ms. Candidate đạt hồi quy truy vấn trong lab. |
| Hồi quy | Backend **194/194 PASS** trên mã cuối, gồm ca kiểm nội dung DB/WAL/SHM/backup và SQLite URI development. Chrome và Edge PASS hồi quy Day 18. WebKit PASS luồng chung desktop/mobile mô phỏng. Build frontend và kiểm worker đạt. Ca thiết bị thật liên quan giữ NOT TESTED. |

Soak dùng archive bất biến `dbea52b`. Sau khi cố định archive, bản Git thêm một điều kiện chỉ áp `NullPool` khi URL SQLite dạng tệp không có query, nhằm giữ SQLite URI development. Cấu hình production SQLite yêu cầu URL tệp không query nên dùng cùng nhánh đã soak. Bộ hồi quy cuối chạy trên `39964b4`, gồm ca tương thích mới.

[Sổ nguyên nhân](DAY20_ROOT_CAUSE_REPORT.md) · [Bảo mật](DAY20_SECURITY_REPORT.md) · [E2EE](DAY20_E2EE_IMPLEMENTATION_REPORT.md) · [Hiệu suất](DAY20_PERFORMANCE_REPORT.md) · [Soak](DAY20_SOAK_REPORT.md) · [Phục hồi](DAY20_RECOVERY_REPORT.md) · [Checklist Word](DAY20_CHECKLIST.docx)
