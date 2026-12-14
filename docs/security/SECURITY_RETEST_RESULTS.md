# Kết quả retest bảo mật

## Day 12 · 12/12/2026

### Preflight trước triển khai

Rà 167 kiểm soát theo bốn nhóm trong bảng Day 11 và đối chiếu các mục còn mở với ma trận gốc. Chạy lại trên source giải nén từ ZIP đã xác minh, với test và dữ liệu giả tách khỏi workspace mặc định. Kết quả là **157/157 ca backend gồm 6 lifecycle**, và **14/14 ca độc lập**. Lượt độc lập đầu dừng ở fixture thiếu keyring thử và lượt kế tiếp thiếu ảnh fixture; cả 14 ca qua sau khi thêm hai phụ thuộc vào thư mục cách ly. Manifest và frontend build đã đối chiếu lại. [Báo cáo triển khai](../DAY12_DEPLOYMENT_REPORT.md)

| Nhóm trong ma trận gốc | Bằng chứng Day 12 và trạng thái |
| --- | --- |
| 123 hồi quy gốc, 14 độc lập | PASS trong các lượt hồi quy trên source đóng gói. |
| P01–P11 | Giữ 11 PASS theo Day 11. Day 12 bổ sung đối chiếu dist, kiểm ZIP/manifest, rà marker nhạy cảm và kiểm SHA-256 SQLite mặc định. |
| N03 | PASS cục bộ. Vòng đời upload, crash/restart và recovery lặp chạy lại ở Windows. Kiểm thử Linux chờ VPS. |
| B01–B10, N04–N08 | 15 BLOCKED. Ưu tiên đo quyền/volume Linux, firewall, TLS/WSS và proxy, thiết bị thật, scanner, telemetry và backup. Bằng chứng phòng thủ hiện có ghi tại từng ID. |
| N01, N02, N09 | 3 NOT TESTED theo định nghĩa ban đầu. |

Tổng trước khi triển khai là **149 PASS, 0 FAIL, 15 BLOCKED, 3 NOT TESTED**. [Ma trận gốc](PENETRATION_TEST_REPORT.md)

### Retest trên VPS

| Kiểm soát | Trạng thái | Bằng chứng |
| --- | --- | --- |
| N03 | PASS | 6/6 ca Linux, bao gồm dừng process ở bốn điểm trước/sau commit và liên kết, tranh chấp lease và cách ly legacy. Inventory live có 2 blob tham chiếu, 0 thiếu và 0 orphan/pending. |
| N04 | BLOCKED | DB và keyring `0600`, dữ liệu `0700`, kiểm quyền đọc bị từ chối với user không được cấp. Ổ VPS ext4, mã hóa lớp volume của nhà cung cấp chưa có bằng chứng. |
| N05 | PASS | Chứng chỉ IP thật, gia hạn mô phỏng, HTTPS `200`, HTTP `308`, WSS `101`, Origin không hợp lệ bị từ chối, cookie bảo mật và CSP được Chrome/Edge thực thi. Proxy chỉ tới loopback. |
| N06 | BLOCKED | Chrome desktop và Edge giả lập 390 × 844 trên mạng thật PASS. Cần kiểm tra điện thoại thật. |
| N07 | PASS | ClamAV 1.5.5 cập nhật chữ ký, socket `0660`, tệp sạch qua, EICAR trả `422`, scanner dừng trả `503`, download bị từ chối cho người không có quyền. |
| N08 | BLOCKED | Timer backup hoạt động, restore cách ly thành công, kiểm SHA-256 hai tệp và thu hồi 16 phiên. Chờ retention, kho ngoài VPS và cảnh báo. |

Sau retest VPS có **151 PASS, 0 FAIL, 13 BLOCKED, 3 NOT TESTED** trên 167 kiểm soát. B01–B10 vẫn BLOCKED theo phép thử gốc. N01, N02 và N09 vẫn NOT TESTED. VPS đã hoàn thành tải chức năng giới hạn. [Rủi ro còn lại](RESIDUAL_RISKS.md) · [Báo cáo triển khai](../DAY12_DEPLOYMENT_REPORT.md)

### Kiểm chứng sau reboot

Boot ID đổi và kernel chạy `7.0.0-48-generic`. SSH với host key đã ghim, NGINX, backend, ClamAV, freshclam, cả hai timer và UFW được kiểm tra lại. HTTPS từ máy điều khiển qua TLS tin cậy và WSS qua NGINX hoạt động. Bài smoke xác nhận chat đã lưu trước reboot, tệp cũ có SHA-256 khớp, gửi tin realtime và tệp mới qua scanner. Chữ ký ClamAV còn khả dụng. Các kết quả này củng cố N05 và N07, tổng 167 giữ nguyên. [Nghiệm thu](../FINAL_ACCEPTANCE.md)

