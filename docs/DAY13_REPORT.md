# SecureChat Lite · Báo cáo Day 13

**14/12/2026 · Bản Day 13 được kiểm thử trên môi trường cách ly.** VPS `https://151.246.214.55/` vẫn phục vụ bản Day 12 cho dữ liệu giả. Chờ phiên SSH đã ghim host key để tạo backup mới, triển khai và kiểm chứng sau triển khai. Chưa nhận được nội dung báo cáo thủ công 98 ca ngày 13/12/2026, nên bảng dưới chỉ ghi các ca có ID được cung cấp và bằng chứng quan sát được.

Commit mã nguồn phát hành `8600722ca9edf29f9796c62045525124005017b7`. Repository chưa có commit ban đầu, nên `dbec878a716fa0d62cddb679c67ce16dee619e17` ghi bộ mã hiện có và phần triển khai Day 13. Gói `securechat-lite-day13.zip` tại `.verification/day13/final/` có SHA-256 `3195de5003d825ee6f0f50ebdc8c1a12db060cb3ca1f491bbc02e0326736f088`, đã kiểm CRC và toàn bộ 100 mục manifest.

## Thay đổi và nguyên nhân

| Phạm vi | Hiện trạng trước sửa | Thay đổi Day 13 |
| --- | --- | --- |
| Phiên | Cookie có `Max-Age` bằng thời hạn phiên máy chủ. | Cookie theo phiên trình duyệt, vẫn `HttpOnly`, `SameSite=Lax` và `Secure` trên HTTPS. TTL, băm token, thu hồi khi đăng xuất/khóa/reset và giới hạn đăng nhập vẫn ở backend. Đổi mật khẩu cá nhân xác minh mật khẩu cũ dưới giới hạn đăng nhập và thu hồi mọi phiên. |
| Tin nhắn | API chưa có hợp đồng cho reply, forward, chỉnh sửa và xóa theo người dùng. | Bổ sung reply kèm nguồn đã kiểm quyền, forward sao chép nội dung và mã hóa file lại cho đích, sửa/thu hồi giới hạn người gửi, xóa riêng theo tài khoản và cập nhật WSS. Hiển thị thời gian địa phương và ngày, menu chuột phải/nhấn giữ, tìm emoji Unicode. |
| Nhóm | Thời điểm vào nhóm hiện tại làm mất quyền đọc cả khoảng hợp lệ trước đó. Ảnh nhóm chỉ dùng URL asset. | Thành viên đang hoạt động có thể đọc những khoảng đã được cấp quyền; khoảng vắng mặt bị chặn. Thành viên rời/xóa bị từ chối truy cập hiện tại. Ảnh tải lên được giới hạn, re-encode và mã hóa, route chỉ cấp cho thành viên đang hoạt động. Chủ nhóm có quyền thay đổi. |
| Tệp | Ảnh/tệp phải lần lượt đi qua upload, kiểm định dạng, scanner và ghi mã hóa. Download gom blob mà thiếu tiến trình, hủy và kiểm hash ở client. | Hiển thị trạng thái tiến trình, hủy và gửi lại bằng khóa idempotency. So sánh SHA-256 do trình duyệt tính trước upload và sau download, hỗ trợ tải MP4, giữ nguyên byte gốc. Download rà lại quyền khi stream và client từ chối lưu khi hash hoặc kích thước sai. |
| Mất mạng | Socket reconnect theo backoff khi nhận sự kiện đóng. Kết nối TCP treo hoặc chuyển mạng có thể chưa báo đóng. | Thêm xử lý online/offline, heartbeat và timeout; socket mới tự đồng bộ danh sách và trang tin gần nhất. Giữ bản nháp đang mở, gửi lại với cùng khóa idempotency khi nội dung chưa đổi. |
| Quản trị | Backend có kiểm tra role độc lập; frontend đưa Member về phần chat khi nhập hash quản trị. | Member nhận trạng thái từ chối khi vào URL quản trị trực tiếp hoặc qua hash. Giữ các thao tác quản trị, thu hồi phiên riêng và kiểm quyền hội thoại/tệp với Admin như mọi người dùng. |

