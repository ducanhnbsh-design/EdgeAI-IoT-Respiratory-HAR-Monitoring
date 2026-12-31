# Cài đặt và vận hành trên Windows

## Chuẩn bị máy nhận ZIP

Giải nén toàn bộ, mở thư mục chứa config.json, run_edgeai.py và 0_CAI_DAT_WINDOWS.bat. Tên thư mục có dấu cách được hỗ trợ; không cần đường dẫn giống máy trước. Không sao chép .venv giữa hai máy.

Cài Python x64 3.11–3.13, bật lựa chọn đưa Python vào PATH/launcher. Bộ cài chọn phiên bản phù hợp đã có, tạo .venv tại dự án rồi cài thư viện. Không tự cài Python hoặc tự nâng quyền quản trị. Chạy **0_CAI_DAT_WINDOWS.bat**, cần Internet lần đầu. Chờ DA CAI DAT; thông báo có bản pip mới không phải lỗi.

Cài Ollama từ https://ollama.com/download/windows, mở ứng dụng rồi chạy **CAI_MODEL_AI.bat**. Nó đọc tên model trong config và tải nếu thiếu. Có thể chạy Terminal:

~~~powershell
ollama pull qwen3:1.7b
ollama list
~~~

Qwen không nằm trong ZIP. Ollama cần Windows 10 22H2 trở lên; model cần thêm đĩa và RAM. Máy yếu có thể nhận nhận xét chậm hơn, trong khi số liệu vẫn gửi mỗi giây.

## Hai cách nhận nhịp tim

**1_CHAY_AI_VA_MIBAND.bat**: máy này quét BLE, gửi HR lên heart_rate/data, nhận RR từ edgeRR và gửi edgeAI. Dừng script thu vòng cũ.

**2_CHAY_AI_TU_MQTT.bat**: không quét Bluetooth; hai topic đầu vào phải đang có trên broker. Stream vòng chạy ở máy khác. Gói HR kiểu cũ heart_rate/timestamp/unit vẫn đọc được nhưng thời điểm đo/bộ giải mã chưa được xác minh.

Chạy một chế độ. Khóa cổng 18765 chỉ ngăn chạy trùng trên cùng máy, không ngăn máy khác cùng phát edgeAI. Không trộn hai người vào các topic chung hiện tại.

## Cấu hình

| Trường | Mục đích |
|---|---|
| mqtt.host/port | 127.0.0.1:1883 |
| mqtt.rr_topic/hr_topic/output_topic | edgeRR / heart_rate/data / edgeAI |
| subject.id/rx_device_id | Mặc định NGUOI_DUNG_01 / ESP32_01 |
| ble.mac | MAC Mi Band thực; mặc định kế thừa thiết bị đã khai báo |
| ble.decoder_validated_by_user | Chỉ true khi đã kiểm chứng giải mã; không xác nhận thời điểm đo |
| assessment.hr_rest_limits_bpm | [60,100], mốc tham chiếu lúc nghỉ |
| assessment.hr_walk_limits_bpm | [null,null] cho tới khi xác nhận ngưỡng cá nhân |
| assessment.hr_limits_confirmed_by_clinician | false mặc định |
| ai.enabled/model/url | true / qwen3:1.7b / http://127.0.0.1:11434/api/chat |

Giữ publish_interval_s=1, review.interval_s=300, ai.interval_s=300. Không chép đè toàn bộ config cũ: bản mới có thêm trường. Chỉ chuyển thông tin thiết bị/tài khoản cần dùng.

Nếu broker cần tài khoản: sửa mqtt.username và đặt mật khẩu ở chính Terminal chạy:

~~~powershell
$env:EDGEAI_MQTT_PASSWORD = "MAT_KHAU_BROKER"
.\1_CHAY_AI_VA_MIBAND.bat
~~~

Đây là mật khẩu broker, không phải mật khẩu email. Không tự tạo tài khoản hay ACL.

## Trong VS Code

File → Open Folder → mở đúng EdgeAI_Tich_Hop. Terminal → New Terminal:

~~~powershell
.\0_CAI_DAT_WINDOWS.bat
.\CAI_MODEL_AI.bat
.\1_CHAY_AI_VA_MIBAND.bat
~~~

Nếu HR đã có ở MQTT, thay lệnh cuối bằng:

~~~powershell
.\2_CHAY_AI_TU_MQTT.bat
~~~

Không cần Activate.ps1 hoặc đổi ExecutionPolicy. Có thể chạy Python trực tiếp:

~~~powershell
.\.venv\Scripts\python.exe run_edgeai.py --mode live
~~~

