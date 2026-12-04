import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path

from tutor_app.storage import Storage, create_user_database_copy


class StorageTests(unittest.TestCase):
    def setUp(self):
        self._tmp_dir = tempfile.TemporaryDirectory()
        base = Path(self._tmp_dir.name)
        self.db_path = base / ".tutor_app_test.sqlite3"
        self.backup_path = base / ".tutor_app_test_backup.sqlite3"
        self.db = Storage(self.db_path)

    def tearDown(self):
        self._tmp_dir.cleanup()


    def test_student_create_search_update_and_delete(self):
        student_id = self.db.add_student("  An Nguyễn ", "0901234567", "Chị An", "Toán")
        self.assertEqual(self.db.students("0901")[0]["name"], "An Nguyễn")
        self.db.update_student(student_id, phone="09028787878", active=0)
        self.assertEqual(self.db.students()[0]["phone"], "09028787878")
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
        self.db.add_student("Hà", "0912345678")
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

    def test_payment_history_and_void_payment(self):
        month = date.today().strftime("%Y-%m")
        student_id = self.db.add_student("Minh")
        class_id = self.db.add_class("Hóa 11", "Hóa học", monthly_fee=500_000)
        self.db.enroll_student(student_id, class_id)
        self.db.ensure_month_charges(month)

        charge = self.db.tuition_rows(month)[0]
        self.db.record_payment(charge["id"], 300_000, "Thu nhầm 300k")
        history = self.db.payments_for_charge(charge["id"])
        self.assertEqual(len(history), 1)
        self.assertIsNone(history[0]["voided_at"])

        self.db.void_payment(history[0]["id"])
        updated_charge = self.db.tuition_rows(month)[0]
        self.assertEqual(updated_charge["paid"], 0)
        self.assertEqual(updated_charge["remaining"], 500_000)
        self.assertIsNotNone(self.db.payments_for_charge(charge["id"])[0]["voided_at"])

        with self.assertRaises(ValueError):
            self.db.void_payment(history[0]["id"])

    def test_schedule_conflicts_for_classes_and_students(self):
        self.db.add_class("Toán 8A", "Toán", teacher="Cô Lan", location="P.101", schedule="T2, T4 · 18:00 - 19:30")

        # Trùng phòng và giáo viên khi tạo lớp mới
        with self.assertRaises(ValueError):
            self.db.add_class("Toán 8B", "Toán", teacher="Cô Lan", location="P.102", schedule="T4 · 19:00 - 20:00")
        with self.assertRaises(ValueError):
            self.db.add_class("Lý 8A", "Vật lý", teacher="Thầy Nam", location="P.101", schedule="T2 · 18:30 - 19:30")

        # Tạo lớp đóng cùng giờ rồi mở lại -> phải chặn
        closed_id = self.db.add_class("Văn 8A", "Ngữ văn", teacher="Thầy Hùng", location="P.201",
                                      schedule="T2 · 18:00 - 19:00")
        self.db.update_class(closed_id, active=0)
        self.db.add_class("Văn 8B", "Ngữ văn", teacher="Thầy Hùng", location="P.202", schedule="T2 · 18:00 - 19:00")
        with self.assertRaises(ValueError):
            self.db.update_class(closed_id, active=1)

        # Học sinh xếp vào 2 lớp trùng giờ -> chặn cả enroll_student lẫn set_student_classes
        c1 = self.db.classes(active_only=True)[0]["id"]
        c_conflict = self.db.add_class("Anh 8A", "Tiếng Anh", teacher="Cô Mai", location="P.301",
                                       schedule="T2 · 18:30 - 20:00")
        s1 = self.db.add_student("Tuấn")
        self.db.enroll_student(s1, c1)
        with self.assertRaises(ValueError):
            self.db.enroll_student(s1, c_conflict)
        with self.assertRaises(ValueError):
            self.db.set_student_classes(s1, [c1, c_conflict])

        # Overview lọc đúng thứ qua parse_schedule
        ov = self.db.overview(date.today().strftime("%Y-%m"), "T2")
        self.assertTrue(any(c["name"] == "Toán 8A" for c in ov["classes_today"]))

    def test_opening_attendance_roster_does_not_create_records(self):
        today = date.today().isoformat()
        student_id = self.db.add_student("Lan")
        class_id = self.db.add_class("Toán 7", "Toán", monthly_fee=400_000)
        self.db.enroll_student(student_id, class_id)

        roster = self.db.attendance_roster(class_id, today)
        self.assertEqual(len(roster), 1)
        self.assertEqual(roster[0]["status"], "present")

        with self.db.session() as conn:
            session_count = conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
            attendance_count = conn.execute("SELECT COUNT(*) FROM attendance").fetchone()[0]
        self.assertEqual(session_count, 0)
        self.assertEqual(attendance_count, 0)

    def test_vietnamese_search_sort_and_wildcard_escape(self):
        self.db.add_student("Đức Anh", "0901234561", "Anh Hùng")
        self.db.add_student("Nguyễn Văn Bình", "0901234562", "Chị Lan")
        self.db.add_student("Ân Trần", "0901234563", "Cô Mai")

        # Tìm không dấu, có dấu, chữ đ/Đ và chữ hoa/thường
        self.assertEqual([s["name"] for s in self.db.students("duc")], ["Đức Anh"])
        self.assertEqual([s["name"] for s in self.db.students("ĐỨC")], ["Đức Anh"])
        self.assertEqual([s["name"] for s in self.db.students("nguyen")], ["Nguyễn Văn Bình"])
        # "ân" sau khi bỏ dấu thành "an" nên khớp cả Ân, Anh, Văn
        self.assertEqual(
            [s["name"] for s in self.db.students("ân")],
            ["Ân Trần", "Đức Anh", "Nguyễn Văn Bình"],
        )
        self.assertEqual([s["name"] for s in self.db.students("ân trần")], ["Ân Trần"])
        self.assertEqual([s["name"] for s in self.db.students("an tran")], ["Ân Trần"])

        # Ký tự đặc biệt % và _ không khớp toàn bộ bảng
        self.assertEqual(self.db.students("%"), [])
        self.assertEqual(self.db.students("_"), [])

        # Sắp xếp đúng thứ tự A -> D -> N thay vì đẩy Đ xuống cuối
        self.assertEqual(
            [s["name"] for s in self.db.students()],
            ["Ân Trần", "Đức Anh", "Nguyễn Văn Bình"],
        )

    def test_schema_version_indexes_and_check_constraints(self):
        with self.db.session() as conn:
            version = conn.execute("PRAGMA user_version").fetchone()[0]
            self.assertEqual(version, 3)

            indexes = {
                row[0]
                for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'index'")
            }
            self.assertTrue(
                {"idx_enroll_class", "idx_att_student", "idx_charge_month", "idx_payment_charge"}.issubset(indexes)
            )

            # Kiểm tra CHECK ngay cả khi ghi trực tiếp bằng SQL
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("INSERT INTO students(name, active) VALUES ('Test', 2)")
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("INSERT INTO classes(name, subject, monthly_fee) VALUES ('Lớp', 'Toán', -100)")

            sid = conn.execute("INSERT INTO students(name) VALUES ('Nam')").lastrowid
            cid = conn.execute(
                "INSERT INTO classes(name, subject, monthly_fee) VALUES ('Toán 9', 'Toán', 500000)").lastrowid
            sess_id = conn.execute("INSERT INTO sessions(class_id, session_date) VALUES (?, '2026-09-01')",
                                   (cid,)).lastrowid

            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO attendance(session_id, student_id, status) VALUES (?, ?, 'unknown')",
                    (sess_id, sid),
                )
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO tuition_charges(student_id, class_id, month, amount, paid) VALUES (?, ?, '2026-9', 500000, 0)",
                    (sid, cid),
                )
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO tuition_charges(student_id, class_id, month, amount, paid) VALUES (?, ?, '2026-09', 500000, 600000)",
                    (sid, cid),
                )

    def test_point_lookup_getters(self):
        self.assertIsNone(self.db.get_student(999))
        self.assertIsNone(self.db.get_class(999))
        self.assertIsNone(self.db.get_charge(999))

        month = date.today().strftime("%Y-%m")
        sid = self.db.add_student("Vy", "0905123456")
        cid = self.db.add_class("Sinh 12", "Sinh học", monthly_fee=450_000)
        self.db.enroll_student(sid, cid)
        self.db.ensure_month_charges(month)

        self.assertEqual(self.db.get_student(sid)["name"], "Vy")
        self.assertEqual(self.db.get_class(cid)["name"], "Sinh 12")
        charge_id = self.db.tuition_rows(month)[0]["id"]
        charge = self.db.get_charge(charge_id)
        self.assertEqual(charge["student_name"], "Vy")
        self.assertEqual(charge["remaining"], 450_000)

    def test_add_and_update_student_with_classes_are_atomic(self):
        c1 = self.db.add_class("Toán 10A", "Toán", schedule="T2 · 18:00 - 19:30")
        c_conflict = self.db.add_class("Lý 10A", "Vật lý", schedule="T2 · 19:00 - 20:30")

        # Xếp trùng lịch hoặc mã lớp không tồn tại -> không sinh bản ghi học sinh mồ côi
        with self.assertRaises(ValueError):
            self.db.add_student("Hùng", class_ids=[c1, c_conflict])
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.add_student("Hùng", class_ids=[9999])
        self.assertEqual(self.db.students(), [])

        # Tạo thành công trong một transaction
        sid = self.db.add_student("Hùng", class_ids=[c1])
        self.assertEqual(self.db.student_class_ids(sid), [c1])

        # Cập nhật tên kèm lớp lỗi -> tên cũ được giữ nguyên
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.update_student(sid, name="Hùng Đã Đổi", class_ids=[c1, 9999])
        self.assertEqual(self.db.get_student(sid)["name"], "Hùng")
        self.assertEqual(self.db.student_class_ids(sid), [c1])

    def test_phone_validation_duplicate_student_and_dynamic_class_names(self):
        with self.assertRaises(ValueError):
            self.db.add_student("Nam", "abc-khong-hop-le")
        with self.assertRaises(ValueError):
            self.db.add_student("Nam", "123")

        cid = self.db.add_class("Toán 11A", "Toán")
        sid = self.db.add_student("Lê Minh", "0905 123 456", class_ids=[cid])

        # Trùng tên (không phân biệt dấu) và trùng số điện thoại
        with self.assertRaises(ValueError):
            self.db.add_student("le minh", "0905123456")

        # Đổi tên lớp -> dữ liệu lớp của học sinh tự cập nhật theo enrollments
        self.db.update_class(cid, name="Toán 11 Nâng Cao")
        self.assertEqual(self.db.get_student(sid)["enrolled_classes"], "Toán 11 Nâng Cao")

        # Chặn điểm danh ngày tương lai
        tomorrow = date.fromordinal(date.today().toordinal() + 1).isoformat()
        with self.assertRaises(ValueError):
            self.db.save_attendance(cid, tomorrow, [{"student_id": sid, "status": "present"}])

    def test_students_tristate_filter_and_restore_from_backup(self):
        s_active = self.db.add_student("Minh", "0901234567")
        s_inactive = self.db.add_student("Lan", "0907654321")
        self.db.update_student(s_inactive, active=0)

        self.assertEqual(len(self.db.students(active=None)), 2)
        self.assertEqual([s["id"] for s in self.db.students(active=True)], [s_active])
        self.assertEqual([s["id"] for s in self.db.students(active=False)], [s_inactive])

        auto_file = self.db.auto_backup()
        self.assertIsNotNone(auto_file)
        self.assertTrue(auto_file.exists())

        self.db.add_student("Người Mới Sau Sao Lưu", "0908888999")
        self.assertEqual(len(self.db.students()), 3)

        self.db.restore_from(auto_file)
        self.assertEqual(len(self.db.students()), 2)

        bad_backup = self.db.path.parent / "bad_backup.sqlite3"
        bad_backup.write_text("not a database", encoding="utf-8")
        with self.assertRaises((ValueError, sqlite3.DatabaseError)):
            self.db.restore_from(bad_backup)
if __name__ == "__main__":
    unittest.main()