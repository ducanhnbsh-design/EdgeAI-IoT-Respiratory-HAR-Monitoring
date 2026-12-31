#include <ADXL345.h>
#include <ITG3200.h>
#include <Adafruit_Sensor.h>
#include <Adafruit_HMC5883_U.h>
#include <NimBLEDevice.h>
#include <TaskScheduler.h>
#include "HAR_Module.h"
#include "Step_Module.h"
#include "Compass_Module.h"
#include "BLE_Transmitter.h"

// Khởi tạo các đối tượng cảm biến
ADXL345 adxl;
ITG3200 gyro;
Adafruit_HMC5883_Unified hmc = Adafruit_HMC5883_Unified(12345);
Scheduler runner;

// Mảng đệm thu thập dữ liệu chuyển động 1 giây để gửi BLE
static MotionSample main_ble_samples[SAMPLES_PER_SECOND];
static uint16_t main_sample_counter = 0;

void mainSystemTask();
Task taskLoop(10, TASK_FOREVER, &mainSystemTask); // 10 ms tương đương 100 Hz

void setup() {
  Serial.begin(115200);
  // Khởi tạo phần cứng cảm biến
  adxl.powerOn();
  adxl.setRangeSetting(2);
  gyro.init();
  gyro.zeroCalibrate(200,10);

  // Khởi tạo các module chức năng
  setupBLETransmitter();
  setupHAR();
  setupStepCounter();
  setupCompass();

  // Chạy trình lập lịch hệ thống
  runner.addTask(taskLoop);
  taskLoop.enable();
}

void loop() {
  runner.execute();
}

// Hàm điều phối dữ liệu trung tâm chạy mỗi 10ms
void mainSystemTask() {
  // Đọc dữ liệu gia tốc kế ADXL345
  double xyz[3];
  adxl.getAcceleration(xyz);
  float accX = (float)xyz[0];
  float accY = (float)xyz[1];
  float accZ = (float)xyz[2];
  // Đọc dữ liệu con quay hồi chuyển ITG3200
  float gyrX, gyrY, gyrZ;
  gyro.getAngularVelocity(&gyrX, &gyrY, &gyrZ);
  // Đọc dữ liệu từ trường kế HMC5883L
  sensors_event_t event; hmc.getEvent(&event);
  float magX = event.magnetic.x;
  float magY = event.magnetic.y;
  float magZ = event.magnetic.z;

  // Phân phối dữ liệu tới các module xử lý tín hiệu
  processStepData(accX, accY, accZ);
  processHARData(accX, accY, accZ);
  processCompassData(accX, accY, accZ, gyrX, gyrY, gyrZ, magX, magY, magZ);

  // Gom dữ liệu vào mảng đệm 1 giây cục bộ để phục vụ gửi BLE
  if (main_sample_counter < SAMPLES_PER_SECOND) {
    main_ble_samples[main_sample_counter].accX = accX;
    main_ble_samples[main_sample_counter].accY = accY;
    main_ble_samples[main_sample_counter].accZ = accZ;
    main_ble_samples[main_sample_counter].gyrX = gyrX;
    main_ble_samples[main_sample_counter].gyrY = gyrY;
    main_ble_samples[main_sample_counter].gyrZ = gyrZ;
    main_sample_counter++;
  }

  // Khi đủ 1 giây, lấy kết quả tổng hợp của các module gửi qua BLE
  if (main_sample_counter >= SAMPLES_PER_SECOND) {
    sendData(
      main_ble_samples,
      getActivity(),
      getState(),
      getStepCount(),
      getStepDistance(),
      getCompassValue(),
      getCompassHeading()
    );
    // Giải phóng mảng đệm
    main_sample_counter = 0;
    memset(main_ble_samples, 0, sizeof(main_ble_samples));
  }
}
