# Phase 5 — Ổn định nhắn tin và hồi quy

Ngày 23/12/2026, UTC+7. Phạm vi thay đổi là frontend nhắn tin, nhãn bản nháp, kiểm thử và template giới hạn core dump. Staging vẫn trả frontend `5694f35`, backend `6097bf1`, schema `0015_accounts_and_avatars`.

| ID | Trạng thái | Kết quả |
| --- | --- | --- |
| A017 | **FIXED**, **PASS** lab | Composer cũ đặt textarea chỉ đọc khi có request gửi và xóa state chung khi request hoàn tất. Luồng văn bản mới tách tin đang gửi khỏi bản nháp kế tiếp, cho gõ ngay và giữ ID idempotency nếu mất phản hồi. Gửi lại tin trước giữ nguyên nội dung đang soạn. Chrome, Edge, WebKit đi qua ca commit thật rồi mất phản hồi. IME tiếng Việt thiết bị thật **NOT TESTED**. |
| A021 | **ALREADY IMPLEMENTED**, **PASS** lab | Hai phiên thật qua WebSocket nhận typing trong chat cá nhân và tự tắt sau ngừng nhập. Backend kiểm membership. Chưa tái hiện lỗi thiết bị thật. |
| A040 | **FIXED**, **PASS** lab | Danh sách trước đây chỉ hiển thị tin mới nhất. Dòng hội thoại giờ nhận tín hiệu từ kho draft hiện tại, hiển thị nhãn sau khi khôi phục và bỏ nhãn sau khi gửi/hủy. Chỉ hiển thị chữ «Bản nháp» để tránh lộ nội dung. |
| A096 | **ALREADY IMPLEMENTED**, **PASS** lab | Cắt kết nối browser một phía, phía kia gửi tin. Khôi phục kết nối tự lấy tin bỏ lỡ, giữ draft và nhận đúng một bản. Mạng di động và PWA standalone thật **NOT TESTED**. |
| A117 | **ALREADY IMPLEMENTED**, **PASS** lab | Chủ nhóm có lựa chọn `@all`; Member không có lựa chọn. Người nhận nhận tin. Backend regression kiểm Member bị chặn nếu gọi đường gửi trực tiếp và lần thông báo tiếp theo chịu giới hạn. |
| B016/B017 | **ALREADY IMPLEMENTED**, **PASS** lab | Chuyển sáng/tối qua điều khiển thật và tải lại giữ giá trị. Bộ emoji và tổ chức có kiểm Light/Dark. |
| A112 | **BLOCKED** | OpenMLS lab đã chạy, hội thoại E2EE thật và tệp còn dang dở. |
| A004 | **PASS** lab | URL có chat ID mở từ context ẩn danh hiện Đăng nhập, timeline không render, lịch sử trả 401. |
| B011 | **PASS** lab | Emoji kiểm bounds, portal, caret, Unicode và 30 chu kỳ. Forward Dialog chuyển tiếp qua API thật trong regression. |

Ảnh cá nhân, ảnh nhóm và ảnh phòng ban hiện có. Backend kiểm quyền cập nhật, định dạng và phân quyền manager. Bộ tổ chức xác minh thông tin/ảnh hiển thị và hai phiên thiết bị. Crop và các ca ảnh trên iPhone/Android thật vẫn cần bằng chứng khi tester gặp vấn đề, không yêu cầu lặp lại 251 ca.

## Kiểm thử

- Backend toàn bộ 210/210. TypeScript và production build thành công. Vite giữ cảnh báo kích thước chunk PDF.
- Artifact staging `5694f35` đã tái hiện A017 (tin vừa gửi còn nguyên trong ô nhập khi request đang chờ) và A040 (thiếu nhãn «Bản nháp») trong fixture đối chứng. Cả hai lượt đã nhận typing và tự tắt trước khi tới bước lỗi.
- Browser Chrome, Edge, WebKit chạy bộ Day 13–18 với backend, dữ liệu tổng hợp và security guards thật. Hai fixture bổ sung xác minh emoji và organization trên Chrome.
- Service worker vượt kiểm quyền, chế độ riêng tư Push và badge theo số liệu server. Check timeline Chrome tải lịch sử trước metadata ở 20/20 mẫu (p95 84,5 ms trong lab). Soak trình duyệt 60 phút **NOT TESTED** trọn thời lượng; lượt bổ sung đã được dừng sau khi ứng dụng thử nghiệm khởi động.
- Một số ảnh kiểm chứng cục bộ Day 18/Phase 4 đã bị ghi đè khi runner dùng thư mục mặc định. Bộ ảnh Phase 5 được lưu riêng trong `.verification/phase5` và runner có `--evidence-dir` để chọn thư mục riêng trong các lần chạy sau.
- Legacy restart 3.55 giây, backup 2.25 giây, restore tới đọc được tin và kiểm SHA-256 tệp 7.34 giây, rollback lab 5.27 giây. Phép đo là từ Windows lab, không dùng như cam kết thời gian VPS.
- Trình duyệt Chromium ở chế độ mặc định trả 401 sau đóng/mở, khi bật trình khôi phục phiên browser trả 200 trong ca hiện hành. Đây là giới hạn của chính sách cookie phiên khi browser phục hồi phiên.
- Luồng gửi văn bản vẫn giữ một request đang xử lý mỗi hội thoại. Khi phản hồi trước thất bại, thao tác Gửi lại xử lý tin trước và tiếp tục giữ bản nháp sau. Ca mất phản hồi theo sau bởi đóng hẳn browser khi đang có cả hai nội dung chưa được xác minh.

Mã chính thay đổi ở `ChatThread.tsx`, `ChatComposer.tsx`, `ConversationSection.tsx`, `ChatLayout.tsx` và `drafts.ts`. Ca hồi quy mới nằm ở `apps/web/tests/day13-e2e.mjs`. Kết quả chạy cục bộ lưu trong `.verification/phase5`; thư mục này có dữ liệu fixture và không thuộc gói bàn giao Git.
