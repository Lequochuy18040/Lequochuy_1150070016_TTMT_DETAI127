# DT127 – Sao lưu và phục hồi dữ liệu

Đề tài đánh giá Full, Incremental và Immutable trên ba dataset, năm kịch bản S0–S4 và ba lần lặp. Ma trận chính thức đã hoàn thành 135 lượt. Sự cố được biểu diễn bằng metadata; Restore và đối chiếu SHA-256 là thao tác thực. Các lần lặp Restore dùng chung snapshot, không phải các lần Backup độc lập.

## Môi trường và phụ thuộc

Windows, Python 3.14, Docker Desktop, Restic 0.20.0 và MinIO. Danh sách phụ thuộc nằm trong `requirements-lock.txt` và `configs/stage2-requirements-lock.txt`. Môi trường hiện có là `.venv`; cần giữ an toàn `.env` vì chứa thông tin xác thực kho. Không đưa `.env` vào báo cáo hay ZIP. Python cơ sở có thể nằm trên ổ C; dữ liệu và cache riêng của DT127 cấu hình trong `workspace` trên ổ D.

Kiểm tra môi trường từ thư mục gốc dự án:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\run.ps1 --check
docker ps --filter name=Lequochuy_DT127
.\tools\restic\restic_0.20.0_windows_amd64.exe version
Invoke-WebRequest -UseBasicParsing http://127.0.0.1:19000/minio/health/ready
```

MinIO Console: http://127.0.0.1:19001. Cấu hình hiện hành phải được đọc trực tiếp từ MinIO; không coi chính sách GOVERNANCE và COMPLIANCE là tương đương. Lịch sử gián đoạn retention nằm tại `results/datasets/official/retention_interruption_20261217.txt`.

## Kết quả chính thức và xem snapshot

```powershell
Import-Csv .\data\manifests\official_snapshot_catalog.csv | Select-Object dataset,strategy,version,snapshot_id,repository,verified | Format-Table
Import-Csv .\results\datasets\official\summary_by_dataset_strategy_scenario.csv | Out-GridView
Invoke-Item .\results\charts\official\summary
Invoke-Item .\results\datasets\official\ket_qua_nghiem_thu.txt
```

Catalog là bằng chứng đã lưu; muốn xác nhận snapshot còn tồn tại hiện tại cần truy vấn Restic với thông tin xác thực đúng. Không đưa mật khẩu lên dòng lệnh hoặc vào ảnh chụp màn hình.

Xuất lại bảng và 11 biểu đồ từ kết quả thô, không chạy lại 135 lượt:

```powershell
$env:TEMP = (Resolve-Path .\workspace\temporary).Path
$env:TMP = $env:TEMP
$env:MPLCONFIGDIR = (Resolve-Path .\workspace\cache\matplotlib).Path
.\.venv\Scripts\python.exe .\experiments\official_summary.py
```

`raw.csv` là dữ liệu thực nghiệm gốc. Các giá trị RTO mục tiêu chưa được thiết lập; bảng `rto_sensitivity_hypothetical.csv` dùng các ngưỡng 60, 180, 300 giây giả định sau thực nghiệm. Các lượt không phục hồi không được gán thời gian bằng 0. Dung lượng là tổng kích thước object version theo phép đo của chương trình, không phải chi phí tiền hay dung lượng vật lý.

## Kiểm thử và demo

```powershell
$env:TEMP = (Resolve-Path .\workspace\temporary).Path
$env:TMP = $env:TEMP
$env:PYTHONPATH = "$(Resolve-Path .\workspace\stage2_dependencies);$(Get-Location)"
.\.venv\Scripts\python.exe -m pytest tests\unit tests\negative tests\integration\test_pipeline.py -q -p no:cacheprovider
```

Pipeline kiểm thử dùng tập nhỏ dưới `workspace/testing/integration_run`. Demo Restore thực tế riêng có sẵn trong `experiments/stage4_9_demo.py`; script phụ thuộc repository fixture giai đoạn 3, bucket kiểm thử, mật khẩu fixture trong `.env` và Docker/MinIO đang chạy. Nó tạo kết quả demo riêng, không sửa CSV 135 lượt; cần xác nhận fixture và retention khả dụng trước khi chạy. Chưa xác minh lại demo trực tiếp ở lần nghiệm thu này.

## Tái lập

Sinh dữ liệu mới và tạo snapshot là các bước tiêu tốn tài nguyên và không cần thiết để xem lại kết quả hiện có. `run.ps1 --generate` và `experiments/run_official.ps1` chỉ dùng cho một lần thực nghiệm mới sau khi đã xem cấu hình, dung lượng, khóa kho và thời hạn Object Lock; không chạy đồng thời hai runner. Không xóa dữ liệu cũ để tái lập. Tài liệu kết quả nêu rõ gián đoạn retention và các giới hạn nghiên cứu.

Lệnh demo phục hồi fixture (chỉ khi các điều kiện fixture trên còn hợp lệ):

```powershell
$env:PYTHONPATH = "$(Resolve-Path .\workspace\stage2_dependencies);$(Get-Location)"
.\.venv\Scripts\python.exe .\experiments\stage4_9_demo.py
```

Lệnh này chạy demo fixture nhiều lượt, ghi kết quả demo dưới `results/datasets` và không thay thế ma trận chính thức. Kiểm tra chính sách retention và dung lượng trước khi chạy.
