# Cẩm nang phục hồi sự cố · SecureChat Lite

## Phạm vi và số đo Day 19

- Snapshot dữ liệu mã hóa `snapshot-20261217T100049Z`, VPS staging, tạo trong **911 ms**. Restore cách ly trong **796 ms**, với 29 tài khoản, 496 tin và toàn bộ 66 tệp được xác thực bản mã và SHA-256. SQLite integrity và foreign keys đạt. Đây là thời gian tạo/đọc snapshot tại máy chủ, chưa gồm chuyển dữ liệu, provisioning máy thay thế hoặc mở lại traffic.
- Trên loopback với dữ liệu tổng hợp, khởi động lại backend và đọc lại tin/tệp mất **2.031,73 ms**. Backup **799,19 ms**, restore và xác minh qua API **2.964,82 ms**, rollback Day 17 trên bản sao DB và đọc lại **4.279,74 ms**. Mật khẩu fixture tiếp tục dùng được, cookie trước restore bị thu hồi theo thiết kế.
- Bản mã vận hành `operations.scbackup` có 94 mục. Đã mở bằng khóa backup qua luồng xác thực để đối chiếu danh mục. Gồm cấu hình ứng dụng, NGINX, UFW, TLS/ACME, unit và manifest release. Khóa dùng để giải mã archive cần escrow riêng, nằm ngoài archive. Chưa diễn tập khôi phục toàn bộ hạ tầng ở máy thay thế hoặc image do nhà cung cấp tạo.
- Ngày 18/12, snapshot tự động `snapshot-20261218T020000Z` đã restore vào thư mục cách ly trong **814 ms**. Có 29 tài khoản, 497 tin, 66 tệp được xác thực, 82.184.556 byte, SQLite integrity và khóa ngoại đạt. Health và symlink staging giữ nguyên sau phép thử.

## Phản ứng khi sự cố

1. Ghi UTC và giờ địa phương, release, triệu chứng, lần cuối khỏe và người điều phối. Kiểm tra HTTPS, `/api/health`, WSS, `systemctl status` và timer ngay trên môi trường đã được duyệt.
2. Giới hạn quyền truy cập máy sự cố và bảo toàn DB, uploads, release, log và bản sao khóa theo vai trò. Nếu nghi ngờ lộ khóa, chuyển cho chủ dữ liệu và người quản lý khóa, thu hồi phiên bị ảnh hưởng theo quy trình. Giữ vật chứng mã hóa.
3. Nếu chỉ backend dừng, kiểm tra health trong khoảng tự phục hồi của systemd và đếm số lần restart. Khi khởi động lại thất bại, xác minh schema, ổ đĩa và quyền khóa trước các thao tác ghi.

## Backup, restore và cutover

1. Chọn snapshot có SHA-256 và thời điểm xác định, xác nhận các khóa lịch sử còn truy cập được qua escrow riêng. Thực hiện ở đường dẫn và tài khoản dịch vụ cách ly. Ghi số liệu trước khi khôi phục.
2. Dùng `app.backup restore <snapshot> <thư-mục-mới>` với đúng cấu hình khóa. Khóa dữ liệu và khóa backup phải khác nhau. Kiểm chứng `PRAGMA integrity_check`, `PRAGMA foreign_key_check`, số hàng và SHA-256 tệp. Công cụ restore giải mã để kiểm tính toàn vẹn rồi lưu lại đối tượng mã hóa.
3. Khởi động backend cách ly trên loopback trỏ sang DB và kho tệp restore, giữ HTTP công khai ở release đang chạy. Đăng nhập lại bằng tài khoản được phép, đọc tin, tải tệp và so SHA-256. Phiên cũ bị thu hồi theo chính sách restore.
4. Đo thời gian từ sự cố đến khi luồng đọc/ghi được xác nhận. Đo RPO bằng mốc giao dịch mới nhất khôi phục được và kiểm kê những lượt ghi sau snapshot. Báo chủ dữ liệu trước mọi thao tác có khả năng bỏ giao dịch.
5. Cutover cần khung bảo trì đã duyệt. Tạm khóa ghi, tạo backup cuối, kiểm tra lại manifest rồi chuyển config/symlink release nguyên tử. Xác nhận health, phiên bản, phân quyền và WSS. Giữ đường rollback cùng DB nguồn.

## Rollback

- Trước khi nhận ghi mới, nếu cutover thất bại ở health, schema hoặc ACL, khôi phục symlink, cấu hình và DB nguồn đã lưu, rồi kiểm tra lại health và WSS.
- Sau ghi mới, bảo toàn cả hai nhánh. Dùng bản sao hiện tại để kiểm tra tương thích hoặc migration ngược. Lượt diễn tập Day 19 hạ schema trên bản sao tổng hợp từ Day 18 về Day 17 và đọc lại đúng tệp. Các tùy chọn Day 18 thêm vào schema cần được lưu trước khi quyết định hạ schema ở máy thật.
- Chỉ reboot VPS trong khung bảo trì có phê duyệt. Xác minh đường SSH thứ hai hoặc console quyền hạn, giữ host key verification, báo người dùng, chốt backup và thời điểm bắt đầu. Sau reboot xác minh NGINX, backend, ClamAV, firewall, timer và tải dữ liệu mẫu.

### Thực hiện ca reboot đã được duyệt

1. Ghi release, schema, kernel, boot ID, trạng thái NGINX/backend/ClamAV, firewall, timer và mốc backup. Xác nhận phiên SSH root thứ hai có host key đã ghim hoặc console dự phòng đủ quyền. Không gộp nâng cấp, migration hay thay đổi firewall vào ca reboot.
2. Trong khung bảo trì, ghi giờ yêu cầu reboot và theo dõi HTTPS `/api/health` ngoài VPS. Chờ khởi động, xác minh SSH với host key cũ, đối chiếu boot ID và đo mốc phục hồi HTTPS. Không tự động chấp nhận host key mới.
3. Kiểm service `active` và `enabled`, cả IPv4/IPv6 của UFW, NGINX, ClamAV PONG, timer backup/gia hạn và WSS đã xác thực. Đọc lại lịch sử/tệp tổng hợp, đối chiếu release và schema trước/sau. Chỉ đóng bảo trì khi có bằng chứng và ghi RTO quan sát được.
4. Nếu SSH hoặc health không trở lại trong khung, dùng console dự phòng để kiểm kernel, journal và unit. Nếu lỗi do release mới, áp dụng nhánh rollback ở trên. Bảo toàn dữ liệu phát sinh và giữ khóa tách khỏi archive.

## Điều kiện bàn giao vận hành

Xác nhận kho mã hóa ngoài VPS, escrow khóa riêng, retention bằng văn bản, RPO/RTO mục tiêu, người trực nhận cảnh báo và diễn tập phục hồi trên máy thay thế. Các bằng chứng Day 19 không xác nhận SLA cho production.
