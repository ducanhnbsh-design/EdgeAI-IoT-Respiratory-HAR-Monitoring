# Hardware design

The original EasyEDA JSON design exports are in `easyeda/`. Import in EasyEDA using **File → Open → EasyEDA** and select the JSON file. Inspect the schematic and PCB before export/fabrication.

## Reference pin map

From the supplied ML501 firmware guide:

| Interface | ESP32 + ADXL345 | ESP32-S3 + MPU variant |
|---|---|---|
| I²C SDA / SCL | GPIO21 / GPIO22 | GPIO8 / GPIO9 |
| SD SCK / MISO / MOSI / CS | GPIO18 / GPIO19 / GPIO23 / GPIO5 | GPIO4 / GPIO7 / GPIO6 / GPIO5 |
| Gateway buzzer | GPIO4 on **gateway**, not RX | GPIO4 on **gateway**, not RX |

Use compatible 3.3 V sensor logic/modules. Actual module requirements must be checked. The RX reference PCB uses USB-C, IP5306 power management, microSD and an IMU; the EasyEDA design is a supplied reference, not a certified manufacturing submission.

- [Full schematic](../docs/figures/rx_schematic.png)
- [ESP32-S3 connections](../docs/figures/esp32_s3_block.png)
- [IMU schematic block](../docs/figures/imu_block.png)
- [Power schematic](../docs/figures/power_block.png)
- [PCB views](../docs/figures/rx_pcb_views.png)

The reference symbol is labeled MPU9250 while the report describes MPU6500. No assumption of footprint or pin-level interchangeability is made.