## Day 11

| Phạm vi | Tổng | PASS | FAIL | BLOCKED | NOT TESTED |
| --- | ---: | ---: | ---: | ---: | ---: |
| Hồi quy thuộc ma trận gốc | 123 | 123 | 0 | 0 | 0 |
| Kiểm soát độc lập | 14 | 14 | 0 | 0 | 0 |
| P01–P11 | 11 | 11 | 0 | 0 | 0 |
| B01–B10, N01–N09 | 19 | 1 | 0 | 15 | 3 |
| **Tổng** | **167** | **149** | **0** | **15** | **3** |

N03 chuyển sang PASS sau khi kiểm crash trước/sau commit, sau liên kết, restart, backup chứa blob đã commit và recovery lặp. Cơ chế lưu mới không tạo orphan trong cây tệp được công bố tại điểm gián đoạn xác nhận ngày trước. Payload chưa commit được giữ riêng để cách ly. Blob legacy đã công bố chỉ chuyển riêng khi dùng cờ tường minh. [Phục hồi tệp](ATTACHMENT_RECOVERY.md)

P01–P11 đối chiếu bằng lượt regression/backend, browser, build mới, advisory quét lại, kiểm SHA-256 và DACL. B01–B10 và N04–N08 vẫn BLOCKED. N01, N02, N09 vẫn NOT TESTED theo định nghĩa gốc. Tải chức năng có giới hạn chỉ chứng minh workflow và không thay đổi trạng thái đo đến mức cạn tài nguyên. [Báo cáo Day 11](DAY11_FINAL_FIX_REPORT.md)

`backend.xml` bao phủ 151 ca baseline và lượt đầu lifecycle. `lifecycle-final.xml` ghi 6/6 ca lifecycle cuối cùng. `independent.xml` có 14 pass và `browser.log` ghi acceptance/backup/restore. `load.json` ghi 16 Member, 32 tin, 512 lượt giao, 0 lỗi, p95 1.413 ms. Kiểm advisory trên các tập cài hiện hành ghi 0. Toàn bộ bằng chứng mới nằm trong `.verification/day11/`.

## Day 10

| Phạm vi | Tổng | PASS | FAIL | BLOCKED | NOT TESTED |
| --- | ---: | ---: | ---: | ---: | ---: |
| Hồi quy thuộc ma trận gốc | 123 | 123 | 0 | 0 | 0 |
| Kiểm soát độc lập | 14 | 14 | 0 | 0 | 0 |
| P01–P11 | 11 | 11 | 0 | 0 | 0 |
| B01–B10, N01–N09 | 19 | 0 | 1 | 15 | 3 |
| **Tổng** | **167** | **148** | **1** | **15** | **3** |

Toàn bộ backend Day 10 pass 151/151, gồm 138 baseline và 13 ca mới. 14/14 ca độc lập pass. Test N03 chạy thành công theo kỳ vọng kiểm toán và tìm thấy orphan. Kiểm soát tính nhất quán N03 vẫn FAIL vì blob còn tồn tại sau ngắt tiến trình. [Lý do từng mục](RESIDUAL_RISKS.md)

| Kiểm tra | Trạng thái và bằng chứng trong `.verification/day10/` |
| --- | --- |
| P01–P03 | PASS. TypeScript, Vite build, Chrome/Edge xuyên luồng. `browser.log` cho biết restart/reconnect, 7 tệp khớp checksum, 18 phiên thu hồi khi restore. |
| P04–P07 | PASS. npm và Python 0 advisory trong bộ đã kiểm, khóa phiên bản npm khớp, quét theo mẫu secret không thấy giá trị cần báo cáo. |
| P08 | PASS trên data test được mã hóa. Bộ kiểm chứng DB/WAL/SHM, blob, archive, khóa thiếu/sai, rotation, hỏng dữ liệu, và từ chối legacy chạy lại. |
| P09 | PASS trong preview cục bộ. Chrome và Edge kiểm CSP và fallback ảnh khác origin. NGINX HTTPS thật thuộc N05. |
| P10–P11 | PASS cục bộ. `integrity.json`, `acl.json`, `acl-probe.json`. Nâng bản sao `0005` lên `0007`, schema không lệch, SQLite integrity và khóa ngoại pass. SHA-256 DB mặc định giữ nguyên. ACL Windows vẫn chặn trên dữ liệu giả. |
| Tải 16 người | PASS cho workload. `load.json` có 32 tin, 512 lần giao, 0 lỗi và số đo latency/CPU/RAM. N02 vẫn chưa đo mức cạn tải. |
| Scanner | PASS với mock về clean/rejected/error, chờ quét, chặn tệp legacy và fail-closed. Để N07 BLOCKED tới khi có daemon thật. |

