# Đánh giá kiến trúc E2EE · Day 19

Tiến độ tích hợp, cờ thử nghiệm và kế hoạch migration hiện hành nằm trong [tài liệu Day 22](DAY22_E2EE_MIGRATION.md).

**Hiện trạng: FAIL theo yêu cầu E2EE.** Đề án dưới đây cần phê duyệt của chủ dữ liệu và kiểm toán độc lập trước khi triển khai. Staging vẫn dùng `6936e6e`.

| Dữ liệu | Bảo vệ hiện tại và giới hạn |
| --- | --- |
| Tin nhắn cá nhân và nhóm | `sc:m1` dùng libsodium XChaCha20-Poly1305 với AAD gắn ID tin và hội thoại. Backend nắm keyring, nhận plaintext từ client sau TLS và mở nội dung cho lịch sử, realtime, reply, tìm kiếm và các đường đọc có quyền. Quyền API và quyền giải mã ở tầng vận hành là hai phạm vi khác nhau. |
| Tệp và ảnh | Backend nhận nội dung để kiểm tra rồi mã hóa dạng secretstream XChaCha20-Poly1305. Backend có thể giải mã để tải, chuyển tiếp và xác minh backup. Ảnh đại diện nhóm cũng dùng cơ chế mã hóa nội dung phía máy chủ. |
| Bản nháp | Client lưu bản mã AES-GCM. Endpoint `/api/auth/draft-key` dẫn xuất khóa từ token phiên còn hiệu lực. Backend xử lý token và có thể tạo khóa tương ứng nếu có phiên. Bản nháp mới chỉ được mã hóa phía client và phụ thuộc vòng đời phiên. |
| Push và metadata | Push mặc định chung. Chế độ hiện nội dung cho phép client có quyền lấy nội dung từ API sau xác thực. Máy chủ thấy thành viên, thông tin định tuyến, kích thước và thời gian giao nhận. |
| Backup | Archive mã hóa riêng với khóa backup. Quy trình phục hồi và xác minh còn cần khóa dữ liệu hiện hành để đọc nội dung ứng dụng. |

## Kiến trúc đề xuất

