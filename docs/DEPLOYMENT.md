# Triển khai SecureChat Lite

Trạng thái hiện tại nằm trong [biên bản nghiệm thu](FINAL_ACCEPTANCE.md). Các lệnh Linux dưới đây dành cho VPS đã được cấp quyền. Xác nhận dải mạng người dùng, cổng loopback trống và địa chỉ HTTPS riêng của SecureChat trước khi áp dụng.

Đọc [kế hoạch Day 11](DAY11_VPS_DEPLOYMENT_PLAN.md) để biết điều kiện và mức phê duyệt. Day 10 yêu cầu keyring data và schema `0007_attachment_scans` trước khi production khởi động, kể cả DB mới trống sau cài đặt. Probe health xác minh kết nối SQLite. Kết quả local không thay thế kiểm tra chứng chỉ, proxy hoặc ACL thật.

Gói Day 11 cung cấp `deploy/linux/` gồm mẫu env, vhost NGINX riêng, upstream, systemd service/timer và script vận hành. Sao chép thành tệp mới sau kiểm kê. Kiểm checksum archive trước khi giải nén. Không dùng template như cấu hình đang chạy khi còn hostname, đường dẫn certificate hoặc cổng mẫu. [Điều kiện và trình tự](DAY11_VPS_DEPLOYMENT_PLAN.md)

## Xác minh SSH và kiểm kê VPS chỉ đọc

Từ console của nhà cung cấp đã đăng nhập, chủ VPS chạy lệnh sau và đối chiếu với fingerprint ECDSA được ghi nhận `SHA256:EYB8I2J1CNIKJZDOehY5n369jliSAkZ7RH+Z3BXWV6Q`. Nếu khác, dừng và xác minh với nhà cung cấp qua kênh độc lập.

```sh
ssh-keygen -E sha256 -lf /etc/ssh/ssh_host_ecdsa_key.pub
```

Sau khi khớp fingerprint và được phép truy cập, chủ VPS chạy lệnh sau trong PowerShell của mình. Nếu được hỏi lưu host key lần đầu, chỉ chấp nhận đúng fingerprint trên console. Nhập mật khẩu tại prompt SSH. Nếu client báo host key đã đổi, dừng để đối chiếu lại với nhà cung cấp.

```powershell
ssh -p 22 -o StrictHostKeyChecking=ask -o 'HostKeyAlgorithms=ecdsa-sha2-nistp256,ecdsa-sha2-nistp384,ecdsa-sha2-nistp521' root@151.246.214.55
```

Các phiên sau khi xác minh dùng `StrictHostKeyChecking=yes`, kể cả SCP. Kiểm kê sau khi chủ VPS cấp quyền, ghi lại kết quả rút gọn và ngày giờ.

Khi chủ VPS cần nhập mật khẩu và phiên triển khai dùng chung máy Windows, mở Git Bash dưới cùng user Windows. Lệnh sau dùng tệp host key đã ghim sau khi xác minh. Giữ cửa sổ mở trong khi các lệnh triển khai dùng kết nối đã xác thực.

```bash
mkdir -p -m 700 "$HOME/.ssh/securechat-day12"
ssh -M -N -S "$HOME/.ssh/securechat-day12/control" -p 22 \
    -o StrictHostKeyChecking=yes \
    -o UserKnownHostsFile=/d/SecureChat-Lite/.verification/day12/vps_known_hosts \
    -o HostKeyAlgorithms=ecdsa-sha2-nistp256,ecdsa-sha2-nistp384,ecdsa-sha2-nistp521 \
    -o ServerAliveInterval=30 root@151.246.214.55
```

`ssh -S "$HOME/.ssh/securechat-day12/control" -O check root@151.246.214.55` kiểm tra phiên dùng chung. Sau thay đổi firewall, cần kiểm tra thêm một kết nối TCP SSH độc lập.

