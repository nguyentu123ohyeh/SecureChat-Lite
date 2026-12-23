# Phase 5 — Kiến trúc bảo mật Desktop

**PARTIAL** thiết kế. **NOT TESTED** installer, update và tích hợp native. Hướng Tauri 2 + Rust cho phép dùng lại React và đóng gói mã đã build vào desktop. Dùng chính sách CSP riêng cho app bundle và giới hạn kết nối vào origin API/WSS đã cấu hình. Cấm điều hướng webview đặc quyền đến trang từ xa. Liên kết bên ngoài mở bằng trình duyệt hệ thống sau khi kiểm scheme và chính sách. [Mô hình bảo mật Tauri](https://v2.tauri.app/security/)

| Chức năng | Thiết kế |
| --- | --- |
| Khóa và session | Sinh và giữ khóa thiết bị phía native. Windows dùng DPAPI CurrentUser cho secret của tài khoản Windows hoặc Credential Manager cho thông tin xác thực phù hợp. Trên nền tảng khác dùng keychain/keyring đã kiểm. Bridge Rust nhận yêu cầu giới hạn theo định danh và hội thoại, giữ session và khóa ngoài bề mặt JS khi khả thi. |
| Cache và khôi phục | Mã hóa database/cache cục bộ với thư viện SQLite tương thích đã thẩm định. Dùng khóa cache riêng bọc bằng OS key store. Recovery material đi qua luồng xuất đã mã hóa, với xác minh người dùng và kiểm restore. Tệp người dùng đã xuất theo yêu cầu được xử lý theo quyền của OS. |
| Auto-lock | Kết hợp idle, khóa phiên OS và resume. Thu dọn màn hình, thumbnail/session tạm và dữ liệu rõ trong bộ nhớ khi khả thi. Kiểm thiết bị bị thu hồi hoặc khóa khi resume trước đồng bộ. |
| Quyền native | Chỉ khai capability cho cửa sổ ứng dụng và từng command cần thiết. Từ chối quyền shell và đọc toàn filesystem. Hộp chọn tệp theo thao tác người dùng. Không chạy tệp đính kèm tự động. |
| Cập nhật | Ký installer theo cơ chế hệ điều hành, ký update bằng khóa release riêng, kiểm chữ ký trước khi thay app, ghi version công khai và duy trì bản rollback đã ký. Chỉ build từ commit được duyệt qua pipeline với dependency pin và checksum artifact. [Tauri updater](https://v2.tauri.app/plugin/updater/) |
| Tin cậy | Desktop giúp giảm việc tải mã mới từ VPS trong mỗi lần mở app. OS bị chiếm quyền hoặc tài khoản Windows bị điều khiển vẫn có thể truy cập dữ liệu đã mở. Cần giữ chính sách vá và khóa thiết bị. |

Tiêu chí trước khi đóng gói chính thức gồm tích hợp E2EE và khóa đã nghiệm thu, xác minh upgrade/rollback, cập nhật ký sai bị từ chối, khóa theo OS session, tự động dừng retry sau revoke, kiểm dữ liệu migrate và cài từ bản sạch trên thiết bị thật.
