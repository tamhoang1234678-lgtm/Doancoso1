# Lớp học nhỏ

Ứng dụng desktop quản lý lớp học thêm, viết bằng Python và PySide6. Dữ liệu dùng SQLite và được lưu cục bộ riêng trên từng máy.

## Chạy từ mã nguồn

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

Mặc định, dữ liệu của mỗi người dùng được lưu tại `%LOCALAPPDATA%\LopHocNho\lop_hoc_nho.sqlite3`. Tệp mẫu rỗng `assets/lop_hoc_nho_mau.sqlite3` được chép sang vị trí này lần đầu mở ứng dụng; các lần sau không ghi đè dữ liệu đang có. Có thể đổi đường dẫn database bằng biến môi trường `LOPHOCNHO_DB_PATH`.

## Kiểm tra

```powershell
python -m unittest discover -s tests -v
python main.py --smoke-test
```

## Tạo gói gửi cho Windows

Máy build cần Python 3.14, PySide6, Nuitka và trình biên dịch Zig hoặc Visual Studio C++ 2022. Nuitka có thể tải Zig khi build nếu máy có kết nối mạng. Tạo gói bằng:

```powershell
powershell -ExecutionPolicy Bypass -File .\tools\build_windows.ps1
```

Script chạy kiểm thử, tạo lại database mẫu, đóng gói ứng dụng ở chế độ standalone, rồi xác nhận `.exe` và tệp `.db` mẫu có trong gói. Tệp ZIP gửi đi được tạo tại `release\LopHocNho-windows-x64.zip`. Người nhận giải nén thư mục và chạy `LopHocNho.exe`; không cần cài Python hoặc PySide6. Khi chạy lần đầu, ứng dụng tự chép database mẫu thành database riêng trong `%LOCALAPPDATA%\LopHocNho` trên máy đó.

Không gửi database đang dùng thật thay cho database mẫu. Hãy giữ `assets/lop_hoc_nho_mau.sqlite3` trống để mỗi người nhận bắt đầu với dữ liệu riêng.
