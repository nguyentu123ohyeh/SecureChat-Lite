# Phase 5.1 — Xử lý sự cố thông tin xác thực UAT

Ngày 23/12/2026 (UTC+7). Trình phân tích fixture của smoke test Phase 5 đã in đầu vào JSON trong lỗi BOM. Đầu ra công cụ của phiên đó chứa mật khẩu của hai Member tổng hợp uat-phase4-a và uat-phase4-b. Yêu cầu lỗi dừng trước khi gửi thông tin đăng nhập đến VPS.

**PASS** khắc phục trên staging. Tạo hai mật khẩu riêng từ bộ sinh số ngẫu nhiên hệ điều hành. Dùng luồng đổi mật khẩu đã xác thực của chính tài khoản, xác minh ID và quyền Member trước/sau. API thu hồi tất cả phiên của từng tài khoản. Hai phiên đã tạo cho mỗi tài khoản trước khi đổi đều trả 401 sau khi đổi. Mật khẩu cũ bị từ chối, mật khẩu mới đăng nhập được. WSS có xác thực nhận pong, API quản trị từ chối với 403. Các phiên smoke đã đóng. Kho Windows DPAPI được cập nhật nguyên tử, giá trị mới không xuất hiện trong đầu ra. Không thay đổi admin, nhân viên, nhóm, tin, quyền hay tệp.

**PASS** kiểm phạm vi giới hạn. Kiểm 118 file text/fixture/artifact cỡ nhỏ trong vùng Phase 4 và Phase 5, cùng dòng được thêm trong lịch sử Git có thể đọc cục bộ. Không thấy mẫu JSON chứa thông tin đã lộ trong các vị trí đó. Kết quả này không bao phủ nền tảng lưu đầu ra công cụ, binary/ảnh, archive lồng nhau hoặc bản sao bên ngoài. Không có bằng chứng về sử dụng trái phép từ phép kiểm này.

Trình đọc fixture của tám runner đã dùng thông báo lỗi cố định và nhận BOM. Đầu vào hỏng hoặc sai cấu trúc được thử với marker tổng hợp, không lặp lại chuỗi đầu vào. Rollback sự cố, nếu cần, là đổi tiếp sang mật khẩu ngẫu nhiên mới và thu hồi phiên. Không dùng lại mật khẩu đã lộ.
