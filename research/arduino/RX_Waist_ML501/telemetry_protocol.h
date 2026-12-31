#pragma once
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <math.h>
// Separate from the unchanged 48-byte RR/actuator protocol.
namespace tele {
constexpr char UUID[]="29150c13-4608-4d2e-95bd-ff29a7346901";
constexpr uint16_t MAGIC=0x5457, FRAGMENT_MAGIC=0x4657;
constexpr uint8_t VERSION=1, WAVE=1, SPECTRUM=2, SPECTRUM_STATUS=3, N=10;
constexpr uint16_t BINS=137, MAX_NOTIFY=182;
constexpr int16_t MISSING=-32768;
enum:uint8_t{CSI_VALID=1,ACC_VALID=2,CSI_HELD=4,CLIPPED=8};
struct __attribute__((packed)) Header {
 uint16_t magic=MAGIC;uint8_t version=VERSION,kind=0;
 uint32_t session=0,seq=0,sourceMs=0;uint16_t ageMs=65535;
};
struct __attribute__((packed)) Point {
 int16_t ax=MISSING,ay=MISSING,az=MISSING,csi=MISSING;
 uint8_t flags=0,csiCount=0,accCount=0;
};
struct __attribute__((packed)) Cycle {
 uint32_t id=0,startMs=0,peakMs=0,endMs=0;
 uint16_t riseMs=0,fallMs=0,periodMs=0;uint8_t valid=0,reserved=0;
};
struct __attribute__((packed)) Wave {
 Header h{};uint16_t dtMs=100;uint8_t channel=8,n=N;
 int8_t rssi=-127;uint8_t reserved=0;uint16_t csiScale=1000;
 Point point[N]{};Cycle cycle{};uint32_t crc=0;
 Wave(){h.kind=WAVE;}
};
struct __attribute__((packed)) Spectrum {
 Header h{};uint32_t windowStartMs=0,firstSampleMs=0;
 uint16_t samples=0,bins=BINS,startBpm100=600,stepBpm100=25;
 uint8_t channel=8,valid=0;uint16_t badBins=0;float powerRef=0;
 int16_t power[BINS]{},phase[BINS]{};uint32_t crc=0;
 Spectrum(){h.kind=SPECTRUM;for(unsigned i=0;i<BINS;++i)power[i]=phase[i]=MISSING;}
};
struct __attribute__((packed)) SpectrumStatus {
 Header h{};uint16_t badBins=0;uint8_t reason=0,reserved=0;uint32_t crc=0;
 SpectrumStatus(){h.kind=SPECTRUM_STATUS;}
};
static_assert(sizeof(SpectrumStatus)==26,"Compact spectral status");
struct __attribute__((packed)) Fragment {
 uint16_t magic=FRAGMENT_MAGIC;uint8_t version=VERSION,kind=0;
 uint16_t token=0;uint8_t index=0,total=0;
};
static_assert(sizeof(Fragment)==8 && sizeof(Wave)==164 && sizeof(Spectrum)==594,"Telemetry layout v1");
constexpr size_t MAX_FRAME=sizeof(Spectrum);
inline uint32_t crc32(const void *data,size_t n){uint32_t c=~0U;auto p=(const uint8_t*)data;while(n--){c^=*p++;for(int k=0;k<8;++k)c=(c>>1)^((0U-(c&1U))&0xedb88320U);}return ~c;}
inline size_t frameSize(uint8_t kind){return kind==WAVE?sizeof(Wave):(kind==SPECTRUM?sizeof(Spectrum):(kind==SPECTRUM_STATUS?sizeof(SpectrumStatus):0));}
template<class T>inline void seal(T &p){p.crc=crc32(&p,sizeof(T)-4);}
template<class T>inline bool valid(const T &p){return p.h.magic==MAGIC && p.h.version==VERSION && frameSize(p.h.kind)==sizeof(T) && p.crc==crc32(&p,sizeof(T)-4);}
inline int16_t quantize(float v,float scale){if(!isfinite(v) || fabsf(v*scale)>32767.f)return MISSING;return (int16_t)lroundf(v*scale);}
inline bool newer(uint32_t seq,uint32_t previous){return int32_t(seq-previous)>0;}
class Assembler {
 uint8_t data[MAX_FRAME]{};uint16_t token=0;uint8_t next=0,total=0,kind=0;
 size_t stride=0;uint32_t started=0,last=0;
public:
 uint32_t rejects=0;
 bool feed(const uint8_t *bytes,size_t n,uint32_t now,void *out,size_t capacity,uint32_t &arrived){
  if(n<=sizeof(Fragment) || n>MAX_NOTIFY){++rejects;return false;}
  Fragment f;memcpy(&f,bytes,sizeof(f));size_t expected=frameSize(f.kind),payload=n-sizeof(f);
  if(f.magic!=FRAGMENT_MAGIC || f.version!=VERSION || !expected || expected>capacity || !f.total || f.index>=f.total){++rejects;return false;}
  if(!f.index){stride=payload;token=f.token;next=0;total=f.total;kind=f.kind;started=now;
   if((expected+stride-1)/stride!=total){++rejects;return false;}}
  if(f.token!=token || f.kind!=kind || f.total!=total || f.index!=next || (next && uint32_t(now-last)>1500)) {next=0;++rejects;return false;}
  size_t offset=size_t(f.index)*stride;
  if(offset>=expected || payload!=(expected-offset<stride?expected-offset:stride)){next=0;++rejects;return false;}
  memcpy(data+offset,bytes+sizeof(f),payload);last=now;++next;if(next!=total)return false;
  next=0;Header h;memcpy(&h,data,sizeof(h));uint32_t checksum;memcpy(&checksum,data+expected-4,4);
  if(h.magic!=MAGIC || h.version!=VERSION || h.kind!=kind || uint16_t(h.seq)!=token || checksum!=crc32(data,expected-4)){++rejects;return false;}
  memcpy(out,data,expected);arrived=started;return true;
 }
};
inline size_t makeFragment(const void *frame,size_t bytes,uint16_t mtu,uint8_t index,uint8_t *out){
 if(bytes<sizeof(Header) || mtu<23)return 0;Header h;memcpy(&h,frame,sizeof(h));
 if(frameSize(h.kind)!=bytes)return 0;
 size_t maxNotify=mtu-3;if(maxNotify>MAX_NOTIFY)maxNotify=MAX_NOTIFY;
 size_t payload=maxNotify-sizeof(Fragment),count=(bytes+payload-1)/payload;
 if(index>=count || count>255)return 0;
 Fragment f;f.kind=h.kind;f.token=uint16_t(h.seq);f.index=index;f.total=(uint8_t)count;
 size_t offset=size_t(index)*payload,n=bytes-offset;if(n>payload)n=payload;
 memcpy(out,&f,sizeof(f));memcpy(out+sizeof(f),(const uint8_t*)frame+offset,n);return sizeof(f)+n;
}
// The phase origin is the first included sample, not an assumed inhale phase.
inline void spectralBin(Spectrum &s,unsigned k,float a,float b,float coef,unsigned n){
 if(k>=BINS || !n)return;
 float omega=(float)(2*3.14159265358979323846*((6.+.25*k)/60.)/10.);
 float re=a-b*coef*.5f,im=b*sinf(omega);
 float angle=remainderf(atan2f(im,re)-omega*(n-1),6.2831853071795864769f);
 s.phase[k]=quantize(angle,1000.f);
}
inline void spectralPower(Spectrum &s,const float *power,unsigned n){
 float peak=0;for(unsigned k=0;k<BINS;++k)if(isfinite(power[k]) && power[k]>peak)peak=power[k];
 s.samples=(uint16_t)n;s.powerRef=peak;
 if(!(peak>1e-9f) || n<100)return;
 s.valid=1;
 for(unsigned k=0;k<BINS;++k){
  float ratio=fmaxf(1e-8f,power[k]/peak);float db=10*log10f(ratio);
  s.power[k]=(int16_t)lroundf(fmaxf(-80,db)*10);
  if(!isfinite(power[k]) || ratio<.01f)s.phase[k]=MISSING;
 }
}
}