Thêm --mqtt-only nếu không thu BLE. Chỉ dùng một lệnh chạy thật. predict_rr.py thuộc bộ nghiên cứu ngoại tuyến trước đây, không phải file chạy của bộ này.

## Theo dõi

MQTTX đăng ký edgeAI: mỗi giây một assessment. Sau đủ 300 giây, một cửa sổ đóng và Qwen chạy ở luồng riêng. Review đến khi Qwen xong hoặc hết timeout (90 giây mặc định); cửa sổ vẫn giữ đúng 5 phút. Không gọi Qwen mỗi giây.

RR sau 5 giây, HR sau 20 giây không nhận bản tin mới sẽ thành dữ liệu cũ. Tuổi HR là tuổi thông điệp, không chứng minh tuổi phép đo. timestamp có +07:00; cần đồng bộ giờ Windows. Đồng hồ monotonic tính độ dài cửa sổ nên đổi giờ hệ thống không làm cửa sổ ngắn/dài hơn.

KIEM_TRA_MOI_TRUONG.bat kiểm tra thư viện, TCP broker và model. KIEM_TRA_MQTT_ONLY.bat bỏ BLE. Kiểm tra TCP không chứng minh broker cấp quyền; xem nhật ký kết nối thực.

## Xem hình và dữ liệu

OPEN_CHARTS.bat mở http://127.0.0.1:8765 khi chương trình đang chạy. XUAT_BIEU_DO.bat xuất dữ liệu thật sang exports/live:

~~~powershell
.\.venv\Scripts\python.exe export_charts.py --source data/live/edgeai.sqlite3 --output exports/live
~~~

RUN_DEMO.bat chạy nhanh 360 giây mô phỏng, không gửi MQTT, không gọi Qwen theo mặc định. Dữ liệu lưu ở data/demo:

~~~powershell
.\.venv\Scripts\python.exe export_charts.py --source data/demo/edgeai.sqlite3 --output exports/demo
~~~

Để xem trong VS Code: CAI_KERNEL_VSCODE.bat, mở Xem_Bieu_Do.ipynb, chọn Python của .venv, Run All. MODE="demo" đọc mô phỏng; MODE="live" đọc dữ liệu thật. Mỗi hình có một cell.

SQLite giữ đầu vào, snapshot đầy đủ, assessment và review. edgeAI.jsonl là đúng các kết quả assessment/review được tạo; chart_snapshots.jsonl giữ mảng nội bộ cho hình. Chúng thuộc cùng phiên thu. Theo dõi dung lượng đĩa và sao lưu định kỳ; phần mềm không tự xóa dữ liệu.

## Xử lý lỗi

| Hiện tượng | Cách xử lý |
|---|---|
| Không tìm thấy Python | Cài x64 3.11–3.13, mở Terminal mới |
| .venv không tồn tại | Mở đúng cấp thư mục chứa file chạy, chạy setup tại đó |
| Không import được matplotlib | Chạy lại setup, chọn đúng kernel .venv |
| Không có HR | Kiểm tra MAC, Bluetooth, vòng quảng bá và chỉ một script thu |
| Không có RR | Kiểm tra ESP3, broker, topic, mã RX |
| Ollama/model/timeout lỗi | Mở Ollama, chạy CAI_MODEL_AI; luồng số vẫn tiếp tục |
| Cổng 18765/8765 đã dùng | Dừng bản đang chạy trước |
| SQLite đang bị sử dụng | Dừng chương trình trước khi di chuyển/xóa thư mục dữ liệu |
| Chưa thấy nhận xét | Cần đủ 300 giây và thời gian suy luận |

Dừng trong lúc Qwen xử lý có thể khiến nhận xét đang dở chưa phát; thống kê đã đóng lưu dưới review_base trong SQLite. Không phát lại hàng loạt đánh giá cũ khi khởi động lại. QoS0 có thể mất gói; dùng lịch sử lưu ở máy để kiểm tra.

## Gửi cho người khác

Gửi ZIP nguyên vẹn. Máy nhận tự cài môi trường và model, kiểm tra config. Nếu đổi thư mục đặt dự án, giải nén mới và tạo lại .venv. Launcher chạy theo vị trí của chính nó, không chứa đường dẫn tài khoản Windows của người tạo.

Muốn gửi dữ liệu đo: dừng chương trình rồi sao lưu data/ cùng config đã dùng; đây có thể là dữ liệu sức khỏe cá nhân.

Nguồn: https://docs.ollama.com/windows ; https://ollama.com/library/qwen3:1.7b ; https://docs.python.org/3/library/venv.html
