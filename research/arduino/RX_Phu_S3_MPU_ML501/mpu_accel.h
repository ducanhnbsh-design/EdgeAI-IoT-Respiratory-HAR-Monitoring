#pragma once
#include <cstdint>
#include <cstddef>
#include <cmath>
#include <initializer_list>

// Driver I2C không phụ thuộc Arduino để có thể kiểm tra bằng bus giả trên máy tính.
// ID hợp lệ giữ theo code ActivityHuman do người dùng cung cấp.
namespace backup_mpu {
enum class ReadStatus : uint8_t { OK, NOT_READY, I2C_ERROR, NO_NEW_DATA, CLIPPED };

template<class Bus> class Accel {
  Bus &bus_;
  uint8_t address_=0, who_=0, fs_=1;
  bool ready_=false;
  bool readRegister(uint8_t reg, uint8_t *out, size_t n) {
    bus_.beginTransmission(address_);
    bus_.write(reg);
    if(bus_.endTransmission(false)!=0) return false;
    if(bus_.requestFrom(static_cast<uint8_t>(address_), n, true)!=n) return false;
    for(size_t i=0;i<n;++i) out[i]=static_cast<uint8_t>(bus_.read());
    return true;
  }
  bool writeRegister(uint8_t reg, uint8_t value) {
    bus_.beginTransmission(address_); bus_.write(reg); bus_.write(value);
    return bus_.endTransmission()==0;
  }
public:
  explicit Accel(Bus &bus):bus_(bus){}
  uint8_t address()const {return ready_?address_:0;}
  uint8_t whoAmI()const {return who_;}
  uint8_t rangeG()const {return static_cast<uint8_t>(2U<<fs_);}
  bool ready()const {return ready_;}

  template<class Delay> bool begin(uint8_t fs, uint8_t divider, Delay waitMs) {
    ready_=false; address_=who_=0;
    if(fs>3) return false;
    fs_=fs;
    for(uint8_t addr : {uint8_t(0x68),uint8_t(0x69)}) {
      address_=addr; uint8_t id=0;
      if(readRegister(0x75,&id,1) && (id==0x70 || id==0x71 || id==0x73)) {who_=id;break;}
    }
    if(!who_) {address_=0;return false;}
    if(!writeRegister(0x6B,0x80)) return false; // Reset.
    waitMs(100);
    if(!writeRegister(0x6B,0x01) || !writeRegister(0x6C,0x00)) return false;
    waitMs(20);
    if(!writeRegister(0x19,divider) || !writeRegister(0x1A,0x03) ||
       !writeRegister(0x1B,0x08) || !writeRegister(0x1C,static_cast<uint8_t>(fs_<<3)) ||
       !writeRegister(0x1D,0x03) || !writeRegister(0x38,0x01)) return false;
    // Bật RAW_DATA_RDY. Không cần nối chân INT: đọc cờ qua I2C.
    waitMs(50); ready_=true;return true;
  }

  static ReadStatus decode(const uint8_t b[6], uint8_t fs, int16_t mg[3]) {
    if(fs>3) return ReadStatus::NOT_READY;
    int16_t decoded[3]; const float lsbPerG=static_cast<float>(16384U>>fs);
    for(unsigned axis=0;axis<3;++axis) {
      const uint16_t word=(static_cast<uint16_t>(b[2*axis])<<8)|b[2*axis+1];
      const int32_t raw=(word&0x8000U)?static_cast<int32_t>(word)-65536:word;
      if(raw>=32760 || raw<=-32760) return ReadStatus::CLIPPED;
      decoded[axis]=static_cast<int16_t>(std::lround(raw*1000.f/lsbPerG));
    }
    for(unsigned axis=0;axis<3;++axis) mg[axis]=decoded[axis];
    return ReadStatus::OK;
  }

  ReadStatus read(int16_t mg[3]) {
    if(!ready_) return ReadStatus::NOT_READY;
    uint8_t status=0, b[6];
    if(!readRegister(0x3A,&status,1)) return ReadStatus::I2C_ERROR;
    if(!(status&1U)) return ReadStatus::NO_NEW_DATA;
    if(!readRegister(0x3B,b,sizeof(b))) return ReadStatus::I2C_ERROR;
    return decode(b,fs_,mg);
  }
};
}
