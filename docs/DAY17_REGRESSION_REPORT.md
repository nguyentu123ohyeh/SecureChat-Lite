# Day 17 · Báo cáo kiểm thử hồi quy

| Ca | Kết quả | Bằng chứng và phạm vi |
| --- | --- | --- |
| Nhập nhiều dòng | PASS local | Day 16 làm mất dòng thứ hai. Day 17 giữ hai dòng trong `day13-e2e.mjs`. |
| Composition và chọn mention | PASS local | Enter trong composition không chọn tên, Enter sau composition chọn đúng tên. Tap và giữ focus được kiểm tra trong Chromium mô phỏng. |
| Bàn phím, chiều cao vùng nhìn, xoay máy và các IME | BLOCKED thiết bị thật | Chromium mô phỏng cách đổi chiều cao. Còn thiếu bàn phím gốc Safari và Android, tiếng Việt/Anh/Trung và xoay vật lý. |
| Nhấn giữ và click phải | PASS local | Pointer touch mô phỏng và menu chuột phải. Menu hệ điều hành trong PWA thật còn BLOCKED. |
| Bản nháp khi đổi hội thoại | PASS local | Soạn trong nhóm, mở chat riêng rồi quay lại. |
| Mất mạng, chuyển nền và resume | PASS local | 60 phút và 30/30 chu kỳ trên `c889789`, từng chu kỳ xác minh nhận một bản tin, giữ bản nháp và một WebSocket còn hoạt động. Wi-Fi, mạng di động và tiến trình iOS/Android thật còn BLOCKED. |
| Tạo nhóm | PASS local | `test_day17.py` thấy một hàng hệ thống, đúng tác giả và có thời gian. |
| Thêm thành viên | PASS local | Ca độc lập kiểm tra hàng “đã thêm” xuất hiện cho thành viên mới có quyền. |
| Thành viên tham gia từ lời mời | PASS local | API thêm thành viên mở quyền đọc đúng mốc membership. |
| Tự rời nhóm | PASS local | Hàng hoạt động có người rời là tác giả. Lịch sử trả về theo mốc quyền. |
| Xóa thành viên | PASS local | Hàng hoạt động được giữ cho thành viên còn quyền. |
| Đổi tên nhóm | PASS local | Một hàng đổi tên được đọc từ lịch sử. |
| Đổi ảnh đại diện | PASS local | Hai lần tải cùng ảnh tạo một hàng, trước sửa tạo hai. E2E hai phiên thấy ảnh mới, đúng một dòng hệ thống và nút nhảy tới hoạt động. |
| Ghim | PASS local | Một dòng hệ thống. Các bài Day 15/16 kiểm tra đồng bộ nhiều ghim và phân quyền. |
| Bỏ ghim | PASS local | Một dòng hệ thống, kiểm tra tách khỏi ghim. |
| Cấp quản trị nhóm | PASS local | Có một dòng cấp quyền. |
| Thu hồi quản trị nhóm | PASS local | Có một dòng thu hồi quyền riêng. |
| Giả mạo tin hệ thống | PASS local | API từ chối người dùng sửa nội dung trạng thái hệ thống. |
| Typing | PASS local | Backend kiểm tra đối tượng nhận theo membership. Trạng thái trên điện thoại còn BLOCKED. |
| Online/Offline | PASS local | Phiên hiện diện chỉ được trả sau khi bật tùy chọn chia sẻ. Trạng thái trên điện thoại còn BLOCKED. |
| Đã đọc | PASS local | Chỉ người gửi được đọc danh sách người đã xem. Trạng thái trên điện thoại còn BLOCKED. |
| Web Push thật, các loại tin và trạng thái OS | BLOCKED | Thiếu subscription và bằng chứng giao nhận từ thiết bị. Mock chỉ chứng minh payload riêng tư và kiểm tra đối tượng nhận. |
| Subscription hết hiệu lực, phản hồi HTTP 410 | PASS local mô phỏng | Backend xóa subscription, giữ log mã HTTP, không ghi địa chỉ endpoint hoặc nội dung tin. |
| Âm thanh, mute, badge, deep link Push | BLOCKED thiết bị thật | Có test logic và kiểm tra quyền API. Cần xác nhận bằng thông báo hệ điều hành. |
| PWA Day 15 → Day 17 | PASS local | Chrome và Edge tiếp tục dùng phiên hợp lệ, mở được lịch sử, kiểm tra cache worker và rollback. |
| PWA Day 16 → Day 17 | PASS local | Chrome và Edge cùng quy trình, chạy riêng từ build Day 16. |
| Hoãn cập nhật/rollback khi Day 17 có bản nháp | PASS local | Worker ở trạng thái waiting, bản nháp giữ nguyên, sau khi xóa bản nháp thì tải về đúng worker cũ. |
| Nâng cấp/rollback khi có hai cửa sổ đang mở | PASS local | Bản trước sửa mất chỉ báo ở cửa sổ thứ hai. Bản sửa giữ thông báo cần tải lại và bảo vệ bản nháp ở cửa sổ đó. |
| Phiên, quản trị và tài liệu | PASS local | Full backend, E2E Chrome/Edge, giữ phiên hợp lệ khi reload, Member bị chặn ở quản trị, ACL tài liệu và tin riêng. Chrome khôi phục phiên chỉ giữ cookie khi bật session restore và phiên còn hiệu lực. |
| Mã hóa, backup và restore cách ly local | PASS local | Hồi quy bảo toàn lịch sử, vai trò và tệp, thu hồi phiên khi restore, phát hiện tệp hỏng và sai khóa. |
| Staging hiện tại trước Day 17 | PASS baseline | Ba tài khoản DPAPI đúng vai trò và đăng nhập được, Member bị chặn API quản trị, Admin ngoài hội thoại bị từ chối, WSS trả pong, kiểm tra 54 mục lịch sử riêng và SHA-256 của sáu tệp. |
| Kiểm tra tính toàn vẹn trong installer | PASS local | Có đúng hai tệp trạng thái ở nguồn vẫn đạt. Năm ca lỗi xác nhận installer từ chối thiếu tệp, sai SHA-256, tệp lạ ở nguồn hoặc bản restore và thay đổi hàng dữ liệu. |
| Restore cách ly và rollback VPS | PASS lần thử đầu có giới hạn | Restore thành công và đối chiếu riêng 60 tệp đầy đủ. Guard cũ chặn hai tệp trạng thái tự sinh và VPS tự quay lại Day 16. |
| Staging Day 17 sau deploy | PASS | Tám tài nguyên khớp SHA-256, backend và frontend cùng `c889789`. WSS, phân quyền, tải tệp, ba tài khoản và các nhóm hồi quy Chrome/Edge trên URL staging đạt. |
| Backup mã hóa, restore và bảo toàn dữ liệu | PASS VPS | Snapshot mới, so sánh đủ 18 bảng SQLite và SHA-256 của cả 60 tệp mã hóa. Do chính sách restore, ba phiên chưa thu hồi đã được vô hiệu hóa. |

