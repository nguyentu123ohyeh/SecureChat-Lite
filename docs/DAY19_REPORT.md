# Day 19 · Nghiệm thu cuối và sẵn sàng production

Ngày 17/12/2026 (UTC+7). [Staging](https://151.246.214.55/) trả release `6936e6e502be504868878d41ff76d2ba9721d466`, schema `0011_notification_controls`. Baseline Git trước công việc là `ec55172`, khớp `origin/main` tại lần kiểm tra đầu.

**NO-GO production.** Staging tiếp tục phục vụ kiểm thử tổng hợp. Các điểm chặn gồm E2EE, lỗi khi thử 100 phiên, p95 trên ngưỡng, bộ công cụ triển khai, cảnh báo và phục hồi toàn VPS.

| Phạm vi | Trạng thái | Kết quả |
| --- | --- | --- |
| Kết quả Day 18 | PASS | 191/191 backend, 23/23 thủ công theo xác nhận người dùng, gồm badge 18-16. |
| E2EE | FAIL | Backend có quyền giải mã tin nhắn và tài liệu dùng XChaCha20-Poly1305. Bản nháp dùng AES-GCM với khóa gắn phiên. [Đánh giá và lộ trình E2EE](E2EE_ARCHITECTURE_REVIEW.md). |
| Kiểm soát bảo mật | PASS có phạm vi | Hồi quy ACL, origin, khóa/thu hồi và mã hóa. Kiểm lại HTTPS/WSS, tài khoản, lịch sử, tệp và bảo vệ hạ tầng trên staging. |
| Dependency | FAIL hiện trạng. PASS candidate cách ly | OSV gắn advisory với pip `25.1.1`. pip `26.3.1` và wheel lock đã cài offline có kiểm checksum trên Ubuntu trong venv cách ly, `pip check` đạt. |
| Tải cách ly | PASS 10/25/50. FAIL 100 | 100 có lỗi SQLite khóa ghi và HTTP 500. Không suy ra sức chứa VPS từ Windows. |
| Soak 120 phút | **INCOMPLETE** | Dừng theo yêu cầu lúc 17:43 (UTC+7). Mốc cuối xác nhận 42 phút 54 giây và 201 vòng với 50 người dùng trong 10 nhóm cách ly. Đã lưu 85 mẫu tài nguyên. |
| Hiệu suất | FAIL ngưỡng 179 ms | Hai lượt HTTPS staging mở chat p95 306,8 và 193,7 ms. p99 368,5 và 319,6 ms. |
| Dịch vụ, backup và restore | PASS phạm vi ứng dụng | TLS 1.3, WSS, NGINX, UFW, ClamAV, logrotate và timer. Backup mới 911 ms, restore cách ly 796 ms, 29 tài khoản, 496 tin và SHA-256 toàn bộ 66 tệp được kiểm tra. Archive vận hành mã hóa 94 mục qua xác thực. |
| Restart và rollback | PASS lab, reboot staging BLOCKED | Restart và rollback trên dữ liệu tổng hợp đã đọc lại tin và tệp. Reboot cần khung bảo trì được duyệt. |
| Cảnh báo và phục hồi ngoài VPS | BLOCKED | Chưa có bằng chứng cảnh báo đến người trực và khôi phục trên máy thay thế với escrow ngoài VPS. |
| Candidate production | PASS tạo gói | 75 tệp ứng dụng và frontend production đã được chuẩn bị để review. Chưa phát hành. |

Các ca staging chỉ đọc hoặc đi qua quy trình synthetic đã được cấp phép. Staging giữ nguyên release và chưa mở production.

## Tiếp tục Day 19

1. Dùng lại kết quả Day 18 đã xác nhận, tải ngắn, audit bảo mật, smoke staging, backup/restore ứng dụng, restart và rollback lab. Mở lại các ca đã đạt khi có thay đổi liên quan hoặc cần xác minh bản sửa.
2. Quy trình đã dùng cho lượt soak 7.200 giây được lưu ở [hướng dẫn kiểm thử tải](FINAL_LOAD_TEST_REPORT.md#chạy-lại-soak). Lượt ngày 18/12 đủ thời lượng và đạt kiểm tra tải, còn lỗi khi đóng runner. Giữ riêng checkpoint 42 phút 54 giây của ngày 17/12.
3. Chốt số người dùng đồng thời cần hỗ trợ và xác minh trên máy cách ly có tài nguyên tương đương VPS. Khoanh vùng p95 vượt 179 ms và xử lý giới hạn SQLite nếu 100 người dùng thuộc mục tiêu.
4. Chốt yêu cầu E2EE và xử lý advisory của công cụ cài đặt hiện tại. Diễn tập cảnh báo đến người trực, khôi phục trên máy thay thế và escrow ngoài VPS.
5. Kiểm tra reboot staging khi có khung bảo trì được phê duyệt. Giữ release hiện tại và quyết định **NO-GO production** đến khi đủ bằng chứng nghiệm thu.

[Bằng chứng soak đã lọc để lưu trong Git](evidence/day19/soak-partial.json). Log gốc và tệp SHA-256 lưu trên máy Windows ở `.verification/day19/soak-stopped-20261217-1743/`. Hồ sơ Git chứa mốc kiểm thử và số liệu đo. Nhật ký thô, traceback và dữ liệu thử vẫn lưu cục bộ.

## Cập nhật 18/12/2026 (UTC+7)

Checkpoint `617dab31d51618fe580ea0da0ba5dfd7149dc099` trùng `origin/main` khi tiếp tục. Các ca Day 18 đã nghiệm thu giữ nguyên. Staging tiếp tục chạy `6936e6e` với schema `0011_notification_controls`.

| Hạng mục | Trạng thái | Bằng chứng |
| --- | --- | --- |
| Soak mới | **PASS tải và DB. FAIL đóng runner sạch** | 7.200,001 giây liên tục, 554 vòng, 50 người dùng trong 10 nhóm tổng hợp trên Windows loopback. 5.540 lượt gửi, 22.160 mẫu nhận, 27 đợt reconnect và 81 tệp. Đếm DB khớp và kiểm toàn vẹn đạt. Có 50 callback `WinError 10054` trong log kết thúc runner. [Bằng chứng soak 18/12](evidence/day19/soak-120m-20261218.json). |
| Tải SQLite | FAIL trên bản hiện tại. PASS tải ngắn trong lab | Đối chứng 100 gặp HTTP 500 do khóa ghi. WAL đơn lẻ vẫn gặp timeout. WAL, hàng đợi gửi và `NullPool` hoàn thành các mức 10/25/50/100 trong hai biến thể lab. Candidate kết hợp chạy thêm 100 người dùng trong 5 phút, toàn vẹn DB đạt. [Báo cáo SQLite](DAY19_SQLITE_AND_PERFORMANCE.md). |
| Hiệu suất | FAIL mục tiêu duy trì. PASS tối ưu truy vấn trong lab | Lượt chẩn đoán mới p95 167,6 ms. Hai lượt trước 306,8 và 193,7 ms. Cùng yêu cầu lịch sử đo p95 7,88 ms ở backend loopback và 64,08 ms từ Windows qua HTTPS. Candidate gom preview reply giảm từ 87 còn 8 câu SQL/trang trong fixture, qua 193 ca backend. |
| E2EE | FAIL hiện trạng, NOT TESTED đề án | Backend giải mã được tin và tệp. Đề án MLS và migration bảo toàn dữ liệu đã được ghi. [Đánh giá E2EE](E2EE_ARCHITECTURE_REVIEW.md). |
| VPS và restore | PASS trong phạm vi đo | SSH xác thực, HTTPS/WSS, NGINX, ClamAV PONG, UFW, backend loopback và timer hoạt động. Restore bản backup tự động 814 ms, 29 tài khoản, 497 tin, 66 tệp, toàn vẹn SQL và hash đạt. |
| Khởi động tự động và reboot | PASS cấu hình, BLOCKED reboot | Service `enabled`, đang chạy, chính sách `Restart=on-failure`. Mốc boot VPS trước mốc khởi chạy release hiện tại. Chưa có phê duyệt khung bảo trì cụ thể. |
| Bàn giao | PASS tài liệu | Cập nhật hướng dẫn quản trị, phục hồi và triển khai. Checklist Word chỉ giữ ca có người xác minh. Hướng dẫn người dùng tiếp tục áp dụng cho giao diện staging hiện tại. |
| Hồi quy candidate | PASS trong lab | Backend 193/193. Chrome viewport PC và mobile qua các ca liên quan, gồm auth, reply, chat nhóm, offline/reconnect, nháp mã hóa và gửi idempotent. Trình duyệt bật khôi phục phiên vẫn có thể giữ phiên, phù hợp giới hạn đã ghi nhận. |

**NO-GO production.** Chưa đủ bằng chứng cho tải mục tiêu trên máy tương đương VPS, p95 ổn định, chính sách E2EE, công cụ cài đặt tại đích, cảnh báo và diễn tập phục hồi ngoài VPS. Không reboot hoặc triển khai production trong đợt này.

## Hồ sơ bàn giao

- [Kiểm toán bảo mật](FINAL_SECURITY_AUDIT.md) · [Kiểm thử tải](FINAL_LOAD_TEST_REPORT.md) · [Sẵn sàng production](PRODUCTION_READINESS_REPORT.md).
- [Triển khai](PRODUCTION_DEPLOYMENT_GUIDE.md) · [Phục hồi](DISASTER_RECOVERY_GUIDE.md).
- [Quản trị](ADMIN_GUIDE.docx) · [Người dùng](USER_GUIDE.docx) · [Checklist chốt nghiệm thu](FINAL_ACCEPTANCE_CHECKLIST.docx).
