# Phase 5 — E2EE và OpenMLS

**BLOCKED** phát hành E2EE. Staging hiện chạy chat legacy. Mã hóa nội dung khi lưu giúp bảo vệ file rời khỏi runtime. Trong legacy, máy chủ giải mã để phục vụ lịch sử, tìm kiếm, forward, preview và ClamAV.

| Thành phần | Trạng thái | Bằng chứng hoặc phần còn thiếu |
| --- | --- | --- |
| OpenMLS Worker và relay ciphertext | **PASS** Chrome và Edge lab | Runner `--encryption-devices --mls-browser-dist .verification/day21/openmls-device-binding/web` gửi yêu cầu API thật bằng các thiết bị tổng hợp. Cùng ID thử lại giữ một dòng. Bản mã giữ nguyên sau restore. |
| OpenMLS trên WebKit | **FAIL** lượt kiểm thử | Runner hết giới hạn 180 giây trước khi ghi kết quả ca. Chưa quy lỗi cho Worker hay thao tác UI trong harness. Bộ hồi quy chat legacy trên WebKit đạt. |
| Private key thiết bị | **PASS** đăng ký thử nghiệm | Trình duyệt tạo khóa ký Ed25519 không xuất được. Backend xác minh sở hữu khóa và phạm vi phiên. Khóa ký thiết bị và bí mật MLS có chức năng riêng. |
| Xác minh danh tính và thay đổi khóa | **BLOCKED** | Cần gắn danh tính MLS với khóa thiết bị đã xác minh, cảnh báo khi thay đổi và có kênh xác minh ngoài băng. Harness lab cung cấp khóa công khai đã đối chiếu. |
| Chat cá nhân và nhóm | **PARTIAL** | Application frame đi qua relay. Welcome/Proposal/Commit đi qua harness riêng. Cần tích hợp composer/timeline và trạng thái gửi lỗi an toàn ở giao diện thật. |
| Loại thành viên, đổi epoch | **PASS** Chrome và Edge lab, **BLOCKED** runtime | Thành viên bị loại bị chặn ở relay và không đọc được epoch mới trong ca Worker. Cần gắn thay đổi membership và thiết bị với commit đã xử lý trước khi app tiếp tục gửi. |
| Forward secrecy và post-compromise security | **PARTIAL** | Là thuộc tính MLS với điều kiện xử lý cập nhật khóa và hủy state cũ đúng quy trình; chưa chứng minh lifecycle đó trên bản tích hợp có đa thiết bị. [RFC 9420](https://www.rfc-editor.org/rfc/rfc9420.html) · [RFC 9750](https://www.rfc-editor.org/rfc/rfc9750.html) |
| State qua reload, thiết bị mới, recovery | **BLOCKED** | Chưa có MLS state mã hóa bền vững theo tài khoản/thiết bị và quy trình recovery. Thiết bị chưa xác minh chưa được cấp lịch sử. |
| Tệp E2EE và quét mã độc | **BLOCKED** | Chưa có envelope khóa tệp một lần trong MLS hoặc luồng upload/download ciphertext. ClamAV giữ cho legacy. Kiểm chuẩn định dạng/kích cỡ không xác nhận file sạch. |

## Thay đổi cần có trước khi phát hành

- Định tuyến riêng theo trạng thái hội thoại. Khi hội thoại được đánh dấu E2EE, backend và frontend đều phải từ chối gửi legacy vào hội thoại đó nếu MLS chưa sẵn sàng. Giữ lịch sử legacy và quyền truy cập cũ, hiển thị trạng thái từng loại dữ liệu và tránh chuyển đổi hàng loạt bằng tay.
- Đóng gói Worker từ nguồn OpenMLS đã khóa phiên bản và xác minh artifact, kiểm các trình duyệt/thiết bị đích. Phân phối KeyPackage và Welcome/Commit có thứ tự. Lưu state và mã gửi lại nhất quán qua restart, revoke và đổi epoch. Giữ hội thoại E2EE chỉ trong phạm vi môi trường thử nghiệm tới khi các cổng nghiệm thu đạt.
- Tìm kiếm cục bộ trên dữ liệu thiết bị đã được phép đọc. Reply, edit, ghim, Saved Messages, forward và mention cần truyền thông tin nghiệp vụ qua dữ liệu mã hóa trong app. Forward cần xác minh quyền nguồn và mã hóa lại cho đích. Preview và ghi file thực hiện trên thiết bị. Push mặc định chung, không đưa bản rõ nội dung lên Push server.
- Tệp dùng luồng mã hóa chuẩn được thẩm định, khóa tệp tới tay người nhận qua MLS. Kiểm loại, dung lượng và tên an toàn trước khi mở. Windows có thể dùng công cụ quét trên thiết bị trong bản desktop, còn iPhone, Android và PWA cần kiểm khả năng quét cụ thể của từng nền tảng. PWA thuần chưa có bằng chứng truy cập công cụ quét đầy đủ. Giữ cảnh báo người dùng và xử lý tải xuống chủ động.
- Backup máy chủ bảo quản ciphertext và metadata tối thiểu. Khôi phục khả năng đọc cần một thiết bị đã xác minh hoặc khôi phục khóa đã được thiết kế. Kiểm khôi phục thiết bị và loss/revoke trước khi nâng cấp.

Thiết bị nhiễm mã độc hoặc bị chiếm phiên có thể làm lộ nội dung được mở trên thiết bị đó. PWA tin cậy JavaScript được phân phối từ origin. Máy chủ phân phối bản JS đã bị chỉnh sửa có thể ảnh hưởng trust của thiết bị sau lần tải. Cần đưa rủi ro này vào mô hình tin cậy và bản desktop ký số.
