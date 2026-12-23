# Phase 5.1 — Kháng xâm nhập và dependency

**PASS** SSH với host key đã ghim, HTTPS, WSS có xác thực, Member bị từ chối API Admin, NGINX, SQLite integrity và quyền truy cập của hai account đã xử lý. Cấu hình SSH, firewall và ứng dụng khác được giữ nguyên. Backend và backup có drop-in LimitCORE=0. Tiến trình backend còn chạy cùng PID, soft/hard giới hạn core hiện 0/0. Chưa tạo crash dump hoặc reboot để thử hiệu lực. Các biện pháp SQL injection, XSS, CSRF, IDOR, kiểm tệp và WS được xác minh trong phạm vi regression và kiểm mã nguồn, không suy rộng thành kết quả đánh giá xâm nhập toàn bộ.

**FIXED staging.** Audit môi trường Python staging thấy 12 cảnh báo ở pip 25.1.1. Đã nâng riêng pip lên 26.3 và audit lại. Còn đúng một cảnh báo trong inventory được quét, tại Pillow. Backend health đạt sau cập nhật. npm audit báo 0. Rust OSV kiểm 113 gói runtime của manifest OpenMLS 0.10-rc.3 được chọn và không in cảnh báo cho graph đó. Các graph thử nghiệm khác và build/native dependencies cần audit riêng trước khi chọn artifact cuối.

**FAIL dependency audit Pillow.** Staging thực tế dùng 13.0.0. Upstream công bố bản vá 13.1.0, nhưng endpoint bản phát hành PyPI trả 404 và index đang dùng chưa có wheel tương thích. Rà các đường xử lý ảnh thấy Pillow chỉ mở PNG/JPEG/WebP, có giới hạn pixel và avatar được chuẩn hóa lại. Ứng dụng hiện không gọi ImageMath và TIFF nằm ngoài allowlist. ClamAV, kiểm MIME và sandbox systemd hiện vẫn dùng. Giới hạn này giảm khả năng đi vào đường bị ảnh hưởng qua SecureChat trong mã đã đọc. Advisory vẫn mở tới khi có gói đã vá và kiểm lại ảnh/avatar. [Khuyến cáo Pillow](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9)

| Kịch bản với dữ liệu tổng hợp | Kết quả |
| --- | --- |
| Thiếu khóa, DB/sidecar/archive | **PASS** SQLCipher lab. Staging SQLite plaintext vẫn lộ metadata nếu có quyền đọc file. |
| Server chỉ có khóa của backend, Admin ngoài hội thoại | **PARTIAL** bằng chứng thiết kế và relay lab. Backend legacy có khả năng giải mã, và E2EE thực tế chưa được phát hành. |
| Thiết bị thu hồi, thành viên bị loại, phát hiện bản mã không hợp lệ | **PASS** các ca lab có sẵn. Chưa kiểm end-to-end quy trình trên staging. |
| Backup và phục hồi | **PASS** v2 lab và hồi quy legacy. **BLOCKED** phục hồi khóa MLS và rehearsal chính thức trên dữ liệu staging. |

Phạm vi phát hiện credential UAT nằm trong [báo cáo sự cố](PHASE51_UAT_INCIDENT.md).
