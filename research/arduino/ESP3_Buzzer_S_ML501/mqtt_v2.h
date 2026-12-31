#pragma once
// MQTT presentation only. RR/HAR models stay unchanged; compact BLE notices and action names are V10.
#include "telemetry_json.h"
#include "rr_status.h"
namespace mqttv2 {
constexpr size_t RESULT_CAPACITY=2048, TELEMETRY_CAPACITY=2560;
struct Context {
 const char *deviceId="ESP32_01", *position="Waist", *timestamp=nullptr;
 char rrModel[17]{},harModel[17]{};uint32_t modelSession=0;bool modelKnown=false;
};
constexpr bool safeLabel(const char *s) {
 if(!*s)return false;
 for(size_t i=0;s[i];++i)if(!((s[i]>='a'&&s[i]<='z')||(s[i]>='A'&&s[i]<='Z')||
     (s[i]>='0'&&s[i]<='9')||s[i]=='_'||s[i]=='-'))return false;
 return true;
}
inline void timestamp(tele::Json &j,const Context &c) {
 j.add(",\"timestamp\":");
 if(c.timestamp)j.add("\"%s\"",c.timestamp);else j.add("null");
 j.add(",\"timestamp_reference\":\"ESP3_PACKAGED_AT\"");
}
inline void envelope(tele::Json &j,const Context &c,const char *type,uint32_t session,uint32_t seq,uint32_t sourceMs,bool rootDevice=true) {
 j.add("{\"version\":\"2.0\",\"type\":\"%s\",\"session\":%lu,\"seq\":%lu,\"source_ms\":%lu",type,(unsigned long)session,(unsigned long)seq,(unsigned long)sourceMs);
 if(rootDevice)j.add(",\"device_id\":\"%s\"",c.deviceId);
 timestamp(j,c);
}
inline const char *state(uint8_t a) {return edge::actionName(a);}

inline const char *quality(uint8_t q){return q==2?"GOOD":q==1?"DEGRADED":"INSUFFICIENT";}
inline void encodedRR(tele::Json &j,uint16_t v) {
 float f=edge::decode(v);if(isfinite(f)&&f>0)j.add("%.2f",(double)f);else j.add("null");
}
inline void alarmLimit(tele::Json &j,uint8_t action) { float v=edge::Alarm::limit(action); if(isfinite(v))j.add("%.2f",(double)v);else j.add("null"); }
inline void optionalU32(tele::Json &j,uint32_t v){if(v==0xffffffffU)j.add("null");else j.add("%lu",(unsigned long)v);}
struct AlarmView {
 bool active=false,fallActive=false,buzzerOn=false,enabled=true;
 const char *type="NONE",*reason="WAIT_RR_VALUE";
 uint32_t eventCount=0,eventSession=0,eventSeq=0;
};
inline size_t resultJson(const edge::Packet &p,uint32_t age,bool history,const AlarmView &a,const Context &c,char *out,size_t capacity) {
 tele::Json j(out,capacity);
 envelope(j,c,history?"history":"result",p.session,p.seq,p.clock,false);
 j.add(",\"history\":%s,\"device\":{\"id\":\"%s\",\"state\":\"%s\",\"action_code\":%u,\"position\":\"%s\",\"state_age_s\":%u,\"profile_age_s\":%u,\"window_mixed\":%s}",history?"true":"false",c.deviceId,state(p.action),p.action,c.position,p.poseS,p.profileS,(p.flags&edge::PURE)?"false":"true");
 j.add(",\"measurement\":{\"state\":\"%s\",\"reason\":\"%s\",\"fresh_result\":%s}",
   history?"HISTORY":(p.flags&edge::HELD)?"HOLD_LAST_VALID":!(p.flags&edge::READY)?"COLLECTING":(p.flags&edge::VALID)?"TRACKING":"NO_SIGNAL",
   rrstatus::unpack(p.reserved),(!history && (p.flags&edge::FRESH))?"true":"false");
 char limitText[24]; const float alarmHigh=edge::Alarm::limit(p.action); if(isfinite(alarmHigh))snprintf(limitText,sizeof(limitText),"%.2f",(double)alarmHigh);else strcpy(limitText,"null");
 const float rr=edge::decode(p.display);const bool numeric=isfinite(rr)&&rr>0;
 const bool valid=(p.flags&edge::VALID)&&numeric;
 j.add(",\"respiration\":{\"raw_bpm\":");encodedRR(j,p.raw);j.add(",\"rr_bpm\":");encodedRR(j,p.display);
 j.add(",\"cycle_est_sec\":");if(numeric)j.add("%.3f",60./rr);else j.add("null");
 j.add(",\"valid\":%s,\"held\":%s,\"confidence\":null,\"status\":\"%s\"}",valid?"true":"false",(p.flags&edge::HELD)?"true":"false",!valid||!isfinite(edge::Alarm::limit(p.action))?"UNKNOWN":rr>edge::Alarm::limit(p.action)?"ABOVE_HIGH_LIMIT":"AT_OR_BELOW_HIGH_LIMIT");
 j.add(",\"signal_quality\":{\"level\":\"%s\",\"signal_good\":%s,\"csi_pct\":%.1f,\"acc_pct\":%.1f,\"max_gap_ms\":",quality(p.quality),(p.flags&edge::SIGNAL)?"true":"false",p.csi*.1,p.acc*.1);
 if(p.gapMs==65535)j.add("null");else j.add("%u",p.gapMs);
 j.add(",\"filter_good_s\":%.1f}",p.filterDs*.1);
 j.add(",\"alarm\":{\"type\":\"%s\",\"state\":\"%s\",\"basis\":\"%s\",\"policy\":\"RR_DISPLAY_PLUS_FALL\",\"high_limit_bpm\":%s,\"active\":%s,\"fall_active\":%s,\"buzzer_on\":%s,\"enabled\":%s,\"fall_event_session\":",history?"HISTORY":a.type,history?"HISTORY_NO_ACTUATION":a.reason,history?"NOT_RECORDED":a.fallActive?"HAR_FALLEN":"RR_DISPLAY",limitText,history?"null":a.active?"true":"false",history?"null":a.fallActive?"true":"false",history?"null":a.buzzerOn?"true":"false",history?"null":a.enabled?"true":"false");
 if(history||!a.eventCount)j.add("null,\"fall_event_seq\":null}");
 else j.add("%lu,\"fall_event_seq\":%lu}",(unsigned long)a.eventSession,(unsigned long)a.eventSeq);
 // Exact per-window counts are not in the unchanged 48-byte BLE packet.
 j.add(",\"input\":{\"window_sec\":60,\"window_ready\":%s,\"scheduled_fs_hz\":50,\"scheduled_samples\":3000,\"valid_csi_samples\":null,\"valid_acc_samples\":null,\"coverage_resolution_pct\":0.1,\"csi_channels\":[8,16,24,40,48,54]}",(p.flags&edge::READY)?"true":"false");
 j.add(",\"timing\":{\"source_age_ms\":");optionalU32(j,p.sourceAge);j.add(",\"result_age_ms\":%lu}",(unsigned long)age);
 const bool identity=!history && c.modelKnown && c.modelSession==p.session;
 j.add(",\"model\":");if(identity)j.add("\"%s\"",c.rrModel);else j.add("null");
 j.add(",\"har_model\":");if(identity)j.add("\"%s\"",c.harModel);else j.add("null");
 j.add(",\"model_reference\":\"%s\"}",history?"NOT_RECORDED":identity?"RX_BLE":"UNKNOWN");
 return j.size();
}
inline size_t waveJson(const tele::Wave &w,uint32_t age,const Context &c,char *out,size_t capacity) {
 tele::Json j(out,capacity);envelope(j,c,"wave",w.h.session,w.h.seq,w.h.sourceMs);
 j.add(",\"result_age_ms\":%lu,\"t0_ms\":%lu,\"dt_ms\":100,\"n\":10,\"time_reference\":\"BIN_END\",\"csi\":{\"channel\":%u,\"scale\":0.001,\"quantity\":\"FILTERED_RELATIVE_AMPLITUDE\",\"rssi_dbm\":",(unsigned long)age,(unsigned long)(w.h.sourceMs-900),w.channel);
 if(w.rssi==-127)j.add("null");else j.add("%d",w.rssi);
 j.add(",\"filtered\":[");for(unsigned i=0;i<tele::N;++i){if(i)j.add(",");j.integer((w.point[i].flags&tele::CSI_VALID)?w.point[i].csi:tele::MISSING);}
 j.add("]},\"imu\":{\"scale_g\":0.001,\"filter\":\"LP3Hz_50Hz_to_10Hz\",\"ax\":[");
 for(unsigned i=0;i<tele::N;++i){if(i)j.add(",");j.integer((w.point[i].flags&tele::ACC_VALID)?w.point[i].ax:tele::MISSING);}j.add("],\"ay\":[");
 for(unsigned i=0;i<tele::N;++i){if(i)j.add(",");j.integer((w.point[i].flags&tele::ACC_VALID)?w.point[i].ay:tele::MISSING);}j.add("],\"az\":[");
 for(unsigned i=0;i<tele::N;++i){if(i)j.add(",");j.integer((w.point[i].flags&tele::ACC_VALID)?w.point[i].az:tele::MISSING);}j.add("]},\"flags\":[");
 for(unsigned i=0;i<tele::N;++i)j.add(i?",%u":"%u",w.point[i].flags);j.add("],\"csi_count\":[");
 for(unsigned i=0;i<tele::N;++i)j.add(i?",%u":"%u",w.point[i].csiCount);j.add("],\"acc_count\":[");
 for(unsigned i=0;i<tele::N;++i)j.add(i?",%u":"%u",w.point[i].accCount);
 const auto &v=w.cycle;j.add("],\"cycle\":{\"id\":%lu,\"valid\":%s,\"label\":\"CSI_CANDIDATE\",\"phase_labels\":\"RISING_FALLING\",\"start_ms\":",(unsigned long)v.id,v.valid?"true":"false");
 if(v.valid)j.add("%lu,\"peak_ms\":%lu,\"end_ms\":%lu,\"rise_ms\":%u,\"fall_ms\":%u,\"period_ms\":%u",(unsigned long)v.startMs,(unsigned long)v.peakMs,(unsigned long)v.endMs,v.riseMs,v.fallMs,v.periodMs);
 else j.add("null,\"peak_ms\":null,\"end_ms\":null,\"rise_ms\":null,\"fall_ms\":null,\"period_ms\":null");
 j.add("}}");return j.size();
}
inline size_t spectrumJson(const tele::Spectrum &s,uint32_t age,const Context &c,char *out,size_t capacity) {
 if(!s.valid){
  tele::Json j(out,capacity);envelope(j,c,"spectrum",s.h.session,s.h.seq,s.h.sourceMs);
  j.add(",\"result_age_ms\":%lu,\"window_start_ms\":%lu,\"fs_hz\":10,\"channel\":%u,\"valid\":false,\"samples\":0,\"n\":0,\"filter_bad_bins\":%u,\"reason\":\"RX_CHUA_GUI_LY_DO\"}",(unsigned long)age,(unsigned long)s.windowStartMs,s.channel,s.badBins);return j.size();
 }
 tele::Json j(out,capacity);envelope(j,c,"spectrum",s.h.session,s.h.seq,s.h.sourceMs);
 j.add(",\"result_age_ms\":%lu,\"window_start_ms\":%lu,\"first_sample_ms\":%lu,\"samples\":%u,\"fs_hz\":10,\"channel\":%u,\"valid\":%s,\"f0_bpm\":6,\"df_bpm\":0.25,\"n\":137,\"method\":\"Goertzel_Hann_mean_removed\",\"power_scale_db\":0.1,\"power_unit\":\"dB_relative_to_peak\",\"power_reference\":",(unsigned long)age,(unsigned long)s.windowStartMs,(unsigned long)s.firstSampleMs,s.samples,s.channel,s.valid?"true":"false");
 if(s.valid&&isfinite(s.powerRef))j.add("%.6g",(double)s.powerRef);else j.add("null");
 j.add(",\"filter_bad_bins\":%u,\"peak_bpm\":",s.badBins);
 int best=-1;for(unsigned k=0;k<tele::BINS;++k)if(s.power[k]!=tele::MISSING&&(best<0||s.power[k]>s.power[best]))best=k;
 if(s.valid&&best>=0)j.add("%.2f",6.+.25*best);else j.add("null");
 j.add(",\"phase_scale_rad\":0.001,\"phase_reference\":\"FIRST_SAMPLE\",\"phase_floor_db\":-20,\"power\":[");
 for(unsigned k=0;k<tele::BINS;++k){if(k)j.add(",");j.integer(s.valid?s.power[k]:tele::MISSING);}j.add("],\"phase\":[");
 for(unsigned k=0;k<tele::BINS;++k){if(k)j.add(",");j.integer(s.valid?s.phase[k]:tele::MISSING);}j.add("]}");return j.size();
}
inline size_t spectrumStatusJson(const tele::SpectrumStatus &s,uint32_t age,const Context &c,char *out,size_t capacity){
 tele::Json j(out,capacity);envelope(j,c,"spectrum",s.h.session,s.h.seq,s.h.sourceMs);
 j.add(",\"result_age_ms\":%lu,\"window_start_ms\":%lu,\"fs_hz\":10,\"channel\":8,\"valid\":false,\"samples\":0,\"n\":0,\"filter_bad_bins\":%u,\"reason\":\"%s\"}",(unsigned long)age,(unsigned long)(s.h.sourceMs-60000U),s.badBins,rrstatus::name(s.reason));return j.size();
}
inline size_t statusJson(const Context &c,bool online,const char *firmware,uint32_t bridgeSession,uint32_t bridgeMs,char *out,size_t capacity) {
 tele::Json j(out,capacity);
 j.add("{\"version\":\"2.0\",\"type\":\"status\",\"device_id\":\"%s\",\"publisher\":\"ESP3\",\"bridge_session\":%lu,\"bridge_ms\":%lu,\"online\":%s,\"firmware\":\"%s\"",c.deviceId,(unsigned long)bridgeSession,(unsigned long)bridgeMs,online?"true":"false",firmware);
 timestamp(j,c);j.add("}");return j.size();
}
struct Diagnostics {
 uint32_t bridgeSession=0,bridgeMs=0,seq=0,rxSession=0,lastLiveSeq=0,commitCursor=0,rxAgeMs=0xffffffffU;
 uint32_t heap=0,largest=0,rrQueued=0,rrAcked=0,mqttReject=0,rxDrop=0,controlDrop=0,pubackDrop=0;
 uint32_t jsonError=0,wave=0,spectrum=0,visualSkipped=0,visualReplaced=0,crcOrderError=0;
 uint32_t diagSent=0,diagSkipped=0,maxPayload=0,rangeFull=0;
 unsigned outboxBytes=0,receiveQueue=0,controlQueue=0,pubackQueue=0,inflight=0;
 bool ble=false,wifi=false,mqtt=false;
};
inline size_t diagJson(const Diagnostics &d,const Context &c,char *out,size_t capacity) {
 tele::Json j(out,capacity);
 j.add("{\"version\":\"2.0\",\"type\":\"diag\",\"device_id\":\"%s\",\"publisher\":\"ESP3\",\"bridge_session\":%lu,\"bridge_ms\":%lu,\"seq\":%lu",c.deviceId,(unsigned long)d.bridgeSession,(unsigned long)d.bridgeMs,(unsigned long)d.seq);
 timestamp(j,c);
 j.add(",\"link\":{\"ble\":%s,\"wifi\":%s,\"mqtt\":%s,\"rx_receipt_age_ms\":",d.ble?"true":"false",d.wifi?"true":"false",d.mqtt?"true":"false");optionalU32(j,d.rxAgeMs);
 j.add("},\"delivery\":{\"rx_session\":%lu,\"latest_seq\":%lu,\"committed_seq\":%lu,\"rr_queued_total\":%lu,\"rr_puback_total\":%lu,\"inflight\":%u,\"ack_range_full_total\":%lu}",(unsigned long)d.rxSession,(unsigned long)d.lastLiveSeq,(unsigned long)d.commitCursor,(unsigned long)d.rrQueued,(unsigned long)d.rrAcked,d.inflight,(unsigned long)d.rangeFull);
 j.add(",\"queues\":{\"mqtt_outbox_bytes\":%u,\"mqtt_outbox_limit_bytes\":16000,\"receive\":%u,\"control\":%u,\"puback\":%u}",d.outboxBytes,d.receiveQueue,d.controlQueue,d.pubackQueue);
 j.add(",\"errors\":{\"mqtt_reject_total\":%lu,\"receive_drop_total\":%lu,\"control_drop_total\":%lu,\"puback_drop_total\":%lu,\"json_error_total\":%lu,\"crc_order_error_total\":%lu}",(unsigned long)d.mqttReject,(unsigned long)d.rxDrop,(unsigned long)d.controlDrop,(unsigned long)d.pubackDrop,(unsigned long)d.jsonError,(unsigned long)d.crcOrderError);
 j.add(",\"telemetry\":{\"wave_sent_total\":%lu,\"spectrum_sent_total\":%lu,\"visual_skipped_total\":%lu,\"visual_replaced_total\":%lu,\"diag_sent_total\":%lu,\"diag_skipped_total\":%lu,\"max_payload_bytes\":%lu}",(unsigned long)d.wave,(unsigned long)d.spectrum,(unsigned long)d.visualSkipped,(unsigned long)d.visualReplaced,(unsigned long)d.diagSent,(unsigned long)d.diagSkipped,(unsigned long)d.maxPayload);
 j.add(",\"memory\":{\"free_heap_bytes\":%lu,\"largest_internal_block_bytes\":%lu}}",(unsigned long)d.heap,(unsigned long)d.largest);
 return j.size();
}
}
