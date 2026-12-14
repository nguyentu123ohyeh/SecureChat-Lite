# Vận hành SecureChat Lite

Các lệnh dưới đây dùng tên dịch vụ, đường dẫn và cổng trong [hướng dẫn triển khai](DEPLOYMENT.md). Khi chạy CLI trên VPS, chạy từ `current/apps/api` với cùng cấu hình và user của dịch vụ.

**Day 12.** Staging hoạt động với app, NGINX, ClamAV, backup và Certbot trên VPS. Dùng đường dẫn và unit thực tế bên dưới để kiểm tra. [Trạng thái triển khai](DAY12_DEPLOYMENT_REPORT.md)

## Trạng thái và điều khiển

```sh
sudo systemctl status securechat-lite.service --no-pager
sudo systemctl start securechat-lite.service
sudo systemctl stop securechat-lite.service
sudo systemctl restart securechat-lite.service
sudo journalctl -u securechat-lite.service -n 100 --no-pager
curl --fail --silent --show-error http://127.0.0.1:18080/api/health
sudo systemctl show securechat-lite.service -p MainPID -p NRestarts -p MemoryCurrent -p CPUUsageNSec
sudo systemctl list-timers --all securechat-lite-backup.timer
free -h
df -h /opt /var/lib/securechat-lite
sudo du -sh /var/lib/securechat-lite/uploads /var/lib/securechat-lite/backups
```

Sau khi restart, kiểm tra đăng nhập, reconnect WebSocket và một hội thoại có tin nhắn cũ qua địa chỉ HTTPS của ứng dụng. Các thiết bị dùng hệ thống đăng nhập bằng trình duyệt. Khi cần buộc đăng xuất, dùng **Thu hồi phiên** để vô hiệu hóa mọi phiên của tài khoản. API và reconnect từ chối phiên cũ ngay; socket đang rảnh được kiểm tra theo chu kỳ khoảng ba giây.

```sh
curl --fail --silent --show-error https://151.246.214.55/api/health
sudo systemctl status nginx clamav-daemon clamav-freshclam --no-pager
sudo systemctl list-timers --all 'securechat-lite-*' --no-pager
sudo ufw status verbose
sudo /opt/securechat-lite-acme/bin/certbot renew --dry-run --cert-name securechat-lite-ip
```

Theo dõi dung lượng SQLite, upload, backup và tệp staging. Kiểm tra lỗi 5xx, lỗi chứng chỉ và WebSocket, phản hồi `429`, số lần restart cùng thời gian đáp ứng. Tránh ghi mật khẩu, cookie, token, body đăng nhập hoặc bí mật vào log và tệp chẩn đoán. Kiểm tra ngày hết hạn và lần gia hạn chứng chỉ. Tệp đã gỡ vẫn có byte trong kho; giữ theo chính sách nội bộ.

## Cập nhật ứng dụng

1. Chuẩn bị release mới và venv riêng. Cài dependency và build frontend trước cửa sổ bảo trì. Dùng source đã nghiệm thu và liên kết cấu hình riêng của SecureChat.
2. Dừng riêng `securechat-lite.service`, sao lưu SQLite và uploads, kiểm tra bản sao rồi chạy migration bằng Python của **release mới**. Chạy `alembic current` và `alembic check`.
3. Chuyển symlink `current` sang release mới và khởi động lại dịch vụ. Kiểm tra health qua loopback và HTTPS, đăng nhập, lịch sử, tải tệp và WSS. Nếu cấu hình NGINX giữ nguyên đường dẫn `current` thì chỉ cần kiểm tra artifact mới.
4. Nếu cần rollback, xác định schema có tương thích release cũ. Khi phải phục hồi từ snapshot, giữ lại dữ liệu hiện tại để đối chiếu và chuẩn bị cửa sổ bảo trì vì các thao tác sau thời điểm snapshot sẽ cần được xử lý. Khôi phục cả DB và uploads theo cùng bản sao. Ghi lại release, revision Alembic và thời điểm phục hồi.

## Backup và restore SQLite

Chuẩn bị thư mục cha `/var/lib/securechat-lite/backups` thuộc user dịch vụ và mode `0700`. Mỗi đích dưới đây phải là thư mục mới. Công cụ `create` mở DB nguồn chỉ đọc và chụp SQLite bằng Online Backup API; công cụ sao chép các blob theo metadata và ghi manifest sau cùng.

