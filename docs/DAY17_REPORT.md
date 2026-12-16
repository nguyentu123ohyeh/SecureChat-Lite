# Day 17 · Ổn định SecureChat Lite

Ngày 16/12/2026 (UTC+7). **Day 17 đã triển khai staging. GO cho kiểm thử tổng hợp, chưa nghiệm thu đầy đủ. NO-GO production.** [Staging SecureChat Lite](https://151.246.214.55/).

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
| Tốc độ mở chat | Hai lượt đo qua staging đạt p50 126,8–138,8 ms và p95 184,2–197,3 ms, 20 mẫu mỗi lượt. p95 cao hơn 179 ms. Lượt chẩn đoán ghi phần lớn thời gian ở yêu cầu tải lịch sử. Thiếu baseline tương đương và số liệu điện thoại thật. |
| Phiên bản staging và HTTPS/WSS | PASS. Frontend và backend cùng `c889789f96c33f9fe1439453b9cb6f4d41c8605d`, schema `0010_advanced_messaging`. Tám tài nguyên công khai khớp SHA-256 với gói. API health OK và WSS trả pong. |
| Dữ liệu kiểm thử hiện tại | PASS. Ba tài khoản tổng hợp đăng nhập bằng mật khẩu cũ trong DPAPI, đúng vai trò. Kiểm tra 54 mục lịch sử của cặp test và SHA-256 của sáu tệp qua HTTPS. ACL quản trị, chat riêng và tải tài liệu ngoài quyền đạt. |
| SSH, NGINX và dịch vụ | PASS. UID 0 qua phiên SSH đã ghim khóa máy chủ. NGINX, SecureChat Lite, ClamAV và timer backup đều active sau chuyển release. |
| Backup, restore và bảo toàn dữ liệu VPS | PASS. Snapshot mã hóa `snapshot-20261216T094239Z` lúc 16:42:39 UTC+7, restore cách ly thành công. So sánh độc lập đủ 18 bảng SQLite, gồm 29 tài khoản, 27 hội thoại, 372 tin và 60 tệp. Cả 60 SHA-256 của bản mã khớp. Ba phiên chưa thu hồi được vô hiệu hóa theo chính sách restore. |
| Hồi quy qua URL staging | PASS Chrome/Edge. Hai phiên kiểm tra nhiều dòng qua WSS, chạm mention giữ focus, nhấn giữ mô phỏng, đổi ảnh và hoạt động nhóm, reconnect giữ bản nháp, SHA-256 tệp tải lên/tải xuống và chặn tải ẩn danh. |
| Mobile thật, native Web Push, badge, âm thanh và lifecycle PWA | BLOCKED. Chrome và Edge headless vẫn trả `AbortError` trên `c889789` ở bước đăng ký. VPS kết nối TLS thành công tới FCM/Apple. Chưa có kết quả iPhone và Android thật. |
| Giữ bản nháp khi hệ điều hành hủy tiến trình | Hạn chế đã biết. Bản nháp trong RAM bị mất khi tiến trình bị kết thúc. |
| 60 phút và 30 chu kỳ | PASS local trên đúng build `c889789`. 30/30 trong 3.600.005 ms. Xem [báo cáo hiệu suất](DAY17_PERFORMANCE_REPORT.md). |

Alembic xác nhận schema `0010_advanced_messaging`. Mật khẩu test được giữ nguyên. Nhóm `Day 17 - Kiem thu dien thoai` đã sẵn sàng cho ba tài khoản tổng hợp.

Đã giải nén gói và khởi động backend trên dữ liệu tổng hợp cách ly. `alembic check` xác nhận không có thao tác migration mới. `/api/release` trả đúng commit/schema, khớp manifest frontend, có `Cache-Control: no-store` và health OK. Bằng chứng trong `package-validation-c889789.log`.

Release hoạt động tại `/opt/securechat-lite/releases/day17-8ba98d8d0531`. Trạng thái rollback lần triển khai thành công lưu tại `/root/securechat-day17.Sk7bUVCG`. Lần thử trước đã tự rollback khi phép đối chiếu cũ tính cả hai tệp trạng thái tự sinh. Sau khi đổi release, nếu cần quay lại Day 16 thì giữ cơ sở dữ liệu tương thích đang hoạt động để bảo toàn dữ liệu tổng hợp phát sinh.

**Quyết định** · GO staging cho kiểm thử tổng hợp. Day 17 chưa đủ điều kiện nghiệm thu đầy đủ hoặc chuyển Day 18. Cần bằng chứng thực tế trên iPhone và Android cho bàn phím, cử chỉ cảm ứng, Push, âm thanh, badge, nâng cấp PWA và chuyển nền. Production NO-GO.

## Tài liệu và bằng chứng

- [Phân tích nguyên nhân](DAY17_ROOT_CAUSE_ANALYSIS.md), [hồi quy](DAY17_REGRESSION_REPORT.md) và [hiệu suất](DAY17_PERFORMANCE_REPORT.md).
- Checklist Word 83 ca độc lập tại `.verification/day17/DAY17_CHECKLIST.docx`. Log tổng hợp và ảnh E2E tại `.verification/day17/`.
- Gói local `.verification/day17/release-c889789f96c3-912396c0/securechat-day17.zip` xác minh 123 tệp, SHA-256 `8ba98d8d0531782903c4bea6e64c7ca57fec1cea82fc78a2596ee936c9452a23`. Bằng chứng build và kiểm thử nằm trong `gate-c889789.log`, `c889-edge.log`, `c889-up-day15.log` và `c889-up-day16.log`.
- Bằng chứng VPS và staging gồm `deploy-c889789.log`, `deployed-data-c889789.log`, `postflight-c889789.log`, `staging-after-c889789.log`, `staging-chrome-c889789.log` và `staging-msedge-c889789.log`.
- `scripts/Verify-Day17Release.ps1` tạo release từ commit đã xác minh. `git diff --stat 413170a..c889789` liệt kê toàn bộ thay đổi ứng dụng và kiểm thử.
- Báo cáo Day 12 giữ nguyên baseline bảo mật cũ. Day 17 chưa chạy lại toàn bộ 167 kiểm soát trên VPS.
