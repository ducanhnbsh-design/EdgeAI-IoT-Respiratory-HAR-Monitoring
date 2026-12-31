# Dữ liệu và phương pháp

## Bộ dữ liệu thống nhất

Đã đối chiếu 799 bản CSV đầu vào, còn 737 bản ghi sau loại 62 bản sao. Danh mục `data/records.csv` ghi đường dẫn, người, hoạt động, vị trí, RRGT, dấu vân tay và lý do cách ly. Hai mục có xung đột siêu dữ liệu được cách ly: một nhóm tệp rỗng có danh tính khác nhau; một bản ghi có hai RRGT khác nhau. Không tự chọn một RRGT để sửa xung đột.

Loại bản sao bằng dữ liệu trùng hoàn toàn hoặc chuỗi cảm biến lượng tử hóa trùng hoàn toàn; kiểm tra tiền tố trùng ít nhất 1.000 mẫu. Không ghép bằng tương quan xấp xỉ. Giữ bản dài nhất theo thứ tự xác định, không dùng sai số dự đoán. RRGT và byte CSV được bảo toàn. Tên Ngoc Anh/NgocAnh được chuẩn hóa về một người. `source_audit.csv` và `duplicate_links.csv` giữ dấu vết đối chiếu.

## Tín hiệu và đặc trưng

Một bản ghi đủ điều kiện đóng góp cửa sổ đầu 60 giây: lưới 50 Hz, median 3 và SOS nhân quả cùng hệ số với RX. Chuỗi gộp 10 Hz có 600 bin, bỏ khởi động lọc trước phân tích. Khoảng thiếu giữ trạng thái, chỉ giữ ngắn theo chính sách gốc; không kéo dài bản ghi ngắn. Cổng chất lượng và cách xử lý thiếu nằm trong `config.json`, `rr_ml/signal.py`, `rr_ml/features60.py`.

36 đặc trưng gồm bốn giá trị phổ/ACF mỗi kênh trên sáu kênh CSI; sáu đặc trưng tổng hợp chất lượng/chuyển động; sáu cờ kênh. Tên người, hoạt động và RRGT không là đầu vào dự đoán. Mẫu gắn lỗi vẫn tham gia nếu đạt cổng cơ bản; không loại theo sai số.

## Huấn luyện và đánh giá

501 bản ghi dùng fit cuối, 480 bản ghi/9 người có danh tính dùng nested LOPO. 21 bản ghi chưa xác định người chỉ tham gia fit cuối. Vòng ngoài giữ trọn một người để kiểm tra. Vòng trong chọn cấu hình bằng MAE trung bình theo người; sau đó fit trên phần train vòng ngoài. Đối chứng là trung vị RRGT của train tương ứng.

Các ứng viên gồm Random Forest/Extra Trees và hồi quy phần dư quanh trung vị ứng viên phổ hợp lệ. Nhánh phần dư dự đoán `RR = median(RR_pho_kenh) + forest(features)`; toàn bộ phần dư được học chỉ từ train. Các ứng viên được cấu hình trước lần đánh giá thống nhất, không chọn theo người đang kiểm tra.

Kết quả OOF: MAE **2.987**, RMSE **4.098 nhịp/phút**; đối chứng MAE **3.367**. Mô hình final chọn `ET64_D7`, 7198 nút, ID `43d7565201aa3a34`. OOF đánh giá quy trình chọn mô hình; mô hình final fit toàn tập chưa có một tập kiểm tra độc lập mới.

Các nhóm tĩnh/động và mọi sai số lớn được giữ. Ngưỡng ±1/2/3/5 bpm, ±5/10/15/20% dùng khảo sát kỹ thuật; không được diễn giải thành tiêu chuẩn chấp nhận y tế. MAPE không phải 100 trừ độ chính xác. Khoảng bootstrap lấy mẫu theo người, 2.000 lần, seed42; số người hạn chế.

## Chu kỳ, pha và hình minh họa

Ví dụ được chọn theo chất lượng lọc/độ phủ, trạng thái lỗi, độ đều chu kỳ và độ nổi phổ; không theo RRGT hoặc sai số. Đây là ví dụ chọn lọc cho phân tích hình thái, không thay thống kê toàn tập. Bảng `thu_tu_chon_tin_hieu.csv` và `CSI_bon_hoat_dong.csv` cho biết file/kênh đã dùng.

Chu kỳ CSI là đáy–đỉnh–đáy đạt quy tắc; `RR_CYCLE=60/T`. Nhãn RRGT cấp file không cung cấp mốc đúng từng nhịp. Pha màu là CSI tăng/giảm. Phổ pha là pha Fourier của chuỗi biên độ, không phải pha IQ hay nhãn hít vào/thở ra. Zero padding không tăng độ phân giải vật lý của bản ghi.

## Nhận dạng hành động

HAR4 mới dùng 50 mẫu ACC gốc theo timestamp, 24 đặc trưng, không nội suy. Chỉ dùng file trong danh sách 501 file RR60, có danh tính, nhãn thuộc NAM/NGOI/DUNG/DI_BO và cửa sổ đạt điều kiện: 456 file, 13.943 cửa sổ, 9 người. Mọi cửa sổ được đối chiếu lại với byte CSV nguồn và đặc trưng tính lại trước khi fit.

Random Forest 64 cây, depth10, leaf4, balanced classes, seed42; cấu hình cố định. Leave-one-person-out tách cả người và file; trọng số nghịch đảo số cửa sổ mỗi file trong train. Accuracy 64,78%, balanced accuracy 65,66%. Ma trận chuẩn hóa theo từng hàng, kèm số lượng thực. Dự đoán sai không bị loại. RRGT và nhãn hoạt động chỉ làm tham chiếu, không được nhập vào vector đặc trưng dự đoán.

Nhãn hoạt động ở cấp file không cung cấp mốc chuyển động đúng theo thời gian. Kết quả trên các người khác nhau còn chênh lệch lớn, chưa xác nhận khả năng chuyển sang MPU, vị trí đeo và bệnh nhân sau đột quỵ. Mô hình này ở outputs/har4, đã xuất vào hai sketch RX ML501 mới; các sketch RX cũ vẫn giữ mô hình cũ. Chẩn đoán header XGBoost/FSM cũ giữ riêng trong reports/diagnostics; không dùng làm phép đánh giá HAR4 mới.

## Phạm vi triển khai

Bốn thư mục Arduino cũ giữ nguyên từng byte so với gói nguồn; danh sách SHA256 trong references/ino_cu_sha256.json. TX_S3_Mini và ESP3_Buzzer_S giữ như bản trước. Bổ sung RX_Waist_ML501 và RX_Phu_S3_MPU_ML501 với trọng số RR/HAR4 mới. TX mới giữ profile phát, giao thức và định kỳ 50 Hz; ESP3 mới xử lý module còi chân S ở GPIO4 và chính sách bốn ngưỡng/ngã đã thống nhất. RX phụ vẫn dùng sketch có sẵn, không thay thuật toán hoặc model ID đang triển khai fdddf8bddc39fc09.

Mô hình RR mới xuất ở models/RR60_Export và được sao chép vào hai sketch RX ML501. Kiểm tra C++ trên máy tính chỉ xác nhận tính nhất quán phần mềm, chưa thay biên dịch/nạp thử và phép đo tham chiếu trên board. Không tuyên bố mô hình đạt độ chính xác tuyệt đối hoặc ngưỡng sai số chấp nhận y tế.
