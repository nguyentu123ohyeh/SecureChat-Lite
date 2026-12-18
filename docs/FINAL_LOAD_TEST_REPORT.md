# Kiểm thử tải và độ ổn định cuối · Day 19

## Môi trường và phương pháp

Backend Day 18 `6936e6e`, Uvicorn một worker, SQLite và kho tệp riêng trên Windows loopback. Máy thử dùng Intel i7-10700, 8 lõi và 16 luồng, khác VPS 4 vCPU. Bộ dữ liệu có 100 tài khoản tổng hợp, 20 nhóm, mỗi nhóm 5 thành viên, 1.200 tin lịch sử đã mã hóa. Phiên tổng hợp cấp bằng dịch vụ ứng dụng rồi xác minh identity qua API. Mọi tải đồng thời chạy cách ly. Quét ClamAV và TLS/NGINX được xác minh riêng trên staging.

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

Lượt chạy riêng dùng 50 người dùng, 10 nhóm, tiếp tục gửi/nhận, lịch sử, reconnect và kiểm SHA-256 tệp định kỳ. **INCOMPLETE**. Lượt chạy dừng theo yêu cầu lúc 17:43 (UTC+7). Mốc đã ghi cuối cùng là **42 phút 54 giây, 201 vòng**. Có 85 mẫu tài nguyên, working set 119,66–160,57 MiB và 52–77 kết nối TCP, gồm cả HTTP. Kiểm SQLite chỉ đọc sau dừng trả `integrity_check=ok`, 0 lỗi khóa ngoại, 3.280 tin tính cả dữ liệu seed. Runner ghi nhận Ctrl+C và log backend ghi bắt đầu tắt. Đã xác minh các tiến trình runner, backend và lấy mẫu đều thoát. Chưa có bản ghi hoàn tất của backend, phân vị hoặc kết quả toàn lượt. [Mốc và mẫu tài nguyên](evidence/day19/soak-partial.json).

### Chạy lại soak

Dùng thư mục mới và chạy đủ 7.200 giây liên tục. Nếu dùng máy Linux chạy liên tục, chọn máy tách khỏi staging. Cài phụ thuộc vào venv riêng, dùng service systemd dưới tài khoản thử nghiệm, đặt thư mục làm việc tại checkout và backend chỉ nghe loopback. Dùng `Restart=no` để một lượt gián đoạn được ghi nhận riêng. Giữ stdout, stderr, log backend và số liệu tài nguyên theo từng lượt. Trên Windows, dùng lệnh dưới đây khi có thể giữ máy chạy liên tục. Tên thư mục đầu ra phải chưa tồn tại.

```powershell
.\.venv\Scripts\python.exe -u scripts/run_day19_load.py --seconds 7200 --soak-users 50 --tiers --output .verification/day19/soak-50-next --video .verification/day19/load-fixture.mp4 > .verification/day19/soak-next.log 2> .verification/day19/soak-next-error.log
```

Trên Windows, chạy `.verification/day19/observe.ps1` với PID runner, thư mục mới và đường dẫn log tài nguyên riêng. Trên Linux, lấy mẫu CPU, RAM, kết nối, DB/WAL và dung lượng đĩa định kỳ. Chỉ ghi PASS khi runner thoát thành công, có `soak_complete` đủ ít nhất 7.200 giây, `database` PASS và kiểm tra được các xác nhận chức năng trong lượt. Các phép thử tải ngắn chỉ chạy lại khi có bản sửa hoặc cần đo trên máy tương đương VPS.

## Đo mở chat qua HTTPS staging

Chrome Windows headless, viewport 390×844, cùng nhóm tổng hợp và phép đo theo frame như Day 18, 20 mẫu sau 3 lượt làm nóng. Chỉ một trình duyệt thử, không có stress staging.

| Lượt | Mở chat p50/p95/p99 | Lịch sử p50/p95/p99 | Từ lịch sử tới frame p50/p95/p99 |
| --- | --- | --- | --- |
| Day 18 tham chiếu | 130,4 / 157,9 / — ms | 110,5 / 138,2 / — ms | 6,1 / 7,7 / — ms |
| Day 19 lượt 1 | 165,0 / 306,8 / 368,5 ms | 123,8 / 276,5 / 346,9 ms | 9,2 / 20,9 / 140,9 ms |
| Day 19 lượt 2 | 135,2 / 193,7 / 319,6 ms | 112,9 / 163,0 / 300,6 ms | 7,6 / 18,2 / 18,6 ms |

