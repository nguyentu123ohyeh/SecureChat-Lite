# Day 20 · Cảnh báo qua Telegram

Bộ giám sát chạy độc lập với backend. Nó đọc trạng thái systemd, health backend và NGINX, kiểm đường WSS đến cổng xác thực, kiểm SQLite chỉ đọc có giới hạn thời gian, CPU/RAM/đĩa, kết quả và tuổi backup, và thời hạn TLS. Probe dưới tài khoản SecureChat ghi các giá trị boolean. Service gửi tin chạy bằng UID riêng của systemd, chỉ đọc mẫu boolean và giữ bot credential trong service đó. Mẫu quá 240 giây được coi là lỗi của bộ thu thập. WSS probe kiểm việc backend từ chối upgrade ẩn danh. Ca ping/pong đã xác thực có bằng chứng riêng.

Cần hai mẫu liên tiếp để gửi sự cố hoặc phục hồi. Service lưu trạng thái khi Telegram đã chấp nhận tin, gộp các thay đổi cùng lượt và chờ ít nhất 120 giây sau mỗi lần thử gửi. Khi API trả giới hạn, service còn tôn trọng thời gian chờ của Telegram. Nếu kết nối mất sau khi Telegram nhận nhưng trước khi HTTP trả kết quả thì tin có thể đến lại sau cooldown. Tin chỉ chứa tên tín hiệu và trạng thái vận hành. [Telegram sendMessage](https://core.telegram.org/bots/api#sendmessage)

**BLOCKED nghiệm thu giao cảnh báo.** Bộ kiểm tra dương, cấu hình âm có kiểm soát và việc đọc mẫu bằng UID riêng đã chạy trên VPS. Kết nối ra api.telegram.org thương lượng TLS 1.3 dưới DynamicUser. Timer chưa được cài. Cần cấu hình bot, gửi tin thử và để quản trị viên xác nhận. Bộ giám sát nằm trên VPS này; phát hiện VPS mất nguồn hoặc mất toàn bộ mạng cần một bộ kiểm tra ngoài VPS.

## Tạo kênh và cấp quyền

1. Tạo kênh riêng tư **SecureChat System Alerts** và thêm người trực. Tạo bot qua BotFather và chỉ cấp quyền cần để bot đăng tin. [BotFather](https://core.telegram.org/bots/features#botfather)
2. Qua SSH đã xác minh host key, lưu token và mã chat số trong hai tệp root 0600. Chạy trong Bash bằng tài khoản root. Giữ các giá trị ngoài Git, terminal history và nhật ký.

~~~bash
umask 077
install -d -m 0700 /etc/securechat-lite/monitor
read -r -s -p 'Bot token: ' monitor_token
printf '\n'
printf '%s\n' "$monitor_token" > /etc/securechat-lite/monitor/telegram-token
unset monitor_token
read -r -s -p 'Mã chat dạng số: ' monitor_chat_id
printf '\n'
printf '%s\n' "$monitor_chat_id" > /etc/securechat-lite/monitor/telegram-chat-id
unset monitor_chat_id
chown root:root /etc/securechat-lite/monitor/telegram-token /etc/securechat-lite/monitor/telegram-chat-id
chmod 0600 /etc/securechat-lite/monitor/telegram-token /etc/securechat-lite/monitor/telegram-chat-id
~~~

Nếu chưa biết mã số của kênh, đăng một tin tổng hợp vào kênh sau khi thêm bot. Với bot mới dùng polling, lấy ID bằng trường channel_post.chat.id của đúng kênh qua getUpdates. Đọc token từ tệp bảo mật bằng client cục bộ. Tránh truyền token bằng đối số lệnh hoặc ghi request URL vào log. [Telegram getUpdates](https://core.telegram.org/bots/api#getupdates)

Lệnh sau ghi ID trực tiếp vào tệp bảo mật còn thiếu, sau khi tìm đúng tên kênh. Dùng thay cho bước nhập ID ở trên.

~~~bash
python3 - <<'PY'
import http.client
import json
import os
import re
from pathlib import Path
from urllib.parse import urlencode

folder = Path('/etc/securechat-lite/monitor')
token = (folder / 'telegram-token').read_text().strip()
if not re.fullmatch(r'[0-9]+:[A-Za-z0-9_-]{20,}', token):
    raise SystemExit('Bot token file is invalid.')
client = http.client.HTTPSConnection('api.telegram.org', timeout=10)
try:
    query = urlencode({'limit': 25, 'allowed_updates': '["channel_post"]'})
    client.request('GET', '/bot' + token + '/getUpdates?' + query)
    response = client.getresponse()
    payload = json.loads(response.read(262144))
    if response.status != 200 or payload.get('ok') is not True:
        raise SystemExit('Telegram did not return channel updates.')
except (OSError, http.client.HTTPException, ValueError):
    raise SystemExit('Could not read Telegram updates.') from None
finally:
    client.close()
chats = [entry.get('channel_post', {}).get('chat', {}) for entry in payload['result']]
ids = {chat['id'] for chat in chats if chat.get('type') == 'channel'
       and chat.get('title') == 'SecureChat System Alerts'}
if len(ids) != 1:
    raise SystemExit('Post one fresh test message in the intended private channel and retry.')
fd = os.open(folder / 'telegram-chat-id', os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, 'w', encoding='ascii') as stream:
    stream.write(str(ids.pop()) + '\n')
print('Configured the private channel ID.')
PY
~~~

## Cài và nghiệm thu

1. Từ thư mục chứa bộ giám sát đã duyệt trên VPS, cài tệp bên dưới. Chỉnh origin và đường dẫn SQLite theo cấu hình SecureChat hiện có. Giữ monitor.json chỉ chứa đích HTTPS, ngưỡng và đường dẫn tài nguyên.

~~~bash
install -m 0755 deploy/linux/monitor.py /usr/local/libexec/securechat-lite-monitor.py
install -m 0644 deploy/linux/securechat-lite-monitor-probe.service /etc/systemd/system/
install -m 0644 deploy/linux/securechat-lite-monitor.service /etc/systemd/system/
install -m 0644 deploy/linux/securechat-lite-monitor.timer /etc/systemd/system/
if [ ! -e /etc/securechat-lite/monitor.json ]; then
  install -m 0640 -o root -g securechat-lite deploy/linux/monitor.json.example /etc/securechat-lite/monitor.json
fi
systemctl daemon-reload
~~~

Sau khi chỉnh cấu hình, chạy lệnh kiểm tra chỉ đọc.

~~~bash
runuser -u securechat-lite -- /usr/bin/python3 /usr/local/libexec/securechat-lite-monitor.py probe
~~~

2. Gửi một tin thử bằng transient unit. Telegram chấp nhận API là bằng chứng gửi. Quản trị viên xác nhận tên kênh, thời gian và nội dung tin thử.

~~~bash
systemd-run --wait --collect --pipe \
  --property=DynamicUser=yes \
  --property=LoadCredential=telegram-token:/etc/securechat-lite/monitor/telegram-token \
  --property=LoadCredential=telegram-chat-id:/etc/securechat-lite/monitor/telegram-chat-id \
  /usr/bin/python3 /usr/local/libexec/securechat-lite-monitor.py test-message
~~~

3. Sau khi quản trị viên xác nhận, bật timer và kiểm tra journal. Diễn tập mất dịch vụ và phục hồi trên môi trường cách ly. Khi xoay token, cấp token mới ở BotFather và thay tệp bảo mật. Systemd đọc lại ở lượt kế tiếp.

~~~bash
systemctl enable --now securechat-lite-monitor.timer
systemctl list-timers securechat-lite-monitor.timer
journalctl -u securechat-lite-monitor.service -n 30 --no-pager
~~~
