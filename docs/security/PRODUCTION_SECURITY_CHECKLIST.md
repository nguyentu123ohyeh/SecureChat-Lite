# Checklist bảo mật trước khi mở môi trường thật

Các bằng chứng cục bộ dưới đây chỉ áp dụng cho snapshot đã audit. Các mục hạ tầng thật đang chờ xác minh. Đối chiếu [hướng dẫn triển khai](../DEPLOYMENT.md) và [kế hoạch khắc phục](REMEDIATION_PLAN.md).

**Day 10.** Local GO, staging dữ liệu giả CONDITIONAL GO, hai mức dữ liệu thật NO-GO. Kiểm soát N03 phát hiện orphan mã hóa sau khi dừng tiến trình. Xác minh quy trình inventory, quota, retention và ký duyệt xử lý trước khi tiếp nhận dữ liệu thật. [Kết luận](DAY10_FINAL_SECURITY_AUDIT.md) · [Kế hoạch Day 11](../DAY11_VPS_DEPLOYMENT_PLAN.md)

## Source và artifact

- [x] 151 backend gồm 138 baseline và 13 Day 10 pass, 14 ca độc lập pass. TypeScript và production build pass.
- [x] Kiểm tra cookie production, Origin, CORS và debug/OpenAPI qua transport cách ly.
- [x] Quét advisory cho dependency npm và 44 gói Python đã cài. Đối chiếu lockfile npm và kiểm tra marker secret trên source/bundle.
- [ ] Chốt artifact được phép phát hành, kiểm tra Python resolve ở nền tảng đích và quét lại trước khi thay thế artifact.
- [ ] Cấu hình CSP cho SPA, giới hạn nguồn ảnh và kiểm thử đúng cách hiển thị, tải tệp và realtime ở origin đích.

## Hạ tầng, xác thực và realtime

- [ ] Xác nhận host/SSH, quyền tối thiểu và kiểm kê chỉ đọc. Giữ nguyên dịch vụ khác và dùng user, thư mục, venv, systemd service riêng.
- [ ] Uvicorn chạy một worker và bind loopback. Provider DB và kho upload nằm ngoài webroot. Không mở cổng database.
- [ ] Production startup kiểm tệp SQLite có schema `0007_attachment_scans`, keyring data và dữ liệu đã chuyển đổi. Luồng backup riêng dùng khóa backup và diễn tập recovery trước khi vận hành.
- [ ] TLS hợp lệ cho hostname/IP đã cấp, chuỗi chứng chỉ đầy đủ, tự gia hạn và giữ kiểm tra chứng chỉ trên máy thật.
- [ ] Proxy chỉ tin upstream đã chỉ định, ghi đè nguồn IP từ client, đặt giới hạn body, đọc request, kết nối và lưu lượng login/audit.
- [ ] Chrome/Edge và điện thoại thật kiểm tra HTTPS, `101` qua WSS, reconnect sau restart, cookie và phản hồi sau thu hồi. Ghi kèm host, release, ngày và người chứng kiến.
- [ ] Xác minh log, cảnh báo và retention. Không đưa body nhạy cảm, cookie, token hoặc bí mật vào log hoặc chứng cứ.

## Dữ liệu và vận hành

- [x] `integrity_check`, khóa ngoại, backup/restore và thu hồi phiên trong bản phục hồi pass trên dữ liệu thử.
- [ ] Kiểm tra ACL DB, uploads, cấu hình và backup trên đích. Bật mã hóa phù hợp và kiểm tra khả năng phục hồi bằng quyền hạn dự kiến.
- [ ] Xác thực nguồn bundle, đặt quota, retention và đồng bộ lịch sao lưu. Lưu bản sao mã hóa ngoài máy và diễn tập restore trong môi trường cách ly.
- [x] Adapter scanner đã kiểm bằng mock về pending, clean, reject, lỗi và chặn tệp cũ khi required.
- [ ] Quy định scanner hoặc biện pháp hạn chế đã phê duyệt. Đo tài nguyên ClamAV, kiểm Unix socket và hành vi khi daemon thật dừng.
- [ ] Chốt yêu cầu E2EE và chính sách antivirus khi sử dụng dữ liệu thật. Day 10 có mã hóa máy chủ và scanner tùy chọn chưa chạy với daemon thật.
- [ ] Sau khi các kiểm soát và hạ tầng đã được xác minh, ghi riêng kết luận staging và production trong biên bản nghiệm thu.
