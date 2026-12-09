# Kiến trúc PoseFit H30

Tài liệu này mô tả đúng luồng xử lý trong source H30 được phát hành (`desktop/runs/`). Tên module được dẫn để đối chiếu.

## 1. Thành phần và vị trí trong source

| Thành phần | Tệp |
|---|---|
| Entry point desktop | `posefit_experiment_09h30_.../launch.py` |
| Đường dẫn, policy, nạp model (`models()`) | `.../09h30.../code/common30.py` |
| PySide6 GUI (`Window`) | `.../09h30.../code/gui30.py` |
| Luồng xử lý nền (`Worker`, QThread) | `.../09h30.../code/worker30.py` |
| Nguồn camera / video (`CameraSource`, `RecordingSource`) | `.../09h30.../code/source30.py` |
| Engine một khung hình (`Engine.process`) | `.../09h30.../code/engine30.py` |
| Recognizer H24 (forearm single-settle handoff) | `.../09h30.../code/runtime24.py` |
| Recognizer H23 (geometry, specialist) | `.../09h30.../code/runtime23.py`, `features23.py` |
| MediaPipe có timestamp, Classifier (XYZ99, EMA), RepCounter, PlankTimer, Tracker | `posefit_09g7_release_v1/clock_runtime/posefit_runtime.py` |
| Hợp đồng thời gian `PACKET_US_V2` | `posefit_09g7_release_v1/clock_runtime/clock_contract.py` |
| Chẩn đoán chất lượng landmark (chỉ hiển thị) | `posefit_09g7_release_v1/clock_runtime/landmark_quality.py` |
| Release guard (hash, phiên bản, đường dẫn) | `posefit_09g7_release_v1/app/bundle_guard.py`, `environment_guard.py` |
| MLP, StandardScaler, LabelEncoder | `posefit_09g7_release_v1/bundle/` |
| Specialist Standing/Squat | `posefit_experiment_09h23_.../models/upright_runtime.joblib` |

## 2. Luồng xử lý một khung hình

1. **Nguồn.** `CameraSource` (OpenCV, backend DSHOW/MSMF, đặt 640×480 @ 30) hoặc `RecordingSource` cung cấp `(ảnh BGR, timestamp ns, khóa nguồn, chỉ số frame)`. Timestamp camera lấy từ `perf_counter_ns` lúc đọc; timestamp video lấy từ clock nguồn đã ghi.
2. **Cổng frame.** `FrameGate` từ chối frame có chỉ số hoặc timestamp trùng hay lùi. Đổi nguồn mà không reset sẽ bị từ chối.
3. **Tiền xử lý.** Ảnh rộng hơn 640 px được thu nhỏ về 640 px (INTER_AREA), sau đó đổi BGR→RGB.
4. **MediaPipe Pose 0.10.21.** Cấu hình `model_complexity=1`, `smooth_landmarks=True`, `min_detection_confidence=0.6`, `min_tracking_confidence=0.6`, không segmentation. Kết quả là 33 landmark ảnh (x, y, z, visibility) và world landmarks. Timestamp được truyền theo `PACKET_US_V2`.
5. **Không thấy người → `No Pose`.** Classifier được reset và độ tin cậy bằng 0.
6. **Phân loại.** Landmark được trải thành vector **XYZ99** `[x0,y0,z0,…,x32,y32,z32]` (không chuẩn hóa theo thân, không dùng visibility), qua `StandardScaler` rồi vào **MLP 99→4** (plank, pushup, squat, standing). MLP suy luận tối đa 10 lần/giây theo thời gian nguồn. Xác suất được làm mượt bằng **EMA theo thời gian** (`smoothing_seconds=0.20`); độ tin cậy sau EMA dưới **0,65** cho nhãn `Unknown`.
7. **Recognizer (`runtime24.Recognizer`, chế độ nội bộ `CANDIDATE_A` của H23).** Kết hợp nhãn MLP với:
   - **Geometry:** góc khớp, tư thế cơ thể, visibility, chọn phía cơ thể còn quan sát được.
   - **Specialist Standing/Squat:** mô hình scikit-learn với 18 đặc trưng, phân xử giữa standing và squat.
   - **Forearm prehold và single-settle handoff (H24):** nhận diện tư thế chống cẳng tay ổn định. Handoff chỉ chuyển bằng chứng ổn định, không chuyển thời gian.
