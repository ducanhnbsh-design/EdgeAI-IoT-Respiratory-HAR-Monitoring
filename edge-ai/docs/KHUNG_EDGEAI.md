# Khung kết quả và phương pháp phân tích

Cả hai loại cùng vào **edgeAI**, phân biệt bằng type. Schema: schema/edgeAI.v3.schema.json. Đầu vào vẫn edgeRR và heart_rate/data; không đổi firmware.

## Assessment mỗi giây

| Trường | Ý nghĩa |
|---|---|
| version/type | 3.0 / assessment |
| timestamp | ISO8601, có +07:00 |
| datetime_local | Ngày/tháng/năm giờ:phút:giây |
| subject_id/device_id | Người và RX |
| hub_session/seq | Phiên chương trình và số thứ tự |
| action/action_stable_s | NAM, NGOI, DUNG, DI_BO; hoặc NGA, DANG_NGA, CHUA_RO |
| rr_window_mixed | Cửa sổ RR trộn tư thế theo RX; chưa rõ là null |
| respiration.rate_bpm/raw_bpm | RR hiển thị và RR thô do RX gửi |
| heart_rate.rate_bpm | BPM hợp lệ gần nhất |
| low_limit_bpm/high_limit_bpm | Ngưỡng theo kênh/hành động; chưa đặt là null |
| rate_status | THO_NHANH, THO_CHAM, TIM_NHANH, TIM_CHAM, TRONG_NGUONG_CAU_HINH, CHUA_CO_NGUONG_CA_NHAN, CHUA_DU_DU_LIEU |
| regularity | NGHI_NGO_KHONG_DEU, CHUA_PHAT_HIEN_BAT_THUONG, CHUA_DU_DU_LIEU |
| assessment_state | DU_DIEU_KIEN, SO_BO, CHUA_DANH_GIA |
| fresh/age_ms | Có số hiện tại được chấp nhận; tuổi bản tin |
| reasons | Điều kiện khiến đánh giá sơ bộ/chưa đủ |
| data_updated | Nguồn vừa có bản tin, không đồng nghĩa phép đo mới |
| source_keys | Khóa nguồn để truy vết và chống đếm snapshot lặp |

Ví dụ do chính mã tạo tại examples/assessment_synthetic.json; các số là mô phỏng.

### Trình tự đánh giá

1. Kiểm tra loại, thiết bị, phiên/seq, history/retained, tuổi và tính hợp lệ.
2. Giữ RR hiển thị/HR; thiếu, cũ, không hợp lệ thành null. Không thiếu cả hai chỉ vì mất một nguồn.
3. Dùng hành động RX báo. Chưa biết không ép thành NAM; RR cũ thì tư thế thành CHUA_RO.
4. Dưới ngưỡng thấp là chậm; trên ngưỡng cao là nhanh; bằng ngưỡng chưa vượt.
5. RR cần tư thế ổn định ít nhất 15 giây, cửa sổ không trộn, chất lượng đạt và chuỗi bản tin nguồn mới xác nhận 10 giây để DU_DIEU_KIEN. Snapshot 1 Hz lặp cùng seq không cộng thời gian xác nhận.
6. Số hợp lệ khi chất lượng thấp vẫn hiển thị nhưng SO_BO. DU_DIEU_KIEN là điều kiện kỹ thuật, không xác nhận độ chính xác lâm sàng.

Điều kiện RR mặc định: signal_good=true, CSI>=80%, max_gap<=500 ms, filter_good>=50 s. Đây là cấu hình kỹ thuật cần hiệu chuẩn. RR vẫn có độ trễ nội tại cửa sổ 60 giây của RX.

Ngưỡng trên RR: NAM>21, NGOI>23,5, DUNG>24,5, DI_BO>26. Ngưỡng thấp 12 chỉ ở tư thế tĩnh. HR nghỉ tham chiếu [60,100], đi bộ [null,null]. Cá nhân hóa mặc định false; bộ giải mã và thời điểm đo HR chưa xác minh nên nhãn nhanh/chậm HR mặc định SO_BO.

### Độ đều

RR chỉ xét chu kỳ CSI ứng viên trong đoạn liên tục: tối thiểu 5 khoảng chu kỳ, trải ít nhất 20 giây, coverage>=80%, chất lượng RR và tư thế tĩnh đạt điều kiện. CV>0,25 gợi ý không đều; thiếu sóng/vận động/thiếu chu kỳ là chưa đủ dữ liệu. Đỉnh CSI chưa được gán hít vào/thở ra.

