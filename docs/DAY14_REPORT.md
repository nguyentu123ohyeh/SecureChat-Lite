# SecureChat Lite · Nghiệm thu Day 14

Ngày 14/12/2026 (UTC+7). Phạm vi là staging và tài khoản kiểm thử tổng hợp.

## Thay đổi

- Giao diện desktop có thanh hội thoại chỉnh độ rộng bằng chuột hoặc phím mũi tên. Giao diện điện thoại tách danh sách và nội dung, có nút quay lại và xử lý vùng an toàn cùng viewport khi bàn phím mở. Bố cục tin nhắn mới hỗ trợ Light/Dark.
- Tìm nội dung trong lịch sử hội thoại đã được cấp quyền. Mỗi yêu cầu quét tối đa 50 tin hiển thị được và trả con trỏ để tìm tiếp. Từ khóa được gửi trong thân yêu cầu, dữ liệu giải mã trong bộ nhớ, không tạo chỉ mục plaintext.
- Menu hỗ trợ sao chép. Trạng thái gửi, thử lại, thu hồi, vị trí chưa đọc và nút về tin mới nhất được hiển thị trong luồng chat. Gửi lại giữ mã chống trùng của cùng một lần gửi.
- Xem trước ảnh và MP4. Đường dẫn xem trước kiểm tra phiên, thành viên, trạng thái quét và quyền tải. MP4 hỗ trợ HTTP Range qua luồng được xác thực. Tệp tải về giữ nguyên dữ liệu gốc.
- PWA có manifest, biểu tượng 192/512, maskable, Apple Touch Icon, màn hình ngoại tuyến và cập nhật bản mới từ menu. Service worker chỉ cache JS/CSS dựa trên bản dựng và trang ngoại tuyến tĩnh. Các tuyến API và tệp riêng tư đi trực tiếp qua mạng.
- Web Push gắn với phiên đăng nhập và quyền nhận tin. Đăng ký được mã hóa trong cơ sở dữ liệu. Nội dung đến thiết bị chỉ là thông báo chung và mã hội thoại, ứng dụng xác thực lại khi mở. Sau khi phiên hết hạn hoặc bị thu hồi, phiên đó không đủ điều kiện nhận tin mới. Thông báo hệ điều hành đã nhận trước đó có vòng đời riêng.

## Cài trên điện thoại

