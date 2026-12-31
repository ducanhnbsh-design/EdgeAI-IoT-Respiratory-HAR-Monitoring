#pragma once
#include <stdio.h>
#include <stdarg.h>
#include "telemetry_protocol.h"
namespace tele {
// No allocation, no String concatenation. Reject oversized output atomically.
class Json {
 char *out;size_t cap,used=0;bool ok=true;
public:
 Json(char *buffer,size_t capacity):out(buffer),cap(capacity){if(cap)out[0]=0;}
 void add(const char *fmt,...){if(!ok)return;va_list args;va_start(args,fmt);int n=vsnprintf(out+used,cap-used,fmt,args);va_end(args);if(n<0 || (size_t)n>=cap-used){ok=false;return;}used+=(size_t)n;}
 void integer(int16_t v){if(v==MISSING)add("null");else add("%d",(int)v);}
 size_t size()const{return ok?used:0;}
};
inline size_t waveJson(const Wave &w,uint32_t age,char *out,size_t capacity){
 Json j(out,capacity);
 j.add("{\"schema\":5,\"type\":\"wave\",\"session\":%lu,\"seq\":%lu,\"source_ms\":%lu,\"result_age_ms\":%lu,\"t0_ms\":%lu,\"dt_ms\":100,\"n\":10,\"timestamp\":\"bin_end\",\"channel\":%u,\"rssi_dbm\":",(unsigned long)w.h.session,(unsigned long)w.h.seq,(unsigned long)w.h.sourceMs,(unsigned long)age,(unsigned long)(w.h.sourceMs-900),w.channel);
 if(w.rssi==-127)j.add("null");else j.add("%d",w.rssi);
 j.add(",\"acc_scale_g\":0.001,\"acc_filter\":\"LP3Hz_50Hz_to_10Hz\",\"csi_scale\":0.001,\"ax\":[");
 for(unsigned i=0;i<N;++i){if(i)j.add(",");j.integer((w.point[i].flags&ACC_VALID)?w.point[i].ax:MISSING);}j.add("],\"ay\":[");
 for(unsigned i=0;i<N;++i){if(i)j.add(",");j.integer((w.point[i].flags&ACC_VALID)?w.point[i].ay:MISSING);}j.add("],\"az\":[");
 for(unsigned i=0;i<N;++i){if(i)j.add(",");j.integer((w.point[i].flags&ACC_VALID)?w.point[i].az:MISSING);}j.add("],\"csi_filtered\":[");
 for(unsigned i=0;i<N;++i){if(i)j.add(",");j.integer((w.point[i].flags&CSI_VALID)?w.point[i].csi:MISSING);}j.add("],\"flags\":[");
 for(unsigned i=0;i<N;++i)j.add(i?",%u":"%u",w.point[i].flags);j.add("],\"csi_count\":[");
 for(unsigned i=0;i<N;++i)j.add(i?",%u":"%u",w.point[i].csiCount);j.add("],\"acc_count\":[");
 for(unsigned i=0;i<N;++i)j.add(i?",%u":"%u",w.point[i].accCount);
 const auto &c=w.cycle;j.add("],\"cycle\":{\"id\":%lu,\"valid\":%s,\"label\":\"CSI_candidate\",\"phase_labels\":\"rising_falling\",\"start_ms\":",(unsigned long)c.id,c.valid?"true":"false");
 if(c.valid)j.add("%lu,\"peak_ms\":%lu,\"end_ms\":%lu,\"rise_ms\":%u,\"fall_ms\":%u,\"period_ms\":%u",(unsigned long)c.startMs,(unsigned long)c.peakMs,(unsigned long)c.endMs,c.riseMs,c.fallMs,c.periodMs);
 else j.add("null,\"peak_ms\":null,\"end_ms\":null,\"rise_ms\":null,\"fall_ms\":null,\"period_ms\":null");
 j.add("}}");return j.size();
}
inline size_t spectrumJson(const Spectrum &s,uint32_t age,char *out,size_t capacity){
 Json j(out,capacity);
 j.add("{\"schema\":5,\"type\":\"spectrum\",\"session\":%lu,\"seq\":%lu,\"source_ms\":%lu,\"result_age_ms\":%lu,\"window_start_ms\":%lu,\"first_sample_ms\":%lu,\"samples\":%u,\"fs_hz\":10,\"channel\":%u,\"valid\":%s,\"f0_bpm\":6,\"df_bpm\":0.25,\"n\":137,\"method\":\"Goertzel_Hann_mean_removed\",\"power_scale_db\":0.1,\"power_unit\":\"dB_relative_to_peak\",\"power_reference\":",(unsigned long)s.h.session,(unsigned long)s.h.seq,(unsigned long)s.h.sourceMs,(unsigned long)age,(unsigned long)s.windowStartMs,(unsigned long)s.firstSampleMs,s.samples,s.channel,s.valid?"true":"false");
 if(s.valid && isfinite(s.powerRef))j.add("%.6g",(double)s.powerRef);else j.add("null");
 j.add(",\"filter_bad_bins\":%u,\"phase_scale_rad\":0.001,\"phase_reference\":\"first_sample\",\"phase_floor_db\":-20,\"power\":[",s.badBins);
 for(unsigned k=0;k<BINS;++k){if(k)j.add(",");j.integer(s.valid?s.power[k]:MISSING);}j.add("],\"phase\":[");
 for(unsigned k=0;k<BINS;++k){if(k)j.add(",");j.integer(s.valid?s.phase[k]:MISSING);}j.add("]}");return j.size();
}
}
