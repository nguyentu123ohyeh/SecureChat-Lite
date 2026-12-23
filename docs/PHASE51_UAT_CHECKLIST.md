# Phase 5.1 — UAT bổ sung

Chạy trên staging frontend 254b751 bằng dữ liệu tổng hợp. Lấy mật khẩu Member từ kho DPAPI cục bộ đã cập nhật. Không yêu cầu lặp lại các ca đã PASS và không dùng tài liệu thật.

| ID | Thiết bị và thao tác | Mong đợi | Trạng thái |
| --- | --- | --- | --- |
| A017, A040 | Trên iPhone và Android, gửi tin A rồi gõ tin B có dấu trong lúc mạng chậm. Quay lại danh sách và quay lại chat. | Tin B giữ nguyên nội dung. Tin A chỉ xuất hiện một lần. Danh sách hiện Bản nháp trong khi còn chữ chưa gửi. | **NOT TESTED** máy thật. |
| A096 | Chuyển Wi‑Fi sang dữ liệu di động trong khi peer gửi tin tổng hợp. | PWA tự nối lại, tin mới đủ và không trùng, draft giữ nguyên. | **NOT TESTED** chuyển mạng thật. |
| Thiết bị/app lock | Làm mới PWA, vào Cài đặt, kiểm thiết bị hiện tại, thu hồi một phiên thử riêng và thử tự khóa theo cấu hình đang dùng. | Phiên đã thu hồi không còn truy cập; auto-lock và thông báo tuân theo thiết lập. | **NOT TESTED** PWA thật. Backend device/OTP PASS lab. |
| Avatar nhóm/phòng ban | Người có quyền đổi ảnh tổng hợp rồi xem lại trên thiết bị thứ hai. Thử thao tác từ Member ngoài quyền bằng UI bình thường. | Đồng bộ ảnh và chỉ người có quyền mới thay được. | **NOT TESTED** thiết bị thật. API quyền và tổ chức đã PASS lab. |
| A112 | Chờ ứng viên E2EE có xác minh thiết bị, lịch sử, file và recovery. | Người nhận hợp lệ đọc được, phiên/thiết bị không hợp lệ bị từ chối và lỗi báo rõ. | **BLOCKED**. |

A021, A117, B016/B017 và A004 đã có bằng chứng browser lab, không yêu cầu test lại nếu không phát hiện thay đổi liên quan. Các ca nghiệm thu SQLCipher, artifact backup và quyền hệ điều hành do đội vận hành thực hiện ngoài checklist này.
