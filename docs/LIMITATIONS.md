# Hạn chế đã biết của PoseFit H30

H30 được giữ làm phiên bản mặc định của đồ án. Các hạn chế dưới đây được công bố đầy đủ và **không được sửa** trong bản phát hành này.

## Phạm vi dữ liệu và đánh giá

- Mọi số liệu đo trên dữ liệu phát triển của nhóm. Các tập development (C01+C02), validation (C03) và held-out (C04) đều gồm người đã xuất hiện trong quá trình phát triển, nên **không phải tập kiểm định độc lập**.
- Tham chiếu phần lớn do **một người** gán nhãn và chưa đo độ đồng thuận giữa người gán nhãn.
- Dữ liệu huấn luyện lịch sử có lớp standing đến từ một nguồn ảnh riêng; nhãn gán theo clip. Đặc trưng XYZ99 thô còn chứa vị trí và kích thước người trong ảnh, nên mô hình có thể học đặc điểm của nguồn ảnh thay vì của tư thế.
- Accuracy 29,47% thấp hơn baseline "luôn đoán standing" (52,55%) vì standing chiếm khoảng 52,5% số frame tham chiếu.

## Nhận diện

- **Nhầm Standing ↔ Squat**, nhất là ở pha đứng của động tác squat. Chỉ số UPRIGHT Compatibility 70,23% đo khả năng tương thích tư thế đứng, không phải accuracy phân loại.
- `Unknown` xuất hiện khi độ tin cậy sau EMA < 0,65; đây không phải lớp "không tập".

## Đếm số lần

- Squat MAE 1,375 (16 đoạn, thiếu 19, thừa 3). Push-up MAE 2,000 (7 đoạn, thiếu 14, thừa 0). Bộ đếm có xu hướng **đếm thiếu**.
- Tổng đếm không xác định cụ thể rep vật lý nào bị bỏ sót. Chưa có tham chiếu từng sự kiện rep do người quan sát.

## Forearm PlankTimer

- Coverage 91,89% là **độ phủ** trên 4 khoảng giữ tham chiếu (83,756 s). Đây không phải độ chính xác stopwatch.
- **Lỗi đã biết:** trên dữ liệu tổng hợp, tư thế chống thẳng tay (không phải forearm) bị gán nhãn `plank` vẫn được cộng khoảng 2 s qua nhánh accepted Plank + generic geometry. Test `test_KNOWN_DEFECT_unsupported_extended_support_must_not_be_forearm` ghi nhận lỗi này dưới dạng `expectedFailure`.
- Chưa đối chiếu với stopwatch độc lập. High Plank nằm ngoài phạm vi.

## Ứng dụng và môi trường

- Chỉ hỗ trợ **Windows 64-bit, Python 3.11.9** và đúng phiên bản thư viện. Guard từ chối mọi khác biệt.
- **Webcam chưa kiểm định đầy đủ.** Trong môi trường phát triển, camera 0 (DSHOW/MSMF) không mở được. Tốc độ FPS webcam thực tế và độ trễ từ lúc chụp đến lúc hiển thị chưa được đo.
- **GUI native** đã được dựng và điều khiển tự động (Start/Stop/Reset/Skeleton) để quay video demo. Việc kiểm định thủ công trên nhiều máy và nhiều màn hình chưa được thực hiện.
- Danh sách nguồn video trong GUI chỉ trỏ tới 4 video phát triển nội bộ (không phát hành). Video của người dùng được xử lý qua CLI hoặc Colab.
- RGB Engine Throughput 22,69 frame/s chỉ đo thời gian xử lý của engine, không bao gồm decode, giao diện hay camera.
- Notebook Colab **chưa có bằng chứng Run All trên Google Colab thật** trong repository này.

## Các nhánh nghiên cứu không phát hành

C_Combined, F1, S1, C4h, C5 và các thực nghiệm độc lập là nhánh nghiên cứu: chúng không thay thế H30 và không có trong repository.