Khôi phục phiên trình duyệt có thể khôi phục cả session cookie. Máy chủ web không có tín hiệu chuẩn để phân biệt trường hợp đó với reload hợp lệ. Báo cáo theo kết quả từng trình duyệt và chế độ. Thu hồi chỉ tác động trong ứng dụng, bản sao đã được tải hoặc lưu ngoài ứng dụng vẫn có thể tồn tại. [MDN Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie) · [Microsoft Edge RestoreOnStartup](https://learn.microsoft.com/en-us/deployedge/microsoft-edge-browser-policies/restoreonstartup)

Chrome và Edge desktop đều PASS khi F5 và khi đóng hẳn rồi mở lại ở chế độ mặc định (`/api/auth/me` trả `401` sau khi mở lại). Cả hai **FAIL yêu cầu đăng nhập lại khi bật khôi phục phiên** (`200`). Safari **BLOCKED** do chưa có thiết bị thực. Chế độ mô phỏng viewport không được dùng làm bằng chứng cho Safari hoặc Chrome Android.

## Bằng chứng kiểm thử

Đã đo trên bản Day 12 đang phục vụ staging bằng PNG giả 4.918.158 byte. Upload 1.335 ms, trong đó 848 ms đến lúc máy kiểm thử hoàn tất ghi vào socket và 487 ms từ lúc ghi xong đến khi đọc xong phản hồi. Download 654 ms, SHA-256 khớp. Đây là một lần đo từ máy kiểm thử. Phần chờ có thể bao gồm truyền nốt dữ liệu, xử lý scanner và ghi mã hóa. Day 13 ghi thời gian theo từng pha khi upload vượt một giây để đo trên VPS sau triển khai.

| ID | Kết quả | Bằng chứng và giới hạn |
| --- | --- | --- |
| TC20 | PASS local | Giờ/phút, ngày và múi giờ cấu hình trong bài kiểm thử trình duyệt với dữ liệu giả. |
| TC47 | PASS local | Hồi quy quyền file trực tiếp, khoảng vắng mặt, truy cập sau tham gia lại và quyền độc lập của bản forward. |
| TC59 | PASS local | Kiểm URL quản trị trong trình duyệt và API trả `403` cho Member. |
| TC60 | BLOCKED | Trình duyệt desktop có kiểm giao diện mô phỏng 390 × 844. Cần Chrome Android trên thiết bị thật. |
| TC70 | PASS Day 12 staging | Kết nối thực dùng TLS 1.3, SAN IP `151.246.214.55`, CA Let's Encrypt, hết hạn 01:33:44 ngày 19/12 giờ Bangkok. HTML live vẫn tải bundle Day 12 `index-C9WwKxRA.js`. |
| TC71 | PASS local | Hồi quy nội dung mã hóa, không thấy plaintext trong bản sao DB, phản hồi qua tài khoản có quyền. |
| TC81 | BLOCKED Day 13 staging | EICAR đã bị chặn bởi ClamAV thật trên Day 12. Day 13 chờ xác minh sau deploy. |
| TC82 | PASS local | Kiểm log tổng hợp xác thực và phản hồi validation với mật khẩu/token tổng hợp. Nhật ký VPS Day 13 chưa kiểm. |
| TC89 | BLOCKED Day 13 staging | Day 12 có bằng chứng tự khởi động sau reboot. Day 13 cần kiểm unit thực tế sau triển khai. |
| TC90 | BLOCKED Day 13 staging | Day 12 đã chạy backup/restore, timer đã tự khởi động. Chưa có bằng chứng job Day 13 chạy đúng lịch. |
| TC92 | PASS mô phỏng / BLOCKED VPS | Script đo đĩa và RAM trả mã 0 ở ngưỡng 384 MiB, phát cảnh báo và trả mã 1 ở ngưỡng 3.000 MiB với số đo RAM giả 2.048 MiB. Chờ bật timer và xác minh journal trên VPS. |

Hồi quy backend đạt **164/164**, và nhóm chức năng liên quan chạy lại **25/25** sau cập nhật quyền lịch sử. Các ca mới bao gồm forward văn bản và tệp, avatar giới hạn quyền, MP4 với mẫu cấu trúc tổng hợp, đổi mật khẩu, log và migration dữ liệu. `npm audit` trả 0 advisory cho các dependency được quét. Bộ E2E trên Chrome và Edge qua đăng nhập/F5, chặn Member vào quản trị, emoji, mốc ngày/giờ, reply/edit, reconnect qua ngắt mạng mô phỏng, forward/hide/recall, nhấn giữ mô phỏng và tải lên/xuống tệp tên Unicode với byte khớp. Lượt chạy dùng profile và dữ liệu giả, không đại diện cho chuyển Wi-Fi/4G/5G hoặc thiết bị thật.

Traceback ở lượt chẩn đoán đầu từng hiện thông tin đăng nhập của một fixture tạm trong DB kiểm thử cách ly. Các lượt xác minh sau đã tắt traceback và không đưa giá trị fixture vào tài liệu hoặc Git. SHA-256 của SQLite mặc định vẫn khớp Day 12.

## Tệp thay đổi

- API và dịch vụ `apps/api/app/api/{auth,chat,chat_limits,groups,attachments}.py`, `apps/api/app/services/{chat,groups,attachments,file_types,realtime,upload_form}.py`.
- Lược đồ và lưu trữ `apps/api/app/models/chat.py`, `apps/api/app/schemas/{auth,chat}.py`, `apps/api/app/core/encryption.py`, `apps/api/app/{main,backup}.py`, `apps/api/migrations/versions/0008_message_actions.py`.
- Giao diện `apps/web/src/components/{ChatComposer,ChatThread,EmojiPicker,ForwardDialog,GroupEditor,GroupInfoPanel,MessageAttachment,MessageTimeline,PasswordDialog}.tsx`, `apps/web/src/layouts/ChatLayout.tsx`, `apps/web/src/pages/AdminPage.tsx`, `apps/web/src/main.tsx`, `apps/web/src/styles/chat.css`, `apps/web/src/types/chat.ts`.
- Client và reconnect `apps/web/src/services/{attachments,auth,chat,groups}.ts`, `apps/web/src/hooks/useChatSocket.ts`.
- Kiểm thử `apps/api/tests/{test_attachments,test_auth,test_day13,test_groups}.py`, `apps/web/tests/day13-e2e.mjs`, `apps/web/{package.json,package-lock.json}`, `scripts/run_day13_e2e.py`.
- Triển khai và vận hành `deploy/linux/install-day13.sh`, `deploy/linux/check-resources.sh` và `deploy/linux/securechat-lite-resource-check.{service,timer}`, cùng báo cáo này.

## Security audit và giới hạn phát hành

Baseline Day 12 gồm **151 PASS, 0 FAIL, 13 BLOCKED, 3 NOT TESTED** trên 167 kiểm soát. Day 13 chưa gán lại trạng thái chính thức của 167 kiểm soát khi chưa có lượt retest VPS. B01–B10 giữ BLOCKED theo phép thử gốc và có hồi quy phòng thủ tương ứng khi khả dụng. N04 còn bằng chứng lớp volume nhà cung cấp, N06 còn điện thoại thật, N08 còn retention, kho recovery ngoài VPS và bằng chứng timer/cảnh báo sau triển khai. N01, N02, N09 vẫn NOT TESTED theo định nghĩa gốc. E2EE chưa triển khai. Tiến trình backend được cấp quyền vẫn có thể giải mã. [Ma trận Day 12](security/SECURITY_RETEST_RESULTS.md)

## Backup, triển khai và rollback

Gói dùng lại frontend build cùng origin và wheelhouse CPython 3.14 từ Day 12. Migration `0008_message_actions` thêm cột/tables/index, giữ lại dữ liệu cũ. Installer kiểm SHA-256 trước giải nén, ghi lại cấu hình đang dùng, dừng riêng backend, tạo backup mã hóa mới, diễn tập restore và migration trên bản sao, rồi đổi cấu hình và symlink. Bundle nguồn, dữ liệu Day 12 và trạng thái rollback được giữ. Rollback chuyển lại cặp release và DB/uploads Day 12 đã lưu. Mọi dữ liệu phát sinh trong bản sao Day 13 còn nguyên cho đối soát. Chưa thực hiện các thao tác này trên VPS Day 13. [Installer](../deploy/linux/install-day13.sh) · [Rollback](ROLLBACK.md)

## Checklist xác minh thủ công

- Dùng Test01, Test02 và Admin01 từ hộp thoại DPAPI Day 12. Thử gửi tin riêng, reply, forward file, edit, xóa riêng và recall khi mở trên hai thiết bị.
- Chrome Android và Safari thật kiểm nhấn giữ, emoji, ảnh nhóm, múi giờ, tải xuống/hủy và chất lượng ảnh. Lặp khi chuyển Wi-Fi, 4G và 5G.
- Thử F5, đóng hết trình duyệt và mở lại với/không bật khôi phục phiên. Ghi phiên bản, cấu hình và kết quả thực tế.
- Sau triển khai, đối chiếu dữ liệu cũ, chạy upload 4,7 MiB qua scanner, kiểm EICAR an toàn, journal, timer, biên bản restore và cảnh báo tài nguyên. Phiên cũ bị thu hồi theo cơ chế restore, các tài khoản và mật khẩu giữ trên bản sao dữ liệu.

**Quyết định hiện tại:** GO cho tiếp tục phát triển và kiểm thử local. **NO-GO cho nghiệm thu bản Day 13 trên staging** đến khi có triển khai và bằng chứng VPS. Dữ liệu thật và sử dụng chính thức **NO-GO**.
