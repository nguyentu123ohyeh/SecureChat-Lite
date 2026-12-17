# Day 18 · Ổn định SecureChat Lite

Ngày 17/12/2026 (UTC+7). Baseline Day 17 `c889789`. [Staging](https://151.246.214.55/) đang chạy frontend và backend `6936e6e502be504868878d41ff76d2ba9721d466`, schema `0011_notification_controls`.

**GO cho kiểm thử tổng hợp trên staging. Người dùng xác nhận 23/23 ca thủ công PASS. Quyết định production được đánh giá trong [Day 19](DAY19_REPORT.md).**

Ngày 17/12/2026, người dùng xác nhận hoàn thành cả 23 ca trong `DAY18_CHECKLIST.docx`, gồm ca **18-16** về badge. Các ghi chú “chưa nghiệm thu” trong bảng ghi lại trạng thái tại thời điểm triển khai trước khi nhận xác nhận này. Kết quả backend đã ghi là 191/191 PASS. Xác nhận thủ công do người dùng cung cấp, chưa có bản checklist chi tiết theo từng mẫu máy kèm thông báo.

## Đối chiếu phiếu kiểm thử thực tế

`DAY17_CHECKLIST(1).pdf` ghi nhận người kiểm thử nhận được Push tin riêng, tin nhóm, mention và lời mời nhóm. Phiếu ghi lỗi phát sinh khi nhấn giữ, khó tìm thao tác chia sẻ hiện diện, ghim có thông báo và mute. Thông báo chung khi khóa màn hình là hành vi đúng thiết kế cũ. Badge khi đọc trên máy khác và mở lại PWA sau khi tiến trình bị đóng có kết quả chưa đạt. Các mục đó là phạm vi sửa và kiểm thử Day 18.

| Mục | Nguyên nhân và thay đổi | Bằng chứng và trạng thái |
| --- | --- | --- |
| D17-15 · Nhấn giữ | Timer của ứng dụng và sự kiện menu gốc có thể cùng mở menu. Giới hạn nhận diện vào ngón chính, hủy khi cuộn hoặc con trỏ bị hủy, chặn menu phát sinh từ chạm. Giữ nút thao tác và chuột phải. | PASS tự động Chrome/Edge cho cuộn mô phỏng, menu, mention và khôi phục giao diện. **Chưa nghiệm thu thao tác iPhone/Android thật.** |
| D17-44 · Online | Tùy chọn nằm trong menu khi bấm tên hội thoại nên khó tìm. Đưa công tắc vào Thông tin hội thoại của chat cá nhân và thêm chỉ dẫn trong cài đặt. Quyền chia sẻ áp dụng riêng cho người đối thoại trong chat cá nhân. WebSocket báo thay đổi để máy bên kia đọc lại quyền. | PASS backend về mặc định ẩn, chỉ chia sẻ cho người được phép và từ chối truy cập ngoài hội thoại. **Chưa nghiệm thu hiển thị trên thiết bị thật.** |
| D17-51 · Ghim | Phiếu ghi chưa tìm thấy cách ghim kèm thông báo. Làm rõ hai lựa chọn khi ghim và phạm vi người nhận. Giới hạn trùng Push theo người ghim và tin để hai thao tác trên hai tin được xử lý riêng. | PASS backend cho ghim im lặng, yêu cầu thông báo và quyền quản trị nhóm. PASS staging về quyền truy cập. **Push ghim thực tế chưa nghiệm thu.** |
| D17-63 · Mute | Day 17 chỉ có tắt vô thời hạn và tùy chọn khó tìm. Đưa điều khiển vào Thông tin nhóm và Thông tin hội thoại. Thêm 1, 8, 24 giờ và đến khi bật lại. Server xét hạn khi giao sự kiện và khi chuẩn bị Push. | PASS API local và staging cho các kỳ hạn, đồng bộ bằng thiết lập server, chặn lấy nội dung thông báo khi mute. Chrome/Edge trên staging xác minh chọn kỳ hạn trong nhóm. **Giao nhận Push trên thiết bị thật chưa nghiệm thu.** |
| D17-64 · Nội dung Push | Day 17 dùng nội dung chung. Day 18 giữ chế độ này làm mặc định và cho phép chọn chỉ tên hoặc tên kèm đoạn tin. Push provider nhận ID và dữ liệu đếm. Service Worker chỉ lấy thông tin chi tiết qua API cùng origin, dùng phiên đăng nhập hiện tại và kiểm tra lại quyền, mute và cú pháp. | PASS API và mô phỏng worker cho mặc định riêng tư, từng chế độ và từ chối phiên hoặc người dùng trái quyền. **Màn hình khóa trên thiết bị thật chưa nghiệm thu.** |
| D17-67/68 · Badge | Worker cũ dùng số đếm trong payload cũ và đặt ít nhất 1. Day 18 lấy số chưa đọc hiện tại khi xử lý Push, xóa badge khi về 0 và đồng bộ lại khi ứng dụng trở về foreground. Hệ điều hành có thể đình chỉ cả tab và worker, khi đó thao tác đọc trên PC không tự đánh thức PWA. | PASS số đếm backend và mô phỏng worker, kể cả số 0 và phiên hết hạn. **Badge icon và cập nhật lúc PWA chạy nền trên iOS/Android chưa nghiệm thu.** |
| D17-77 · Khôi phục PWA | Bản nháp cũ chỉ nằm trong RAM. Bản nháp văn bản hiện lưu bằng AES-GCM trên thiết bị, dùng khóa lấy qua phiên HTTPS còn hiệu lực. Lưu cùng mã gửi idempotent trước khi gửi văn bản, dọn khi đăng xuất hoặc khi xác nhận mất quyền hội thoại. Trang offline tự thử mở lại khi có mạng. | PASS Chromium cho reload, bản mã trong lưu trữ, tái mở sau offline và tình huống server đã nhận tin nhưng phản hồi bị mất. **Hành vi khi OS kết thúc tiến trình trên điện thoại chưa nghiệm thu.** Cần cùng phiên còn hiệu lực để giải mã. Tệp đang chọn cần chọn lại sau khi dừng tiến trình. |

## Hiệu suất tải lịch sử

Truy vấn lịch sử đưa điều kiện hội thoại trực tiếp vào truy vấn và so sánh cursor theo cặp thời gian, ID để dùng chỉ mục hiện có. Kiểm tra thành viên, mốc quyền đọc, tin thu hồi, tin ẩn và giải mã được giữ trong luồng xử lý.

Hai lượt đo HTTPS staging trên cùng nhóm tổng hợp, Chrome Windows mô phỏng mobile 390×844, mỗi lượt 20 mẫu sau ba lượt làm nóng.

| Chỉ số | Day 17 p50/p95 | Day 18 p50/p95 |
| --- | --- | --- |
| Mở chat đến frame đầu có tin | 123,6 / 191,2 ms | 130,4 / 157,9 ms |
| Yêu cầu tải lịch sử | 95,1 / 145,0 ms | 110,5 / 138,2 ms |
| Sau khi lịch sử trả về đến frame | 8,5 / 17,8 ms | 6,1 / 7,7 ms |

**PASS p95 mục tiêu 179 ms trong phép đo này.** p50 yêu cầu lịch sử tăng 15,4 ms. Phép đo HTTPS gồm độ trễ mạng và thời gian xử lý, nên chưa xác định mức đóng góp riêng của từng phần. Số liệu điện thoại thật còn thiếu. Bằng chứng `perf-staging-before.log` và `perf-staging-after.log`.

## Triển khai và bảo toàn dữ liệu

- Backup mã hóa `snapshot-20261217T060724Z` lúc 13:07:24 UTC+7. Restore cách ly, kiểm tra SQLite integrity/foreign keys và `alembic check` đạt trước khi chuyển release. Migration thêm thời điểm hết mute và bảng tùy chọn hiển thị Push. Các tùy chọn mute vô thời hạn cũ giữ nguyên, tùy chọn Push mới mặc định chung.
- So sánh toàn bộ cột gốc của các bảng dữ liệu. Giữ 29 tài khoản, 34 hội thoại, 453 tin nhắn, 64 tệp và 110 bản ghi audit quản trị. SHA-256 của cả 64 tệp mã hóa khớp. Restore thu hồi 10 phiên chưa thu hồi theo chính sách; ba tài khoản test vẫn đăng nhập bằng mật khẩu cũ.
- Release đặt tại `/opt/securechat-lite/releases/day18-115b242862d9`. Hồ sơ rollback tại `/root/securechat-day18.RRaGpupS`. Installer giữ cấu hình, release và DB nguồn để tự quay lại khi thất bại trong cutover. Sau khi staging đã có lượt ghi mới, mọi rollback dữ liệu cần xử lý trên bản sao tương thích để giữ các ghi phát sinh.
- HTTPS/WSS và tám tài nguyên công khai khớp bản phát hành. NGINX, SecureChat Lite, ClamAV và trình cập nhật chữ ký hoạt động. Tệp chữ ký có sẵn, cấu hình bắt buộc quét tệp bật, tệp sạch tải lên/tải xuống giữ SHA-256 và tải ẩn danh bị từ chối. Firewall active, backend chỉ nghe trên loopback. Timer backup, tài nguyên và gia hạn chứng chỉ có lịch chạy.

## Kết quả kiểm thử và hạng mục chờ

- **PASS** 191/191 backend, Chrome/Edge local toàn bộ luồng E2E, nâng cấp và rollback Day 17 local, mô phỏng worker, Chrome/Edge qua staging và kiểm tra API Day 18 qua HTTPS. Gói phát hành chứa 130 tệp đã xác minh, SHA-256 `115b242862d980367d3e532e5d30ba4381e0e6f19833aea5943c59805ca826a4`.
- **FAIL đã xử lý trong vòng kiểm thử**. Ca kiểm soát cache cũ chặn tệp tái kết nối offline mới. Đã cập nhật danh sách cho phép đúng tệp tĩnh và bổ sung ca tự trở lại. Harness staging từng dùng sai encoding cho selector tiếng Việt; sau khi sửa, Chrome/Edge đều đạt. Bản chạy backend ban đầu gặp lỗi tương thích khi dùng mô hình tài khoản mới trên schema lịch sử. Chuyển tùy chọn Push sang bảng riêng và chạy lại đầy đủ đạt.
- **PASS theo xác nhận người dùng**. 23/23 ca kiểm thử thiết bị trong checklist, gồm ca 18-16. Checklist Word tại `.verification/day18/DAY18_CHECKLIST.docx`.

Bằng chứng lưu dưới `.verification/day18/`, gồm `backend-final.log`, `final-chrome.log`, `final-msedge.log`, `worker.log`, `deploy.log`, `staging-read.log`, `staging-api.log`, `staging-chrome.log`, `staging-msedge.log` và `service-controls.log`.
