# Day 21 · Ổn định và nghiệm thu bảo mật

Ngày 21/12/2026 (UTC+7). Baseline Git `74335a93c6fd89a84029171cd61832c2d0d3db1d`. HTTPS staging trả release `6936e6e502be504868878d41ff76d2ba9721d466`, schema `0011_notification_controls`. Mục tiêu tải giữ ở **50 người dùng đồng thời với SQLite**. Phạm vi nghiệm thu đã bỏ tích hợp và xác nhận nhận cảnh báo qua Telegram. Cơ chế giám sát và ghi log hiện có được giữ lại.

**NO-GO triển khai candidate lên staging và NO-GO production.** Candidate còn thiếu E2EE thực sự, bằng chứng p95 staging ổn định và nghiệm thu sau reboot. Staging tiếp tục phục vụ release đã nêu.

| Hạng mục | Trạng thái | Bằng chứng và điều kiện còn thiếu |
| --- | --- | --- |
| Ưu tiên tải lịch sử | **PASS** | Chrome baseline bắt đầu lấy lịch sử trước metadata nhóm và danh sách ghim ở 0/20 lượt. Với bản sửa, Chrome, Edge và WebKit đều đạt 20/20, hiển thị được tin và hoàn tất tải metadata và ghim. |
| p95 mở hội thoại | **FAIL** trên staging hiện hành. Candidate trên staging **NOT TESTED** | Hai lượt mới đạt p95 269,6 ms và 255,4 ms, mỗi lượt 20 mẫu. Day 20 đạt dưới 179 ms ở 1/5 lượt. Thay đổi chứng minh thứ tự yêu cầu, chưa chứng minh giảm độ trễ trên staging. |
| Tải 50 người trên SQLite | **PASS** trong lab Day 20 | 7.200,194 giây liên tục, 552 vòng, 5.520 lượt gửi, 22.080 lượt nhận, 81 tệp khớp SHA-256, 27 reconnect. Phạm vi giữ nguyên backend đã kiểm. Runtime staging và E2EE chưa có bằng chứng tương đương. |
| E2EE tin nhắn và tệp | **FAIL** hiện trạng | Backend giữ khóa và giải mã nội dung lịch sử và tệp. Candidate chưa tích hợp giao thức E2EE vào luồng ứng dụng. Rust và MSVC đã hoạt động. |
| Dependency của binding OpenMLS | **FAIL** cho 0.9.2. **PASS** kiểm tra OSV cho Wasm 0.10.0-rc.3 đã cập nhật lockfile | 0.9.2 vẫn còn `crypto-bigint 0.5.5`. OSV không trả kết quả advisory cho 113 package của bản Wasm RC đã cập nhật. |
| Khóa bản nháp cục bộ | **PASS** trong lab | Khóa AES-GCM không xuất được, lưu trong IndexedDB theo phạm vi phiên. Chrome, Edge và WebKit qua khôi phục, đọc bản nháp cũ, mã hóa lại, xóa key và bản nháp khi mất phiên. Backend 195/195. |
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

Đo lại release hiện hành bằng Chrome, viewport 390 × 844 và nhóm tổng hợp. Mỗi lượt 20 mẫu. Lượt khi đang build Rust có p50 200,2 ms, p95 269,6 ms và p99 437,2 ms. Lượt sau khi build xong có p50 183,0 ms, p95 255,4 ms và p99 402,9 ms. Trong lượt sau, request lịch sử có p95 230,4 ms. p95 từ bắt đầu request đến byte đầu là 153,9 ms, thời gian trước request 119,8 ms, tải body 1,6 ms và render sau response 13,5 ms. Các percentile tính riêng cho từng pha.

## 2. OpenMLS, E2EE và tệp

