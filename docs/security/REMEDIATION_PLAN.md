# Kế hoạch khắc phục sau audit

## Ma trận xử lý Day 8

| Finding | Bằng chứng audit | Tệp hoặc ranh giới ảnh hưởng | Phương án và tiêu chí nghiệm thu | Kết quả Day 8 |
| --- | --- | --- | --- | --- |
| SC-01 | URL ảnh nhóm đến `<img>` | `api/groups.py`, `Avatar.tsx`, CSP | Chỉ cho phép ảnh raster trong `/assets/` cùng origin. URL ngoài bị từ chối, dữ liệu cũ dùng avatar fallback, không tạo request ảnh ngoài. | FIXED trong client và API đã thử. |
| SC-02 | Lỗi Admin ẩn danh ghi SQLite | `api/admin_audit.py`, `main.py`, mẫu NGINX | Một bản ghi mẫu mỗi route quản trị trong 60 giây trên worker. Giữ audit đầy đủ theo danh tính đã xác thực, đặt giới hạn trước tầng ứng dụng. | FIXED ở ứng dụng, proxy đích còn chờ. |
| SC-03 | P08 plaintext, P11 broad ACL | `scripts/Set-StorageAcl.ps1`, `data`, `.env`, `app/backup.py` | Restricted token của Windows bị từ chối quyền đọc/ghi/xóa/thay tệp, danh tính ứng dụng vẫn truy cập được. Mã hóa DB/tệp/bundle theo thiết kế được duyệt rồi lặp lại P08. | PARTIAL. ACL cục bộ pass. Plaintext OPEN. |
| SC-04 | Chỉ kiểm định dạng/MIME/chữ ký | Luồng `api/attachments.py`, `services/file_types.py` | Giữ các kiểm soát hiện tại và bổ sung scanner ở ranh giới trước công bố, có chính sách khi scanner không khả dụng. | OPEN. [Kế hoạch Day 9](DAY9_IMPLEMENTATION_PLAN.md) |
| SC-05 | Khoảng giữa kiểm quyền và gửi | `services/realtime.py`, các route ghi auth/Admin/groups | Quyết định gửi và commit thu hồi cùng biên trong một worker. Test xác định luồng đã xếp trước commit, gồm lock, reset, revoke, remove, leave và rejoin. | PARTIAL. WebSocket đã sửa và kiểm lại. HTTP stream đã được chấp thuận có thể hoàn tất. |
| SC-06 | P09 thiếu CSP SPA | `vite.config.ts`, `DEPLOYMENT.md` | Header cưỡng chế CSP từ frontend production-style, không unsafe-inline/eval, ảnh ngoài bị chặn trên Chrome/Edge, luồng chuẩn pass. | FIXED cục bộ. TLS/WSS và NGINX thực chờ nghiệm thu. |
| SC-07 | Manifest SHA-256 chưa xác thực nguồn | `app/backup.py`, ACL của bundle | Giới hạn quyền ghi bản sao tại máy, xác thực nguồn bundle bằng cơ chế được duyệt trước khi restore thật. | PARTIAL. DACL đã xử lý, xác thực nguồn OPEN. |
| SC-08 | Blob công bố trước commit | `services/attachments.py`, `services/storage.py` | Giữ rollback hiện có, thiết kế đối chiếu chỉ đọc, quota và retention. Chứng minh xử lý orphan ở đợt được phép thử lỗi process. | OPEN. |
| SC-09 | Thiếu telemetry auth | `services/auth.py`, `api/auth.py`, `main.py` | Log số lượt accepted/denied/throttled/logout theo khoảng thời gian, chỉ lưu số đếm. Kiểm tra không lộ bí mật. | FIXED ở ứng dụng, retention/alert VPS còn chờ. |
| SC-10 | Server đọc được nội dung, E2EE chưa có | Giao thức client, khóa thiết bị và vòng đời nhóm | Review lựa chọn đã được audit độc lập và PoC đủ xác thực thiết bị, thu hồi và phục hồi khóa. | OPEN. [Thiết kế mã hóa](DATA_ENCRYPTION_PLAN.md) |
| SC-11 | Python dùng dải phiên bản | `requirements*.txt`, pipeline release | Chốt bộ resolve theo nền tảng kèm hash, quét trên đích và xác minh cài sạch. | OPEN về khả năng tái tạo release. Advisory tập cục bộ 0. |

## Kế hoạch kiểm soát trước triển khai

## Điều kiện trước khi đưa người dùng hoặc dữ liệu thật vào staging

| Ưu tiên | Phát hiện | Thay đổi và điều kiện nghiệm thu |
| --- | --- | --- |
| G1 | SC-03, SC-07 | Xác minh user dịch vụ riêng, quyền DB và uploads, luồng backup mã hóa và một lần restore cách ly. Ràng buộc nguồn bản sao bằng kho chống sửa hoặc cơ chế xác thực manifest. Chủ vận hành chứng minh user ngoài phạm vi bị từ chối đọc tệp và kho sao lưu. |
| G2 | SC-01, SC-06 | Giới hạn ảnh nhóm về nguồn được phép. Cấu hình CSP của SPA, chạy thử Report-Only và xác nhận ảnh hợp lệ, tải tệp, API và WSS hoạt động khi bật cưỡng chế. |
| G3 | SC-02, SC-09 | Giới hạn request và ngân sách ghi audit lỗi ẩn danh ở lớp phù hợp. Tiếp tục ghi đầy đủ sự kiện quản trị xác thực. Bổ sung chỉ số `401`, `403`, `429`, lỗi audit và dung lượng, với log tối thiểu không ghi dữ liệu xác thực. |
| G4 | SC-04, SC-08 | Chốt chính sách nhận tệp, quota, tệp đã gỡ và retention. Triển khai scanner hoặc ký chấp nhận rủi ro với quy trình hạn chế tệp và hướng dẫn người dùng trong staging. |
| G5 | N04–N06 | Kiểm tra URL và chứng chỉ tin cậy, proxy ghi đè IP nguồn, Uvicorn loopback, `101` qua WSS, cờ cookie, header, reconnect và nghiệm thu trên máy tính/điện thoại. [Checklist](PRODUCTION_SECURITY_CHECKLIST.md) |

## Việc có thể xử lý sau khi các điều kiện trên đạt

- **SC-05** Làm rõ ngữ nghĩa thu hồi khi hàng đợi realtime hoặc stream đang truyền. Thêm hồi quy về thứ tự phát khi membership đổi và đo trên staging tổng hợp. Nếu nghiệp vụ bắt buộc thu hồi tức thời cả luồng đang truyền, chuyển mục này thành điều kiện trước khi đưa dữ liệu thật.
- **SC-08** Tự động hóa đối chiếu orphan ở chế độ báo cáo và xử lý với thời gian an toàn. Giữ quota và retention theo G4 trong thời gian chờ.
- **SC-11** Tạo bộ dependency Python được chốt theo nền tảng và hash, rồi kiểm chứng cài đặt sạch. Quét bản resolve thực tế trước lần phát hành trên đích.
- **SC-10** Tiếp tục công bố rằng sản phẩm chưa có E2EE. Xem xét như một thay đổi yêu cầu riêng nếu cần bảo vệ nội dung khỏi cả máy chủ hoặc người vận hành.

Chủ dự án ghi rõ người chịu trách nhiệm, thời hạn và bằng chứng cho mỗi mục. Chỉ mở staging có dữ liệu thật khi các điều kiện G1–G5 được xác nhận. Trạng thái Production Ready cần nghiệm thu riêng trên môi trường VPS thực.
