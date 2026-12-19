# Day 20 · Bảo mật

**NO-GO production.** E2EE là điều kiện bắt buộc Day 20. Tin nhắn và tệp hiện dùng mã hóa lưu trữ phía máy chủ. Chưa có bản E2EE đã xác minh. [Báo cáo E2EE](DAY20_E2EE_IMPLEMENTATION_REPORT.md)

Tối ưu lịch sử tiếp tục áp điều kiện hội thoại, trạng thái đã ẩn/thu hồi và khoảng thời gian thành viên trước khi mở tin gốc. Ca hồi quy bắt buộc thành viên mới không đọc được trích dẫn trước khi tham gia, và người dùng không đọc được trích dẫn của tin họ đã ẩn. `NullPool` áp dụng cho SQLite dạng tệp. Kiểm khóa ngoại vẫn được bật trên mỗi kết nối, kiểm tra session và khóa ghi không đổi.

Các ca chức năng và bảo mật legacy dùng lại fixture tổng hợp. Quét Git trước từng checkpoint kiểm tra index, đối tượng Git, nội dung Word và mẫu bí mật đã biết. Log và DB tổng hợp lưu ngoài Git, bằng chứng số liệu đã lọc lưu tại `docs/evidence/day20`.

Lượt backend đầu làm lộ một mật khẩu fixture ngẫu nhiên trong phần hiển thị đối số của traceback pytest khi ca kiểm WAL thất bại. Đã che đúng giá trị đó trong bản log cục bộ và giữ thông tin lỗi. Fixture giờ có biểu diễn đã che. Log gốc và mật khẩu này nằm ngoài các tệp Git đã chọn. Ca WAL tiếp tục đọc và kiểm đủ database, WAL và SHM với snapshot đọc đang mở.

E2EE, cảnh báo tới người trực, kiểm máy thay thế và toolchain ở môi trường đích vẫn là cổng mở. Rà soát phân quyền, nhật ký và phiên bản dependency được đối chiếu với [Audit Day 19](FINAL_SECURITY_AUDIT.md). Các ca kiểm biến đổi bản mã và danh tính chỉ đánh giá tính đúng đắn phòng vệ qua test ứng dụng và vector chính thức khi client E2EE có thể chạy.

Đã xác minh lại venv staging dùng pip 25.1.1. Candidate Linux với pip 26.3.1 đã được kiểm ở Day 19. Trạng thái staging giữ phát hiện mở cho đến lần thay toolchain được duyệt và xác minh. ClamAV legacy trả PONG và cơ sở chữ ký hiện diện ngày 19/12.
