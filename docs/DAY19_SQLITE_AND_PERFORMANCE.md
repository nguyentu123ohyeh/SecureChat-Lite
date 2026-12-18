# SQLite và hiệu suất · Day 19

Ngày 18/12/2026 (UTC+7). Thử nghiệm trên Windows loopback với backend từ checkpoint `617dab3`, 100 tài khoản và 20 nhóm tổng hợp. Các biến thể ở checkout riêng, dùng cơ sở dữ liệu và khóa thử riêng. Staging vẫn chạy `6936e6e`.

## Khóa ghi SQLite

`require_chat_writer()` xác thực, kết thúc phần đọc bằng rollback, lấy khóa ghi từ `lock_account_writes()` rồi xác thực lại trước khi ghi. Tầng DB dùng `UPDATE` lên một dòng `AdminBootstrapLock` để tuần tự hóa với cấp/thu hồi phiên và thay đổi tài khoản. Khóa giữ đến commit hoặc rollback, qua kiểm quyền và ghi nội dung. Lượt đối chứng ghi lỗi `database is locked` tại điểm lấy khóa và trả HTTP 500. Đây là khóa ghi tranh chấp giữa các request, khác với giới hạn gửi tin theo tài khoản. Giữ nguyên việc xác thực lại dưới khóa trong mọi phương án.