Trên Git Bash hiện tại, socket xác nhận master nhưng chế độ mở phiên mặc định lỗi chuyển file descriptor. Dùng `ssh -O proxy -S "$HOME/.ssh/securechat-day12/control" root@151.246.214.55 'id -u'` để tái sử dụng đúng phiên đã xác thực. `id -u` trả `0` trong lượt Day 12. [Giao thức OpenSSH multiplexing](https://github.com/openssh/openssh-portable/blob/master/PROTOCOL.mux)

```sh
cat /etc/os-release
uname -m
nproc
free -h
df -h / /opt /var/lib
python3 --version
python3 -c 'import sqlite3, ssl, venv; print(sqlite3.sqlite_version, ssl.OPENSSL_VERSION)'
nginx -v
ss -lntup
systemctl list-units --type=service --state=running --no-pager
systemctl list-unit-files --type=service --no-pager
ufw status verbose
nft list ruleset
apt list --upgradable
apt-get -s upgrade
test ! -e /run/reboot-required || cat /run/reboot-required
```

Kiểm tra riêng firewall quản trị ở console và vhost hiện có. Ghi package bảo mật từ apt/Ubuntu Pro nếu có, phụ thuộc bị giữ hoặc phụ thuộc dịch vụ khác từ mô phỏng. Sau khi được duyệt, cập nhật metadata apt, mô phỏng lại trên danh sách mới, lập danh sách nâng package và kiểm tra dịch vụ trước/sau. Chốt cửa sổ bảo trì, khả năng truy cập console và quyền reboot riêng nếu cần.

Trước khi thay firewall, ghi ruleset, giữ phiên SSH hiện tại, đảm bảo TCP 22 theo nguồn quản trị đã duyệt và xác minh phiên SSH thứ hai qua một terminal riêng sau khi áp dụng. Chỉ mở 443 cho đối tượng đã duyệt và 80 khi cần ACME hoặc redirect HTTPS. Backend `18080` ở loopback, ClamAV dùng Unix socket. Đối chiếu listener (`ss`) và quy tắc tại VPS lẫn firewall nhà cung cấp.

## Chuyển gói và kiểm toàn vẹn

Sau phê duyệt triển khai, dùng `scp -P 22 -o StrictHostKeyChecking=yes` để chuyển ZIP và `.zip.sha256` đã xác minh vào thư mục nhận riêng do chủ VPS cấp. Tại đích, kiểm SHA-256 theo giá trị trong báo cáo Day 12 và tệp manifest bên ngoài. Dùng `zipinfo -l` hoặc `python3 -m zipfile -l` để soát đường dẫn, kiểu tệp và tên trùng trước khi giải nén vào thư mục release mới. Kiểm toàn bộ payload từ gốc thư mục giải nén.

```sh
sha256sum -c securechat-lite-day11.zip.sha256
```

```sh
sha256sum -c SHA256SUMS
```

Giữ nguyên ZIP Day 11. Dùng `apps/web/dist` đi kèm và cài venv riêng bằng Python đã kiểm nghiệm trên Linux. Day 11 cung cấp khoảng phiên bản Python package. Chốt bộ wheel Linux gồm dependency bắc cầu, pin phiên bản/hash, quét advisory và cài bằng `pip install --require-hashes -r <linux-lockfile>` trong venv. Chạy `pip check`, Alembic và smoke test trước khi bật dịch vụ. Nếu Python 3.14 đích lỗi tương thích, dùng một Python được hỗ trợ ở đường dẫn riêng và lặp lại các bước. [Preflight Day 12](DAY12_DEPLOYMENT_REPORT.md)

Bản khóa triển khai CPython 3.14 x86-64 là `.verification/day12/linux-cp314-x86_64.lock`, SHA-256 `53e5f7da148347f25ca65ebbdbe54df99bf644bc63c6687b4de35b31ad6ec719`. Có thể chuyển kèm 30 wheel đã kiểm hash và dùng `--no-index --find-links /PATH/TO/wheelhouse` khi cài để cố định nguồn artifact đã kiểm.

## Bố trí dịch vụ

| Thành phần | Bố trí đề xuất |
| --- | --- |
| Bản phát hành | `/opt/securechat-lite/releases/<release>` và symlink `/opt/securechat-lite/current`. Đưa source đã nghiệm thu hoặc gói release vào thư mục riêng. |
| Backend | Tài khoản hệ thống `securechat-lite`, venv riêng theo release, Uvicorn 1 worker trên `127.0.0.1:18080` nếu cổng còn trống. |
| Frontend | NGINX đọc `current/apps/web/dist` từ gói đã xác minh, chung origin với `/api` và `/api/ws`. |
| Dữ liệu | SQLite tại `/var/lib/securechat-lite/securechat.sqlite3`, tệp tại `/var/lib/securechat-lite/uploads`, bản sao lưu riêng. Tài khoản dịch vụ sở hữu dữ liệu với quyền đọc/ghi giới hạn. |
| Cấu hình | `/etc/securechat-lite/securechat.env`, owner root, group `securechat-lite`, mode `0640`. Đặt symlink `.env` ở gốc mỗi release trỏ vào tệp này để backend, Alembic và CLI cùng dùng một nguồn. |

Tạo user hệ thống riêng với shell no-login và thư mục dữ liệu mode `0700`. Để root hoặc tài khoản triển khai sở hữu release và venv. Cấp cho NGINX quyền đọc/traverse tới `dist`, đồng thời giữ thư mục cấu hình và dữ liệu riêng tư. Chỉ phát hành source và artifact cần thiết, bỏ qua `.env` local, `.verification`, `.venv`, `data` và `node_modules`.

Tạo venv trong đường dẫn release thực với Python đã kiểm tra, rồi cài dependency từ bản khóa Linux đã duyệt. Day 12 dùng SQLite mới ở đường dẫn dành riêng cho staging.

Ví dụ chuẩn bị venv trong thư mục release đã nhận source, sau khi hệ điều hành và phiên bản Python đã được kiểm tra.

```sh
cd /opt/securechat-lite/releases/RELEASE_ID
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r /PATH/TO/approved-linux-lock.txt
.venv/bin/python -m pip check
ln -s /etc/securechat-lite/securechat.env .env
```

Ví dụ cấu hình SQLite. Thay tên miền mẫu bằng origin HTTPS đã xác minh. Với SQLite mặc định, để `SECURECHAT_DATABASE_URL` trống.

```dotenv
SECURECHAT_ENVIRONMENT=production
SECURECHAT_SQLITE_PATH=/var/lib/securechat-lite/securechat.sqlite3
SECURECHAT_UPLOADS_PATH=/var/lib/securechat-lite/uploads
SECURECHAT_DATA_KEY_FILE=/etc/securechat-lite/keys/data.json
SECURECHAT_ATTACHMENT_SCANNING=disabled
SECURECHAT_DATABASE_URL=
SECURECHAT_WEB_ORIGINS=["https://securechat.example.org"]
SECURECHAT_SESSION_HOURS=24
SECURECHAT_LOGIN_ACCOUNT_ATTEMPTS=5
SECURECHAT_LOGIN_SOURCE_ATTEMPTS=60
SECURECHAT_LOGIN_WINDOW_SECONDS=300
SECURECHAT_MAX_UPLOAD_BYTES=26214400
SECURECHAT_MAX_UPLOAD_FILES=3
SECURECHAT_MAX_CONCURRENT_UPLOADS=4
SECURECHAT_UPLOAD_RECEIVE_TIMEOUT_SECONDS=300
```

Cấp keyring data với thư mục private trước khi mở backend. Điểm chạy backup riêng cần thêm `SECURECHAT_BACKUP_KEY_FILE`. [Quản lý khóa](security/KEY_MANAGEMENT.md)

Artifact frontend Day 11 dùng cùng origin. Ở lần triển khai đầu tiên, tạo symlink `current` đến release đã chuẩn bị. Sinh keyring data và backup riêng trên VPS theo quyền đích. Dùng `deploy/linux/init-staging.sh` dưới user dịch vụ để kiểm cấu hình production, keyring và đường dẫn DB mới trước khi chạy migration. Tạo Admin đầu tiên trong terminal tương tác. Quy trình migration dữ liệu thật cần phê duyệt riêng. [Migration](security/ENCRYPTION_MIGRATION.md)

```sh
cd /opt/securechat-lite/current/apps/api
sudo -u securechat-lite ../../.venv/bin/python -m alembic upgrade head
sudo -u securechat-lite ../../.venv/bin/python -m alembic current
sudo -u securechat-lite ../../.venv/bin/python -m alembic check
sudo -u securechat-lite ../../.venv/bin/python -m app.cli bootstrap-admin --username admin --display-name 'SecureChat Admin'
```

CLI nhập và xác nhận mật khẩu ẩn, chỉ tạo Admin đầu tiên. Admin dùng giao diện quản trị để tạo các tài khoản còn lại. Không có đăng ký công khai.

## Đơn vị systemd riêng

Đặt ví dụ sau tại `/etc/systemd/system/securechat-lite.service`. Thay cổng nếu kiểm kê cho thấy trùng. `ProtectSystem` và `ReadWritePaths` giới hạn đường dẫn ghi của tiến trình. [Tài liệu systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html)

```ini
[Unit]
Description=SecureChat Lite
After=network.target

[Service]
Type=simple
User=securechat-lite
Group=securechat-lite
WorkingDirectory=/opt/securechat-lite/current/apps/api
ExecStart=/opt/securechat-lite/current/.venv/bin/python -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 18080 --workers 1 --proxy-headers --forwarded-allow-ips 127.0.0.1 --ws websockets-sansio --ws-max-size 4096 --no-access-log
Restart=on-failure
RestartSec=3s
UMask=0077
LogRateLimitIntervalSec=30s
LogRateLimitBurst=100
NoNewPrivileges=true
PrivateTmp=true
ProtectHome=true
ProtectSystem=strict
ReadWritePaths=/var/lib/securechat-lite

[Install]
WantedBy=multi-user.target
```

```sh
sudo systemd-analyze verify /etc/systemd/system/securechat-lite.service
sudo systemctl daemon-reload
sudo systemctl enable --now securechat-lite.service
curl --fail --silent --show-error http://127.0.0.1:18080/api/health
```

## HTTPS và WebSocket

Dùng hostname riêng đã có chứng chỉ được trình duyệt tin cậy. Nếu chọn IP công khai riêng làm địa chỉ tạm, Let's Encrypt có chứng chỉ IP ngắn hạn, cần xác minh ACME và tự gia hạn qua cơ chế phù hợp với VPS. Trước khi mở cho người dùng thật, xác nhận chứng chỉ đúng hostname hoặc IP, có chuỗi đầy đủ và trình duyệt trên máy tính lẫn điện thoại chấp nhận. Nếu chưa đáp ứng, giữ dịch vụ trong phạm vi kiểm thử nội bộ cách ly. [Chứng chỉ IP của Let's Encrypt](https://letsencrypt.org/2026/01/15/6day-and-ip-general-availability)

Thêm virtual host riêng vào cơ chế include hiện có của NGINX, sau khi xác nhận không xung đột hostname và listener. Mẫu dưới dùng chứng chỉ đã cấp. Điều chỉnh `X-Forwarded-For` theo ranh giới proxy thực tế. Ví dụ giả định NGINX nhận trực tiếp kết nối khách và ghi đè địa chỉ nguồn do khách tự gửi. [NGINX WebSocket proxying](https://nginx.org/en/docs/http/websocket.html)

Đặt `limit_req_zone $binary_remote_addr zone=securechat_admin:1m rate=10r/s;` trong khối `http`, ở include thích hợp và duy nhất. Zone chỉ được dùng bởi location quản trị bên dưới. Kiểm tra ngưỡng theo IP trên staging trước khi dùng với mạng có NAT. Đổi hostname trong cả `server_name` và `wss://` của CSP. Nếu chủ dự án duyệt tách origin, khai báo đúng các origin HTTPS/WSS được duyệt trong CSP và cấu hình backend, rồi chạy lại nghiệm thu.

```nginx
server {
    listen 443 ssl;
    server_name securechat.example.org;
    ssl_certificate     /PATH/TO/fullchain.pem;
    ssl_certificate_key /PATH/TO/privkey.pem;

    root /opt/securechat-lite/current/apps/web/dist;
    access_log off;
    client_max_body_size 76m;
    client_body_timeout 60s;

    location = /api/ws {
        proxy_pass http://127.0.0.1:18080;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_read_timeout 180s;
    }

    location ^~ /api/admin/ {
        limit_req zone=securechat_admin burst=20 nodelay;
        limit_req_status 429;
        proxy_pass http://127.0.0.1:18080;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_request_buffering off;
    }

    location ^~ /api/ {
        proxy_pass http://127.0.0.1:18080;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_request_buffering off;
    }

    location ^~ /uploads/ { return 404; }

    location / {
        add_header Content-Security-Policy "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self' wss://securechat.example.org; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'" always;
        add_header Strict-Transport-Security "max-age=31536000" always;
        add_header X-Content-Type-Options "nosniff" always;
        add_header X-Frame-Options "DENY" always;
        add_header Referrer-Policy "no-referrer" always;
        try_files $uri $uri/ /index.html;
    }
}
```

Chạy `nginx -t` trước lần reload đã được phép và kiểm tra health của các virtual host hiện có trước và sau. Không mở cổng Uvicorn hoặc PostgreSQL ra Internet. Thư mục SQLite và upload nằm ngoài document root. Dùng trình duyệt kiểm tra HTTP `101` trên `/api/ws`, reconnect qua reverse proxy, cờ cookie và Origin không hợp lệ. Dùng `curl --fail --show-error https://securechat.example.org/api/health` với hostname được cấp, giữ nguyên xác minh TLS.

Với chứng chỉ IP, điền cùng IP vào `server_name`, origin và `connect-src` cho WSS. Tách location HTTP-01 khỏi redirect và kiểm `certbot renew --dry-run`, quyền tệp certificate, hook `nginx -t` và reload sau renew. Nếu cấp TLS công khai chưa đạt, phương án riêng là NGINX bind loopback với TLS, chuyển tiếp qua `ssh -L` tới NGINX và dùng hostname/chứng chỉ khớp được thiết bị thử tin cậy. Giữ cookie production, HTTPS và WSS trong phương án riêng. [Certbot cho chứng chỉ IP](https://letsencrypt.org/2026/03/11/shorter-certs-certbot)

Day 12 dùng Certbot 5.11.0 tại `/opt/securechat-lite-acme` và unit `securechat-lite-cert-renew.timer`. Chứng chỉ có tên `securechat-lite-ip`, webroot ở `/var/www/securechat-acme`. `/etc/nginx/sites-available/securechat-lite-http` phục vụ HTTP-01 và chuyển tiếp `308`. `/etc/nginx/sites-available/securechat-lite-https` phục vụ SPA, REST và WSS tại `https://151.246.214.55/`. [Báo cáo triển khai](DAY12_DEPLOYMENT_REPORT.md)

Nếu scanner được duyệt, đặt `SECURECHAT_ATTACHMENT_SCANNING=required` và đường dẫn Unix socket tuyệt đối `SECURECHAT_CLAMAV_SOCKET`. Chỉ cấp quyền socket Unix cho tiến trình `securechat-lite`, qua nhóm socket riêng hoặc nhóm scanner đã kiểm kê. Đồng bộ `StreamMaxLength` với giới hạn một tệp và xác nhận upload lỗi khi ngắt scanner. Tệp legacy chưa từng có trạng thái clean trả `423` ở download/preview. [Antivirus](security/ANTIVIRUS_PLAN.md)
