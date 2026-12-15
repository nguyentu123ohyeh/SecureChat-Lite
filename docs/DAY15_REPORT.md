# SecureChat Lite · Day 15

Ngày 15/12/2026 (UTC+7). Phạm vi kiểm thử là dữ liệu tổng hợp. Bản đang chạy trên staging được theo dõi riêng với gói Day 15 đã dựng local.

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
| Day 15 trên VPS | BLOCKED | HTTPS health trả OK và hash worker công khai khớp Day 14. Control socket SSH chưa tồn tại và đăng nhập không tương tác bị từ chối. Chưa tạo snapshot Day 15 trên VPS hoặc chuyển release. |
| Web Push thực tế và thiết bị di động | BLOCKED | Không có bằng chứng giao qua dịch vụ push đến iPhone hoặc Android. Safari, Chrome Android, cập nhật trên PWA đã cài trên staging, mở tin từ thông báo hệ điều hành và thử chạy nền còn chờ thiết bị thật. |
| Khôi phục phiên trình duyệt | FAIL | Chrome và Edge local trả HTTP 200 khi bật khôi phục phiên, HTTP 401 khi đóng mở ở chế độ mặc định. Đây là giới hạn từ baseline Day 14 còn tồn tại. |
| Kiểm thử thủ công bổ sung | NOT TESTED | Kéo thả và dán ảnh trên thiết bị thật, âm thanh hệ điều hành, cùng toàn bộ ma trận archive, mute và chuyển tiếp lô vẫn cần kiểm thử bằng checklist. |

## Giới hạn và quyết định

- Xem trước nội tuyến hỗ trợ ảnh, MP4 và TXT tới 256 KiB. PDF, Office và tệp nén có thể tải qua luồng kiểm tra quyền và checksum. Xem trước trực tiếp các định dạng này chưa được triển khai.
- Mã nguồn Day 15 ở **84f8683**, bản dựng cuối ở **81cd901**. SHA-256 của gói staging là **4e7025b9bcd65eb2223cec4b5c5d5a1728f78eb413f19de7a2120587ed2ecbe3**. Gói đã qua kiểm tra allowlist, cú pháp Python, checksum từng tệp và dấu hiệu dữ liệu nhạy cảm.
- Ảnh desktop và mobile chụp từ trình duyệt chạy bản local với dữ liệu giả. Tệp **DAY15_CHECKLIST.docx** và ảnh nằm trong **.verification/day15**.
- **GO để triển khai staging sau khi có SSH xác thực** và hoàn tất snapshot/restore trên VPS. **NO-GO nghiệm thu staging và production** tại thời điểm báo cáo.
