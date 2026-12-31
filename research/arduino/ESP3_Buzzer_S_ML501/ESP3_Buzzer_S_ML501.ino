/* ESP3 MOI cho RX ML501: doc ID RR/HAR tu characteristic BLE READ.
 * Khong ghi cung ID mo hinh cu. Khong co metadata -> model=null.
 * History khong gan ID cua phien hien tai cho du lieu trong SD cu.
 * Giu coi S -> GPIO4 va chinh sach RR/nga tu ESP3_Buzzer_S.
 */
/* ESP3 MOI: module coi S / + / -; khong thay file ESP3 cu.
 * S la Signal, noi GPIO4; '-' noi GND. '+' phai theo dinh muc module da xac nhan.
 * Anh khong cho biet dien ap/muc kich: mac dinh thu ACTIVE_HIGH, KHONG tu nhan dien.
 * Neu keu luc buzzer=0: ngat S, chon BUZZER=4,ACTIVE_LOW; SAVE; RESTART.
 * Doi voi module kich HIGH: BUZZER=4,ACTIVE_HIGH; SAVE; RESTART.
 * Logic GPIO 3,3 V: khong dua 5 V nguoc vao GPIO. Can mach dem neu khong tuong thich.
 * RR: NAM>21, NGOI>23.5, DUNG>24.5, DI_BO>26; NGA 200ms ON/OFF trong 10s.
 * Dung NVS bs_* rieng cho coi; giu Wi-Fi/MQTT va giao thuc BLE da thong nhat.
 * Nen kiem tra module voi nguon/logic phu hop truoc khi noi vao ESP3.
 */
/*
 * ESP3: nhận kết quả và biểu đồ BLE từ một RX, chuyển lên một topic MQTT.
 * Sửa Wi-Fi, MQTT host/topic và vị trí đeo trong phần cấu hình bên dưới.
 * Hàng đợi có giới hạn; ưu tiên kết quả mới, không gửi toàn bộ CSI thô 50 Hz.
 * Còi GPIO4 dùng chính sách hiện có: RR vượt ngưỡng và cảnh báo ngã riêng.
 * MQTT dùng topic edgeRR; trạng thái/hành động là tiếng Việt in hoa không dấu.
 * setup(): khởi tạo; loop()/các tác vụ: BLE, Wi-Fi, MQTT và còi không chặn.
 * Các file .h cùng thư mục chứa giao thức, xử lý telemetry, JSON và MQTT.
 */
/*
 ESP3_Buzzer_S.ino - CSI/RR MQTT 2.0: mo cung cac file .h trong thu muc nay.
 Arduino-ESP32 3.0.7, NimBLE-Arduino by h2zero 2.3.6.
 Board: ESP32 Dev Module; Partition Scheme: Huge APP (3MB No OTA).
 Phai xac nhan board co flash >=4 MB. Serial Monitor: 115200, New Line.

 1. Dien WIFI_SSID va WIFI_PASSWORD ngay ben duoi. SSID rong thi dung NVS.
 2. Module coi 3 chan: S/IN -> IO4/GPIO4, GND -> GND ESP3;
    VCC -> nguon dung dinh muc module. Khong suy ra VCC tu so chan.
    Module phai tuong thich tin hieu logic 3.3V; khong dua 5V vao GPIO4.
 3. Mac dinh thu ACTIVE_HIGH; chua xac minh muc kich module.
    Lan dau nap ban nay bo qua mode cu, dung NVS bs_mode rieng.
    Neu module kich HIGH: BUZZER=4,ACTIVE_HIGH -> SAVE -> doi DA_LUU -> RESTART.
    Neu module kich LOW:  BUZZER=4,ACTIVE_LOW  -> SAVE -> doi DA_LUU -> RESTART.
    BUZZER=OFF -> SAVE -> RESTART van giu GPIO o muc tat dung loai da chon.
 4. RR_DISPLAY: NAM >21; NGOI >23.5; DUNG >24.5; DI_BO >26.
    CHUA_RO/CHAY_BO khong tu gan nguong cua tu the khac.
    Toi da 5 giay/dot; Chi tai kich sau khi RR <= nguong -0.5 trong 5s lien tuc (chinh sach ky thuat).
    Khong cho chat luong CSI, tuoi tu the hay RR60 profile tren ESP3.
    NA, ban tin cu/lich su/lap khong kich coi RR; mat BLE thi ngung coi RR.
    Canh bao NGA (action=8) rieng: bat 200ms, tat 200ms, tong 10 giay.
    NGA uu tien hon RR va khong can doi RR60/CSI hay RR hop le.
    Da nhan NGA thi hoan tat chuoi 10s ke ca BLE tam ngat.
    Nhan lai NGA/ban tin lap khong keo dai 10s. Can 5s nhan nhan 0..4
    lien tuc (va het chuoi dang keu) de cho phep mot dot nga moi.
    DANG_NGA (7) chua kich canh bao NGA. NAM thong thuong khong kich.
    Nhan NGA la dau ra FSM co san cua RX; khong phai bo phat hien nga moi.
 5. MQTT DUY NHAT edgeRR: version=2.0; type=result/wave/spectrum/diag/status/history.
    Tuong thich giao thuc RX V10 da kem; TX/RX giu nguyen.
    Chi can nap lai ESP3 neu dang dung ban V10 tuong thich. Khong huan luyen lai. Khong beep khi setup.

 Chi khoi tao muc OFF som hon trong setup; phan mem khong kiem soat GPIO
 trong luc reset/ROM boot. Chua thu coi/module tren board that.
*/
// ESP32 goc. Arduino-ESP32 3.0.7; NimBLE-Arduino 2.3.6.
#include <Arduino.h>
#include <WiFi.h>
#include <Preferences.h>
#include <NimBLEDevice.h>
#include <mqtt_client.h>
#include <esp_heap_caps.h>
#include <esp_system.h>
#include <driver/gpio.h>
#include <time.h>
#if !CONFIG_IDF_TARGET_ESP32 && !CONFIG_IDF_TARGET_ESP32S3
#error "Chon ESP32 Dev Module hoac ESP32S3 Dev Module theo phan cung ESP3."
#endif
// ==================== SUA WI-FI TAI DAY ====================
namespace user_wifi {
static constexpr char WIFI_SSID[] = "YOUR_WIFI_SSID";      // Ten Wi-Fi 2.4 GHz cua ESP3.
static constexpr char WIFI_PASSWORD[] = "YOUR_WIFI_PASSWORD";  // Mat khau; khong duoc in ra Serial.
static constexpr bool WIFI_IN_CODE = WIFI_SSID[0] != '\0';
static_assert(sizeof(WIFI_SSID)<=33,"Ten Wi-Fi toi da 32 byte UTF-8.");
static_assert(sizeof(WIFI_PASSWORD)<=65,"Mat khau Wi-Fi toi da 64 byte.");
}
// ==================== SUA MQTT / THIET BI TAI DAY ====================
namespace mqtt_settings {
// true: cac gia tri MQTT trong code duoc uu tien hon NVS cu.
// false: dung NVS/Serial; cac gia tri nay chi la mac dinh khi NVS chua co.
static constexpr bool USE_CODE_MQTT = true;
static constexpr char HOST[] = "127.0.0.1";
static constexpr uint16_t PORT = 1883;
static constexpr char TOPIC[] = "edgeRR";
static constexpr char USERNAME[] = "";
static constexpr char PASSWORD[] = "";
static constexpr char DEVICE_ID[] = "ESP32_01";
static constexpr char POSITION[] = "Waist"; // Sua theo vi tri gan thuc te: Waist / Chest.
static constexpr bool ENABLE_NTP = true; // Khong doi NTP duoc thi timestamp=null.
static constexpr char NTP_SERVER_1[] = "pool.ntp.org";
static constexpr char NTP_SERVER_2[] = "time.google.com";
}
namespace buzzer_config {
static constexpr int8_t GPIO = 4;
// 2=ACTIVE_LOW (module kich LOW), 1=ACTIVE_HIGH, 3=PASSIVE.
// Chan S la dau vao tin hieu; chua xac minh muc kich module.
// Chua xac minh ma/module thuc te. Co the doi qua lenh BUZZER tren Serial.
static constexpr uint8_t DEFAULT_MODE = 1; // Thu ACTIVE_HIGH; anh khong xac minh duoc muc kich.
static constexpr uint16_t DEFAULT_HZ = 2000;
}
namespace buzzer_driver {
inline uint8_t level(uint8_t mode,bool on);
inline uint8_t level(uint8_t mode,bool on){return mode==2?(on?0:1):(on?1:0);}
}

