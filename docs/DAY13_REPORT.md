# SecureChat Lite · Báo cáo Day 13

**14/12/2026 · Bản Day 13 đang chạy trên `https://151.246.214.55/`, chỉ phục vụ staging dữ liệu giả.** Đã xác thực SSH bằng host key ghim, kiểm backup/restore trước chuyển release, áp dụng `0008_message_actions` trên bản sao và nghiệm thu trực tiếp sau triển khai. Chưa nhận được nội dung báo cáo thủ công 98 ca ngày 13/12/2026, nên các ID dưới đây dựa trên yêu cầu và bằng chứng đã thu.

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

Chrome và Edge desktop đều PASS khi F5 và khi đóng hẳn rồi mở lại ở chế độ mặc định (`/api/auth/me` trả `401` sau khi mở lại). Cả hai **FAIL yêu cầu đăng nhập lại khi bật khôi phục phiên** (`200`) trong local và Chrome lặp lại đúng kết quả đó trên VPS. Edge trên VPS xác minh WSS `101`, Light/Dark và viewport mô phỏng 390 × 844. Safari và Chrome Android thật **BLOCKED** do chưa có thiết bị thực.

## Bằng chứng kiểm thử

Mốc Day 12 với PNG giả 4.918.158 byte là 1.335 ms upload và 654 ms download. Hai lượt Day 13 dùng cùng byte PNG lần lượt là 10.629/695 ms và 7.398/602 ms (upload/download), cả hai khớp SHA-256. Journal ghi pha nhận dữ liệu 10.505/7.159 ms, kiểm định dạng 2/1 ms, scan 14/18 ms và lưu 26/30 ms. Pha nhận chiếm phần lớn thời gian của hai lượt đo. Cần đo thêm trên mạng khác để tìm nguyên nhân của chênh lệch với Day 12.

| ID | Kết quả | Bằng chứng và giới hạn |
| --- | --- | --- |
| TC20 | PASS staging | Chrome thật định dạng giờ/phút, ngày và múi giờ cấu hình trong bài E2E. |
| TC47 | PASS staging | Chặn URL file với người ngoài và ẩn danh. Sau khi vào lại chỉ thấy khoảng lịch sử đã được cấp quyền. Bản tệp chuyển tiếp có quyền truy cập độc lập. |
| TC59 | PASS staging | Chrome nhận từ chối ở URL quản trị trực tiếp và hash. API trả `403` cho Member. |
| TC60 | BLOCKED | Trình duyệt desktop có kiểm giao diện mô phỏng 390 × 844. Cần Chrome Android trên thiết bị thật. |
| TC70 | PASS staging | TLS 1.3, SAN IP `151.246.214.55`, CA Let's Encrypt, hết hạn 01:33:44 ngày 19/12 giờ Bangkok. WSS `101` và bundle Day 13 `index-CoojNIAu.js` đã xác minh. |
| TC71 | PASS staging | Ciphertext gốc của 125 tin nhắn khớp sau migration. Restore sau triển khai xác minh tin nhắn, ảnh nhóm mã hóa và file, API cho người có quyền đọc. |
| TC81 | PASS staging | EICAR bị chặn `422`, daemon dừng thì upload trả `503`, daemon phục hồi và tệp sạch qua. |
| TC82 | PASS trong mẫu kiểm | Test local che token/mật khẩu fixture. 34 dòng journal app và error log NGINX ở cửa sổ triển khai không khớp mẫu nhạy cảm hoặc ba mật khẩu staging hiện tại. |
| TC89 | BLOCKED reboot Day 13 | NGINX, Uvicorn, ClamAV, firewall và timer đã kiểm sau đổi release. Chưa diễn tập reboot Day 13. |
| TC90 | PASS thủ công / CHỜ LỊCH | Backup và restore Day 13 bằng unit thực PASS. Job tự động đầu sau chuyển release dự kiến 09:00 ngày 15/12 giờ Bangkok. |
| TC92 | PASS staging | Timer tài nguyên được bật. Job thường thành công, bài thử ngưỡng với systemd ghi cảnh báo vào journal và trả mã 1, không làm đầy máy. |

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

Baseline 167 kiểm soát vẫn là **151 PASS, 0 FAIL, 13 BLOCKED, 3 NOT TESTED**. Lượt kiểm Day 13 thêm bằng chứng phòng thủ và vận hành, không nâng trạng thái gốc của B01–B10, N04, N06 và N08. N04 còn bằng chứng lớp volume nhà cung cấp, N06 còn điện thoại thật, N08 còn retention, kho recovery ngoài VPS và luồng chuyển cảnh báo tới người vận hành. N01, N02, N09 vẫn NOT TESTED theo định nghĩa gốc. Yêu cầu đăng nhập lại khi khôi phục phiên là một ca nghiệm thu Day 13 riêng và **FAIL**. E2EE chưa triển khai. Tiến trình backend được cấp quyền vẫn có thể giải mã. [Ma trận Day 12](security/SECURITY_RETEST_RESULTS.md)

## Backup, triển khai và rollback

