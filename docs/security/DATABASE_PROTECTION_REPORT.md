# Phase 5 — Bảo vệ database và các bản sao

| Vị trí | Trạng thái | Phạm vi dữ liệu và kiểm chứng |
| --- | --- | --- |
| SQLite, WAL, SHM, journal | **PARTIAL** | Mã hóa AEAD từng bản ghi nội dung. Tên tài khoản, tên nhóm, quan hệ thành viên, tên tệp, MIME, kích thước, hash và dấu thời gian vẫn là metadata DB. Dữ liệu đã xóa có thể còn ở trang trống/file phụ tùy lifecycle. |
| Upload, ảnh đại diện | **ALREADY IMPLEMENTED** | Bản lưu nội bộ chứa blob mã hóa. Backend xác minh quyền trước khi đọc. Có bản thường tạm thời để kiểm định dạng và ClamAV trong legacy. |
| Preview, thumbnail và tệp tạm | **PARTIAL** | Ứng dụng giải mã ở đường xử lý hợp lệ. Cần kiểm thêm nơi lưu tạm khi worker bị kill và các loại ảnh/tài liệu. `PrivateTmp` và `UMask=0077` có hiệu lực ở VPS. |
| Backup | **PASS** trong lab | Archive có khóa độc lập. Restore đúng khóa giữ lịch sử, quyền và nội dung tệp. Restore sai khóa hoặc blob hỏng thất bại. Kết quả lần chạy job staging thành công chưa chứng minh mọi snapshot hiện giữ đều phục hồi được. |
| Browser cache, service worker, IndexedDB | **PARTIAL** | Hồi quy kiểm cache offline là shell và tài nguyên tĩnh. Bản nháp dùng ciphertext trong localStorage và khóa trình duyệt trong IndexedDB. Nội dung đang hiển thị có mặt trong bộ nhớ trình duyệt. Thiết bị tải tệp sở hữu một bản rõ ngoài quyền kiểm soát ứng dụng. |
| Tìm kiếm | **ALREADY IMPLEMENTED** legacy | Tìm trong phạm vi membership ở backend. Chưa triển khai chỉ mục tìm kiếm phía client cho E2EE. |
| Application/NGINX log | **PARTIAL** | Marker tổng hợp vắng mặt trong log fixture relay, `uvicorn` tắt access log. Chưa xác minh toàn bộ log rotation, tệp cũ và tiến trình lỗi trên VPS. |
| Crash dump, swap | **FAIL** giới hạn service hiện tại | `LimitCORE=infinity` ở unit đang chạy. Template đã đặt 0. Host có swap file 2 GiB, chưa xác minh bản chất bảo vệ dữ liệu bên dưới. |
| Git, artifact và archive triển khai | **PARTIAL** | Ứng viên review diff và chỉ chia sẻ mã, tài liệu. Toàn lịch sử Git, artifact/snapshot cũ và thiết bị tester chưa được kiểm kê toàn bộ trong Phase 5. |
| NGINX và cổng dữ liệu | **PASS** kiểm cấu hình | Webroot chỉ vào frontend và ACME. SQLite và thư mục cấu hình ở ngoài hai root này. UFW mở 22, 80, 443. Backend bind loopback. Hai bản DB trong vùng dữ liệu đều có mode 0600 tại thời điểm kiểm. Cần phân loại bản restore diễn tập còn lưu theo chính sách giữ dữ liệu. |

## Thử nghiệm SQLCipher

`scripts/verify_phase5_sqlcipher.py` sinh schema Alembic hiện hành và tài khoản tổng hợp trong thư mục tạm, dùng khóa sinh trong bộ nhớ và xuất sang file thứ hai. SQLCipher 4.22.0 Community đã đối chiếu schema, từng bảng, tính toàn vẹn và khóa ngoại, kiểm dấu hiệu tổng hợp trong DB/WAL/SHM, từ chối đọc schema khi thiếu hoặc sai khóa, và xác minh bản nguồn có thể dùng để quay lại trong lab. Dấu hiệu metadata có mặt trong SQLite thường trước khi chuyển. Adapter SQLAlchemy giới hạn trong probe cũng chạy thành công đăng nhập, đọc phiên, đăng xuất và từ chối phiên đã thu hồi bằng API thực. Driver `sqlcipher3==0.7.0` chỉ được cài trong đường dẫn riêng của lab Windows. [Hướng dẫn chuyển database của Zetetic](https://www.zetetic.net/sqlcipher/encrypting-plaintext-databases/) · [SQLCipher API](https://www.zetetic.net/sqlcipher/sqlcipher-api/index.html)

## Cổng triển khai chưa đạt

1. Chốt binary/driver Linux theo nguồn đã thẩm định. Cấp khóa DB độc lập, đưa vào tiến trình bằng credential ngoài Git. Áp khóa trước truy cập schema cho mọi connection.
2. Nâng cấp đồng bộ engine, Alembic, backup/restore, integrity và công cụ vận hành đang dùng `sqlite3.connect`. Giữ SQLite, khóa ngoại và kiểm tải 50 người dùng trên bản sao.
3. Diễn tập không ghi lên staging. Với DB và dữ liệu tệp tổng hợp có cấu trúc tương đương, kiểm restore/backup, integrity, quyền, ảnh/video/tài liệu, session và phiên bản. Đo downtime để chọn cửa sổ cutover.
4. Chốt backup đang chạy và đóng ghi. Xuất bản mã sang file mới, đối chiếu và đổi cấu hình đồng bộ. Cửa rollback trước mở ghi dùng bản gốc có quyền hạn chế. Sau khi mở ghi, phải giữ các ghi mới và diễn tập quay lại từ bản trạng thái mới nhất trước khi cho lưu lượng.
5. Giữ khóa DB, khóa bản ghi và khóa backup độc lập. Theo dõi cả bản nguồn, WAL/journal, snapshot và swap trong chính sách retention. Mã hóa volume cần bằng chứng từ nhà cung cấp và diễn tập trên máy/volume riêng trước khi chạm phân vùng.
