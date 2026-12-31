/* RX MOI: mo hinh RR501 va HAR4 da duoc huan luyen tren may tinh.
 * Board chi SUY LUAN; khong tu hoc bang du lieu dang do.
 * Mo nguyen thu muc sketch de Arduino IDE nhan du cac file .h.
 * RR: 36 dac trung / 60 giay, buoc 1 giay; HAR4: 50 mau / 24 dac trung.
 * NAM/NGOI/DUNG/DI_BO dung RF moi; nhanh NGA/CHAY_BO van la XGBoost/FSM cu.
 * Doc HUONG_DAN_RX_ML501.md truoc khi nap; khong doi truc de ep ket qua.
 */
/*
 * RX dự phòng ESP32-S3 + MPU6500/9250. Mở nguyên thư mục sketch này trong IDE.
 * backup_board.h: I2C SDA8/SCL9; SD SCK4/MISO7/MOSI6/CS5, 500 kHz.
 * mpu_accel.h: dò WHO_AM_I, đặt ±4g/100 Hz, chỉ đọc mẫu mới ở lịch 50 Hz,
 * đổi trực tiếp LSB sang mg; lỗi bus/bão hòa được đánh dấu thiếu dữ liệu.
 * Từ Sample trở đi dùng cùng thuật toán, bộ lọc, RR/HAR, BLE, SD như RX chính.
 * Không xoay trục hay nhân hệ số để ép kết quả giống ADXL345.
 * Tắt RX chính trước khi dùng RX phụ vì cùng địa chỉ IP và dịch vụ BLE.
 * Chi tiết setup/loop và tác vụ nằm trong rx_application.h.
 */
/* Mo sketch nay trong Arduino IDE. Giu tat ca header trong cung thu muc. */
#include "rx_application.h"
