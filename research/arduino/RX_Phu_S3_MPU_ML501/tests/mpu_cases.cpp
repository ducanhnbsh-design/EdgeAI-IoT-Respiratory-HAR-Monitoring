#include <cassert>
#include <array>
#include <vector>
#include <cstring>
#include <iostream>
#include "mpu_accel.h"
#include "backup_board.h"

struct FakeBus {
  std::array<std::array<uint8_t,256>,2> reg{};
  std::vector<uint8_t> tx,rx;
  uint8_t address=0,pointer=0;size_t readIndex=0;
  bool txError=false;int shortRegister=-1;
  FakeBus(){reg[0][0x75]=0x70;}
  void beginTransmission(uint8_t a){address=a;tx.clear();}
  size_t write(uint8_t b){tx.push_back(b);return 1;}
  uint8_t endTransmission(bool=true){
    if(txError || (address!=0x68 && address!=0x69))return 4;
    if(tx.empty())return 0;
    pointer=tx[0];if(tx.size()>1)reg[address-0x68][pointer]=tx[1];return 0;
  }
  size_t requestFrom(uint8_t a,size_t n,bool){
    rx.clear();readIndex=0;
    if(a!=0x68 && a!=0x69)return 0;
    if(pointer==shortRegister && n)n--;
    for(size_t i=0;i<n;++i)rx.push_back(reg[a-0x68][static_cast<uint8_t>(pointer+i)]);
    if(pointer==0x3A)reg[a-0x68][0x3A]=0;
    return n;
  }
  int read(){return rx[readIndex++];}
  void sample(int16_t x,int16_t y,int16_t z,unsigned slot=0){
    int16_t axes[3]={x,y,z};reg[slot][0x3A]=1;
    for(unsigned j=0;j<3;++j){uint16_t u=static_cast<uint16_t>(axes[j]);reg[slot][0x3B+2*j]=u>>8;reg[slot][0x3C+2*j]=u&255;}
  }
};
static unsigned cases=0;
static void pass(const char *s){std::cerr<<"PASS "<<s<<"\n";++cases;}
static auto waitMs=[](unsigned){};
using Driver=backup_mpu::Accel<FakeBus>;
int main(){
 for(uint8_t id:{uint8_t(0x70),uint8_t(0x71),uint8_t(0x73)}){
  FakeBus bus;bus.reg[0][0x75]=id;Driver d(bus);assert(d.begin(1,9,waitMs));
  assert(d.address()==0x68 && d.whoAmI()==id);pass("accepted MPU identity at 0x68");
 }
 {FakeBus bus;bus.reg[0][0x75]=0;bus.reg[1][0x75]=0x71;Driver d(bus);assert(d.begin(1,9,waitMs) && d.address()==0x69);bus.sample(0,0,8192,1);int16_t mg[3];assert(d.read(mg)==backup_mpu::ReadStatus::OK && mg[2]==1000);pass("MPU AD0 high address and read");}
 {FakeBus bus;Driver d(bus);assert(d.begin(1,9,waitMs));assert(bus.reg[0][0x1C]==0x08 && bus.reg[0][0x19]==9 && bus.reg[0][0x38]==1 && d.rangeG()==4);pass("actual register sequence range divider and DATA_RDY");}
 {FakeBus bus;Driver d(bus);assert(d.begin(1,9,waitMs));bus.sample(8192,-8192,4096);int16_t mg[3]{};assert(d.read(mg)==backup_mpu::ReadStatus::OK);assert(mg[0]==1000 && mg[1]==-1000 && mg[2]==500);pass("big endian sign and physical mg conversion at 4g");}
 {FakeBus bus;Driver d(bus);assert(d.begin(0,9,waitMs));bus.sample(-16384,8192,0);int16_t mg[3]{};assert(d.read(mg)==backup_mpu::ReadStatus::OK && mg[0]==-1000 && mg[1]==500 && d.rangeG()==2);pass("physical mg conversion at 2g");}
 {FakeBus bus;Driver d(bus);assert(d.begin(1,9,waitMs));bus.sample(4096,4096,4096);int16_t mg[3]{};assert(d.read(mg)==backup_mpu::ReadStatus::OK);int16_t copy[3];memcpy(copy,mg,sizeof(mg));assert(d.read(mg)==backup_mpu::ReadStatus::NO_NEW_DATA && !memcmp(copy,mg,sizeof(mg)));pass("stale register sample never counted twice");}
 {FakeBus bus;Driver d(bus);assert(d.begin(1,9,waitMs));bus.sample(1000,2000,3000);bus.shortRegister=0x3B;int16_t mg[3]={7,8,9};assert(d.read(mg)==backup_mpu::ReadStatus::I2C_ERROR && mg[0]==7 && mg[2]==9);pass("short I2C read does not emit partial axes");}
 {FakeBus bus;Driver d(bus);assert(d.begin(1,9,waitMs));bus.sample(1000,2000,3000);bus.txError=true;int16_t mg[3]={7,8,9};assert(d.read(mg)==backup_mpu::ReadStatus::I2C_ERROR && mg[0]==7);bus.txError=false;assert(d.read(mg)==backup_mpu::ReadStatus::OK);pass("I2C error remains missing and next fresh sample recovers");}
 {FakeBus bus;Driver d(bus);assert(d.begin(1,9,waitMs));bus.sample(8192,0,32767);int16_t mg[3]={7,8,9};assert(d.read(mg)==backup_mpu::ReadStatus::CLIPPED && mg[0]==7 && mg[2]==9);pass("positive clipping rejected atomically");}
 {FakeBus bus;Driver d(bus);assert(d.begin(1,9,waitMs));bus.sample(-32768,0,0);int16_t mg[3]={7,8,9};assert(d.read(mg)==backup_mpu::ReadStatus::CLIPPED && mg[0]==7);pass("negative clipping rejected");}
 {FakeBus bus;bus.reg[0][0x75]=0x68;Driver d(bus);int16_t mg[3]={7,8,9};assert(!d.begin(1,9,waitMs) && d.read(mg)==backup_mpu::ReadStatus::NOT_READY && mg[0]==7);pass("unsupported identity is not fabricated as MPU data");}
 {FakeBus bus;bus.txError=true;Driver d(bus);assert(!d.begin(1,9,waitMs) && !d.ready() && d.address()==0);pass("boot bus failure handled");}
 {FakeBus bus;Driver d(bus);assert(!d.begin(7,9,waitMs));pass("invalid range refused");}
 {FakeBus bus;Driver d(bus);assert(d.begin(1,9,waitMs));bus.sample(32759,-32759,0);int16_t mg[3];assert(d.read(mg)==backup_mpu::ReadStatus::OK && mg[0]==3999 && mg[1]==-3999);assert(mg[0]<4096 && mg[1]>=-4096);pass("4g measurements fit unchanged RAW4 signed storage");}
 std::cerr<<"MPU_CASES="<<cases<<"\n";
}
