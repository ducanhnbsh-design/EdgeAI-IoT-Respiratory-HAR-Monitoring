#pragma once
#include "telemetry_protocol.h"
#include "telemetry_processing.h"
#include "rr_status.h"
namespace rxtele {
static constexpr unsigned CHANNEL=0; // CSI_8; fixed across waveform/spectrum/cycles.
enum Mode:uint8_t{AUTO=0,NORMAL=1,RESULT_ONLY=2};
static volatile uint8_t mode=AUTO;
static QueueHandle_t waveQ=nullptr,spectrumQ=nullptr,spectrumStatusQ=nullptr;
static volatile uint16_t lastSecondCsiSlots=0;
static unsigned secondCsiSlots=0;
static volatile uint32_t waveSuppressed=0,spectrumSuppressed=0,statusPublished=0;
static const char *modeName(){return mode==RESULT_ONLY?"RESULT_ONLY":mode==NORMAL?"NORMAL":"AUTO";}
static void setMode(uint8_t value){
 mode=value<=RESULT_ONLY?value:AUTO;
 if(waveQ)xQueueReset(waveQ);if(spectrumQ)xQueueReset(spectrumQ);if(spectrumStatusQ)xQueueReset(spectrumStatusQ);
}
static uint32_t session=0,waveSeq=0,spectrumSeq=0;
static volatile uint32_t waveReplaced=0,spectrumReplaced=0,notifyFailed=0,expired=0;
static tele::Wave building{};static unsigned used=0;
static tele::Spectrum spectrum{};
static tele::AxisLowpass axis[3];static float axisSum[3]{};static uint8_t axisCount=0;
static int rssiSum=0,rssiCount=0;static tele::Cycles cycles;
static void begin(uint32_t id){session=id;waveQ=xQueueCreate(1,sizeof(tele::Wave));spectrumQ=xQueueCreate(1,sizeof(tele::Spectrum));spectrumStatusQ=xQueueCreate(1,sizeof(tele::SpectrumStatus));}
static void sample(const Sample &r){
 if(r.flags&HAS_ACC){for(unsigned a=0;a<3;++a)axisSum[a]+=axis[a].push(r.acc_mg[a]/1000.f);++axisCount;}
 else for(auto &a:axis)a.reset();
 if(r.flags&HAS_CSI){rssiSum+=r.rssi;++rssiCount;}
}
static void closeBin(const RespPoint &p,uint64_t absoluteUs){
 secondCsiSlots+=p.csiCount;
 auto &v=building.point[used];v=tele::Point{};v.csiCount=p.csiCount;v.accCount=axisCount;
 if(p.flags&RR_USABLE){v.csi=tele::quantize(p.value[CHANNEL],1000);if(v.csi!=tele::MISSING)v.flags|=tele::CSI_VALID;else v.flags|=tele::CLIPPED;if(p.csiCount<5)v.flags|=tele::CSI_HELD;}
 if(axisCount==5){v.ax=tele::quantize(axisSum[0]/5,1000);v.ay=tele::quantize(axisSum[1]/5,1000);v.az=tele::quantize(axisSum[2]/5,1000);if(v.ax!=tele::MISSING && v.ay!=tele::MISSING && v.az!=tele::MISSING)v.flags|=tele::ACC_VALID;else v.flags|=tele::CLIPPED;}
 for(auto &a:axisSum)a=0;axisCount=0;
 uint32_t ms=(uint32_t)(absoluteUs/1000);
 cycles.push(p.value[CHANNEL],(v.flags&tele::CSI_VALID) && p.csiCount>0,ms);
 if(++used!=tele::N)return;
 lastSecondCsiSlots=secondCsiSlots;secondCsiSlots=0;
 building.h.session=session;building.h.seq=++waveSeq;building.h.sourceMs=ms;building.h.ageMs=0;
 building.channel=SC[CHANNEL];building.rssi=rssiCount?(int8_t)(rssiSum/rssiCount):-127;building.cycle=cycles.get(ms);tele::seal(building);
 bool sendWave=mode!=RESULT_ONLY && !(mode==AUTO && lastSecondCsiSlots<15 && (building.h.seq&1U));
 if(waveQ && sendWave){if(uxQueueMessagesWaiting(waveQ))waveReplaced=waveReplaced+1;xQueueOverwrite(waveQ,&building);}
 else ++waveSuppressed;
 building=tele::Wave{};used=0;rssiSum=rssiCount=0;
}
static tele::Spectrum *prepareSpectrum(const RespEngine &e,uint64_t target){
 if(mode==RESULT_ONLY || target<60000000ULL || target%5000000ULL)return nullptr;
 spectrum=tele::Spectrum{};spectrum.h.session=session;spectrum.h.seq=++spectrumSeq;
 spectrum.h.sourceMs=(uint32_t)((e.start+target)/1000);spectrum.windowStartMs=(uint32_t)((e.start+target-60000000ULL)/1000);spectrum.channel=SC[CHANNEL];return &spectrum;
}
static void finishSpectrum(tele::Spectrum *s,const char *reason="RX_CHUA_GUI_LY_DO"){
 if(!s || !spectrumQ || !spectrumStatusQ)return;
 if(mode==RESULT_ONLY){++spectrumSuppressed;return;}
 const bool shed=mode==AUTO && lastSecondCsiSlots<15;
 if(!s->valid || shed){
  tele::SpectrumStatus status;status.h=s->h;status.h.kind=tele::SPECTRUM_STATUS;
  status.badBins=s->badBins;status.reason=shed && s->valid?rrstatus::LOAD_SHED:rrstatus::code(reason);
  if(!s->valid && status.reason==rrstatus::OK)status.reason=rrstatus::NO_SPECTRUM_ENERGY;
  tele::seal(status);xQueueReset(spectrumQ);xQueueOverwrite(spectrumStatusQ,&status);
  ++spectrumSuppressed;++statusPublished;return;
 }
 xQueueReset(spectrumStatusQ);tele::seal(*s);
 if(uxQueueMessagesWaiting(spectrumQ))spectrumReplaced=spectrumReplaced+1;xQueueOverwrite(spectrumQ,s);
}
}