HR không có khoảng từng nhịp R–R/PPI đã kiểm chứng: regularity=CHUA_DU_DU_LIEU, lý do KHONG_CO_DU_LIEU_TUNG_NHIP. Không gọi dao động giữa vài số BPM là rối loạn nhịp.

## Review mỗi cửa sổ 5 phút

Từ assessment đầu, cứ đủ 300 giây monotonic chốt một bảng và gọi worker Ollama. Không chặn luồng 1 giây. Review phát khi Qwen xong hoặc lỗi/timeout, window_start/end giữ đúng cửa sổ đã đóng.

| Trường | Ý nghĩa |
|---|---|
| type/report_id | review / phiên:cửa_sổ |
| timestamp | Thời điểm hoàn tất nhận xét khi chạy thật |
| window_start/window_end/duration_s | Khoảng 300 giây, có +07:00 |
| coverage | Thời gian chương trình quan sát, phần không ghi nhận, cửa sổ bỏ qua do máy ngủ |
| findings_by_action | Thống kê riêng theo hành động thực sự xuất hiện |
| median_bpm/min_bpm/max_bpm | Trung vị cân theo thời lượng; min/max số hợp lệ |
| valid_duration_s | Thời lượng có số hợp lệ còn hạn, bao gồm SO_BO |
| assessed_duration_s | Phần đủ điều kiện kỹ thuật |
| provisional_duration_s | Phần hợp lệ nhưng sơ bộ |
| above_limit_s/below_limit_s | Thời lượng số vượt/dưới ngưỡng, gồm SO_BO |
| above_limit_assessed_s/below_limit_assessed_s | Phần vượt/dưới trong thời gian đủ điều kiện |
| longest_high_episode_s | Đợt vượt liên tục dài nhất trong cùng hành động |
| new_source_samples | Số khóa bản tin khác nhau, không phải số phép đo độc lập |
| summary | Nhận xét tiếng Việt |
| ai_review.status/model/processing_ms | Trạng thái và nguồn tạo nhận xét |

Trung vị cân theo thời gian giữ bản tin, không nhân bản HR thành nhiều phép đo. Một bước được cấp tối đa 1,5 giây đồng thời bị chặn theo TTL; không cấp hết khoảng máy ngủ cho số cũ. Đợt vượt ngắt khi đổi hành động hoặc hết dữ liệu. Nhãn review dựa vào trung vị; vẫn có thể có đợt vượt, hãy đọc thời lượng và min/max.

Phiên RX mới xóa cửa sổ tín hiệu, không tạo chu kỳ xuyên qua reset. Bảng 5 phút vẫn gom các phần đã quan sát theo hành động trong cùng phiên bộ tổng hợp.

Qwen chỉ nhận bảng thống kê/giới hạn, không định danh hoặc sóng thô. Đầu ra kiểm tra schema, độ dài, số mới không có trong bảng và một số nội dung ngoài phạm vi; không bảo đảm mọi câu đúng. Số đo và bảng không thay đổi theo AI.

Các trạng thái: DA_PHAN_TICH; TAT_LLM_THONG_KE_THUAT_TOAN; THIEU_DU_LIEU_KHONG_GOI_LLM; LOI_LLM_DUNG_THONG_KE_THUAT_TOAN; MO_PHONG_KHONG_GOI_LLM. Không có dữ liệu vẫn tạo review ghi thiếu, không ghi sức khỏe bình thường.

## Tải và lưu trữ

Assessment không chứa mảng waveform/spectrum; mảng vẫn lưu tại máy. Payload vài KB ở 1 Hz tương ứng vài KB/giây cho một bộ tổng hợp, cộng review mỗi 300 giây; không bảo đảm độ trễ hoặc băng thông broker.

Đầu ra QoS0, retain=false, hàng đợi giới hạn. Mất mạng có thể mất gói; không gửi dồn kết quả cũ khi mạng trở lại. Một worker AI, một chỗ chờ; lỗi AI không dừng số liệu.

Python không điều khiển còi. Đổi config không đổi ngưỡng trong firmware. Qwen viết nhận xét; không huấn luyện lại V10 từ CSI MQTT 10 Hz vì khác đầu vào raw mean64 của model RX. Không tạo MAE/Bland–Altman khi chưa có tham chiếu độc lập.
