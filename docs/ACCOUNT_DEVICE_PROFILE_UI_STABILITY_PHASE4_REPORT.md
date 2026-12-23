# Phase 4 · Tài khoản, thiết bị, hồ sơ và ổn định giao diện

## Baseline và nguyên nhân

Baseline xác minh qua HTTPS là frontend và backend `37dacbb`, Git `5953880`, schema `0014_personal_folder_icons`. Tài liệu kiến trúc, Phase 3.1 và Phase 3.2 được đối chiếu trước khi sửa. Hai tài khoản Member tổng hợp mới dùng kho Windows DPAPI riêng của Phase 4.

- **Emoji P0.** `EmojiPicker.tsx` render panel bên trong composer. `chat.css` dùng `.emoji-picker { position: relative }` với panel tuyệt đối lệch trái 36 px nhưng rộng 280 px. Ở desktop, nó làm tăng vùng cuộn tài liệu dù các grid track đo được không đổi. Ở mobile, panel vượt cạnh và bị vùng workspace hiện có cắt. Staging 1366 px đo 1366 → 1522 px sau mở. Staging 390 px đo mép phải panel tại x=534. Bản mới đặt panel fixed qua React Portal, đo `VisualViewport`, dùng vùng khả dụng phía trên hoặc dưới composer, kẹp cạnh, cuộn bên trong và hủy listener khi đóng.
- **Forward.** `.account-dialog :is(input, select)` trong `admin.css` áp chiều rộng toàn hàng và chiều cao 42 px lên checkbox cũ. Staging trước sửa đo chiều rộng khoảng 202 px ở desktop và 150 px ở mobile. Bản mới dùng hàng chọn 20 px, avatar và tên cùng cụm, hộp thoại desktop và bottom sheet mobile bố trí theo viewport. Bấm hàng chỉ chọn. Gửi sau xác nhận và loại trùng ID đích. Giữ khóa chống trùng của API chuyển tiếp.
- **Lưu phiên.** Cookie ghi nhớ chủ động có hạn tối đa theo cấu hình tài khoản và giới hạn không hoạt động phía server. Các yêu cầu ghi tiếp tục kiểm tra origin. Thu hồi riêng hoặc toàn bộ phiên khác làm mất hiệu lực cookie và subscription Push của phiên được chọn. Tên phiên, thông tin thiết bị và trạng thái tin cậy được tách riêng. Thông tin trình duyệt, OS và Web/PWA chỉ để hiển thị.
- **Xác thực thiết bị mới.** Mặc định theo từng tài khoản và người dùng tự bật. Thiết lập yêu cầu xác thực lại mật khẩu và xác nhận Authenticator. Khi đã bật, thiết bị chưa tin cậy nhận challenge riêng khoảng 180 giây, không có session đầy đủ. Phê duyệt hoặc từ chối từ phiên tin cậy, hoặc dùng TOTP hoặc mã khôi phục ngẫu nhiên dùng một lần. Giới hạn năm lượt thử, có khoảng chờ khi yêu cầu lại và chặn dùng lại cửa sổ TOTP đã chấp nhận. Thông báo WebSocket chỉ tới tài khoản có yêu cầu. Trạng thái tin cậy đi theo phiên đang hoạt động.
- **Khôi phục.** Giữ mã khôi phục ngoại tuyến. Khi mất thiết bị, đăng nhập bằng mật khẩu và một mã còn hiệu lực, rồi thu hồi phiên cũ. Sao lưu/restore giữ cấu hình Authenticator và xóa challenge cùng mã khôi phục từ snapshot để tránh hồi sinh mã đã tiêu thụ. Khi chỉ còn TOTP, có thể tắt rồi thiết lập lại để cấp mã mới. Nếu mất cả Authenticator và toàn bộ mã, cần quy trình xác minh danh tính nội bộ trước khi hỗ trợ, chưa có chức năng Admin bỏ qua xác thực bổ sung.
- **Passcode.** Hỗ trợ PIN 6 số, bật/đổi/tắt hoặc khôi phục bằng mật khẩu tài khoản đã được server kiểm tra. Có khóa ngay, tự khóa 1/5/15/60 phút, tùy chọn khóa nền, giới hạn thử và chỉ hiện thông báo chung khi bật. PIN dùng PBKDF2 trong Web Crypto và lưu salt/verifier, không lưu PIN thuần. Khóa chỉ bảo vệ giao diện của cài đặt trình duyệt đó, quyền backend tiếp tục theo session. Cơ chế không mã hóa toàn bộ cache hoặc thay thế xác thực thiết bị.
- **Ảnh đại diện.** Canvas 1:1 hỗ trợ zoom, căn chỉnh và preview. Backend tái sử dụng đường chuẩn hóa raster và ClamAV, giới hạn request 2 MiB và 16 triệu pixel, re-encode JPEG, bỏ metadata, dùng lưu trữ bản mã của avatar có sẵn và kiểm tra quyền trước khi trả ảnh. Ảnh người dùng được phục vụ cho người đã xác thực theo phạm vi danh bạ. Ảnh nhóm kiểm tra kỳ tham gia. Ảnh phòng ban chỉ cho thành viên phòng hoặc Admin đọc, quản lý phòng đang hoạt động hoặc Admin sửa.
- **WebAuthn.** Face ID và Touch ID là một cách nền tảng có thể thực hiện user verification. WebAuthn cần secure origin và RP ID là tên miền hợp lệ. Staging hiện dùng IP, chưa tích hợp Passkey và chưa thử sinh trắc học thật. [W3C WebAuthn Level 3](https://www.w3.org/TR/webauthn-3/)

Nguồn cho thư viện và cấu hình bảo mật. [PyOTP](https://pyauth.github.io/pyotp/) · [MDN về cookie](https://developer.mozilla.org/en-US/docs/Web/Security/Practical_implementation_guides/Cookies) · [OWASP về PBKDF2](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).

## API và rollback

- `/api/auth/login` thêm tùy chọn lưu phiên và kiểu Web/PWA. `/api/auth/challenge`, `/api/auth/verification/*`, `/api/auth/devices/*` và `/api/auth/confirm-password` phục vụ xác thực bổ sung, phê duyệt, thu hồi phiên/trạng thái tin cậy và kiểm tra lại mật khẩu.
- `/api/profiles/me`, `/api/profiles/me/avatar`, `/api/profiles/{id}/avatar` cung cấp hồ sơ và avatar. Phòng ban dùng `/api/organization/departments/{id}/avatar`. Nhóm giữ endpoint cũ và gỡ ảnh qua quyền cập nhật nhóm hiện có.
- Migration `0015_accounts_and_avatars` bổ sung trường nullable và bảng xác thực mới. Rollback giữ schema và dữ liệu. Installer từ chối hạ ứng dụng về bản chưa biết xác thực bổ sung nếu còn tài khoản bật chính sách, để mật khẩu một mình không trở lại đường đăng nhập. Khi đó cần hotfix cùng schema.

## Kết quả

| Hạng mục | Kết quả | Bằng chứng |
| --- | --- | --- |
| Backend, migration và bảo mật | PASS 210/210 | Gồm 205 ca baseline, đổi tên/thu hồi phiên, phân quyền phòng ban, avatar giả và quyền tải, TOTP đúng/sai/hết hạn/phát lại, giới hạn lượt, mã khôi phục dùng một lần, phê duyệt/từ chối và WSS bị thu hồi |
| TypeScript và build | PASS | Vite còn cảnh báo chunk PDF lớn từ trước |
| Chrome, Edge, WebKit | PASS | Bộ Phase 4 gồm 8 viewport, hai theme, 30 lần đóng mở, chọn Unicode ghép, chèn vào giữa chữ tiếng Việt, gửi tin, panel nhóm, Forward, Profile, Devices, khóa thủ công, PIN sai và recovery. Sáu mức zoom là mô phỏng kích thước CSS tương đương, chưa kiểm tra nút đổi zoom của trình duyệt |
| Hồi quy chat, file, phòng ban và thư mục | PASS | Chrome Day 13–18, Organization E2E và bộ backend. Chuyển tiếp tệp được kiểm tra ở backend, chuyển tiếp văn bản qua giao diện Chrome lab và staging |
| Nâng cấp PWA và worker | PASS | Nâng từ cache Phase 3.2 tới `securechat-static-bb6e5d941d19b290`. Phiên, lịch sử, bản nháp và rollback lab. Worker dùng kiểm tra quyền và ẩn nội dung thông báo khi khóa hoặc không đọc được tùy chọn. Chrome desktop mở cửa sổ `display-mode: standalone` |
| Staging | PASS cho các luồng đã chạy | HTTPS, WSS 101, giữ cookie Secure/HttpOnly qua tùy chọn giữ phiên, Member bị API Admin từ chối, picker và Forward tại 1366 và 390 px, chuyển tiếp tin vào nhóm tổng hợp, chỉnh sửa nhóm, hồ sơ/ảnh qua API thật, thiết lập Authenticator, challenge chặn API, dùng recovery và thu hồi phiên |
| Vòng đời PWA và thiết bị thật | NOT TESTED | Safari iPhone, Chrome Android, trình khởi chạy, bàn phím thật, chụp ảnh và thông báo màn hình khóa. Tự khóa theo từng khoảng thời gian và ma trận ảnh từng dialog/trạng thái vẫn cần UAT |
| Admin staging | NOT TESTED | Backend và trình duyệt kiểm tra quyền Admin trong lab. Hai tài khoản được cấp trên VPS là Member |
| Face ID, Touch ID, Passkey | BLOCKED | Cần origin tên miền phù hợp và kiểm thử phần cứng. Chưa đưa UI đăng ký Passkey vào bản này |

Staging [SecureChat Lite](https://151.246.214.55/) đang chạy frontend `5694f35` và backend `6097bf1`, schema `0015_accounts_and_avatars`. NGINX, backend, ClamAV, timer backup đều hoạt động. WSS trả 101. HTML, manifest, service worker và cả tám icon vàng nền đen khớp artifact qua HTTPS. Administrator không bị thay đổi mật khẩu và kiểm thử chỉ dùng hai tài khoản UAT tách riêng.

Backup mã hóa được restore với 7 bản ghi tệp trước migration. Candidate và rollback đều khởi động. Lần diễn tập đầu phát hiện quyền file package PyOTP không cho user dịch vụ đọc. Installer được sửa để đặt quyền và kiểm tra import bằng user dịch vụ trước khi diễn tập lại. Fingerprint dữ liệu cũ ngay trước/sau migration trùng khớp, gồm 16 tài khoản, 9 hội thoại, 122 tin, 7 bản ghi tệp. SHA-256 của 9 tệp vật lý trong vùng upload cũng khớp. Thử nghiệm tạo chat và nhóm riêng cho UAT, sau đó gỡ ảnh thử và tắt tùy chọn xác thực bổ sung của tài khoản tổng hợp đã bật để thử. Giữ bộ hội thoại tổng hợp để tester tiếp tục theo checklist.

Máy Windows dùng để tự động hóa lệch khoảng 47 giây so với VPS. VPS báo NTP đang bật và đã đồng bộ. Bài staging dùng giờ HTTP của VPS để kiểm tra TOTP. Thiết bị Authenticator cần tự đồng bộ giờ. Không thay đổi giờ Windows hoặc VPS.

[Kho hướng dẫn ảnh và kiểm kê giao diện](FULL_UI_UX_AUDIT_PHASE4.md) · [Dữ liệu trước/sau của trình duyệt](../.verification/phase4/staging-after.json). Đã sẵn sàng cho UAT staging. Nghiệm thu thiết bị thật và production vẫn chờ.

## Checklist bổ sung

| Mã | Thao tác |
| --- | --- |
| A4-01 | Cài lại và mở lại PWA sau khi chọn giữ đăng nhập. Kiểm tra thời hạn nhàn rỗi và mỗi phiên xuất hiện đúng trên Thiết bị |
| A4-02 | Bật Authenticator trên tài khoản UAT, thử mã sai/hết hạn, phê duyệt và từ chối, dùng một mã backup rồi thử lại mã đó |
| A4-03 | Đổi tên thiết bị, thu hồi tin cậy, thu hồi một phiên và kiểm tra socket/cookie; đăng xuất tất cả phiên khác |
| A4-04 | Đổi PIN, khóa thủ công, khóa khi chuyển nền và khôi phục. Kiểm tra Push trên màn hình khóa iPhone/Android |
| A4-05 | iPhone và Android thật chọn ảnh, chụp ảnh, zoom/căn chỉnh, tải lên, kiểm tra quyền tải avatar, xóa đúng ảnh UAT |
| A4-06 | Thử picker và Forward với bàn phím thiết bị thật, danh sách dài, panel nhóm mở, đổi hướng và PWA standalone |
| A4-07 | Sau khi có domain hợp lệ, thử Authenticator WebAuthn có user verification và quy trình dự phòng |
