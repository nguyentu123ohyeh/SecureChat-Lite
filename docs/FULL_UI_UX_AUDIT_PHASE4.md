# Phase 4 · Kiểm kê UI/UX SecureChat Lite

Phạm vi theo source và luồng ảnh. Các mục được đo bằng trình duyệt có ghi riêng. Kiểm kê tĩnh không được tính thành nghiệm thu hình ảnh hay thiết bị thật.

| Mức | Màn hình hoặc component | Phát hiện và xử lý |
| --- | --- | --- |
| P0 | Emoji Picker | Mở panel làm tràn chiều ngang. Sửa bằng portal và kẹp theo visual viewport. Đo trước/sau sidebar, timeline và composer |
| P0 | Forward Dialog | Checkbox hưởng CSS input và chiếm nửa hàng. Hàng chọn dùng chỉ báo 20 px, avatar và tên sát nhau, confirm ở footer. Mobile dùng bottom sheet |
| P1 | Đăng nhập, phiên hết hạn | Bổ sung checkbox giữ phiên. Audit riêng lỗi xác thực/rate limit và thông báo phiên hiện có |
| P1 | Thiết bị mới, OTP, Recovery | Ba luồng dùng chung form, thông báo và dialog. OTP/challenge có lỗi riêng. Phần Passkey chờ domain |
| P1 | Khóa ứng dụng, màn khóa, đổi mật khẩu | Tách vỏ màn khóa, ẩn DOM chat khi khóa. Đổi mật khẩu tái sử dụng dialog hiện có. Cần thử bàn phím/Push thiết bị thật |
| P2 | Danh sách hội thoại, nhóm, chat riêng, Saved, archive | Audit bố cục ba vùng và đường cuộn thư mục. Giữ bố cục Phase 3.2. Dùng avatar phiên bản mới và focus theo nguồn tương tác |
| P2 | Timeline, composer, reply, forward preview, mention, pin, recall, edit | Giữ nghiệp vụ. Đã chạy hồi quy Chrome. Menu gợi ý mention nằm trong chiều ngang composer, có cuộn danh sách. Kiểm tra thật với mobile keyboard còn chờ |
| P2 | Upload, download, attachment menu, PDF/ảnh | Mục tải và preview dùng container riêng, có giới hạn chiều rộng canvas. Giữ CSS đã hoạt động và chạy hồi quy tệp. Các định dạng có giới hạn theo nghiệp vụ hiện tại |
| P2 | Menu chuột phải, nhấn giữ, Add to Folder, submenu | Đo theo dialog neo vào hàng có collision handling. Hồi quy danh mục, viewport, bàn phím và trải nghiệm mobile mô phỏng |
| P2 | Drawer tài khoản, thông báo, cài đặt, menu quản trị | Drawer cuộn trong panel cố định. Dùng lại token sáng/tối và biểu tượng. Có thêm Device, Lock, Profile, Authenticator |
| P1 | Tạo nhóm, thêm/bỏ thành viên, đổi quyền, chuyển chủ | Picker nhóm dùng chung hàng chọn. Các thao tác quyền giữ nút xác nhận hiện có. Khoảng cách và tên dài rà soát trong dialog |
| P2 | Tạo/đổi tên/thêm vào thư mục, chọn nhiều hội thoại | Audit native checkbox và hàng chọn. Sửa CSS global để checkbox/radio/range/file không nhận kích thước text input |
| P1 | Profile, nhóm và phòng ban, crop/zoom, xem ảnh | Canvas vuông, preview trong giới hạn dialog. Backend kiểm tra định dạng và quyền. Giao diện giữ token Surface/Accent hiện có |
| P2 | Tìm kiếm nâng cao, notification menu, pinned preview | Trường lọc có wrap; preview dài có ellipsis. Hồi quy tìm kiếm, điều hướng tin ghim và tùy chọn push ở lab |
| P2 | Xác nhận, tooltip, date filter, image viewer | Giữ dialog chung và tooltip title. Date filter dùng control trình duyệt. Rà soát sizing container và chiều cao dialog |
| P2 | Admin danh sách, tạo/sửa, khóa/mở, reset, thu hồi, phòng ban, thành viên và vai trò | Bảng Admin giữ cuộn trong vùng kết quả. Dialog tránh nới checkbox toàn hàng. Admin lab và Member staging là hai nguồn bằng chứng riêng |
| P2 | Loading, empty, error, offline, reconnect, access denied, pending, success, validation | Giữ role/status/alert theo component. Các luồng hồi quy chứng minh một phần trạng thái. Visual toàn bộ từng lỗi kết hợp chưa nghiệm thu |
| P2 | Responsive 320–1920, sidebar gọn, group panel, zoom | Có đo 8 viewport, sáng/tối, viewport CSS tương ứng 80–150%, không đánh đồng với kiểm tra zoom hệ điều hành. PWA và bàn phím trên bản cài thiết bị thật còn chờ |

