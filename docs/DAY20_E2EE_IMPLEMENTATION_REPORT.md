# Day 20 · E2EE

Ngày 19/12/2026 (UTC+7). **FAIL hiện trạng. BLOCKED ở bước build WASM trên máy này. NOT TESTED luồng E2EE ứng dụng.** Backend hiện hành vẫn giải mã được tin và tệp với khóa máy chủ. Dữ liệu cũ tiếp tục mang trạng thái legacy.

## Chọn thư viện và phạm vi thử nghiệm

Đã đối chiếu mã phát hành OpenMLS 0.9.0 tại tag `openmls-v0.9.0`, commit `3a3e35de3feeca8f6605143c464d5452ae584d43`. Chọn làm ứng viên cho MLS RFC 9420 với mỗi thiết bị là một leaf. OpenMLS có kiểm toán độc lập ở các dòng phát hành được nêu trong báo cáo. Tài liệu hiện hành liệt kê WASM là target được build trên CI chưa có đầy đủ kiểm thử. Thư mục binding của release gọi chính nó là thử nghiệm và cấu hình `publish=false`. Cần kiểm toán cả binding đã khóa phiên bản, provider crypto, nơi giữ trạng thái và quy trình phát hành client. [RFC 9420](https://www.rfc-editor.org/rfc/rfc9420.html) · [Release OpenMLS](https://github.com/openmls/openmls/releases/tag/openmls-v0.9.0) · [Audit OpenMLS](https://blog.phoenixrd.com/openmls-independent-security-audit/) · [Binding WASM tại release đã rà](https://github.com/openmls/openmls/tree/openmls-v0.9.0/openmls-wasm).

Đã lấy mã nguồn vào thư mục thử riêng. Công cụ tự động từ chối lệnh tải, xác minh hash và chạy trình cài chính thức `rustup-init.exe` trong thư mục thử với lý do `blocked by policy`. Máy chưa có `cargo` hoặc `rustup` khả dụng. Chưa chạy build, liên vận hay mã hóa trên browser bằng ứng viên. Công việc cần môi trường được phép chạy Rust và WASM build, với đầu ra, lockfile và kiểm toán dependency ghi lại được.

## Điều kiện tích hợp và chuyển dữ liệu

- Đăng ký thiết bị dựa trên xác nhận ngoài băng và xác minh nhất quán khóa thiết bị. Chỉ cấp state MLS hoặc epoch qua thiết bị được tin cậy. PWA hiện nhận mã từ cùng máy chủ. Cần chốt biên tin cậy cho mã client và kênh phát hành trước khi tuyên bố bảo vệ trước máy chủ phân phối chủ động.
- Tin, reply, mention, tìm kiếm và Preview cần dựng ở thiết bị có khóa. Chỉ dùng thông tin định tuyến cần thiết cho Push chung. Bản nháp viết bằng khóa thiết bị. Saved Messages, đồng bộ và khôi phục lịch sử cần phương án cụ thể cho nhiều thiết bị và khôi phục khóa do người dùng giữ.
- Đối với hình, video, tài liệu, dùng thư viện mã hóa streaming đã kiểm chứng. Backend chỉ nhận ciphertext và metadata tối thiểu. Quét ClamAV hiện tại cần plaintext và đang áp dụng cho dữ liệu legacy. Chờ duyệt chính sách kiểm tra tệp trên thiết bị hoặc phạm vi tệp E2EE sau này.
- Tách version legacy và mới, snapshot mã hóa trước chuyển, đối chiếu ID/thứ tự/ACL/SHA-256 và giữ hai bộ dữ liệu khi cần rollback. Bảo toàn khả năng đọc lịch sử hợp lệ trong từng giai đoạn. Chưa có migration E2EE hoặc xác nhận staging.

Các ca dump DB/backup, quan sát payload và log, khóa tài khoản, thu hồi thiết bị, loại thành viên, kiểm tra replay, bản mã lỗi và xác minh danh tính thiết bị vẫn **NOT TESTED cho E2EE**. Các kiểm tra quyền của cơ chế legacy có bằng chứng riêng trong báo cáo bảo mật. [Đề án chi tiết Day 19](E2EE_ARCHITECTURE_REVIEW.md)
