# SecureChat Lite · Day 16

Phạm vi là staging và dữ liệu kiểm thử tổng hợp. Baseline là Day 15, commit 81cd901.

## Đối chiếu 64 ca Day 15

Đã đọc **SecureChat_Day15_Checklist_RutGon.pdf** ngày 15/12/2026. Có 39 PASS, 8 FAIL nếu tính cả hai ca có kết quả hỗn hợp, 17 NOT TESTED. Các ca 27, 28, 33, 36 và 39 được đánh PASS trong PDF nhưng có ghi chú bất cập và được đưa vào Day 16. Báo cáo và checklist dùng số thứ tự 01–64 của PDF Day 15. Mã Day 12 ghi riêng khi PDF có tham chiếu.

| Mã Day 15 | Ghi nhận và xử lý |
| --- | --- |
| 01 | Chrome và Edge có thể lưu cookie phiên khi khôi phục phiên. Thêm hạn bất hoạt 20 phút ở máy chủ, gia hạn khi có thao tác thật và giới hạn bởi thời hạn phiên tuyệt đối. F5 vẫn dùng phiên còn hạn. |
| 02–07 | Emoji, reply, forward, edit, xóa riêng, thu hồi, ngày giờ thuộc hồi quy hiện có. |
| 08–11 | Sửa đường dẫn ảnh đại diện được ủy quyền. Giữ nguyên byte gốc của ảnh đính kèm. Giữ luồng MP4 và hủy truyền. PDF ghi upload ảnh 4,7 MB khoảng 8–9 giây và download khoảng 2–3 giây trên thiết bị người thử. |
| 12–15 | Hồi quy mất mạng và chuyển tiếp lô. Cải thiện menu chuột phải, nhấn giữ và gợi ý mention cảm ứng. |
| 16–22 | Giữ mention theo ID, dấu nhắc, @all, quyền gợi ý và các sự kiện thành viên. |
| 23–26 | Đổi ảnh đồng bộ và ghi sự kiện trong lịch sử. Luồng đổi tên, ghim, rời và trở lại nhóm vẫn dùng quyền theo thời kỳ thành viên. |
| 27–32 | Đồng bộ danh sách ghim, có biểu tượng trên tin gốc, tô sáng vị trí, nút nổi về cuối và gỡ trực tiếp theo quyền. Không mở lịch sử phát sinh khi người xem ngoài nhóm. |
| 33–38 | Tô sáng kết quả và tin gốc. Giữ bộ lọc người gửi, ngày, loại, đa ngôn ngữ và quyền tìm sau sửa/thu hồi. |
| 39–46 | Kho có tab ảnh, video, tài liệu, đường dẫn và ghim. Xem TXT/PDF, tải file qua API được ủy quyền, hướng dẫn Saved Messages khi trống. Typing qua WSS, online chat riêng chỉ khi bên kia tự nguyện chia sẻ, giữ xác nhận đã đọc. |
| 47–52 | Quy trình cài iPhone ở Day 15 đạt theo PDF. Day 16 thêm tính chiều cao và độ dịch từ visual viewport, xử lý quay lại ứng dụng, giữ bản nháp và giảm tạo kết nối trùng. Cần chạy lại trên thiết bị thật. |
| 53–60 | Tách lỗi cấp quyền và lỗi kết nối dịch vụ push, gọi đăng ký trong thao tác của người dùng. Có âm báo khi đang mở theo tùy chọn và bỏ qua hội thoại tắt tiếng. Deep link kiểm tra quyền ở backend. Cache vẫn chỉ chứa tệp tĩnh. |
| 61–64 | Kiểm thử kỹ thuật URL quản trị, URL tải ngoài nhóm, quyền tin qua tìm kiếm/ghim/đường dẫn trực tiếp và loại người đã mất quyền khỏi người nhận. |

## Thay đổi kỹ thuật

