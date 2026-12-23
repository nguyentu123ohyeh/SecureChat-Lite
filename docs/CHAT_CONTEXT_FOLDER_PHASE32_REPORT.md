# SecureChat Lite · Menu hội thoại và thư mục Phase 3.2

## Đối chiếu baseline và chức năng

Đối chiếu Git với frontend staging `a6a363f`, backend `76da20e`, schema `0013_chat_organization` và tài liệu `0dba861`. Đã đọc tài liệu kiến trúc, Phase 3 và Phase 3.1. Không tìm thấy `AGENTS.md` trong đường dẫn áp dụng.

| Hạng mục | Trạng thái baseline | Cách triển khai |
| --- | --- | --- |
| Chat riêng, nhóm, phòng ban, archive | Có UI và backend | Chuột phải toàn bộ hàng ở mọi danh sách. Nhấn giữ trên mobile và Shift+F10 trên desktop |
| Mở riêng một cửa sổ | Có đường dẫn hội thoại nhưng thiếu điểm mở nhanh | Dùng URL của hội thoại hiện có trong cửa sổ hoặc tab riêng, tùy trình duyệt |
| Pin, archive, mute, đánh dấu chưa đọc | Có backend và UI trong hội thoại | Thêm vào menu hàng và tái sử dụng API tùy chọn. Thao tác vào hàng khác giữ nguyên hội thoại đang đọc và bản nháp |
| Đánh dấu đã đọc từ danh sách | Backend nhận ID tin nhắn, thiếu UI trên hàng | Dùng ID tin cuối từ API danh sách và gọi endpoint đã đọc, giữ quy tắc theo kỳ tham gia |
| Tạo, đổi tên, sắp xếp, xóa thư mục | Có UI và backend | Mở ngay từ thanh bên. Giữ API, bổ sung biểu tượng, số hội thoại và số chưa đọc. Tìm theo tên và lọc hội thoại đã thêm |
| Gắn một hội thoại vào nhiều thư mục | Có API và checkbox đơn trong màn quản lý | Thêm menu có trạng thái theo từng thư mục. Lưu thành công mới đổi dấu chọn. Tạo thư mục kèm các liên kết trong một giao dịch |
| Chọn nhiều và thêm/bỏ nhiều hội thoại | Chưa có UI hàng loạt và chưa có API ghi nhiều liên kết | Checkbox trong danh sách. Giao dịch thư mục áp dụng toàn bộ hoặc giữ nguyên. Lưu trữ, tắt thông báo và đánh dấu đã đọc/chưa đọc dùng API hiện có theo từng hội thoại. Nếu một phần lỗi, lựa chọn giữ lại các mục thất bại |
| Rời nhóm | Có backend và UI trong thông tin nhóm | Thêm menu khi API xác nhận thành viên không giữ vai trò chủ nhóm. Có xác nhận và backend tiếp tục kiểm tra quyền |
| Xóa toàn bộ lịch sử hoặc xóa hội thoại/nhóm | Ứng dụng hiện có thao tác trên từng tin và rời nhóm. Chưa có nghiệp vụ xóa lịch sử hoặc xóa toàn bộ nhóm trong menu | Không có mục xóa toàn bộ hoặc xóa hàng loạt. Gỡ khỏi thư mục chỉ gỡ liên kết |
| WSS đồng bộ thư mục | Có | Tái sử dụng tín hiệu làm mới danh mục gửi riêng tài khoản. Bộ lọc phòng ban tiếp tục áp dụng theo quyền hiện có |

Desktop dùng thanh dọc 68 px, có chế độ gọn 44 px, tên đầy đủ qua tooltip và cuộn độc lập. Mobile giữ dải ngang và cuộn về tab active. Menu nằm trong dialog native, được chặn trong viewport, menu con mở sang bên có chỗ trên desktop. Vuốt hoặc cuộn hủy bộ đếm nhấn giữ. Tab, phím mũi tên, Shift+F10, Escape và focus sau touch được kiểm tra riêng. Logo vàng, manifest, Apple Touch Icon và composer Phase 3.1 dùng tài sản hiện có.

