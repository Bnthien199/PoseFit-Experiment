# Cài đặt PoseFit H30

## 1. Yêu cầu

| Thành phần | Yêu cầu |
|---|---|
| Hệ điều hành | Windows 10/11 64-bit (ứng dụng desktop). Colab/CLI chạy trên Linux x86_64 hoặc Windows |
| Python | **3.11.9 64-bit**, có Python Launcher `py`. Guard H30 từ chối phiên bản khác |
| Dung lượng | Khoảng 2,4 GB cho `desktop\.venv` và Qt vendored |
| Mạng | Cần cho lần cài đầu (pip) |
| Camera | Tùy chọn; webcam qua OpenCV DSHOW hoặc MSMF |

## 2. Cài đặt tự động (khuyến nghị)

```powershell
git clone https://github.com/Bnthien199/PoseFit-Experiment.git
cd PoseFit-Experiment
powershell -ExecutionPolicy Bypass -File desktop\install_windows.ps1
```

| Bước | Việc script làm |
|---|---|
| 1 | Kiểm tra `py -3.11` đúng 3.11.9, 64-bit |
| 2 | Tạo `desktop\.venv` (H30 chỉ chấp nhận vị trí `<desktop>\.venv`) |
| 3 | `pip install -r requirements.txt -c desktop\requirements-lock-windows.txt` |
| 4 | Cài `PySide6-Essentials==6.8.3` và `shiboken6==6.8.3` từ PyPI (kiểm hash) vào `desktop\runs\posefit_09g7_release_v1\deps`, rồi chép đè 27 tệp trong `desktop\vendor\pip_generated` |
| 5 | `tools\verify_release.py --deps` (52 tệp H30 và 2.315 tệp Qt), sau đó chạy `launch.py --preflight-only` |

**Vì sao cần 27 tệp `pip_generated`?** H30 ghim hash của toàn bộ thư mục Qt, kể cả các launcher `pyside6-*.exe`, `RECORD` và `direct_url.json`. Khi cài, pip tự sinh lại các tệp này với đường dẫn của từng máy nên hash khác đi. Repository lưu bản gốc của 27 tệp để thư mục Qt khớp đúng manifest mà không phải sửa guard. PoseFit không thực thi các tệp này. Chúng có chứa đường dẫn thư mục dự án trên máy build gốc.

Phần còn lại của Qt (2.288 tệp) được cài từ wheel PyPI chính thức. Hash của wheel trùng với hash ghi trong bản vendored gốc của H30.

## 3. Khởi chạy

```powershell
desktop\PoseFit.cmd                    # mở GUI, nguồn mặc định Webcam
desktop\PoseFit.cmd --preflight-only   # chỉ kiểm tra, không mở GUI/camera
desktop\PoseFit.cmd --backend MSMF --camera 1
```

`PoseFit.cmd` gọi nguyên `launch.py` của H30 và thêm `--webcam`.

## 4. Xử lý tệp video (CLI)

```powershell
Expand-Archive colab\PoseFit_colab_assets.zip -DestinationPath work
desktop\.venv\Scripts\python.exe -m pip install av==16.0.1
desktop\.venv\Scripts\python.exe work\posefit_colab\run.py --preflight --output work\ket_qua
desktop\.venv\Scripts\python.exe work\posefit_colab\run.py --input video.mp4 --output work\ket_qua
```

CLI cũng có thể chạy trong một môi trường Python 3.11.9 riêng, cài theo `requirements-colab.lock` bên trong bundle.

## 5. Kiểm thử

```powershell
desktop\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Các test cần GUI/guard sẽ tự `skip` nếu không chạy bằng `desktop\.venv` đã cài đầy đủ.

## 6. Kết quả kiểm tra khi phát hành (09/12/2026)

Môi trường: Windows 11 64-bit, Python 3.11.9. Bản clone sạch được cài bằng `install_windows.ps1` vào `.venv` mới.

| Kiểm tra | Kết quả |
|---|---|
| Cài đặt tự động trong bản clone sạch | PASS (exit 0) |
| 52 tệp source/model H30 khớp SHA-256 | PASS |
| 2.315 tệp Qt vendored khớp manifest H30 | PASS |
| Preflight H30 (guard, MLP/scaler/encoder, specialist), không mở camera | PASS |
| Unit/integration tests | 43 test: 42 PASS, 1 expected failure (lỗi Forearm đã biết) |
| GUI offscreen: Start / Reset / Stop / đổi nguồn / hết nguồn | PASS (nguồn khung hình tổng hợp) |
| CLI trên 1 video phát triển nội bộ (không phát hành) | PASS: 434/434 frame; Squat = 2, khớp trace H30 đã kiểm chứng |
| Webcam thật | **BLOCKED / NOT VALIDATED** trong phiên phát hành |
| Google Colab thật (Run All) | **NOT VALIDATED**, chưa có bằng chứng |
| Cài trên máy khác | **NOT VALIDATED** (mới thử trên máy phát triển, ở thư mục clone mới) |

`jax`/`jaxlib` (phụ thuộc khai báo của MediaPipe, H30 không dùng) không có trong môi trường gốc nên không bị lock. pip sẽ cài bản mới nhất tương thích; lần phát hành này cài 0.4.34.

## 7. Xử lý sự cố

| Thông báo | Cách xử lý |
|---|---|
| `H30 requires Python 3.11.9` | Cài đúng Python 3.11.9 64-bit từ python.org |
| `[DEPENDENCY_MISMATCH]` | Không nâng/hạ thư viện. Xóa `desktop\.venv` và thư mục `deps` rồi chạy lại script |
| `Dependency hash mismatch: deps/...` | Xóa `desktop\runs\posefit_09g7_release_v1\deps` rồi chạy lại script |
| `[HASH_MISMATCH]` / `VERIFY_RELEASE_FAIL` | Source/model đã bị thay đổi. Lấy lại bằng `git checkout -- desktop/runs` |
| `Camera unavailable` | Thử backend khác (`MSMF`/`DSHOW`) hoặc chỉ số camera khác; đóng ứng dụng khác đang dùng camera |
| Chọn mục *recorded development RGB* báo lỗi | Bình thường: các video phát triển không được phát hành. Dùng Webcam hoặc CLI |
