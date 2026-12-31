#ifndef BLE_TRANSMITTER_H
#define BLE_TRANSMITTER_H

#include <Arduino.h>
#include "DataStruct.h"

// Khởi tạo BLE Server
void setupBLETransmitter();
// Kiểm tra xem có thiết bị nào đang kết nối không
bool isBLEConnected();
// Nhận dữ liệu và các thông số từ các module khác để phát đi
void sendData(MotionSample* samplesArray, String currentAct, String currentState, uint32_t step, float distance, float compass, String heading);

#endif // BLE_TRANSMITTER_H
