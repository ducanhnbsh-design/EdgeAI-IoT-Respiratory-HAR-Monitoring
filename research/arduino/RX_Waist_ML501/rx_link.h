#pragma once
#include "link_policy.h"
#include "csi_recovery.h"
static rr60net::RecoveryPolicy netRecovery;
static rr60net::CSIRecovery csiRecovery;
static uint64_t csiEnabledAt=0;static uint32_t csiSoftRecoveries=0;
static bool udpBound=false,netHaveSequence=false;
static uint32_t netGenerationSeen=0,netLastSeq=0,netLastBoot=0;
static uint64_t nextHello=0,nextReconnect=0,nextCsiRetry=0;
static void rxWiFiEvent(WiFiEvent_t event,WiFiEventInfo_t info){
  if(event==ARDUINO_EVENT_WIFI_STA_DISCONNECTED){portENTER_CRITICAL(&stateMux);++net.generation;++net.disconnectEvents;net.disconnectReason=info.wifi_sta_disconnected.reason;net.lastDisconnect=esp_timer_get_time();portEXIT_CRITICAL(&stateMux);}
}
static void rxCloseLink(){
  csiEnabled=false;esp_wifi_set_csi(false);udp.stop();udpBound=false;linked=false;netRecovery.disconnected();xQueueReset(csiQueue);
  portENTER_CRITICAL(&stateMux);net.udpReady=false;lastValidUDP=0;lastAcceptedCSI=0;portEXIT_CRITICAL(&stateMux);
}
static void rxBindUDP(uint64_t now){
  udp.stop();udpBound=udp.begin(PORT)==1;netRecovery.bindAttempt(now,udpBound);nextHello=now;
  portENTER_CRITICAL(&stateMux);++net.udpBinds;if(!udpBound)++net.bindFailures;net.udpReady=udpBound;portEXIT_CRITICAL(&stateMux);
}
static void rxEnableCSI(uint64_t now){
  nextCsiRetry=now+2000000ULL;memcpy(apMAC,WiFi.BSSID(),6);
  wifi_csi_config_t cfg{};cfg.lltf_en=true;cfg.htltf_en=false;cfg.stbc_htltf2_en=false;
  cfg.ltf_merge_en=false;cfg.channel_filter_en=false;cfg.manu_scale=false;cfg.shift=0;
  esp_err_t e=esp_wifi_set_csi_rx_cb(onCSI,nullptr);if(e==ESP_OK)e=esp_wifi_set_csi_config(&cfg);
  csiEnabled=e==ESP_OK;if(e==ESP_OK)e=esp_wifi_set_csi(true);csiEnabled=e==ESP_OK;csiError=e;if(csiEnabled)csiEnabledAt=now;
}
static void rxNetworkLoop(){
  uint64_t now=esp_timer_get_time();uint32_t generation;
  portENTER_CRITICAL(&stateMux);generation=net.generation;portEXIT_CRITICAL(&stateMux);
  bool online=WiFi.status()==WL_CONNECTED && WiFi.localIP()==IPAddress(192,168,4,2);
  if(generation!=netGenerationSeen){netGenerationSeen=generation;rxCloseLink();}
  if(!online){
    if(linked || udpBound)rxCloseLink();
    if(now>=nextReconnect){nextReconnect=now+10000000ULL;WiFi.reconnect();portENTER_CRITICAL(&stateMux);++net.reconnects;portEXIT_CRITICAL(&stateMux);}
    return;
  }
  if(!linked){linked=true;netRecovery.connected(now);rxBindUDP(now);nextCsiRetry=0;}
  if(!csiEnabled && now>=nextCsiRetry)rxEnableCSI(now);
  for(int budget=0;udpBound && budget<64;++budget){
    int n=udp.parsePacket();if(n<=0)break;
    bool peer=udp.remoteIP()==IPAddress(192,168,4,1) && udp.remotePort()==PORT;TestPacket p{};
    portENTER_CRITICAL(&stateMux);++net.udpAny;if(!peer)++net.badPeer;if(n!=(int)sizeof(p))++net.badLength;portEXIT_CRITICAL(&stateMux);
    if(!peer || n!=(int)sizeof(p)){while(udp.available())udp.read();continue;}
    if(udp.read((uint8_t*)&p,sizeof(p))!=(int)sizeof(p) || p.magic!=MAGIC){portENTER_CRITICAL(&stateMux);++net.badMagic;portEXIT_CRITICAL(&stateMux);continue;}
    bool forward=false;portENTER_CRITICAL(&stateMux);++counters.udp;
    if(!netHaveSequence || p.boot!=netLastBoot){if(netHaveSequence)++counters.reboots;netLastBoot=p.boot;netLastSeq=p.seq;netHaveSequence=true;forward=true;}
    else{int32_t step=(int32_t)(p.seq-netLastSeq);if(step>0){if(step>1)counters.gaps+=(uint32_t)(step-1);netLastSeq=p.seq;forward=true;}else if(step==0)++counters.duplicate;else ++counters.outOfOrder;}
    if(forward)lastValidUDP=now;portEXIT_CRITICAL(&stateMux);if(forward)netRecovery.packet(now);
  }
  uint64_t udpAt,csiAt;portENTER_CRITICAL(&stateMux);udpAt=lastValidUDP;csiAt=lastAcceptedCSI;portEXIT_CRITICAL(&stateMux);
  if(csiRecovery.due(now,linked,csiEnabled,csiEnabledAt,udpAt,csiAt)){
    csiRecovery.mark(now);++csiSoftRecoveries;csiEnabled=false;esp_wifi_set_csi(false);rxEnableCSI(now);
    Serial.printf("CSI_SOFT_RECOVERY count=%lu err=%d; UDP alive; WiFi unchanged\n",(unsigned long)csiSoftRecoveries,csiError);
  }
  auto action=netRecovery.due(now);
  if(action==rr60net::Recovery::RECONNECT_WIFI){netRecovery.forced(now);rxCloseLink();portENTER_CRITICAL(&stateMux);++net.forcedReconnects;portEXIT_CRITICAL(&stateMux);WiFi.disconnect(false,false);WiFi.reconnect();nextReconnect=now+10000000ULL;return;}
  if(action==rr60net::Recovery::BIND_UDP)rxBindUDP(now);
  if(udpBound && now>=nextHello){
    bool quiet=!lastValidUDP || now-lastValidUDP>1000000ULL;
    nextHello=now+(quiet?500000ULL:1000000ULL);Counters s=snapshot();char msg[128];uint8_t a=liveAction;if(a>=ACTION_COUNT)a=UNKNOWN_ACTION;
    int n=snprintf(msg,sizeof(msg),"HELLO_RX udp=%lu csi=%lu drop=%lu action=%s",(unsigned long)s.udp,(unsigned long)s.csi,(unsigned long)s.queueDrop,ACTION[a]);
    bool began=udp.beginPacket(IPAddress(192,168,4,1),PORT)==1;
    bool wrote=began && udp.write((const uint8_t*)msg,n)==(size_t)n;bool ended=began && udp.endPacket()==1;
    portENTER_CRITICAL(&stateMux);++net.helloAttempts;if(wrote && ended)++net.helloQueued;else ++net.helloFailed;portEXIT_CRITICAL(&stateMux);
  }
  portENTER_CRITICAL(&stateMux);net.socketRxErrors=udp.rxErrors();net.socketTxErrors=udp.txErrors();net.socketErrno=udp.lastError();portEXIT_CRITICAL(&stateMux);
}
static void rxSerialCommands(){
  static char command[40];static unsigned size=0;static bool overflow=false;
  for(int budget=0;budget<64 && Serial.available();++budget){
    int ch=Serial.read();if(ch<0)break;
    if(ch=='\r' || ch=='\n'){
      if(size && !overflow){command[size]=0;
        if(!strncmp(command,"TELEMETRY=",10)){
          const char *v=command+10;
          if(!strcmp(v,"AUTO") || !strcmp(v,"NORMAL") || !strcmp(v,"RESULT_ONLY")){
            rxtele::setMode(!strcmp(v,"RESULT_ONLY")?rxtele::RESULT_ONLY:!strcmp(v,"NORMAL")?rxtele::NORMAL:rxtele::AUTO);
            Serial.printf("TELEMETRY_MODE=%s; RR/SD unchanged\n",rxtele::modeName());
          }else Serial.println("TELEMETRY: AUTO / NORMAL / RESULT_ONLY");
          size=0;overflow=false;continue;
        }
        bool known=!strcmp(command,"CAL_SIT") || !strcmp(command,"CAL_STAND") || !strcmp(command,"CAL_ON") || !strcmp(command,"CAL_OFF") || !strcmp(command,"CAL_RESET") || !strcmp(command,"HAR_DUMP_ON") || !strcmp(command,"HAR_DUMP_OFF") || !strcmp(command,"CSI_WAVE_ON") || !strcmp(command,"CSI_WAVE_OFF");
        if(known){portENTER_CRITICAL(&stateMux);strncpy(harPendingCommand,command,sizeof(harPendingCommand)-1);portEXIT_CRITICAL(&stateMux);}}
      size=0;overflow=false;
    }else if(size<sizeof(command)-1 && !overflow)command[size++]=(char)ch;else overflow=true;
  }
}
