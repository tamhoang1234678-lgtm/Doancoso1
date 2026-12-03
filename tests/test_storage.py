import unittest
from datetime import date
from pathlib import Path

from tutor_app.storage import Storage, create_user_database_copy


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.db_path = Path.cwd() / ".tutor_app_test.sqlite3"
        self.backup_path = Path.cwd() / ".tutor_app_test_backup.sqlite3"
        self.db_path.unlink(missing_ok=True)
        self.backup_path.unlink(missing_ok=True)
        self.db = Storage(self.db_path)

    def tearDown(self):
        self.db_path.unlink(missing_ok=True)
        self.backup_path.unlink(missing_ok=True)

    def test_student_create_search_update_and_delete(self):
        student_id = self.db.add_student("  An Nguyễn ", "0901", "Chị An", "Toán")
        self.assertEqual(self.db.students("0901")[0]["name"], "An Nguyễn")
        self.db.update_student(student_id, phone="0902", active=0)
        self.assertEqual(self.db.students()[0]["phone"], "0902")
        self.assertEqual(self.db.students(active_only=True), [])
        self.db.delete_student(student_id)
        self.assertEqual(self.db.students(), [])

    def test_class_enrollment_attendance_and_tuition(self):
        today = date.today()
        session_day = today.isoformat()
        month = today.strftime("%Y-%m")

        student_id = self.db.add_student("Bình")
        class_id = self.db.add_class("Toán 9A", "Toán", schedule="T2, T4", monthly_fee=500_000)
        self.db.enroll_student(student_id, class_id)
        self.assertEqual(self.db.classes()[0]["student_count"], 1)

        roster = self.db.attendance_roster(class_id, session_day)
        self.assertEqual(roster[0]["status"], "present")
        self.db.save_attendance(class_id, session_day, [{"student_id": student_id, "status": "excused", "note": "Báo nghỉ"}])
        self.assertEqual(self.db.attendance_roster(class_id, session_day)[0]["status"], "excused")

        self.db.ensure_month_charges(month)
        charge = self.db.tuition_rows(month)[0]
        self.assertEqual(charge["remaining"], 500_000)
        self.db.record_payment(charge["id"], 200_000, "Đợt 1")
        charge = self.db.tuition_rows(month)[0]
        self.assertEqual(charge["paid"], 200_000)
        self.assertEqual(charge["remaining"], 300_000)

    def test_rejects_invalid_records_and_overpayment(self):
        month = date.today().strftime("%Y-%m")
        with self.assertRaises(ValueError):
            self.db.add_student(" ")
        with self.assertRaises(ValueError):
            self.db.add_class("", "Toán")
        student_id = self.db.add_student("Chi")
        class_id = self.db.add_class("Anh 7", "Tiếng Anh", monthly_fee=100)
        self.db.enroll_student(student_id, class_id)

        self.db.ensure_month_charges(month)
        charge = self.db.tuition_rows(month)[0]
        with self.assertRaises(ValueError):
            self.db.record_payment(charge["id"], 101)

    def test_class_can_be_edited_and_closed(self):
        class_id = self.db.add_class("Toán 6", "Toán", monthly_fee=300_000)
        self.db.update_class(class_id, name="Toán 6A", schedule="T3, T6", active=0)
        record = self.db.classes()[0]
        self.assertEqual(record["name"], "Toán 6A")
        self.assertEqual(record["schedule"], "T3, T6")
        self.assertEqual(record["active"], 0)
        self.assertEqual(self.db.classes(active_only=True), [])

    def test_database_backup_preserves_records(self):
        self.db.add_student("Hà", "0912")
        self.db.backup_to(self.backup_path)
        restored = Storage(self.backup_path)
        self.assertEqual(restored.students()[0]["name"], "Hà")
        with self.assertRaises(ValueError):
            self.db.backup_to(self.db_path)

    def test_template_is_copied_once_for_each_user(self):
        template_path = Path.cwd() / ".tutor_app_template_test.sqlite3"
        first_path = Path.cwd() / ".tutor_app_user_one.sqlite3"
        second_path = Path.cwd() / ".tutor_app_user_two.sqlite3"
        paths = (template_path, first_path, second_path)
        for path in paths:
            path.unlink(missing_ok=True)
        try:
            Storage(template_path)
            create_user_database_copy(first_path, template_path)
            first_user = Storage(first_path)
            first_user.add_student("Riêng người dùng một")
            create_user_database_copy(first_path, template_path)
            create_user_database_copy(second_path, template_path)
            second_user = Storage(second_path)
            self.assertEqual([r["name"] for r in first_user.students()], ["Riêng người dùng một"])
            self.assertEqual(second_user.students(), [])
        finally:
            for path in paths:
                path.unlink(missing_ok=True)

    def test_blocks_deleting_student_or_class_with_history(self):
        today = date.today()
        student_id = self.db.add_student("Khánh")
        class_id = self.db.add_class("Lý 10", "Vật lý", monthly_fee=400_000)
        self.db.enroll_student(student_id, class_id)
        self.db.ensure_month_charges(today.strftime("%Y-%m"))

        with self.assertRaises(ValueError):
            self.db.delete_student(student_id)
        with self.assertRaises(ValueError):
            self.db.delete_class(class_id)
if __name__ == "__main__":
    unittest.main()