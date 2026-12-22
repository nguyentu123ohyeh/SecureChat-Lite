# Nghiệm thu Mobile Polish Phase 3.1

## Thay đổi và nguồn viền xanh

| Thành phần tại baseline | Bằng chứng và cách xử lý |
| --- | --- |
| `apps/web/src/styles/app.css`, `.field:focus-within` và `.search-field:focus-within` | Chrome touch trên VPS đo được outline 1 px và border màu `rgb(117, 180, 255)` ở ô tìm kiếm tối mặc dù thao tác bắt đầu bằng ngón tay. Trạng thái nhập bằng touch giờ phản hồi bằng nền dịu. Tab hiển thị outline 2 px. |
| `app.css` và `chat.css`, `:focus-visible` và `.conversation:focus-visible` | Outline toàn cục vẽ 2 px. Hàng hội thoại đặt offset âm nên indicator có thể bao quanh toàn bộ hàng. `ChatLayout.tsx` đặt focus lên tiêu đề và trả focus về hàng khi quay lại. Chrome touch trong lượt baseline giữ focus nhưng không vẽ outline cho sáu lần vào và sáu lần quay lại đã ghi nhận. Xử lý theo nguồn tương tác để trường hợp chương trình hoặc trình duyệt đánh dấu `:focus-visible` sau chạm cũng không vẽ vòng ngoài. Giữ việc di chuyển focus, Tab, bàn phím ngoài và ARIA. |
| `workspace.css`, `.conversation[aria-current="true"]` | Quy tắc cũ tự thêm vạch accent inset 3 px khi selected. Trạng thái chọn giờ dùng nền dịu và chữ dễ đọc. |
| CSS tap mặc định và `.message-content.message-located` | DOM baseline trả về tap màu xanh `rgba(51, 181, 229, 0.4)` trên tiêu đề chứa `tabindex`. Thành phần tương tác giờ có phản hồi nền. Đi đến tin từ ghim, reply hoặc tìm kiếm dùng highlight cục bộ trong 1,6 giây, với chế độ giảm chuyển động. |

Thanh điều hướng mobile nằm trong grid riêng bên dưới danh sách, dùng safe area và ba tab phẳng có nhãn dưới icon. Avatar tròn, mục Đã lưu có bookmark riêng, ô tìm kiếm và hai màu bubble dịu hơn. Thanh phòng ban và thư mục cuộn ngang. Hai chế độ sáng/tối dùng token có sẵn. Menu nhấn giữ được giữ. Dấu ba chấm cạnh tin nhắn ẩn khi thao tác bằng touch và hiện khi nhận focus bằng bàn phím.

Dùng cùng bộ SVG Lucide có sẵn, nét tròn 1,8 cho thao tác mobile. Chuẩn hóa kích thước ở menu, tìm kiếm, tạo nhóm, quay lại, tùy chọn, đính kèm, emoji, gửi và menu tin nhắn. Thêm SVG riêng cho lọc chat cá nhân, lọc nhóm và thư mục, cùng dấu bookmark cho Đã lưu. Giữ SVG phòng ban, lưu trữ, cài đặt, quản trị, trả lời, chuyển tiếp, sửa, xóa, thu hồi, ghim, sao chép, tải xuống, thông báo, tắt thông báo, dấu đã đọc, cuộn xuống và đổi giao diện. Nút chính ở đầu danh sách, header, composer và các thao tác menu tin nhắn đạt 44 CSS px.

## Logo và cập nhật PWA

Logo lấy trực tiếp từ `D:/SecureChat-Lite/.verification/phase2-logo.webp`. Các PNG có nền đục. Bản maskable thêm khoảng an toàn, giữ nguyên tỷ lệ. Tám tài sản tại `apps/web/public/icons/` gồm favicon 16/32/48, Apple Touch Icon 180, PWA chuẩn 192/512 và maskable 192/512.

Manifest giữ `id: /`, tên SecureChat Lite, tên rút gọn SecureChat, chế độ standalone, theme `#15334a` và background `#f1f6f9`. URL icon có phiên bản `app-v31`. Worker precache tám icon cùng tài sản frontend cho phép. Manifest lấy từ mạng. Cập nhật cache không xóa bản nháp, cookie hay dữ liệu PWA của người dùng.

