# Đánh giá sẵn sàng production · SecureChat Lite

**NO-GO production theo [nghiệm thu Day 22](DAY22_REPORT.md).** Phạm vi là SQLite, 50 người dùng đồng thời. Biên bản Day 19 đến Day 21 là bằng chứng cho các bản đã kiểm.

## Phạm vi hiện hành Day 22

Đã kiểm ciphertext qua API SecureChat trong lab và đã xác minh restore mới trên VPS. Cổng E2EE còn mở cho luồng người dùng, lưu state MLS, tệp và kiểm thử thiết bị thật. p95 staging qua HTTP/2 đạt 2/5 lượt. Gói ứng dụng ổn định đã tách khỏi migration E2EE. Reboot vẫn chờ khung bảo trì được duyệt.

## Phạm vi hiện hành Day 21

Rust/MSVC và target Wasm đã hoạt động. Bản binding RC đạt kiểm thử trình duyệt trong lab. Cổng E2EE còn phụ thuộc vào tích hợp ứng dụng, đánh giá bảo mật trên candidate cuối và nghiệm thu thiết bị thật. Các hạng mục khác còn mở gồm p95 trên staging sau khi triển khai candidate đủ điều kiện, reboot có phê duyệt và xác minh phục hồi. Telegram Bot và xác nhận nhận tin đã được bỏ khỏi phạm vi nghiệm thu. Giám sát và log hệ thống hiện có tiếp tục áp dụng.

## Bằng chứng lịch sử Day 19

| Cổng nghiệm thu | Trạng thái | Điều kiện trước khi mở production |
| --- | --- | --- |
| Tính năng Day 18 | PASS theo miền đã kiểm | Backend 191/191. Người dùng xác nhận manual 23/23, gồm badge 18-16. |
| Bảo mật dữ liệu | FAIL theo yêu cầu E2EE | Backend có quyền giải mã. Chủ dữ liệu cần xác nhận chính sách E2EE bắt buộc hay mô hình mã hóa hiện tại phù hợp. Nếu E2EE bắt buộc, cần triển khai và audit giao thức trước dữ liệu thật. |
| Supply chain | PASS candidate. Bộ công cụ hiện hành còn lỗi | pip `25.1.1` có advisory công cụ. Candidate `26.3.1` cùng wheel lock đã qua cài offline có kiểm hash và `pip check` trong venv Linux cách ly. Cần duyệt dùng lock đó trong môi trường đích. |
| Tải và p95 | FAIL | 100 phiên có 500 do khóa ghi SQLite trong lab. 50 phiên hoàn thành tải ngắn. Hai lượt HTTPS staging p95 306,8 và 193,7 ms, cùng vượt 179 ms. Cần chốt tải nhân sự rồi chạy lại ở môi trường tương đương hạ tầng production. |
| Soak 120 phút | **PASS tải và DB trong lab. FAIL đóng runner sạch** | Lượt 18/12 đạt 7.200,001 giây liên tục, 554 vòng. Đếm tin và tệp khớp, SQLite toàn vẹn. Có 50 callback reset socket ở mốc kết thúc. Lượt 17/12 vẫn INCOMPLETE. [Bằng chứng soak 18/12](evidence/day19/soak-120m-20261218.json). |
| Hạ tầng | PASS từng hạng mục đã đo | HTTPS TLS 1.3, WSS, NGINX, UFW, ClamAV, startup policy, backup, SSL renewal, logrotate, dung lượng hoạt động. Backend nghe localhost. |
| Cảnh báo vận hành | BLOCKED | Có timer và log. Chưa hết vòng test từ sự cố tới nơi nhận cảnh báo có người trực xác nhận. |
| Backup/restore dữ liệu | PASS phạm vi ứng dụng | Fresh encrypted snapshot và restore cách ly toàn bộ 66 tệp. Restart, restore và rollback có read-back qua API trong lab. |
| Khôi phục VPS hoàn chỉnh | BLOCKED | Chờ khung bảo trì reboot được duyệt. Chưa xác minh escrow ngoài VPS, provider image, khôi phục trên máy thay thế và RPO/RTO đã cam kết. |
| Candidate production | PASS allowlist, chưa phát hành | 75 tệp ứng dụng từ artifact Day 18, đối chiếu SHA-256, gồm migration và frontend production. Thiết lập môi trường đích, khóa và tài khoản được provision riêng sau phê duyệt. |

VPS hiện có 4 vCPU, 3.909 MiB RAM và 42 GiB trống tại lượt đo. Một Uvicorn worker và SQLite là cấu hình đã xác minh. Kết quả tải Windows loopback không xác lập sức chứa của VPS hoặc SLA.

Ngày 18/12, candidate SQLite kết hợp đạt 100 phiên trong hai lượt ngắn ở lab, với độ trễ lịch sử p95 khoảng 1,45–1,88 giây. Staging chưa dùng candidate. Một lượt chẩn đoán staging p95 167,6 ms, hai lượt trước vẫn vượt ngưỡng. Chính sách E2EE, năng lực trên máy tương đương VPS, và nghiệm thu hạ tầng còn mở. [Kết quả phân tích và thử nghiệm](DAY19_SQLITE_AND_PERFORMANCE.md) · [Đề án E2EE](E2EE_ARCHITECTURE_REVIEW.md).

Gói candidate tại `.verification/day19/production/securechat-day19-candidate.zip`, SHA-256 `869e75cb758fd9d8b6c894209279eb60151793df9a438c2454fc1f50d5c6520a`. Tạo từ bộ ứng dụng bất biến bằng `scripts/package_day19_production.py`. Gói chỉ có mã ứng dụng, migration, phụ thuộc khai báo và frontend. Gói đã qua smoke local và Linux cách ly với cấu hình production, health đạt, API docs tắt và cơ sở dữ liệu trống. Bằng chứng `production-candidate-check.log` và `linux-toolchain.log`. Đây là artifact chuẩn bị cho review.

[Rà soát bảo mật](FINAL_SECURITY_AUDIT.md) · [Kiểm thử tải](FINAL_LOAD_TEST_REPORT.md) · [Hướng dẫn triển khai](PRODUCTION_DEPLOYMENT_GUIDE.md) · [Phục hồi](DISASTER_RECOVERY_GUIDE.md).

## Day 20 · Phạm vi và quyết định tại thời điểm nghiệm thu

**NO-GO production.** Phạm vi hiện hành là 50 người dùng đồng thời trên SQLite. Các số liệu 100 của Day 19 giữ làm bằng chứng lịch sử. Day 20 yêu cầu E2EE thực sự. Backend hiện hành giải mã được dữ liệu, còn ứng viên E2EE chưa build hoặc tích hợp. Candidate SQLite và tối ưu reply chỉ được nhận sau khi đạt kiểm thử tương ứng. Các cổng còn lại gồm p95 ổn định qua 5 lượt, soak và shutdown, cảnh báo đã giao, restore trên máy thay thế, xác minh reboot khi có duyệt và các ca thiết bị thật liên quan.

[Báo cáo Day 20](DAY20_REPORT.md) · [Checklist thiết bị và vận hành](DAY20_CHECKLIST.docx)

Lượt soak candidate Windows Day 20 đạt 7.200,194 giây ở 50 người dùng, SQLite toàn vẹn và runner đóng sạch. Cổng E2EE, p95 staging, nghiệm thu Telegram, reboot, máy thay thế và thiết bị thật chưa hoàn tất. [Bằng chứng 120 phút](evidence/day20/soak-120m-20261219.json).
