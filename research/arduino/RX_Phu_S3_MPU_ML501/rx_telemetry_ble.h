#pragma once
// One bounded notification per service call; RR frames can preempt this stream.
static NimBLECharacteristic *edgeTelemetry=nullptr;
class EdgeTelemetryCallbacks:public NimBLECharacteristicCallbacks {
 void onSubscribe(NimBLECharacteristic *,NimBLEConnInfo &,uint16_t v)override{edgeTelemetrySubscribed=(v&1)!=0;}
};
static EdgeTelemetryCallbacks edgeTelemetryCallbacks;
static void edgeTelemetryService(){
 static uint8_t frame[tele::MAX_FRAME]{};static size_t bytes=0;static uint8_t index=0;
 static uint16_t transferMtu=23;static uint32_t lastSent=0;
 if(!edgeConnected || !edgeTelemetrySubscribed || !edgeTelemetry || rxtele::mode==rxtele::RESULT_ONLY){bytes=0;return;}
 if(bytes && ((tele::Header*)frame)->kind==tele::SPECTRUM && uxQueueMessagesWaiting(rxtele::waveQ)){bytes=0;rxtele::spectrumReplaced=rxtele::spectrumReplaced+1;}
 if(!bytes){
  if(xQueueReceive(rxtele::waveQ,frame,0)==pdTRUE)bytes=sizeof(tele::Wave);
  else if(xQueueReceive(rxtele::spectrumStatusQ,frame,0)==pdTRUE)bytes=sizeof(tele::SpectrumStatus);
  else if(edgeTelemetryMtu>=64 && xQueueReceive(rxtele::spectrumQ,frame,0)==pdTRUE)bytes=sizeof(tele::Spectrum);
  else return;
  auto *h=(tele::Header*)frame;uint32_t age=(uint32_t)(esp_timer_get_time()/1000)-h->sourceMs;
  if(age>(h->kind==tele::WAVE?1500U:6000U)){bytes=0;rxtele::expired=rxtele::expired+1;return;}
  h->ageMs=(uint16_t)age;uint32_t crc=tele::crc32(frame,bytes-4);memcpy(frame+bytes-4,&crc,4);
  transferMtu=edgeTelemetryMtu;index=0;
 }
 if(uint32_t(millis()-lastSent)<12)return;
 uint8_t fragment[tele::MAX_NOTIFY];size_t n=tele::makeFragment(frame,bytes,transferMtu,index,fragment);
 if(!n){bytes=0;return;}
 lastSent=millis();
 if(!edgeTelemetry->notify(fragment,n)){bytes=0;rxtele::notifyFailed=rxtele::notifyFailed+1;return;}
 tele::Fragment f;memcpy(&f,fragment,sizeof(f));if(++index>=f.total)bytes=0;
}
