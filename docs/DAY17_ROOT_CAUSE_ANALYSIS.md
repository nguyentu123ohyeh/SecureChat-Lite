# Day 17 · Phân tích nguyên nhân gốc

Ngày 16/12/2026 (UTC+7). Baseline chức năng là `dc20ded`. Commit `413170a` ghi lại đợt nghiệm thu Day 16. Bản sửa đóng gói là `c889789f96c33f9fe1439453b9cb6f4d41c8605d`.

## Bằng chứng lịch sử

| Ngày | Vấn đề và giới hạn bằng chứng |
| --- | --- |
| Day 12 | Baseline bảo mật kỹ thuật 151 PASS, 0 FAIL, 13 BLOCKED, 3 NOT TESTED. Số liệu này thuộc Day 12. |
| Day 13 | Bổ sung reconnect và đo cách trình duyệt giữ cookie phiên. Chrome khôi phục phiên có thể giữ phiên hợp lệ. |
| Day 14 | Chrome headless trả `AbortError` ở bước đăng ký Push. Nâng cấp PWA trên staging gặp timeout, trong khi luồng kiểm thử local thành công. |
| Day 15 | Bổ sung mention, hoạt động nhóm, ghim và kiểm thử quyền. Chưa có bằng chứng Push trên iPhone và Android thật. |
| Day 16 | 175 kiểm thử backend đạt. Kiểm thử thiết bị thật ghi 5/9 nhóm FAIL. PDF đánh dấu theo nhóm, nên từng thao tác cần ca độc lập để xác định lỗi. |

Năm nhóm FAIL trong `DAY16_CHECKLIST.pdf` bao gồm bàn phím/mention/menu/chuyển nền (TC14–15, 49–51), cập nhật và trạng thái nhóm (TC08, 23, 25, 44, ghi chú “ko có thông báo”), Push (TC46–48, 53–59), âm thanh/badge/quyền riêng tư/mute (TC53–58) và nâng cấp/chuyển nền PWA (TC48–52, 59). Bốn nhóm PASS bao gồm đồng bộ ghim, tìm kiếm/điều hướng, kho nội dung/Saved và phiên/quyền truy cập. Tham chiếu [Day 12](DAY12_DEPLOYMENT_REPORT.md), [Day 13](DAY13_REPORT.md), [Day 14](DAY14_REPORT.md), [Day 15](DAY15_REPORT.md), [Day 16](DAY16_REPORT.md).

## Phân tích theo lỗi

### D17-01 · Bàn phím và nhập nhiều dòng

