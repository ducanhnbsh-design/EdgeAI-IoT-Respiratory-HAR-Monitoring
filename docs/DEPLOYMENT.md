# Deployment and version boundaries

## Primary embedded stack

- `research/arduino/TX_S3_Mini`: shoulder transmitter.
- `research/arduino/RX_Phu_S3_MPU_ML501`: ESP32-S3 receiver with MPU; or use `RX_Waist_ML501` for ESP32 + ADXL345. Do not run two RX devices with colliding fixed link identities.
- `research/arduino/ESP3_Buzzer_S_ML501`: BLE-to-MQTT gateway capable of reading model metadata from the RX. The legacy fall/running branch remains separate.

The source includes matching **example** AP values for TX/RX, placeholder gateway Wi-Fi credentials and localhost MQTT host. Replace locally before flashing. The broker address must be reachable from the gateway (localhost is only a placeholder). Configure PC EdgeAI with that same broker. Do not expose credentials, personal device addresses or live health data.

Historical RX build configuration: ESP32 core 3.0.7, NimBLE 2.3.6, Huge APP partition (3 MB, no OTA), ESP32-S3 4 MB flash with PSRAM disabled. The exact configuration must match actual hardware. The supplied build records predate sanitization.

## Architecture beyond the included code

The course report describes Node.js MQTT–Firebase bridge, Firebase RTDB and web dashboard. Report figures show this architecture; neither cloud source nor service credentials were supplied, so no deployable cloud component is claimed.

[Communication sequence](figures/communication_sequence.jpeg) · [Processing flow](figures/processing_flow.png)

## Separate waist implementation

`experimental/Waist/` comes from the independent RAR archive. It contains BLE, compass, step processing, nine-activity XGBoost headers and related modules. It is not the ML501 HAR4 deployment. No test or compatibility result is claimed for this independent code.
