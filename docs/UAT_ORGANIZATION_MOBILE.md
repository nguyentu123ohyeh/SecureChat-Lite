# Bổ sung nghiệm thu UAT · Phòng ban, thư mục và mobile

Các mã `ORG-*` bổ sung cho bộ UAT 251 ca. Khi ghép vào bản chính, giữ nguyên mã và kết quả lịch sử. Dùng hai tài khoản Member tổng hợp và một tài khoản Admin đã được cấp trên staging.

| Mã | Thao tác | Kết quả mong đợi |
|---|---|---|
| ORG-001 | Admin mở Quản trị → Phòng ban, tạo phòng ban, sửa tên và mô tả | Dữ liệu cập nhật trên trang quản trị và tab của thành viên |
| ORG-002 | Thêm một nhân viên vào hai phòng ban, phân vai trò quản lý ở một phòng | Hai tab xuất hiện, người quản lý xem được danh sách phòng tương ứng |
| ORG-003 | Đăng nhập Member thường và thử mở trang quản trị phòng ban | Truy cập bị từ chối. Member chỉ thấy những phòng mình tham gia |
| ORG-004 | Gán nhóm vào phòng ban, đăng nhập bằng thành viên phòng chưa tham gia nhóm | Tab hiện phòng ban, nhóm và lịch sử chưa được cấp quyền vẫn ẩn |
| ORG-005 | Bỏ nhân viên hoặc gỡ liên kết nhóm, xác nhận thao tác | Tab cập nhật. Quyền thành viên nhóm vẫn theo cơ chế nhóm hiện có |
| ORG-006 | Lưu trữ, đổi thứ tự và khôi phục phòng ban | Thứ tự cập nhật giữa hai thiết bị, lịch sử và tệp chat còn nguyên |
| ORG-007 | Tạo hai thư mục, đổi tên, sắp xếp, thêm một chat vào cả hai | Mỗi thư mục có thể chứa cùng chat. Mỗi chat chỉ góp một lần vào tổng chưa đọc của thư mục |
| ORG-008 | Mở hai thiết bị bằng cùng tài khoản, gửi tin từ Member còn lại | Mỗi thư mục liên quan hiện badge realtime, đọc trên một thiết bị làm cập nhật thiết bị còn lại |
| ORG-009 | Reload, đổi tài khoản, xóa thư mục | Reload giữ tab đã chọn theo tài khoản và trình duyệt. Xóa thư mục giữ hội thoại và tệp |
| ORG-010 | Cuộn thanh thư mục trên iPhone và Android ở hai theme | Cuộn ngang bằng chạm. Header, avatar, bubble và composer vừa màn hình |
| ORG-011 | Giữ tin để mở menu, cuộn trong lúc chạm, dùng Shift+F10 trên desktop | Nhấn giữ hoặc bàn phím mở menu trong viewport. Cuộn không mở nhầm menu |
| ORG-012 | Mở tin đã ghim hoặc kết quả tìm kiếm. Bật reduced motion | Điều hướng đúng tin, highlight nhẹ tự hết. Reduced motion hiển thị highlight tĩnh ngắn |
| ORG-013 | Đọc lịch sử rồi nhận nhiều tin, tải trang lịch sử cũ | Con trỏ cuộn giữ ổn định. Nút tin mới hiện số tin mới. Bấm nút mới về cuối |
| ORG-014 | Soạn tiếng Việt bằng IME, chèn emoji, xuống dòng, đổi hội thoại rồi quay lại | Composer tự giãn, bàn phím không che thao tác, nháp còn nguyên và IME không gửi nhầm |
| ORG-015 | Thử ảnh rộng, tệp, tên dài, reply, mention, forward, pin và thu hồi | Nội dung vừa bubble, trạng thái chính xác, thao tác giữ quyền như trước |
| ORG-016 | Cài hoặc mở lại PWA đã có, đổi mạng, kiểm tra Push và badge | Phiên bản frontend cập nhật. WSS tự kết nối lại. Push và badge phản ánh dữ liệu thực tế trên thiết bị |

Ghi kết quả thủ công, thiết bị, OS, trình duyệt hoặc PWA và ảnh đối với ca chưa đạt. Các ca cần iPhone hoặc Android thật tiếp tục chờ nghiệm thu thiết bị.
