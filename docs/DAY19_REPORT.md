# Day 19 · Nghiệm thu cuối và sẵn sàng production

Ngày 17/12/2026 (UTC+7). [Staging](https://151.246.214.55/) trả release `6936e6e502be504868878d41ff76d2ba9721d466`, schema `0011_notification_controls`. Baseline Git trước công việc là `ec55172`, khớp `origin/main` tại lần kiểm tra đầu.

**NO-GO production.** Staging tiếp tục phục vụ kiểm thử tổng hợp. Các điểm chặn gồm E2EE, lỗi khi thử 100 phiên, p95 trên ngưỡng, bộ công cụ triển khai, cảnh báo và phục hồi toàn VPS.

| Phạm vi | Trạng thái | Kết quả |
| --- | --- | --- |
| Kết quả Day 18 | PASS | 191/191 backend, 23/23 thủ công theo xác nhận người dùng, gồm badge 18-16. |
| E2EE | FAIL | AES-GCM và TLS/WSS có trong thiết kế. Backend có quyền giải mã tin nhắn và tài liệu. |
| Kiểm soát bảo mật | PASS có phạm vi | Hồi quy ACL, origin, khóa/thu hồi và mã hóa. Kiểm lại HTTPS/WSS, tài khoản, lịch sử, tệp và bảo vệ hạ tầng trên staging. |
| Dependency | FAIL gói công cụ | OSV gắn advisory với pip `25.1.1`. Cần chốt toolchain đã vá và kiểm lại trước production. |
| Tải cách ly | PASS 10/25/50. FAIL 100 | 100 có lỗi SQLite khóa ghi và HTTP 500. Không suy ra sức chứa VPS từ Windows. |
| Soak | Đang chạy, chưa nghiệm thu | 50 tài khoản trong 10 nhóm, thời lượng yêu cầu 120 phút. |
| Hiệu suất | FAIL ngưỡng 179 ms | Hai lượt HTTPS staging mở chat p95 306,8 và 193,7 ms. p99 368,5 và 319,6 ms. |
| Dịch vụ, backup và restore | PASS phạm vi ứng dụng | TLS 1.3, WSS, NGINX, UFW, ClamAV, logrotate và timer. Backup mới 911 ms, restore cách ly 796 ms, 29 tài khoản, 496 tin và SHA-256 toàn bộ 66 tệp được kiểm tra. Archive vận hành mã hóa 94 mục qua xác thực. |
| Restart và rollback | PASS lab, reboot staging BLOCKED | Restart và rollback trên dữ liệu tổng hợp đã đọc lại tin và tệp. Reboot cần khung bảo trì được duyệt. |
| Cảnh báo và phục hồi ngoài VPS | BLOCKED | Chưa có bằng chứng cảnh báo đến người trực và khôi phục trên máy thay thế với escrow ngoài VPS. |
| Candidate production | PASS tạo gói | 75 tệp ứng dụng và frontend production đã được chuẩn bị để review. Chưa phát hành. |

Các ca staging chỉ đọc hoặc đi qua quy trình synthetic đã được cấp phép. Staging giữ nguyên release và chưa mở production.

## Hồ sơ bàn giao

- [Kiểm toán bảo mật](FINAL_SECURITY_AUDIT.md) · [Kiểm thử tải](FINAL_LOAD_TEST_REPORT.md) · [Sẵn sàng production](PRODUCTION_READINESS_REPORT.md).
- [Triển khai](PRODUCTION_DEPLOYMENT_GUIDE.md) · [Phục hồi](DISASTER_RECOVERY_GUIDE.md).
- [Quản trị](ADMIN_GUIDE.docx) · [Người dùng](USER_GUIDE.docx) · [Checklist chốt nghiệm thu](FINAL_ACCEPTANCE_CHECKLIST.docx).
