# Phase 5.4 — SQLCipher trên staging và nghiệm thu E2EE

Ngày 23/12/2026 (UTC+7). Hệ thống được kiểm tra tại [SecureChat Lite staging](https://151.246.214.55/).

| Điều kiện nghiệm thu | YES / NO | Bằng chứng và phạm vi |
| --- | --- | --- |
| SQLCipher đang chạy trên VPS | **YES** | Backend `d341e15`, schema `0015_accounts_and_avatars`. Đã xác nhận tệp database đang mở có header mã hóa. Bản chuyển đổi đối chiếu toàn bộ hàng, 30 bảng, 58 index, integrity và khóa ngoại. |
| Database plaintext còn trong runtime | **NO** | Dịch vụ và job backup dùng cùng database SQLCipher và kiểm tra credential trước khi chạy. Hai bản legacy riêng vẫn được giữ theo yêu cầu retention. |
| Backup mã hóa và restore | **YES** | Backup trước cutover phục hồi 9 tệp. Backup tự động chạy theo cấu hình systemd sau cutover tạo archive format 2, đã restore trong tmpfs, xác minh đủ 10 SHA-256 và có tệp tổng hợp ghi sau cutover. |
| Reboot toàn VPS PASS | **NO — BLOCKED** | VPS có website và tiến trình của dịch vụ khác. Chỉ restart backend SecureChat và kiểm tra lại truy cập, lịch sử, xác thực và trạng thái timer. |
| Chat cá nhân E2EE trong ứng dụng | **NO** | Còn thiếu kết nối composer/timeline với MLS, lưu trạng thái MLS bền vững, đồng bộ lịch sử và xác minh người nhận. |
| Chat nhóm E2EE trong ứng dụng | **NO** | Chưa tích hợp điều phối commit/epoch, đồng bộ thành viên và thiết bị offline vào luồng nhóm thật. |
| Tệp E2EE trong ứng dụng | **NO** | Mã hóa tệp và khóa tệp qua MLS có bằng chứng trên fixture trước đó. Chưa có luồng thực tế từ upload ciphertext đến giải mã và lưu ở thiết bị nhận. |
| Xác minh khóa thiết bị độc lập | **NO** | Cơ chế Authenticator dùng để xác minh đăng nhập. Chưa có bằng chứng người dùng xác minh được khóa MLS của thiết bị ngoài kênh do máy chủ kiểm soát. |
| Recovery key E2EE | **NO** | Chưa có khôi phục khóa và trạng thái MLS trên thiết bị đã xác minh. |
| Toàn bộ phản ánh UAT được xử lý | **NO** | Đã bổ sung nhãn Authenticator. Các ca còn lại bên dưới ghi rõ cấu hình đã xác minh và phần chưa kiểm. |

## Kết quả cutover

- SSH dùng host key đã xác minh. Chỉ tạm dừng ghi và lịch backup của SecureChat trong lúc đổi database. Giữ đường dẫn storage, phiên bản schema, mật khẩu, tài khoản và quyền. Trên HTTPS, hai tài khoản Member tổng hợp đăng nhập được, WSS trả pong và nhận tin trực tiếp, lịch sử chứa tin đã gửi, và tệp tải về khớp SHA-256. Sau restart riêng backend, Chrome đọc lại được tin từ trước restart.
- Credential SQLCipher được cấp qua systemd. Tệp nguồn thuộc quyền root, mode 0600, thư mục mode 0700. Kiểm tra với user `nobody` bị từ chối. Cùng kiểm tra startup với khóa thiếu và khóa sai trên ứng viên trước khi kích hoạt. Backend và timer đều active và enabled sau cutover. Lần chạy kế tiếp do timer báo là 09:00 ngày 24/12/2026 (UTC+7).
- Hai bản SQLite legacy đã có phương án phục hồi mã hóa. Bản runtime trước cutover nằm trong archive đã restore. Bản secondary có archive authenticated và đã so sánh từng byte sau giải mã. Kiểm kê sau cutover xác nhận cả hai tệp và thư mục chứa đều giới hạn quyền truy cập. Kiểm tra các vùng ứng dụng và dữ liệu cho thấy không có tệp SQLite WAL, SHM hoặc rollback journal còn sót tại thời điểm kiểm tra. Không xóa bản legacy, snapshot hoặc backup. Hồi quy SQLCipher trên mã nguồn phát hành đạt 4/4.
- Rollback frontend có artifact `254b751` đã giữ trên VPS. Khi cần phục hồi backend sau cutover, giữ các lần ghi mới bằng backend tương thích SQLCipher hoặc bản backup format 2 mới nhất đã xác minh. Không trỏ lại bản SQLite trước cutover sau khi staging đã ghi dữ liệu mới.
- Dấu vết plaintext từng nằm trên SSD, snapshot của nhà cung cấp hoặc bản sao ngoài VPS vẫn cần quy trình retention được owner phê duyệt. Kiểm kê giới hạn trong phạm vi lưu trữ SecureChat trên VPS và không xác nhận được snapshot ngoài máy.

## UAT và phiên bản

Frontend VPS `1d21604`. Backend VPS `d341e15`. Nhánh phát hành được đẩy fast-forward sau rà soát phần thay đổi, loại trừ khóa, database, fixture credentials và các tệp làm việc riêng. Commit E2EE `757e258` giữ ở local.

| Ca | Trạng thái | Bằng chứng |
| --- | --- | --- |
| Tìm Authenticator | **PASS** | Nhãn mới trong menu tài khoản và mở đúng hộp thoại trên Chrome và Edge, staging. |
| Giữ phiên | **PASS trong phạm vi đã kiểm** | Chọn giữ đăng nhập tạo cookie Secure/HttpOnly có hạn, reload và đóng rồi mở lại Chrome bằng cùng profile tổng hợp vẫn đăng nhập. Đăng xuất khiến API trả 401. Phiên mặc định có cookie theo phiên. Chưa kiểm trong PWA. |
| Thiết lập qua đăng xuất/đăng nhập | **PASS cho theme** | Đổi theme, đăng xuất và đăng nhập cùng thiết bị. Các cài đặt cụ thể khác trong phản ánh chưa được xác định. |
| Forward hiện chính người gửi | **Không tái hiện** | Tìm bằng username của Member UAT không có lựa chọn tự gửi. Giữ nguyên nghiệp vụ Saved Messages. |
| Tab và Shift+F10 | **PASS trong phạm vi đã kiểm** | Di chuyển focus bằng Tab và mở menu hội thoại bằng Shift+F10 trên Chrome và Edge staging. |
| Hồi quy organization | **PASS** | Chrome, Edge và WebKit trong môi trường cách ly với dữ liệu tổng hợp. TypeScript và Vite production build PASS. |
| Windows WebKit desktop và đăng ký thiết bị MLS | **FAIL** | Lỗi vẫn xảy ra trong luồng cài đặt trước đăng ký và trước khi khởi tạo Worker. Log cho thấy một dialog đã mở trong DOM, chưa chứng minh được nguyên nhân của bước tương tác thất bại. |

## Bằng chứng cục bộ

Các log dưới `.verification/phase5/` giữ ngoài Git. Các tệp chính là `phase54-cutover.log`, `phase54-stage-smoke.log`, `phase54-post.log`, `phase54-restart.log`, `phase54-post-restart-browser.log`, `phase54-staging-chrome.log`, `phase54-staging-msedge.log`, `phase54-session-restart.log`, `phase54-sqlcipher-regression.log` và `phase54-frontend-build.log`. SHA-256 của service worker đang phục vụ qua HTTPS khớp artifact frontend.

**GO cho SQLCipher trên staging. NO-GO cho E2EE và production.** Hội thoại legacy vẫn do ứng dụng server xử lý, kể cả khi database được mã hóa. Mã web E2EE tải từ cùng origin vẫn phụ thuộc vào tính toàn vẹn của kênh phát hành frontend.