- Tái hiện trước sửa trên frontend Day 16: nhập “Dòng thứ nhất”, nhấn Shift+Enter, nhập dòng thứ hai. Giá trị thực tế vẫn là “Dòng thứ nhất”. Thẻ `input` chỉ chứa một dòng.
- Thay bằng `textarea` tự giãn có giới hạn. Desktop dùng Enter để gửi và Shift+Enter để xuống dòng. Enter trên giao diện hẹp xuống dòng. Kiểm tra composition trước xử lý phím để bảo vệ IME.
- Bộ mô phỏng Day 16 từng đưa `VisualViewport` về mặc định ngay lúc ô nhập mất focus. Day 17 giữ kích thước vùng nhìn trong lúc bàn phím còn chiếm chỗ và cập nhật khi xoay màn hình. CSS dùng tối thiểu 16 px cho bộ nhập trên mobile và xử lý safe-area. Hành vi zoom và bàn phím hệ điều hành còn BLOCKED trên thiết bị thật. [MDN VisualViewport](https://developer.mozilla.org/en-US/docs/Web/API/VisualViewport).
- Mã ở `ChatComposer.tsx`, `ChatLayout.tsx`, `chat.css` và `messaging.css`. Kiểm thử hồi quy xác nhận chuỗi nhiều dòng và Enter trong composition trên Chromium.

### D17-02 · Chạm chọn mention và nhấn giữ

- Khi nút gợi ý nhận focus, ô nhập có thể mất focus trong vòng đời con trỏ cảm ứng. Phát lại lựa chọn bằng tap trong Chromium và rà soát luồng thao tác Day 16. Độ ổn định bàn phím iOS thực tế vẫn chưa tái hiện được bằng thiết bị có sẵn.
- Theo dõi cử chỉ từ pointerdown tới pointerup, hủy khi di chuyển và giữ focus khi chọn tên. Enter/Tab chọn gợi ý sau khi composition kết thúc. Menu chỉ bắt đầu đếm khi ngón tay chính chạm, hủy nếu cuộn hoặc pointer bị hủy. Nút menu và click phải vẫn dùng chung thao tác.
- Lần chạy release đầu trên Edge phát hiện lỗi con trỏ sau khi xác nhận mention. Nếu người dùng thay cả nội dung ngay, callback `requestAnimationFrame` có thể đặt lại vùng chọn giữa thao tác thay thế và làm sót tên cũ. Commit `3b406ab` đặt con trỏ ngay sau khi React hiển thị giá trị đã cập nhật, chỉ khi giá trị còn đúng và ô nhập còn focus.
- Mã ở `ChatComposer.tsx`, `MessageTimeline.tsx` và `messaging.css`. Tap, focus, bộ lọc và nhấn giữ mô phỏng đã có test. Gõ thực tế tiếng Việt/Anh/Trung và thao tác hệ điều hành còn BLOCKED.

### D17-03 · Hoạt động nhóm và ảnh đại diện

- Tái hiện trước sửa: tải cùng ảnh PNG hai lần. Hai hàng “đổi ảnh đại diện nhóm” xuất hiện. Backend ghi lại dù ảnh sau chuẩn hóa giống ảnh hiện có.
- So sánh ảnh đã giải mã với byte mới sau khi chuẩn hóa, trong phạm vi nhóm đã kiểm tra quyền. Nếu giống, trả trạng thái hiện tại. Backend tiếp tục ghi mọi thay đổi hợp lệ và tạo thông báo mời cho thành viên mới. Giao diện hội thoại đang mở nhận sự kiện realtime, đọc đoạn lịch sử theo quyền và cung cấp nút nhảy tới hoạt động mới.
- `groups.py`, `ChatThread.tsx`, `test_day17.py`. Test upload lặp đạt sau khi sửa. Các ca tạo, thêm/tham gia bằng lời mời, tự rời, bị xóa, đổi tên, ghim, bỏ ghim, cấp và thu quyền quản trị kiểm tra từng loại trên API. Tin hệ thống và Push được kiểm thử riêng. Hệ thống không có bước tự gia nhập nhóm ngoài lời mời.

### D17-04 · Web Push, âm thanh, badge và deep link

- `AbortError` tái hiện ngày 16/12 ở bước `PushManager.subscribe` trong Chrome và Edge headless với staging Day 16. HTTPS secure context, scope, worker active, manifest standalone, quyền `granted` và định dạng VAPID public key P-256 được xác nhận. Log `push-native-baseline.log` và `push-edge-native-baseline.log`. Trình duyệt trả lỗi trước khi có endpoint để gửi cho backend.
- Máy Windows kết nối HTTPS tới host FCM và Apple Push với xác minh TLS thành công, nhận HTTP 404/405 khi gọi đường dẫn gốc. Đây là phép thử kết nối từ cùng máy, chưa xác minh giao nhận qua subscription hay đường ra VPS. Ảnh Day 16 và PDF thiếu chi tiết thiết bị, trạng thái quyền và kết quả đăng ký riêng. Nguyên nhân gốc trên iPhone/Android còn BLOCKED.
- VPS staging cũng phân giải DNS và kết nối HTTPS tới cả FCM và Apple Push, TLS verify bằng 0. Trên release `c889789`, Chrome và Edge headless vẫn trả `AbortError` trước khi tạo subscription, với scope, worker active, secure context và quyền trình duyệt đạt. Bằng chứng trong `staging-provider-network.log`, `push-chrome-c889789.log` và `push-msedge-c889789.log`.
- Lần chẩn đoán có phân loại lỗi trên Chrome headless ghi `reason=permission` từ thông báo nội bộ của trình duyệt trong khi API Notification trả `granted`. Điều này hướng điều tra vào bước cấp quyền/đăng ký của chính môi trường chạy Chrome. Bằng chứng trong `push-chrome-reason-c889789.log`. Chưa có kết quả tương đương trên thiết bị thật.
- Phần chẩn đoán hiển thị secure context, worker, quyền và có/không có subscription. Backend chỉ ghi mã HTTP và lớp lỗi mạng/TLS/timeout an toàn. HTTP 404/410 thu hồi chính subscription lỗi. Payload Push giữ ID và số chưa đọc. Worker cố gắng mở hội thoại trong cửa sổ đã có trước khi điều hướng lại, giảm gián đoạn bản nháp; API vẫn quyết định quyền truy cập.
- `AppOptions.tsx`, `push.py`, `service-worker.js`, `ChatLayout.tsx`, `groups.py`. Mock kiểm tra định tuyến, quyền và riêng tư. Đăng ký và nhận Push thật, âm thanh hệ điều hành khi khóa màn hình và badge còn BLOCKED. iOS yêu cầu mở PWA đã thêm vào màn hình chính và thao tác cấp quyền từ người dùng. [WebKit](https://webkit.org/blog/13878/) · [MDN PushManager.subscribe](https://developer.mozilla.org/en-US/docs/Web/API/PushManager/subscribe).

### D17-05 · PWA cập nhật, bản nháp và quay lại ứng dụng

- Day 16 chỉ báo bản cập nhật trong cài đặt. Chuyển hội thoại làm unmount ô soạn và mất bản nháp. Tải lại có thể bỏ sót bản nháp nếu người dùng chấp nhận kích hoạt worker ngay lúc đang soạn.
- Kiểm thử hai cửa sổ Chromium tái hiện tình huống cửa sổ thứ hai hết hiển thị thông báo khi cửa sổ thứ nhất kích hoạt worker. Nguyên nhân là chỉ báo chỉ theo worker đang chờ. Day 17 ghi nhận cả lần đổi controller và báo tải lại ở cửa sổ còn mở, qua cùng cơ chế giữ bản nháp.
- Theo dõi worker đang chờ ở giao diện chính, kiểm tra lại khi ứng dụng trở lại foreground hoặc online. Phản hồi navigation dùng `no-store`; bản build có ID đối chiếu với backend và schema. Day 17 hoãn tải lại nếu có bản nháp, tệp đang gửi hoặc thao tác sửa/trả lời. Chuyển hội thoại và chuyển nền khi tiến trình còn sống dùng bản nháp trong RAM theo tài khoản/hội thoại. Đăng xuất dọn RAM. Nếu hệ điều hành hủy tiến trình, bản nháp trong RAM sẽ mất. Điều này tránh ghi plaintext xuống bộ nhớ bền vững. Client Day 15/16 có cơ chế cập nhật cũ, vì vậy cần gửi hoặc sao chép bản nháp trước lần chuyển sang Day 17.
- `drafts.ts`, `ChatThread.tsx`, `main.tsx`, `AppOptions.tsx`, `service-worker.js`, `main.py`, `vite.config.ts`, `package_day11.py`. Chrome local đã cài worker cũ, nâng cấp, giữ phiên/lịch sử, thử chặn rollback khi Day 17 có bản nháp, bỏ bản nháp và rollback. Cập nhật từ PWA đã cài trên điện thoại, hệ điều hành giải phóng tiến trình và chuyển mạng thật còn BLOCKED.

### D17-06 · Độ trễ mở hội thoại

- Đo Day 16 179→247 ms chỉ gồm một lần trước và một lần sau. Chưa đủ dữ liệu để quy riêng mức tăng cho backend, mạng hay UI.
- Tránh yêu cầu giới hạn tệp lặp lại khi người dùng chuyển hội thoại trong cùng trang. API giữ cưỡng chế giới hạn, mã hóa và quyền truy cập. Lịch sử tiếp tục phân trang. Không thay cơ chế lưu tệp hay thêm virtual list khi chưa có bằng chứng cần thiết.
- `attachments.ts`, `day17-perf.mjs` và `day17-soak.mjs`. Lượt phân tích staging ghi yêu cầu lịch sử p95 171,4 ms và phần từ khi yêu cầu kết thúc đến frame p95 7,6 ms. Dữ liệu này định vị phần lớn thời gian ở yêu cầu tải lịch sử, chưa tách RTT và xử lý máy chủ. So sánh trước/sau tương đương trên VPS còn BLOCKED. [Báo cáo hiệu suất](DAY17_PERFORMANCE_REPORT.md).

### D17-07 · Đối chiếu tính toàn vẹn khi restore

- Bản triển khai đầu tiên rollback về Day 16 sau khi trình cài đặt phát hiện hai cây thư mục có số tệp khác nhau. Backup và restore cách ly đã thành công. Kiểm tra riêng trên VPS cho thấy 60/60 đối tượng được bảng `attachments` tham chiếu có đúng byte, 0 tệp thiếu và 0 SHA-256 sai. `storage_lease.py` tạo `.securechat.lock` để khóa kho tệp trong lúc chạy và `.securechat-db` để gắn kho với định danh tính theo đường dẫn SQLite. Bản restore nằm ở đường dẫn khác, vì vậy backend tạo dấu gắn mới lúc khởi động.
- Commit `c889789` yêu cầu bản restore có đúng tập `storage_key` trong cơ sở dữ liệu, từng bản mã ở nguồn và bản restore phải cùng SHA-256, và mọi mục thừa ở nguồn phải là một trong đúng hai tệp trạng thái đã xác định. Một tệp lạ, tệp người dùng thiếu, sai checksum hoặc hàng dữ liệu thay đổi đều làm cài đặt dừng.
- Mã ở `deploy/linux/install-day17.sh`. Sáu ca chạy trên chính đoạn đối chiếu trong installer đạt, gồm một ca chỉ có hai tệp trạng thái ở nguồn và năm tình huống phải bị từ chối. Log `restore-diagnosis.log` và `integrity-check-cases.log`.
- Lần triển khai lại `c889789` đã qua phép đối chiếu. Bản restore cách ly bảo toàn 60 đối tượng mã hóa và đủ 18 bảng SQLite. Backend khởi động trên bản restore, với khóa kho và dấu gắn SQLite mới. Log `deploy-c889789.log` và `deployed-data-c889789.log`.
