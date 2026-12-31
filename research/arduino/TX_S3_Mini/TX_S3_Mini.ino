/* BẢN TX ESP32-S3 MINI MỚI — không thay TX cũ.
 * Không đổi dạng gói, SSID, IP, kênh hay profile CSI: RX phụ giữ nguyên.
 * 20 ms/lần gửi UDP, chỉ khi có STA; không gửi dồn để bù lịch bị trễ.
 * S3 không cần khai báo chân SDA/SCL/SPI cho TX: đây là đường truyền Wi-Fi.
 * Không bật BLE/SD trên TX. CSI được phần cứng RX thu, không nằm trong payload.
 * Không suy ra flash/PSRAM từ tên Mini; chọn theo bo đang dùng.
 */
/*
 * TX trên vai: tạo điểm truy cập Wi-Fi cho RX, nhận HELLO và gửi UDP theo lịch.
 * Luồng đo dùng 50 gói/giây. TX không suy luận nhịp thở hoặc nhận dạng hành động.
 * Lịch gửi và thông số RF giữ nguyên để khớp cấu hình CSI của cả hai RX.
 * setup(): tạo AP, cấu hình UDP; loop(): xử lý phiên RX và lịch gửi không chặn.
 * Mật khẩu/SSID và các hằng số kết nối nằm ngay trong sketch này.
 * Các file .h bên cạnh cung cấp chính sách liên kết và UDP có bộ đệm cố định.
 */
/*
  TX gan tren vai - ESP32-S3 Mini, Arduino-ESP32.
  Board: ESP32S3 Dev Module; USB CDC On Boot: Enabled neu dung USB native. Serial Monitor: 115200 baud.
  Mo RIENG sketch nay; khong dat chung thu muc voi RX.

  TX tao SoftAP; RX ket noi vao TX. Gui UDP unicast 50 goi/s.
  CSI duoc phan cung Wi-Fi cua RX do tu song TX, khong phai payload UDP.
  TX phat Wi-Fi; RX xu ly tai bien, SD, BLE sang ESP3/MQTT. TX khong chay BLE.
  Profile CSI: 802.11g / 20 MHz, tat toc do 11b. UDP van 50 goi/s.
  Dung cung RX_CSI_OFDM20_V1. Khong tron cua so CSI 11g va HT20.
  RR_STREAM_V1: RX tinh tai bien; RR lan dau tai giay 60, cap nhat 1s, cua so truot 60s.
  TX_LIVE moi 1 s, bao cao chi tiet moi 60 s; khong in tung goi UDP.
  esp_wifi_config_80211_tx_rate chi ap dung esp_wifi_80211_tx, KHONG khoa toc do UDP.
*/
#include <Arduino.h>
#include <WiFi.h>
#include "fixed_udp.h"
#include <esp_wifi.h>
#include <esp_timer.h>
#include <esp_system.h>
#include "link_policy.h"
#if !CONFIG_IDF_TARGET_ESP32S3
#error "Chon ESP32S3 Dev Module cho TX ESP32-S3."
#endif

static const char *AP_SSID = "CSI_DEMO_AP";
static const char *AP_PASS = "CHANGE_ME_1234"; // Giong het RX.
static const uint8_t CHANNEL = 6;
static const uint16_t PORT = 5005;
static const uint32_t PERIOD_US = 20000; // 50 Hz
static const uint32_t MAGIC = 0x42524541;
struct __attribute__((packed)) TestPacket {
  uint32_t magic, boot, seq, tx_us;
};
static_assert(sizeof(TestPacket) == 16, "Protocol size");
static FixedUdp udp;
static IPAddress rxIP(192,168,4,2);
static uint32_t bootID, sequence = 0, attempted = 0, sent = 0, failed = 0, skipped = 0;
static uint64_t nextSend = 0, reportStart = 0, lastHello = 0;
static bool seenRX = false, reportActive = false;
static uint64_t liveStart=0;
static uint32_t totalSent=0,totalFailed=0,previousLiveSent=0;
static bool udpBound=false;
static uint64_t lastBind=0;
static uint32_t consecutiveFailures=0,totalSkipped=0,udpRebinds=0;
static char rxStatus[140] = "Chua co HELLO tu RX";

static void fatal(const char *what, esp_err_t err) {
  Serial.printf("LOI %s: %s\n", what, esp_err_to_name(err));
  while (true) delay(1000);
}

