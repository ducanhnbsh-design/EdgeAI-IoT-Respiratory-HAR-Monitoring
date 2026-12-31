#ifndef HAR_MODULE_H
#define HAR_MODULE_H

#include <Arduino.h>

// Khởi tạo module nhận dạng hoạt động
void setupHAR();
// Tiếp nhận dữ liệu gia tốc 3 trục (g), tính toán đặc trưng và thực hiện nhận dạng
void processHARData(float accX, float accY, float accZ);
// Trả về hành động
String getActivity();
// Trả về tình trạng (Normal/Alert)
String getState();

#endif // HAR_MODULE_H
