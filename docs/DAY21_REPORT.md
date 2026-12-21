# Day 21 · Ổn định và nghiệm thu bảo mật

Ngày 21/12/2026 (UTC+7). Baseline Git `74335a93c6fd89a84029171cd61832c2d0d3db1d`. HTTPS staging trả release `6936e6e502be504868878d41ff76d2ba9721d466`, schema `0011_notification_controls`. Mục tiêu tải giữ ở **50 người dùng đồng thời với SQLite**. Phạm vi nghiệm thu đã bỏ tích hợp và xác nhận nhận cảnh báo qua Telegram. Cơ chế giám sát và ghi log hiện có được giữ lại.

**NO-GO triển khai candidate lên staging và NO-GO production.** Candidate còn thiếu E2EE thực sự, bằng chứng p95 staging ổn định và nghiệm thu sau reboot. Staging tiếp tục phục vụ release đã nêu.

| Hạng mục | Trạng thái | Bằng chứng và điều kiện còn thiếu |
| --- | --- | --- |
| Ưu tiên tải lịch sử | **PASS** | Chrome baseline bắt đầu lấy lịch sử trước metadata nhóm và danh sách ghim ở 0/20 lượt. Với bản sửa, Chrome, Edge và WebKit đều đạt 20/20, hiển thị được tin và hoàn tất tải metadata và ghim. |
| p95 mở hội thoại | **FAIL** trên staging hiện hành. Candidate trên staging **NOT TESTED** | Bằng chứng Day 20 đạt dưới 179 ms ở 1/5 lượt staging. p95 Chrome loopback từ 91,4 lên 96,2 ms trong phép đo Day 21. Thay đổi chứng minh thứ tự yêu cầu, chưa chứng minh giảm độ trễ. |
| Tải 50 người trên SQLite | **PASS** trong lab Day 20 | 7.200,194 giây liên tục, 552 vòng, 5.520 lượt gửi, 22.080 lượt nhận, 81 tệp khớp SHA-256, 27 reconnect. Phạm vi giữ nguyên backend đã kiểm. Runtime staging và E2EE chưa có bằng chứng tương đương. |
| E2EE tin nhắn và tệp | **FAIL** hiện trạng. Xác minh upstream **BLOCKED** | Backend giữ khóa và giải mã nội dung lịch sử và tệp. Candidate chưa tích hợp giao thức E2EE. Máy Windows chưa tìm thấy Cargo khi kiểm tra, script dừng trước bước build upstream. |
| An toàn tệp | **PASS** kiểm tra định dạng trong lab Day 20. **NOT TESTED** luồng E2EE và quét mã độc trên thiết bị | Kiểm tra chữ ký định dạng, MIME và dung lượng đã có bằng chứng cho bộ mẫu tổng hợp. ClamAV vẫn áp dụng cho tệp legacy. Cần xác minh quy trình trước mã hóa và sau giải mã trên thiết bị, cả luồng cảnh báo và tải xuống. |
| Hạ tầng staging | **PASS** tại thời điểm đo | SSH xác thực UID 0. HTTPS xác minh chứng chỉ; WSS với tài khoản tổng hợp nhận pong rồi đăng xuất. NGINX, backend, ClamAV, freshclam và các timer đều active và enabled. UFW hoạt động. |
| Backup/restore và tự khởi động | **PASS** restore cách ly Day 21. **BLOCKED** reboot và khôi phục trên máy thay thế | Snapshot tự động ngày 21/12 restore trong 1.280 ms. Kiểm tra 29 tài khoản, 498 tin và 66 tệp khớp SHA-256. Unit cách ly Day 20 phục hồi sau SIGKILL trong 4.293 ms. Chưa có cửa sổ reboot được duyệt. |
| Bảo mật và phát hành | **BLOCKED** | Giữ bằng chứng Day 20 cho mã backend chưa đổi, gồm 194/194 kiểm thử. Candidate phải qua nghiệm thu E2EE, hồi quy quyền truy cập và an toàn tệp, kiểm tra công cụ cài đặt thực tế, xác minh hiệu suất và phục hồi trước triển khai. |

