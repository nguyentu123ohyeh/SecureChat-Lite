# Day 20 · Phục hồi và vận hành

Ứng viên với `NullPool` đã chạy lại luồng phục hồi tổng hợp Windows. Khởi động lại và đọc đúng tin/tệp 4.253,74 ms, backup 2.021,92 ms, restore có đăng nhập lại và kiểm SHA-256 6.379,28 ms, rollback bản sao sang Day 17 và đọc lại 9.572,67 ms. Phiên cũ của bản restore bị thu hồi theo thiết kế. Đây là phép đo ứng dụng trong lab.

Staging trả `6936e6e502be504868878d41ff76d2ba9721d466` và schema `0011_notification_controls` qua TLS 1.3 tin cậy. WSS xác thực trả pong, chứng chỉ hết hạn ngày 25/12 lúc 22:11:17 (UTC+7). Lần xác minh qua SSH ngày 18/12 đã restore snapshot tự động trên Linux trong 814 ms, đủ 29 tài khoản, 497 tin, 66 tệp và toàn vẹn SQL. SSH xác thực Day 20 chưa có tại thời điểm kiểm tra. [Bằng chứng kiểm tra bên ngoài](evidence/day20/staging-external.json)

| Ca | Trạng thái |
| --- | --- |
| HTTPS, WSS xác thực và release | PASS Day 20 |
| Backup/restore Linux và kiểm tệp | PASS bằng chứng Day 19. Day 20 chờ SSH |
| Kiểm mới NGINX, ClamAV, UFW, timer, quyền file, CPU/RAM/đĩa và logrotate | BLOCKED kiểm từ VPS cho tới khi có SSH |
| Dừng đột ngột và tự khởi động lại trên VPS | BLOCKED vì cần cửa sổ bảo trì hoặc host cách ly |
| Phục hồi trên máy thay thế | BLOCKED môi trường và escrow |
| Cảnh báo backend, NGINX, DB, CPU, RAM, đĩa, backup và SSL | BLOCKED kênh nhận và người vận hành xác nhận |
| Reboot VPS | BLOCKED phê duyệt khung giờ và kiểm lại snapshot trước reboot |

Trình tự hậu kiểm, điều kiện rollback và cách bảo toàn ghi mới ở [Cẩm nang phục hồi](DISASTER_RECOVERY_GUIDE.md).