Cấu hình gốc để SQLite dùng rollback journal `delete`, ngưỡng chờ mặc định của kết nối Python là 5 giây. WAL cho luồng đọc và ghi ít cản nhau hơn nhưng vẫn chỉ có một writer. Candidate bật WAL tại kết nối đầu tiên và chờ tối đa 15 giây. Không giảm độ bền ghi. So sánh chính dùng cùng `--timeout-keep-alive 30` ở Uvicorn trong lab. Lượt WAL đầu dùng keep-alive mặc định đã gặp `httpx.ReadError` ở đợt lịch sử mức 100, nên các lượt tiếp theo giữ cùng thông số HTTP cho đối chứng và thử nghiệm. [SQLite WAL](https://www.sqlite.org/wal.html) · [SQLite PRAGMA](https://www.sqlite.org/pragma.html#pragma_busy_timeout)

| Phiên | Đối chứng `delete/5 s` | Candidate `wal/15 s` có đo chẩn đoán |
| --- | --- | --- |
| 10 | PASS chức năng | PASS chức năng |
| 25 | PASS chức năng | PASS chức năng |
| 50 | PASS chức năng, gửi p95 761,97 ms, lịch sử p95 707,99 ms | PASS chức năng, gửi p95 679,77 ms, lịch sử p95 651,29 ms |
| 100 | **FAIL**, `SQLITE_BUSY` trong khóa ghi và HTTP 500 | **FAIL**. Hai lượt chạy đủ các mức không thấy lỗi khóa ở log backend tại mức 100 nhưng ca giao nhận realtime vượt 15 giây. Lượt có đo chẩn đoán bắt gặp hai thiết bị thiếu sự kiện trong phòng bị ảnh hưởng khi socket vẫn `OPEN` và tác vụ đọc vẫn chạy. |

Đây là tải ngắn, các lượt chạy trên cùng máy với lượt soak riêng. Chênh lệch độ trễ giữa các lần chạy chịu ảnh hưởng tranh chấp tài nguyên. Kiểm `integrity_check` đạt ở DB đối chứng và candidate. `EXPLAIN QUERY PLAN` mẫu dùng `ix_messages_history`, chỉ mục khóa chính của hidden/activity, và `ix_conversation_members_visibility`; plan giữ nguyên giữa hai chế độ. Chưa có bằng chứng cần thêm chỉ mục cho truy vấn trang hiện tại.

Ở lượt WAL chẩn đoán 100 riêng, bốn tin vượt thời hạn nhận đã được commit. Mỗi tin có danh sách năm socket ở server. Trace ghi ba lần gửi ra socket cho một tin, ba tin còn lại chưa ghi lần gửi nào trước lúc dừng. Phạm vi còn lại nằm ở cấp quyền, chờ tài nguyên hoặc xếp hàng fan-out sau commit. Bằng chứng này không chứng minh mất hàng trong DB hay lỗi ở đường truyền.

Thử thêm hàng đợi bất đồng bộ trước thao tác gửi tin, giữ nguyên khóa SQL và xác thực lại. Mức 100 qua các đợt gửi, retry và nhận, rồi timeout đọc lịch sử ở đợt 100 HTTP đồng thời. Khi dùng `NullPool` cùng WAL và hàng đợi này, một lượt ngắn đã PASS cả 10/25/50/100. Ở mức 100, gửi p95 **884,66 ms**, nhận **925,57 ms**, lịch sử **1.453,94 ms**, reconnect toàn mức **243,35 ms** và kiểm toàn vẹn đạt. Sự khác biệt phù hợp với việc worker đồng bộ chờ kết nối DB trong lúc request khác giữ kết nối qua nhiều bước. Cần đối chứng lặp và đo thời gian checkout trước khi xác nhận nguyên nhân đầy đủ. `NullPool` có chi phí mở kết nối và không phải cấu hình mặc định mới.

Biến thể giữ pool và gộp xác thực/lịch sử vào một hàm sync vẫn timeout lịch sử ở mức 50 trong lượt thử, nên không chọn. Lượt thứ hai thêm tối ưu reply vào candidate `NullPool`, giữ nguyên khóa và kiểm quyền, cũng PASS 10/25/50/100 và toàn vẹn DB. Mức 100 có p95 gửi **1.232,24 ms**, nhận **1.300,02 ms**, lịch sử **1.876,94 ms**. Lượt này cùng máy với regression suite, nên không dùng chênh lệch để ước tính hiệu quả riêng của batch reply. Candidate kết hợp đạt **193/193** ca backend, gồm xác thực, phân quyền lịch sử, tệp và backup. Diễn tập riêng đọc lại tin và SHA-256 tệp sau restart, backup/restore, và rollback DB tổng hợp sang Day 17. [Số liệu các lượt](evidence/day19/continuation-lab.json).

Lượt kéo dài 5 phút, 100 người dùng trên candidate kết hợp đạt **300,001 giây**, 22 vòng, 440 tin gửi và 1.760 mẫu nhận, 120 lượt lịch sử, ba tệp đối chiếu hash và một lần reconnect 100 phiên. p95 gửi **1.688,79 ms**, nhận **1.760,41 ms**, lịch sử **755,78 ms**. Đếm DB khớp 1.200 tin seed, 440 tin gửi và 3 tin tệp, kiểm toàn vẹn đạt. Đây là phép đo candidate riêng, không cộng vào soak 120 phút của bản đối chứng. [Bằng chứng theo dõi bổ sung](evidence/day19/continuation-followup.json).

Giữ chờ khóa có giới hạn. Nếu thiết kế xử lý `SQLITE_BUSY` bằng retry, phân loại đúng mã lỗi và kết thúc transaction lỗi. Chỉ thử lại thao tác với toàn bộ xác thực và kiểm quyền mới, khóa idempotent khi cần, giới hạn thời gian và số lần. Không replay upload hay commit đã có thể thành công. Đo riêng thời gian vào khóa, thời gian giữ khóa, tỷ lệ HTTP 503 có `Retry-After`, đuôi độ trễ, hàng đợi checkpoint WAL và độ trễ fan-out. Chưa có bằng chứng đủ để áp candidate WAL cho staging.

### So sánh PostgreSQL

PostgreSQL có khóa theo dòng và khả năng phục vụ writer trên các dòng độc lập. Nếu giữ `AdminBootstrapLock` toàn cục thì các ghi dựa trên khóa này vẫn tuần tự. Phương án dùng PostgreSQL cần thiết kế thứ tự khóa tài khoản/hội thoại rõ ràng, kiểm tra deadlock, giữ nhất quán khi thu hồi phiên/quyền, và xem lại các thao tác liên quan nhiều người dùng. Cần kiểm tính tương đương search/collation, Alembic, dữ liệu thời gian, backup/restore, rollback và cơ chế fan-out khi chạy nhiều worker. Backup, audit storage và các bộ cài hiện có phụ thuộc SQLite. Chưa thử PostgreSQL, giữ trạng thái **NOT TESTED**. [PostgreSQL explicit locking](https://www.postgresql.org/docs/current/explicit-locking.html)

## Độ trễ staging

| Lượt | UI p50 / p95 / p99 (ms) | Lịch sử p95 (ms) |
| --- | --- | --- |
| Day 18 | 130,4 / 157,9 / chưa có | 138,2 |
| Day 19 lần 1 | 165,0 / 306,8 / 368,5 | 276,5 |
| Day 19 lần 2 | 135,2 / 193,7 / 319,6 | 163,0 |
| 18/12 chẩn đoán | 144,2 / 167,6 / 238,8 | 154,4 |

Lượt chẩn đoán dùng 20 mẫu sau làm nóng và cùng phương pháp trình duyệt Day 18. Lịch sử có p95 chờ byte đầu sau `requestStart` 109,2 ms, p95 từ bắt đầu resource đến `requestStart` 93,6 ms, p95 tải body 0,7 ms, p95 từ hết response đến frame 16,1 ms. Các phân vị riêng không đại diện cùng request. Thời gian chờ bao gồm mạng, proxy và xử lý server. Một lượt dưới 179 ms trong khi hai lượt trước vượt ngưỡng chưa xác nhận mục tiêu **duy trì p95**, vẫn **FAIL**. Chưa xác định nguyên nhân gốc cho từng mẫu staging chậm. Bước tiếp theo là thu thời điểm NGINX upstream và thời gian DB/backend theo request trong môi trường được duyệt, không ghi dữ liệu hội thoại.

Đo tách đường đi trên cùng hội thoại tổng hợp, với cùng tham số lịch sử và kết nối giữ mở, lấy 12 mẫu mỗi đường sau 3 mẫu làm nóng. Thời gian toàn request p50/p95/p99 lần lượt là **6,74/7,88/7,88 ms** khi gọi backend VPS qua loopback, **8,01/10,30/10,30 ms** qua NGINX HTTPS trên VPS, và **60,61/64,08/64,08 ms** qua HTTPS từ Windows. Mẫu cho thấy chênh lệch mạng bên ngoài VPS và thời gian xếp hàng trình duyệt đáng kể so với backend ở lượt này. Đây là các lượt đo khác thời điểm, nên chưa quy được hai đợt chậm trước cho một thành phần cụ thể. Với 12 mẫu, p95 và p99 đều dùng mẫu lớn nhất.

## Lịch sử nhiều trích dẫn trong lab

Truy vết SQL tìm thấy một vòng lặp mở từng tin gốc khi dựng lịch sử có reply, mỗi tin có thể sinh thêm đọc quan hệ ORM. Candidate gom các tin gốc hợp lệ vào một truy vấn giữ điều kiện hội thoại, tin bị thu hồi hoặc ẩn, thời gian thành viên và cùng kiểm quyền như đường đọc một tin. Đo mỗi biến thể 60 request nối tiếp sau 5 request làm nóng bằng FastAPI TestClient. Đây là số đo backend cách ly, không bao gồm trình duyệt, TLS hoặc NGINX.

| Kịch bản | SQL/request gốc → candidate | Gốc p50/p95/p99 (ms) | Candidate p50/p95/p99 (ms) |
| --- | ---: | --- | --- |
| 40 tin thường | 7 → 7 | 9,74 / 12,59 / 14,07 | 9,96 / 14,52 / 16,97 |
| 40 reply khác tin gốc | 87 → 8 | 100,79 / 168,52 / 195,88 | 15,73 / 23,42 / 81,80 |

Candidate giữ nội dung, thứ tự và preview trong fixture. Ca quyền bổ sung xác minh người vào nhóm sau tin gốc và người đã tự ẩn tin gốc đều không đọc được trích dẫn. Kết quả trong lab chứng minh hiệu quả với trang chứa nhiều reply. Chưa có bằng chứng tỷ lệ reply là nguyên nhân chính của hai lượt chậm trên staging.

## Tái lập thí nghiệm

Tạo checkout riêng từ `617dab3` và dùng cơ sở dữ liệu mới cho từng lượt. Các file `.patch` trong [`docs/evidence/day19`](evidence/day19/) áp dụng riêng theo biến thể bằng `git apply --unidiff-zero <patch>`. Candidate kết hợp dùng `lab-sqlite-nullpool-admission.patch` và `lab-history-replies.patch`. Bản đối chứng và các biến thể tải dùng cùng `--timeout-keep-alive 30` trong lệnh Uvicorn của runner lab. Chạy `scripts/run_day19_load.py --seconds 0 --tiers 10 25 50 100 --output <thư-mục-mới> --video <MP4-tổng-hợp>`. Với patch lịch sử, chép `test_history_lab.py` vào `apps/api/tests/` trong checkout cách ly rồi chạy `python -m pytest -q -s tests/test_history_lab.py` từ `apps/api`. Bộ backend có thêm hai ca này đạt **193/193**.
