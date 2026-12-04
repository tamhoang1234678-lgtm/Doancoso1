import os
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QDate
from PySide6.QtWidgets import QApplication

from tutor_app.storage import Storage
from tutor_app.window import MainWindow, StatusSelectButton


class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.db_path = Path.cwd() / ".tutor_app_window_test.sqlite3"
        self.db_path.unlink(missing_ok=True)
        self.storage = Storage(self.db_path)
        self.window = MainWindow(self.storage)

    def tearDown(self):
        self.window.close()
        self.db_path.unlink(missing_ok=True)

    def test_all_pages_build_and_navigation_refreshes(self):
        self.assertEqual(self.window.stack.count(), 5)
        for page in range(5):
            self.window.show_page(page)
            self.assertEqual(self.window.stack.currentIndex(), page)

    def test_class_roster_attendance_and_monthly_tuition_flow(self):
        today = date.today()
        student_id = self.storage.add_student("Linh", "0909123456")
        class_id = self.storage.add_class("Văn 8A", "Ngữ văn", schedule="T2, T5", monthly_fee=700_000)
        self.storage.enroll_student(student_id, class_id)

        attendance = self.window.pages[3]
        attendance.refresh_classes()
        attendance.day.setDate(QDate(today.year, today.month, today.day))
        self.assertEqual(attendance.table.rowCount(), 1)
        status_btn = attendance.table.cellWidget(0, 2).findChild(StatusSelectButton)
        status_btn.set_value("absent", notify=True)
        with patch("tutor_app.ui.pages.attendance.QMessageBox.information"):
            attendance.save()
        self.assertEqual(self.storage.attendance_roster(class_id, today.isoformat())[0]["status"], "absent")

        tuition = self.window.pages[4]
        tuition.month.setDate(QDate(today.year, today.month, 1))
        with patch("tutor_app.ui.pages.tuition.QMessageBox.information"):
            tuition.generate_charges()
        self.assertEqual(tuition.table.rowCount(), 1)
        self.assertEqual(tuition.cards[0].text(), "700.000 đ")

    def test_students_and_classes_pages_reflect_saved_records(self):
        c1 = self.storage.add_class("Toán 9A", "Toán", monthly_fee=500_000)
        s1 = self.storage.add_student("Thảo", "0909123457", class_ids=[c1])
        students = self.window.pages[1]
        students.refresh()
        self.assertEqual(students.table.rowCount(), 1)
        self.assertEqual(students.table.item(0, 0).text(), "Thảo")
        self.assertEqual(students.table.item(0, 3).text(), "Toán 9A")
        self.storage.add_class("Anh 7B", "Tiếng Anh", monthly_fee=600_000)
        classes = self.window.pages[2]
        classes = self.window.pages[2]
        classes.refresh()

        self.assertEqual(classes.table.rowCount(), 2)

        class_names = {
            classes.table.item(row, 0).text()
            for row in range(classes.table.rowCount())
        }

        self.assertEqual(class_names, {"Toán 9A", "Anh 7B"})
    def test_guarded_catches_sqlite_errors_without_crashing(self):
        bad_file = Path.cwd() / ".tutor_app_not_a_db.txt"
        bad_file.write_text("day khong phai file sqlite", encoding="utf-8")
        try:
            with patch("tutor_app.window.QFileDialog.getSaveFileName", return_value=(str(bad_file), "")), \
                    patch("tutor_app.window.QMessageBox.critical") as mock_critical:
                self.window.backup_database()
                mock_critical.assert_called_once()
        finally:
            bad_file.unlink(missing_ok=True)

if __name__ == "__main__":
    unittest.main()