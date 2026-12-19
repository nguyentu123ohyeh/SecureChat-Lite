# Day 20 · E2EE

Ngày 19/12/2026 (UTC+7). **FAIL hiện trạng. BLOCKED ở bước build WASM trên máy này. NOT TESTED luồng E2EE ứng dụng.** Backend hiện hành vẫn giải mã được tin và tệp với khóa máy chủ. Dữ liệu cũ tiếp tục mang trạng thái legacy.

## Chọn thư viện và phạm vi thử nghiệm

Đã đối chiếu mã phát hành OpenMLS 0.9.0 tại tag `openmls-v0.9.0`, commit `3a3e35de3feeca8f6605143c464d5452ae584d43`. Chọn làm ứng viên cho MLS RFC 9420 với mỗi thiết bị là một leaf. OpenMLS có kiểm toán độc lập ở các dòng phát hành được nêu trong báo cáo. Tài liệu hiện hành liệt kê WASM là target được build trên CI chưa có đầy đủ kiểm thử. Thư mục binding của release gọi chính nó là thử nghiệm và cấu hình `publish=false`. Cần kiểm toán cả binding đã khóa phiên bản, provider crypto, nơi giữ trạng thái và quy trình phát hành client. [RFC 9420](https://www.rfc-editor.org/rfc/rfc9420.html) · [Release OpenMLS](https://github.com/openmls/openmls/releases/tag/openmls-v0.9.0) · [Audit OpenMLS](https://blog.phoenixrd.com/openmls-independent-security-audit/) · [Binding WASM tại release đã rà](https://github.com/openmls/openmls/tree/openmls-v0.9.0/openmls-wasm).

Đã lấy mã nguồn vào thư mục thử riêng. Công cụ tự động từ chối lệnh tải, xác minh hash và chạy trình cài chính thức `rustup-init.exe` trong thư mục thử với lý do `blocked by policy`. Máy chưa có `cargo` hoặc `rustup` khả dụng. Chưa chạy build, liên vận hay mã hóa trên browser bằng ứng viên. Công việc cần môi trường được phép chạy Rust và WASM build, với đầu ra, lockfile và kiểm toán dependency ghi lại được.

Kiểm tra trên VPS cũng không thấy Cargo/Rustc cài sẵn. Đã đối chiếu lựa chọn TypeScript ts-mls. Chính sách của dự án ghi chưa qua kiểm toán chuyên nghiệp, nên chưa chọn thay OpenMLS làm thư viện production. [Chính sách bảo mật ts-mls](https://github.com/LukaJCB/ts-mls/security)

## Điều kiện tích hợp và chuyển dữ liệu

- Đăng ký thiết bị dựa trên xác nhận ngoài băng và xác minh nhất quán khóa thiết bị. Chỉ cấp state MLS hoặc epoch qua thiết bị được tin cậy. PWA hiện nhận mã từ cùng máy chủ. Cần chốt biên tin cậy cho mã client và kênh phát hành trước khi tuyên bố bảo vệ trước máy chủ phân phối chủ động.
- Tin, reply, mention, tìm kiếm và Preview cần dựng ở thiết bị có khóa. Chỉ dùng thông tin định tuyến cần thiết cho Push chung. Bản nháp viết bằng khóa thiết bị. Saved Messages, đồng bộ và khôi phục lịch sử cần phương án cụ thể cho nhiều thiết bị và khôi phục khóa do người dùng giữ.
- Đối với hình, video, tài liệu, dùng thư viện mã hóa streaming đã kiểm chứng. Backend chỉ nhận ciphertext và metadata tối thiểu. Chủ dự án đã chọn kiểm tra trên thiết bị trước mã hóa và sau giải mã, giữ ClamAV trên dữ liệu legacy.
- Tách version legacy và mới, snapshot mã hóa trước chuyển, đối chiếu ID/thứ tự/ACL/SHA-256 và giữ hai bộ dữ liệu khi cần rollback. Bảo toàn khả năng đọc lịch sử hợp lệ trong từng giai đoạn. Chưa có migration E2EE hoặc xác nhận staging.

Các ca dump DB/backup, quan sát payload và log, khóa tài khoản, thu hồi thiết bị, loại thành viên, kiểm tra replay, bản mã lỗi và xác minh danh tính thiết bị vẫn **NOT TESTED cho E2EE**. Các kiểm tra quyền của cơ chế legacy có bằng chứng riêng trong báo cáo bảo mật. [Đề án chi tiết Day 19](E2EE_ARCHITECTURE_REVIEW.md)

## Kiểm tra tệp phía thiết bị

Đã thêm module cách ly `scripts/e2ee-file-policy.mjs`. Cùng một chính sách kiểm trước khi mã hóa và sau khi giải mã. Giới hạn 25 MiB, kiểm tên tệp, phần mở rộng, kiểu khai báo và signature PNG/JPEG/WebP/MP4/PDF/TXT. Tệp vượt giới hạn, sai định dạng, MIME không khớp hoặc mang dấu hiệu tùy ý thực thi bị chặn. Kết quả đạt định dạng chỉ cho phép quy trình tải thủ công sau cổng quét mã độc. Module chưa nối vào staging và chưa cấp quyền mở bất kỳ tệp nào. DOCX, XLSX và archive cần parser phù hợp, giới hạn giải nén và chính sách macro trước khi được bật trong E2EE. Luồng legacy vẫn giữ chức năng hiện tại.

Hai kiểm thử Node đã qua. Chrome và WebKit trên Windows chạy thật mã Blob với viewport mobile mô phỏng, xác nhận PNG hợp lệ nhận yêu cầu quét và tệp giả định dạng bị chặn. Chưa có E2EE để chạy kiểm thử hai đầu thật. Thiết bị vật lý vẫn cần nghiệm thu. [Bằng chứng tệp và vận hành](evidence/day20/staging-ops.json)

| Nền tảng | Khả năng và trạng thái |
| --- | --- |
| Windows native | Defender hỗ trợ scan theo file qua công cụ native hoặc chính sách endpoint được quản lý. Máy thử hiện WinDefend ở trạng thái Stopped, truy vấn trạng thái trả 0x800106ba. Chưa xác minh scan trước/sau trên Windows. [Microsoft Defender](https://learn.microsoft.com/en-us/defender-endpoint/command-line-arguments-microsoft-defender-antivirus) |
| iPhone | iOS áp sandbox và entitlement. Cần client native hoặc giải pháp endpoint được tổ chức duyệt, chỉ đọc tệp trong sandbox của app. Chưa có thiết bị/thư viện được kiểm toán cho luồng quét tài liệu. [Apple Platform Security](https://support.apple.com/guide/security/security-of-runtime-process-sec15bfe098e/web) |
| Android | Play Protect xử lý chủ yếu ứng dụng cài đặt. Cần scanner chạy cục bộ có chính sách không gửi nội dung và thử trên thiết bị quản lý nếu muốn verdict cho tài liệu. [Google Play Protect](https://support.google.com/work/android/answer/15162069?hl=en) |
| PWA | Browser đọc file do người dùng chọn trong phạm vi File/Blob. Kiểm signature, MIME và dung lượng là cổng định dạng. Chưa có cơ chế quét mã độc đầy đủ hoặc cầu nối native đã duyệt. Chính sách đề xuất giữ tệp trong trạng thái chờ khi chưa có verdict, tránh preview tự động hoặc xuất sang app khác. [File API](https://developer.mozilla.org/en-US/docs/Web/API/File_API) |

Tệp vào hoặc ra từ chế độ E2EE cần xác minh on-device: chặn tệp được đánh dấu không an toàn, giới hạn bộ nhớ và dung lượng, định dạng/macro, rồi mới cho thao tác thủ công. Máy chủ tiếp tục không nhận plaintext hoặc khóa giải mã E2EE để kiểm.