## Ma trận thiết bị

| Nền tảng | Trạng thái Day 17 |
| --- | --- |
| Chrome Windows | PASS E2E local headless. Native Push chưa được xác nhận. |
| Edge Windows | PASS E2E local headless. Native Push chưa được xác nhận. |
| Safari iPhone | BLOCKED thiết bị thật. |
| Safari PWA standalone iPhone | BLOCKED thiết bị thật và vòng đời hệ điều hành. |
| Chrome Android | BLOCKED thiết bị thật. |
| PWA standalone Android | BLOCKED thiết bị thật và vòng đời hệ điều hành. |

**Backend** · 186/186 PASS local. Tập trung Day 17 đạt 10/10. Báo cáo Day 12 giữ nguyên 151 PASS, 0 FAIL, 13 BLOCKED và 3 NOT TESTED trên 167 kiểm soát. Day 17 chưa có đợt audit đầy đủ trên VPS để cập nhật các số này.

**Bản đóng gói** · Giải nén và chạy backend của archive trong môi trường tổng hợp. `alembic check`, `/api/health` và đối chiếu commit frontend với endpoint `/api/release` đều PASS local. Log `package-validation-c889789.log`.

**Công cụ và tệp kết quả** · `apps/api/tests/test_day17.py`, `apps/web/tests/day13-e2e.mjs`, `day17-upgrade.mjs`, `scripts/run_day13_e2e.py`. Tệp log và ảnh tổng hợp lưu dưới `.verification/day17/`. `scripts/Verify-Day17Release.ps1` chạy backend, build theo SHA, E2E Chrome/Edge và hai đường nâng cấp trước khi đóng gói.