// BEGIN_EMBEDDED_PROTOCOL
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
inline uint32_t crc32(const void *data,size_t n);
inline void seal(Packet &p);
inline void seal(Command &p);
inline bool valid(const Packet &p);
inline bool valid(const Command &p);
inline uint16_t u16(float v);
inline uint16_t encode(float v);
inline float decode(uint16_t v);
inline uint8_t profile(uint8_t a);
inline const char *actionName(uint8_t a);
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
// END_EMBEDDED_PROTOCOL
#include "telemetry_protocol.h"
#include "delivery_cursor.h"

// Bộ ngưỡng còi riêng; không thay RR/HAR hoặc giao thức RX.
#include "alarm_policy.h"


// BEGIN_FALL_ALARM
namespace edge {
// Trigger only from a fresh live NGA label (8), not history, not lying alone.
// RX's existing FSM emits NGA after DANG_NGA -> NAM; no model is retrained.
class FallAlarm {
 uint32_t session=0,seq=0,received=0,clock=0,started=0,recoverySince=0;
 uint32_t eventSession=0,eventSeq=0,eventCounter=0;
 bool have=false,ringing=false,latched=false,recovering=false;
public:
 static constexpr uint32_t DURATION_MS=10000,ON_MS=200,PERIOD_MS=400,REARM_MS=5000;
 bool tick(uint32_t now){
  if(ringing && uint32_t(now-started)>=DURATION_MS)ringing=false;
  return ringing;
 }
 bool accept(const Packet &p,uint32_t now){
  if(!valid(p) || p.type==HISTORY || p.ageMs>=3000)return false;
  if(have && p.session==session && int32_t(p.seq-seq)<=0)return false;
  const bool gap=!have || p.session!=session || p.seq-seq!=1 ||
      uint32_t(p.clock-clock)>1500 || uint32_t(now-received)>2000;
  tick(now);
  have=true;session=p.session;seq=p.seq;clock=p.clock;received=now;
  if(p.action==8){
   recovering=false;
   if(!latched && !ringing){
    latched=ringing=true;started=now;
    eventSession=p.session;eventSeq=p.seq;++eventCounter;
   }
  }else if(p.action<=4 && latched){
   if(gap || !recovering){recovering=true;recoverySince=now;}
   if(!ringing && uint32_t(now-recoverySince)>=REARM_MS){latched=false;recovering=false;}
  }else recovering=false;
  return true;
 }
 bool pulseOn(uint32_t now){return tick(now) && uint32_t(now-started)%PERIOD_MS<ON_MS;}
 bool active()const{return ringing;}
 bool isLatched()const{return latched;}
 uint32_t events()const{return eventCounter;}
 uint32_t lastSession()const{return eventSession;}
 uint32_t lastSeq()const{return eventSeq;}
};
}
// END_FALL_ALARM
static constexpr char FIRMWARE[]="RR60_ESP3_EDGEAI_LIMITS_V1";
#include "mqtt_v2.h"
#include "model_wire.h"
static portMUX_TYPE modelMux=portMUX_INITIALIZER_UNLOCKED;
static mlwire::Identity rxModelIdentity;
static void clearModelIdentity(){portENTER_CRITICAL(&modelMux);rxModelIdentity.clear();portEXIT_CRITICAL(&modelMux);}
static void updateModelIdentity(const char *text,size_t size){portENTER_CRITICAL(&modelMux);rxModelIdentity.parse(text,size);portEXIT_CRITICAL(&modelMux);}
static void bindModelIdentity(uint32_t session){portENTER_CRITICAL(&modelMux);rxModelIdentity.bind(session);portEXIT_CRITICAL(&modelMux);}
static_assert(mqttv2::safeLabel(mqtt_settings::DEVICE_ID)&&sizeof(mqtt_settings::DEVICE_ID)<=33,"DEVICE_ID: 1..32 ky tu ASCII chu/so/_/-");
static_assert(mqttv2::safeLabel(mqtt_settings::POSITION)&&sizeof(mqtt_settings::POSITION)<=33,"POSITION: 1..32 ky tu ASCII chu/so/_/-");
static_assert(sizeof(mqtt_settings::HOST)<=96&&sizeof(mqtt_settings::TOPIC)<=96&&sizeof(mqtt_settings::USERNAME)<=65&&sizeof(mqtt_settings::PASSWORD)<=65,"MQTT configuration too long");
struct Configuration{char ssid[33]{},password[65]{},host[96]="127.0.0.1",topic[96]="edgeRR",user[65]{},mqttPass[65]{},peer[20]{};uint16_t port=1883,hz=buzzer_config::DEFAULT_HZ;int8_t pin=buzzer_config::GPIO;uint8_t mode=buzzer_config::DEFAULT_MODE;bool buzzerEnabled=true;};
static Configuration config,pendingConfig;
struct Received{edge::Packet packet;uint32_t arrived;};
static QueueHandle_t receiveQ,controlQ,publishedQ;
static edge::Assembler assembler;static edge::Alarm rrAlarm;static edge::FallAlarm fallAlarm;static uint8_t latestAction=9;
static volatile bool bleOnline=false,mqttOnline=false;
static volatile uint32_t receiveDrop=0,controlDrop=0,pubEventDrop=0;
static uint32_t mqttQueued=0,mqttAcked=0,mqttRejected=0,formatErrors=0,lastReceipt=0;
static esp_mqtt_client_handle_t mqtt=nullptr;
static char mqttUri[140],clientId[48];
struct Inflight{int id=0;uint32_t session=0,seq=0;};static Inflight inflight[12];
static uint32_t activeSession=0,commitCursor=0,lastLiveSeq=0,lastReplay=0,lastCommitSave=0;static tele::DeliveryCursor delivered;
static bool buzzerAttached=false,buzzerOn=false;
static bool liveResultPending=false;
static uint32_t bridgeSession=0,diagSeq=0,diagPublished=0,diagSkipped=0;
static uint32_t lastBulkEnqueueMs=0;static bool haveBulkEnqueue=false;
static char resultJson[mqttv2::RESULT_CAPACITY];
static char mqttWill[512];
static mqttv2::Context mqttContext(){
 static char stamp[24];
 mqttv2::Context c;c.deviceId=mqtt_settings::DEVICE_ID;c.position=mqtt_settings::POSITION;
 portENTER_CRITICAL(&modelMux);memcpy(c.rrModel,rxModelIdentity.rr,17);memcpy(c.harModel,rxModelIdentity.har,17);c.modelKnown=rxModelIdentity.known && rxModelIdentity.bound;c.modelSession=rxModelIdentity.session;portEXIT_CRITICAL(&modelMux);
 time_t now=time(nullptr);
 if(now>=1704067200){struct tm utc;if(gmtime_r(&now,&utc)&&strftime(stamp,sizeof(stamp),"%Y-%m-%dT%H:%M:%SZ",&utc))c.timestamp=stamp;}
 return c;
}
// Khai bao ham ro rang cho Arduino IDE.
static void copyText(char *dst,size_t n,const char *s);
static void loadConfiguration();
static bool validOutputPin(int pin);
static void buzzerWrite(bool requested);
static void setupBuzzer();
static void serviceBuzzer();
static const char *activeAlarmType();
static const char *activeAlarmReason();
static void showConfiguration();
static void help();
static void saveConfiguration();
static void serialCommands();
static void queueControl(uint8_t op,uint32_t session,uint32_t seq);
static void onNotify(NimBLERemoteCharacteristic *,uint8_t *data,size_t n,bool);
static void bleTask(void *);
static void mqttEvent(void *,esp_event_base_t,int32_t id,void *data);
static void beginMqtt();
static void commit(uint32_t session,uint32_t seq);
static void processPublished();
static bool publishPacket(const Received &r);
static void serviceReceived();
static void serviceMqttDiagnostics();
void setup();
void loop();
#include "bridge_telemetry.h"
static void copyText(char *dst,size_t n,const char *s){snprintf(dst,n,"%s",s);}
static void loadConfiguration(){
 Preferences p;p.begin("rr3cfg",true);copyText(config.ssid,sizeof(config.ssid),p.getString("ssid","").c_str());copyText(config.password,sizeof(config.password),p.getString("pass","").c_str());copyText(config.host,sizeof(config.host),p.getString("host",mqtt_settings::HOST).c_str());copyText(config.topic,sizeof(config.topic),p.getString("topic",mqtt_settings::TOPIC).c_str());copyText(config.user,sizeof(config.user),p.getString("user",mqtt_settings::USERNAME).c_str());copyText(config.mqttPass,sizeof(config.mqttPass),p.getString("mpass",mqtt_settings::PASSWORD).c_str());copyText(config.peer,sizeof(config.peer),p.getString("peer","").c_str());config.port=p.getUShort("port",mqtt_settings::PORT);
 // Module 3 chan: bo qua b4_mode/b4_hz cu. Giữ Wi-Fi/MQTT; dung key b3 rieng.
 config.pin=buzzer_config::GPIO;config.mode=p.getUChar("bs_mode",buzzer_config::DEFAULT_MODE);config.hz=p.getUShort("bs_hz",buzzer_config::DEFAULT_HZ);config.buzzerEnabled=p.getBool("bs_enable",true);if(config.mode<1 || config.mode>3)config.mode=buzzer_config::DEFAULT_MODE;if(config.hz<100 || config.hz>10000)config.hz=buzzer_config::DEFAULT_HZ;p.end();
 // Ghi de SAU khi doc NVS: Wi-Fi trong code luon duoc uu tien khi SSID da dien.
 if(user_wifi::WIFI_IN_CODE){
  copyText(config.ssid,sizeof(config.ssid),user_wifi::WIFI_SSID);
  copyText(config.password,sizeof(config.password),user_wifi::WIFI_PASSWORD);
 }
 if(mqtt_settings::USE_CODE_MQTT){
  copyText(config.host,sizeof(config.host),mqtt_settings::HOST);
  copyText(config.topic,sizeof(config.topic),mqtt_settings::TOPIC);
  copyText(config.user,sizeof(config.user),mqtt_settings::USERNAME);
  copyText(config.mqttPass,sizeof(config.mqttPass),mqtt_settings::PASSWORD);
  config.port=mqtt_settings::PORT;
 }
 pendingConfig=config;
 p.begin("rr3ack",true);activeSession=p.getUInt("session",0);commitCursor=p.getUInt("cursor",0);p.end();delivered.reset(commitCursor);
}
static bool validOutputPin(int pin){return pin==buzzer_config::GPIO;}
static void buzzerWrite(bool requested){
 if(!buzzerAttached){buzzerOn=false;return;}
 const bool on=requested && config.buzzerEnabled;
 if(config.mode==3)ledcWriteTone(config.pin,on?config.hz:0);
 else digitalWrite(config.pin,buzzer_driver::level(config.mode,on));
 buzzerOn=on;
}
static void setupBuzzer(){
 if(!validOutputPin(config.pin) || config.mode<1 || config.mode>3)return;
 if(config.mode==3)buzzerAttached=ledcAttach(config.pin,config.hz,8);
 else{
  // Nap thanh ghi output TRUOC khi bat output, khong dua vao digitalWrite
  // truoc pinMode (co the bi tu choi boi pin manager cua Arduino-ESP32 3.x).
  gpio_set_level(static_cast<gpio_num_t>(config.pin),buzzer_driver::level(config.mode,false));
  pinMode(config.pin,OUTPUT);
  buzzerAttached=true;
 }
 buzzerWrite(false);
}
static void serviceBuzzer(){
 const uint32_t now=millis();
 // A received fall event finishes its ten seconds even if BLE drops later.
 const bool fallOn=fallAlarm.pulseOn(now);
 if(!bleOnline)rrAlarm.invalidate("BLE_DISCONNECTED");
 const bool rrOn=rrAlarm.tick(now);
 const bool on=config.buzzerEnabled && (fallAlarm.active()?fallOn:(bleOnline && rrOn));
 if(on!=buzzerOn)buzzerWrite(on);
}
static const char *activeAlarmType(){
 if(fallAlarm.active())return "FALL";
 return rrAlarm.active() && bleOnline?"RESPIRATION":"NONE";
}
static const char *activeAlarmReason(){
 if(fallAlarm.active())return "FALL_BEEP_10S";
 if(latestAction==8 && fallAlarm.isLatched())return "FALL_WAIT_RECOVERY";
 return rrAlarm.reason();
}
static void showConfiguration(){Serial.printf("MQTT_source=%s device_id=%s position=%s JSON_version=2.0\n",mqtt_settings::USE_CODE_MQTT?"CODE":"NVS_SERIAL",mqtt_settings::DEVICE_ID,mqtt_settings::POSITION);Serial.printf("CONFIG WiFi_source=%s WiFi_SSID=%s WiFi_pass=%s MQTT=%s:%u topic=%s user=%s BLE_PEER=%s BUZZER_GPIO=%d mode=%u hz=%u enabled=%u OFF_LEVEL=%s ALARM_POLICY=RR_DISPLAY_PLUS_FALL\n",user_wifi::WIFI_IN_CODE?"CODE":"NVS_SERIAL",pendingConfig.ssid,pendingConfig.password[0]?"DA_NHAP":"TRONG",pendingConfig.host,pendingConfig.port,pendingConfig.topic,pendingConfig.user,pendingConfig.peer[0]?pendingConfig.peer:"AUTO_SERVICE",pendingConfig.pin,pendingConfig.mode,pendingConfig.hz,pendingConfig.buzzerEnabled,pendingConfig.mode==2?"HIGH":"LOW");}
static void help(){Serial.println("MQTT: sua namespace mqtt_settings dau .ino. USE_CODE_MQTT=true uu tien code; false de dung Serial/NVS.");Serial.println("SUA WI-FI: sua WIFI_SSID/WIFI_PASSWORD o dau file .ino roi Upload ESP3. SSID trong code duoc uu tien; de rong neu muon dung Serial.");Serial.println("115200 baud, New Line: WIFI_SSID=ten_wifi | WIFI_PASS=mat_khau | MQTT_HOST=127.0.0.1 | MQTT_PORT=1883 | MQTT_TOPIC=edgeRR | MQTT_USER= | MQTT_PASS= | BLE_PEER=MAC_tuy_chon");Serial.println("BUZZER MODULE 3 CHAN D4/GPIO4 mac dinh thu ACTIVE_HIGH: HIGH bat, LOW tat. Mode cu V5 khong duoc dung lai. BUZZER=4,ACTIVE_HIGH | BUZZER=4,ACTIVE_LOW | BUZZER=4,PASSIVE,2000 | BUZZER=OFF | SHOW | SAVE | RESTART | HELP. Khong beep khi setup. Canh bao theo RR_DISPLAY: NAM >21; NGOI >23.5; DUNG >24.5; DI_BO >26; RR lien tuc toi da 5s/dot; NGA tit-tit 200ms/200ms trong 10s, uu tien NGA. Khong cho chat luong/tu the.");}
static void saveConfiguration(){
 Preferences p;if(!p.begin("rr3cfg",false)){Serial.println("LOI NVS");return;}bool ok=true;
 if(!user_wifi::WIFI_IN_CODE){ok&=p.putString("ssid",pendingConfig.ssid)>0;ok&=(p.putString("pass",pendingConfig.password)>0 || !pendingConfig.password[0]);}
 ok&=p.putString("host",pendingConfig.host)>0;ok&=p.putUShort("port",pendingConfig.port)>0;ok&=p.putString("topic",pendingConfig.topic)>0;ok&=(p.putString("user",pendingConfig.user)>0 || !pendingConfig.user[0]);ok&=(p.putString("mpass",pendingConfig.mqttPass)>0 || !pendingConfig.mqttPass[0]);ok&=(p.putString("peer",pendingConfig.peer)>0 || !pendingConfig.peer[0]);ok&=p.putUChar("bs_mode",pendingConfig.mode)>0;ok&=p.putUShort("bs_hz",pendingConfig.hz)>0;ok&=p.putBool("bs_enable",pendingConfig.buzzerEnabled)>0;p.end();Serial.println(ok?"DA_LUU. Gui RESTART de ap dung.":"LOI_NVS_SAVE; chua xac nhan luu du cau hinh.");
}
static void serialCommands(){
 static char line[220];static unsigned size=0;static bool overflow=false;
 for(int budget=0;budget<64 && Serial.available();++budget){int c=Serial.read();if(c=='\r' || c=='\n'){
  if(size && !overflow){line[size]=0;
   if(!strcmp(line,"HELP"))help();else if(!strcmp(line,"SHOW"))showConfiguration();else if(!strcmp(line,"SAVE"))saveConfiguration();else if(!strcmp(line,"RESTART")){buzzerWrite(false);ESP.restart();}
   else if(!strncmp(line,"BUZZER=",7)){
    if(!strcmp(line+7,"OFF")){pendingConfig.pin=buzzer_config::GPIO;pendingConfig.buzzerEnabled=false;Serial.println("BUZZER se tat sau SAVE/RESTART; van giu muc OFF dung loai module.");}
    else{int pin=-1,hz=2000;char mode[24]{};int n=sscanf(line+7,"%d,%23[^,],%d",&pin,mode,&hz);uint8_t m=!strcmp(mode,"ACTIVE_HIGH")?1:(!strcmp(mode,"ACTIVE_LOW")?2:(!strcmp(mode,"PASSIVE")?3:0));if(n>=2 && validOutputPin(pin) && m && hz>=100 && hz<=10000){pendingConfig.pin=pin;pendingConfig.mode=m;pendingConfig.hz=hz;pendingConfig.buzzerEnabled=true;Serial.println("DA_NHAN BUZZER; SAVE/RESTART de ap dung.");}else Serial.println("BUZZER khong hop le. Go HELP.");}
   }else if(user_wifi::WIFI_IN_CODE && (!strncmp(line,"WIFI_SSID=",10) || !strncmp(line,"WIFI_PASS=",10))){Serial.println("LENH_KHONG_HOP_LE: Wi-Fi dang lay tu dau file .ino. Sua file va Upload lai; de WIFI_SSID rong trong code neu muon dung Serial.");}
   else if(mqtt_settings::USE_CODE_MQTT && !strncmp(line,"MQTT_",5)){Serial.println("MQTT_DANG_LAY_TU_CODE: sua mqtt_settings va Upload lai; USE_CODE_MQTT=false de dung Serial/NVS.");}
   else{char *v=strchr(line,'=');bool ok=false;if(v){*v++=0;
    if(!strcmp(line,"WIFI_SSID") && strlen(v)<sizeof(pendingConfig.ssid)){copyText(pendingConfig.ssid,sizeof(pendingConfig.ssid),v);ok=true;}
    else if(!strcmp(line,"WIFI_PASS") && strlen(v)<sizeof(pendingConfig.password)){copyText(pendingConfig.password,sizeof(pendingConfig.password),v);ok=true;}
    else if(!strcmp(line,"MQTT_HOST") && *v && strlen(v)<sizeof(pendingConfig.host)){copyText(pendingConfig.host,sizeof(pendingConfig.host),v);ok=true;}
    else if(!strcmp(line,"MQTT_TOPIC") && *v && !strchr(v,'#') && !strchr(v,'+') && strlen(v)<sizeof(pendingConfig.topic)){copyText(pendingConfig.topic,sizeof(pendingConfig.topic),v);ok=true;}
    else if(!strcmp(line,"MQTT_PORT")){char *end;long port=strtol(v,&end,10);if(!*end && port>0 && port<65536){pendingConfig.port=port;ok=true;}}
    else if(!strcmp(line,"MQTT_USER") && strlen(v)<sizeof(pendingConfig.user)){copyText(pendingConfig.user,sizeof(pendingConfig.user),v);ok=true;}
    else if(!strcmp(line,"MQTT_PASS") && strlen(v)<sizeof(pendingConfig.mqttPass)){copyText(pendingConfig.mqttPass,sizeof(pendingConfig.mqttPass),v);ok=true;}
    else if(!strcmp(line,"BLE_PEER") && (strlen(v)==0 || strlen(v)==17)){copyText(pendingConfig.peer,sizeof(pendingConfig.peer),v);ok=true;}
   }Serial.println(ok?"DA_NHAN. SAVE/RESTART de ap dung.":"LENH_KHONG_HOP_LE; go HELP.");}
  }else if(overflow)Serial.println("LENH_QUA_DAI");size=0;overflow=false;
 }else if(size<sizeof(line)-1 && !overflow)line[size++]=(char)c;else overflow=true;}
}
static void queueControl(uint8_t op,uint32_t session,uint32_t seq){edge::Command c;c.op=op;c.session=session;c.seq=seq;edge::seal(c);if(xQueueSend(controlQ,&c,0)!=pdTRUE)++controlDrop;}
static void onNotify(NimBLERemoteCharacteristic *,uint8_t *data,size_t n,bool){edge::Packet p;uint32_t now=millis();if(!assembler.feed(data,n,now,p))return;if(p.type!=edge::HISTORY)bindModelIdentity(p.session);Received r{p,now};if(xQueueSend(receiveQ,&r,0)!=pdTRUE)++receiveDrop;else queueControl(edge::ACK,p.session,p.seq);}
static void bleTask(void *){
 auto *client=NimBLEDevice::createClient();if(!client){Serial.println("LOI BLE_CLIENT_RAM");vTaskDelete(nullptr);return;}client->setConnectionParams(80,160,0,600);client->setConnectTimeout(4000);auto *scan=NimBLEDevice::getScan();scan->setActiveScan(false);scan->setInterval(300);scan->setWindow(60);scan->setMaxResults(12);NimBLERemoteCharacteristic *control=nullptr;
 for(;;){if(!client->isConnected()){clearModelIdentity();bleOnline=false;control=nullptr;auto found=scan->getResults(1500,false);for(int i=0;i<found.getCount();++i){auto *d=found.getDevice(i);if(!d || !d->isAdvertisingService(NimBLEUUID(edge::SERVICE)))continue;if(config.peer[0] && strcasecmp(config.peer,d->getAddress().toString().c_str()))continue;if(!client->connect(d))continue;auto *service=client->getService(edge::SERVICE);auto *data=service?service->getCharacteristic(edge::DATA):nullptr;control=service?service->getCharacteristic(edge::CONTROL):nullptr;if(!data || !control || !data->canNotify() || !data->subscribe(true,onNotify)){client->disconnect();control=nullptr;continue;}auto *identity=service->getCharacteristic(mlwire::UUID);
 if(identity && identity->canRead()){auto modelValue=identity->readValue();updateModelIdentity(modelValue.c_str(),modelValue.length());}
 Serial.printf("MODEL_METADATA_FROM_RX=%s\n",identity?"READ_ATTEMPTED":"UNAVAILABLE");
 auto *telemetry=service->getCharacteristic(tele::UUID);
 if(telemetry && telemetry->canNotify())Serial.printf("TELEMETRY_SUBSCRIBE=%u MTU=%u\n",telemetry->subscribe(true,onTelemetryNotify),client->getMTU());
 else Serial.println("TELEMETRY_SERVICE_MISSING: nap RX V8 de co bieu do.");
 bleOnline=true;break;}scan->clearResults();if(!bleOnline){vTaskDelay(pdMS_TO_TICKS(2000));continue;}}
  edge::Command c;for(int i=0;i<8 && xQueueReceive(controlQ,&c,0)==pdTRUE;++i)if(control && client->isConnected() && !control->writeValue((uint8_t*)&c,sizeof(c),false))++controlDrop;vTaskDelay(pdMS_TO_TICKS(10));
 }
}
static void mqttEvent(void *,esp_event_base_t,int32_t id,void *data){auto *event=(esp_mqtt_event_handle_t)data;if(id==MQTT_EVENT_CONNECTED)mqttOnline=true;else if(id==MQTT_EVENT_DISCONNECTED)mqttOnline=false;else if(id==MQTT_EVENT_PUBLISHED){int n=event->msg_id;if(xQueueSend(publishedQ,&n,0)!=pdTRUE)++pubEventDrop;}}
static void beginMqtt(){
 mqttv2::Context willContext;willContext.deviceId=mqtt_settings::DEVICE_ID;willContext.position=mqtt_settings::POSITION;
 if(!mqttv2::statusJson(willContext,false,FIRMWARE,bridgeSession,0,mqttWill,sizeof(mqttWill))){Serial.println("LOI MQTT_WILL_JSON");return;}
 snprintf(mqttUri,sizeof(mqttUri),"mqtt://%s:%u",config.host,config.port);snprintf(clientId,sizeof(clientId),"RR60_ESP3_%012llx",(unsigned long long)ESP.getEfuseMac());
 esp_mqtt_client_config_t c{};c.broker.address.uri=mqttUri;c.credentials.client_id=clientId;c.credentials.username=config.user[0]?config.user:nullptr;c.credentials.authentication.password=config.mqttPass[0]?config.mqttPass:nullptr;c.session.keepalive=30;c.session.protocol_ver=MQTT_PROTOCOL_V_3_1_1;c.session.disable_clean_session=true;c.session.last_will.topic=config.topic;c.session.last_will.msg=mqttWill;c.session.last_will.qos=1;c.session.last_will.retain=0;c.network.reconnect_timeout_ms=5000;c.network.timeout_ms=4000;c.buffer.size=2048;c.outbox.limit=16000;mqtt=esp_mqtt_client_init(&c);if(mqtt){esp_mqtt_client_register_event(mqtt,(esp_mqtt_event_id_t)ESP_EVENT_ANY_ID,mqttEvent,nullptr);esp_mqtt_client_start(mqtt);}else Serial.println("LOI MQTT_INIT_RAM");
}
static void commit(uint32_t session,uint32_t seq){
 if(session!=activeSession)return;
 if(!delivered.mark(seq))++deliveryRangeFull;
 commitCursor=delivered.cursor();
}
static void processPublished(){int id;while(xQueueReceive(publishedQ,&id,0)==pdTRUE)for(auto &f:inflight)if(f.id==id){commit(f.session,f.seq);f.id=0;++mqttAcked;break;}}
static bool publishPacket(const Received &r){
 if(!mqttOnline || !mqtt || esp_mqtt_client_get_outbox_size(mqtt)>16000)return false;
 Inflight *slot=nullptr;for(auto &f:inflight)if(!f.id){slot=&f;break;}if(!slot)return false;
 serviceBuzzer();
 const auto &p=r.packet;
 const uint32_t age=uint32_t(millis()-r.arrived)+p.ageMs;
 const bool history=p.type==edge::HISTORY || age>=3000;
 mqttv2::AlarmView alarm;
 alarm.fallActive=fallAlarm.active();alarm.active=alarm.fallActive||(bleOnline&&rrAlarm.active());
 alarm.buzzerOn=buzzerOn;alarm.enabled=config.buzzerEnabled;
 alarm.type=activeAlarmType();alarm.reason=activeAlarmReason();
 alarm.eventCount=fallAlarm.events();alarm.eventSession=fallAlarm.lastSession();alarm.eventSeq=fallAlarm.lastSeq();
 const auto context=mqttContext();
 const size_t n=mqttv2::resultJson(p,age,history,alarm,context,resultJson,sizeof(resultJson));
 if(!n){++formatErrors;return true;}
 // Reserve enough outbox room BEFORE enqueueing this QoS1 message.
 if((size_t)esp_mqtt_client_get_outbox_size(mqtt)+n+strlen(config.topic)+16>16000)return false;
 int id=esp_mqtt_client_enqueue(mqtt,config.topic,resultJson,(int)n,1,0,true);
 if(id<0){++mqttRejected;return false;}
 lastPayloadBytes=n;if((uint32_t)n>maxPayloadBytes)maxPayloadBytes=n;
 slot->id=id;slot->session=p.session;slot->seq=p.seq;++mqttQueued;return true;
}
static void serviceReceived(){
 static Received latest,history[16];static bool haveLatest=false;
 static unsigned historyHead=0,historyCount=0;static uint32_t lastHistory=0;Received r;
 auto duplicate=[&](const edge::Packet &p){
  if(p.session==activeSession && delivered.contains(p.seq))return true;
  if(haveLatest && latest.packet.session==p.session && latest.packet.seq==p.seq)return true;
  for(unsigned j=0;j<historyCount;++j){const auto &h=history[(historyHead+j)%16].packet;if(h.session==p.session && h.seq==p.seq)return true;}
  for(const auto &f:inflight)if(f.id && f.session==p.session && f.seq==p.seq)return true;
  return false;
 };
 auto queueHistory=[&](const Received &v){if(historyCount<16){history[(historyHead+historyCount)%16]=v;++historyCount;}else ++receiveDrop;};
 for(int i=0;i<16 && xQueueReceive(receiveQ,&r,0)==pdTRUE;++i){const auto &p=r.packet;
  if(p.type!=edge::HISTORY){
   if(p.session!=activeSession){activeSession=p.session;commitCursor=p.seq-1;delivered.reset(commitCursor);lastLiveSeq=0;lastReplay=0;historyCount=0;historyHead=0;haveLatest=false;}
   if(!lastLiveSeq && !commitCursor && p.seq>1){commitCursor=p.seq-1;delivered.reset(commitCursor);Serial.printf("DELIVERY_START seq=%lu\n",(unsigned long)p.seq);}
   const uint32_t now=millis(),age=uint32_t(now-r.arrived)+p.ageMs;
   if(age<3000){
    auto observed=p;observed.ageMs=age;edge::seal(observed);
    const uint32_t oldEvents=fallAlarm.events();
    if(fallAlarm.accept(observed,now)){
     lastReceipt=r.arrived;latestAction=p.action;
     if(fallAlarm.events()!=oldEvents){
      rrAlarm=edge::Alarm{};
      Serial.printf("FALL_EVENT session=%08lx seq=%lu action=NGA pattern=200ms_ON_200ms_OFF duration_ms=10000\n",(unsigned long)p.session,(unsigned long)p.seq);
     }
     // Do not queue or resume an old RR tone underneath the fall pattern.
     if(fallAlarm.active() || p.action==8)rrAlarm.invalidate("FALL_PRIORITY");
     else rrAlarm.accept(observed,now);
     serviceBuzzer();
    }
   }
   if(int32_t(p.seq-lastLiveSeq)>0)lastLiveSeq=p.seq;
   Serial.printf("ESP3_RESULT session=%08lx seq=%lu RR_RAW=%.2f RR_DISPLAY=%.2f action=%s pose_s=%u profile_s=%u signal=%u mixed=%u limit=%.2f alarm_mode=RR_DISPLAY_PLUS_FALL fall_active=%u buzzer=%u alarm=%s\n",(unsigned long)p.session,(unsigned long)p.seq,edge::decode(p.raw),edge::decode(p.display),edge::actionName(p.action),p.poseS,p.profileS,!!(p.flags&edge::SIGNAL),!(p.flags&edge::PURE),edge::Alarm::limit(p.action),fallAlarm.active(),buzzerOn,activeAlarmReason());
  }

   if(duplicate(p))continue;
   if(p.type!=edge::HISTORY && uint32_t(millis()-r.arrived)+p.ageMs<3000){
    if(haveLatest)queueHistory(latest);
    latest=r;haveLatest=true;
   }else queueHistory(r);
 }
 if(haveLatest && publishPacket(latest))haveLatest=false;
 if(!haveLatest && historyCount && uint32_t(millis()-lastHistory)>=500 && mqttOnline && mqtt && esp_mqtt_client_get_outbox_size(mqtt)<4096){
  if(publishPacket(history[historyHead])){historyHead=(historyHead+1)%16;--historyCount;lastHistory=millis();}
 }
 if(mqttOnline && bleOnline && mqtt && activeSession && lastLiveSeq>commitCursor+1 && historyCount<4 && esp_mqtt_client_get_outbox_size(mqtt)<4096 && millis()-lastReplay>=10000){queueControl(edge::REPLAY,activeSession,commitCursor+1);lastReplay=millis();}
 if(activeSession && millis()-lastCommitSave>=60000){Preferences p;if(p.begin("rr3ack",false)){p.putUInt("session",activeSession);p.putUInt("cursor",commitCursor);p.end();}lastCommitSave=millis();}
 liveResultPending=haveLatest;
}
static void serviceMqttDiagnostics(){
 static uint32_t last=0;const uint32_t now=millis();
 if(uint32_t(now-last)<10000)return;
 last=now;++diagSeq;
 if(!mqtt || !mqttOnline || liveResultPending || uxQueueMessagesWaiting(receiveQ) ||
    esp_mqtt_client_get_outbox_size(mqtt)>1024 ||
    (haveBulkEnqueue && uint32_t(now-lastBulkEnqueueMs)<120)){++diagSkipped;return;}
 mqttv2::Diagnostics d;
 d.bridgeSession=bridgeSession;d.bridgeMs=now;d.seq=diagSeq;
 d.rxSession=activeSession;d.lastLiveSeq=lastLiveSeq;d.commitCursor=commitCursor;
 d.rxAgeMs=lastReceipt?uint32_t(now-lastReceipt):0xffffffffU;
 d.heap=ESP.getFreeHeap();d.largest=heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT);
 d.ble=bleOnline;d.wifi=WiFi.status()==WL_CONNECTED;d.mqtt=mqttOnline;
 d.rrQueued=mqttQueued;d.rrAcked=mqttAcked;d.mqttReject=mqttRejected;
 d.rxDrop=receiveDrop;d.controlDrop=controlDrop;d.pubackDrop=pubEventDrop;
 d.jsonError=formatErrors+telemetryJsonErrors;d.wave=wavePublished;d.spectrum=spectrumPublished;
 d.visualSkipped=telemetrySkipped;d.visualReplaced=telemetryRxReplaced;
 d.crcOrderError=waveAssembler.rejects+spectrumAssembler.rejects;
 d.diagSent=diagPublished;d.diagSkipped=diagSkipped;d.maxPayload=maxPayloadBytes;d.rangeFull=deliveryRangeFull;
 d.outboxBytes=esp_mqtt_client_get_outbox_size(mqtt);
 d.receiveQueue=uxQueueMessagesWaiting(receiveQ);d.controlQueue=uxQueueMessagesWaiting(controlQ);d.pubackQueue=uxQueueMessagesWaiting(publishedQ);
 for(const auto &f:inflight)if(f.id)++d.inflight;
 size_t n=mqttv2::diagJson(d,mqttContext(),telemetryJson,sizeof(telemetryJson));
 if(!n){++telemetryJsonErrors;++diagSkipped;return;}
 serviceBuzzer();
 if(esp_mqtt_client_enqueue(mqtt,config.topic,telemetryJson,(int)n,0,0,true)<0){++diagSkipped;return;}
 ++diagPublished;lastBulkEnqueueMs=now;haveBulkEnqueue=true;
 lastPayloadBytes=n;if(n>maxPayloadBytes)maxPayloadBytes=n;
}

