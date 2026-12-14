# Quyền lưu trữ SecureChat Lite

## Windows và khôi phục ACL

Chạy ở `D:\SecureChat-Lite` bằng đúng danh tính sẽ chạy ứng dụng, hoặc chỉ định SID của danh tính dịch vụ. Dừng riêng SecureChat trước khi áp dụng. Script nhận SID ứng dụng, cấp FullControl cho Administrators và SYSTEM, và cấp Modify cho danh tính ứng dụng. Phạm vi mặc định gồm `data` và `.env` nếu tồn tại. SQLite, WAL, SHM, uploads, `.staging`, backup và thư mục secrets tương lai đặt dưới `data`. Bản sao và khóa tương lai cần thư mục riêng trong cây đó và tài khoản phù hợp.

Script tạo snapshot DACL trong thư mục `.verification/day8` đã có sẵn, từ chối ghi đè snapshot và từ chối reparse point hoặc owner ngoài danh sách. Quản trị viên giữ bản chụp DACL và chỉ chạy rollback trong cửa sổ bảo trì. Giữ service dừng, chạy `-Restore` với đúng manifest, kiểm tra kết quả và khởi động lại ứng dụng. Rollback khôi phục DACL cũ, có thể trả lại quyền rộng đã ghi trong audit. Điều tra tệp mới phát sinh sau snapshot trước khi rollback và chạy lại kiểm tra ACL.

```powershell
New-Item -ItemType Directory -Force .verification/day8 | Out-Null
.\scripts\Set-StorageAcl.ps1 -Snapshot .verification/day8/storage-acl-before.json
.\scripts\Set-StorageAcl.ps1 -Snapshot .verification/day8/storage-acl-before.json -Restore
```

Giữ `.env` có thông tin xác thực ngoài cây nếu thư mục riêng được hệ điều hành quản lý, hoặc dùng đúng `.env` trong root đã gia cố. Tránh đặt một bản backup, tệp cấu hình, tệp WAL/SHM hoặc khóa bên cạnh source trong thư mục chia sẻ. Các thư mục kiểm thử lịch sử chỉ dùng dữ liệu tổng hợp. Quyền của thư mục chứa phía trên project là một phần điều kiện triển khai vì quyền xóa mục con có thể cho phép thay đổi tên một đường dẫn đã bảo vệ.

## Kết quả thực hiện

DACL của `data` và tệp hiện có đã áp dụng theo snapshot `.verification/day8/project-storage-before.json`. `.env` chưa tồn tại, nên đã tạo tệp trống 0 byte và cấp DACL riêng trước khi dùng. Snapshot tương ứng là `.verification/day8/dotenv-before.json`. Rollback DACL được diễn tập trên fixture. Nội dung SQLite mặc định giữ nguyên SHA-256.

ACL dữ liệu kiểm soát truy cập trực tiếp. Tài khoản chạy ứng dụng vẫn thực thi source và dependency trong workspace phát triển. Trước khi dùng dữ liệu thật, đặt bản phát hành, venv và service config trong cây do tài khoản phát hành tin cậy quản lý và xác minh người dùng khác không sửa được code hoặc thư viện sẽ được nạp.

`acl-probe.json` ghi kết quả API Windows `CreateFile` với token bị giới hạn như nhóm Users và quyền admin bị loại. Token đọc/ghi được mẫu dương, bị từ chối mở handle đọc, ghi và xóa trên bảy tệp riêng tư giả, và bị từ chối quyền cần để tạo mục thay thế hoặc xóa mục con ở ranh giới thử. Danh tính chạy ứng dụng mở được các handle đã kiểm tra. Phép thử dùng token kiểm soát trên Windows và dữ liệu giả. Quyền thực tế của các danh tính trên VPS còn chờ nghiệm thu.

## Linux cho VPS tương lai

Chạy Uvicorn bằng `securechat-lite` và đặt `UMask=0077`. Giữ DB, sidecar SQLite, staging, uploads và backup trong cây `/var/lib/securechat-lite` có owner `securechat-lite` và mode `0700` cho thư mục. Tệp dữ liệu riêng dùng `0600`. Cấu hình tại `/etc/securechat-lite` do root sở hữu, cấp nhóm dịch vụ quyền traverse và chỉ đọc tệp cần thiết bằng mode `0640`. Tài liệu release và thư mục static phục vụ NGINX tách riêng khỏi dữ liệu. Với khóa mã hóa tương lai, ưu tiên tùy chọn cấp khóa khi chạy bằng hệ thống credential được kiểm soát, tách quyền truy cập backup và khóa phục hồi. Xác minh quyền hiệu lực bằng danh tính khác trên VPS trước khi đưa dữ liệu thật lên.