Đã kiểm SHA-256 và manifest gói trên VPS. Installer dừng riêng backend, tạo backup mã hóa 40.256.180 byte, restore kiểm 20 tệp và thu hồi 16 phiên trong bản sao, rồi chạy migration `0008_message_actions`, `alembic check`, integrity và khóa ngoại. Sau chuyển release, DB giữ đủ 27 tài khoản, 11 hội thoại, 40 bản ghi thành viên, 125 tin nhắn và 20 hồ sơ tệp cũ. Bằng chứng API kiểm 3 định danh, 44 tin nhắn và SHA-256 của 3 tệp cũ qua tải xuống. Dữ liệu Day 12 còn nguyên cho rollback, trạng thái rollback ở `/root/securechat-day13.htnZ82Ja`.

Backup Day 13 sau triển khai `snapshot-20261214T070918Z` đã restore cách ly vào `restore-day13-accepted-20261214T070919Z`, xác minh 28 tệp, ciphertext ảnh nhóm, integrity, khóa ngoại và 8 phiên bị thu hồi trong bản restore. Manifest release active đạt. [Installer](../deploy/linux/install-day13.sh) · [Rollback](ROLLBACK.md)

Kiểm tra quyền Linux trên bản active xác nhận DB và keyring có mode `0600`, thư mục dữ liệu và uploads có mode `0700`. User không được cấp quyền bị chặn đọc DB/keyring, user backend không đọc được khóa backup nguồn. Mẫu dữ liệu live cuối lượt thử có ciphertext cho 142 tin nhắn, 1 ảnh nhóm và 29 tệp. Lớp mã hóa volume của nhà cung cấp vẫn chờ bằng chứng.

## Checklist xác minh thủ công

- Dùng Test01, Test02 và Admin01 từ hộp thoại DPAPI Day 12. Thử gửi tin riêng, reply, forward file, edit, xóa riêng và recall khi mở trên hai thiết bị.
- Chrome Android và Safari thật kiểm nhấn giữ, emoji, ảnh nhóm, múi giờ, tải xuống/hủy và chất lượng ảnh. Lặp khi chuyển Wi-Fi, 4G và 5G.
- Thử F5, đóng hết trình duyệt và mở lại với/không bật khôi phục phiên. Ghi phiên bản, cấu hình và kết quả thực tế.
- Sau triển khai, đối chiếu dữ liệu cũ, chạy upload 4,7 MiB qua scanner, kiểm EICAR an toàn, journal, timer, biên bản restore và cảnh báo tài nguyên. Phiên cũ bị thu hồi theo cơ chế restore, các tài khoản và mật khẩu giữ trên bản sao dữ liệu.

## Tiếp tục nghiệm thu VPS ngày 14/12/2026

- Gói phát hành 8600722 khớp SHA-256 và đang active trên VPS. Sau khi socket xác thực được mở lại, mọi bước cập nhật và kiểm kỹ thuật thực hiện qua SSH đã ghim host key.
- Đã reset `test01`, `test02`, `admin01` trên staging qua HTTPS trước khi lấy mốc backup. Phiên cũ bị từ chối, cả ba đăng nhập thành công và xác minh lại sau migration với ID/vai trò khớp. Vault Windows DPAPI đã cập nhật và hộp thoại đã mở. `Reset-Day12Login.ps1` sẽ đóng hộp thoại cũ trước khi mở hộp thoại mới ở các lần tiếp theo.
- Đã đổi mật khẩu fixture `file-peer` trong đúng SQLite kiểm thử cách ly, thu hồi một phiên và xác minh hash mới cùng integrity. Test helper đã ẩn mật khẩu và token trong biểu diễn traceback. Hai ca hồi quy có liên quan đạt, gồm kiểm sentinel trong log và quyền tệp sau khi vào lại nhóm. Nội dung traceback cũ trong lịch sử thực thi vẫn hiện diện.
- Chrome live qua chat, emoji, reply, sửa, chuyển tiếp, xóa riêng, thu hồi, nhấn giữ mô phỏng, ngắt mạng/reconnect và tải tệp Unicode. API staging kiểm phân quyền nhóm/avatar, hội thoại riêng và tệp đối với Admin ngoài nhóm, sai SHA-256/MIME, đổi mật khẩu và giới hạn sai. MP4 H.264 dài một giây được tạo từ mẫu giả, gửi, tải, đối chiếu SHA-256 và giải mã thành công. Edge runtime kiểm WSS và theme; công cụ ghi MP4 trong Edge headless lỗi nên bằng chứng MP4 lấy từ FFmpeg.
- [Checklist Word](DAY13_STAGING_CHECKLIST.docx) chỉ gồm 10 mục cần kiểm thử lại hoặc còn mở.

**Quyết định:** **GO cho tiếp tục kiểm thử staging dữ liệu giả**. Yêu cầu đăng nhập lại khi khôi phục phiên chưa đạt. Chưa nghiệm thu thiết bị vật lý và các mục vận hành còn mở. Dữ liệu thật và production **NO-GO**.
