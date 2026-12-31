# Ý nghĩa số liệu và cách kiểm tra biểu đồ

## Nguồn và thời gian

Adapter nhận đúng hai dạng đã cung cấp: schema 5 và MQTT version 2.0 của firmware V10. Không coi cùng tên topic là cùng loại dữ liệu: chỉ xử lý result/wave/spectrum trực tiếp; history và retained không đi vào cửa sổ đo hiện tại. Gói trùng không làm trẻ tuổi dữ liệu. Phiên RX mới xóa cửa sổ CSI/RR cũ; phiên đã kết thúc không được chen lại.

HR giữ thời gian máy tính nhận BLE và đánh dấu thời gian đo chưa biết. RX cung cấp source_ms theo uptime; phần mềm neo uptime vào thời gian nhận máy tính ở đầu phiên, có xử lý tràn bộ đếm 32 bit. Việc neo này chứa trễ mạng/xử lý và không xác nhận đồng bộ sinh lý chính xác. Các đồ thị thời gian RX là thời gian ước tính; không dùng chúng để khẳng định tim và hô hấp lệch pha bao nhiêu mili giây.

Assessment được phát mỗi giây; snapshot chứa mảng chỉ lưu nội bộ để vẽ hình, không phát lên MQTT. `data_updated` cho biết nguồn nào vừa có gói được chấp nhận. HR/BPM giống lần trước vẫn là thông điệp mới nếu seq/thời gian khác, nhưng quảng bá mới không chứng minh phép đo mới. `measurement_freshness=UNKNOWN` được giữ nguyên.

## Đơn vị và scale

Trong gói wave mẫu đã cung cấp, ax=1000 và acc_scale_g=0.001 tương ứng 1 g. CSI nhân đúng scale một lần, giữ đơn vị biên độ tương đối đã lọc. Không dùng giá trị mg làm g hoặc so CSI này với biên độ CSI thô mean64 khi huấn luyện V10.

Phổ RX dùng power_scale_db=0.1: -58 tương ứng -5.8 dB so với đỉnh, không phải công suất âm tuyệt đối. Phase nhân phase_scale_rad=0.001; -283 tương ứng -0.283 rad. Pha null tại bin yếu vẫn null. Các góc nhảy từ +pi sang -pi là biểu diễn pha quấn, không tự biến thành bất thường hô hấp. Lưới Goertzel 0.25 nhịp/phút không đồng nghĩa độ phân giải vật lý hay sai số phép đo là 0.25 nhịp/phút.

Bit flags theo đúng telemetry_protocol.h: CSI_VALID=1, ACC_VALID=2, CSI_HELD=4, CLIPPED=8. CSI_HELD có thể chỉ một phần mẫu 50 Hz được giữ trong bin 10 Hz; theo rx_telemetry.h, bin có CSI_VALID và csi_count>0 vẫn được phân tích. Bin không có CSI quan sát hoặc bị clipped được giữ null. Không nội suy qua gói mất.

## Cửa sổ và thống kê

`wave_coverage_pct` dùng mẫu số mục tiêu cửa sổ 60 giây, ví dụ 600 bin ở 10 Hz. Khi mới nhận 1 giây, chỉ số này thấp vì đang tích lũy. `wave_coverage_observed_span_pct` đánh giá riêng khoảng thời gian đã quan sát; `wave_window_ready` cho biết đã bao phủ đủ thời gian cửa sổ chưa. `rx_csi_pct` do RX báo là một chỉ số khác, không thay thế bằng phần trăm gói MQTT.

RR/HR mean, median, min, max được tính từ các giá trị hợp lệ nhận được trong cửa sổ. Đây là thống kê theo thông điệp, không giả rằng HR lấy mẫu đều. Độ lệch chuẩn dùng mẫu với ddof=1, cần từ hai giá trị; không phải sai số so với thiết bị tham chiếu. Không có confidence phần trăm được bịa ra.

`period_from_rr_s=60/RR` là chu kỳ suy ra từ RR. `csi_cycles` là các khoảng ứng viên phát hiện từ sóng CSI; hai kết quả có thể khác. Chu kỳ ứng viên chỉ tính trong đoạn liên tục đủ dài, không nối qua mất mẫu. CV=SD/mean của khoảng chu kỳ; ngưỡng CV 0.25, tối thiểu 5 khoảng, thời gian 20 giây và coverage 80% là lựa chọn nghiên cứu chưa hiệu chuẩn. Kết quả chỉ là NGHI_KHONG_DEU hoặc CHUA_THAY_BIEN_THIEN_LON, không chứng minh kiểu thở bệnh lý hay ngưng thở.

