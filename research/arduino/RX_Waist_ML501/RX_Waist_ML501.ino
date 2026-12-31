/* RX MOI: mo hinh RR501 va HAR4 da duoc huan luyen tren may tinh.
 * Board chi SUY LUAN; khong tu hoc bang du lieu dang do.
 * Mo nguyen thu muc sketch de Arduino IDE nhan du cac file .h.
 * RR: 36 dac trung / 60 giay, buoc 1 giay; HAR4: 50 mau / 24 dac trung.
 * NAM/NGOI/DUNG/DI_BO dung RF moi; nhanh NGA/CHAY_BO van la XGBoost/FSM cu.
 * Doc HUONG_DAN_RX_ML501.md truoc khi nap; khong doi truc de ep ket qua.
 */
/*
 * RX chính ESP32 + ADXL345 (SDA21/SCL22): xử lý toàn bộ tại thiết bị.
 * Trình lấy mẫu 50 Hz gom CSI, đọc ACC, giữ dấu thiếu mẫu và mốc thời gian.
 * RR: median chống xung, bộ lọc SOS nhân quả, 36 đặc trưng và mô hình hồi quy.
 * Kết quả đầu tiên sau 60 giây; cửa sổ 60 giây trượt mỗi 1 giây.
 * HAR: thống kê 50 mẫu gia tốc, XGBoost và bộ ổn định trạng thái hiện có.
 * rx_application.h chứa setup/loop và các tác vụ; rx_edge_io.h ghi SD/gửi BLE.
 * rr_model.h là mô hình đang triển khai, giữ nguyên. Huấn luyện Python xuất
 * mô hình phân tích riêng vào models/RR60_Export, không tự thay firmware này.
 */
/* Mo sketch nay trong Arduino IDE. Giu tat ca header trong cung thu muc. */
#include "rx_application.h"
