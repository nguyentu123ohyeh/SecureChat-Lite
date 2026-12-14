# Báo cáo bảo mật Day 6

Kiểm tra ngày 10/12/2026 trên SecureChat Lite, trong workspace `D:\SecureChat-Lite`. Kiểm thử HTTP, WebSocket, Chrome và backup/restore dùng tài khoản và dữ liệu thử nghiệm. Database mặc định chỉ được đọc để tạo bản sao và đối chiếu SHA-256.

## Phát hiện và thay đổi

| Mức | Phát hiện trước khi gia cố | Thay đổi Day 6 |
| --- | --- | --- |
| Cao | Đăng nhập thiếu ngân sách thử theo tài khoản và nguồn. Quá nhiều lần xác minh Argon2id đồng thời cũng có thể làm cạn tài nguyên. | Migration `0006_login_throttle` lưu bộ đếm theo tên đăng nhập đã chuẩn hóa và địa chỉ nguồn. Mặc định 5 lượt sai hoặc đang xử lý theo tên, 60 lượt theo nguồn trong 300 giây và 4 xác minh đồng thời trên mỗi tiến trình. Hết ngân sách trả `429` kèm `Retry-After`. |
| Trung bình | Giới hạn kích thước JSON trước đó chưa bao phủ API xác thực và quản trị. Giới hạn dung lượng tệp chưa khống chế số upload đồng thời và thời gian nhận. | Áp dụng trần JSON 64 KiB cho xác thực và quản trị. Mặc định tối đa 4 upload đồng thời trên mỗi worker và 300 giây nhận multipart. Khi hết thời hạn, dọn dữ liệu tạm và trả `408`. |
| Trung bình | Chưa có trần WebSocket theo tài khoản. | Giới hạn 8 socket trên mỗi tài khoản và worker, kể cả kết nối đang mở. Chỉ chấp nhận đúng một `Origin` đã cấu hình. |
| Trung bình | Kiểm tra nguồn ghi trước đó còn thiếu đối chiếu tín hiệu trình duyệt khi thiếu `Origin`. | Từ chối `Origin` ngoài danh sách, `null` hoặc trùng lặp. Kiểm tra `Sec-Fetch-Site` và `Referer` khi thiếu `Origin`. Giữ cookie host-only, `HttpOnly`, `SameSite=Lax`, `Secure` trong production. Thêm header bảo vệ phản hồi API và HSTS ở cấu hình production. |
| Trung bình | Chưa có quy trình đã kiểm chứng để phục hồi SQLite cùng tệp đính kèm và tránh làm sống lại phiên đã sao lưu. | CLI dùng SQLite Online Backup API, kiểm tra integrity, khóa ngoại, SHA-256 và kích thước tệp. Restore tạo thư mục mới và thu hồi phiên trong bản phục hồi. [SQLite Online Backup API](https://sqlite.org/backup.html) |
| Trung bình, công cụ phát triển | Quét phát hiện hai advisory trong `pip` 26.1.1 của `.venv`. | Nâng riêng `.venv` của dự án lên `pip` 26.3. Quét lại 42 gói Python đã cài, 32 gói Python từ bộ requirements production được resolve trên Windows và dependency npm. Cả ba lượt ghi nhận 0 advisory. [GHSA-wf93-45jw-7689](https://github.com/advisories/GHSA-wf93-45jw-7689) và [GHSA-qwm4-qh6w-59xr](https://github.com/advisories/GHSA-qwm4-qh6w-59xr) |

Trong các ca đã chạy, kiểm tra quyền từ chối Member gọi API Admin, người ngoài truy cập hội thoại hoặc tệp, Member thực hiện thao tác của Owner, và người đã rời hoặc bị xóa tiếp tục lấy lịch sử hay sự kiện nhóm. Phiên hết hạn, bị thu hồi, đăng xuất hoặc thuộc tài khoản bị khóa mất quyền ở API. WebSocket kiểm tra quyền khi reconnect và trước khi phát sự kiện. Socket cũ đang rảnh được phát hiện trong chu kỳ kiểm tra 3 giây.

## Tiếp tục từ trạng thái gián đoạn

- Rà lại 15 tệp. Backend gồm `models/account.py`, `migrations/versions/0006_login_throttle.py`, `core/config.py`, `services/auth.py`, `services/login_throttle.py`, `api/auth.py`, `api/chat_limits.py`, `main.py`, `services/upload_form.py`, `api/attachments.py`, `services/realtime.py`, `services/storage.py`. Frontend gồm `services/attachments.ts`, `pages/LoginPage.tsx`, `components/ChatThread.tsx`.
- Các giới hạn đăng nhập, JSON, upload, WebSocket và thông báo lỗi tương ứng đã có trong phần đang làm dở. Hoàn tất kiểm tra WebSocket Origin và dùng khả năng đọc storage không tạo thư mục để sao lưu nguồn.
- Bổ sung `app/backup.py`, `tests/test_security.py`, các biến trong `.env.example`, hướng dẫn trong `README.md` và báo cáo này. Các fixture trong `test_chat.py`, `test_admin.py` và `test_attachments.py` cấp phiên theo schema cũ khi dựng dữ liệu trước migration. Giữ các kịch bản và điều kiện kiểm tra dữ liệu sau nâng cấp.

## Kiểm thử

| Hạng mục | Kết quả |
| --- | --- |
| Day 1–5 | 98/98 pass. Xác thực 11, quản trị 17, chat cá nhân 17, chat nhóm 18 và tệp đính kèm 35. |
| Day 6 | 21/21 ca mới pass trong `tests/test_security.py`. Toàn bộ backend kết thúc 119/119 pass trong 58,12 giây. |
| TypeScript và production build | `npm run build` chạy `tsc --noEmit` và Vite production build thành công. |
| Chrome với hai tài khoản | Admin tạo Member bằng giao diện. Kiểm tra đăng nhập, chat cá nhân/nhóm, nhận realtime, preview, tải tệp và so SHA-256, gỡ tệp, kết nối lại sau restart và điều hướng mobile. Member bị từ chối thao tác Admin/Owner, mất quyền đọc nhóm và tệp sau khi bị xóa, phiên cũ không reconnect được sau đăng xuất. Chrome hiển thị thông báo `429` và API trả `Retry-After`. |
| Migration SQLite | Bản sao DB mặc định nâng từ `0005_file_attachments` lên `0006_login_throttle`. `alembic check` không có thay đổi schema. `PRAGMA integrity_check` trả `ok`, `foreign_key_check` không có dòng vi phạm và engine bật `foreign_keys`. SHA-256 DB mặc định giữ nguyên. |
| Backup và restore | CLI sao lưu và phục hồi 6 tệp thử nghiệm, tổng 58.118 byte. Kiểm tra SHA-256 và dữ liệu sau lúc khởi động lại. Restore thu hồi phiên thử nghiệm còn hiệu lực trong bản sao. Backend suite kiểm tra đăng nhập lại vào bản phục hồi, giữ lịch sử cá nhân/nhóm và từ chối bản có tệp hỏng. |

21 ca mới bao phủ giới hạn theo tài khoản và theo nguồn, tồn tại qua restart và hết cửa sổ, xác minh thành công, CSRF và header/cookie, giới hạn JSON, logout/khóa và reconnect WebSocket, số socket, kiểm tra Origin, mất quyền nhóm, upload bận và timeout, SQLite cùng backup/restore. Bộ cũ bổ sung bằng chứng cho tên tệp/traversal, MIME/chữ ký, kích thước thực tế, truy cập preview/download, quyền từng vai trò, gỡ tệp có giữ metadata, thu hồi phiên và bảo toàn dữ liệu khi nâng cấp.

## Việc còn lại trước VPS

- Chạy kiểm thử staging với PostgreSQL, HTTPS/WSS và reverse proxy. Bật `SECURECHAT_ENVIRONMENT=production`, khai báo origin HTTPS chính xác, giữ một worker theo kiến trúc realtime hiện tại, giới hạn body, thời gian đọc request và kết nối ở proxy. Chỉ tin proxy được chỉ định khi lấy IP khách. Theo dõi `429` để phát hiện nguồn IP dùng chung sau NAT và tên đăng nhập liên tục chạm ngưỡng. Cân nhắc MFA hoặc cổng truy cập riêng cho Admin. [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- Bổ sung quét antivirus nếu nhận tệp từ nguồn ngoài tin cậy. Có thể đặt ClamAV `clamd` trên socket riêng, dùng `INSTREAM` sau kiểm tra định dạng và trước khi công bố tệp, cập nhật mẫu định kỳ và từ chối upload khi quét lỗi hoặc hết thời gian. Hiện kiểm tra MIME/chữ ký chỉ nhận diện dạng tệp. [ClamAV](https://docs.clamav.net/manual/Usage/ClamdProtocol.html)
- Đặt quota ổ đĩa, quy định giữ tệp đã gỡ và theo dõi dung lượng. Phân quyền thư mục dữ liệu và backup, mã hóa bản lưu ngoài máy, quản lý khóa riêng và diễn tập restore định kỳ. Manifest SHA-256 kiểm tra tính toàn vẹn của dữ liệu lưu. Kiểm soát quyền ghi của manifest và cả bundle. CLI hiện hỗ trợ SQLite. Lập quy trình PostgreSQL và xác minh cùng thư mục upload trên staging.
- Các header production đã được kiểm thử trên transport cách ly. Luồng TLS/WSS, proxy thật, PostgreSQL và quy trình antivirus chưa được xác minh đầu cuối trong Day 6.