```sh
cd /opt/securechat-lite/current/apps/api
sudo -u securechat-lite ../../.venv/bin/python -m app.backup create /var/lib/securechat-lite/backups/snapshot-YYYYMMDD
sudo -u securechat-lite ../../.venv/bin/python -m app.backup restore /var/lib/securechat-lite/backups/snapshot-YYYYMMDD /var/lib/securechat-lite/restore-YYYYMMDD
```

Kiểm tra lệnh kết thúc thành công. Snapshot mã hóa chứa `backup.scbackup`, còn đích restore hoàn chỉnh chứa `securechat.sqlite3`, `uploads/` và `manifest.json`. CLI cần cả keyring data và backup, từ chối sai khóa, thiếu tệp hoặc dữ liệu không toàn vẹn. Lưu bundle và bản recovery khóa trong các kho tách quyền và định kỳ diễn tập restore. [Backup và restore Day 9](security/ENCRYPTED_BACKUP_RESTORE.md)

Diễn tập trước bằng instance cách ly, trỏ `SECURECHAT_SQLITE_PATH` và `SECURECHAT_UPLOADS_PATH` đến thư mục phục hồi. Xóa cấu hình URL database ưu tiên hoặc trỏ nó vào đúng SQLite phục hồi nếu đang dùng `SECURECHAT_DATABASE_URL`. Chạy `alembic upgrade head`, `alembic check`, đăng nhập lại, kiểm tra quyền, lịch sử và tải một tệp đối chiếu. CLI thu hồi tất cả phiên trong bản phục hồi nên thiết bị phải đăng nhập lại. Khi chuyển dữ liệu thật, xác minh backup trước, dừng riêng backend, đổi đường dẫn cấu hình đến cặp DB/uploads đã xác minh rồi khởi động lại.

CLI này hỗ trợ SQLite. Nếu chọn PostgreSQL, lập quy trình backup/restore bằng công cụ của PostgreSQL, giữ đồng bộ với uploads và diễn tập trước khi tiếp nhận dữ liệu thật.

### Lịch backup trên VPS đã được duyệt

Giữ khóa backup nguồn tại tệp root-owned `0600`, bên ngoài cấu hình web app và kho bundle. Unit dùng systemd `LoadCredential` để cấp riêng cho job. Job đọc keyring data từ cấu hình hiện hành để xác minh nội dung, đọc DB/uploads và ghi backup. Cùng UID và máy chủ vẫn thuộc một ranh giới tin cậy. [systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html)

```ini
# /etc/systemd/system/securechat-lite-backup.service
[Unit]
Description=SecureChat Lite encrypted backup

[Service]
Type=oneshot
User=securechat-lite
Group=securechat-lite
WorkingDirectory=/opt/securechat-lite/current/apps/api
UMask=0077
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ReadWritePaths=/var/lib/securechat-lite
RuntimeDirectory=securechat-lite-backup
RuntimeDirectoryMode=0700
LoadCredential=backup-key:/etc/securechat-lite/backup/backup-key.json
ExecStart=/usr/local/libexec/securechat-lite-backup-command scheduled
```

```ini
# /etc/systemd/system/securechat-lite-backup.timer
[Unit]
Description=Schedule SecureChat Lite backups

[Timer]
OnCalendar=*-*-* 02:00:00 UTC
Persistent=true

[Install]
WantedBy=timers.target
```

Xác minh unit cùng credential trước khi enable. Chạy job một lần thủ công, kiểm bundle mới và test restore bằng quy trình recovery. Dùng `systemctl list-timers` và `journalctl -u securechat-lite-backup.service` để theo dõi.

Trên VPS Day 12, nguồn credential nằm ở `/etc/securechat-lite/backup/backup-key.json` và chỉ root đọc được. Systemd cấp credential theo unit, còn wrapper `/usr/local/libexec/securechat-lite-backup-command` chép vào `RuntimeDirectory` tạm với tệp `0600` và thư mục `0700` để thỏa kiểm tra keyring Linux. Systemd thu hồi thư mục runtime khi unit dừng. Chạy `sudo systemctl start securechat-lite-backup.service` để tạo snapshot. Thay tên snapshot và thư mục đích mới để diễn tập restore cách ly.