## Thành phần dùng chung

- Dùng lại token typography, surface, accent, text-secondary, border và focus hiện có.
- `GroupDialog` giữ modal native, focus và Escape. Bottom sheet Forward dùng visual viewport.
- `SelectionRow` dùng chung trong Forward, tạo nhóm và chọn thành viên. Dùng `Avatar`, `AvatarCrop` và native checkbox/radio đã chuẩn hóa trong màn hình tương ứng. Menu folder giữ quyền, cấu trúc và thao tác Phase 3.2.
- Checkbox, focus, selected, disabled và hover được kiểm tra bằng kích thước, quyền ARIA hoặc lựa chọn trên hành động thật. Không áp một redesign lên màn hình chat được duyệt.

## Ảnh trước và sau

| Màn hình | Desktop trước / sau | Mobile trước / sau |
| --- | --- | --- |
| Emoji Picker | [Trước](../.verification/phase4/staging-before-emoji-1366.png) / [Sau](../.verification/phase4/staging-after-emoji-1366.png) | [Trước](../.verification/phase4/staging-before-emoji-390.png) / [Sau](../.verification/phase4/staging-after-emoji-390.png) |
| Forward | [Trước](../.verification/phase4/staging-before-forward-1366.png) / [Sau](../.verification/phase4/staging-after-forward-1366.png) | [Trước](../.verification/phase4/staging-before-forward-390.png) / [Sau](../.verification/phase4/staging-after-forward-390.png) |

Ảnh kèm theo. [Profile staging](../.verification/phase4/staging-profile.png) · [Thiết bị staging](../.verification/phase4/staging-devices.png) · [Group Settings staging](../.verification/phase4/staging-group-settings.png) · [Khóa PIN lab](../.verification/phase4/layout/candidate-chrome-locked.png) · [Forward tối lab](../.verification/phase4/layout/candidate-chrome-forward.png).

| Đo trên staging | Trước | Sau |
| --- | --- | --- |
| `scrollWidth` khi mở picker, viewport 1366 | 1522 px | 1366 px |
| Mép phải picker, viewport 390 | x=534 px | x=336 px |
| Timeline và composer, desktop | 1042 / 1020 px | 1042 / 1020 px |
| Timeline và composer, mobile | 390 / 374 px | 390 / 374 px |
| Vùng chọn Forward, desktop | khoảng 202 × 42 px | 20 × 20 px |
| Vùng chọn Forward, mobile | khoảng 150 × 42 px | 20 × 20 px |

Frontend staging `5694f35`, backend `6097bf1`. Các ảnh là môi trường tổng hợp hoặc tài khoản UAT và được giữ cục bộ. Ca ngoài phạm vi ảnh/bằng chứng như mọi trạng thái lỗi, zoom hệ điều hành, danh sách ở mọi tổ hợp dialog và bàn phím thật vẫn cần UAT.

Checklist dùng chung với [báo cáo nghiệm thu Phase 4](ACCOUNT_DEVICE_PROFILE_UI_STABILITY_PHASE4_REPORT.md).
