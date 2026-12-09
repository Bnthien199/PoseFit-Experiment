# PoseFit — A Basic Exercise Pose Classification and Tracking System

PoseFit là hệ thống thị giác máy tính nhận diện và theo dõi các bài tập thể dục cơ bản. Hệ thống dùng **MediaPipe Pose** để lấy 33 landmark, một mô hình **MLP** để phân loại tư thế, và các bước xử lý theo thời gian (EMA, hình học khớp, Finite State Machine, PlankTimer) để đếm số lần và tính thời gian giữ.

Repository này phát hành **PoseFit H30**, phiên bản chính thức dùng trong báo cáo khoa học cuối kỳ, slide thuyết trình, video demo V2, source Google Colab và gói ứng dụng desktop của đồ án.

> **H30 là nguyên mẫu nghiên cứu (academic prototype), không phải sản phẩm production-ready.** Nhãn AI có thể sai; số lần đếm và thời gian Plank chưa được kiểm định như một thiết bị đo chính xác. Xem [Hạn chế](#8-hạn-chế).

![Giao diện PoseFit H30](assets/posefit_h30_gui_no_pose.png)

*Giao diện desktop H30 thật, chụp trong một phiên chạy bằng khung hình trống (không có người), nên kết quả là `No Pose` và bộ đếm bằng 0. Ảnh không chứa dữ liệu cá nhân.*

---

## 1. Tính năng

| Tính năng | Trạng thái trong H30 |
|---|---|
| Standing Recognition | Đã triển khai |
| Squat Recognition & Counting | Đã triển khai; có thể đếm thiếu |
| Push-up Recognition & Counting | Đã triển khai; có thể đếm thiếu |
| Forearm Plank Timer (Current / Total / Best) | Đã triển khai; chưa kiểm định bằng stopwatch độc lập |
| Skeleton Visualization (bật/tắt) | Đã triển khai |
| Unknown / No Pose | Đã triển khai (Unknown: độ tin cậy thấp; No Pose: không thấy người) |
| Start / Stop / Reset | Đã triển khai (desktop GUI; phím tắt `R`, `Esc`, `Ctrl+Q`) |
| Camera Input (desktop GUI) | Đã triển khai; **chưa kiểm định đầy đủ** trên nhiều máy/webcam |
| Video Input | Qua **Google Colab** hoặc **CLI** (`run.py`) cho tệp video bất kỳ. Danh sách video trong GUI desktop chỉ trỏ tới 4 video phát triển nội bộ, không phát hành công khai |

**Ngoài phạm vi:** High Plank, đánh giá form/kỹ thuật động tác, nhiều người cùng lúc.

## 2. Công nghệ sử dụng

- **Python 3.11.9** (Windows 64-bit cho ứng dụng desktop)
- **OpenCV** (`opencv-contrib-python` 4.11.0.86): đọc camera/video, tiền xử lý ảnh
- **MediaPipe Pose** 0.10.21: ước lượng 33 landmark
- **TensorFlow/Keras** 2.15.0: mô hình MLP phân loại 4 lớp
- **scikit-learn** 1.9.1: StandardScaler, LabelEncoder, specialist Standing/Squat
- **NumPy** 1.26.4, **joblib** 1.6.0
- **PySide6** 6.8.3 (Qt for Python): giao diện desktop
- **Finite State Machine**: bộ đếm RepCounter và PlankTimer
- **PyAV** 16.0.1: đọc/ghi video trong adapter Colab/CLI

## 3. Kiến trúc hệ thống

```mermaid
flowchart TD
    A["RGB Input<br/>Webcam / video"] --> B["Resize ≤ 640 px · BGR→RGB"]
    B --> C["MediaPipe Pose<br/>model_complexity=1"]
    C -->|"không có người"| NP["No Pose<br/>reset classifier"]
    C --> D["33 Landmarks<br/>image + world"]
    D --> E["XYZ99 + StandardScaler"]
    E --> F["MLP 99→4<br/>plank / pushup / squat / standing"]
    F --> G["EMA 0,20 s<br/>conf < 0,65 → Unknown"]
    D --> H["Geometry<br/>góc khớp, tư thế, visibility"]
    D --> S["Standing/Squat Specialist<br/>18 đặc trưng"]
    G --> R["Recognizer H23/H24<br/>posture gating + forearm prehold"]
    H --> R
    S --> R
    R --> FSM["RepCounter FSM<br/>Squat · Push-up"]
    R --> PT["PlankTimer<br/>Current / Total / Best"]
    FSM --> UI["PySide6 GUI<br/>skeleton · nhãn · count · timer"]
    PT --> UI
    NP --> UI
```

Ứng dụng có hai nhánh. Nhánh **học máy** (XYZ99 → MLP → EMA) cho ra nhãn tư thế. Nhánh **hình học** (góc khớp, visibility, chữ ký tám tọa độ) quyết định một tư thế có đủ điều kiện để đếm hoặc tính giờ hay không. Thời gian luôn lấy từ timestamp của nguồn (`PACKET_US_V2`), không dùng tốc độ xử lý của máy. Chi tiết xem [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## 4. Cấu trúc repository

```
PoseFit-Experiment/
├── README.md, requirements.txt, .gitignore
├── desktop/                      Ứng dụng desktop H30 (Windows)
│   ├── install_windows.ps1       Cài môi trường + Qt vendored + preflight
│   ├── Install_PoseFit.cmd       Nhấp đôi để cài
│   ├── PoseFit.cmd               Nhấp đôi để mở GUI
│   ├── RELEASE_SHA256SUMS.txt    SHA-256 của 52 tệp source/model H30
│   ├── requirements-*.txt        Lock môi trường đã kiểm chứng, Qt hash-pinned
│   ├── tools/verify_release.py   Kiểm tra toàn vẹn (chỉ đọc)
│   ├── vendor/pip_generated/     27 tệp metadata Qt mà guard H30 yêu cầu
│   └── runs/                     Source + model H30, giữ nguyên byte và cấu trúc gốc
│       ├── posefit_09g7_release_v1/                 MLP, scaler, encoder, runtime, guard
│       ├── posefit_experiment_09h23_.../            Specialist Standing/Squat
│       ├── posefit_experiment_09h24_.../            Forearm single-settle handoff
│       └── posefit_experiment_09h30_.../            Engine, worker, GUI, launch.py
├── colab/
│   ├── PoseFit.ipynb             Notebook Google Colab (tiếng Việt, 12 phần)
│   └── PoseFit_colab_assets.zip  Bundle source/model cho notebook và CLI
├── tests/                        Unit, integration và regression tests
├── docs/                         ARCHITECTURE, INSTALLATION, LIMITATIONS
├── assets/                       Ảnh giao diện
└── recorder/                     Công cụ quay dữ liệu 09H.2 (lưu trữ, xem recorder/README.md)
```

Các thư mục `runs/...` giữ **nguyên tên và cấu trúc tương đối của H30**. Lý do: release guard của H30 xác minh đường dẫn và hash của từng tệp, nên đổi tên hay di chuyển sẽ làm ứng dụng từ chối khởi động. Source, model và ngưỡng không bị sửa đổi.

## 5. Cài đặt và chạy ứng dụng desktop (Windows)

**Yêu cầu:** Windows 10/11 64-bit, **Python 3.11.9 64-bit** cài kèm Python Launcher (`py`), Internet cho lần cài đầu; môi trường sau khi cài chiếm khoảng 2,4 GB.

```powershell
git clone https://github.com/Bnthien199/PoseFit-Experiment.git
cd PoseFit-Experiment
powershell -ExecutionPolicy Bypass -File desktop\install_windows.ps1
```

Script cài đặt sẽ:
1. Kiểm tra Python đúng 3.11.9.
2. Tạo `desktop\.venv` (H30 chỉ chấp nhận môi trường ở vị trí này).
3. Cài thư viện theo pin của `requirements.txt` và lock `desktop\requirements-lock-windows.txt`.
4. Cài PySide6-Essentials/shiboken6 6.8.3 từ wheel PyPI có kiểm hash vào thư mục Qt vendored.
5. Xác minh 52 tệp source/model và 2.315 tệp Qt, rồi chạy preflight H30 (không mở camera).

Có thể nhấp đôi `desktop\Install_PoseFit.cmd` thay cho lệnh trên.

**Khởi chạy:**

```powershell
desktop\PoseFit.cmd
```

1. Nguồn mặc định là **Webcam**. Chọn backend `DSHOW` hoặc `MSMF` và chỉ số camera (thường là `0`).
2. Nhấn **Start**. GUI hiển thị khung hình, skeleton, nhãn AI kèm độ tin cậy EMA, số lần Squat/Push-up và Plank Current/Total/Best.
3. **Reset** (`R`) đưa bộ đếm và timer về 0. **Stop** (`Esc`) đóng nguồn. `Ctrl+Q` thoát.
4. Ô **Skeleton** bật/tắt phần vẽ khung xương. Phần vẽ chỉ để hiển thị, không ảnh hưởng nhận diện.

Kiểm tra mà không mở GUI: `desktop\PoseFit.cmd --preflight-only`.

> Bốn mục *"recorded development RGB"* trong danh sách nguồn của GUI trỏ tới video phát triển có hình người tham gia. Các video này **không được phát hành** nên chọn chúng sẽ báo lỗi. Để xử lý video của bạn, dùng CLI hoặc Colab bên dưới.

### Xử lý tệp video trên máy (CLI)

CLI dùng cùng engine H30 qua adapter của bundle Colab. Đầu ra gồm video có overlay, CSV từng frame và summary JSON.

```powershell
Expand-Archive colab\PoseFit_colab_assets.zip -DestinationPath work
desktop\.venv\Scripts\python.exe -m pip install av==16.0.1
desktop\.venv\Scripts\python.exe work\posefit_colab\run.py --input duong_dan\video.mp4 --output work\ket_qua
```

Kết quả nằm trong `work\ket_qua\`: `PoseFit_result.mp4`, `PoseFit_predictions.csv` và `PoseFit_summary.json`.

## 6. Hướng dẫn Google Colab

1. Mở [Google Colab](https://colab.research.google.com/), chọn **File → Upload notebook** rồi chọn `colab/PoseFit.ipynb`.
2. Chọn **Runtime → Run all**.
3. Khi notebook yêu cầu (phần 02), upload `colab/PoseFit_colab_assets.zip`.
4. Khi notebook yêu cầu (phần 09), upload **một video** MP4/MOV/AVI/WebM mà bạn có quyền sử dụng.
5. Xem video kết quả có skeleton, nhãn, số lần và timer, cùng bảng tổng kết. Notebook tự tải `PoseFit_results.zip`.

Notebook tự cài Python 3.11.9 và đúng phiên bản thư viện (cần Internet, CPU là đủ), đồng thời kiểm SHA-256 toàn bộ source/model trước khi nạp.

> **Trạng thái:** notebook và bundle đã được kiểm tra cấu trúc, hash và chạy CLI cục bộ. Repository này **chưa có bằng chứng Run All trên Google Colab thật** và chưa có liên kết Colab công khai.

## 7. Kết quả thực nghiệm (H30)

| Metric | Kết quả | Giao thức và mẫu số |
|---|---|---|
| Classification Accuracy | 29,47% | Bộ tham chiếu CL-DEV-57: 13.095 frame có nhãn hoạt động từ 40 video phát triển, 4 lớp |
| Macro-F1 | 33,51% | Cùng bộ CL-DEV-57, trung bình 4 lớp |
| UPRIGHT Compatibility | 70,23% | 15.874 frame người đứng thẳng có nhãn posture. Đo khả năng tương thích tư thế đứng, **không phải accuracy phân loại** |
| Squat MAE | 1,375 rep | 16 đoạn đếm chính (primary scopes); khớp tuyệt đối 8/16; thừa 3, thiếu 19 rep |
| Push-up MAE | 2,000 rep | 7 đoạn đếm chính; khớp tuyệt đối 2/7; thừa 0, thiếu 14 rep |
| Forearm Plank Coverage | 91,89% | 4 khoảng giữ tham chiếu tổng 83,756 s; có credit hợp lệ 76,960 s. Là **độ phủ**, không phải độ chính xác stopwatch |
| RGB Engine Throughput | 22,69 frame/s | Thời gian xử lý của engine trên 2.505 frame RGB lịch sử (median 43,59 ms/frame). **Không phải FPS webcam end-to-end** |

**Lưu ý khi đọc kết quả**
- Mọi số liệu đo trên **dữ liệu phát triển** của nhóm, không có tập kiểm định độc lập hoàn toàn. Tham chiếu chủ yếu do một người gán nhãn.
- Accuracy bị chi phối bởi lớp standing (chiếm khoảng 52,5% số frame). Baseline "luôn đoán standing" đạt 52,55%, cao hơn Accuracy của hệ thống.
- MAE đo trên tổng số lần của từng đoạn, không xác định cụ thể rep vật lý nào bị bỏ sót.
- Kiểm thử phần mềm: 71/72 test an toàn tổng hợp PASS. Test còn lại là lỗi H30 đã biết, xem mục 8.

## 8. Hạn chế

- **H30 là nguyên mẫu nghiên cứu.** Chưa được nghiệm thu như sản phẩm.
- **Chưa có tập kiểm định độc lập hoàn toàn.** Các tập development/validation/held-out đều gồm người đã xuất hiện trong quá trình phát triển.
- **Dataset lịch sử còn hạn chế:** lớp standing đến từ một nguồn ảnh riêng, nhãn gán theo clip, và đặc trưng XYZ99 thô còn phụ thuộc vị trí/kích thước người trong khung hình.
- **Có thể nhận diện nhầm Standing và Squat**, đặc biệt ở pha đứng của động tác squat.
- **Bộ đếm có thể đếm thiếu** khi động tác nhanh, góc quay bất lợi hoặc landmark bị che.
- **PlankTimer còn giới hạn:** một tư thế chống thẳng tay không hợp lệ, nếu bị gán nhãn plank, có thể được cộng khoảng 2 s (lỗi đã biết, cố ý **không sửa** trong H30). Timer chưa được đối chiếu với stopwatch độc lập.
- **Webcam và GUI native chưa được kiểm định đầy đủ** trên nhiều máy, camera và driver. Việc cài sạch trên máy khác mới được thử trong phạm vi ghi ở [docs/INSTALLATION.md](docs/INSTALLATION.md).

Chi tiết: [docs/LIMITATIONS.md](docs/LIMITATIONS.md).

## 9. Hướng phát triển

Các hướng dưới đây là **nghiên cứu tương lai, chưa có trong bản phát hành H30**:

- Làm sạch dữ liệu và gán nhãn theo frame thay vì theo clip.
- Body-centered normalization cho đặc trưng landmark.
- Tách Posture Recognition (tư thế tĩnh) và Activity Recognition (hoạt động).
- Bổ sung temporal features (chuỗi thời gian) cho mô hình.
- Cải thiện RepCounter để giảm đếm thiếu.
- Cải thiện điều kiện hợp lệ của Forearm PlankTimer.
- Kiểm định độc lập với người tham gia mới và tham chiếu stopwatch/rep do người quan sát.

## 10. Kiểm thử

```powershell
desktop\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

| Bộ test | Nội dung |
|---|---|
| `test_release_integrity.py` | SHA-256 của 52 tệp H30, manifest model, pin H23/H24, bundle Colab, cấu trúc notebook |
| `test_model_loading.py` | MLP 99→4, StandardScaler 99 chiều, thứ tự nhãn, specialist; preflight chính thức có guard |
| `test_h30_components.py` | 24 test RepCounter/PlankTimer/Recognizer trên dữ liệu tổng hợp (1 test là lỗi đã biết, đánh dấu `expectedFailure`) |
| `test_pipeline_lifecycle.py` | Engine với khung hình không có người (No Pose), timestamp trùng, đổi nguồn; GUI Start/Reset/Stop, đổi nguồn, kết thúc nguồn |

## 11. Ghi chú về dữ liệu và quyền riêng tư

Repository **không chứa** video, ảnh người tham gia, dataset, nhãn tham chiếu hay hồ sơ thực nghiệm. Các mô hình đi kèm (`.keras`, `.pkl`, `.joblib`) chỉ chứa tham số đã huấn luyện. Thư mục `recorder/` là công cụ thu dữ liệu đã dùng trong giai đoạn trước, được giữ nguyên để lưu trữ.

Bên thứ ba: MediaPipe, TensorFlow, OpenCV, scikit-learn, NumPy và Qt for Python (PySide6, LGPLv3) thuộc bản quyền của các tác giả tương ứng. Xem `desktop/runs/posefit_09g7_release_v1/THIRD_PARTY_NOTICES.md`.

---

Đồ án môn Thị giác máy tính — Nhóm 08.
