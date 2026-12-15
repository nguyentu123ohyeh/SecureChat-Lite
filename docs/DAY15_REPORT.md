# SecureChat Lite · Day 15

Ngày 15/12/2026 (UTC+7). Commit **81cd901** đang chạy tại [staging SecureChat Lite](https://151.246.214.55/). Phạm vi kiểm thử là dữ liệu tổng hợp.

## Thay đổi đã thực hiện

| Ưu tiên | Tính năng |
| --- | --- |
| P0 | Nhập @ để chọn thành viên theo tên hoặc username bằng chuột, bàn phím hoặc cảm ứng. Backend lưu liên kết tài khoản, kiểm tra thành viên đang hoạt động, giới hạn số mention và chỉ cho chủ nhóm hoặc quản trị nhóm dùng @all. |
| P0 | Hoạt động tạo nhóm, thêm, xóa, rời nhóm, đổi tên, đổi ảnh, đổi quyền, chuyển chủ, ghim và bỏ ghim tạo hàng hệ thống trong lịch sử. Người dùng thường không thể gửi hoặc sửa một hàng với kiểu hệ thống. |
| P0 | Nhiều tin ghim theo hội thoại, ghim im lặng, mở tin gốc, danh sách ghim, bỏ ghim riêng hoặc toàn bộ. Thu hồi gỡ tin khỏi danh sách ghim. Các truy vấn ghim và tìm kiếm đều kiểm tra phiên, thành viên hiện tại và thời kỳ xem lịch sử. |
| P0 | Tìm toàn hệ thống theo người, nhóm, tin nhắn và tên tệp. Tìm trong hội thoại theo người gửi, ngày, loại nội dung và mention. Tìm kiếm xử lý tiếng Việt có/không dấu, tiếng Trung và tiếng Anh. Kết quả dùng con trỏ và hiển thị số khớp trong phần đã quét. |
| P1 | Kho hội thoại có thành viên, quản trị viên, ghim, ảnh, video, tài liệu và link. Có ghim hội thoại, Saved Messages riêng, xác nhận đã đọc và danh sách người đọc chỉ cho người gửi. |
| P2 | Chọn nhiều tin để xóa riêng hoặc chuyển tiếp, chọn nhiều hội thoại đích, lưu trữ, đánh dấu chưa đọc, tắt thông báo, kéo thả và dán ảnh. Trạng thái online chỉ hiện trong chat riêng nếu đối phương chọn chia sẻ. |
| P2 | Thông báo chung cho tin mới, mention, thêm nhóm và ghim. Web Push kiểm tra quyền ngay trước gửi, hỗ trợ tắt tiếng theo hội thoại, tùy chọn âm thanh, badge và deep link có xác thực đến tin cụ thể. PWA có nút kiểm tra cập nhật và theo dõi bản đang chờ. |

## Quyền và dữ liệu

- Migration **0010_advanced_messaging** thêm bảng hoạt động, mention, ghim, tùy chọn hội thoại và Saved Messages. Các tin hệ thống lưu bằng cùng cơ chế mã hóa như tin thường.
- Tìm kiếm quét tối đa 60 tin mỗi trang, giải mã trong bộ nhớ và kiểm tra quyền ở truy vấn. Tên tệp dùng dữ liệu đã có trong mô hình lưu tệp. Không có chỉ mục plaintext mới.
- Ghim, xem người đọc, tìm kiếm và tải tệp dùng phiên đang xác thực. Kho hội thoại có thể mở tài liệu qua luồng xem trước và tải xuống hiện có. Saved Messages chỉ có một thành viên, các API quản trị nhóm từ chối truy cập hội thoại này.
- Service Worker chỉ cache tài nguyên tĩnh và trang ngoại tuyến. Tùy chọn âm thanh của thiết bị là giá trị boolean lưu riêng. Thông báo hệ điều hành dùng nội dung chung, không chứa tên người gửi hoặc nội dung tin.
- Ghim hội thoại sắp theo lần ghim mới nhất của từng tài khoản. @all có thời gian chờ theo nhóm. Chỉnh sửa giữ các liên kết mention cũ còn xuất hiện và không phát lại thông báo mention.

## Kiểm thử và triển khai

| Hạng mục | Kết quả | Bằng chứng |
| --- | --- | --- |
| Unit, integration và hồi quy API | PASS | 173/173 pytest. Các ca Day 15 xác nhận @all theo vai trò, liên kết mention theo ID, giới hạn gửi, hàng hệ thống mã hóa, ghim theo thời kỳ thành viên, tìm toàn hệ thống, Saved Messages, quyền trạng thái online và xác nhận đã đọc. |
| Chrome và Edge local | PASS | E2E desktop và viewport cảm ứng 390 px với hoạt động nhóm, mention bằng bàn phím, ghim, tìm theo mention, ghim hội thoại riêng, lưu ghi chú, xem trước TXT có SHA-256 và hồi quy nhắn tin Day 13/14. |
| Cập nhật PWA và push mô phỏng local | PASS | Chrome tải bản Day 14 rồi cài Day 15 từ worker đang chờ. Cache cũ được dọn. Sự kiện push mô phỏng hiện nội dung chung, mặc định im lặng và mang mã hội thoại cùng mã tin. |
| Backup, restore và migration local | PASS | Tạo snapshot mã hóa ở schema Day 14, restore sang thư mục riêng, chạy Alembic lên 0010 và kiểm tra không có schema lệch. Hàng dữ liệu, ciphertext và byte tệp thử khớp sau restore. |
| Triển khai VPS | PASS | SSH xác thực với UID 0. Unit triển khai kết thúc thành công. HTTPS health trả OK, toàn bộ tài nguyên frontend khớp SHA-256 gói dựng từ 81cd901. NGINX, SecureChat Lite, ClamAV và hai timer backup/chứng chỉ đang hoạt động. |
| Phục hồi và dữ liệu cũ trên VPS | PASS | Snapshot mã hóa lúc 10:48:14 UTC+7 đã phục hồi vào thư mục riêng. Alembic hiện ở 0010, không lệch schema. SQLite integrity check đạt, foreign key check sạch. Đối chiếu theo từng hàng và SHA-256 của 33 tệp mã hóa đạt. |
| Staging API và WSS | PASS | Ba tài khoản DPAPI đăng nhập đúng quyền. Member bị từ chối API quản trị, Admin01 bị từ chối chat riêng ngoài quyền. Mention, @all, ghim im lặng/có báo, thu hồi, quyền lịch sử khi rời/vào lại nhóm, các loại hoạt động nhóm, bộ lọc, typing theo WSS, xác nhận đọc, Saved Messages và tùy chọn hội thoại đạt. Đã kiểm tra SHA-256 tải xuống của sáu tệp cũ. |
| Chrome và Edge trên staging | PASS | Desktop và viewport cảm ứng 390 px. Mention bàn phím, ghim, tìm kiếm, kho hội thoại, xem trước TXT, chuyển tiếp nhiều tin tới hai đích và xóa riêng đạt. Kéo thả/dán tệp đạt với sự kiện trình duyệt mô phỏng. |
| PWA staging | PASS | Kiểm tra cache chỉ có tài nguyên tĩnh. Push mô phỏng hiện nội dung chung, mặc định im lặng và mang đúng ID tin. Edge mở deep link được cấp quyền, nhận worker chờ trong profile cô lập và giữ phiên sau cập nhật. Chuyển từ gói cũ Day 14 sang gói mới đã xác minh trên localhost. |
| Web Push thực tế và thiết bị di động | BLOCKED | Chrome headless trả AbortError khi đăng ký Web Push thật. Safari, Chrome Android, cài đặt/cập nhật trên thiết bị thật, mở tin từ thông báo hệ điều hành và chạy nền cần kiểm tra thực tế. |
| Khôi phục phiên trình duyệt | FAIL | Chrome và Edge local trả HTTP 200 khi bật khôi phục phiên, HTTP 401 khi đóng mở ở chế độ mặc định. Đây là giới hạn từ baseline Day 14 còn tồn tại. |
| Kiểm thử thủ công bổ sung | NOT TESTED | Clipboard/kéo thả từ hệ điều hành, âm thanh, đổi mạng và bàn phím trên thiết bị thật. Checklist có các ca cần tái kiểm tra. |

## Backup, tính liên tục và rollback

- Snapshot trước triển khai là **snapshot-20261215T034814Z**. Tệp **backup.scbackup** được mã hóa và có quyền **0600**. Restore kiểm tra quyền giải mã, byte tệp và tính toàn vẹn SQLite trước khi chạy migration.
- Giữ đủ **29 tài khoản, 13 hội thoại, 45 bản ghi thành viên, 7 hồ sơ nhóm, 149 tin nhắn, 33 tài liệu và 1 bản ghi ẩn tin**. Đối chiếu thực hiện trước các thao tác kiểm thử mới. Các ca nghiệm thu có tạo thêm nhóm, tin nhắn và tệp tổng hợp riêng trên staging.
- Release hiện hành là **/opt/securechat-lite/releases/day15-4e7025b9bcd6**. Hồ sơ rollback **/root/securechat-day15.Z6x8HIkX** lưu đường dẫn release cũ, cấu hình cũ và vị trí snapshot. Release Day 14 và dữ liệu nguồn vẫn còn trên VPS. Đã xác minh restore vào thư mục riêng. Chưa chuyển staging ngược về Day 14.
- **test01**, **test02** và **admin01** đăng nhập thành công bằng thông tin hiện lưu trong Windows DPAPI. Mật khẩu không đổi nên không cần ghi lại DPAPI. Restore thu hồi phiên trước triển khai, vì vậy có thể cần đăng nhập lại.
- Kiểm tra journal từ khi triển khai không tìm thấy ba mật khẩu DPAPI, token của phiên kiểm tra hoặc các chuỗi tin nhắn tổng hợp đã lấy mẫu.

## Giới hạn và quyết định

- Xem trước nội tuyến hỗ trợ ảnh, MP4 và TXT tới 256 KiB. PDF, Office và tệp nén có thể tải qua luồng kiểm tra quyền và checksum. Xem trước trực tiếp các định dạng này chưa được triển khai.
- Mã nguồn Day 15 ở **84f8683**, bản dựng cuối ở **81cd901**. SHA-256 của gói staging là **4e7025b9bcd65eb2223cec4b5c5d5a1728f78eb413f19de7a2120587ed2ecbe3**. Gói đã qua kiểm tra allowlist, cú pháp Python, checksum từng tệp và dấu hiệu dữ liệu nhạy cảm.
- Ảnh staging được chụp trên Chrome và Edge với dữ liệu tổng hợp. Ảnh mobile dùng giả lập 390 CSS px. Tệp **DAY15_CHECKLIST.docx** và ảnh nằm trong **.verification/day15**.
- **GO staging cho kiểm thử thực tế. NO-GO production.** Các điểm còn mở gồm Web Push thực tế, kiểm thử thiết bị thật, chế độ khôi phục phiên trình duyệt và xem trước PDF/Office.