Lệnh kiểm backend dùng `pytest -q` với SQLite và `--basetemp` cách ly. Chạy riêng `test_controls.py` với keyring thử. Lệnh frontend dùng `npm run build` cùng dist riêng. Chạy `alembic upgrade head` và `alembic check` chỉ với bản sao. Dùng `npm audit`, `pip_audit`, Node chạy Playwright/Chrome/Edge và tải loopback độc lập. [Báo cáo cuối](DAY10_FINAL_SECURITY_AUDIT.md)

## Cập nhật Day 9

| Phạm vi 167 kiểm soát gốc | Tổng | PASS | FAIL | BLOCKED | NOT TESTED |
| --- | ---: | ---: | ---: | ---: | ---: |
| Hồi quy backend thuộc ma trận ban đầu | 123 | 123 | 0 | 0 | 0 |
| Kiểm soát độc lập | 14 | 14 | 0 | 0 | 0 |
| P01–P11 | 11 | 11 | 0 | 0 | 0 |
| B01–B10, N01–N09 | 19 | 0 | 0 | 10 | 9 |
| **Tổng** | **167** | **148** | **0** | **10** | **9** |

Day 9 chạy lại 132 test baseline hiện hành, gồm 9 ca mới từ Day 8, cùng 6 ca Day 9. Các ca được thêm sau audit nằm ngoài mẫu số 167. Một số fixture cũ được cập nhật để cấp khóa, chạy chuyển đổi offline với dữ liệu legacy, và kiểm tra định dạng ciphertext mới rồi giải mã đối chiếu. Kịch bản nghiệp vụ và số lượng test cũ được giữ.

| Kiểm soát | Bằng chứng Day 9 |
| --- | --- |
| P01–P03 | `tsc --noEmit` và Vite build. Chrome/Edge với 1 Admin và 2 Member, chat, nhóm, ACL, preview, download, phiên, restart/reconnect, mobile mô phỏng, theme, encrypted CLI backup/restore. |
| P04–P07 | Quét npm/Python và kiểm lock npm, marker secret trong artifact/source. |
| P08 | PASS trên bản mã hóa nhưng chưa cutover DB mặc định. Không tìm thấy marker tin nhắn trong SQLite, WAL, SHM hoặc archive. Blob không còn định dạng PDF gốc, còn bản tải qua phiên hợp lệ khớp SHA-256. |
| P09 | PASS trên production-style preview Chrome/Edge, tiếp tục chặn ảnh khác origin. NGINX/TLS thật chờ. |
| P10 | PASS. Alembic trên bản sao `0005` → `0006`, schema khớp, SQLite integrity và khóa ngoại pass. SHA-256 DB mặc định giữ nguyên. |
| P11 | PASS trên Windows với DACL và fixture day8; quyền trên VPS chờ. |
| B01–B10 | BLOCKED đối với tái hiện khai thác gốc. Test phòng thủ tiếp tục chạy các ca từ chối phiên, role, origin và race commit đã có. |
| N01–N09 | NOT TESTED theo phạm vi gốc. Đã thử gián đoạn migration trước công bố, nhưng không giả lập process chết giữa lúc publish blob của N03. Hạ tầng, scanner thật, thiết bị thật, tải cực hạn và đo host ngoài vẫn chưa được nghiệm thu. |

Bằng chứng Day 9 lưu trong `.verification/day9/`, gồm hai tệp JUnit, log browser, advisory JSON và báo cáo tổng hợp. [Báo cáo Day 9](DAY9_ENCRYPTION_REPORT.md)

## Kết quả lịch sử Day 8

## 167 kiểm soát gốc

| Phạm vi | Tổng | PASS | FAIL | BLOCKED | NOT TESTED |
| --- | ---: | ---: | ---: | ---: | ---: |
| Hồi quy backend cũ | 123 | 123 | 0 | 0 | 0 |
| Kiểm soát độc lập cũ | 14 | 14 | 0 | 0 | 0 |
| P01–P11 | 11 | 10 | 1 | 0 | 0 |
| B01–B10, N01–N09 | 19 | 0 | 0 | 10 | 9 |
| **Tổng** | **167** | **147** | **1** | **10** | **9** |

