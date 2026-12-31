#include <NimBLEDevice.h>
#include "BLE_Transmitter.h"

// Khai báo các thực thể BLE
static BLEServer* pServer = nullptr;
static BLECharacteristic* pCharacteristic = nullptr;
static bool deviceConnected = false;

// Lớp callback theo dõi trạng thái kết nối
class MyServerCallbacks: public NimBLEServerCallbacks {
  void onConnect(BLEServer* pServer, NimBLEConnInfo& connInfo) override {
    deviceConnected = true;
    Serial.println("[BLE Server] -> Client đã kết nối!");
  };
  void onDisconnect(BLEServer* pServer, NimBLEConnInfo& connInfo, int reason) override {
    deviceConnected = false;
    Serial.println("[BLE Server] -> Client đã ngắt kết nối. Đang phát lại...");
    NimBLEDevice::getAdvertising()->start();
  }
};

// Cáu hình NimBLE Server
void setupBLETransmitter() {
  NimBLEDevice::init("ESP32_Waist_Transmitter");
  NimBLEDevice::setMTU(512);

  pServer = NimBLEDevice::createServer();
  pServer->setCallbacks(new MyServerCallbacks());

  BLEService *pService = pServer->createService(SERVICE_UUID);
  pCharacteristic = pService->createCharacteristic(CHARACTERISTIC_UUID, NIMBLE_PROPERTY::READ | NIMBLE_PROPERTY::NOTIFY);
  pService->start();

  BLEAdvertising *pAdvertising = NimBLEDevice::getAdvertising();
  pAdvertising->addServiceUUID(SERVICE_UUID);
  pAdvertising->start();
  Serial.println("[BLE Server] -> Khởi tạo BLE thành công.");
}

bool isBLEConnected() {
  return deviceConnected;
}

void sendData(MotionSample* samplesArray, String currentAct, String currentState, uint32_t step, float distance, float compass, String heading) {
  if (!deviceConnected) return;
  uint16_t samplesSent = 0;
  uint8_t pIndex = 0;

  while (samplesSent < SAMPLES_PER_SECOND) {
    SensorData txData;

    // Chia đoạn gói tin
    uint8_t samplesToPack = SAMPLES_PER_PACKET;
    if (SAMPLES_PER_SECOND - samplesSent < SAMPLES_PER_PACKET) {
      samplesToPack = SAMPLES_PER_SECOND - samplesSent;
    }

    // Gán thông tin quản lý gói
    txData.packetIndex = pIndex;
    txData.currentSamplesInPacket = samplesToPack;
    txData.isLastPacket = (samplesSent + samplesToPack >= SAMPLES_PER_SECOND) ? 1 : 0;

    // Gán mã thiết bị
    txData.wearableId = 10;
    // Gán nhãn hành động
    memset(txData.activity, 0, sizeof(txData.activity));
    memset(txData.state, 0, sizeof(txData.state));
    currentAct.toCharArray(txData.activity, sizeof(txData.activity));
    currentState.toCharArray(txData.state, sizeof(txData.state));
    // Gán số bước và quãng đường di chuyển
    txData.stepCount = step;
    txData.stepDistance = distance;
    // Gán giá trị và hướng la bàn
    txData.compass = compass;
    memset(txData.heading, 0, sizeof(txData.heading));
    heading.toCharArray(txData.heading, sizeof(txData.heading));
    // Gán tọa độ
    txData.posX = 20.9854;
    txData.posY = 10.7421;

    // Đóng gói mảng dữ liệu cảm biến
    memcpy(txData.samples, &samplesArray[samplesSent], samplesToPack * sizeof(MotionSample));

    // Phát sóng
    pCharacteristic->notify((uint8_t*)&txData, sizeof(SensorData));
    samplesSent += samplesToPack;
    pIndex++;
    delay(10);
  }
  Serial.println("[BLE Server] -> Đã notify dữ liệu mới sang Client!");
}