## API và dữ liệu

- `GET /api/organization` trả thêm `icon` cho thư mục cá nhân, giá trị mặc định `folder`.
- `POST /api/folders` chấp nhận `icon` và `conversation_ids` tùy chọn. Giao dịch kiểm tra quyền truy cập mọi hội thoại trước khi ghi. Request chỉ có `name` vẫn hoạt động. `PATCH /api/folders/{id}` hỗ trợ đổi biểu tượng.
- `PATCH /api/folders/{id}/memberships` nhận danh sách `add` và `remove`. ID lặp được gộp, trường hợp một ID nằm ở cả hai danh sách bị từ chối. Xác thực chủ thư mục và kỳ tham gia của các hội thoại được thêm. Xóa liên kết không cấp quyền đọc. Thay đổi được commit rồi mới thông báo WSS.
- Migration `0014_personal_folder_icons` thêm một cột với giá trị mặc định. Phương án rollback đổi ứng dụng và giữ schema cộng thêm, bảo toàn biểu tượng và liên kết thư mục được tạo sau triển khai.

## Kết quả

| Hạng mục | Kết quả | Bằng chứng |
| --- | --- | --- |
| Backend | PASS 205/205 | Gồm baseline 203 ca, thêm hai ca về quyền và tính nguyên tử của ghi thư mục, và migration giữ dữ liệu cũ |
| TypeScript và production build | PASS | Vite còn cảnh báo kích thước chunk PDF đã có |
| Menu, thư mục và quyền | PASS | Chrome, Edge và WebKit trên lab. Có chat riêng, chat nhóm, menu qua thư mục và archive, checkbox, lỗi HTTP 503 với trạng thái giữ nguyên, đồng bộ trên hai phiên, focus bàn phím và nhấn giữ. Artifact cuối được kiểm lại bằng Chrome và WebKit |
| Hiển thị | PASS | Sáu viewport 360×800, 390×844, 430×932, 768×1024, 1366×768, 1920×1080 sáng và tối. Dữ liệu tổng hợp |
| Chat, tệp và quản trị | PASS | Hồi quy Day 13–18 trên Chrome và kiểm tra quyền quản lý phòng ban, hành vi Member trong Organization E2E. Có kiểm tra lịch sử, tin nhắn, PDF, bản nháp và realtime |
| PWA | PASS | Nâng từ bản `a6a363f`, cache `securechat-static-d9de8a6fcdf07865` sang `securechat-static-7caddbd9d28f4edc`. Kiểm tra phiên, lịch sử, bản nháp và rollback trong lab |
| HTTPS, WSS và hành động thư mục trên staging | PASS | Chrome thật trên máy tính, mobile mô phỏng. Đăng nhập Member, chuột phải chat riêng, tạo thư mục và gắn hội thoại, xuất hiện ở phiên thứ hai qua WSS, kiểm tra dấu chọn, sau đó dọn thư mục tổng hợp. WSS 101 và API quản trị 403 với Member. Tệp HTML, worker, manifest và 8 icon khớp SHA-256 với artifact |
| Thiết bị thật | NOT TESTED | Chrome Android, Safari iPhone, cùng PWA và biểu tượng ở trình khởi chạy hệ điều hành. Kiểm thử nhóm và quản trị mở rộng thực hiện trong lab. Staging smoke dùng chat riêng có sẵn của Member |
| Xóa lịch sử, xóa nhóm hoặc xóa hàng loạt | Ngoài phạm vi quyền hiện có | UI chỉ có gỡ liên kết thư mục và rời nhóm qua API tương ứng |