CSI đầu vào đã được lọc ở RX; chương trình chỉ detrend khi phân tích phổ/đỉnh, không lọc lặp để ép sóng thành hình đẹp. Vùng tăng/giảm trong hình xuất là chiều biến thiên CSI, không được gắn nhãn hít vào/thở ra. Tín hiệu mô phỏng có nhãn SYNTHETIC trong JSON và trên hình.

## Biểu đồ cụ thể

- HR và RR có hai ô đồ thị dùng cùng khoảng thời gian, không ép hai đại lượng cùng một thang Y để tạo tương quan thị giác.
- Sóng và gia tốc dùng tọa độ thời gian từng mẫu, ngắt nét tại khoảng mất; không lặp gói để đủ 60 giây.
- Histogram là phân bố tần số bằng cột; không gọi nó là mật độ xác suất nếu chưa chuẩn hóa diện tích.
- Nhãn tư thế là đường bậc thang. Nhãn chưa biết không được ánh xạ về NAM. Không vẽ đường liên tục qua khoảng mất RR.
- Scatter HR–RR dùng RR RX và HR trung bình trên khoảng 60 giây kết thúc gần cùng thời gian ước tính; yêu cầu ít nhất 6 HR và trải ít nhất 45 giây. Tối đa một cặp mới mỗi 60 giây. Pearson chỉ xuất khi có từ 5 cặp và cả hai có phương sai khác 0. Đây vẫn là phân tích mô tả trên dữ liệu phụ thuộc thời gian, không có p-value hay kết luận nguyên nhân.
- Phổ và pha giữ nguyên đơn vị nguồn, không đổi dB tương đối thành công suất tuyệt đối. Trên màn hình có tuổi phổ; phổ cũ không tham gia đối chiếu RR mới. Hình lịch sử giữ phổ cũ theo đúng thời điểm.
- MAE, RMSE, Bland–Altman, confusion matrix và độ chính xác chẩn đoán cần nhãn/thiết bị tham chiếu độc lập. Bộ tích hợp này không tạo các chỉ số đó từ chính đầu ra RX/Mi Band.

## Cảnh báo và nhận xét

Ngưỡng RR của dự án: NAM >21, NGOI >23.5, DUNG >24.5, DI_BO >26. Bằng ngưỡng chưa vượt. Dải TRONG_NGUONG_CAU_HINH không có nghĩa người bệnh an toàn. Dưới 12 là nhãn tham khảo thử nghiệm, không tự thêm âm báo mới ở ESP3. HR nghỉ mặc định dùng mốc tham chiếu 60–100 và gắn SO_BO vì chưa cá nhân hóa. HR đi bộ chưa có ngưỡng; đặt null cho tới khi được người điều trị xác nhận. Nhãn NGA là sự kiện RX báo, không phải máy tính kiểm chứng cú ngã thật.

`alert.esp3_reported` chỉ dùng thông tin ESP3 gửi. Không suy ra buzzer_on=true từ rr_above_limit. Nếu gói không có trạng thái còi thì xuất null; gói đã cũ có report_fresh=false. Python không gửi lệnh tác động ngược đến ESP3.

LLM chỉ nhận bản tổng hợp, không toàn bộ sóng hoặc định danh người dùng. Nó không sửa số đo, không đặt ngưỡng điều trị và không xác nhận rối loạn nhịp tim. Khi không có Ollama/model hoặc JSON sai, trạng thái báo lỗi; không tự tạo nhận xét AI thành công. Lọc từ khóa và JSON schema không chứng minh mọi nhận xét đều đúng.

## Tài liệu đối chiếu

- Giao thức/scale: telemetry_protocol.h, rx_telemetry.h và mqtt_v2.h trong firmware kèm theo.
- Paho MQTT: https://eclipse.dev/paho/files/paho.mqtt.python/html/client.html
- Bleak scanner: https://bleak.readthedocs.io/en/stable/api/scanner.html
- Ollama API: https://docs.ollama.com/api/chat
- Model cấu hình: https://ollama.com/library/qwen3:1.7b
- Theo dõi vận động phục hồi sau đột quỵ: https://www.strokebestpractices.ca/recommendations/stroke-rehabilitation-delivery/4-lower-extremity-balance-mobility-and-aerobic-training
- Giới hạn phát hiện rối loạn nhịp: https://www.nhlbi.nih.gov/health/arrhythmias/diagnosis
