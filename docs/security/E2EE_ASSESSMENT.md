# Đánh giá E2EE

Day 9 mã hóa cấp ứng dụng. FastAPI giữ quyền giải mã để phục vụ REST, WebSocket và preview. Một backend bị xâm phạm có thể đọc dữ liệu qua quyền đó. TLS/WSS bảo vệ đường truyền khi đã nghiệm thu và mã hóa ổ đĩa bảo vệ dữ liệu khi volume chưa mở. SecureChat Lite chưa triển khai E2EE.

| Lựa chọn | Phù hợp với SecureChat Lite | Điều kiện trước khi chấp nhận |
| --- | --- | --- |
| Thư viện MLS theo RFC 9420, ví dụ OpenMLS | Nhóm và chat 1:1 có thể dùng chung mô hình thiết bị. React/FastAPI có thể tiếp tục làm giao diện và kênh giao nhận, nhưng giao thức sự kiện, danh tính thiết bị, đổi khóa nhóm, lưu state trình duyệt và dữ liệu lịch sử phải thay đổi. | Chọn phiên bản cụ thể, đối chiếu audit và CVE của thư viện cùng binding browser, kiểm chứng vòng đời thiết bị và server giao nhận. [RFC 9420](https://www.rfc-editor.org/rfc/rfc9420.html) · [OpenMLS](https://github.com/openmls/openmls/security) |
| Matrix crypto SDK/vodozemac làm đối chứng | Vodozemac có audit độc lập công khai. Olm/Megolm không tự cung cấp một tích hợp SecureChat hoàn chỉnh. Việc chỉ lấy primitive rồi tự thiết kế quy trình khóa, hoặc đưa Matrix/Synapse vào chỉ vì E2EE, nằm ngoài phương án đề xuất. | Có thể tham khảo UX xác minh và recovery. Audit một thư viện không xác minh ứng dụng dùng nó. [Audit vodozemac](https://matrix.org/blog/2022/05/16/independent-public-audit-of-vodozemac-a-native-rust-reference-implementation-of-matrix-end-to-end-encryption/) |

PoC phải kiểm tra direct chat, nhóm, nhiều thiết bị, xác minh xác thực thiết bị, loại thành viên và thời điểm đổi khóa, tin cũ theo chính sách, thất lạc khóa, lịch sử phục hồi, tệp mã hóa tại client và preview an toàn. Client nắm khóa, server chỉ nhận ciphertext. Recovery giúp người dùng lấy lại khóa mà không tự cấp quyền đọc cho backend. Luồng antivirus ở server cũng cần thay đổi vì ciphertext không thể quét nội dung bằng scanner phía server.

Ước lượng để lập kế hoạch cho một kỹ sư quen miền bài toán là 2–3 tuần làm PoC, khoảng 8–12 tuần để hoàn thiện đồng bộ thiết bị, chat nhóm, tệp, recovery, migration UX và test nghiệm thu, cộng thời gian review độc lập. Biên độ phụ thuộc binding browser và mô hình recovery. Nếu E2EE là yêu cầu cứng, duy trì SC-10 OPEN tới khi tích hợp được review độc lập.
