# Mô hình đe dọa SecureChat Lite

## Tài sản và các ranh giới tin cậy

| Ranh giới | Tài sản và luồng dữ liệu | Kiểm soát đã kiểm tra và giả định cần xác minh |
| --- | --- | --- |
| Trình duyệt ↔ reverse proxy ↔ Uvicorn | Thông tin đăng nhập, cookie phiên, yêu cầu REST, WebSocket và nội dung hội thoại | Cookie production, Origin, CORS, phiên và số kết nối đã kiểm tra ở lớp ứng dụng. Trên hạ tầng thật cần TLS/WSS, proxy overwrite IP nguồn, backend loopback và luật chống cache nhạy cảm. |
| API ↔ SQLite | Argon2id, hash token, role, kỳ thành viên, tin nhắn, trạng thái đọc và audit trail | Tách quyền System Admin và quyền hội thoại. Đọc yêu cầu membership hợp lệ, sửa dùng kiểm tra quyền trong transaction. File DB phải được giới hạn quyền và mã hóa ở tầng vận hành nếu có dữ liệu nhạy cảm. |
| Upload ↔ staging ↔ kho tệp | Tên tệp, bytes, khóa lưu trữ, MIME, liên kết với hội thoại và thời điểm tham gia | Ràng buộc định dạng và lượng upload, lưu ngoài webroot, preview ảnh riêng và kiểm tra ACL. Tệp có định dạng hợp lệ vẫn có thể mang nội dung nguy hiểm khi mở. |
| Realtime hub ↔ các phiên trình duyệt | Sự kiện tin nhắn, cập nhật hội thoại, typing và tín hiệu thay đổi membership | Tác giả suy ra từ phiên. Kiểm tra membership khi phát và phiên khi reconnect. Quy định cách xử lý dữ liệu đã xếp hàng/đã bắt đầu truyền khi quyền thay đổi còn cần thống nhất. |
| Ứng dụng ↔ ảnh nhóm ngoài origin | URL ảnh do người dùng có quyền cấu hình, request từ thiết bị thành viên | `HttpUrl` giới hạn định dạng URL. Trình duyệt tải URL ảnh; đích ảnh nằm ngoài quyền quản lý của hệ thống nếu cho phép ảnh ngoài. [SC-01](SECURITY_FINDINGS.md) |
| DB và kho tệp ↔ người vận hành ↔ backup | Bản sao tin nhắn, hồ sơ users, lịch sử audit, hash mật khẩu và blob tệp | Phục hồi kiểm SHA-256, integrity/FK và thu hồi phiên. Quyền kho, mã hóa, khóa và xác thực nguồn snapshot phụ thuộc quy trình vận hành. |
| Source ↔ package registry ↔ release | Source, lockfile, venv, bundle và cấu hình triển khai | npm lockfile và inventory cục bộ đã kiểm. Một release Linux mới cần resolve và xác minh dependency tại đích trước khi phục vụ dữ liệu thật. |

## Tác nhân và tình huống ưu tiên

| Tác nhân | Tình huống cần kiểm soát | Bằng chứng hoặc việc còn lại |
| --- | --- | --- |
| Khách chưa xác thực | Đọc API riêng, dò tài khoản, lạm dụng auth hoặc audit | Các request ẩn danh nhận từ chối và login bị giới hạn. Tính đồng nhất về thời gian và ảnh hưởng ghi audit ở proxy thật còn chưa xác minh. |
| Member hoặc Group Admin | Vượt quyền, đọc nội dung nhóm cũ, giả người gửi, phát typing sai nhóm | Các kiểm tra độc lập và hồi quy thấy từ chối đúng theo thành viên và vai trò. Phát trong cửa sổ tranh chấp vẫn là rủi ro lý thuyết. |
| Người có quyền cấu hình nhóm | Yêu cầu tải ảnh do bên ngoài kiểm soát hoặc chia sẻ tệp có định dạng hợp lệ nhưng nguy hiểm | Giới hạn nguồn ảnh, CSP và quy trình xử lý tệp là các kiểm soát cần hoàn tất theo mức tin cậy. |
| Người giữ cookie hoặc thiết bị đã đăng nhập | Sử dụng phiên cũ sau khóa, logout hoặc thay đổi quyền | Phiên cũ bị từ chối trong các ca đã chạy. Phiên bearer hợp lệ cần được bảo vệ bằng cookie, TLS và quyền trên thiết bị. |
| Người hoặc tiến trình đọc/ghi storage | Đọc dữ liệu riêng, đổi bundle restore, giữ blob mồ côi | Đã chứng minh nội dung SQLite thử có thể đọc được. Cần quyền tối thiểu, mã hóa bản lưu, xác thực nguồn restore và kiểm soát dung lượng. |

TLS/WSS bảo vệ truyền tải. Mã hóa volume hoặc bản sao bảo vệ dữ liệu đã lưu theo phạm vi khóa. E2EE đòi hỏi server không đọc được nội dung bằng thiết kế mã hóa ở đầu cuối. SecureChat Lite hiện chưa triển khai E2EE. Mức tin cậy của môi trường thật còn phụ thuộc kiểm kê và nghiệm thu trên đích.
