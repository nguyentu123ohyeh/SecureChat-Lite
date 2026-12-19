# Day 20 · Hiệu suất

| Lượt Day 19 trên staging | p50 | p95 | p99 |
| --- | ---: | ---: | ---: |
| 1 | 165,0 ms | 306,8 ms | 368,5 ms |
| 2 | 135,2 ms | 193,7 ms | 319,6 ms |
| 3 | 144,2 ms | 167,6 ms | 238,8 ms |

Fixture Day 19 đo 87 truy vấn cho trang 40 reply. Day 20 gom lấy bản xem trước, vẫn kiểm hội thoại, trạng thái ẩn/thu hồi và thời gian thành viên. Regression với 40 reply xác nhận tối đa 8 truy vấn. Trang thường giữ tối đa 7. Index lịch sử và phân trang theo thời gian/ID không đổi. API và UI giữ giao diện sẵn có.

Từ phép đo Day 19, cùng yêu cầu lịch sử đạt p95 7,88 ms qua loopback backend, 10,30 ms qua NGINX loopback và 64,08 ms qua HTTPS từ Windows. Có chi phí phía mạng và xếp hàng trước khi gửi request. Các số đo này chưa quy được nguyên nhân từng mẫu chậm. E2EE phía client và chi phí giải mã MLS chưa đo vì chưa có ứng viên ứng dụng chạy được.

## Đo nghiệm thu

**FAIL trên staging hiện hành, NOT TESTED trên candidate staging.** Trình duyệt Chrome mở lại trang, cùng nhóm tổng hợp và viewport 390×844, 3 mẫu làm nóng, 20 mẫu có đủ số đo mỗi lượt. Không trộn đo Windows loopback với HTTPS staging.

| Lượt 19/12 | UI p50 | UI p95 | UI p99 | Lịch sử p95 | Cổng p95 < 179 ms |
| --- | ---: | ---: | ---: | ---: | --- |
| 1 | 140,6 | 356,7 | 544,3 | 339,3 | FAIL |
| 2 | 134,1 | 190,0 | 202,4 | 170,4 | FAIL |
| 3 | 135,0 | 210,9 | 363,1 | 189,0 | FAIL |
| 4 | 134,5 | 201,7 | 213,7 | 183,2 | FAIL |
| 5 | 136,8 | 164,7 | 188,4 | 146,1 | PASS |

Đơn vị ms. Staging thương lượng TLS 1.3 và ALPN HTTP/1.1 khi client đề nghị cả HTTP/2. Service worker bỏ qua đường `/api/`. Phân rã browser thể hiện đuôi trước khi gửi request và chờ bản tin đầu dài hơn tải response body. Việc staging dùng HTTP/1.1 là một yếu tố cần đo đối chứng, chưa đủ kết luận nguyên nhân duy nhất. Candidate tối ưu query đã kiểm trong lab, các lượt staging chỉ phản ánh release đang phục vụ. [Số liệu từng lượt và từng pha](evidence/day20/staging-performance.json).

Lượt chẩn đoán riêng xác nhận browser dùng HTTP/1.1. P95 mở hội thoại 367,7 ms, chờ response đầu của history 320,3 ms, trước khi gửi history sau khi đã kết nối 88,5 ms, thiết lập TCP/TLS 49,1 ms và nhận body 1,1 ms. Các phân vị có thể rơi vào mẫu khác nhau. Điều này tách được điểm chờ khỏi thời gian render và tải body, nhưng không tách được proxy/backend khỏi RTT trong các mẫu chậm. Việc thử HTTP/2 trên cấu hình NGINX cách ly và đo lại frontend từ cùng mạng vẫn mở.

Đã xác minh cấu hình HTTP/2 trên NGINX 1.28.3 cách ly, TLS được xác thực bằng chứng chỉ dành riêng cho phép thử. Health trả HTTP/2 200 và WSS ẩn danh vẫn từ chối qua HTTP/1.1 403. Đã thêm cấu hình ứng viên trong template. NGINX đang phục vụ staging chưa được áp template, nên cổng p95 vẫn FAIL. [Cấu hình HTTP/2](https://nginx.org/en/docs/http/ngx_http_v2_module.html) · [WebSocket qua NGINX](https://nginx.org/en/docs/http/websocket.html)
