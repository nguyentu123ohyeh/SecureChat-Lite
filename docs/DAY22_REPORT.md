# Day 22 · Tích hợp E2EE và ổn định staging

Ngày 21/12/2026 (UTC+7). Baseline Git `c55afde86c0768dd0f0c77a71fdb93bd3078baaa`. Phạm vi giữ SQLite và 50 người dùng đồng thời. Telegram nằm ngoài nghiệm thu. Staging vẫn chạy ứng dụng `6936e6e502be504868878d41ff76d2ba9721d466` và schema `0011_notification_controls`.

**NO-GO phát hành E2EE, NO-GO cutover ứng dụng staging và NO-GO production.** Phần triển khai E2EE đã dùng API và dữ liệu thật của ứng dụng trong fixture tổng hợp cách ly. Cổng phát hành còn thiếu tích hợp timeline/composer, tiến trình xác minh và đồng bộ thiết bị, state MLS qua reload, trao đổi commit/Welcome qua dịch vụ và luồng tệp. Mục tiêu p95 staging vẫn FAIL.

## Thay đổi và kết quả

| Hạng mục | Trạng thái | Bằng chứng |
| --- | --- | --- |
| Đăng ký thiết bị | **PASS** Chrome và Edge trong lab. **FAIL** runner ca mới trên WebKit | Khóa Ed25519 riêng không xuất được nằm trong IndexedDB. API kiểm chứng sở hữu bằng chữ ký ràng buộc vào tài khoản và phiên, trả dữ liệu công khai, giữ đăng ký bị thu hồi và chặn tài khoản khác. Khóa đăng ký tách khỏi khóa ký MLS. Các lượt WebKit dừng ở thao tác mở cài đặt hoặc hết timeout 180 giây. Chưa xác minh nguyên nhân cuối cùng. |
| Relay MLS | **PASS** Chrome và Edge trong lab | Hai người gửi nhận tin qua API SecureChat bằng OpenMLS Worker. Nhóm ba người gửi qua cùng relay, rồi máy chủ từ chối thiết bị của thành viên bị loại. MLS cũng từ chối giải mã tin epoch mới trên thiết bị đó. Retry cùng ID trả đúng dòng cũ. Relay từ chối replay cùng ciphertext với ID mới. Worker từ chối khóa công khai không khớp và bản mã sai thẻ xác thực. |
| Luồng E2EE trong giao diện | **NOT TESTED** | Fixture tạo và trao đổi tín hiệu điều khiển MLS giữa các Worker qua kênh test có các khóa công khai được xác minh trước. Giao diện đã có đăng ký/thu hồi khóa thiết bị thử nghiệm. Composer, history, reply, forward, edit, recall, mention, ghim, tìm kiếm, Saved Messages, badge và Push chưa được chuyển sang E2EE. |
| Tệp E2EE và thiết bị thật | **NOT TESTED** | Chưa có envelope tệp và quy trình quét thiết bị trong luồng ứng dụng. Giữ ClamAV legacy. Kiểm định dạng khác với quét mã độc. |
| Frontend hồi quy legacy | **PASS** Chrome, Edge, WebKit | Đã chạy lại bộ Day 18. WebKit đi qua clipboard bằng thao tác sao chép thật và xác nhận kết quả ghi. Sửa fixture mất phản hồi để thực hiện POST thật rồi mô phỏng client mất phản hồi. Đã sửa thiếu tham số ngữ cảnh mobile trong runner. |
| Bản mã sau restore | **PASS** cho fixture relay Chrome và Edge | Bốn ciphertext khớp từng byte trước và sau restore. SQLite và khóa ngoại đạt. Dấu hiệu plaintext tổng hợp vắng mặt trong DB, WAL/SHM nếu có, archive và log của fixture. Trình duyệt gửi ciphertext trong request relay. State MLS sau đóng ứng dụng, quét log/traffic đầy đủ và phục hồi khóa vẫn còn mở. |
| Backend, migration & tải | **PASS** phạm vi đã chạy | 197/197 backend trong lần chạy toàn bộ. Sau khi thêm cổng cấu hình, 17/17 ca mục tiêu về migration, thiết bị và readiness đạt. Fixture 0011 → 0012 và downgrade giữ nguyên tài khoản, hội thoại, tin và bytes tệp. Tải ngắn 50 người dùng, 10 phòng, 30 lượt gửi, 120 nhận, 3 tệp, reconnect và SQLite toàn vẹn. Runner và backend đóng sạch. Ca tải dùng đường legacy. |
| Soak 120 phút | **NOT TESTED** trên candidate cuối Day 22 | Bằng chứng Day 20 vẫn là kết quả cho bản đã soak. Chưa có candidate E2EE tích hợp đủ để chạy soak nghiệm thu. |
| Vận hành | **PASS** HTTPS/WSS và restore trước reboot | SSH xác thực root với host key đã ghim. Snapshot `snapshot-20261221T083916Z` tạo trong 1.729 ms, restore cách ly 1.161 ms. SQLite và khóa ngoại đạt, 29 tài khoản, 498 tin và 66 tệp có SHA-256 đúng. Đã dọn bản sao restore. Sau thử HTTP/2, HTTPS frontend và backend đều trả release `6936e6e`, WSS xác thực nhận pong. |
| Reboot và kiểm thiết bị thật | **BLOCKED** | Reboot chờ khung bảo trì. iPhone và Android thực cần ca E2EE hoàn chỉnh để nghiệm thu. |