Thêm **9/9 ca remediation PASS**, ngoài 167 kiểm soát gốc. Tổng pytest backend là 132/132, cộng 14/14 ca độc lập. [Ma trận gốc và ID](PENETRATION_TEST_REPORT.md)

| ID | Day 8 | Bằng chứng trong `.verification/day8/` |
| --- | --- | --- |
| P01–P02 | PASS | `npm run build` chạy `tsc --noEmit` rồi build Vite vào `dist/` cách ly. |
| P03 | PASS | `browser-final.log`, Chrome và Edge. Login, logout, tạo Member, chat cá nhân/nhóm, typing/unread, tệp ảnh/tài liệu/ZIP, preview/download, khóa/mở và thu hồi, restart/reconnect, mobile mô phỏng và Light/Dark. CLI backup/restore giữ 7 tệp và 58.255 byte, thu hồi phiên trong bản restore. |
| P04–P07 | PASS | `npm-audit.json`, `pip-audit.json`, `retest-summary.json`. npm và 42 gói Python không có advisory trong lần quét. Lock npm khớp và không trùng marker secret đã chọn. |
| P08 | **FAIL** | `retest-summary.json`. Tin nhắn giả vẫn đọc được trong SQLite snapshot và restore. |
| P09 | **PASS** | `browser-final.log`. CSP từ header preview cưỡng chế trên cả hai trình duyệt, chặn ảnh khác origin. Legacy avatar dùng fallback. NGINX thực và TLS/WSS vẫn hẹn ở N05. |
| P10 | PASS | `acl-application.json`, hash DB mặc định giữ nguyên. Bản sao nâng `0005` → `0006` và `alembic check` pass. SQLite integrity và khóa ngoại pass trên bản sao nâng và backup/restore có dữ liệu. |
| P11 | **PASS** | `acl-probe.json`, `acl-application.json`. Token Windows bị giới hạn bị từ chối mở handle đọc/ghi/xóa trên 7 mẫu riêng tư và bị từ chối quyền tạo mục thay thế. Danh tính ứng dụng mở được. DACL đã áp dụng trong workspace. |

## Ca remediation mới

`backend-final.xml` ghi từng ca dưới `tests.test_remediation`. Các ca kiểm tra ngân sách ghi audit ẩn danh, avatar cùng origin, telemetry không chứa dữ liệu nhạy cảm, cộng sáu ca đồng thời xác định. Sáu ca giữ sự kiện chứa metadata tệp sau lần đọc quyền, áp dụng lock, revoke, reset, remove, leave hoặc remove/rejoin qua API, rồi xác nhận quyền tại lần phát cuối. Regression cũ bổ sung kiểm tra client đã mất quyền reconnect, không thấy lịch sử trước lần tham gia, không tải hay preview được tệp ngoài ACL.

Biên WebSocket của một worker đặt accept/phát sự kiện và commit thu hồi trong cùng hàng rào. Khi revision đổi, kết quả kiểm quyền đã đọc phải được lấy lại. Grant và revoke được tuần tự hóa ở biên commit/phát. Frame đã bàn giao cho transport vẫn có thể đang ở buffer. Download HTTP xét quyền ở đầu yêu cầu và một stream đã chấp thuận có thể hoàn tất. Day 8 chưa xác minh phối hợp giữa nhiều process. Giữ một worker như kiến trúc hiện tại.

## Mục giữ nguyên trạng thái

- **B01–B10 BLOCKED** đối với các phép tái hiện khai thác gốc. Có thêm bằng chứng phòng thủ về cookie cũ, role/ACL, Origin, dữ liệu hiển thị thành text, ảnh ngoài bị chặn và cạnh tranh trên biên commit WebSocket. Các kết quả này không chuyển ca tái hiện khai thác thành PASS.
- **N01–N03 NOT TESTED.** Chưa đo username timing chuyên biệt, tải tới điểm cạn công suất, hay mô phỏng process chết đúng cửa sổ ghi file.
- **N04–N08 NOT TESTED.** Quyền/volume trên VPS, TLS/WSS thật, thiết bị thật, antivirus và vận hành telemetry/backup trên đích chưa có môi trường nghiệm thu.
- **N09 NOT TESTED** đối với đo lưu lượng và ảnh hưởng ở host ngoài thật. Đã kiểm bằng ảnh loopback khác origin vô hại trong Chrome/Edge để xác nhận phòng thủ.
