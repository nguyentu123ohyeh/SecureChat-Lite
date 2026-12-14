# Day 12 · Báo cáo bảo mật cuối

**12/12/2026 · Retest Day 12 trên staging dữ liệu giả.** Hai kiểm soát N05 và N07 chuyển sang PASS với chứng cứ TLS/WSS và scanner thực trên VPS. [Báo cáo triển khai](../DAY12_DEPLOYMENT_REPORT.md) · [Ma trận gốc](PENETRATION_TEST_REPORT.md) · [Retest](SECURITY_RETEST_RESULTS.md)

| Tổng kiểm soát | PASS | FAIL | BLOCKED | NOT TESTED |
| ---: | ---: | ---: | ---: | ---: |
| 167 | 151 | 0 | 13 | 3 |

- **B01–B10 BLOCKED** theo định nghĩa gốc. Bằng chứng phòng thủ hiện có bao gồm giới hạn đăng nhập, ranh giới proxy, vòng đời phiên, ACL, kiểm tra Origin/CORS, CSP, truy vấn tham số hóa, validation tệp và kiểm soát giữa commit và phát WebSocket. Bằng chứng này được ghi theo từng ID. [Rủi ro còn lại](RESIDUAL_RISKS.md)
- **N03 PASS** với 6/6 ca vòng đời upload trên Linux và kiểm kê kho live không phát hiện tệp thiếu, orphan hoặc pending. [Phục hồi tệp](ATTACHMENT_RECOVERY.md)
- **N05 và N07 PASS**. Đã xác minh chứng chỉ IP tin cậy, gia hạn mô phỏng, CSP, cookie an toàn, WSS `101`, Origin bị từ chối, scanner Unix socket, chữ ký mới, upload sạch, EICAR và fail-closed. [Báo cáo triển khai](../DAY12_DEPLOYMENT_REPORT.md)
- **N04, N06 và N08 BLOCKED** ở phần mã hóa volume nhà cung cấp, điện thoại thật, retention, khóa recovery ngoài VPS và quy trình cảnh báo. Quyền Linux, desktop/mobile mô phỏng và restore đã có bằng chứng riêng. [Rủi ro](RESIDUAL_RISKS.md)
- **N01, N02, N09 NOT TESTED** theo định nghĩa gốc. Tải chức năng giới hạn đạt 16 Member, 32 tin và 512 lượt giao với 0 lỗi. [Retest](SECURITY_RETEST_RESULTS.md)
- **E2EE OPEN.** Ứng dụng mã hóa nội dung tin nhắn và tệp lưu trữ bằng khóa máy chủ. Tiến trình backend được cấp quyền có thể giải mã nội dung. Kho backup mã hóa cần khóa backup riêng và quy trình khôi phục khóa đã diễn tập. [Đánh giá E2EE](E2EE_ASSESSMENT.md) · [Quản lý khóa](KEY_MANAGEMENT.md)

Sau reboot, kernel đã cập nhật, phiên SSH mới xác thực, các dịch vụ/timer tự khởi động, UFW giữ nguyên chính sách, WSS và scanner hoạt động. Cơ sở dữ liệu giữ tin nhắn được mã hóa, tệp cũ tải với SHA-256 khớp và tệp mới đi qua scanner. [Báo cáo triển khai](../DAY12_DEPLOYMENT_REPORT.md)

Local và staging dữ liệu giả **GO**. Staging dữ liệu thật và nhân viên sử dụng đều **NO-GO**. [Biên bản nghiệm thu](../FINAL_ACCEPTANCE.md)
