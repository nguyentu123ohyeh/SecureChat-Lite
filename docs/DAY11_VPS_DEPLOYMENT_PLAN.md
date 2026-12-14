# Kế hoạch Day 11 cho VPS

**Chỉ chuẩn bị.** Quyết định hiện tại là CONDITIONAL GO cho staging dữ liệu giả, NO-GO cho staging dữ liệu thật và nhân viên sử dụng. Chưa kết nối VPS. [Báo cáo Day 11](security/DAY11_FINAL_FIX_REPORT.md)

## Xác minh gói phát hành

Gói staging mang tên `securechat-lite-day11.zip` và có tệp `.zip.sha256` bên cạnh. Kiểm tra `sha256sum -c securechat-lite-day11.zip.sha256` trên Linux. Sau giải nén, chạy `sha256sum -c SHA256SUMS` từ thư mục giải nén. Dùng source, migrations, `requirements.txt` và dist trong gói. Cài venv Linux riêng theo yêu cầu nền tảng đã kiểm kê. [Hướng dẫn gói](security/DAY11_FINAL_FIX_REPORT.md)

## Kiểm kê và điều kiện đầu vào

| Hạng mục | Điều cần xác nhận trước triển khai |
| --- | --- |
| Hệ điều hành | Linux x86-64 hoặc nền tảng đã có wheel Python phù hợp, distro còn cập nhật bảo mật, có systemd. Kiểm kê OS và runtime thật trước khi chọn gói. |
| Tài nguyên | Điểm khởi đầu staging tổng hợp là 2 vCPU và 2 GiB RAM khi tắt scanner, sau khi trừ phần dùng của dịch vụ khác. Đây là ngân sách để đo trên đích. Upload mặc định có thể giữ khoảng 300 MiB payload trong bộ nhớ, ngoài Python và OS. Dự trù ổ đĩa cho dữ liệu, blob cũ, một snapshot, một bản restore thử và staging đồng thời. Quota và retention phải được chốt từ số liệu thực. |
| Scanner | ClamAV khuyến nghị tối thiểu khoảng 3 GiB RAM, CPU 2 GHz và 5 GiB dung lượng trống cho bản thân scanner. Dự trù thêm cho SecureChat và các dịch vụ hiện hành. Nếu VPS thiếu headroom thì chỉ chạy staging giả với scanner tắt trong khi chờ quyết định. [Tài liệu yêu cầu ClamAV](https://docs.clamav.net/) |
| Gói | Python có `venv` và runtime tương thích với requirements, NGINX hoặc reverse proxy hiện có, CA roots và công cụ TLS đã được phê duyệt. Artifact Vite có thể build ở workspace rồi chuyển sang máy đích. Chỉ bổ sung ClamAV/freshclam khi được duyệt. |
| SSH | Host, cổng, user và phương thức xác thực đã cấp, fingerprint xác minh qua kênh tin cậy, quyền kiểm kê và sudo giới hạn ở SecureChat. Đối chiếu fingerprint trước khi thêm host vào known-hosts, dùng `StrictHostKeyChecking=yes` khi truy cập. |
| Mạng | Hostname HTTPS dành riêng hoặc địa chỉ tạm có chứng chỉ đúng tên, không trùng vhost. Xác định proxy đang nghe cổng nào và máy khách thử đến được hay không. Cổng backend chỉ loopback, SQLite và uploads không có listener công khai. Giữ quyền SSH hiện có, chỉ mở HTTPS hoặc HTTP cho ACME nếu thay đổi đó được duyệt. |

## Trình tự thực hiện sau phê duyệt

1. Chạy kiểm kê chỉ đọc trong [hướng dẫn triển khai](DEPLOYMENT.md). Ghi OS, dung lượng dự trữ, cổng, NGINX, systemd và backup đã có. Xác nhận dấu vân tay SSH qua nguồn độc lập. Chốt đường quay lui và người trực sự cố trước khi đụng đến proxy.
2. Xác định release, user riêng và các thư mục release, `data`, uploads, backup, cấu hình và khóa. Tạo venv riêng. Dùng `npm ci` và production build đã xác minh. Cài dependency Python, ghi phiên bản đã resolve, quét lại trong đúng nền tảng đích. Không chép `.env`, venv, data hay khóa từ máy dev.
3. Chỉ dùng database trống với dữ liệu giả ở staging. Cấp hai keyring độc lập, diễn tập recovery, cấu hình `SECURECHAT_ENVIRONMENT=production`, origin HTTPS và đường dẫn tuyệt đối. Chạy `alembic upgrade head` và `alembic check` đến `0007_attachment_scans`, rồi tạo Admin bằng CLI tương tác. Dữ liệu cũ nếu được duyệt đi theo [migration offline](security/ENCRYPTION_MIGRATION.md), luôn ghi sang đích mới.
4. Cài unit systemd một worker, bind `127.0.0.1`. Thêm vhost riêng với lên cấp WebSocket, TLS tin cậy, CSP, cookie, proxy headers và giới hạn body. Dùng `nginx -t`, `systemd-analyze verify` và kiểm tra dịch vụ liên quan trước/sau khi reload đã được duyệt. Kiểm firewall theo chính sách hiện có trước nhận truy cập.
5. Dùng trình duyệt thật trên desktop và điện thoại để xác minh TLS, `/api/health`, `101` qua WSS, Origin, CSRF, cookie, CSP, upload/preview và quyền thu hồi. Lặp lại luồng nghiệm thu cùng tải có giới hạn. Tại đích, xác minh backup định kỳ, journal, ACL, scan socket và xử lý lỗi nếu scanner được duyệt, rồi test restore có khóa recovery.
6. Đóng staging giả bằng biên bản riêng. Nếu được yêu cầu staging thật hoặc mở nhân viên sử dụng, cần phê duyệt riêng của chủ dự án, bằng chứng staging, ngữ nghĩa E2EE theo yêu cầu nghiệp vụ, scanner hoặc kiểm soát file đã nghiệm thu, retention và khả năng phục hồi. [Checklist](security/PRODUCTION_SECURITY_CHECKLIST.md) · [Rollback](ROLLBACK.md)

## Quyết định cần chủ dự án

- Chốt VPS, hostname/chứng chỉ, cửa sổ bảo trì, quyền SSH và phạm vi chỉnh NGINX/firewall.
- Chốt ngân sách tài nguyên và có triển khai ClamAV hay áp dụng chính sách chặn/hạn chế tệp trước khi có scanner. Chọn cách xử lý tệp legacy chưa quét, quota và thời hạn giữ blob đã gỡ hoặc orphan.
- Chốt E2EE là điều kiện bắt buộc hay phạm vi mã hóa máy chủ được phép dùng cho phân loại dữ liệu đề xuất. Không coi kết quả Day 10 là sự chấp thuận thay đổi yêu cầu E2EE.
- Chỉ định giữ khóa, kho backup ngoài máy, thời điểm diễn tập recovery, RPO/RTO, release rollback và quyền phê duyệt chuyển dữ liệu thật.

Thông tin cần chủ dự án cung cấp trước khi bắt đầu là IP VPS, cổng SSH, username, fingerprint máy chủ đã xác minh, OS, CPU/RAM/dung lượng trống, hostname HTTPS tạm, và quyền triển khai staging dữ liệu giả bằng kênh truy cập đã cấu hình. Không chia sẻ mật khẩu, khóa riêng hoặc giá trị keyring qua chat. [Triển khai](DEPLOYMENT.md) · [Vận hành](OPERATIONS.md)

Sau duyệt, tạo symlink `current/.env` đến cấu hình private cho CLI. Cấp keyring riêng bằng `python -m app.core.keyring data /etc/securechat-lite/keys/data.json` và `python -m app.core.keyring backup /etc/securechat-lite/backup-key.json` bằng danh tính theo quyền đích. Bảo vệ thư mục và tệp trước khi chạy. Dùng `/bin/sh deploy/linux/init-staging.sh` dưới user dịch vụ sau khi kiểm đường dẫn SQLite mới và cấu hình. Dùng `deploy/linux/securechat-upstream.inc` với vhost SSL, kiểm `nginx -t` và `systemd-analyze verify`. Đặt quyền môi trường/venv và runtime theo hướng dẫn triển khai. Luồng staging này chỉ cấp tài khoản giả qua Admin và không dùng database mặc định của workspace.
