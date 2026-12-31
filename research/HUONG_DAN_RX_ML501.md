# Nạp RX sử dụng mô hình học máy mới

## Bản nào cần nạp

| RX đang sử dụng | Sketch mới cần mở | Board đã biên dịch kiểm tra |
|---|---|---|
| ESP32 thường + ADXL345 | `arduino/RX_Waist_ML501/RX_Waist_ML501.ino` | ESP32 Dev Module |
| ESP32-S3 + MPU6500/9250 | `arduino/RX_Phu_S3_MPU_ML501/RX_Phu_S3_MPU_ML501.ino` | ESP32S3 Dev Module |

Với bộ RX phụ ESP32-S3 dùng MPU, chọn hàng thứ hai. Chỉ nạp một bản đúng phần cứng; không nạp cả hai lên cùng board, không bật hai RX cùng IP/dịch vụ BLE. Mở nguyên thư mục sketch để Arduino IDE đọc đủ header.

Hai thư mục RX mới đã chứa trọng số huấn luyện. Không cần chạy Python để RX suy luận sau khi nạp. Python dùng để học lại, xuất trọng số hoặc chạy phần EdgeAI/Mi Band trên máy tính. ESP32 không tự huấn luyện mô hình bằng dữ liệu đang đo.

Sáu thư mục firmware trong bản ZIP trước giữ nguyên từng byte: TX_Shoulder, RX_Waist, RX_Phu_S3_MPU, ESP3_Bridge, TX_S3_Mini và ESP3_Buzzer_S. Hai bản RX mới được thêm riêng. TX tương thích không cần nạp lại. Để MQTT công bố đúng ID mô hình mới, nạp thêm `arduino/ESP3_Buzzer_S_ML501/ESP3_Buzzer_S_ML501.ino` vào ESP3. ESP3 cũ vẫn có thể nhận RR nhưng mã trình bày của nó ghi cố định ID cũ; không dùng trường model của bản ESP3 cũ để xác định trọng số trên RX.

## Mô hình được nhúng

| Thành phần | Nguồn học | Cấu hình |
|---|---|---|
| RR | 501 file đủ điều kiện RR60 | Extra Trees 64 cây, 7.198 nút, 36 đặc trưng; ID `43d7565201aa3a34` |
| Bốn hành động | 456 file / 13.943 cửa sổ ACC của 9 người, trong tập RR60 | Random Forest 64 cây, 18.436 nút; 50 mẫu / 24 đặc trưng; ID `e5fec74372a1e02b` |

RR đo lần đầu sau 60 giây; sau đó cửa sổ trượt 60 giây, bước 1 giây. Lịch thu 50 Hz, lọc nhân quả và lưới phân tích 10 Hz được giữ như pipeline huấn luyện. HAR4 nhận dữ liệu ACC theo đơn vị g, đúng thứ tự trục và 24 đặc trưng đã dùng để học. Không xoay trục hoặc sửa hệ số để ép nhãn khớp.

NAM/NGOI/DUNG/DI_BO dùng mô hình HAR4 mới. Các sự kiện DANG_NGA/NGA và CHAY_BO vẫn dùng nhánh XGBoost/FSM cũ riêng để giữ chức năng hiện có. Mô hình HAR4 không có nhãn ngã/chạy và không được tuyên bố đã học được các sự kiện này. Kết quả sự kiện cũ được ưu tiên ở đầu ra hành động; xem `legacy_raw` và `legacy_state` trên Serial để phân biệt nguồn.

`ml501_config.h` có `ML501_ENABLE_LEGACY_FALL` và `ML501_ENABLE_LEGACY_RUNNING`, mặc định true. Đặt false rồi biên dịch/nạp lại nếu chủ động chỉ thử bốn hành động; khi tắt nhánh ngã, RX sẽ không tạo sự kiện ngã từ HAR4. Không suy ngã chỉ từ nhãn NAM.

Bộ xác nhận hành động tiếp tục dùng hai cửa sổ; mất ACC hoặc đứt lịch sẽ reset cửa sổ và FSM. Lệnh CAL_SIT/CAL_STAND/CAL_ON vẫn có, mặc định OFF; chỉ bật khi có hai tư thế tham chiếu phân biệt được. Hiệu chuẩn này là bước xử lý thêm, không nằm trong số liệu OOF của mô hình HAR4.

## Cài thư viện và chọn phân vùng

1. Trong Boards Manager cài `esp32 by Espressif Systems` **3.0.7**.
2. Trong Library Manager cài `NimBLE-Arduino by h2zero` **2.3.6**. Wire, SPI, SD dùng thư viện kèm core ESP32.
3. Chọn Board tương ứng bảng trên, chọn đúng cổng COM.
4. Chọn **Partition Scheme: Huge APP (3MB No OTA)** trên board có flash ít nhất 4 MB. Phân vùng mặc định khoảng 1,3 MB sẽ không đủ cho các mô hình mới.
5. Với ESP32-S3, chọn Flash Size và PSRAM đúng module thật. Cấu hình đã kiểm tra là 4 MB flash, PSRAM Disabled; không cần bật PSRAM để chứa các bảng cây. Nếu dùng USB native, bật USB CDC On Boot phù hợp board để xem Serial.
6. Nhấn Verify, sau đó Upload. Không chép riêng file `.ino` ra khỏi thư mục chứa header.

Các cây là bảng const, được liên kết vào flash ESP32; hàm dự đoán không sao chép toàn bộ cây vào heap. Mức RAM toàn cục trong log biên dịch không phải lượng RAM còn trống khi Wi-Fi, BLE, thẻ SD và các task đang chạy. Cần đọc log bộ nhớ và đo thời gian trên board thật.

