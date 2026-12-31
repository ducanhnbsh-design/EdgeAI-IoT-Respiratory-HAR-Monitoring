#pragma once
#include "telemetry_json.h"
struct ReceivedWave{tele::Wave packet;uint32_t arrived=0;};
struct ReceivedSpectrum{tele::Spectrum packet;uint32_t arrived=0;};
struct ReceivedSpectrumStatus{tele::SpectrumStatus packet;uint32_t arrived=0;};
static QueueHandle_t waveQ=nullptr,spectrumQ=nullptr,spectrumStatusQ=nullptr;
static tele::Assembler waveAssembler,spectrumAssembler;
static volatile uint32_t telemetryRxReplaced=0;
static uint32_t wavePublished=0,spectrumPublished=0,telemetrySkipped=0,telemetryJsonErrors=0;
static uint32_t lastPayloadBytes=0,maxPayloadBytes=0,deliveryRangeFull=0;
static char telemetryJson[mqttv2::TELEMETRY_CAPACITY];
static void onTelemetryNotify(NimBLERemoteCharacteristic *,uint8_t *data,size_t n,bool){
 if(n<=sizeof(tele::Fragment))return;tele::Fragment f;memcpy(&f,data,sizeof(f));
 const uint32_t now=millis();
 if(f.kind==tele::WAVE){
  static ReceivedWave r;
  if(waveAssembler.feed(data,n,now,&r.packet,sizeof(r.packet),r.arrived)){
   if(r.packet.n!=10 || r.packet.dtMs!=100 || r.packet.channel!=8)return;
   for(const auto &p:r.packet.point)if(p.csiCount>5 || p.accCount>5)return;
   if(uxQueueMessagesWaiting(waveQ))telemetryRxReplaced=telemetryRxReplaced+1;xQueueOverwrite(waveQ,&r);
  }
 }else if(f.kind==tele::SPECTRUM){
  static ReceivedSpectrum r;
  if(spectrumAssembler.feed(data,n,now,&r.packet,sizeof(r.packet),r.arrived)){
   if(r.packet.bins!=137 || r.packet.samples>600 || r.packet.channel!=8)return;
   if(uxQueueMessagesWaiting(spectrumQ))telemetryRxReplaced=telemetryRxReplaced+1;xQueueOverwrite(spectrumQ,&r);
  }
 }else if(f.kind==tele::SPECTRUM_STATUS){
  static ReceivedSpectrumStatus r;
  if(spectrumAssembler.feed(data,n,now,&r.packet,sizeof(r.packet),r.arrived)){
   if(uxQueueMessagesWaiting(spectrumStatusQ))telemetryRxReplaced=telemetryRxReplaced+1;xQueueOverwrite(spectrumStatusQ,&r);
  }
 }
}
static void telemetryService(){
 // Both queues are length one. Do not spend a visualization slot before a live result.
 if(liveResultPending || uxQueueMessagesWaiting(receiveQ))return;
 if(haveBulkEnqueue && uint32_t(millis()-lastBulkEnqueueMs)<120)return;
 static uint32_t waveSession=0,waveSeq=0,spectrumSession=0,spectrumSeq=0;
 ReceivedWave w;
 if(xQueueReceive(waveQ,&w,0)==pdTRUE){
  uint32_t age=uint32_t(millis()-w.arrived)+w.packet.h.ageMs;
  bool duplicate=w.packet.h.session==waveSession && !tele::newer(w.packet.h.seq,waveSeq);
  if(!duplicate && (!activeSession || w.packet.h.session==activeSession)){waveSession=w.packet.h.session;waveSeq=w.packet.h.seq;}
  if(duplicate || age>=2500 || (activeSession && w.packet.h.session!=activeSession) || !mqttOnline || !mqtt || esp_mqtt_client_get_outbox_size(mqtt)>4096){++telemetrySkipped;}
  else {
   size_t n=mqttv2::waveJson(w.packet,age,mqttContext(),telemetryJson,sizeof(telemetryJson));
   if(!n)++telemetryJsonErrors;
   else if(esp_mqtt_client_enqueue(mqtt,config.topic,telemetryJson,(int)n,0,0,true)>=0){++wavePublished;lastBulkEnqueueMs=millis();haveBulkEnqueue=true;lastPayloadBytes=n;if(n>maxPayloadBytes)maxPayloadBytes=n;}
   else ++telemetrySkipped;
  }
 }
 serviceBuzzer();
 if(haveBulkEnqueue && uint32_t(millis()-lastBulkEnqueueMs)<120)return;
 static ReceivedSpectrumStatus notice;
 if(xQueueReceive(spectrumStatusQ,&notice,0)==pdTRUE){
  uint32_t age=uint32_t(millis()-notice.arrived)+notice.packet.h.ageMs;
  bool duplicate=notice.packet.h.session==spectrumSession && !tele::newer(notice.packet.h.seq,spectrumSeq);
  if(duplicate || age>=6500 || (activeSession && notice.packet.h.session!=activeSession) || !mqttOnline || !mqtt || esp_mqtt_client_get_outbox_size(mqtt)>2048){++telemetrySkipped;}
  else{
   spectrumSession=notice.packet.h.session;spectrumSeq=notice.packet.h.seq;
   size_t n=mqttv2::spectrumStatusJson(notice.packet,age,mqttContext(),telemetryJson,sizeof(telemetryJson));
   if(!n)++telemetryJsonErrors;
   else if(esp_mqtt_client_enqueue(mqtt,config.topic,telemetryJson,(int)n,0,0,true)>=0){++spectrumPublished;lastBulkEnqueueMs=millis();haveBulkEnqueue=true;lastPayloadBytes=n;if(n>maxPayloadBytes)maxPayloadBytes=n;}
   else ++telemetrySkipped;
  }
 }
 if(haveBulkEnqueue && uint32_t(millis()-lastBulkEnqueueMs)<120)return;
 static ReceivedSpectrum s;
 if(xQueueReceive(spectrumQ,&s,0)==pdTRUE){
  uint32_t age=uint32_t(millis()-s.arrived)+s.packet.h.ageMs;
  bool duplicate=s.packet.h.session==spectrumSession && !tele::newer(s.packet.h.seq,spectrumSeq);
  if(!duplicate && (!activeSession || s.packet.h.session==activeSession)){spectrumSession=s.packet.h.session;spectrumSeq=s.packet.h.seq;}
  if(duplicate || age>=6500 || (activeSession && s.packet.h.session!=activeSession) || !mqttOnline || !mqtt || esp_mqtt_client_get_outbox_size(mqtt)>2048){++telemetrySkipped;}
  else{
   size_t n=mqttv2::spectrumJson(s.packet,age,mqttContext(),telemetryJson,sizeof(telemetryJson));
   if(!n)++telemetryJsonErrors;
   else if(esp_mqtt_client_enqueue(mqtt,config.topic,telemetryJson,(int)n,0,0,true)>=0){++spectrumPublished;lastBulkEnqueueMs=millis();haveBulkEnqueue=true;lastPayloadBytes=n;if(n>maxPayloadBytes)maxPayloadBytes=n;}
   else ++telemetrySkipped;
  }
 }
}
