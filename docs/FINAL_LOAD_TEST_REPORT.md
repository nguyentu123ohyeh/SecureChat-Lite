# Kiểm thử tải và độ ổn định cuối · Day 19

## Môi trường và phương pháp

Backend Day 18 `6936e6e`, Uvicorn một worker, SQLite và kho tệp riêng trên Windows loopback. 100 tài khoản tổng hợp, 20 nhóm, mỗi nhóm 5 thành viên, 1.200 tin lịch sử đã mã hóa. Phiên tổng hợp cấp bằng dịch vụ ứng dụng rồi xác minh identity qua API. Mọi tải đồng thời chạy cách ly. Quét ClamAV và TLS/NGINX được xác minh riêng trên staging. Các số dưới đây chỉ đo loopback.

Mỗi mức có ba lượt gửi đồng thời theo nhóm, xác minh ID retry, cùng một lượt lịch sử qua mọi người dùng, ba tệp đồng thời với kiểm SHA-256 và một đợt reconnect toàn bộ. MP4 là tệp tạo riêng bằng FFmpeg. Giá trị p50/p95/p99 dùng nearest rank. Với ba mẫu truyền tệp hoặc một mẫu reconnect tại từng tier, p95/p99 ở đó bằng mẫu cực đại và chỉ có giá trị smoke.

## Kết quả tải ngắn

| Số phiên | Gửi p50/p95/p99 | Nhận p50/p95/p99 | Lịch sử p50/p95/p99 | Upload/download p95 | Reconnect batch | Kết quả |
| --- | --- | --- | --- | --- | --- | --- |
| 10 | 60,09 / 125,12 / 125,12 ms | 122,55 / 192,14 / 193,20 ms | 188,23 / 223,75 / 223,75 ms | 237,35 / 141,33 ms | 39,58 ms | PASS chức năng |
| 25 | 172,40 / 512,68 / 512,68 ms | 201,62 / 543,35 / 552,06 ms | 389,73 / 508,74 / 516,62 ms | 201,75 / 75,01 ms | 82,69 ms | PASS chức năng |
| 50 | 384,65 / 1036,81 / 1140,34 ms | 429,17 / 1069,89 / 1173,87 ms | 633,74 / 936,69 / 982,58 ms | 188,37 / 133,20 ms | 171,20 ms | PASS chức năng |
| 100 | — | — | — | — | — | **FAIL**. SQLite khóa ghi và API gửi tin trả 500 dưới đợt đồng thời. |

Traceback mức 100 ghi `database is locked` khi xin khóa ghi SQLite qua `lock_account_writes`. Cơ chế đang tuần tự hóa thay đổi quyền và ghi chat. Không tắt kiểm tra quyền để tăng tải. 50 phiên là mức cao nhất hoàn thành kịch bản ngắn trên loopback, không phải công suất được công bố cho VPS. Số tải thật phù hợp phải được xác nhận trên Linux cách ly, cùng tài nguyên VPS và mục tiêu nhân sự đã duyệt.

## Soak 120 phút

Lượt chạy riêng dùng 50 người dùng, 10 nhóm, tiếp tục gửi/nhận, lịch sử, reconnect và kiểm SHA-256 tệp định kỳ. Lấy mẫu CPU, working set, dung lượng DB và kết nối TCP mỗi 30 giây. **Đang chạy, chưa nghiệm thu**. Bằng chứng `soak.log` và `soak-resources.jsonl`. Số kết nối TCP gồm cả HTTP đang mở. Luồng WebSocket được quan sát qua reconnect và dữ liệu đến từng phiên.

Chạy lại ở thư mục cách ly mới bằng `scripts/run_day19_load.py --seconds 0 --tiers 10 25 50 100 --output <thư-mục-mới> --video <tệp-MP4-tổng-hợp>`. Soak riêng dùng `--tiers --soak-users 50 --seconds 7200`.

## Đo mở chat qua HTTPS staging

Chrome Windows headless, viewport 390×844, cùng nhóm tổng hợp và phép đo theo frame như Day 18, 20 mẫu sau 3 lượt làm nóng. Chỉ một trình duyệt thử, không có stress staging.

| Lượt | Mở chat p50/p95/p99 | Lịch sử p50/p95/p99 | Từ lịch sử tới frame p50/p95/p99 |
| --- | --- | --- | --- |
| Day 18 tham chiếu | 130,4 / 157,9 / — ms | 110,5 / 138,2 / — ms | 6,1 / 7,7 / — ms |
| Day 19 lượt 1 | 165,0 / 306,8 / 368,5 ms | 123,8 / 276,5 / 346,9 ms | 9,2 / 20,9 / 140,9 ms |
| Day 19 lượt 2 | 135,2 / 193,7 / 319,6 ms | 112,9 / 163,0 / 300,6 ms | 7,6 / 18,2 / 18,6 ms |

**FAIL duy trì p95 dưới 179 ms trong cả hai lượt Day 19.** Request lịch sử chiếm phần lớn độ trễ ở p95. Kết quả gồm mạng, proxy và backend. Ở lượt 1, một mẫu có thêm độ trễ sau khi nhận lịch sử, thể hiện ở p99 140,9 ms. Chưa tách riêng nguyên nhân trên VPS. Với n=20, p99 dùng mẫu cực đại. Bằng chứng `.verification/day19/perf-p99.log`, `perf-p99-second.log` và `load-final.log`.
