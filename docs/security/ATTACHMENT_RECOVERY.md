# Phục hồi tệp đính kèm Day 11

## Vòng đời tệp

| Thời điểm | Trạng thái và cách phục hồi |
| --- | --- |
| Trước commit SQLite | Backend mã hóa tệp vào `.staging`, hoàn tất và đồng bộ trước khi ghi tham chiếu. Nếu tiến trình dừng, tệp chưa công bố bị cách ly ở lần khởi động sau. Tệp chưa có metadata không thể truy cập qua API. |
| Sau commit, trước công bố | Tham chiếu SQLite là nguồn xác định quyền phục hồi. Khởi động lại hoặc yêu cầu hợp lệ có thể hoàn tất công bố bằng liên kết nguyên tử. Backup dùng snapshot SQLite và có thể đọc blob staging đã được tham chiếu. |
| Sau công bố, trước dọn staging | Liên kết cuối vẫn hợp lệ. Phục hồi nhận ra cùng blob rồi dọn liên kết staging. Nội dung có xác thực được kiểm trước khi phát tệp. |
| Thiếu cả hai bản | API báo `410`. Inventory ghi `missing`. Phục hồi bằng backup hợp lệ cần xác minh quyền và checksum. |

Backend giữ khóa độc quyền theo thư mục uploads để lệnh phục hồi không chen vào upload đang hoạt động. `.securechat-db` liên kết thư mục uploads với đường dẫn database. Chỉ dùng cặp dữ liệu khớp. Bản restore tạo mới lấy dữ liệu trong archive và sẽ tự ghép đúng đường dẫn khi boot lần đầu. Không chép file liên kết thủ công giữa các instance.

## Lệnh quản trị

Từ `apps/api` dùng Python của release và cấu hình đúng. Lệnh mặc định chỉ đọc. Chạy khi không có ghi để lấy số liệu ổn định. `pending_referenced` là blob có metadata đã commit nhưng chưa công bố, `pending_unreferenced` là dữ liệu chưa commit và `orphans` là blob đã công bố thuộc luồng cũ nhưng thiếu tham chiếu.

```sh
../../.venv/bin/python -m app.storage_audit
../../.venv/bin/python -m app.storage_audit --recover
../../.venv/bin/python -m app.storage_audit --recover --quarantine-legacy --minimum-age-hours 168
```

Hai lệnh ghi yêu cầu đúng cặp SQLite/uploads, dừng backend, snapshot đã xác minh và phê duyệt theo quy trình vận hành. `--recover` công bố tệp hợp lệ đã commit và cách ly staging chưa commit. `--quarantine-legacy` còn di chuyển blob đã công bố mà SQLite không tham chiếu và cũ ít nhất 168 giờ. Lệnh giữ mọi tệp được tham chiếu, kể cả đã gỡ logic. Chạy lặp lại không tạo bản cách ly thứ hai từ cùng tệp nguồn. Mặc định khuyến nghị giữ dữ liệu `.quarantine` ít nhất 30 ngày, song thời hạn thực tế do chủ dữ liệu duyệt. Giữ ACL và ghi số lượng, thời điểm, release, người phê duyệt. Bản phát hành không có lệnh xóa vĩnh viễn. Mọi thao tác đó cần phê duyệt riêng và kiểm bản sao trước.

Nếu ổ đĩa hoặc hệ điều hành mất dữ liệu vật lý, giữ nguồn, ghi nhận `missing`, và thử restore sang thư mục mới. Khi có nghi vấn sai cặp DB/uploads hoặc xung đột tên, dừng công cụ và đối chiếu với snapshot. [Rollback](../ROLLBACK.md) · [Backup và restore](ENCRYPTED_BACKUP_RESTORE.md)