8. **Tracker và FSM.**
   - **RepCounter** đếm theo chu kỳ UP → DOWN → UP. Squat: xuống khi góc < 110°, lên khi > 150°. Push-up: xuống < 100°, lên > 150°. Cần dwell 100 ms qua ngưỡng, tối thiểu 350 ms từ DOWN đến UP, timeout 10 s. Mất quan sát > 250 ms hủy dwell; > 600 ms reset chuyển động. Policy `P0`.
   - **PlankTimer** cần 1 s ổn định để qualify, cho phép dịch chuyển chữ ký tám tọa độ tối đa 0,035. Credit tính bằng chênh lệch timestamp giữa hai quan sát hợp lệ; gap > 250 ms phá qualification. Đầu ra gồm Current (đợt đang giữ), Total (tổng credit) và Best (đợt dài nhất).
9. **Đầu ra.** `Packet` gồm ảnh RGB, landmark, nhãn, độ tin cậy, số lần, timer, trạng thái FSM, lý do quyết định và cảnh báo chất lượng.

## 3. Vòng đời phiên trong GUI

- `Start` tạo `Worker` (QThread) với token `(session, revision)`. Worker tạo `Engine` mới cho mỗi phiên.
- Mỗi packet được GUI xác nhận (ack) trước khi worker xử lý frame tiếp theo. Video được phát theo nhịp timestamp nguồn.
- `Reset` tăng `revision`. Packet thuộc revision cũ bị bỏ ngay; engine reset toàn bộ bộ đếm và timer.
- `Stop` hoặc đổi nguồn/backend/chỉ số camera sẽ dừng worker, đóng nguồn, đóng MediaPipe và xóa hiển thị. Packet đến muộn bị bỏ qua.
- Đóng cửa sổ khi worker đang chạy sẽ dừng worker trước, rồi mới đóng.

## 4. Release guard

`common30.models()` chạy trước khi mở GUI hoặc camera:

1. Kiểm SHA-256 các tệp ghim trong `09h24.../RUNTIME_MANIFEST.json`.
2. `bundle_guard.preflight()` kiểm tra:
   - manifest model (hash ràng buộc cứng trong `release_config.py`), thứ tự nhãn, kích thước tensor;
   - hash từng artifact;
   - phiên bản Python và thư viện chính xác;
   - môi trường: module khoa học phải nạp từ `desktop/.venv`, Qt phải nạp từ `deps/` với 2.315 tệp khớp hash.
3. Nạp MLP ở chế độ `safe_mode` và chạy smoke test xác suất.
4. Kiểm hash specialist H23 và `features23.py`.

Guard từ chối thay vì tự sửa môi trường. Đây là lý do repository giữ nguyên cấu trúc `runs/` và cung cấp script cài đặt tái tạo đúng môi trường.

## 5. Adapter Colab/CLI

`colab/PoseFit_colab_assets.zip` chứa 36 tệp source/model (giống hệt các tệp tương ứng trong `desktop/runs/`) và adapter headless (`adapter.py`, `video_io.py`, `run.py`). Adapter:

- kiểm hash và phiên bản khoa học, rồi gọi nguyên `Engine` H30;
- đọc timestamp thật (PTS) của video bằng PyAV và từ chối PTS trùng hoặc lùi;
- vẽ overlay và xuất MP4 H.264, CSV từng frame, summary JSON.

Adapter không gọi guard desktop Windows và không dùng Qt.
