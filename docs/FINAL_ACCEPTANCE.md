# Biên bản nghiệm thu SecureChat Lite

## Day 12 · 12/12/2026

| Phạm vi | Quyết định | Căn cứ |
| --- | --- | --- |
| A. Phát triển cục bộ | **GO** | Baseline Day 11 và preflight gói Day 12 PASS. |
| B. VPS staging dữ liệu giả | **GO** | Kernel mới, SSH, tự khởi động, firewall, HTTPS/WSS, ClamAV, timer và tính toàn vẹn dữ liệu đã xác minh sau reboot. |
| C. VPS staging dữ liệu thật | **NO-GO** | Cần nghiệm thu hạ tầng, quyết định về E2EE và antivirus, diễn tập recovery và phê duyệt riêng cho dữ liệu thật. |
| D. Nhân viên sử dụng chính thức | **NO-GO** | Cần nghiệm thu vận hành, xử lý các điều kiện bảo mật và chủ dự án duyệt riêng. |

**Trạng thái VPS.** Staging đang hoạt động tại `https://151.246.214.55/`. Reboot được duyệt hoàn tất lúc 10:57 ngày 12/12/2026 giờ Bangkok. Kernel `7.0.0-48-generic` đang chạy. Đăng nhập SSH hậu reboot, tự khởi động dịch vụ, UFW, TLS/WSS, scanner, hai timer, chat đã mã hóa và SHA-256 tệp đều đạt. [Báo cáo triển khai](DAY12_DEPLOYMENT_REPORT.md)

| Nhóm ca cần nghiệm thu bằng dữ liệu giả | VPS |
| --- | --- |
| Admin và Member đăng nhập/đăng xuất, tạo/khóa tài khoản, thu hồi phiên | PASS |
| Chat cá nhân/nhóm, phân quyền thành viên, WebSocket realtime | PASS |
| Upload, download, SHA-256, preview ảnh, nội dung tệp mã hóa, chặn tải trái phép | PASS |
| ClamAV, chữ ký, EICAR vô hại và hành vi khi scanner lỗi | PASS với `422` khi gặp EICAR và `503` khi scanner dừng |
| Backup DB/tệp, khóa riêng, restore cách ly, thu hồi phiên, reconciliation và upload gián đoạn | PASS, gồm kiểm SHA-256 hai tệp, thu hồi 16 phiên và 6/6 ca lifecycle trên Linux |
| Restart backend, HTTPS/WSS, CSP và layout mobile | PASS với Chrome desktop và Edge mô phỏng 390 × 844. Điện thoại thật chờ xác minh |
| Tải có giới hạn, 16 Member, 32 tin, 512 lượt giao dự kiến, HTTP p95, CPU/RAM/đĩa và lỗi | PASS, 512/512, 0 lỗi, HTTP p95 788,4 ms. [Số liệu tài nguyên](DAY12_DEPLOYMENT_REPORT.md) |

Baseline Day 11 có 151/151 backend, 6/6 vòng đời tệp, 14/14 ca độc lập, TypeScript, build, Chrome/Edge và backup mã hóa/restore PASS. Kiểm soát gốc gồm 149 PASS, 0 FAIL, 15 BLOCKED và 3 NOT TESTED. E2EE còn mở. Tiến trình backend được cấp quyền có thể giải mã dữ liệu. [Day 11](security/DAY11_FINAL_FIX_REPORT.md) · [Bảo mật Day 12](security/FINAL_SECURITY_REPORT.md)

Day 12 chạy lại 157/157 ca backend và vòng đời tệp cùng 14/14 ca độc lập trên source giải nén cách ly. Sau kiểm thử VPS, **151 PASS, 0 FAIL, 13 BLOCKED, 3 NOT TESTED** trong 167 kiểm soát gốc. [Retest](security/SECURITY_RETEST_RESULTS.md)

Test01 và Test02 là hai tài khoản Member giả được dùng lại, giữ hội thoại cá nhân và tệp mẫu. Admin01 là tài khoản quản trị staging riêng. Cả ba thuộc nhóm `Staging Day 12 - Test01, Test02, Admin01`. Tài khoản được bàn giao bằng hộp thoại Windows riêng, mở dưới cùng tài khoản Windows đã nhận tệp DPAPI.

```powershell
powershell.exe -NoProfile -STA -File "$env:LOCALAPPDATA\SecureChat-Lite\Day12-Manual\Open-Day12Login.ps1"
```

Chọn `Test01 - Member` và `Test02 - Member` để thử chat realtime giữa các thiết bị. Chọn `Admin01 - Administrator` để mở trang Quản trị tài khoản. Các thao tác tạo, sửa, khóa, mở khóa và đặt lại mật khẩu đã được kiểm với một tài khoản Member giả riêng. Điện thoại thật vẫn chờ người dùng xác nhận. [Rủi ro còn lại](security/RESIDUAL_RISKS.md)

## Kết quả lịch sử Day 7

### Trạng thái triển khai lúc Day 7

