#pragma once
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <math.h>
namespace edge {
constexpr char SERVICE[]="29150c10-4608-4d2e-95bd-ff29a7346901",DATA[]="29150c11-4608-4d2e-95bd-ff29a7346901",CONTROL[]="29150c12-4608-4d2e-95bd-ff29a7346901",NAME[]="RR60_RX_V4";
enum:uint8_t{STATUS=0,RESULT=1,HISTORY=2};
enum:uint16_t{VALID=1,HELD=2,FRESH=4,SIGNAL=8,READY=16,PURE=32,STABLE=64};
enum:uint8_t{ACK=1,REPLAY=2};
struct __attribute__((packed)) Packet{
 uint16_t magic=0x5252;uint8_t version=4,type=STATUS;
 uint32_t session=0,seq=0,clock=0,sourceAge=0xffffffff;
 uint16_t raw=65535,display=65535,poseS=0,profileS=0,gapMs=65535,filterDs=0,csi=0,acc=0;
 uint8_t action=9,quality=0;uint16_t flags=0,ageMs=65535,reserved=0;uint32_t crc=0;
};
struct __attribute__((packed)) Command{uint16_t magic=0x5243;uint8_t version=4,op=ACK;uint32_t session=0,seq=0,crc=0;};
struct __attribute__((packed)) Chunk{uint16_t magic=0x4342;uint8_t index=0,total=4;uint32_t seq=0;uint8_t data[12]{};};
static_assert(sizeof(Packet)==48 && sizeof(Command)==16 && sizeof(Chunk)==20,"Wire format v4");
inline uint32_t crc32(const void *data,size_t n){uint32_t c=~0U;auto p=(const uint8_t*)data;while(n--){c^=*p++;for(int k=0;k<8;++k)c=(c>>1)^((0U-(c&1U))&0xedb88320U);}return ~c;}
inline void seal(Packet &p){p.crc=crc32(&p,44);}
inline void seal(Command &p){p.crc=crc32(&p,12);}
inline bool valid(const Packet &p){return p.magic==0x5252 && p.version==4 && p.type<=2 && p.crc==crc32(&p,44);}
inline bool valid(const Command &p){return p.magic==0x5243 && p.version==4 && p.op>=1 && p.op<=2 && p.crc==crc32(&p,12);}
inline uint16_t u16(float v){return !isfinite(v)||v<0?65535:(uint16_t)(v>65534?65534:lroundf(v));}
inline uint16_t encode(float v){return !isfinite(v)||v<=0?65535:u16(v*100.f);}
inline float decode(uint16_t v){return v==65535?NAN:v*.01f;}
inline uint8_t profile(uint8_t a){return a<=2?0:(a==3?1:9);}
inline const char *actionName(uint8_t a){switch(a){case 0:return "NAM";case 1:return "NGOI";case 2:return "DUNG";case 3:return "DI_BO";case 4:return "CHAY_BO";case 7:return "DANG_NGA";case 8:return "NGA";default:return "CHUA_RO";}}
class Assembler{
 Packet p{};uint32_t seq=0,last=0;uint8_t next=0;
public:
 bool feed(const uint8_t *data,size_t n,uint32_t now,Packet &out){
  if(n==sizeof(Packet)){next=0;Packet direct;memcpy(&direct,data,sizeof(direct));if(!valid(direct))return false;out=direct;return true;}
  if(n!=20)return false;
  Chunk c;memcpy(&c,data,20);if(c.magic!=0x4342 || c.total!=4 || c.index>=4)return false;
  if(c.index==0){seq=c.seq;next=0;p=Packet{};}
  if(c.seq!=seq || c.index!=next || (next && uint32_t(now-last)>1500)){next=0;return false;}
  memcpy((uint8_t*)&p+12*c.index,c.data,12);last=now;++next;
  if(next!=4)return false;
  next=0;if(!valid(p) || p.seq!=seq)return false;out=p;return true;
 }
};
}