- **iPhone hoặc iPad.** Mở staging trong Safari, chọn **Chia sẻ → Thêm vào MH chính**, mở biểu tượng SecureChat Lite và đăng nhập. Với iOS/iPadOS 16.4 trở lên, từ bản đã thêm vào màn hình chính, mở **Ứng dụng và thông báo → Bật thông báo tin nhắn** và cấp quyền. [WebKit về Web Push trên iOS và iPadOS](https://webkit.org/blog/13878/web-push-for-web-apps-on-ios-and-ipados/).
- **Android.** Mở staging bằng Chrome, chọn **Cài đặt ứng dụng** trong **Ứng dụng và thông báo** nếu nút hiện. Có thể mở menu Chrome và chọn **Cài đặt ứng dụng** hoặc **Thêm vào màn hình chính** theo phiên bản. Mở biểu tượng, đăng nhập rồi bật thông báo. [MDN về cài đặt PWA](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Guides/Installing).
- **Chứng chỉ.** Dùng trình duyệt với xác minh chứng chỉ mặc định. Nếu thiết bị không chấp nhận chứng chỉ IP, ghi phiên bản hệ điều hành, trình duyệt và lỗi. Phương án tiếp theo là dùng tên miền tổ chức đã sở hữu, trỏ về VPS và cấp chứng chỉ công khai cho tên đó.
- Tài khoản tổng hợp test01, test02, admin01 mở bằng Open-Day12Login.ps1 trên Windows. Khi đăng nhập lại sau triển khai, dùng thông tin hiện có trong hộp thoại DPAPI.

## Kết quả kiểm thử

| Hạng mục | Kết quả | Bằng chứng |
| --- | --- | --- |
| API, migration và hồi quy bảo mật local | PASS | 167/167 pytest. Ca mới có tìm trong phạm vi quyền, thu hồi không trả nội dung, MP4 Range, mã hóa đăng ký push và thu hồi theo phiên. |
| Chrome và Edge local, desktop và giả lập cảm ứng 390 px | PASS | Login và reload, thành viên bị từ chối quản trị, emoji, thời gian, reply, edit, tệp Unicode, reconnect, giữ bản nháp, gửi lại một lần, forward, xóa riêng, thu hồi, tìm nội dung, clipboard, deep link và bố cục tiêu đề nhóm dài. |
| PWA local | PASS | Manifest, cache tĩnh, trang ngoại tuyến và một lần đổi phiên bản service worker qua nút cập nhật. Cache phiên bản cũ được xóa và trình duyệt tải gói mới. |
| HTTPS/WSS và vận hành staging | PASS | Chứng chỉ Let's Encrypt có IP SAN đúng và trình duyệt Windows xác minh bằng cấu hình mặc định. Hết hạn 19/12/2026 01:33:44 UTC+7. Ping/pong và tin mới đi qua WSS. NGINX, ứng dụng, ClamAV và các timer hoạt động. Firewall chỉ cho phép cổng 22, 80 và 443 từ Internet. |
| Đăng nhập, phân quyền và tìm nội dung trên staging | PASS | Ba tài khoản đăng nhập được. Member bị từ chối API quản trị và sửa tin người khác. Admin01 không xem được chat riêng hoặc tệp ngoài quyền. Tìm chỉ trả nội dung được cấp quyền. |
| Tệp trên staging | PASS | Tải PNG và MP4 thử giữ nguyên byte, HTTP 206 đúng dải, ngoài quyền nhận 404 và chưa đăng nhập nhận 401. Chrome Windows đã giải mã và phát video mẫu Day 13. |
| Giao diện staging | PASS | Chụp desktop 1440 × 960 và mobile giả lập 390 CSS px. Kiểm tra sau vá xác nhận tên nhóm dài không làm tràn ngang. Có ảnh Light/Dark. |
| Web Push mô phỏng trên staging | PASS | Chrome nhận sự kiện mô phỏng, chỉ hiện thông báo chung và dữ liệu điều hướng. Kiểm thử API dùng bên gửi mô phỏng để xác minh phạm vi người nhận và phiên. |
| Đăng ký Web Push thật | BLOCKED | Chrome headless trả AbortError khi đăng ký dịch vụ push. Chưa có bằng chứng truyền qua nhà cung cấp tới trình duyệt hoặc điện thoại. |
| Nút cập nhật PWA trên staging | PASS | Trên profile Chrome riêng, worker chờ cài được kích hoạt từ nút cập nhật, trang tải lại và giữ phiên hợp lệ. |
| Chuyển giữa hai gói PWA trên staging | FAIL | Lần chạy qua thời điểm đổi gói hết thời gian chờ. Đổi hai gói thật và dọn cache cũ đạt trên localhost. |
| Safari, Chrome Android và iPhone/Android thật | BLOCKED | Chưa có thiết bị để kiểm tra cài đặt, standalone, bàn phím, safe-area, tiếp tục sau chạy nền, Wi‑Fi/4G/5G và thông báo khi app đóng. |
| Đóng trình duyệt với khôi phục phiên | FAIL | Chrome và Edge giữ phiên khi bật session restore, HTTP 200. Chế độ đóng/mở mặc định trả 401. Safari chưa kiểm thử. |

## Triển khai, dữ liệu và rollback

- Staging https://151.246.214.55/. Backend Day 14 từ commit **3922e09**, frontend cuối từ **1bc70e8**. Migration hiện hành là **0009_push_subscriptions** và SQLite trả integrity_check = ok.
- Gói backend và frontend ban đầu có SHA-256 **8521b3dcebb3f0a7d99d8f00590251800fa2207db139273fa07e02af361da9c6**. Gói frontend sửa viewport có SHA-256 **dc4178e9bc7891446e50cfcb8b12a2fb4c4439184aaecdba72907053074886e6**.
- Snapshot mã hóa trước triển khai là **snapshot-20261214T074545Z**, lúc 14:45:45 UTC+7. Restore sang thư mục riêng đã kiểm tra tính toàn vẹn và byte tệp. So sánh hàng dữ liệu xác nhận giữ 29 tài khoản, 13 hội thoại, 45 bản ghi thành viên, 7 hồ sơ nhóm, 142 tin nhắn, 29 tài liệu và 1 bản ghi ẩn tin. Quy trình restore thu hồi các phiên cũ nên người dùng có thể cần đăng nhập lại.
- Trạng thái rollback đầy đủ lưu tại **/root/securechat-day14.GnHZedOR**, kèm snapshot, cấu hình môi trường và cấu hình NGINX cũ. Dữ liệu Day 13 gốc vẫn có trên VPS. Bản vá frontend được đổi thư mục tĩnh nguyên tử, bản trước nằm ở **apps/web/dist-before-1bc70e8** trong release Day 14. Rollback riêng frontend giữ cơ sở dữ liệu đang chạy.
- Ảnh, video và tin nhắn phát sinh trong nghiệm thu là dữ liệu tổng hợp. Checklist Word và ảnh màn hình nằm trong thư mục cục bộ **.verification/day14**.

## Quyết định

**GO staging cho kiểm thử thủ công. NO-GO production.** Nghiệm thu còn thiếu Web Push thật, xác nhận đổi hai gói PWA trong lần phát hành staging, Safari và thiết bị di động thật. Chính sách yêu cầu đăng nhập lại sau khi đóng trình duyệt còn vướng chế độ khôi phục phiên Chrome và Edge.