Rust/Cargo 1.100.1, MSVC và `wasm32-unknown-unknown` đã được xác minh trên Windows. OpenMLS 0.9.0 đã xác nhận toolchain nhưng bị loại khỏi candidate sau khi đối chiếu các advisory. Baseline upstream dùng `v0.9.2`, commit `8a8f83b4b61fc45f28facec25e914992b3465de6`. 0.9.1 vá GHSA-gc79-23g3-8g52 và 0.9.2 vá GHSA-94v4-rg25-x625 cùng GHSA-p276-g3f3-wwgh. 0.9.2 đạt 366 kiểm thử native, 0 lỗi và 4 ca bị bỏ qua bởi upstream. [Thông báo bảo mật OpenMLS](https://github.com/openmls/openmls/security/advisories)

Các lệnh từ checkout sạch để tái lập baseline và build browser bản RC đã cập nhật dependency.

```powershell
git clone --branch v0.9.2 --depth 1 https://github.com/openmls/openmls.git .verification/day21/openmls-0.9.2
.\scripts\Test-OpenMlsWasm.ps1
git clone --branch openmls-v0.10.0-rc.3 --depth 1 https://github.com/openmls/openmls.git .verification/day21/openmls-0.10-rc.3
cargo install --locked --target-dir .verification/day21/wasm-bindgen-cache --root .verification/day21/wasm-bindgen-cli-029 wasm-bindgen-cli --version 0.2.129
.\scripts\Build-OpenMlsBrowser.ps1 -WasmBindgen .verification/day21/wasm-bindgen-cli-029/bin/wasm-bindgen.exe
node apps/web/tests/openmls-browser.mjs .verification/day21/openmls-device-binding/web --verified-devices
```

Script kiểm revision và lockfile, build Wasm và in SHA-256. Bản vá binding đối chiếu KeyPackage với định danh và khóa công khai đã được xác minh, hỗ trợ loại thiết bị theo khóa đã xác minh và trả lỗi cho loại bản tin ngoài luồng group message. Phép thử trình duyệt dùng các khóa tổng hợp xác minh trước, gửi nhận ciphertext và đối chiếu quyền đọc sau khi loại thiết bị trong nhóm ba thiết bị. [Cách nạp module Wasm](https://wasm-bindgen.github.io/wasm-bindgen/reference/deployment.html)

Bản binding 0.9.2 với lockfile đã cập nhật đạt Chrome, Edge và WebKit trên Windows. Artifact trình duyệt của lần đo có SHA-256 `B2FA32DD22E802E99863E8B4A443FDFDE95C01A49EBCD6CC1CA5257850DED78A`. Artifact chỉ nằm trong thư mục kiểm thử cục bộ.

Kiểm tra OSV đối chiếu 139 package theo dependency graph của binding Wasm. Khóa `serde_json` ở 1.0.157 và `ctutils` ở 0.4.4 đã loại các mục tương ứng khỏi kết quả. `crypto-bigint 0.5.5` vẫn đi qua `elliptic-curve 0.13.8` và các crate của provider RustCrypto. Bản vá khuyến nghị nằm ở nhánh API mới. Chưa có thay thế tương thích được xác minh. OSV cũng báo `curve25519-dalek` 4.1.3 và 5.0.0; advisory ghi phạm vi x86_64 với AVX-512, còn mục kiểm này là Wasm. Cần đánh giá riêng trước khi phát hành bất kỳ bản native nào. [RustSec crypto-bigint](https://rustsec.org/advisories/RUSTSEC-2026-0387) · [RustSec ctutils](https://rustsec.org/advisories/RUSTSEC-2026-0385) · [RustSec serde_json](https://rustsec.org/packages/serde_json.html) · [RustSec curve25519-dalek](https://rustsec.org/advisories/RUSTSEC-2026-0620)

Provider libcrux 0.4.0 riêng lẻ qua `cargo check` cho Wasm khi bật nguồn ngẫu nhiên trình duyệt `wasm_js`. Quét 65 package vẫn báo RUSTSEC-2026-0329, -0330 và -0331. Binding hiện dùng thêm `openmls_basic_credential` với RustCrypto, nên việc đổi provider riêng lẻ chưa loại chuỗi dependency cũ khỏi ứng dụng. [Provider của OpenMLS](https://book.openmls.tech/traits/traits.html)

Bản thử `openmls-v0.10.0-rc.3`, commit `564e52fa06b3af04f1dc726de912c21cace5d26d`, chuyển sang `crypto-bigint 0.7.12` trong lockfile upstream. Sau khi khóa thêm `serde_json 1.0.157` và `curve25519-dalek 5.1.0`, OSV không trả advisory cho 113 package trong cây dependency Wasm. Bản này build thành công và qua kiểm thử binding trên Chrome, Edge và WebKit. SHA-256 artifact trình duyệt của lần build trực tiếp là `2B134AB524F43DBB56F279EF6798DBD12A6A267CAB35F32A826EA3C18C51950B`. Kết quả giới hạn ở các phiên bản đã quét vào ngày kiểm và luồng binding trong lab. Kiểm thử toàn bộ upstream native của bản RC còn NOT TESTED.

Binding chỉ nhận khóa công khai đã xác minh từ caller. Ứng dụng vẫn thiếu đăng ký và xác minh thiết bị ngoài băng, lưu trạng thái MLS xuyên lần mở, đồng bộ epoch với quyền hội thoại và transport lưu bản mã. Cần tích hợp cùng tìm kiếm, Push, tệp, thu hồi và phục hồi. PWA vẫn cần xác định biên tin cậy cho mã client do máy chủ phân phối. Với tin và tệp E2EE, máy chủ chỉ nhận ciphertext và metadata cần thiết. Giữ dữ liệu legacy nguyên vẹn và phân loại rõ lịch sử trước khi duyệt migration. [Kiến trúc MLS](https://www.rfc-editor.org/rfc/rfc9750)

Endpoint `draft-scope` trả định danh phạm vi phiên thay cho khóa dùng để ghi bản nháp mới. Browser tạo khóa không xuất được, dùng nó để mã hóa dữ liệu local và lưu bằng IndexedDB. Endpoint legacy chỉ được frontend mới gọi khi cần đọc và chuyển một bản nháp từ v1. Kiểm thử đã xác minh mất phiên xóa bản nháp và key, còn bản nháp còn phiên khôi phục sau reload. Việc bản nháp giữ khóa cục bộ chưa thay đổi cơ chế đọc tin nhắn và tệp.

Tệp E2EE cần kiểm tra trước khi mã hóa và sau khi thiết bị giải mã. Cần kiểm tra khả năng máy quét trên Windows, iPhone và Android theo từng nền tảng. PWA chỉ có bằng chứng xác thực định dạng trong lab, chưa có bằng chứng thay thế máy quét mã độc của hệ điều hành. Giữ ClamAV cho tệp legacy, cấm tự mở tệp rủi ro và giữ plaintext cùng khóa ngoài VPS. [Thiết kế và bằng chứng lab Day 20](DAY20_E2EE_IMPLEMENTATION_REPORT.md)

## 3. Hạ tầng, dữ liệu và rollout

SSH dùng known-hosts đã ghim. Kernel đang chạy `7.0.0-48-generic`, hệ thống chưa yêu cầu reboot. NGINX kiểm tra cấu hình thành công, backend lắng nghe loopback, UFW chỉ cho phép 22/80/443, phân vùng dữ liệu dùng 36%. ClamAV có chữ ký main, daily và bytecode. Job backup, gia hạn chứng chỉ và kiểm tài nguyên gần nhất đều báo thành công. Chứng chỉ đang phục vụ hết hạn lúc 22:11:17 ngày 25/12 (UTC+7). Kiểm tra release qua HTTPS và WSS sau restore vẫn đạt.

Snapshot `snapshot-20261221T020000Z` được tạo tự động lúc 09:00 UTC+7. Restore trên VPS vào thư mục riêng chạy kiểm checksum của database, kiểm SQLite integrity và khóa ngoại, giải mã để kiểm đọc tin legacy, rồi đối chiếu SHA-256 và dung lượng của 66 tệp (82.184.556 byte). Đã dọn bản sao restore sau khi kiểm xong. Release và dữ liệu staging tiếp tục dùng đường dẫn hiện hành. Ca WSS tạo và kết thúc một phiên đăng nhập tổng hợp, giữ nguyên mật khẩu.

1. Thực hiện reboot trong cửa sổ được duyệt có ngày, giờ bắt đầu và giờ kết thúc UTC+7, sau khi xác minh snapshot và SSH dự phòng. Ghi thời điểm và boot ID trước và sau. Kiểm tra SSH, backend, HTTPS/WSS, scanner, firewall, timer, phiên bản và đọc lại tệp tổng hợp. Ghi RTO thực đo.
2. Chỉ triển khai candidate sau khi đạt các cổng bảo mật và hiệu suất. Kiểm tra manifest, chuẩn bị rollback và đối chiếu dữ liệu người dùng trước/sau, giữ nguyên tài khoản và thông tin xác thực.

[Quy trình phục hồi](DISASTER_RECOVERY_GUIDE.md) · [Bằng chứng phục hồi Day 20](DAY20_RECOVERY_REPORT.md) · [Checklist Day 21](DAY21_CHECKLIST.docx)
