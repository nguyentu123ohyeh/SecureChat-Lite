# Day 20 · Hardening và nghiệm thu

Ngày 19/12/2026 (UTC+7). Baseline local và `origin/main` ban đầu trùng `6f62b67c10857f4232b772d29cb4cb021ffa24e8`. Archive checkpoint SHA-256 `24aa99c93ae067bfbd67af0c7a1ffb61344ce8584c48d63b1242729a7bc9c460` lưu cục bộ. Thay đổi có sẵn trong `docs/DAY13_REPORT.md` nằm ngoài phạm vi.

**NO-GO production.** Phạm vi tải chốt 50 người dùng đồng thời với SQLite. Các patch ứng dụng nằm trong candidate cách ly, staging tiếp tục trả bản `6936e6e`.

| Hạng mục | Kết quả |
| --- | --- |
| Truy vấn lịch sử reply | PASS hồi quy quyền đọc và tối đa 8 truy vấn trên fixture. |
| SQLite 50 người | PASS tải ngắn trên `NullPool`, đối chứng gặp lỗi khi đọc đồng thời. |
| Shutdown runner | PASS 3/3 chu kỳ 50 người với CPython 3.14.11 và ca hủy task đồng cấp. Lượt 120 phút xem báo cáo soak. |
| Backup, restore và rollback | PASS dữ liệu tổng hợp trong lab. Linux Day 20, reboot và cảnh báo thực tế còn cần xác minh. |
| E2EE | FAIL hiện trạng, BLOCKED build binding hiện tại. Chưa có migration hoặc kiểm thử E2EE trên staging. |
| Hiệu suất | FAIL trên staging. 1/5 lượt p95 dưới 179 ms. Candidate đạt hồi quy truy vấn trong lab. |
| Hồi quy | Backend 193/193 PASS, gồm ca kiểm nội dung DB/WAL/SHM/backup sau sửa fixture. Chrome và Edge PASS hồi quy Day 18. WebKit PASS luồng chung desktop/mobile mô phỏng. Build frontend và kiểm worker đạt. Ca thiết bị thật liên quan giữ NOT TESTED. |

[Sổ nguyên nhân](DAY20_ROOT_CAUSE_REPORT.md) · [Bảo mật](DAY20_SECURITY_REPORT.md) · [E2EE](DAY20_E2EE_IMPLEMENTATION_REPORT.md) · [Hiệu suất](DAY20_PERFORMANCE_REPORT.md) · [Soak](DAY20_SOAK_REPORT.md) · [Phục hồi](DAY20_RECOVERY_REPORT.md) · [Checklist Word](DAY20_CHECKLIST.docx)