Nguồn cấu hình phân vùng: https://docs.espressif.com/projects/arduino-esp32/en/latest/tutorials/partition_table.html

## Chân nối giữ nguyên

| Khối | RX ESP32 + ADXL345 | RX phụ ESP32-S3 + MPU |
|---|---|---|
| I²C SDA / SCL | GPIO21 / GPIO22 | GPIO8 / GPIO9 |
| SD SCK / MISO / MOSI / CS | GPIO18 / GPIO19 / GPIO23 / GPIO5 | GPIO4 / GPIO7 / GPIO6 / GPIO5 |
| Nguồn và logic cảm biến | Theo module tương thích 3,3 V | Theo module tương thích 3,3 V |

RX không nối còi. Còi vẫn nằm trên ESP3, chân S nối GPIO4 của ESP3. Giữ chung GND với nguồn của module còi; không nối GPIO4 của RX phụ với GPIO4 của ESP3. Wi-Fi TX–RX và BLE RX–ESP3 giữ giao thức cũ.

## Xác nhận đang chạy mô hình mới

Mở Serial Monitor 115200 baud. Cần thấy:

```text
FIRMWARE=RX_ML501_HAR4_V1
ML501_LOADED | RR=43d7565201aa3a34 HAR4=e5fec74372a1e02b
```

Sau khi đủ dữ liệu, kiểm tra các dòng `HAR_ML501`, `RR_COMPARE`, `RR_TIMING`. `max_vote` là mức bỏ phiếu của mô hình, không phải phần trăm chính xác. `inference_ms` giúp kiểm tra thời gian suy luận thực tế. Khi RR chưa hợp lệ, không đổi null/NA thành số 0.

Trong MQTTX đăng ký `edgeRR`. Với type=result, trường `model` cần đổi sang `43d7565201aa3a34`; giá trị này do RX truyền qua ESP3. RR hợp lệ vẫn nằm trong `respiration.rr_bpm`, hành động ở `device.state`. Packet BLE 48 byte và các trường đo giữ nguyên. RX mới thêm characteristic READ chứa hai ID; ESP3_Buzzer_S_ML501 đọc trực tiếp và gắn theo session hiện tại, không tự sửa ID theo phỏng đoán. JSON thêm `har_model` và `model_reference`. Khi chưa đọc được metadata, model/har_model là null và model_reference=UNKNOWN. Với history, hai ID là null vì bản ghi SD cũ không lưu danh tính mô hình. Không gán mô hình đang chạy cho dữ liệu lịch sử. Trạng thái nhánh sự kiện cũ xem trên Serial; không coi max_vote là confidence đã hiệu chuẩn.

Nếu MQTT vẫn hiện model cũ: kiểm tra đúng cổng/board đã nạp, tắt RX còn lại, kiểm tra Serial trước; không thay số model trên giao diện web để che việc RX vẫn chạy firmware cũ.

## Huấn luyện và xuất lại lần sau

Trong Terminal tại đúng thư mục có `setup_windows.bat`:

```powershell
.\setup_windows.bat
.\.venv\Scripts\python.exe train_model.py --rebuild-cache
.\.venv\Scripts\python.exe train_har4.py
.\XUAT_MO_HINH_RX.bat
```

Hoặc dùng `train_windows.bat` để học cả hai mô hình rồi xuất header. `export_rx_ml501.py` chỉ ghi trọng số vào hai sketch RX mới. Khi học lại, phải xuất lại header, Verify và Upload RX; việc chạy notebook không tự nạp board.

Các hình nghiên cứu và số liệu đánh giá vẫn dựa trên OOF tách người. Không dùng độ khớp của header với Python hoặc độ đúng trên tập fit để thay kết quả kiểm tra độc lập.

## Phạm vi kiểm tra

Báo cáo `reports/verification_rx_ml501.json` kiểm tra toàn bộ 13.943 vector HAR thật, đặc trưng ACC gốc, đường lượng tử mg, 501 vector RR và hàm updateHAR thật khi đủ/thiếu mẫu. `reports/arduino_build_rx_ml501.json` và ba log đi kèm ghi kết quả biên dịch hai RX và ESP3 mới. Đây không phải phép đo độ trễ, tiêu thụ điện hoặc độ chính xác trên người đeo.

Kết quả nghiên cứu hiện có: RR OOF MAE 2,987 và RMSE 4,098 nhịp/phút; HAR4 OOF accuracy 64,78%. Còn sai số lớn, đặc biệt tùy người và hoạt động. Chưa xác minh khả năng chuyển sang người bệnh sau đột quỵ, vị trí gắn hoặc MPU cụ thể của bạn. Việc nhúng không làm tự tăng độ chính xác của mô hình.

## ESP3 tương ứng và còi

Mở ESP3_Buzzer_S_ML501, chọn ESP32 Dev Module, core 3.0.7, NimBLE 2.3.6, Huge APP 3 MB trên board có ít nhất 4 MB flash. Điền Wi-Fi/MQTT như bản ESP3_Buzzer_S trước. Mức kích và chân còi S → GPIO4 vẫn giữ như hướng dẫn cũ; kiểm tra ACTIVE_HIGH/ACTIVE_LOW đúng module thực tế. Chính sách ngưỡng và chuỗi ngã không thay đổi. Đọc metadata chỉ xác nhận phiên bản do RX khai báo, không chứng minh số đo đúng sinh lý.

Các ID nêu trong tài liệu ứng với trọng số đóng gói lần này. Sau khi bạn huấn luyện lại bằng dữ liệu/cấu hình khác, xem ID mới trong outputs/evaluation.json và models/HAR4_Export/export.json; không sửa ID trên giao diện để thay cho xuất và nạp mô hình.
