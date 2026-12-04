# Định hướng công nghệ cho ứng dụng desktop quản lý lớp học thêm

## 1. Mục tiêu

Xây dựng ứng dụng desktop cho giáo viên hoặc trung tâm nhỏ, tập trung vào quản lý học sinh, lớp và lịch học, điểm danh, học phí và màn hình tổng quan. MVP ưu tiên chạy ổn định trên máy tính cá nhân; chưa cần máy chủ hay kết nối Internet để dùng các chức năng chính.

## 2. Công nghệ chính

| Phần | Công nghệ chọn | Dùng để |
|---|---|---|
| Ngôn ngữ | **Python** | Xử lý nghiệp vụ và dữ liệu |
| Giao diện desktop | **PySide6 (`PySide6>=6.8,<6.11`)** | Tạo cửa sổ, biểu mẫu, bảng dữ liệu, biểu đồ và điều hướng |
| Thiết kế giao diện | **Qt Widgets & QSS** | Dựng giao diện trực tiếp bằng Python và stylesheet (`tutor_app/ui/styles.py`) để dễ kiểm soát phiên bản |
| Cơ sở dữ liệu | **SQLite** | Lưu dữ liệu cục bộ trong một tệp (`WAL`, bật `foreign_keys`), không cần cài máy chủ |
| Truy cập dữ liệu | **`sqlite3` (thư viện chuẩn Python)** | Đọc/ghi SQLite, giao dịch nguyên tử, tìm kiếm tiếng Việt không dấu và sao lưu/khôi phục |
| Đóng gói ứng dụng | **Nuitka (`Nuitka==4.1.1`) qua `pyside6-deploy`** | Biên dịch sang mã máy và xuất tệp chạy độc lập `LopHocNho.exe` trên Windows (cấu hình tại `pysidedeploy.spec` và `tools/build_windows.ps1`) |

## 3. Công cụ phát triển

- **PyCharm hoặc VS Code**: viết và gỡ lỗi mã Python.
- **Python virtual environment (`venv`) và `pip`**: quản lý môi trường và cài đặt thư viện theo `requirements.txt`.
- **`unittest` (thư viện chuẩn Python)**: kiểm thử tự động tầng dữ liệu (`test_storage.py`), lịch học (`test_schedule.py`) và giao diện (`test_window.py`).
- **`pyside6-deploy` & Nuitka**: đóng gói ứng dụng thành tệp thực thi trên Windows.
- **Git**: lưu lịch sử mã nguồn.

## 4. Cách tổ chức ứng dụng

Tổ chức thành một ứng dụng desktop Python, tách biệt rõ tầng giao diện, nghiệp vụ và lưu trữ:

- `tutor_app/ui/pages/students.py` (`students`): hồ sơ học sinh, lọc trạng thái và ngăn thông tin chi tiết.
- `tutor_app/ui/pages/classes.py` (`classes`): lớp học, lịch học và xếp danh sách học sinh.
- `tutor_app/ui/pages/attendance.py` (`attendance`): buổi học và điểm danh chuyên cần.
- `tutor_app/ui/pages/tuition.py` (`tuition`): khoản phải thu, khoản đã đóng, lịch sử thu và số dư còn thiếu.
- `tutor_app/ui/pages/dashboard.py` (`dashboard`): số liệu tổng quan và lịch dạy trong ngày.
- `tutor_app/ui/common.py` & `tutor_app/ui/styles.py`: thành phần giao diện dùng chung (bảng, thẻ chỉ số, biểu đồ tròn `QPainter`) và định dạng QSS.
- `tutor_app/dialogs.py` & `tutor_app/schedule.py`: các hộp thoại nhập liệu và bộ phân tích/kiểm tra trùng lịch học.
- `tutor_app/storage.py`: kết nối SQLite, ràng buộc dữ liệu, sao lưu tự động hằng ngày và khôi phục dữ liệu.
- `tutor_app/window.py` & `main.py`: cửa sổ chính, điều hướng màn hình, biểu tượng ứng dụng và menu thao tác dữ liệu.

Giao diện gọi các phương thức nghiệp vụ của `Storage`; tầng `Storage` thao tác với SQLite qua các giao dịch an toàn. Cách chia này giúp từng phần dễ bảo trì, dễ kiểm thử và thuận tiện mở rộng về sau.

## 5. Lộ trình triển khai

1. Tạo ứng dụng PySide6, cửa sổ chính và điều hướng giữa các màn hình.
2. Thiết kế dữ liệu SQLite và chức năng thêm, sửa, tìm kiếm học sinh, lớp học.
3. Bổ sung lịch học, kiểm tra trùng lịch và điểm danh theo từng buổi.
4. Bổ sung theo dõi học phí, lịch sử thanh toán, khoản còn thiếu và màn hình tổng quan.
5. Bổ sung sao lưu tự động hằng ngày, sao lưu/khôi phục thủ công có kiểm tra toàn vẹn dữ liệu và đóng gói bản Windows (`LopHocNho.exe`) bằng Nuitka qua `pyside6-deploy` (`tools/build_windows.ps1`).

## 6. Để sau MVP

Tạm hoãn đồng bộ nhiều thiết bị, máy chủ/API, ứng dụng web hoặc di động, thanh toán trực tuyến, nhắn tin hàng loạt, AI và phân tích dữ liệu nâng cao. Có thể xem xét kiến trúc máy chủ và PostgreSQL nếu sau này cần nhiều người dùng hoặc chia sẻ dữ liệu qua mạng.

## Quyết định công nghệ

**Python + PySide6/Qt Widgets + `sqlite3` + SQLite**, sau đó đóng gói bản Windows (`LopHocNho.exe`) bằng **Nuitka qua `pyside6-deploy`**. Đây là hướng đi cụ thể cho MVP desktop, chạy cục bộ, hiệu năng cao và không đòi hỏi hạ tầng máy chủ.