# Kế hoạch quét mã độc

Day 10 tiếp tục kiểm đuôi, MIME, chữ ký, kích thước và quyền tệp, đồng thời thêm adapter ClamAV tùy chọn. Scanner thật chưa được cài hoặc xác minh.

Ứng viên vận hành VPS là ClamAV `clamd` qua Unix socket hạn chế quyền. Adapter tùy chọn gửi byte hợp lệ bằng `INSTREAM` sau kiểm định file và trước ghi blob mã hóa/commit. Đặt timeout, số quét đồng thời và `StreamMaxLength` tương thích giới hạn file. Giám sát cập nhật định nghĩa, kết nối scanner và số lần từ chối. [ClamAV clamd protocol](https://docs.clamav.net/manual/Usage/ClamdProtocol.html)

Nếu bật quét bắt buộc, giữ trạng thái `pending` ở vùng cách ly riêng và cấm download/preview khi đang chờ. Chỉ commit/public sau trạng thái `clean`. Lỗi, timeout, định nghĩa quá cũ hoặc phát hiện mẫu dẫn tới từ chối và cleanup theo retention. Tránh ghi tên nhạy cảm hoặc nội dung tệp vào log. Ưu tiên quét trước khi tạo attachment ID công khai để hạn chế thay đổi schema và UI.

Khi `SECURECHAT_ATTACHMENT_SCANNING=required`, cấu hình cần socket Unix tuyệt đối trong `SECURECHAT_CLAMAV_SOCKET`. Upload chờ trong bộ nhớ trước lưu và nhận lỗi `422` nếu bị scanner từ chối hoặc `503` nếu lookup/quét lỗi. Tệp đã lưu có timestamp clean của migration `0007`. Tệp cũ thiếu timestamp bị chặn download/preview với `423` khi bật required. Khi disabled, ứng dụng giữ cách phục vụ cũ. Giữ required khi quay lui nếu đó là điều kiện của môi trường. Chưa có bulk rescan tự động cho tệp cũ.

Mock cục bộ kiểm tra reply clean, từ chối, lỗi và reply không đầy đủ. Thử endpoint socket, deadline, fixture chuẩn vô hại và rotation chữ ký trên VPS sau phê duyệt. Theo dõi dung lượng/RAM trước khi cài. [Tài liệu yêu cầu ClamAV](https://docs.clamav.net/) · [Kế hoạch VPS](../DAY11_VPS_DEPLOYMENT_PLAN.md)
