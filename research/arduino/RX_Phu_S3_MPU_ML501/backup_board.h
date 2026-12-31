#pragma once
#include <cstdint>

// Chân lấy từ firmware ActivityHuman đang chạy trên board RX phụ của bạn.
namespace backup_board {
static constexpr uint8_t SDA_PIN = 8;
static constexpr uint8_t SCL_PIN = 9;
static constexpr uint32_t I2C_HZ = 400000;
static constexpr uint8_t SD_SCK = 4;
static constexpr uint8_t SD_MISO = 7;
static constexpr uint8_t SD_MOSI = 6;
static constexpr uint8_t SD_CS = 5;
static constexpr uint32_t SD_HZ = 500000;

// 0: ±2g; 1: ±4g. Giữ ±4g như code MPU đã gửi, đổi đúng về g/mg.
// Không chọn ±8g/±16g vì bản ghi RAW4 hiện tại chỉ chứa được ±4.095g.
static constexpr uint8_t MPU_ACCEL_FS_SEL = 1;
static constexpr uint8_t MPU_SAMPLE_DIVIDER = 9; // DLPF bật: 1000/(1+9)=100 Hz.
static_assert(MPU_ACCEL_FS_SEL <= 1, "RAW4 permits only MPU +/-2g or +/-4g");
}