## 1. Hiệu suất và hồi quy

Khi mở nhóm, frontend chạy các effect theo thứ tự khai báo. Metadata và danh sách ghim được yêu cầu trước trang lịch sử, trong khi trang lịch sử quyết định khi nào dòng tin đầu tiên xuất hiện. Đưa effect tải lịch sử lên trước hai yêu cầu phụ. Các yêu cầu vẫn chạy độc lập, cùng đường dẫn hiện có và cùng điều kiện xác thực. Dữ liệu Day 20 cho thấy phép đo backend loopback p95 7,88 ms và HTTPS trực tiếp từ Windows p95 64,08 ms. Trình duyệt staging vẫn có các lượt cao hơn đáng kể. Thứ tự cũ là một yếu tố cạnh tranh kết nối có thể tái hiện. Đóng góp định lượng của thay đổi lên staging còn chưa đo.

Phép đo local dùng HTTP loopback, nhóm tổng hợp, viewport 390 × 844, ba lượt làm nóng và 20 mẫu. Độ trễ tính từ thao tác mở tới khung hình hiển thị dòng tin đầu. Bản dựng frontend chạy thành công và vẫn có cảnh báo kích thước chunk trên 500 kB.

| Trình duyệt | Lịch sử bắt đầu trước | p50 (ms) | p95 (ms) | p99 (ms) |
| --- | ---: | ---: | ---: | ---: |
| Chrome baseline | 0/20 | 75,8 | 91,4 | 104,0 |
| Chrome candidate | 20/20 | 76,9 | 96,2 | 100,7 |
| Edge candidate | 20/20 | 82,5 | 108,4 | 116,6 |
| WebKit candidate | 20/20 | 112,0 | 133,0 | 133,0 |

Lệnh tái lập từ thư mục repo, sau khi dựng frontend và chuẩn bị trình duyệt Playwright hiện dùng.

```powershell
.\.venv\Scripts\python.exe scripts/run_day13_e2e.py --browser chrome --timeline-priority
.\.venv\Scripts\python.exe scripts/run_day13_e2e.py --browser msedge --timeline-priority
.\.venv\Scripts\python.exe scripts/run_day13_e2e.py --browser webkit --timeline-priority
```

Để tách tác động transport và UI, đo từ cùng máy, mạng, hồ sơ trình duyệt và fixture theo phương pháp Day 20. Ghi ALPN, thời gian xếp hàng, TTFB và thời gian render trong năm lượt. Mỗi lượt phải đạt p95 dưới 179 ms. Bản Day 20 đã thử thành công NGINX HTTP/2 trong môi trường cách ly. ALPN của staging hiện hành trong phép đo Day 20 là HTTP/1.1. Cần phép so sánh HTTP/1.1 với HTTP/2 trên topology tương đương trước khi quy nguyên nhân. [Bằng chứng hiệu suất Day 20](DAY20_PERFORMANCE_REPORT.md)

## 2. OpenMLS, E2EE và tệp