- Avatar Day 15 bỏ qua toàn bộ URL ảnh qua API. Day 16 cho phép đúng đường dẫn avatar cùng origin theo định dạng UUID và tham số phiên bản. Ảnh đầu vào từ trình duyệt có thể được thu nhỏ trước upload khi vượt giới hạn hoặc khi cần đổi định dạng.
- Visual viewport được theo dõi cả chiều cao và độ dịch khi trường nhập có tiêu điểm. Phần này cần nghiệm thu với bàn phím hệ điều hành trên iPhone/Android. [MDN về VisualViewport](https://developer.mozilla.org/en-US/docs/Web/API/VisualViewport).
- Tải ghim theo truy vấn có quyền theo lô. Lịch sử và hội thoại gom metadata hệ thống/mention, loại trừ tin hệ thống khỏi giới hạn gửi thủ công. Frontend gộp yêu cầu làm mới hội thoại, xử lý một lần tải nội dung mention, giữ một socket và tải thêm khi cuộn lên. Ảnh dùng lazy decode. PDF và worker được tải riêng khi mở xem trước.
- PDF.js chạy worker cùng origin, chỉ dựng canvas và tải PDF qua luồng kiểm tra quyền cùng SHA-256. Giới hạn xem trước 12 MiB. Word và Excel vẫn tải bản gốc. Phương án sau này là bộ dựng ngoại tuyến hoặc sandbox nội bộ không có mạng, vô hiệu hóa tài nguyên ngoài và macro, với giới hạn CPU, RAM và thời gian. [Mozilla PDF.js](https://mozilla.github.io/pdf.js/).
- Tệp Linux trong gói phát hành được chuẩn hóa LF trước khi tính checksum. Nhật ký timer Day 15 ghi nhận shell thoát lỗi do ký tự CRLF trong script đo tài nguyên.

## Kết quả nghiệm thu

| Hạng mục | Trạng thái | Bằng chứng |
| --- | --- | --- |
| API local | PASS | 175/175 pytest. Bổ sung ca hết hạn phiên bên máy chủ và ba ghim đồng bộ theo quyền. |
| Chrome và Edge local | PASS | Hồi quy Day 13–15. Ca Day 16 có ba ghim, bỏ ghim khi máy kia offline, mở lại bằng reload, menu chuột phải và nhấn giữ giả lập, chọn mention bằng chạm, visual viewport giả lập, avatar, kho và PDF canvas. |
| Staging | PASS | Chrome, Edge và engine WebKit trên Windows mở nhóm thật qua HTTPS và chạy luồng ba ghim, reconnect, cảm ứng giả lập, avatar và PDF. PDF được dựng bằng canvas và xác nhận dữ liệu pixel mẫu. Tài nguyên công khai khớp gói build. |
| Quyền, PWA và phiên | PASS | Cả ba tài khoản test trong DPAPI đăng nhập được với mật khẩu cũ. API quản trị từ chối Member. File, ghim, tìm kiếm và URL tin từ chối truy cập sau khi bị xóa khỏi nhóm. Sau logout, /api/auth/me trả 401 và cache PWA chỉ còn tài nguyên tĩnh. |
| Phiên khi khôi phục trình duyệt | PASS chính sách bất hoạt | Máy chủ hết hạn sau 20 phút bất hoạt và giới hạn thời hạn tuyệt đối. Kiểm thử thời gian tiến nhanh xác nhận F5/GET tài khoản khi còn phiên và 401 sau hạn, kể cả gọi gia hạn. Chrome/Edge có thể khôi phục phiên vẫn còn hạn khi mở lại ngay. |
| PWA và âm thanh | PASS mô phỏng | Chrome staging hiển thị thông báo chung cho tin mới, mention, mời nhóm và ghim từ sự kiện push mô phỏng, lưu mã hội thoại và tin. Thử âm foreground bằng Web Audio trên Chrome, tắt tiếng hội thoại chặn âm tiếp theo. Đổi asset/worker thật từ Day 15 sang Day 16 trên localhost đạt và dọn cache cũ. |
| Web Push thật | BLOCKED | Chrome headless trên staging vẫn trả AbortError khi đăng ký push thật sau khi chuyển đăng ký về thao tác trực tiếp của người dùng. Chưa có bằng chứng nhận từ nhà cung cấp, mở từ màn hình khóa hoặc âm thanh hệ điều hành. |
| Thiết bị thật | NOT TESTED | Safari trên iPhone, iPhone PWA và Chrome Android chưa chạy trên thiết bị thật. WebKit Windows là phép đo bổ sung. Bàn phím OS, xoay máy, nền/khóa và mạng di động vẫn cần kiểm tra. |
| Tác vụ kỹ thuật ngoài checklist người dùng | PASS có giới hạn | TC71 thành công ở kiểm thử mã hóa và độ toàn vẹn restore. TC81 ClamAV nhận mẫu sạch và từ chối mẫu EICAR qua socket dịch vụ. TC82 journal không có ba mật khẩu kiểm thử hoặc chuỗi tin lấy mẫu. TC89 unit được enable, không reboot ở Day 16. TC90 timer backup có lịch và đã kích hoạt. TC92 tài nguyên hoạt động sau sửa gói và nhánh cảnh báo đã chạy với ngưỡng mô phỏng. [Mẫu kiểm thử chính thức EICAR](https://www.eicar.org/download-anti-malware-testfile/). |

## Hiệu suất

Hai lượt đo dùng cùng tài khoản và cùng hội thoại trên Windows đến staging, với 17 hội thoại và 7 tin trong trang lịch sử. Mỗi số đo API dùng trung vị của 15 yêu cầu.

| Chỉ số | Day 15 | Day 16 |
| --- | ---: | ---: |
| API danh sách hội thoại, trung vị | 236,0 ms | 222,5 ms |
| API lịch sử nhóm, trung vị | 188,3 ms | 178,1 ms |
| Một lần mở khung chat sau đăng nhập | 179 ms | 247 ms |
| Yêu cầu khi mở nhóm trong cửa sổ đo | 7 | 8, gồm 1 yêu cầu hoạt động phiên |
| Socket mở đồng thời trong cửa sổ đo | 1 | 1 |

Số đo API giảm khoảng 5–6%. Lần đo mở giao diện biến động theo hướng chậm hơn và chưa chứng minh cải thiện độ trễ đầu cuối. Upload API mẫu PNG 4.694.949 byte mất 12,09 giây, tải về 0,70 giây và giữ đúng SHA-256. Nhật ký máy chủ tách 11,52 giây nhận body, 1 ms xác thực định dạng, 330 ms quét và 35 ms lưu. Số đo upload này không cùng thiết bị và đường truyền với ghi chú 8–9 giây trong PDF Day 15.

Chrome staging thực hiện 18 chu kỳ offline/reconnect, giữ bản nháp và về đúng một WSS đang mở sau từng chu kỳ. JS heap sau thu gom rác lần lượt khoảng 3,89 / 4,16 / 4,22 / 4,25 MB từ đầu đến sau mỗi sáu chu kỳ. Phép thử ngắn cho thấy mức tăng giảm dần, chưa đủ để kết luận về rò rỉ bộ nhớ dài hạn.

## Staging, backup và rollback

- [Staging](https://151.246.214.55/) chạy commit **dc20ded**. Release **/opt/securechat-lite/releases/day16-4b7bbfd1703f**. SHA-256 của archive **4b7bbfd1703f9f4c87255797729ed199b0c7c42bc32c2dba4f2a55d2a601e4ed**.
- Snapshot mã hóa **snapshot-20261215T080650Z** được tạo lúc **15:06:50 UTC+7**, phục hồi sang thư mục riêng trước khi chuyển. Schema **0010_advanced_messaging** vẫn phù hợp. SQLite integrity và foreign keys đạt.
- Đối chiếu từng hàng giữ **29 tài khoản, 22 hội thoại, 70 bản ghi thành viên, 315 tin, 55 tệp**, cùng lịch sử hoạt động, mention, ghim, tùy chọn và Saved Messages cũ. SHA-256 của toàn bộ 55 tệp mã hóa trước và sau khớp.
- Hồ sơ rollback tại **/root/securechat-day16.V2D7uXIA**. Release Day 15 và dữ liệu nguồn được giữ. Đã xác minh restore và chuẩn bị đường rollback, chưa chuyển staging ngược. Day 16 chỉ tạo thêm dữ liệu thử cho các ca nghiệm thu.
- Timer kiểm tra tài nguyên tự chạy lúc **15:15:03 UTC+7** sau triển khai và thoát mã 0. Kiểm thử riêng với ngưỡng cảnh báo thấp kích hoạt thông báo mà không cần lấp đầy đĩa.
- DPAPI vẫn dùng được cho **test01**, **test02**, **admin01**. Restore thu hồi các phiên trước triển khai. Không đổi mật khẩu.

**GO staging cho kiểm thử thực tế. NO-GO production.** Cần nghiệm thu thông báo thật, bàn phím iPhone/Android, chuyển nền/khóa máy và đo lại độ trễ giao diện trên cùng thiết bị/mạng. Xem trước Word/Excel vẫn ở mức thiết kế. Web Push iOS cần ứng dụng đã thêm vào màn hình chính và thao tác bật từ người dùng. [WebKit về Web Push trên iOS và iPadOS](https://webkit.org/blog/13878/).
