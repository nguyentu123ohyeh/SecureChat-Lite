# SecureChat Lite · Phòng ban, thư mục và trải nghiệm mobile

Ngày 22/12/2026. Baseline staging là frontend `4d3db5a`, backend `6936e6e`, schema `0011_notification_controls`. Kiến trúc hiện hành đã có bộ lọc Cá nhân/Nhóm/Lưu trữ, API nhóm, quyền theo kỳ tham gia, WSS, Push và PWA. Repo chưa có một mô hình phòng ban hoặc thư mục cá nhân riêng. Không tìm thấy `AGENTS.md` trong đường dẫn từ gốc workspace tới các ứng dụng.

## Thay đổi

- Admin hệ thống quản lý thông tin, thành viên, quản lý phòng ban, liên kết nhóm, thứ tự và lưu trữ. Quản lý phòng ban có quyền xem thành viên của phòng. Quyền quản trị nhóm và quyền đọc lịch sử vẫn theo kỳ tham gia hiện có. Liên kết phòng ban không cấp thêm quyền chat và lưu trữ phòng ban không xóa nhóm, tin nhắn hay tệp.
- Thư mục cá nhân hỗ trợ tạo, sửa, sắp xếp, xóa và gán một hội thoại vào nhiều thư mục. Danh mục đồng bộ giữa thiết bị qua WSS, badge dùng số chưa đọc thực tế, tab đang chọn được ghi nhớ theo tài khoản trên trình duyệt.
- Mobile có header liền, avatar tròn, bubble dịu màu, nút thao tác từng tin ẩn khi không dùng bàn phím, menu nhấn giữ trong viewport, preview tin ghim gọn và nút đổi tin ghim. Khi đọc lịch sử, tin mới không kéo cuộn về cuối. Highlight tìm kiếm và tin ghim mờ dần trong 1,6 giây, có nhánh reduced motion. Composer giữ nháp và chặn submit khi IME còn phiên soạn.
- Giao diện quản trị phòng ban được tải theo route. Truy vấn danh sách gom việc tìm tin nhắc chưa đọc vào truy vấn sẵn có, giữ điều kiện lọc tin đã ẩn, thu hồi và kỳ tham gia.

## Bằng chứng

- Chrome và WebKit kiểm tra giao diện quản trị phòng ban, vai trò quản lý, thư mục đồng bộ hai thiết bị, badge WSS, nhấn giữ và 12 tổ hợp viewport/theme. Bộ hồi quy Chrome, Edge và WebKit kiểm tra chat riêng/nhóm, phân quyền, file, reply, forward, mention, pin, recall, IME, bàn phím giả lập, reconnect và PWA.
- TypeScript và Vite PASS. Bài nâng cấp cache/rollback PWA PASS trong lab. Bài Worker kiểm tra quyền và nội dung thông báo, không thay cho Push trên iPhone/Android thật.
- Đo 20 mẫu bằng Chrome loopback, fixture 1.200 tin nhắn. Mở hội thoại p95 từ 75,50 ms ở bản cũ lên 89,80 ms ở bản giao diện mới. Khung cuộn p95 tương ứng 19,80 → 18,60 ms. Các phép đo chịu biến động tài nguyên máy Windows, không đại diện độ trễ WAN.
- Bài riêng có thêm 160 nhóm trên cùng fixture. Sau khi gộp truy vấn tin nhắc, API danh sách p95 từ 360,00 xuống 67,10 ms, mở danh sách 1.453,04 → 211,93 ms và realtime 1.424,50 → 164,16 ms. Đây là các lượt đo loopback riêng, không phải đo tải VPS.
- Trình duyệt trên VPS kiểm tra HTTPS, WSS xác thực, Member bị từ chối ở API quản trị, đồng bộ thư mục thật và tải bản tệp TXT cũ trùng byte. Thư mục thử tạm đã được gỡ. Ảnh bằng chứng ở `.verification/organization/screenshots`.

## Triển khai và phần còn lại

- Backup mã hóa đã restore cách ly với 2 tệp. Ứng dụng mới và bản rollback cũ tương thích đã khởi động trên bản restore sau migration. Đối chiếu dữ liệu ngay trước/sau migration trên database staging khớp, gồm tài khoản, phiên, hội thoại, kỳ tham gia, tin nhắn và tệp. Đến thời điểm kiểm tra, staging có 13 tài khoản, 3 hội thoại, 16 tin nhắn và 2 tệp đính kèm.
- Frontend được phát hành từ `7dfd58f`, cache `securechat-static-894140e343fa2a65`. Bản tối ưu truy vấn chỉ đổi backend nên tiếp tục phục vụ cùng artifact frontend. Số phiên bản đang chạy được công bố tại `/release.json` và `/api/release`.
- Schema `0013_chat_organization` chỉ bổ sung bảng. Rollback dùng bản ứng dụng đã được kiểm thử với schema hiện tại và giữ nguyên dữ liệu mới.
- Push, badge cấp hệ điều hành, bàn phím thật và cuộn trên Safari iOS/Chrome Android cần nghiệm thu thiết bị. Chưa có soak riêng để kết luận về rò rỉ bộ nhớ dài hạn. Vite còn cảnh báo chunk PDF.
- Bổ sung 16 ca ở [UAT phòng ban và mobile](UAT_ORGANIZATION_MOBILE.md). Bản checklist 251 ca chưa tìm thấy theo tên hoặc đường dẫn trong repo. Phần bổ sung giữ mã `ORG-*` riêng và không sửa các tài liệu UAT hiện có.
