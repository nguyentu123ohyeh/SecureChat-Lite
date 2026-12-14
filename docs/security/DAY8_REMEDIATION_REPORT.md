# Báo cáo Day 8 · 11/12/2026

Day 8 hoàn tất các sửa đổi đã kiểm chứng được trong workspace. **167 kiểm soát gốc có 147 PASS, 1 FAIL, 10 BLOCKED và 9 NOT TESTED.** Backend 132/132 gồm 123 hồi quy và 9 ca mới. 14/14 ca độc lập cũng pass. [Bằng chứng](SECURITY_RETEST_RESULTS.md)

| Trạng thái | Phát hiện |
| --- | --- |
| FIXED cục bộ | SC-01 ảnh ngoài, SC-02 tăng trưởng SQLite do audit lỗi ẩn danh, SC-06 CSP, SC-09 telemetry auth. |
| PARTIAL | SC-03 ACL đã gia cố, plaintext vẫn OPEN. SC-05 đã gia cố WebSocket trong một worker, stream HTTP được cấp quyền trước có thể tiếp tục. SC-07 hạn chế truy cập bản sao cục bộ, còn xác thực nguồn bundle. |
| OPEN | SC-04 antivirus, SC-08 quota/retention và orphan sau crash, SC-10 E2EE, SC-11 khóa phiên bản Python cho release. |

Đã áp dụng DACL cho dữ liệu workspace, tạo `.env` trống với ACL riêng và diễn tập rollback trên dữ liệu giả. Các quyền tương đương Linux được ghi trong tài liệu. Quyền kiểm thử bị từ chối bằng token Windows bị giới hạn, còn quyền của danh tính dịch vụ thật và tính toàn vẹn của cây mã/thư viện trên máy đích cần xác minh riêng. Hash database mặc định giữ nguyên. Không có migration schema Day 8. [Quyền và rollback](STORAGE_PERMISSIONS.md)

## Tệp và kiểm tra đã chạy

- Backend. `api/admin.py`, `api/admin_audit.py`, `api/auth.py`, `api/groups.py`, `app/main.py`, `services/auth.py`, `services/realtime.py`, `tests/test_remediation.py`.
- Frontend và cấu hình. `src/components/Avatar.tsx`, `vite.config.ts`, `docs/DEPLOYMENT.md`.
- Vận hành và báo cáo. `scripts/Set-StorageAcl.ps1`, bảy tài liệu bảo mật Day 8 và bằng chứng trong `.verification/day8/`. Git có nhánh `main` chưa có commit. Cây nguồn hiện hành được dùng làm baseline.

```powershell
# Trong apps/api
..\..\.venv\Scripts\python.exe -m pytest -q --basetemp ../../.verification/day8/final-backend-tmp --junitxml ../../.verification/day8/backend-final.xml
..\..\.venv\Scripts\python.exe -m pytest -q --basetemp ../../.verification/day8/final-audit-tmp --junitxml ../../.verification/day8/audit-final.xml ../../.verification/security-audit/test_controls.py
..\..\.venv\Scripts\python.exe -m alembic upgrade head
..\..\.venv\Scripts\python.exe -m alembic check

# Trong workspace với dữ liệu test và đường dẫn Alembic đã chuyển sang bản sao
npm.cmd --prefix apps/web run build -- --outDir ../../.verification/day8/dist --emptyOutDir
node .verification/day8/browser.cjs
.\.verification\day8\test-acl.ps1
.\.venv\Scripts\python.exe .verification/day8/summarize.py
```

Các lệnh Alembic ở trên đã chạy khi cấu hình trỏ vào bản sao cách ly. Các kiểm tra bổ sung gồm `PRAGMA integrity_check`, `PRAGMA foreign_key_check`, `npm audit`, `pip_audit`, kiểm DACL Windows, và CLI `app.backup create/restore` trong kịch bản browser. Lỗi proxy ngắn trong lúc restart backend là bước của kịch bản reconnect.

## Quay lui và các điều kiện còn chờ

- Khôi phục DACL theo đúng snapshot nếu cần. Hai snapshot Day 8 tách riêng `data` và `.env`. Bảo quản snapshot khỏi truy cập ghi không được phép. [Rollback ACL](STORAGE_PERMISSIONS.md)
- Rollback code bằng bản phát hành đã lưu của dự án, đồng bộ backend, bundle frontend và mẫu header. Không cần downgrade Alembic cho Day 8. Đảm bảo môi trường thử không còn listener sau khi đối soát.
- NGINX và HTTPS/WSS thật, quyền Linux, tải thực tế, điện thoại thật, scanner và chấp nhận rủi ro staging có dữ liệu thật vẫn chờ. Plaintext chưa được xử lý dứt điểm. [Thiết kế mã hóa](DATA_ENCRYPTION_PLAN.md) · [Kế hoạch Day 9](DAY9_IMPLEMENTATION_PLAN.md)