**FAIL duy trì p95 dưới 179 ms trong cả hai lượt Day 19.** Request lịch sử chiếm phần lớn độ trễ ở p95. Kết quả gồm mạng, proxy và backend. Ở lượt 1, một mẫu có thêm độ trễ sau khi nhận lịch sử, thể hiện ở p99 140,9 ms. Chưa tách riêng nguyên nhân trên VPS. Với n=20, p99 dùng mẫu cực đại. Bằng chứng `.verification/day19/perf-p99.log`, `perf-p99-second.log` và `load-final.log`.

Ngày 18/12 đã đo lại bản đối chứng, chạy các biến thể tối ưu với đủ 10/25/50/100 phiên và đo phân rã độ trễ staging. Xem [báo cáo SQLite và hiệu suất](DAY19_SQLITE_AND_PERFORMANCE.md).

## Kết quả soak mới ngày 18/12

**PASS tải và toàn vẹn dữ liệu. FAIL đóng runner sạch.** Đã chạy 7.200,001 giây liên tục, 554 vòng, 50 người dùng tổng hợp trong 10 nhóm trên Windows loopback. Lượt ngày 17/12 giữ trạng thái **INCOMPLETE** và có bằng chứng riêng. Không phát hiện mất tin, trùng tin, sai thứ tự hoặc lỗi HTTP trong các thao tác đã kiểm. Đã đối chiếu 6.821 hàng tin, gồm 1.200 tin seed, 5.540 tin gửi và 81 tin tệp. Kiểm SQLite integrity và khóa ngoại đạt.

Log stderr chứa 50 lần `ConnectionResetError: WinError 10054` trong callback `_ProactorBasePipeTransport._call_connection_lost` của Python 3.14.5 trên Windows. Stderr được ghi ở mốc kết thúc. Log backend không có lỗi ứng dụng hoặc khóa SQLite. Bản ghi runner tự báo PASS cho workload và cơ sở dữ liệu. Kiểm tra độc lập giữ FAIL toàn lượt theo tiêu chí log sạch. Nhánh chính CPython đã xử lý trường hợp socket bị reset ở callback tương ứng. [Mã nguồn CPython](https://github.com/python/cpython/blob/main/Lib/asyncio/proactor_events.py).

Hai lượt chẩn đoán 35 giây với cùng 50 người dùng, dùng Proactor mặc định và Selector ở client runner, đều đóng với stderr trống. Hai lượt ngắn chưa đi qua chu kỳ reconnect, nên chưa đủ để xác nhận cách khắc phục. Bằng chứng 120 phút, lỗi gốc và kết quả chẩn đoán được lưu riêng.

| Thao tác | Mẫu | p50 (ms) | p95 (ms) | p99 (ms) |
| --- | ---: | ---: | ---: | ---: |
| Gửi | 5.540 | 403,12 | 905,07 | 1.104,14 |
| Nhận realtime | 22.160 | 440,12 | 943,44 | 1.149,51 |
| Đọc lịch sử | 1.390 | 202,17 | 316,88 | 423,73 |
| Upload | 81 | 158,62 | 298,11 | 338,97 |
| Download | 81 | 133,16 | 252,99 | 337,05 |
| Reconnect cả 50 phiên | 27 | 183,3 | 249,4 | 269,57 |

Có 232 mẫu từ 2026-12-18T14:43:48.6854861+07:00 đến 2026-12-18T16:43:34.9613001+07:00. Khoảng hở mẫu lớn nhất 32,75 giây. Working set của tiến trình backend và tiến trình con 134,87–160,81 MiB, mẫu đầu/cuối 137,96/145,9 MiB. CPU tích lũy tăng 786,86 giây CPU. TCP established 52–65, gồm WebSocket và HTTP. Lấy mẫu ở backend và xác nhận reconnect thành công. Số liệu không xác lập năng lực VPS hay độ ổn định dài hơn tại 100 phiên.

[Bằng chứng soak 18/12](evidence/day19/soak-120m-20261218.json). Log gốc lưu cùng SHA-256 ở `.verification/day19/continuation-20261218-144314/`.