Mã upstream đã cố định ở tag `openmls-v0.9.0` và commit `3a3e35de3feeca8f6605143c464d5452ae584d43`. Checkout có lockfile và khai báo Rust tối thiểu 1.91. Cargo chưa có trên Windows hoặc VPS ở lần kiểm tra hiện tại. Công cụ đã chặn chạy trình cài đặt tự động ở Day 20. Cài Rustup chính thức trên Windows x64 theo toolchain MSVC. Nếu installer yêu cầu, cài Visual Studio Build Tools với workload **Desktop development with C++**. Mở PowerShell mới và chạy các lệnh sau. [Rustup trên Windows](https://rust-lang.github.io/rustup/installation/windows.html) · [Chuẩn bị Windows cho Rust](https://learn.microsoft.com/en-us/windows/dev-environment/rust/setup)

```powershell
rustup target add --toolchain stable-x86_64-pc-windows-msvc wasm32-unknown-unknown
cargo --version
.\scripts\Test-OpenMlsWasm.ps1
```

Script kiểm tra đúng revision và checkout sạch, chạy kiểm thử upstream, build Wasm bằng lockfile và in SHA-256 của artifact. Cổng tiếp theo gồm kiểm chứng binding và vòng đời khóa trên hai thiết bị, xác minh danh tính thiết bị, thay đổi thành viên, thu hồi và sự phục hồi có phê duyệt. Với tin và tệp mới, máy chủ chỉ nhận ciphertext và metadata cần thiết, Push mặc định chung, và khóa giải mã chỉ ở thiết bị đã xác minh. Giữ dữ liệu legacy nguyên vẹn trong lần nghiệm thu, có phân loại rõ lịch sử legacy và dữ liệu E2EE. Nghiệm thu trước khi cho phép migration.

Tệp E2EE cần kiểm tra trước khi mã hóa và sau khi thiết bị giải mã. Cần kiểm tra khả năng máy quét trên Windows, iPhone và Android theo từng nền tảng. PWA chỉ có bằng chứng xác thực định dạng trong lab, chưa có bằng chứng thay thế máy quét mã độc của hệ điều hành. Giữ ClamAV cho tệp legacy, cấm tự mở tệp rủi ro và giữ plaintext cùng khóa ngoài VPS. [Thiết kế và bằng chứng lab Day 20](DAY20_E2EE_IMPLEMENTATION_REPORT.md)

## 3. Hạ tầng, dữ liệu và rollout

SSH dùng known-hosts đã ghim. Kernel đang chạy `7.0.0-48-generic`, hệ thống chưa yêu cầu reboot. NGINX kiểm tra cấu hình thành công, backend lắng nghe loopback, UFW chỉ cho phép 22/80/443, phân vùng dữ liệu dùng 36%. ClamAV có chữ ký main, daily và bytecode. Job backup, gia hạn chứng chỉ và kiểm tài nguyên gần nhất đều báo thành công. Chứng chỉ đang phục vụ hết hạn lúc 22:11:17 ngày 25/12 (UTC+7). Kiểm tra release qua HTTPS và WSS sau restore vẫn đạt.

Snapshot `snapshot-20261221T020000Z` được tạo tự động lúc 09:00 UTC+7. Restore trên VPS vào thư mục riêng chạy kiểm checksum của database, kiểm SQLite integrity và khóa ngoại, giải mã để kiểm đọc tin legacy, rồi đối chiếu SHA-256 và dung lượng của 66 tệp (82.184.556 byte). Đã dọn bản sao restore sau khi kiểm xong. Release và dữ liệu staging tiếp tục dùng đường dẫn hiện hành. Ca WSS tạo và kết thúc một phiên đăng nhập tổng hợp, giữ nguyên mật khẩu.

1. Thực hiện reboot trong cửa sổ được duyệt có ngày, giờ bắt đầu và giờ kết thúc UTC+7, sau khi xác minh snapshot và SSH dự phòng. Ghi thời điểm và boot ID trước và sau. Kiểm tra SSH, backend, HTTPS/WSS, scanner, firewall, timer, phiên bản và đọc lại tệp tổng hợp. Ghi RTO thực đo.
2. Chỉ triển khai candidate sau khi đạt các cổng bảo mật và hiệu suất. Kiểm tra manifest, chuẩn bị rollback và đối chiếu dữ liệu người dùng trước/sau, giữ nguyên tài khoản và thông tin xác thực.

[Quy trình phục hồi](DISASTER_RECOVERY_GUIDE.md) · [Bằng chứng phục hồi Day 20](DAY20_RECOVERY_REPORT.md) · [Checklist Day 21](DAY21_CHECKLIST.docx)