Sau reboot, kiểm `uname -r`, marker `/run/reboot-required`, `systemctl is-active` cho app, NGINX và ClamAV, `ufw status`, hai timer và `curl` với kiểm tra chứng chỉ mặc định. Lặp lại kết nối WSS và một upload sạch bằng dữ liệu giả.

```sh
sudo systemd-run --wait --collect --property=User=securechat-lite \
    --property=Group=securechat-lite --property=UMask=0077 \
    --property=RuntimeDirectory=securechat-lite-restore --property=RuntimeDirectoryMode=0700 \
    --property=LoadCredential=backup-key:/etc/securechat-lite/backup/backup-key.json \
    /usr/local/libexec/securechat-lite-backup-command restore \
    /var/lib/securechat-lite/backups/snapshot-YYYYMMDDTHHMMSSZ \
    /var/lib/securechat-lite/restore-YYYYMMDDTHHMMSSZ
```

Xác minh integrity và khóa ngoại SQLite, SHA-256 cho từng tệp và trạng thái thu hồi phiên trong bản phục hồi. Timer đang chạy mỗi ngày lúc 09:00 giờ Bangkok. Đề xuất giữ 7 snapshot hằng ngày sau khi chủ dữ liệu duyệt cùng yêu cầu phục hồi và kho ngoài VPS. Job hiện hành tạo bundle mới và giữ các bundle hiện có.

### Nhật ký và sự cố lưu trữ

Giữ log trong journald có giới hạn dung lượng và lưu giữ do quản trị VPS xác nhận. Dùng journal theo unit để theo dõi restart, `429` và lỗi backup, giữ rotation gốc của NGINX cho vhost liên quan. Chỉ thay đổi chính sách journald toàn VPS nếu đã kiểm tác động dịch vụ khác và được duyệt. Ở production, `503` từ `/api/health` có thể báo lỗi kết nối DB. Scanner timeout và lỗi vẫn được quan sát từ bảo mật upload, dùng synthetic upload riêng nếu cần probe scanner.

Sau dừng bất thường, chạy `python -m app.storage_audit` từ `apps/api` với cấu hình đúng và đã dừng ghi. `missing`, `orphans` và `orphan_bytes` chỉ là số liệu. Quy trình xử lý cần backup và phê duyệt như mô tả trong [rollback](ROLLBACK.md).

Day 11 từ chối phục hồi offline khi backend giữ lease. Startup tự xử lý staging của cặp SQLite/uploads đã ghép. Lệnh quan sát vẫn chỉ đọc. Chỉ dùng `--recover --quarantine-legacy` sau khi xác nhận blob orphan cũ, tuổi ít nhất bảy ngày và được phê duyệt. [Phục hồi tệp](security/ATTACHMENT_RECOVERY.md)

## Giới hạn hiện tại

- HTTPS/WSS bảo vệ dữ liệu trên đường truyền khi certificate và proxy được cấu hình đúng. Tiến trình backend được cấp quyền có thể giải mã tin nhắn và tệp lưu trữ. E2EE chưa triển khai.
- Staging bật ClamAV bắt buộc qua Unix socket. Khi scanner không trả kết quả, upload trả `503`. Sau thay đổi chữ ký hoặc cấu hình, xác minh lại upload sạch, EICAR và quyền tải.
- Realtime dùng một worker. Kết quả chạy tại VPS và giới hạn của phép đo được ghi trong [biên bản nghiệm thu](FINAL_ACCEPTANCE.md).

Khi staging được duyệt, chỉ chạy 16 Member giả, 32 tin, 512 lượt giao dự kiến. Ghi HTTP p95 theo endpoint gửi tin, số tin duy nhất, lượt giao thực tế, lỗi/reconnect, CPU và RAM trước/trong/sau, cùng thay đổi dung lượng DB, uploads và backup. Với ClamAV đã duyệt, ghi tài nguyên lúc cập nhật/nạp lại chữ ký và kiểm Unix socket, tệp sạch, EICAR vô hại, từ chối khi scanner lỗi và quyền download. Nếu thiếu tài nguyên hoặc chưa được duyệt, giữ N07 BLOCKED và xin quyết định về phạm vi thử tệp. [Retest](security/SECURITY_RETEST_RESULTS.md)
