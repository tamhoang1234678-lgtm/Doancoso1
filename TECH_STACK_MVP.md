# Định hướng công nghệ cho ứng dụng desktop quản lý lớp học thêm

## 1. Mục tiêu

Xây dựng ứng dụng desktop cho giáo viên hoặc trung tâm nhỏ, tập trung vào quản lý học sinh, lớp và lịch học, điểm danh, học phí và màn hình tổng quan. MVP ưu tiên chạy ổn định trên máy tính cá nhân; chưa cần máy chủ hay kết nối Internet để dùng các chức năng chính.

## 2. Công nghệ chính

| Phần | Công nghệ chọn | Dùng để |
|---|---|---|
| Ngôn ngữ | **Python** | Xử lý nghiệp vụ và dữ liệu |
| Giao diện desktop | **PySide6 (Qt for Python)** | Tạo cửa sổ, biểu mẫu, bảng dữ liệu và điều hướng |
| Thiết kế giao diện | **Qt Widgets và Qt Designer** | Dựng giao diện desktop; có thể bắt đầu bằng Widgets để giữ MVP đơn giản |
| Cơ sở dữ liệu | **SQLite** | Lưu dữ liệu cục bộ trong một tệp, không cần cài máy chủ |
| Truy cập dữ liệu | **`sqlite3` (thư viện chuẩn Python)** | Đọc và ghi SQLite mà không cần cài thêm ORM |
| Đóng gói ứng dụng | **PyInstaller** | Tạo bản chạy trên Windows để cài hoặc sử dụng |

## 3. Công cụ phát triển

- **PyCharm hoặc VS Code**: viết mã Python.
- **Python virtual environment (`venv`) và `pip`**: quản lý môi trường và cài PySide6.
- **Qt Designer**: tùy chọn để thiết kế biểu mẫu trực quan; có thể tạo giao diện bằng Python nếu muốn khởi đầu gọn.
- **Git**: lưu lịch sử mã nguồn.

## 4. Cách tổ chức ứng dụng

Tổ chức thành một ứng dụng desktop Python, chia mã nguồn theo nghiệp vụ:

- `students`: hồ sơ học sinh và thông tin liên hệ.
- `classes`: lớp học, lịch học và danh sách học sinh.
- `attendance`: buổi học và điểm danh.
- `tuition`: khoản phải thu, khoản đã đóng và số dư còn thiếu.
- `dashboard`: số liệu tổng quan và các việc cần theo dõi.
- `database`: kết nối SQLite, mô hình dữ liệu và thao tác lưu trữ.

Giao diện gọi lớp xử lý nghiệp vụ; lớp nghiệp vụ làm việc với cơ sở dữ liệu qua tầng lưu trữ. Cách chia này giúp từng phần dễ bảo trì và có thể thay đổi cách lưu dữ liệu về sau.

## 5. Lộ trình triển khai

1. Tạo ứng dụng PySide6, cửa sổ chính và điều hướng giữa các màn hình.
2. Thiết kế dữ liệu SQLite và chức năng thêm, sửa, tìm kiếm học sinh, lớp học.
3. Bổ sung lịch học và điểm danh theo từng buổi.
4. Bổ sung theo dõi học phí, khoản còn thiếu và màn hình tổng quan.
5. Đóng gói bản Windows bằng PyInstaller; bổ sung chức năng sao lưu tệp dữ liệu trước khi đưa vào sử dụng thường xuyên.

## 6. Để sau MVP

Tạm hoãn đồng bộ nhiều thiết bị, máy chủ/API, ứng dụng web hoặc di động, thanh toán trực tuyến, nhắn tin hàng loạt, AI và phân tích dữ liệu nâng cao. Có thể xem xét kiến trúc máy chủ và PostgreSQL nếu sau này cần nhiều người dùng hoặc chia sẻ dữ liệu qua mạng.

## Quyết định công nghệ

**Python + PySide6/Qt Widgets + `sqlite3` + SQLite**, sau đó đóng gói bản Windows bằng **PyInstaller**. Đây là hướng đi cụ thể cho MVP desktop, chạy cục bộ và không đòi hỏi hạ tầng máy chủ.
