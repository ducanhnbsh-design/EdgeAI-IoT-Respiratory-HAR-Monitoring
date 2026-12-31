# Hệ thống IoT giám sát nhịp thở và vận động tại biên

Dự án nghiên cứu thuộc Đại học Phenikaa (11/2026), xây dựng hệ thống đeo trên cơ thể nhằm theo dõi nhịp thở và các hoạt động cơ bản trong bối cảnh phục hồi chức năng tại nhà.

## Kiến trúc và năng lực kỹ thuật

TX đặt ở vai phát lưu lượng Wi-Fi UDP ở tần số danh định 50 Hz. RX ở eo thu CSI cùng gia tốc, xử lý tín hiệu và suy luận mô hình trên ESP32-S3. Kết quả chuyển sang Gateway qua BLE, sau đó xuất bản MQTT. Máy tính tổng hợp dữ liệu nhịp tim từ Mi Band 5 hoặc MQTT, thực hiện đánh giá theo ngưỡng và chất lượng tín hiệu, ghi SQLite và cập nhật giao diện cục bộ. Qwen qua Ollama được dùng để tổng hợp nhận xét 5 phút, không thay thế mô hình nhịp thở hay phân loại hoạt động.

![Kiến trúc hệ thống](figures/system_architecture.png)

## Kết quả nghiên cứu

| Chỉ số | Kết quả ngoại tuyến trong tài liệu cung cấp |
|---|---:|
| RR: MAE (480 tệp, 9 người) | 2,987 nhịp/phút |
| RR: RMSE | 4,098 nhịp/phút |
| HAR4: độ chính xác (13.943 cửa sổ, 9 người) | 64,78% |
| HAR4: độ chính xác cân bằng | 65,66% |

Hai mô hình được đánh giá bằng cách tách theo người. Tài liệu ghi nhận biên dịch thành công hai firmware RX ML501 và đối chiếu suy luận C++ với Python. Các kết quả này không phải kết quả thử nghiệm lâm sàng hoặc phép đo mới trên phần cứng. Sai số khi đi bộ (MAE 5,246 nhịp/phút) vẫn là hạn chế đáng chú ý.

![Ma trận nhầm lẫn HAR4](../results/figures/ma_tran_HAR_4_hanh_dong.png)

## Tìm hiểu mã nguồn

- [Mã firmware và mô hình](../research/arduino/)
- [Thuật toán và notebook](../research/)
- [Ứng dụng EdgeAI và giao diện web cục bộ](../edge-ai/)
- [Thiết kế phần cứng](../hardware/)
- [Kết quả và chứng cứ kiểm thử](../results/)

Mô hình HAR4 chỉ nhận dạng nằm, ngồi, đứng và đi bộ; nhánh ngã/chạy cũ và firmware chín hoạt động cung cấp riêng không có cùng phạm vi đánh giá. Bản đóng gói không chứa dữ liệu sức khỏe thô hoặc mã triển khai Firebase/Node.js chưa được cung cấp. Đây là nguyên mẫu nghiên cứu, không phải thiết bị y tế.