1. Thử **MLS RFC 9420** cho cả chat nhóm và chat hai người. Mỗi thiết bị là một thành viên MLS riêng. Backend quản lý danh bạ khóa công khai được xác minh, vận chuyển bản mã có thứ tự và lưu trạng thái phân phối. Thiết bị giữ khóa riêng và xử lý epoch. Xác minh khi thêm thiết bị bằng QR hoặc xác nhận ngoài băng trên thiết bị đáng tin cậy. Dùng danh bạ khóa minh bạch có kiểm tra nhất quán để phát hiện việc máy chủ thay khóa. [RFC 9420](https://www.rfc-editor.org/rfc/rfc9420.html) · [RFC 9750](https://www.rfc-editor.org/rfc/rfc9750.html)
2. Thử OpenMLS với backend crypto và phiên bản đã quét advisory. Tài liệu dự án nêu Wasm được build nhưng chưa test trong CI. Cần xác minh license, binding, lưu trạng thái, bộ vector liên vận và iOS Safari/PWA trước khi chọn. Signal Double Ratchet kèm quản lý phiên đa thiết bị là đối chứng cho chat một-một. Dùng thêm giao thức cho nhóm làm tăng bề mặt triển khai và audit. [OpenMLS](https://github.com/openmls/openmls) · [Báo cáo audit OpenMLS](https://blog.phoenixrd.com/openmls-independent-security-audit/) · [Signal Double Ratchet](https://signal.org/docs/specifications/doubleratchet/) · [Signal Sesame](https://signal.org/docs/specifications/sesame/)
3. Với tệp, mã hóa trên thiết bị bằng một khóa ngẫu nhiên riêng cho mỗi tệp và thư viện AEAD streaming đã kiểm chứng. Gửi khóa, thông tin kiểm toàn vẹn và tên tệp cần bảo mật trong envelope E2EE. Backend chỉ lưu bản mã và áp ACL, quota, giới hạn kích thước. Forward cần người dùng có quyền đọc thực hiện và bọc khóa cho đích theo chính sách. Với đích cần tránh liên kết tệp qua kho lưu trữ, mã hóa lại thành đối tượng riêng. Không tự viết giao thức mã hóa hoặc định dạng streaming nếu thư viện đáp ứng được.
4. Tách xác thực tài khoản, xác thực thiết bị và quyền đọc lịch sử. Khi thu hồi thiết bị hoặc thành viên, chặn phiên và cấp epoch mới trước tin tiếp theo. Đăng ký lại tài khoản chỉ khôi phục quyền đăng nhập. Khôi phục lịch sử cần xác nhận từ thiết bị còn tin cậy hoặc bản backup do người dùng giữ khóa. Người từng có quyền vẫn có thể giữ dữ liệu đã giải mã. Thêm lại người dùng không tự động cấp khóa cho giai đoạn họ đã rời nhóm.
5. PWA tải JavaScript từ máy chủ, nên mã frontend bị can thiệp có thể truy cập plaintext lúc ứng dụng chạy. Cần chốt mô hình đe dọa. Nếu phải chịu được máy chủ phân phối bị kiểm soát, đánh giá client ký và cập nhật qua kênh độc lập. Áp quy trình xác minh build và hạn chế cập nhật trái phép. Bản nháp dùng khóa thiết bị, đánh giá nơi lưu khóa trên từng OS và xóa trạng thái theo chính sách đăng xuất hoặc mất quyền.

## Tác động vận hành

| Hạng mục | Phương án và điều kiện nghiệm thu |
| --- | --- |
| Tìm kiếm, reply, đề cập | Lập chỉ mục và tạo preview trên thiết bị trong phạm vi lịch sử đã có khóa. Kiểm tra đối chiếu khi thiếu khóa hoặc mất cache. Máy chủ chỉ dùng metadata tối thiểu được duyệt. |
| Push | Giữ mặc định chung, badge chỉ dùng thế hệ đếm đã duyệt. Tên và nội dung chỉ dựng trên client nếu chính sách cho phép và có khóa. Kiểm thực tế nền, mở khóa, thu hồi và giới hạn iOS. |
| Quét tệp | ClamAV phía máy chủ không đọc được tệp E2EE. Chốt mô hình kiểm tra trên thiết bị hoặc cổng nội dung được phê duyệt với phạm vi tin cậy công khai. Cần yêu cầu nghiệp vụ về ClamAV trước khi phát hành E2EE cho tệp. |
| Backup, thiết bị mới | Khôi phục bản mã và metadata trên server, sau đó xác minh khôi phục key từ thiết bị tin cậy hoặc backup giữ khóa độc lập. Đo RPO/RTO khi mất một thiết bị và khi mất toàn bộ thiết bị. |
| Hiệu năng | Đo kích thước envelope, thay đổi epoch khi nhiều thiết bị, giải mã lịch sử, CPU/RAM lúc truyền tệp, thời gian mở hội thoại, đồng bộ offline và cập nhật PWA trên thiết bị thật. |

## Migration bảo toàn dữ liệu

1. Chụp snapshot mã hóa và diễn tập restore. Tạo kho bản mã phân biệt version cũ và mới, kiểm toàn vẹn bằng ID và hash. Giữ lịch sử legacy ở chế độ đọc với nhãn phạm vi bảo vệ và quyền cũ. Đánh dấu rõ thời điểm chuyển chế độ theo từng hội thoại.
2. Kích hoạt thiết bị trên dữ liệu tổng hợp trước. Tạo nhóm MLS cho từng hội thoại, đối chiếu thành viên hiện tại và quyền lịch sử. Sau mốc chuyển, chỉ nhận tin dạng mới. Giữ cơ chế thu hồi quyền, lịch sử theo khoảng thành viên và chống gửi trùng. Phiên bản client cũ cần nâng cấp trước khi gửi.
3. Nếu cần chuyển lịch sử, chỉ cho thiết bị được ủy quyền đọc và mã hóa lại các mục còn quyền truy cập. Giữ ID, người gửi, thời gian, thứ tự, tham chiếu reply và SHA-256 plaintext của tệp khi kiểm tại client. Đối chiếu manifest theo phạm vi từng hội thoại. Lịch sử từng được backend đọc vẫn có dấu vết nguồn legacy, kể cả sau khi mã hóa lại.
4. Giữ snapshot và bản mã cả hai định dạng theo chính sách lưu giữ. Rollback khi lỗi bằng cách dừng gửi mới và khôi phục trạng thái định tuyến đã xác minh. Giữ bản mã mới để đồng bộ lại bằng client tương thích. Cần audit độc lập và nghiệm thu phục hồi khóa, thay đổi thành viên, thiết bị bị thu hồi, offline và backup trước khi phát hành.