- iPhone. Nếu biểu tượng cũ vẫn còn sau khi mở lại, hãy lưu hoặc gửi bản nháp trước khi gỡ biểu tượng cũ. Mở trang trong Safari, chọn Chia sẻ → Thêm vào MH chính. Bật Mở dưới dạng ứng dụng web nếu có. [Apple Support](https://support.apple.com/en-lamr/guide/iphone/iphea86e5236/ios)
- Android. Mở trang trong Chrome, mở menu rồi chọn cài ứng dụng hoặc thêm lối tắt tùy phiên bản. Nếu phải gỡ bản đã cài để làm mới icon, hãy xử lý bản nháp cục bộ trước. [Google Chrome Help](https://support.google.com/chrome/answer/9658361?co=GENIE.Platform%3DAndroid&hl=en)

## UAT bổ sung

Các mã `MP31-*` bổ sung cho 267 ca hiện có.

| Mã | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| MP31-01 | Chạm vào hai hội thoại, quay lại, chuyển phòng ban, thư mục và Lưu trữ trên iPhone/Android | Không còn khung xanh giữ lại sau chạm, danh sách cuộn bình thường |
| MP31-02 | Nhấn giữ tin nhắn, đóng menu rồi chạm tin ghim và kết quả tìm kiếm | Menu chỉ mở một lần, highlight chỉ trên tin đích và tự tắt |
| MP31-03 | Gắn bàn phím ngoài, dùng Tab và Shift+Tab từ danh sách qua chat và cài đặt | Focus hiện rõ và tuần tự |
| MP31-04 | Bật bàn phím, nhập tiếng Việt, đóng và quay lại hội thoại | Composer nằm trên bàn phím, giữ bản nháp và dấu tiếng Việt |
| MP31-05 | Cài PWA, xác minh icon trên màn hình chính, mở lại ở sáng/tối | Icon vàng nền đen đúng, bố cục vào vùng an toàn, phiên hoạt động theo chính sách hiện tại |
| MP31-06 | Mở bản PWA đã cài trước rồi cập nhật; sau đó thử badge và Push | Nhận frontend mới, phiên và bản nháp còn theo chính sách, badge và Push hoạt động trên hệ điều hành hỗ trợ |

## Bằng chứng triển khai

- Staging tại [https://151.246.214.55/](https://151.246.214.55/) phục vụ frontend `a6a363f03473de24e5ef3b6e8f9dd188bb478d67`. Backend `76da20e56faa8c52d9c2aaa85eafd4a276d1d404`, schema `0013_chat_organization`.
- Xác minh host key ECDSA theo baseline đã xác nhận. NGINX, SecureChat Lite và ClamAV hoạt động. HTTPS hợp lệ, WebSocket trả HTTP 101. Browser staging không ghi nhận lỗi JavaScript chưa xử lý trong luồng đã chạy.
- SHA-256 từ HTTPS trùng bản build cho HTML, release metadata, manifest, service worker và cả 8 PNG. Manifest có MIME `application/manifest+json` và `Cache-Control: no-cache`, worker `application/javascript` và `no-cache`, HTML `no-store`, icon MIME `image/png` với URL có phiên bản. Chrome staging xác minh worker `securechat-static-d9de8a6fcdf07865` chứa đủ tám icon.
- Đối chiếu đọc-only trước và sau giữa các bảng SQLite cho kết quả SHA-256 trùng khớp. Dữ liệu xác minh gồm 13 tài khoản, 3 hội thoại, 8 quan hệ thành viên, 16 tin nhắn và 2 bản ghi tệp đính kèm. SHA-256 của danh sách đường dẫn và byte của 4 tệp trong vùng lưu trữ cũng trùng. `quick_check` trả `ok`, 0 vi phạm khóa ngoại.
- Rollback nhanh giữ nguyên đúng frontend `7dfd58fd047b014b434bff96a286aca91b1dddad`. Nếu cần, chạy PowerShell từ repo, đặt `$env:SECURECHAT_FRONTEND_BASELINE = '7dfd58fd047b014b434bff96a286aca91b1dddad'` rồi chạy `& 'E:/Git/bin/bash.exe' /d/SecureChat-Lite/.verification/phase2/release-ssh.sh rollback a6a363f03473de24e5ef3b6e8f9dd188bb478d67`. Sau rollback kiểm tra lại `/release.json`, HTTPS/WSS và tải giao diện. Việc đổi lại frontend đã được thử trong môi trường cách ly với artifact baseline.

## Kết quả và phạm vi

| Mục | Kết quả | Bằng chứng |
| --- | --- | --- |
| Backend | PASS | 203/203 với bộ `apps/api/tests` |
| TypeScript và build production | PASS | `npm --prefix apps/web run build`. Vite còn cảnh báo kích thước chunk PDF |
| Chrome, Edge và WebKit | PASS | Hồi quy Day 13–18 và bộ Organization, sáu viewport 360×800, 390×844, 430×932, 768×1024, 1366×768, 1920×1080 sáng/tối. Một lượt Chrome chạy song song timeout ở bước tự quay lại sau offline. Hai lượt sau qua, gồm lượt dùng đúng artifact mang SHA triển khai |
| Các luồng dễ ảnh hưởng | PASS | Lab tổng hợp đã kiểm tra Admin/Member, chặn Member, phân quyền phòng ban, thư mục và badge realtime, menu nhấn giữ, tin ghim tự hết highlight, đổi chủ đề, chat nhóm/riêng, thao tác tin nhắn, tệp/PDF, reconnect, bản nháp mã hóa, IME mô phỏng và bàn phím ảo mô phỏng |
| Nâng cấp PWA từ frontend cũ | PASS | `894140e343fa2a65` → `d9de8a6fcdf07865`, xác minh phiên, lịch sử, bản nháp và rollback ở lab |
| Staging, Chrome touch và Tab | PASS | Đo trên DOM thật trước/sau tại 3 kích thước và 2 chế độ. Sau chạm search, outline về `none`, border trong suốt. Khi Tab vẫn có 2 px. Hai chế độ desktop xác minh hàng được chọn chỉ có nền và vẫn có vòng focus qua bàn phím |
| Staging, đăng nhập Member | PASS | `test01`, `test02` dùng mật khẩu hiện có. API quản trị trả 403 cho Member |
| Staging, đăng nhập lại Admin | NOT TESTED | Xác minh `admin01` đang kích hoạt và có vai trò Admin qua kiểm tra read-only. Luồng Admin đã chạy trên dữ liệu tổng hợp cách ly |
| Chrome desktop cửa sổ ứng dụng | PASS | Xác minh `display-mode: standalone` bằng cửa sổ Chrome riêng trên staging. Kiểm tra cài icon vào trình khởi chạy của hệ điều hành là ca riêng |
| Safari iPhone, Chrome Android và PWA cài trên thiết bị thật | NOT TESTED | Còn xác minh safe area, bàn phím/IME thiết bị, icon trên Home Screen, nâng cấp icon đã cài, vòng đời PWA, badge và Push theo MP31 |

## Ảnh và số đo

Tệp bằng chứng lưu cục bộ trong `.verification/phase31`. Ảnh `comparisons` ghép hai lần chụp từ VPS thật với cùng hội thoại tổng hợp và cùng theme. Nhật ký chỉ ghi số đo giao diện hoặc kết quả kỹ thuật.

| Viewport | Danh sách sáng / tối | Hội thoại sáng / tối |
| --- | --- | --- |
| 360×800 | [Sáng](../.verification/phase31/comparisons/360x800-light-list.png), [Tối](../.verification/phase31/comparisons/360x800-dark-list.png) | [Sáng](../.verification/phase31/comparisons/360x800-light-chat.png), [Tối](../.verification/phase31/comparisons/360x800-dark-chat.png) |
| 390×844 | [Sáng](../.verification/phase31/comparisons/390x844-light-list.png), [Tối](../.verification/phase31/comparisons/390x844-dark-list.png) | [Sáng](../.verification/phase31/comparisons/390x844-light-chat.png), [Tối](../.verification/phase31/comparisons/390x844-dark-chat.png) |
| 430×932 | [Sáng](../.verification/phase31/comparisons/430x932-light-list.png), [Tối](../.verification/phase31/comparisons/430x932-dark-list.png) | [Sáng](../.verification/phase31/comparisons/430x932-light-chat.png), [Tối](../.verification/phase31/comparisons/430x932-dark-chat.png) |

[Computed styles trước](../.verification/phase31/before/focus.json) · [Computed styles sau](../.verification/phase31/after/focus.json) · [Desktop](../.verification/phase31/after/desktop.json) · [Chrome cửa sổ ứng dụng](../.verification/phase31/after/chrome-app-window.png) · [HTTP và SHA-256](../.verification/phase31/http-verification.log).

**Kết luận.** Staging sẵn sàng để tester chạy UAT bổ sung. Nghiệm thu thiết bị thật còn chờ.
