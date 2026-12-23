# Phase 5.1 — E2EE và lộ trình nghiệm thu

**BLOCKED phát hành E2EE.** Backend staging vẫn phục vụ hội thoại legacy. Trong lab Chrome và Edge, Worker OpenMLS gửi/nhận bản mã qua relay, xác minh thiết bị, đối chiếu bản mã sau restore, chặn thiết bị/nhóm không còn quyền và kiểm epoch kế tiếp. Diễn tập Phase 5 không chứng minh composer, lịch sử, ảnh hay tài liệu staging là E2EE.

| Phạm vi | Kết quả thực tế |
| --- | --- |
| WebKit 180 giây | **FAIL** bản tích hợp. Chẩn đoán khoanh lỗi trước khi Worker khởi tạo, ở bước mở hộp thoại cài đặt để đăng ký thiết bị. Nút hiển thị và nhận hit-test. Kích hoạt DOM vượt bước click nhưng hộp thoại vẫn không mở trong phép kiểm. Không tăng timeout để lấy PASS. Cùng bản WASM chạy thành công ca gửi/nhận, xác minh danh tính và loại thiết bị trong harness độc lập trên Chrome, Edge và WebKit. |
| A/B chat cá nhân, nhóm | **PARTIAL** relay lab. Cần binding danh tính thiết bị, các bản tin điều khiển có thứ tự, lưu trạng thái MLS và tích hợp timeline/composer fail-closed trước khi mở chat thật. |
| C ảnh/tệp | **BLOCKED**. Chưa có envelope khóa tệp và kiểm tra tệp trên thiết bị. ClamAV vẫn dùng cho tệp legacy. |
| D–H đa thiết bị, xác minh, thu hồi, recovery, đổi khóa | **PARTIAL** thu hồi và epoch trong fixture. State, thiết bị mới, recovery và commit do app điều phối chưa được nghiệm thu. |
| Safari iPhone | **NOT TESTED** thiết bị thật. Kết quả legacy WebKit và kiểm OpenMLS Chrome/Edge không đại diện cho Safari iOS. |

Giữ riêng hội thoại và bản tin legacy. Thiết bị chưa xác minh không được nhận lịch sử E2EE và lỗi mã hóa phải dừng gửi. Các rủi ro vẫn gồm thiết bị nhiễm mã độc, frontend web bị chỉnh sửa trên origin, metadata quan sát được và lộ recovery material. [RFC 9420](https://www.rfc-editor.org/rfc/rfc9420.html)