## Hiệu suất staging

Các lượt dưới dùng Chrome, viewport 390 × 844, cùng nhóm tổng hợp, ba lượt làm nóng và 20 mẫu mỗi lượt. Không loại mẫu chậm.

| Lượt | p95 mở nhóm HTTP/1.1 | p95 mở nhóm HTTP/2 | p95 trước request HTTP/1.1 | p95 trước request HTTP/2 |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 230,9 | 360,8 | 67,6 | 9,1 |
| 2 | 240,3 | 215,8 | 82,5 | 7,9 |
| 3 | 374,9 | 175,1 | 101,9 | 9,2 |
| 4 | 213,9 | 207,4 | 63,2 | 4,3 |
| 5 | 290,5 | 166,7 | 94,9 | 16,8 |

Đơn vị ms. Kết quả đạt ngưỡng dưới 179 ms chuyển từ 0/5 lên 2/5, vẫn **FAIL**. Lượt chẩn đoán riêng qua h2 đạt p95 155,7 ms và p95 TCP+TLS bằng 0 khi request tái sử dụng kết nối. Lượt này giữ riêng khỏi năm lượt nghiệm thu. Render sau response có p95 16,9 ms trong lượt chẩn đoán. Trên VPS, cùng đường dẫn lịch sử với tài khoản tổng hợp cho p95 14,02 ms khi gọi backend loopback và 14,29 ms qua HTTPS NGINX từ VPS, 20 mẫu mỗi đường. Phép đo loopback và phép đo browser WAN có điều kiện khác nhau. Phần đuôi còn lại nằm chủ yếu ở thời gian đợi trước byte đầu nhìn từ client. Chưa tách được hoàn toàn ảnh hưởng đường mạng, lịch lập lịch HTTP/2 và tải xen kẽ. Chưa có số đo giải mã trong timeline E2EE.

[Số liệu từng lượt và từng pha](evidence/day22/performance.json)

Đã giữ `http2 on` riêng trên vhost SecureChat vì giảm phần xếp hàng và kiểm TLS/WSS đạt. Vhost ứng dụng khác và cấu hình backend được giữ nguyên. Reload NGINX có lần probe đầu còn HTTP/1.1 trước khi worker mới sẵn sàng, lần sau đã xác nhận h2 và đúng release. Bản rollback ở `/var/lib/securechat-lite/day22-nginx.6iTmuuDt/original.conf`. Khôi phục cấu hình vhost từ bản đó, kiểm `nginx -t`, reload và kiểm HTTPS/WSS nếu cần rollback. [Cấu hình HTTP/2 của NGINX](https://nginx.org/en/docs/http/ngx_http_v2_module.html)

## Candidate và các bước nghiệm thu

- Đã tách gói ổn định `stable-c55afde.zip` từ worktree baseline độc lập, schema `0011_notification_controls`, giữ ở thư mục kiểm chứng cục bộ. SHA-256 `80421c3674826059299fa07071cf4800ded07982bb696fdf7ed8bbc94f3fda09`. Manifest kiểm checksum và frontend/backend cùng revision. Ứng viên E2EE dùng migration riêng `0012_encryption_devices` và hai cờ tắt mặc định, giới hạn trong cấu hình lab. Staging chưa chạy migration này.
- Gói ứng dụng ổn định chưa cutover trong lượt này. Cổng hiệu suất vẫn FAIL và ứng viên chưa có năm lượt dưới ngưỡng. Snapshot và đường quay lại đã được xác minh trước bước triển khai.
- Binding OpenMLS 0.10.0-rc.3 dùng artifact đã được xác minh ở Day 21 và kiểm thử thực tế bằng Worker cùng origin. Bản build trực tiếp và script Day 21 cho cùng SHA-256 artifact trình duyệt `2B134AB524F43DBB56F279EF6798DBD12A6A267CAB35F32A826EA3C18C51950B`. CSP của trang vẫn giữ `script-src 'self'`. Chỉ response của Worker trong fixture có `wasm-unsafe-eval`. Cần chốt CSP cho Worker sản xuất và rà dependency/build trên ứng viên phát hành.
- Máy chủ vẫn có thể thay đổi JavaScript phân phối cho PWA. Worker giúp cô lập code và chính sách CSP, còn ứng dụng phải chốt cách phân phối mã đã xác minh và ranh giới tin cậy trước khi công bố bảo vệ trước máy chủ bị chiếm quyền. [Kiến trúc MLS](https://www.rfc-editor.org/rfc/rfc9750)

[Checklist Day 22](DAY22_CHECKLIST.docx) · [Tài liệu E2EE và migration Day 22](DAY22_E2EE_MIGRATION.md)
