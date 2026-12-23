# Phase 5.2 — Kết quả database và E2EE

Ngày 23/12/2026, UTC+7. Staging vẫn chạy frontend 254b7514334a57a774f485613463b6c14a38583c, backend 6097bf1a9208b2e7e4f698b008279a6c955f67a3 và schema 0015_accounts_and_avatars. origin/main được fast-forward từ 7ce9256 đến đúng frontend đã phát hành. SQLCipher baseline e5e6c92 và ứng viên Phase 5.2 ở local. Không đổi dữ liệu, tài khoản hay bản phục hồi staging.

| Phạm vi | Quyết định | Bằng chứng |
| --- | --- | --- |
| SQLCipher | **GO lab. NO-GO cutover staging.** | Windows 4/4 ca trọng điểm và Ubuntu 14/14. Unit cách ly nạp khóa systemd, từ chối quyền đọc file nguồn, giữ dữ liệu sau restart và tự khởi động khi tiến trình thử nghiệm bị dừng. Tin và tệp tạo sau cutover đọc được từ bản rollback format 2. Reboot staging và diễn tập cutover dữ liệu staging còn mở. |
| E2EE cá nhân | **GO relay lab. NO-GO phát hành.** | Enrollment, giữ key sau reload, ciphertext, retry idempotent và revoke đạt trên Chrome, Edge và WebKit mobile viewport. Composer, lịch sử và trao đổi state MLS lâu dài còn thiếu. |
| E2EE nhóm | **GO relay lab. NO-GO phát hành.** | Nhóm ba thiết bị vào epoch mới sau khi loại một thành viên. Thiết bị bị loại không lấy được bản mới từ relay hoặc mở bản mã epoch mới trong test chức năng. Control messages vẫn trao đổi qua harness. |
| E2EE tệp | **GO Worker lab. NO-GO phát hành.** | Worker mã hóa bằng Web Crypto AES-GCM, khóa mỗi file nằm trong bản tin MLS đã niêm phong. Chrome, Edge và WebKit khôi phục đúng dữ liệu hợp lệ và từ chối bản mã đã sửa. Chưa nối vào upload/download, metadata, cache, quét tệp, resume và phục hồi. |

## WebKit

Đã tái hiện lỗi trước khi Worker khởi tạo. Trong Windows WebKit headless, phép thử mở Settings theo desktop có thể dừng dù native showModal đã trả về. Probe mobile thành công ở lần mở đầu nhưng lần reload có lúc gọi control trước khi React dựng lại shell. Fixture WebKit mới dùng viewport mobile, chờ control nhìn thấy sau khi phiên khôi phục, mở panel qua handler React rồi tiếp tục thao tác enrollment, IndexedDB, Web Crypto, Worker, thu hồi và đổi epoch. Không tăng timeout hoặc đánh dấu SKIP. Kết quả này xác minh luồng lab trên WebKit mobile viewport. Desktop WebKit còn lỗi tái hiện riêng, Safari iPhone vật lý chưa kiểm.

## Rủi ro và phần còn mở

- Điểm chặn phát hành E2EE là phân phối danh tính/khóa thiết bị được xác minh độc lập với server, vận chuyển và xử lý Welcome/Commit, state MLS được mã hóa bền vững theo thiết bị, đồng bộ đa thiết bị, recovery và định tuyến fail-closed trong ứng dụng thật. Ca khóa không khớp bị Worker từ chối. Chưa có quy trình thực tế chặn server tự ý cấp tin cậy cho thiết bị giả mạo. Không ghi nhận lịch sử legacy là E2EE.
- PWA tin cậy JavaScript cùng origin. Nếu máy chủ phát hành JS bị kiểm soát, CSP và service worker cùng origin vẫn có thể phục vụ mã đã sửa. Khóa không xuất được giảm một lớp rủi ro; mã đang chạy cùng phiên vẫn có thể dùng quyền của người dùng để đọc nội dung hiển thị. Cần kênh phân phối mã hoặc xác minh thiết bị độc lập tùy mô hình tin cậy.
- Test synthetic xác minh ciphertext, key device không nằm trong payload relay, marker không xuất hiện trong dữ liệu kiểm và quyền thiết bị/thành viên. Không dùng filesystem hoặc khóa thật để mô phỏng chiếm VPS và không suy rộng kết quả lab sang toàn bộ staging.
- Một assertion lỗi từng làm pytest in cookie của fixture tổng hợp cục bộ. Cookie thuộc TestClient trong lab, không dùng được trên staging. Assertion đã đổi để traceback chỉ có mã phản hồi, và lần chạy lại đạt. Không có cookie đó trong diff hoặc artifact phát hành.
- Kiểm kê VPS thấy 1 DB plaintext hoạt động, 1 bản plaintext khác và 10 archive backup mã hóa trong vùng đã quét. Không xóa bản phục hồi. Chưa có cửa sổ reboot staging được duyệt.
- A021, A096, A117, B016/B017, A004, quyền avatar nhóm/phòng ban và quản lý thiết bị dùng bằng chứng Phase 5.1. Không sửa lại A017/A040. Passcode và các ca iPhone/Android thật vẫn theo checklist cũ.
- Pillow chưa có bản phát hành 13.1.0 trên PyPI tại thời điểm kiểm. Giữ allowlist định dạng và đường ảnh hiện hữu. Advisory được theo dõi riêng.

[Điều kiện chuyển đổi và rollback SQLCipher](security/PHASE52_SQLCIPHER_CUTOVER.md) · [Checklist thiết bị thật](PHASE51_UAT_CHECKLIST.md) · [Khuyến cáo Pillow](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9)