void setup(){
 Serial.begin(115200);bridgeSession=esp_random();loadConfiguration();setupBuzzer();delay(300);Serial.printf("FIRMWARE=%s RESET_REASON=%d\n",FIRMWARE,(int)esp_reset_reason());showConfiguration();help();Serial.printf("BUZZER GPIO=%d mode=%u enabled=%u attached=%u OFF_LEVEL=%s RR_max_on=5s FALL_pattern=200ms_ON_200ms_OFF FALL_duration=10s\n",config.pin,config.mode,config.buzzerEnabled,buzzerAttached,config.mode==2?"HIGH":"LOW");waveQ=xQueueCreate(1,sizeof(ReceivedWave));spectrumQ=xQueueCreate(1,sizeof(ReceivedSpectrum));spectrumStatusQ=xQueueCreate(1,sizeof(ReceivedSpectrumStatus));receiveQ=xQueueCreate(32,sizeof(Received));controlQ=xQueueCreate(32,sizeof(edge::Command));publishedQ=xQueueCreate(24,sizeof(int));if(!waveQ || !spectrumQ || !spectrumStatusQ || !receiveQ || !controlQ || !publishedQ){Serial.println("LOI RAM QUEUE");while(true)delay(1000);}
 WiFi.mode(WIFI_STA);WiFi.setAutoReconnect(true);WiFi.setSleep(false);if(config.ssid[0])WiFi.begin(config.ssid,config.password);NimBLEDevice::init("RR60_ESP3_V4");NimBLEDevice::setMTU(185);if(xTaskCreatePinnedToCore(bleTask,"bridge_ble",6144,nullptr,1,nullptr,0)!=pdPASS){Serial.println("LOI BLE_TASK_RAM");while(true)delay(1000);}if(config.ssid[0])beginMqtt();else Serial.println("CHO_CAU_HINH_WIFI: dien WIFI_SSID/WIFI_PASSWORD o dau file .ino va Upload lai ESP3, hoac dung Serial; BLE van hoat dong.");
}
void loop(){
 serialCommands();processPublished();serviceReceived();serviceBuzzer();telemetryService();
 static uint32_t diag=0,reconnect=0;static bool wasMqtt=false;
 if(mqttOnline && !wasMqtt){
  size_t n=mqttv2::statusJson(mqttContext(),true,FIRMWARE,bridgeSession,millis(),telemetryJson,sizeof(telemetryJson));
  if(n && esp_mqtt_client_get_outbox_size(mqtt)+(int)n+strlen(config.topic)+16<16000)
   esp_mqtt_client_enqueue(mqtt,config.topic,telemetryJson,(int)n,1,0,true);
 }
 wasMqtt=mqttOnline;
 static bool ntpStarted=false;
 if(mqtt_settings::ENABLE_NTP && !ntpStarted && WiFi.status()==WL_CONNECTED){
  configTime(0,0,mqtt_settings::NTP_SERVER_1,mqtt_settings::NTP_SERVER_2);ntpStarted=true;
 }
 serviceMqttDiagnostics();
 if(config.ssid[0] && WiFi.status()!=WL_CONNECTED && millis()-reconnect>=15000){WiFi.reconnect();reconnect=millis();}
 if(millis()-diag>=2000){diag=millis();Serial.printf("TELEMETRY_MQTT wave=%lu spectrum=%lu skipped=%lu replaced=%lu crc_order_errors=%lu json_error=%lu payload_bytes=%lu max_payload=%lu outbox_bytes=%d ack_range_full=%lu\n",(unsigned long)wavePublished,(unsigned long)spectrumPublished,(unsigned long)telemetrySkipped,(unsigned long)telemetryRxReplaced,(unsigned long)(waveAssembler.rejects+spectrumAssembler.rejects),(unsigned long)telemetryJsonErrors,(unsigned long)lastPayloadBytes,(unsigned long)maxPayloadBytes,mqtt?esp_mqtt_client_get_outbox_size(mqtt):0,(unsigned long)deliveryRangeFull);Serial.printf("BRIDGE BLE=%u WiFi=%u MQTT=%u | age_ms=%lu queued=%lu acked=%lu mqtt_reject=%lu RX_drop=%lu control_drop=%lu PUBACK_drop=%lu json_error=%lu | committed=%lu latest=%lu | buzzer=%u reason=%s fall_active=%u fall_events=%lu heap=%u largest=%u\n",bleOnline,WiFi.status()==WL_CONNECTED,mqttOnline,(unsigned long)(lastReceipt?millis()-lastReceipt:0xffffffff),(unsigned long)mqttQueued,(unsigned long)mqttAcked,(unsigned long)mqttRejected,(unsigned long)receiveDrop,(unsigned long)controlDrop,(unsigned long)pubEventDrop,(unsigned long)formatErrors,(unsigned long)commitCursor,(unsigned long)lastLiveSeq,buzzerOn,activeAlarmReason(),fallAlarm.active(),(unsigned long)fallAlarm.events(),(unsigned)ESP.getFreeHeap(),(unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT));}delay(1);
}