| Hạng mục | Kết quả |
| --- | --- |
| URL người dùng | Chưa có. URL kiểm thử `http://127.0.0.1:5186` chỉ hoạt động trong lượt chạy cách ly và đã dừng sau kiểm thử. |
| Frontend | `tsc --noEmit` và Vite production build pass. Artifact ở `apps/web/dist`. |
| Backend | Chạy Uvicorn một worker trên loopback khi thử. Bộ 119 test có sẵn pass. Sau thay đổi production, suite pass 123/123, gồm bốn ca cấu hình mới và bài kiểm tra cookie production cập nhật. |
| Cấu hình production | Chấp nhận SQLite dạng tệp và giữ lựa chọn PostgreSQL qua psycopg. Bắt buộc origin HTTPS chính xác, kiểm tra cookie `Secure`, `HttpOnly`, `SameSite=Lax`, HSTS, tắt OpenAPI công khai và Origin WebSocket qua ASGI TestClient. |
| Migration và storage | Bản sao SQLite nâng `0005` → `0006`. `alembic check` không phát hiện lệch schema. SHA-256 DB mặc định giữ nguyên. Dữ liệu thử và uploads nằm trong `.verification/day7`. Dự kiến trên VPS dùng `/var/lib/securechat-lite/securechat.sqlite3` và `/var/lib/securechat-lite/uploads`. |
| Source | Rà phần xác thực, giới hạn Day 6, backup, cấu hình và entrypoint deploy. Workspace có nhánh `main` chưa có commit hoặc remote. Chưa đối chiếu được với một commit phát hành trên VPS. |

### Kết quả nghiệm thu cục bộ Day 7

| # | Kịch bản | Kết quả |
| --- | --- | --- |
| 1 | Admin đăng nhập, tạo tài khoản | PASS trong Chrome. Admin tạo hai Member qua giao diện. |
| 2 | Member đăng nhập riêng | PASS với ba phiên độc lập trong Chrome và Microsoft Edge. |
| 3 | Chat cá nhân realtime | PASS giữa Admin và Member. |
| 4 | Tạo nhóm và chat nhóm | PASS với cả ba tài khoản. |
| 5 | Gửi ảnh, PDF, Word, Excel và ZIP | PASS, thử thêm Word và Excel định dạng cũ. |
| 6 | Xem trước ảnh và tải tệp | PASS. Tệp tải về được đối chiếu SHA-256. |
| 7 | Chưa đọc và đang nhập | PASS trên giao diện. |
| 8 | Giữ lịch sử qua restart | PASS. Backend giữ dữ liệu và tệp sau restart. |
| 9 | Tự reconnect WebSocket | PASS qua proxy preview cục bộ. |
| 10 | Khóa và mở khóa | PASS. Tài khoản bị khóa mất phiên và đăng nhập bị từ chối. Sau mở khóa đăng nhập được. |
| 11 | Thu hồi phiên và thiết bị | PASS với hai phiên trình duyệt độc lập của cùng Member. |
| 12 | Chặn truy cập trái phép vào nhóm và tệp | PASS. Member bị gỡ khỏi nhóm bị từ chối ở giao diện, lịch sử, metadata và download. Tài khoản còn quyền vẫn tải được. |
| 13 | Giới hạn đăng nhập sai | PASS. Sau năm lần sai, lần tiếp theo nhận `429` cùng `Retry-After` và giao diện hiện thông báo. |
| 14 | Light/Dark | PASS khi chuyển theme. |
| 15 | Giao diện mobile | PASS ở màn hình mô phỏng 390 × 844 trong Chrome và Edge. Cần lặp lại trên điện thoại thật qua HTTPS. |
| 16 | Backup/restore | PASS qua CLI với 7 tệp, 58.255 byte, SHA-256 khớp, 18 phiên trong dữ liệu mẫu bị thu hồi và schema bản phục hồi khớp. |
| 17 | Tải đồng thời | PASS cục bộ với một worker, SQLite và 16 Member. Xác nhận 32 tin lưu và 512 lượt nhận WebSocket. Hai đợt gửi mất 3,69 giây; p95 của HTTP gửi tin là 1,39 giây. |

Kết quả chi tiết cục bộ nằm trong `.verification/day7/backend-final.xml` và `.verification/day7/acceptance-local.log`. Các dòng proxy `ECONNREFUSED` xuất hiện trong lúc backend được chủ động dừng để kiểm tra reconnect. Lượt nghiệm thu kết thúc với mã `0`.

### Điều kiện còn thiếu lúc Day 7

- Cần hostname hoặc IP VPS, cổng và user SSH, dấu vân tay host đã xác minh, cùng phương thức truy cập đã cấu hình an toàn. Cần quyền đọc kiểm kê và quyền giới hạn để tạo user, thư mục, unit SecureChat và cấu hình riêng trong reverse proxy hiện có. Không gửi khóa riêng hoặc mật khẩu vào cuộc trò chuyện.
- Cần hostname hoặc IP tạm dành cho SecureChat và cơ chế cấp/gia hạn chứng chỉ tin cậy. Chưa xác minh OS, tài nguyên, cổng, dịch vụ hiện có, quy tắc proxy, tự khởi động sau reboot, hoặc TLS/WSS trên VPS. Chưa nghiệm thu trên máy khác mạng, điện thoại thật hoặc tải thực tế của VPS.
- E2EE và antivirus chưa triển khai. Đọc [hướng dẫn vận hành](OPERATIONS.md) về quyền lưu trữ, sao lưu mã hóa và các giới hạn hiện tại.

Sau khi có quyền truy cập và chứng chỉ phù hợp, dùng [hướng dẫn triển khai](DEPLOYMENT.md) để thực hiện kiểm kê chỉ đọc, triển khai riêng SecureChat, rồi lặp lại các ca thiết yếu qua HTTPS/WSS trước khi đánh dấu MVP READY.
