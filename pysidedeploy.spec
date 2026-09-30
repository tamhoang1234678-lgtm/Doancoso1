[app]
title = LopHocNho
project_dir = .
input_file = main.py
exec_directory = deployment
project_file = 
icon = assets/lop_hoc_nho.ico

[python]
python_path = C:\Users\Admin\AppData\Local\Programs\Python\Python314\python.exe
packages = Nuitka==4.1.1,ordered-set,zstandard

[qt]
qml_files = 
excluded_qml_plugins = 
modules = Core,Gui,Svg,Widgets
plugins = platforms

[nuitka]
macos.permissions = 
mode = standalone
extra_args = --quiet --noinclude-qt-translations --include-data-files=assets/lop_hoc_nho_mau.sqlite3=assets/lop_hoc_nho_mau.sqlite3 --windows-console-mode=disable --output-filename=LopHocNho.exe --zig --assume-yes-for-downloads