void setup() {
  Serial.begin(115200); delay(300);
  if (!WiFi.mode(WIFI_AP)) fatal("WiFi AP mode", ESP_FAIL);
  if (!WiFi.softAPConfig(IPAddress(192,168,4,1),IPAddress(192,168,4,1),IPAddress(255,255,255,0))) fatal("softAP IP",ESP_FAIL);
  if (!WiFi.softAP(AP_SSID, AP_PASS, CHANNEL, false, 1)) fatal("softAP", ESP_FAIL);
  // Finish Arduino AP setup first; configure 11b rates while the driver is stopped.
  esp_err_t e = esp_wifi_stop(); if (e != ESP_OK) fatal("wifi_stop", e);
  e = esp_wifi_set_protocol(WIFI_IF_AP, WIFI_PROTOCOL_11B | WIFI_PROTOCOL_11G);
  if (e != ESP_OK) fatal("protocol BG", e);
  e = esp_wifi_set_bandwidth(WIFI_IF_AP, WIFI_BW_HT20); if(e != ESP_OK) fatal("20 MHz",e);
  // No 11n in the protocol mask; disabling 11b keeps UDP on OFDM/802.11g.
  e = esp_wifi_config_11b_rate(WIFI_IF_AP, true);
  if (e != ESP_OK) fatal("disable 11b rates", e);
  e = esp_wifi_start(); if(e != ESP_OK) fatal("wifi_start",e);
  uint8_t protocol=0;wifi_bandwidth_t bandwidth;
  e=esp_wifi_get_protocol(WIFI_IF_AP,&protocol);if(e!=ESP_OK)fatal("read protocol",e);
  e=esp_wifi_get_bandwidth(WIFI_IF_AP,&bandwidth);if(e!=ESP_OK)fatal("read bandwidth",e);
  if(protocol!=(WIFI_PROTOCOL_11B | WIFI_PROTOCOL_11G) || bandwidth!=WIFI_BW_HT20)fatal("CSI profile mismatch",ESP_FAIL);
  WiFi.setSleep(false);
  udpBound=udp.begin(PORT)==1;lastBind=esp_timer_get_time();
  bootID = esp_random();
  liveStart=esp_timer_get_time();
  Serial.printf("TX_CSI_OFDM20_V1 | AP=%s | IP=192.168.4.1 | CH=%u | 802.11g/20MHz | 11b_rates=DISABLED | UDP=50Hz | protocol=0x%02X | SDK=%s\n",AP_SSID,CHANNEL,protocol,esp_get_idf_version());
  Serial.printf("AP MAC=%s | muc tieu 50 goi/s. Dang cho RX ket noi Wi-Fi; HELLO chi bao suc khoe duong phan hoi.\n",WiFi.softAPmacAddress().c_str());
}

void loop() {
  uint64_t repairNow=esp_timer_get_time();
  if((!udpBound || consecutiveFailures>=3) && repairNow-lastBind>=5000000ULL){udp.stop();udpBound=udp.begin(PORT)==1;lastBind=repairNow;consecutiveFailures=0;++udpRebinds;}

  int n;
  for(int budget=0;udpBound && budget<16 && (n=udp.parsePacket())>0;++budget) {
    char message[140]; int got = udp.read(message, sizeof(message)-1);
    if (got < 0) continue;
    message[got] = 0;
    if (strncmp(message, "HELLO_RX", 8) == 0 && udp.remoteIP() == rxIP) {
      strncpy(rxStatus, message, sizeof(rxStatus)-1);
      lastHello = esp_timer_get_time();
      if (!seenRX) { Serial.println("Da nhan HELLO_RX. Duong phan hoi RX dang hoat dong."); seenRX=true; }
      if (!reportActive) { reportStart=lastHello; reportActive=true; }
    }
  }
  uint64_t now = esp_timer_get_time();
  bool active=rr60net::txShouldStream(WiFi.softAPgetStationNum(),udpBound);
  bool rxAlive=seenRX && now-lastHello<3000000ULL;
  if(active && !reportActive){reportActive=true;reportStart=now;}
  if (active && now >= nextSend) {
    if (nextSend == 0) nextSend = now;
    uint64_t late = now-nextSend;
    if (late >= PERIOD_US) { uint32_t missed=late/PERIOD_US; skipped+=missed;totalSkipped+=missed; nextSend+=(uint64_t)missed*PERIOD_US; }
    TestPacket p{MAGIC, bootID, sequence++, (uint32_t)now};
    ++attempted;
    bool ok = udp.beginPacket(rxIP, PORT)==1;
    if (ok) ok = udp.write((const uint8_t*)&p,sizeof(p))==sizeof(p);
    if (ok) ok = udp.endPacket()==1;
    else udp.endPacket();
    if(ok){++sent;++totalSent;consecutiveFailures=0;}else{++failed;++totalFailed;++consecutiveFailures;}
    nextSend += PERIOD_US;
  } else if (!active) nextSend=0;
  if(now-liveStart>=1000000ULL) {
    double liveSeconds=(now-liveStart)/1e6;
    Serial.printf("TX_LIVE UDP_queued_hz=%.1f | RX_alive=%s | stations=%u | send_error_total=%lu\n",
      (totalSent-previousLiveSent)/liveSeconds,rxAlive?"YES":"NO",WiFi.softAPgetStationNum(),(unsigned long)totalFailed);
    Serial.printf("TX_LINK | streaming=%s | HELLO_age_ms=%.0f | skipped_total=%lu | udp_rebinds=%lu | firmware=RR60_TX_S3_MINI_OFDM20_V1\n",active?"YES":"NO",seenRX?(now-lastHello)/1000.:-1.,(unsigned long)totalSkipped,(unsigned long)udpRebinds);
    Serial.printf("TX_SOCKET | rx_errors=%lu | tx_errors=%lu | errno=%d | reset_reason=%d\n",(unsigned long)udp.rxErrors(),(unsigned long)udp.txErrors(),udp.lastError(),(int)esp_reset_reason());
    previousLiveSent=totalSent;liveStart=now;
  }
  if (reportActive && now-reportStart >= 60000000ULL) {
    double seconds=(now-reportStart)/1e6;
    Serial.println("\n========== TX: BAO CAO 60 GIAY ==========");
    Serial.printf("Thoi gian=%.3f s | attempted=%lu | UDP_queued=%lu | send_error=%lu | missed_schedule=%lu\n",
      seconds,(unsigned long)attempted,(unsigned long)sent,(unsigned long)failed,(unsigned long)skipped);
    Serial.printf("Tan so gui thuc te=%.2f goi/s | RX_alive=%s | stations=%u\n",attempted/seconds,rxAlive?"YES":"NO",WiFi.softAPgetStationNum());
    Serial.printf("RX status: %s\n",rxStatus);
    Serial.println("UDP_queued chi la goi da giao driver; xem UDP_RX tren RX de biet so goi nhan.");
    attempted=sent=failed=skipped=0; reportStart=now;
  }
  delay(1);
}
