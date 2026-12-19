# Day 20 · Phục hồi và vận hành

Ứng viên với `NullPool` đã chạy lại luồng phục hồi tổng hợp Windows. Khởi động lại và đọc đúng tin/tệp 4.253,74 ms, backup 2.021,92 ms, restore có đăng nhập lại và kiểm SHA-256 6.379,28 ms, rollback bản sao sang Day 17 và đọc lại 9.572,67 ms. Phiên cũ của bản restore bị thu hồi theo thiết kế. Đây là phép đo ứng dụng trong lab.

Staging trả `6936e6e502be504868878d41ff76d2ba9721d466` và schema `0011_notification_controls` qua TLS 1.3 tin cậy. WSS xác thực trả pong, chứng chỉ hết hạn ngày 25/12 lúc 22:11:17 (UTC+7). SSH dùng khóa host đã ghim. Ngày 19/12, snapshot tự động `snapshot-20261219T020003Z` restore cách ly trong **1.098 ms**, xác nhận 29 tài khoản, 497 tin, 66 tệp đạt kiểm SHA-256 và 82.184.556 byte. SQL integrity và khóa ngoại đạt. Unit cách ly với cùng chính sách Restart phục hồi health trong **4.293 ms** sau SIGKILL, đúng một lần restart. Release staging phục vụ vẫn được xác minh sau thử. [Bằng chứng VPS](evidence/day20/staging-ops.json)

| Ca | Trạng thái |
| --- | --- |
| HTTPS, WSS xác thực và release | PASS Day 20 |
| Backup/restore Linux và kiểm tệp | PASS trên snapshot tự động Day 20 |
| NGINX, ClamAV, UFW, timer, quyền file, CPU/RAM/đĩa và logrotate | PASS kiểm cấu hình và trạng thái Day 20. ClamAV PONG, cơ sở chữ ký hiện diện, backend chỉ lắng nghe loopback. |
| Dừng đột ngột và tự khởi động lại | PASS trên unit Linux cách ly, tách khỏi staging |
| Phục hồi trên máy thay thế | BLOCKED môi trường và escrow |
| Cảnh báo backend, NGINX, WSS, DB, CPU, RAM, đĩa, backup và SSL | PASS probe dương/âm và tách UID. BLOCKED giao Telegram tới quản trị viên. [Cấu hình Telegram](DAY20_TELEGRAM_ALERTS.md) |
| Reboot VPS | BLOCKED phê duyệt khung giờ và kiểm lại snapshot trước reboot |

Trình tự hậu kiểm, điều kiện rollback và cách bảo toàn ghi mới ở [Cẩm nang phục hồi](DISASTER_RECOVERY_GUIDE.md).

Lần kiểm phiên bản NGINX đầu tiên qua wrapper SSH làm mất cờ báo phiên bản. Tiến trình NGINX bổ sung bị từ chối bind các cổng đang do NGINX live giữ rồi thoát. Đã kiểm lại bằng script SSH qua stdin, xác nhận NGINX 1.28.3 và dịch vụ đang active. Thử HTTP/2 sau đó dùng cổng loopback riêng.