Staging phục vụ frontend và backend `37dacbbbf937927f7ebff5e977551543e00bd5dd` tại [https://151.246.214.55/](https://151.246.214.55/). Schema `0014_personal_folder_icons`. NGINX, SecureChat Lite và ClamAV đều hoạt động.

Backup staging được restore cách ly trước khi kích hoạt. Migration không đổi fingerprint của các bản ghi cũ, kể cả tài khoản, phiên, hội thoại, thành viên, tin nhắn, tệp và tổ chức. Ảnh chụp dữ liệu lúc đầu có 16 tin. Khi khóa ghi để migrate đã có 17 tin, và 17 tin được giữ nguyên qua migration. Kiểm tra riêng sau deploy xác nhận 16 hàng baseline khớp SHA-256. Còn 13 tài khoản, 3 hội thoại, 8 quan hệ thành viên, 2 bản ghi tệp và 4 tệp vật lý khớp byte. SQLite `quick_check` trả `ok`, không có vi phạm khóa ngoại. Đã dọn đúng thư mục thử và giữ thư mục hiện có.

Artifact rollback đã khởi động được trên bản restore với schema cộng thêm. Nếu cần rollback, chạy installer ở chế độ `rollback 37dacbbbf937927f7ebff5e977551543e00bd5dd` qua SSH đã xác thực. Installer đổi về bản frontend `a6a363f` và backend `76da20e` tương thích schema mới. Tiếp tục kiểm tra `/release.json`, `/api/release` và WSS sau rollback.

Các nhật ký kỹ thuật nằm trong `.verification/phase32`. [Menu trên VPS](../.verification/phase32/staging-menu.png) · [Menu con trên VPS](../.verification/phase32/staging-submenu.png) · [Xác minh trình duyệt](../.verification/phase32/staging-browser.json).

**Kết luận.** Staging sẵn sàng cho UAT Phase 3.2. Giữ trạng thái chờ cho các ca thiết bị thật.

## Hình ảnh

- [Menu desktop sáng](../.verification/organization/screenshots/chrome-phase32-menu-light.png)
- [Menu desktop tối](../.verification/organization/screenshots/chrome-phase32-menu-dark.png)
- [Menu thêm vào thư mục](../.verification/organization/screenshots/chrome-phase32-folders.png)
- [Quản lý thư mục](../.verification/organization/screenshots/chrome-phase32-management.png)
- [Mobile nhấn giữ](../.verification/organization/screenshots/chrome-phase32-hold.png)

## UAT bổ sung

Giữ nguyên các mã hiện có. Dùng hội thoại tổng hợp và hai phiên của cùng Member.

| Mã | Thao tác và kết quả mong đợi |
| --- | --- |
| CF32-01 | Chuột phải avatar, tên, preview, timestamp và khoảng trống ở chat riêng, nhóm, phòng ban và archive. Chỉ một menu mở và chat đang đọc giữ nguyên |
| CF32-02 | Mở menu sát cạnh, bấm ngoài hoặc Escape, mở lại bằng Shift+F10. Menu nằm trong viewport và focus trở về hàng |
| CF32-03 | Từ nhóm, thêm vào hai thư mục rồi gỡ khỏi thư mục hiện tại. Hai phiên tự cập nhật và lịch sử còn nguyên |
| CF32-04 | Tạo thư mục từ menu, chọn biểu tượng khác, đổi tên, sắp xếp, tìm và bật lọc hội thoại đã gắn |
| CF32-05 | Chọn hai hội thoại, thêm vào cùng thư mục rồi gỡ bằng màn quản lý. Kiểm tra số hội thoại và badge |
| CF32-06 | Ghim/bỏ ghim, mute/unmute, archive/unarchive, đánh dấu đọc/chưa đọc. Kiểm tra badge và thay đổi giữa hai phiên |
| CF32-07 | Thành viên nhóm thử rời nhóm từ menu và hủy xác nhận. Chủ nhóm kiểm tra hành động chỉ xuất hiện sau khi quyền cho phép |
| CF32-08 | Safari iPhone và Chrome Android thật. Vuốt để cuộn, nhấn giữ để mở menu, thử theme, bàn phím ngoài và dải thư mục đang active |
| CF32-09 | PWA đang cài mở lại sau cập nhật. Xác minh giao diện mới, logo và biểu tượng, badge và dữ liệu nháp còn theo chính sách |
