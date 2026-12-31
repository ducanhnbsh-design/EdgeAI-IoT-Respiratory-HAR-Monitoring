# Chạy phân tích trên Windows và VS Code

## Xem hình ngay

Giải nén toàn bộ ZIP. Mở thư mục có `README.md`, `setup_windows.bat`, `data` và `outputs`. Bấm đúp `XEM_BAO_CAO.bat`, hoặc mở `reports/BAO_CAO_CHI_TIET.html`. Hình PNG/SVG nằm trong `reports/figures_chi_tiet`; bảng CSV tương ứng nằm trong `reports/tables_chi_tiet`.

## Cài môi trường

Dùng Windows 10/11, Python 64-bit 3.11–3.13. Cài Python và extension Python, Jupyter của Microsoft trong VS Code. Mở đúng thư mục dự án, sau đó Terminal → New Terminal:

```powershell
.\setup_windows.bat
```

Chờ hiện `DA CAI XONG`. Không chạy bằng nút Run Code của extension Code Runner. Lệnh PowerShell trong thư mục hiện tại cần tiền tố `.\`. Nếu đang ở thư mục ngoài, dùng `cd` vào thư mục chứa setup trước; kích hoạt `.venv` không tự đổi thư mục.

## Chạy notebook

Mở `Phan_Tich_Nhip_Tho_Tai_Bien.ipynb`. Bấm kernel góc trên phải → Select Another Kernel → Python Environments → chọn `.venv` trong chính dự án. Nếu chưa có: Ctrl+Shift+P → Python: Select Interpreter → Enter interpreter path → Find → chọn file `.venv\Scripts\python.exe` thực tế. Sau đó quay lại notebook, chọn kernel và Run All.

`TRAIN_AGAIN=False` sử dụng mô hình và kết quả đã lưu; mỗi hình được tính lại từ số liệu. Đổi `SAMPLE_ACTION` thành `NAM`, `NGOI`, `DUNG`, `DI_BO` để đổi ví dụ CSI. `SAMPLE_PATH` cho phép chỉ định một file trong `data/raw_data.zip`. Không đổi RRGT để ép ví dụ khớp.

## Huấn luyện và dựng lại toàn bộ

```powershell
.\HUAN_LUYEN_VA_VE.bat
```

Lệnh này chạy lại RR từ raw, HAR4 từ ACC gốc, tạo 35 hình và notebook mới, kiểm tra rồi thực thi notebook để lưu hình ngay dưới từng ô. Huấn luyện và render cần vài phút đến lâu hơn tùy CPU; đợi kết thúc trước khi đóng Terminal. Thực thi notebook lần nữa không bắt buộc huấn luyện lại.

Có thể chạy riêng:

```powershell
.\.venv\Scripts\python.exe train_model.py --rebuild-cache
.\.venv\Scripts\python.exe train_har4.py
.\.venv\Scripts\python.exe export_figures.py
.\.venv\Scripts\python.exe toolsuild_notebook.py
.\.venv\Scripts\python.exe tools
un_notebook.py
.\.venv\Scripts\python.exe kiem_tra_ban_moi.py
```

Mô hình huấn luyện không ghi đè sketch cũ. Hai RX ML501 nhận trọng số qua `export_rx_ml501.py` (được gọi từ train_windows.bat và HUAN_LUYEN_VA_VE.bat). Nếu dùng từng lệnh riêng, chạy thêm `.\XUAT_MO_HINH_RX.bat`, sau đó Verify và Upload RX theo HUONG_DAN_RX_ML501.md.

## EdgeAI trực tiếp qua MQTT

Phân tích bộ dữ liệu và EdgeAI trực tiếp là hai cách chạy khác nhau. Để nhận `edgeRR`/`heart_rate/data` và xuất `edgeAI`, vào `phan_tich_truc_tiep\EdgeAI_Tich_Hop`, chạy `0_CAI_DAT_WINDOWS.bat` rồi `1_CHAY_AI_VA_MIBAND.bat`, hoặc `2_CHAY_AI_TU_MQTT.bat` khi đã có nguồn nhịp tim. Cấu hình broker, thiết bị BLE và các mô hình trong thư mục đó theo README đi kèm. Chương trình này không tự sử dụng mô hình HAR4 ngoại tuyến mới.
