# Day 17 · Ổn định SecureChat Lite

Ngày 16/12/2026 (UTC+7). **Day 17 chưa nghiệm thu. NO-GO production.** Release Day 17 đã đóng gói là `c889789f96c33f9fe1439453b9cb6f4d41c8605d`.

## Những thay đổi đã kiểm thử

- Sửa ô soạn nhiều dòng và tránh xử lý Enter như lệnh gửi khi IME đang ghép chữ. Giữ focus khi chọn mention bằng chạm, giới hạn chiều cao ô soạn và dùng Visual Viewport khi bàn phím mở.
- Cải thiện cử chỉ nhấn giữ và giữ bản nháp theo hội thoại trong RAM. Bản nháp còn khi PWA chỉ chạy nền. Nếu hệ điều hành kết thúc tiến trình, bản nháp trong RAM sẽ mất.
- Tải lại cùng ảnh đại diện nhóm tạo đúng một sự kiện. Hội thoại đang mở có thể điều hướng tới hoạt động mới. Thông báo mời nhóm đi qua kênh Push theo quyền người nhận.
- Bổ sung chẩn đoán phiên bản, quyền Push, trạng thái worker và subscription. Service worker kiểm tra phiên bản khi quay lại ứng dụng, hoãn tải lại khi Day 17 còn bản nháp hoặc thao tác gửi, và ưu tiên mở deep link trong cửa sổ đang chạy.
- Giảm gọi lại giới hạn tệp khi đổi hội thoại trên cùng trang. Backend giữ chính sách xác thực, mã hóa, giới hạn và quyền truy cập.

## Nghiệm thu và triển khai

| Phạm vi | Trạng thái |
| --- | --- |
| Backend local | PASS 186/186, gồm các ca Day 17 và thu hồi Push HTTP 410. |
| Trình duyệt Windows local | Chrome và Edge vượt E2E, nâng cấp từ Day 15/16 và rollback local. |
| Tốc độ local | Xem p50/p95 và điều kiện đo trong báo cáo hiệu suất. Số liệu trên VPS và điện thoại thật còn BLOCKED. |
| HTTPS/WSS hiện tại | PASS trên Day 16. Tài nguyên công khai trùng build Day 16, API health OK và WSS trả pong. |
| Dữ liệu kiểm thử hiện tại | Ba tài khoản tổng hợp đăng nhập được qua DPAPI, đúng vai trò. Kiểm tra 54 mục lịch sử của cặp test và SHA-256 của sáu tệp. ACL quản trị, truy cập chat riêng và tải tài liệu ngoài quyền hoạt động. |
| SSH và phát hành Day 17 | Phiên đã xác thực root trong lần đầu. Sau gián đoạn, socket từ chối kết nối. Chờ mở lại để triển khai gói đã sửa. |
| Backup trước triển khai, restore và rollback VPS | Lần đầu thực hiện thành công backup mã hóa và restore cách ly. Đối chiếu xác nhận 29 tài khoản, 27 hội thoại, 372 tin và các hàng tài liệu. Guard cũ rollback vì tính cả hai tệp trạng thái tự sinh. Kiểm tra độc lập xác nhận 60/60 tệp và SHA-256 khớp. Đã sửa guard để phân loại đúng loại tệp và vẫn chặn mọi sai khác dữ liệu. |
| Mobile thật, native Web Push, badge, âm thanh và lifecycle PWA | BLOCKED. Chưa có kết quả iPhone và Android thật của Day 17. |
| Giữ bản nháp khi hệ điều hành hủy tiến trình | Hạn chế đã biết. Bản nháp trong RAM bị mất khi tiến trình bị kết thúc. |
| 60 phút và 30 chu kỳ | PASS local trên đúng build `c889789`. 30/30 trong 3.600.005 ms. Xem [báo cáo hiệu suất](DAY17_PERFORMANCE_REPORT.md). |

Không có migration mới. Schema release là `0010_advanced_messaging`. Quy trình restore staging sẽ thu hồi phiên cũ theo chính sách backup. Mật khẩu test đã được giữ nguyên. Chỉ dùng dữ liệu tổng hợp.

Đã giải nén gói và khởi động backend trên dữ liệu tổng hợp cách ly. `alembic check` xác nhận không có thao tác migration mới. `/api/release` trả đúng commit/schema, khớp manifest frontend, có `Cache-Control: no-store` và health OK. Bằng chứng trong `package-validation-c889789.log`.

Nếu cần rollback ngay trong lần cài đặt, installer sẽ phục hồi config và symlink cũ. Nếu đã cho phép ghi thử nghiệm sau khi cài đặt thành công, quay về code Day 16 trên cơ sở dữ liệu vừa xác minh tương thích để giữ dữ liệu mới. Chỉ chuyển về snapshot cũ sau khi đã kiểm kê các ghi phát sinh và có quyết định bảo toàn dữ liệu phù hợp.

**Quyết định** · Staging Day 16 hiện truy cập được. Day 17 chưa đủ điều kiện nghiệm thu hoặc chuyển Day 18. Production NO-GO. Cần SSH để hoàn thành backup/restore, đối chiếu release phía VPS và kiểm thử lại sau deploy. Cần thiết bị thật để xác nhận các ca P0 còn mở.

## Tài liệu và bằng chứng

- [Phân tích nguyên nhân](DAY17_ROOT_CAUSE_ANALYSIS.md), [hồi quy](DAY17_REGRESSION_REPORT.md) và [hiệu suất](DAY17_PERFORMANCE_REPORT.md).
- Checklist Word 83 ca độc lập tại `.verification/day17/DAY17_CHECKLIST.docx`. Log tổng hợp và ảnh E2E tại `.verification/day17/`.
- Gói local `.verification/day17/release-c889789f96c3-912396c0/securechat-day17.zip` xác minh 123 tệp, SHA-256 `8ba98d8d0531782903c4bea6e64c7ca57fec1cea82fc78a2596ee936c9452a23`. Bằng chứng build và kiểm thử nằm trong `gate-c889789.log`, `c889-edge.log`, `c889-up-day15.log` và `c889-up-day16.log`.
- `scripts/Verify-Day17Release.ps1` tạo release từ commit đã xác minh. `git diff --stat 413170a..c889789` liệt kê toàn bộ thay đổi ứng dụng và kiểm thử.
- Báo cáo Day 12 giữ nguyên baseline bảo mật cũ. Day 17 chưa chạy lại toàn bộ 167 kiểm soát trên VPS.
