# Day 12 · Báo cáo triển khai staging

**12/12/2026 · GO cho staging dữ liệu giả tại `https://151.246.214.55/`.** Host key ECDSA khớp fingerprint chủ VPS xác nhận. Quyền root được kiểm trước và sau reboot bằng phiên Git Bash đã xác thực qua `ssh -O proxy`. Chế độ mở phiên mặc định của control socket lỗi chuyển file descriptor trên máy Windows.

## Gói phát hành

| Kiểm tra | Kết quả |
| --- | --- |
| Gói | `.verification/day11/release/securechat-lite-day11.zip`, 245.035 byte |
| SHA-256 | `6316539f394f49e2650fcfb05a8b251c8d54b0a3c2d93c66a6cd862645acb5cf`, khớp brief và tệp `.zip.sha256` |
| Cấu trúc | 93 tệp thường, gồm manifest và 92 tệp payload. CRC ZIP và toàn bộ SHA-256 trong manifest khớp. Đường dẫn thuộc danh sách cho phép, không có đường dẫn thoát thư mục, symlink hoặc tên trùng. |
| Dữ liệu nhạy cảm | Rà tên, định dạng và mẫu nội dung trên toàn archive, gồm source, tài liệu, cấu hình mẫu và bundle. Không phát hiện thông tin đăng nhập fixture, mật khẩu, khóa, `.env` hoạt động, database, tệp đính kèm thật hay log chẩn đoán. |
| Frontend | Cả ba tệp build khớp từng byte với `dist` đã lưu từ Day 11. Dùng artifact này để triển khai. |
| Python | SCP chuyển ZIP và bộ wheel. SHA-256 ZIP, 93 đường dẫn ZIP, manifest và wheel được kiểm lại trên VPS. Venv CPython 3.14.4 cài offline 30 wheel bằng `--require-hashes`; `pip check`, Alembic `0007_attachment_scans`, `alembic check` và startup đều đạt. OSV trả 0 advisory cho 30 phiên bản. [OSV](https://osv.dev/) |

SHA-256 của SQLite mặc định vẫn khớp giá trị Day 11 `C5397D82D31203D5D57A654C0BF6D3764817A17BAED90ED82B5B9730B7DA5EA4`. [Báo cáo Day 11](security/DAY11_FINAL_FIX_REPORT.md)

Hồi quy Day 12 trên source giải nén cách ly đạt 157/157 ca backend và vòng đời tệp, cùng 14/14 ca độc lập. Kiểm soát gốc vẫn 149 PASS, 0 FAIL, 15 BLOCKED và 3 NOT TESTED. [Retest](security/SECURITY_RETEST_RESULTS.md)

## VPS và nghiệm thu

| Hạng mục | Kết quả trên VPS |
| --- | --- |
| OS, CPU, RAM, SSD | Ubuntu 26.04 LTS x86-64, 4 vCPU, 3,8 GiB RAM dùng được, không swap, ext4 48 GiB. Ban đầu 3,2 GiB RAM và 45 GiB đĩa khả dụng. Sau triển khai còn 44 GiB đĩa. |
| Bản vá | Đã mô phỏng apt, áp dụng 7 cập nhật có ứng viên `resolute-security` và xác nhận không còn ứng viên bảo mật đang chờ sau cập nhật. Reboot có kiểm soát lúc 10:57 ngày 12/12/2026 giờ Bangkok. Boot ID đã đổi, kernel chạy `7.0.0-48-generic` và marker yêu cầu reboot đã hết. |
| Dịch vụ, listener, firewall | NGINX, SecureChat Lite và ClamAV hoạt động. Uvicorn dùng một worker tại `127.0.0.1:18080`. UFW mặc định từ chối inbound và cho phép TCP 22, 80, 443. Từ máy điều khiển, 22/80/443 truy cập được, 18080/3310 không truy cập được. ClamAV chỉ nghe Unix socket mode `0660`. |
| HTTPS và WSS | Chứng chỉ IP thật của Let's Encrypt được Chrome/Edge tin cậy. Chứng chỉ đầu tiên có hạn đến 01:33:44 ngày 19/12/2026, giờ Bangkok. HTTP trả `308`, `/api/health` HTTPS trả `200`, hai trình duyệt nhận WSS `101`. Certbot 5.11.0 trong venv riêng, `renew --dry-run` PASS, timer kiểm tra hai lần mỗi ngày và có hook reload NGINX. [Let's Encrypt](https://letsencrypt.org/2026/01/15/6day-and-ip-general-availability) · [Certbot](https://letsencrypt.org/2026/03/11/shorter-certs-certbot) |
| ClamAV | **PASS**. ClamAV 1.5.5, chữ ký 28208, `freshclam` hoạt động, socket trả `PONG`. Upload sạch và preview thành công. EICAR bị từ chối `422`, scanner dừng thì upload trả `503`. Diễn tập nạp lại 3.628.211 chữ ký mất khoảng 8 giây, RSS đỉnh 1.035 MiB và RAM khả dụng thấp nhất 2.128 MiB. [Yêu cầu ClamAV](https://docs.clamav.net/) |
| Backup và recovery | **PASS**. Snapshot mã hóa gồm DB và hai tệp, restore vào thư mục cách ly, thu hồi 16 phiên và đối chiếu SHA-256 từng tệp. Linux chạy 6/6 ca vòng đời upload. Timer backup bật hằng ngày lúc 09:00 giờ Bangkok. Quy trình lưu khóa recovery ngoài VPS và retention vẫn chờ chủ dữ liệu. [Vận hành](OPERATIONS.md) · [Rollback](ROLLBACK.md) |
| Hiệu năng VPS | 16 Member giả, 32 tin lưu, 512/512 lượt giao WSS, 0 lỗi. HTTP gửi tin p95 788,4 ms. Uvicorn dùng 1,9 giây CPU, bằng 115,4% một lõi trong lượt đo, RSS đỉnh 106,4 MiB. RAM khả dụng thấp nhất 2.046 MiB. Phân vùng dùng khoảng 3.298 MiB trong lượt đo. |

Sau reboot, SSH, NGINX, Uvicorn, ClamAV, freshclam và hai timer đều tự khởi động. UFW giữ chính sách và listener. Máy điều khiển xác nhận TLS tin cậy, `/api/health` trả `200` và 18080/3310 không mở ra ngoài. Bài smoke trên VPS đăng nhập thành công, đọc tin nhắn đã mã hóa từ trước reboot, tải tệp cũ với SHA-256 khớp, gửi WSS realtime và tải lại tệp mới đã quét. Snapshot và manifest restore trước reboot vẫn hiện diện.

Test01 và Test02 dùng lại hai tài khoản Member giả và hội thoại cá nhân hiện có. Admin01 là tài khoản quản trị staging riêng. Cả ba đã gửi và nhận tin trong cùng nhóm. Thông tin đăng nhập riêng được lưu bằng DPAPI CurrentUser ở thư mục riêng của Windows, ngoài repo. Hộp thoại `Open-Day12Login.ps1` tại `%LOCALAPPDATA%\SecureChat-Lite\Day12-Manual` chỉ hiển thị mật khẩu khi người dùng chọn xem tại máy. [Biên bản nghiệm thu](FINAL_ACCEPTANCE.md)

## Điều kiện còn mở

- Chờ kiểm tra điện thoại thật, bằng chứng mã hóa volume từ nhà cung cấp, phê duyệt retention và kho recovery tách quyền ngoài VPS, cùng nghiệm thu cảnh báo vận hành. E2EE chưa triển khai. [Rủi ro còn lại](security/RESIDUAL_RISKS.md)

Biên bản quyết định và số liệu kiểm soát nằm trong [nghiệm thu](FINAL_ACCEPTANCE.md) và [báo cáo bảo mật](security/FINAL_SECURITY_REPORT.md).
