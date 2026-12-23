# Phase 5 — Checklist nghiệm thu bổ sung

Dùng hai tài khoản tổng hợp, nhóm tổng hợp và ứng dụng staging sau khi có thông báo đúng bản Phase 5. Bản staging hiện tại chưa chứa thay đổi. Mỗi lần ghi commit frontend, loại thiết bị, OS, trình duyệt, chế độ PWA, bước lỗi và kết quả.

| ID | Thao tác | Kết quả mong đợi | Trạng thái |
| --- | --- | --- | --- |
| A017 | Hai thiết bị mở cùng chat. Gửi tin A rồi gõ ngay tin B có dấu tiếng Việt khi mạng chậm. Nếu xuất hiện Gửi lại, bấm một lần rồi gửi B. | B giữ đủ ký tự và dấu; người nhận chỉ thấy A và B mỗi tin một lần. | **NOT TESTED** iPhone Android thật. |
| A040 | Gõ nhưng chưa gửi, quay lại danh sách, reload PWA, vào chat. Xóa bản nháp và quay lại danh sách. | Có nhãn «Bản nháp», không hiện nội dung trong danh sách, vào lại có chữ đã gõ. Xóa xong nhãn biến mất. | **NOT TESTED** PWA thật. |
| A021 | Một người gõ trong cuộc chat, người kia nhìn chỉ báo. Chờ vài giây hoặc rời ô nhập. | Thiết bị còn lại thấy trạng thái khi gõ; chỉ báo biến mất khi kết thúc. | **NOT TESTED** nếu lỗi chỉ xuất hiện trên thiết bị thật. |
| A096 | Mở chat, gõ dở, chuyển Wi‑Fi sang dữ liệu di động. Thiết bị kia gửi ba tin tổng hợp. Quay lại PWA và kiểm tra. | Tự reconnect, đủ tin theo thứ tự, bản nháp còn, không cần F5, không thấy bản trùng. | **NOT TESTED** iPhone Android thật. |
| A112 | Chờ phiên bản hội thoại E2EE chính thức và bộ ca riêng cho hai thiết bị đã xác minh, thu hồi, đổi epoch, tệp và recovery. | Thiết bị hợp lệ đọc được theo chính sách; trạng thái khóa không hợp lệ có thông báo rõ và từ chối gửi. | **BLOCKED** tích hợp. |

Các ca A004, A117, B011, B016/B017 đã có bằng chứng lab. Ca avatar, phân quyền và dialog chỉ cần mở lại khi thay đổi liên quan hoặc khi tester gặp lỗi xác định được.
