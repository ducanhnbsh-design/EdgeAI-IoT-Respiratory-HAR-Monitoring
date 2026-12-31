#pragma once
#include "model_wire.h"
#include <NimBLEDevice.h>
#include <SD.h>
#include <SPI.h>
#include "edge_protocol.h"
#include "rr_status.h"
// Pins from the provided schematic. UWB shares SPI: GPIO26 must be deselected.
struct RawLogRecord{uint64_t time;Sample sample;};
static_assert(sizeof(RawLogRecord)==32,"RAW4 record");
static QueueHandle_t edgeRawQ,edgeLogQ,edgeLiveQ,edgeHistoryQ,edgeRequestQ;
static uint32_t edgeSession=0,edgeSequence=0;
static volatile uint32_t edgeRawDrop=0,edgeLogDrop=0,edgeLiveDrop=0,edgeNotifyFail=0,edgeSdErrors=0,edgeAckSession=0,edgeAckSeq=0;
static volatile bool edgeSdReady=false,edgeSdFileFault=false,edgeConnected=false,edgeSubscribed=false;
static NimBLECharacteristic *edgeData=nullptr;
static uint64_t edgePoseSince=0,edgeProfileSince=0,edgeLastHar=0,edgeLastPublish=0;
static uint8_t edgeAction=9,edgeProfile=9;
static volatile uint16_t edgeTelemetryMtu=23;
static volatile uint32_t edgeFastResults=0,edgeLegacyResults=0;
static volatile bool edgeTelemetrySubscribed=false;
static void edgeObserveHAR(uint64_t){
 portENTER_CRITICAL(&stateMux);uint64_t t=harTelemetry.time;uint8_t a=liveAction;
 if(!t){edgeAction=edgeProfile=9;edgePoseSince=edgeProfileSince=edgeLastHar=0;}
 else if(t!=edgeLastHar){uint8_t group=edge::profile(a);bool gap=edgeLastHar && t-edgeLastHar>1500000ULL;if(gap || a!=edgeAction || !edgePoseSince)edgePoseSince=t;if(gap || group!=edgeProfile || !edgeProfileSince)edgeProfileSince=t;edgeAction=a;edgeProfile=group;edgeLastHar=t;}
 portEXIT_CRITICAL(&stateMux);
}
static edge::Packet edgeBase(uint64_t t){
 edge::Packet p;p.session=edgeSession;p.seq=++edgeSequence;p.clock=(uint32_t)(t/1000);
 uint64_t pose,group,har;uint8_t a;
 portENTER_CRITICAL(&stateMux);pose=edgePoseSince;group=edgeProfileSince;har=edgeLastHar;a=edgeAction;portEXIT_CRITICAL(&stateMux);
 p.action=a;if(har && t>=har && t-har<2000000ULL && edge::profile(a)!=9){p.poseS=pose && t>=pose?edge::u16((t-pose)/1e6):0;p.profileS=group && t>=group?edge::u16((t-group)/1e6):0;if(p.poseS>=15)p.flags|=edge::STABLE;if(p.profileS>=60)p.flags|=edge::PURE;}return p;
}
static void edgeQueuePacket(edge::Packet p){edge::seal(p);edgeLastPublish=esp_timer_get_time();if(xQueueSend(edgeLogQ,&p,0)!=pdTRUE)++edgeLogDrop;if(xQueueSend(edgeLiveQ,&p,0)!=pdTRUE)++edgeLiveDrop;}
static void edgePublishReport(const RespReport &r){
 edge::Packet p=edgeBase(r.expectedAt);p.type=edge::RESULT;p.reserved=rrstatus::pack(r.rr.reason);p.ageMs=edge::u16((esp_timer_get_time()-r.expectedAt)/1000.f);p.sourceAge=edge::u16(fmaxf(r.udpAgeMs,r.acceptedAgeMs));
 p.raw=edge::encode(r.rawRR);p.display=edge::encode(r.rr.bpm);p.csi=edge::u16(r.csiPercent*10);p.acc=edge::u16(r.accPercent*10);p.gapMs=edge::u16(r.longestEmpty*1000);p.filterDs=edge::u16(r.filterGoodSeconds*10);p.quality=!strcmp(r.inputQuality,"GOOD")?2:(!strcmp(r.inputQuality,"DEGRADED")?1:0);p.flags|=edge::READY;
 if(r.rr.valid)p.flags|=edge::VALID;if(r.post.held)p.flags|=edge::HELD;
 if(r.rr.valid && linked && r.udpAgeMs<3000 && r.acceptedAgeMs<3000 && p.ageMs<3000)p.flags|=edge::FRESH;
 // Physical input quality is separate from the legacy motion-based label.
 // These are engineering gates, not confidence or a validated medical score.
 if(r.rr.valid && r.csiPercent>=75 && r.accPercent>=80 && r.nonemptyPercent>=90 && r.longestEmpty<=.15f && r.filterBadBins==0)p.flags|=edge::SIGNAL;
 edgeQueuePacket(p);
}
static void edgePublishWaiting(){uint64_t t=esp_timer_get_time();if(t-edgeLastPublish>=1000000ULL){edge::Packet p=edgeBase(t);p.reserved=rrstatus::pack("CHUA_DU_60_GIAY");p.ageMs=0;edgeQueuePacket(p);}}
static void edgeLogRaw(const Sample &s,uint64_t t){RawLogRecord r{t,s};if(xQueueSend(edgeRawQ,&r,0)!=pdTRUE)++edgeRawDrop;}
class EdgeServerCallbacks:public NimBLEServerCallbacks{
 void onConnect(NimBLEServer *s,NimBLEConnInfo &c)override{if(s->getConnectedCount()>1){s->disconnect(c.getConnHandle());return;}edgeConnected=true;edgeTelemetryMtu=c.getMTU();s->updateConnParams(c.getConnHandle(),80,160,0,600);}
 void onMTUChange(uint16_t mtu,NimBLEConnInfo &)override{edgeTelemetryMtu=mtu;}
 void onDisconnect(NimBLEServer *s,NimBLEConnInfo &,int)override{if(!s->getConnectedCount()){edgeConnected=false;edgeSubscribed=false;edgeTelemetrySubscribed=false;edgeTelemetryMtu=23;}}
};
class EdgeDataCallbacks:public NimBLECharacteristicCallbacks{void onSubscribe(NimBLECharacteristic *,NimBLEConnInfo &,uint16_t v)override{edgeSubscribed=(v&1)!=0;}};
class EdgeControlCallbacks:public NimBLECharacteristicCallbacks{
 void onWrite(NimBLECharacteristic *c,NimBLEConnInfo &)override{auto v=c->getValue();if(v.size()!=sizeof(edge::Command))return;edge::Command cmd;memcpy(&cmd,v.data(),sizeof(cmd));if(!edge::valid(cmd))return;if(cmd.op==edge::ACK){edgeAckSession=cmd.session;edgeAckSeq=cmd.seq;}else xQueueOverwrite(edgeRequestQ,&cmd);}
};
#include "rx_telemetry_ble.h"
static EdgeServerCallbacks edgeServerCallbacks;static EdgeDataCallbacks edgeDataCallbacks;static EdgeControlCallbacks edgeControlCallbacks;
static bool edgeNotify(edge::Packet p){
 uint64_t t=esp_timer_get_time();uint32_t age=(uint32_t)(t/1000)-p.clock;p.ageMs=age>65534?65534:(uint16_t)age;
 if(p.type!=edge::HISTORY){uint64_t udpTime,csiTime;portENTER_CRITICAL(&stateMux);udpTime=lastValidUDP;csiTime=lastAcceptedCSI;portEXIT_CRITICAL(&stateMux);p.sourceAge=udpTime && csiTime?(uint32_t)((t-std::min(udpTime,csiTime))/1000):0xffffffff;if(!linked || p.sourceAge>=3000)p.flags&=~edge::FRESH;}
 if(p.type!=edge::HISTORY && age>=3000)p.type=edge::HISTORY;
 if(age>=3000 || p.session!=edgeSession)p.flags&=~edge::FRESH;
 if(p.session!=edgeSession)p.ageMs=65535;
 edge::seal(p);
 if(edgeTelemetryMtu>=sizeof(p)+3){++edgeFastResults;return edgeData->notify((uint8_t*)&p,sizeof(p));}
 ++edgeLegacyResults;
 for(uint8_t i=0;i<4;++i){edge::Chunk c;c.seq=p.seq;c.index=i;memcpy(c.data,(uint8_t*)&p+12*i,12);if(!edgeData->notify((uint8_t*)&c,sizeof(c)))return false;vTaskDelay(pdMS_TO_TICKS(4));}return true;
}
static void edgeBleTask(void *){
 uint32_t lastHistory=0;
 for(;;){
  if(!edgeConnected || !edgeSubscribed){edgeTelemetryService();vTaskDelay(pdMS_TO_TICKS(100));continue;}
  edge::Packet p;bool live=xQueueReceive(edgeLiveQ,&p,0)==pdTRUE;
  bool history=false;
  if(!live && millis()-lastHistory>=500 && uxQueueMessagesWaiting(rxtele::waveQ)==0){
   history=xQueueReceive(edgeHistoryQ,&p,0)==pdTRUE;if(history)lastHistory=millis();
  }
  if(live || history){
   if(live && uint32_t(millis()-p.clock)>=3000)continue;
   for(int attempt=0;attempt<2 && edgeConnected;++attempt){
    if(!edgeNotify(p)){++edgeNotifyFail;vTaskDelay(pdMS_TO_TICKS(30));continue;}
    if(!live)break;
    uint32_t start=millis();while(edgeConnected && millis()-start<300){if(edgeAckSession==p.session && int32_t(edgeAckSeq-p.seq)>=0)break;vTaskDelay(pdMS_TO_TICKS(10));}
    if(edgeAckSession==p.session && int32_t(edgeAckSeq-p.seq)>=0)break;if(attempt==1)++edgeNotifyFail;
   }
  }
  edgeTelemetryService();vTaskDelay(pdMS_TO_TICKS(2));
 }
}
static void edgeStorageTask(void *){
 File raw,results,replay;uint8_t block[512];size_t used=0;uint32_t nextMount=0,lastFlush=0;char path[48];edge::Command request;uint32_t replayFrom=0;edge::Packet waiting;bool haveWaiting=false;
 pinMode(backup_board::SD_CS,OUTPUT);digitalWrite(backup_board::SD_CS,HIGH);SPI.begin(backup_board::SD_SCK,backup_board::SD_MISO,backup_board::SD_MOSI,backup_board::SD_CS);
 for(;;){
  if(!edgeSdReady && !edgeSdFileFault && int32_t(millis()-nextMount)>=0){nextMount=millis()+10000;if(SD.begin(backup_board::SD_CS,SPI,backup_board::SD_HZ)){snprintf(path,sizeof(path),"/raw_%08lx.bin",(unsigned long)edgeSession);raw=SD.open(path,FILE_APPEND);snprintf(path,sizeof(path),"/rr_%08lx.bin",(unsigned long)edgeSession);results=SD.open(path,FILE_APPEND);edgeSdReady=raw && results;
    if(edgeSdReady && ((raw.size() && (raw.size()<16 || (raw.size()-16)%32)) || results.size()%48)){edgeSdFileFault=true;edgeSdReady=false;}
    if(edgeSdReady && !raw.size()){struct __attribute__((packed)) Header{char magic[4];uint16_t bytes,fs;uint32_t session,reserved;}h{{'R','A','W','4'},32,50,edgeSession,0};if(raw.write((uint8_t*)&h,sizeof(h))!=sizeof(h)){edgeSdReady=false;edgeSdFileFault=true;}}
   }if(!edgeSdReady){++edgeSdErrors;raw.close();results.close();SD.end();}}
  edge::Packet p;for(int i=0;i<8 && xQueueReceive(edgeLogQ,&p,0)==pdTRUE;++i){if(!edgeSdReady){++edgeLogDrop;continue;}if(results.write((uint8_t*)&p,sizeof(p))!=sizeof(p)){++edgeSdErrors;edgeSdReady=false;}}
  RawLogRecord r;for(int i=0;i<16 && xQueueReceive(edgeRawQ,&r,0)==pdTRUE;++i){if(!edgeSdReady){++edgeRawDrop;continue;}memcpy(block+used,&r,sizeof(r));used+=sizeof(r);if(used==512){if(raw.write(block,used)!=used){++edgeSdErrors;edgeSdReady=false;}used=0;}}
  if(edgeSdReady && millis()-lastFlush>=2000){if(used){if(raw.write(block,used)!=used){++edgeSdErrors;edgeSdReady=false;}used=0;}raw.flush();results.flush();lastFlush=millis();}
  if(!edgeSdReady){used=0;raw.close();results.close();replay.close();SD.end();}
  if(xQueueReceive(edgeRequestQ,&request,0)==pdTRUE && edgeSdReady){replay.close();haveWaiting=false;snprintf(path,sizeof(path),"/rr_%08lx.bin",(unsigned long)request.session);results.flush();replay=SD.open(path,FILE_READ);replayFrom=request.seq;}
  if(replay && edgeSdReady){for(int i=0;i<64;++i){if(!haveWaiting){if(replay.read((uint8_t*)&waiting,sizeof(waiting))!=(int)sizeof(waiting)){replay.close();break;}if(!edge::valid(waiting) || waiting.seq<replayFrom)continue;waiting.type=edge::HISTORY;edge::seal(waiting);haveWaiting=true;}if(xQueueSend(edgeHistoryQ,&waiting,0)!=pdTRUE)break;haveWaiting=false;}}
  vTaskDelay(pdMS_TO_TICKS(5));
 }
}
static void edgeBegin(){
 edgeSession=esp_random();if(!edgeSession)edgeSession=1;
 rxtele::begin(edgeSession);if(!rxtele::waveQ || !rxtele::spectrumQ || !rxtele::spectrumStatusQ)fatal("TELEMETRY_QUEUE_RAM");
 edgeRawQ=xQueueCreate(128,sizeof(RawLogRecord));edgeLogQ=xQueueCreate(64,sizeof(edge::Packet));edgeLiveQ=xQueueCreate(16,sizeof(edge::Packet));edgeHistoryQ=xQueueCreate(8,sizeof(edge::Packet));edgeRequestQ=xQueueCreate(1,sizeof(edge::Command));if(!edgeRawQ || !edgeLogQ || !edgeLiveQ || !edgeHistoryQ || !edgeRequestQ)fatal("EDGE_QUEUE_RAM");
 NimBLEDevice::init(edge::NAME);NimBLEDevice::setMTU(185);auto *server=NimBLEDevice::createServer();server->setCallbacks(&edgeServerCallbacks,false);server->advertiseOnDisconnect(true);auto *service=server->createService(edge::SERVICE);edgeData=service->createCharacteristic(edge::DATA,NIMBLE_PROPERTY::NOTIFY,sizeof(edge::Packet));edgeData->setCallbacks(&edgeDataCallbacks);auto *control=service->createCharacteristic(edge::CONTROL,NIMBLE_PROPERTY::WRITE|NIMBLE_PROPERTY::WRITE_NR,16);control->setCallbacks(&edgeControlCallbacks);edgeTelemetry=service->createCharacteristic(tele::UUID,NIMBLE_PROPERTY::NOTIFY,tele::MAX_NOTIFY);edgeTelemetry->setCallbacks(&edgeTelemetryCallbacks);// Metadata READ: chuong trinh ESP3 moi doc ID that tu RX.
 auto *models=service->createCharacteristic(mlwire::UUID,NIMBLE_PROPERTY::READ,mlwire::WIRE_LENGTH);
 char modelWire[mlwire::WIRE_SIZE];if(mlwire::format(modelWire,sizeof(modelWire),RR_MODEL_ID,HAR4_MODEL_ID))models->setValue((const uint8_t*)modelWire,mlwire::WIRE_LENGTH);
 service->start();auto *adv=NimBLEDevice::getAdvertising();adv->addServiceUUID(edge::SERVICE);adv->enableScanResponse(true);adv->setName(edge::NAME);adv->setMinInterval(320);adv->setMaxInterval(480);if(!adv->start())fatal("BLE_ADVERTISING");
 if(xTaskCreatePinnedToCore(edgeStorageTask,"sd_writer",6144,nullptr,1,nullptr,0)!=pdPASS || xTaskCreatePinnedToCore(edgeBleTask,"ble_output",4096,nullptr,1,nullptr,0)!=pdPASS)fatal("EDGE_TASK_RAM");
 Serial.printf("EDGE_V4 session=%08lx BLE=%s MAC=%s | SD_CS=5 SPI_SCK=4 MISO=7 MOSI=6 | result=1Hz\n",(unsigned long)edgeSession,edge::NAME,NimBLEDevice::getAddress().toString().c_str());
}
static void edgeDiagnostics(){
 Serial.printf("EDGE_V10 mode=%s CSI_slots_last_s=%u/50 RR_fast=%lu RR_legacy=%lu wave_suppressed=%lu spectrum_suppressed=%lu compact_status=%lu\n",rxtele::modeName(),(unsigned)rxtele::lastSecondCsiSlots,(unsigned long)edgeFastResults,(unsigned long)edgeLegacyResults,(unsigned long)rxtele::waveSuppressed,(unsigned long)rxtele::spectrumSuppressed,(unsigned long)rxtele::statusPublished);Serial.printf("TELEMETRY_RX waveform=10Hz/1s spectrum=137bins/5s | MTU=%u subscribed=%u wave_replaced=%lu spectrum_replaced=%lu notify_fail=%lu expired=%lu\n",edgeTelemetryMtu,edgeTelemetrySubscribed,(unsigned long)rxtele::waveReplaced,(unsigned long)rxtele::spectrumReplaced,(unsigned long)rxtele::notifyFailed,(unsigned long)rxtele::expired);Serial.printf("EDGE_IO BLE=%u subscribed=%u SD=%u | raw_drop=%lu result_log_drop=%lu BLE_queue_drop=%lu notify_fail=%lu SD_errors=%lu SD_file_fault=%u | live_queue=%u raw_queue=%u\n",edgeConnected,edgeSubscribed,edgeSdReady,(unsigned long)edgeRawDrop,(unsigned long)edgeLogDrop,(unsigned long)edgeLiveDrop,(unsigned long)edgeNotifyFail,(unsigned long)edgeSdErrors,edgeSdFileFault,(unsigned)uxQueueMessagesWaiting(edgeLiveQ),(unsigned)uxQueueMessagesWaiting(edgeRawQ));}
