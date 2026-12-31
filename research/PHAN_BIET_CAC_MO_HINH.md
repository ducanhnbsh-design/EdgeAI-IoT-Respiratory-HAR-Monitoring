# Các mô hình và nguồn kết quả

| Nhánh | Mô hình | Dùng trong sketch |
|---|---|---|
| RR501 | ExtraTreesRegressor 64 cây, ID 43d7565201aa3a34 | Hai thư mục RX có hậu tố ML501 |
| HAR4 | RandomForestClassifier 64 cây, ID e5fec74372a1e02b | NAM/NGOI/DUNG/DI_BO trong hai RX ML501 |
| Ngã và chạy bộ cũ | XGBoost/FSM được giữ từ firmware trước | Chỉ nhánh sự kiện trong RX ML501, có cờ bật/tắt |
| RR cũ | ID fdddf8bddc39fc09 | RX_Waist và RX_Phu_S3_MPU không có hậu tố ML501 |

Biểu đồ RR sử dụng 480 dự đoán OOF tách người; mô hình cuối được fit từ 501 file. Biểu đồ HAR4 sử dụng 13.943 dự đoán OOF thuộc 456 file, không sử dụng nhánh ngã cũ làm nhãn thật. Model final dùng để nạp RX có thể khớp tập học tốt hơn OOF; độ khớp đó không thay phép đánh giá ngoài mẫu.

Code .ino thực hiện thu dữ liệu, trích đặc trưng và suy luận bằng trọng số đã học. Huấn luyện được thực hiện bằng Python trên máy tính, không diễn ra trên ESP32.

ESP3_Buzzer_S_ML501 đọc RR/HAR model ID qua BLE; khác ESP3 cũ có ID cố định. Khi metadata không khớp session hoặc là bản tin history, không gán ID hiện tại cho dữ liệu đó.
