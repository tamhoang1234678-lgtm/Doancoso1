"""Local SQLite storage for the tutoring-class desktop app."""

from __future__ import annotations

import os
import re
import shutil
import sqlite3
import sys
import unicodedata

from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Any
from datetime import date, datetime
from .schedule import overlaps, parse_schedule, validate_slot

TEMPLATE_FILENAME = "lop_hoc_nho_mau.sqlite3"


def database_template_path() -> Path:
    """Locate the read-only database template in source and Nuitka compiled builds."""
    if getattr(sys, "frozen", False) or "__compiled__" in globals():
        root = Path(sys.executable).resolve().parent
    else:
        root = Path(__file__).resolve().parents[1]
    return root / "assets" / TEMPLATE_FILENAME


def create_user_database_copy(path: str | Path, template: str | Path | None = None) -> Path:
    """Copy the starter database once, leaving any existing user database intact."""
    destination = Path(path)
    if destination.exists():
        return destination
    destination.parent.mkdir(parents=True, exist_ok=True)
    template_path = Path(template) if template else database_template_path()
    if template_path.exists():
        shutil.copy2(template_path, destination)
    return destination


def default_database_path() -> Path:
    """Return a per-user writable database location."""
    override = os.environ.get("LOPHOCNHO_DB_PATH")
    if override:
        path = Path(override)
        return create_user_database_copy(path)
    root = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "LopHocNho"
    root.mkdir(parents=True, exist_ok=True)
    return create_user_database_copy(root / "lop_hoc_nho.sqlite3")


def fold(text: Any) -> str:
    raw = "" if text is None else str(text)
    normalized = unicodedata.normalize("NFD", raw.replace("đ", "d").replace("Đ", "D"))
    return "".join(ch for ch in normalized if not unicodedata.combining(ch)).casefold()


def normalize_phone(phone: str) -> str:
    raw = (phone or "").strip()
    if not raw:
        return ""
    if not re.fullmatch(r"\+?[0-9\s().-]+", raw):
        raise ValueError("Số điện thoại chỉ được chứa chữ số và ký tự +, -, (), khoảng trắng.")
    digits = re.sub(r"\D", "", raw)
    if not (8 <= len(digits) <= 15):
        raise ValueError("Số điện thoại không hợp lệ (cần từ 8 đến 15 chữ số).")
    return raw


BASE_SCHEMA = """
CREATE TABLE IF NOT EXISTS students (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    guardian TEXT NOT NULL DEFAULT '',
    subject_note TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS classes (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    subject TEXT NOT NULL,
    grade TEXT NOT NULL DEFAULT '',
    teacher TEXT NOT NULL DEFAULT '',
    location TEXT NOT NULL DEFAULT '',
    schedule TEXT NOT NULL DEFAULT '',
    monthly_fee INTEGER NOT NULL DEFAULT 0 CHECK (monthly_fee >= 0),
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1))
);
CREATE TABLE IF NOT EXISTS enrollments (
    id INTEGER PRIMARY KEY,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    class_id INTEGER NOT NULL REFERENCES classes(id) ON DELETE CASCADE,
    started_on TEXT NOT NULL DEFAULT (date('now')),
    UNIQUE(student_id, class_id)
);
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY,
    class_id INTEGER NOT NULL REFERENCES classes(id) ON DELETE RESTRICT,
    session_date TEXT NOT NULL,
    UNIQUE(class_id, session_date)
);
CREATE TABLE IF NOT EXISTS attendance (
    id INTEGER PRIMARY KEY,
    session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE RESTRICT,
    status TEXT NOT NULL DEFAULT 'present' CHECK (status IN ('present', 'late', 'absent', 'excused')),
    note TEXT NOT NULL DEFAULT '',
    UNIQUE(session_id, student_id)
);
CREATE TABLE IF NOT EXISTS tuition_charges (
    id INTEGER PRIMARY KEY,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE RESTRICT,
    class_id INTEGER NOT NULL REFERENCES classes(id) ON DELETE RESTRICT,
    month TEXT NOT NULL CHECK (month GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]'),
    amount INTEGER NOT NULL CHECK (amount >= 0),
    paid INTEGER NOT NULL DEFAULT 0 CHECK (paid >= 0 AND paid <= amount),
    UNIQUE(student_id, class_id, month)
);
CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY,
    charge_id INTEGER NOT NULL REFERENCES tuition_charges(id) ON DELETE RESTRICT,
    amount INTEGER NOT NULL CHECK (amount > 0),
    paid_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    note TEXT NOT NULL DEFAULT '',
    voided_at TEXT DEFAULT NULL
);
"""

MIGRATIONS: dict[int, str] = {
    3: """
    CREATE INDEX IF NOT EXISTS idx_enroll_class   ON enrollments(class_id);
    CREATE INDEX IF NOT EXISTS idx_att_student    ON attendance(student_id);
    CREATE INDEX IF NOT EXISTS idx_charge_month   ON tuition_charges(month);
    CREATE INDEX IF NOT EXISTS idx_payment_charge ON payments(charge_id);
    """,
}


class Storage:
    _STUDENT_SELECT = """
        SELECT s.*,
               COALESCE(
                   (SELECT GROUP_CONCAT(label, ', ')
                    FROM (
                        SELECT CASE
                                   WHEN c.subject <> '' AND instr(fold(c.name), fold(c.subject)) = 0
                                   THEN c.name || ' (' || c.subject || ')'
                                   ELSE c.name
                               END AS label
                        FROM enrollments e
                        JOIN classes c ON c.id = e.class_id
                        WHERE e.student_id = s.id
                        ORDER BY fold(c.name)
                    )),
                   ''
               ) AS enrolled_classes
        FROM students s
    """

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path else default_database_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.create_function("fold", 1, fold, deterministic=True)
        return connection

    @contextmanager
    def session(self):
        """Open a transaction and always release its file handle."""
        db = self.connect()
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def initialize(self) -> None:
        with self.session() as db:
            db.executescript(BASE_SCHEMA)
        self._migrate_if_needed()

    def _migrate_if_needed(self) -> None:
        """Upgrade legacy databases to v3 (RESTRICT FKs, full CHECK constraints, indexes)."""
        target_version = max(MIGRATIONS)
        db = sqlite3.connect(self.path)
        try:
            current = db.execute("PRAGMA user_version").fetchone()[0]
            if current >= target_version:
                return

            has_voided_at = any(
                row[1] == "voided_at" for row in db.execute("PRAGMA table_info(payments)")
            )
            schemas = {
                row[0]: (row[1] or "")
                for row in db.execute(
                    "SELECT name, sql FROM sqlite_master WHERE type='table' "
                    "AND name IN ('students', 'classes', 'sessions', 'attendance', 'tuition_charges', 'payments')"
                )
            }
            needs_rebuild = (
                not has_voided_at
                or "CHECK" not in schemas.get("students", "")
                or "CHECK" not in schemas.get("classes", "")
                or "CHECK" not in schemas.get("attendance", "")
                or "GLOB" not in schemas.get("tuition_charges", "")
                or "ON DELETE CASCADE" in schemas.get("sessions", "")
                or "students(id) ON DELETE CASCADE" in schemas.get("attendance", "")
                or "ON DELETE CASCADE" in schemas.get("tuition_charges", "")
                or "ON DELETE CASCADE" in schemas.get("payments", "")
            )

            if needs_rebuild:
                db.execute("PRAGMA foreign_keys = OFF")
                with db:
                    for tbl in ("payments", "tuition_charges", "attendance", "sessions", "enrollments", "classes", "students"):
                        db.execute(f"ALTER TABLE {tbl} RENAME TO _old_{tbl}")

                    db.executescript(BASE_SCHEMA)

                    db.execute("INSERT INTO students(id, name, phone, guardian, subject_note, notes, active, created_at) SELECT id, name, phone, guardian, subject_note, notes, active, created_at FROM _old_students")
                    db.execute("INSERT INTO classes(id, name, subject, grade, teacher, location, schedule, monthly_fee, active) SELECT id, name, subject, grade, teacher, location, schedule, monthly_fee, active FROM _old_classes")
                    db.execute("INSERT INTO enrollments(id, student_id, class_id, started_on) SELECT id, student_id, class_id, started_on FROM _old_enrollments")
                    db.execute("INSERT INTO sessions(id, class_id, session_date) SELECT id, class_id, session_date FROM _old_sessions")
                    db.execute("INSERT INTO attendance(id, session_id, student_id, status, note) SELECT id, session_id, student_id, status, note FROM _old_attendance")
                    db.execute("INSERT INTO tuition_charges(id, student_id, class_id, month, amount, paid) SELECT id, student_id, class_id, month, amount, paid FROM _old_tuition_charges")
                    if has_voided_at:
                        db.execute("INSERT INTO payments(id, charge_id, amount, paid_at, note, voided_at) SELECT id, charge_id, amount, paid_at, note, voided_at FROM _old_payments")
                    else:
                        db.execute("INSERT INTO payments(id, charge_id, amount, paid_at, note) SELECT id, charge_id, amount, paid_at, note FROM _old_payments")

                    for tbl in ("payments", "tuition_charges", "attendance", "sessions", "enrollments", "classes", "students"):
                        db.execute(f"DROP TABLE _old_{tbl}")

                    if db.execute("PRAGMA foreign_key_check").fetchall():
                        raise RuntimeError("Lỗi toàn vẹn khóa ngoại khi nâng cấp cơ sở dữ liệu.")

            with db:
                for version in sorted(v for v in MIGRATIONS if v > current):
                    db.executescript(MIGRATIONS[version])
                    db.execute(f"PRAGMA user_version = {version}")
        finally:
            db.close()

    # Student records
    def students(
        self,
        search: str = "",
        active: bool | None = None,
        *,
        active_only: bool = False,
    ) -> list[dict[str, Any]]:
        if active_only and active is None:
            active = True
        sql = (
            f"{self._STUDENT_SELECT} "
            "WHERE fold(s.name || ' ' || s.phone || ' ' || s.guardian) LIKE ? ESCAPE '\\'"
        )
        needle = (
            fold(search.strip())
            .replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_")
        )
        params: list[Any] = [f"%{needle}%"]
        if active is True:
            sql += " AND s.active = 1"
        elif active is False:
            sql += " AND s.active = 0"
        sql += " ORDER BY s.active DESC, fold(s.name)"
        with self.session() as db:
            return [dict(row) for row in db.execute(sql, params)]
    def get_student(self, student_id: int) -> dict[str, Any] | None:
        with self.session() as db:
            row = db.execute(f"{self._STUDENT_SELECT} WHERE s.id = ?", (student_id,)).fetchone()
            return dict(row) if row else None

    def find_duplicate_student(
        self,
        name: str,
        phone: str = "",
        exclude_id: int | None = None,
    ) -> dict[str, Any] | None:
        norm_name = fold(name.strip())
        norm_digits = re.sub(r"\D", "", phone or "")
        if not norm_name or not norm_digits:
            return None
        with self.session() as db:
            for row in db.execute("SELECT id, name, phone FROM students"):
                if exclude_id is not None and int(row["id"]) == exclude_id:
                    continue
                if fold(row["name"]) == norm_name and re.sub(r"\D", "", row["phone"] or "") == norm_digits:
                    return dict(row)
        return None

    def add_student(
        self,
        name: str,
        phone: str = "",
        guardian: str = "",
        subject_note: str = "",
        notes: str = "",
        class_ids: list[int] | set[int] | None = None,
    ) -> int:
        if not name.strip():
            raise ValueError("Tên học sinh không được để trống.")
        clean_phone = normalize_phone(phone)
        dup = self.find_duplicate_student(name, clean_phone)
        if dup:
            raise ValueError(f"Học sinh '{dup['name']}' với SĐT '{dup['phone']}' đã tồn tại.")

        target = {int(cid) for cid in class_ids} if class_ids else set()
        if target:
            problems = self.find_student_conflicts(0, target)
            if problems:
                raise ValueError("\n".join(problems))

        with self.session() as db:
            cur = db.execute(
                "INSERT INTO students(name, phone, guardian, subject_note, notes) VALUES (?, ?, ?, ?, ?)",
                (name.strip(), clean_phone, guardian.strip(), "", notes.strip()),
            )
            student_id = int(cur.lastrowid)
            if target:
                db.executemany(
                    "INSERT OR IGNORE INTO enrollments(student_id, class_id) VALUES (?, ?)",
                    [(student_id, cid) for cid in sorted(target)],
                )
            return student_id

    def update_student(
        self,
        student_id: int,
        class_ids: list[int] | set[int] | None = None,
        **fields: Any,
    ) -> None:
        allowed = {"name", "phone", "guardian", "notes", "active"}
        values = {key: value for key, value in fields.items() if key in allowed}
        if "name" in values and not str(values["name"]).strip():
            raise ValueError("Tên học sinh không được để trống.")
        if "phone" in values:
            values["phone"] = normalize_phone(str(values["phone"]))
        if not values and class_ids is None:
            return

        current_student = self.get_student(student_id)
        if current_student is None:
            raise ValueError("Không tìm thấy học sinh.")

        if "name" in values or "phone" in values:
            check_name = str(values.get("name", current_student["name"]))
            check_phone = str(values.get("phone", current_student["phone"]))
            dup = self.find_duplicate_student(check_name, check_phone, exclude_id=student_id)
            if dup:
                raise ValueError(f"Học sinh '{dup['name']}' với SĐT '{dup['phone']}' đã tồn tại.")

        target: set[int] | None = None
        if class_ids is not None:
            target = {int(cid) for cid in class_ids}
            problems = self.find_student_conflicts(student_id, target)
            if problems:
                raise ValueError("\n".join(problems))

        with self.session() as db:
            if values:
                columns = ", ".join(f"{key} = ?" for key in values)
                db.execute(f"UPDATE students SET {columns} WHERE id = ?", (*values.values(), student_id))
            if target is not None:
                current = {
                    int(row["class_id"])
                    for row in db.execute("SELECT class_id FROM enrollments WHERE student_id = ?", (student_id,))
                }
                for cid in current - target:
                    db.execute("DELETE FROM enrollments WHERE student_id = ? AND class_id = ?", (student_id, cid))
                if target - current:
                    db.executemany(
                        "INSERT OR IGNORE INTO enrollments(student_id, class_id) VALUES (?, ?)",
                        [(student_id, cid) for cid in sorted(target - current)],
                    )

    def delete_student(self, student_id: int) -> None:
        with self.session() as db:
            used = db.execute(
                """SELECT (SELECT COUNT(*) FROM attendance WHERE student_id = ?)
                        + (SELECT COUNT(*) FROM tuition_charges WHERE student_id = ?)""",
                (student_id, student_id),
            ).fetchone()[0]
            if used:
                raise ValueError("Học sinh đã có điểm danh hoặc công nợ, không thể xóa. Hãy chuyển sang 'Ngừng học'.")
            db.execute("DELETE FROM students WHERE id = ?", (student_id,))

    # Classes and enrollment
    def classes(self, active_only: bool = False) -> list[dict[str, Any]]:
        sql = """SELECT c.*, COUNT(s.id) AS student_count
                 FROM classes c
                 LEFT JOIN enrollments e ON e.class_id = c.id
                 LEFT JOIN students s ON s.id = e.student_id AND s.active = 1"""
        if active_only:
            sql += " WHERE c.active = 1"
        sql += " GROUP BY c.id ORDER BY c.active DESC, fold(c.name)"
        with self.session() as db:
            return [dict(row) for row in db.execute(sql)]

    def get_class(self, class_id: int) -> dict[str, Any] | None:
        with self.session() as db:
            row = db.execute("SELECT * FROM classes WHERE id = ?", (class_id,)).fetchone()
            return dict(row) if row else None

    def find_class_conflicts(
        self,
        schedule: str,
        *,
        location: str = "",
        teacher: str = "",
        exclude_id: int | None = None,
    ) -> list[str]:
        new_slot = parse_schedule(schedule)
        validate_slot(new_slot)
        loc = (location or "").strip().casefold()
        tea = (teacher or "").strip().casefold()
        problems: list[str] = []
        for c in self.classes(active_only=True):
            if c["id"] == exclude_id or not overlaps(new_slot, parse_schedule(c["schedule"])):
                continue
            if loc and loc == (c["location"] or "").strip().casefold():
                problems.append(f"Trùng phòng '{c['location']}' với lớp '{c['name']}' ({c['schedule']}).")
            if tea and tea == (c["teacher"] or "").strip().casefold():
                problems.append(f"Trùng giáo viên '{c['teacher']}' với lớp '{c['name']}' ({c['schedule']}).")
        return problems

    def add_class(self, name: str, subject: str, grade: str = "", teacher: str = "", location: str = "", schedule: str = "", monthly_fee: int = 0) -> int:
        if not name.strip() or not subject.strip():
            raise ValueError("Tên lớp và môn học không được để trống.")
        if monthly_fee < 0:
            raise ValueError("Học phí không được âm.")
        problems = self.find_class_conflicts(schedule, location=location, teacher=teacher)
        if problems:
            raise ValueError("\n".join(problems))
        with self.session() as db:
            cur = db.execute(
                "INSERT INTO classes(name, subject, grade, teacher, location, schedule, monthly_fee) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (name.strip(), subject.strip(), grade.strip(), teacher.strip(), location.strip(), schedule.strip(), monthly_fee),
            )
            return int(cur.lastrowid)

    def update_class(self, class_id: int, **fields: Any) -> None:
        allowed = {"name", "subject", "grade", "teacher", "location", "schedule", "monthly_fee", "active"}
        values = {key: value for key, value in fields.items() if key in allowed}
        if "name" in values and not str(values["name"]).strip():
            raise ValueError("Tên lớp không được để trống.")
        if "subject" in values and not str(values["subject"]).strip():
            raise ValueError("Môn học không được để trống.")
        if "monthly_fee" in values and values["monthly_fee"] < 0:
            raise ValueError("Học phí không được âm.")
        if not values:
            return

        current = self.get_class(class_id)
        if current is None:
            raise ValueError("Không tìm thấy lớp học.")

        if values.keys() & {"schedule", "location", "teacher", "active"}:
            merged = {**current, **values}
            validate_slot(parse_schedule(merged["schedule"]))
            if merged["active"]:
                problems = self.find_class_conflicts(
                    merged["schedule"],
                    location=merged["location"],
                    teacher=merged["teacher"],
                    exclude_id=class_id,
                )
                if problems:
                    raise ValueError("\n".join(problems))

        columns = ", ".join(f"{key} = ?" for key in values)
        with self.session() as db:
            db.execute(f"UPDATE classes SET {columns} WHERE id = ?", (*values.values(), class_id))

    def delete_class(self, class_id: int) -> None:
        with self.session() as db:
            used = db.execute(
                """SELECT (SELECT COUNT(*) FROM sessions WHERE class_id = ?)
                        + (SELECT COUNT(*) FROM tuition_charges WHERE class_id = ?)""",
                (class_id, class_id),
            ).fetchone()[0]
            if used:
                raise ValueError("Lớp đã có điểm danh hoặc công nợ, không thể xóa. Hãy dùng chức năng 'Đóng lớp'.")
            db.execute("DELETE FROM classes WHERE id = ?", (class_id,))

    def enrollment_students(self, class_id: int) -> list[dict[str, Any]]:
        with self.session() as db:
            return [dict(row) for row in db.execute(
                """SELECT s.* FROM students s JOIN enrollments e ON e.student_id = s.id
                   WHERE e.class_id = ? ORDER BY fold(s.name)""", (class_id,)
            )]

    def available_students(self, class_id: int) -> list[dict[str, Any]]:
        with self.session() as db:
            return [dict(row) for row in db.execute(
                """SELECT s.* FROM students s WHERE s.active = 1 AND NOT EXISTS
                   (SELECT 1 FROM enrollments e WHERE e.student_id = s.id AND e.class_id = ?)
                   ORDER BY fold(s.name)""", (class_id,)
            )]

    def find_student_conflicts(self, student_id: int, class_ids: list[int] | set[int]) -> list[str]:
        current = set(self.student_class_ids(student_id))
        target = {int(cid) for cid in class_ids}
        new_ids = target - current
        if not new_ids:
            return []

        active_map = {
            int(c["id"]): c
            for c in self.classes(active_only=True)
            if int(c["id"]) in target
        }
        problems: list[str] = []
        for new_id in sorted(new_ids):
            c_new = active_map.get(new_id)
            if not c_new:
                continue
            slot_new = parse_schedule(c_new["schedule"])
            for other_id, c_other in active_map.items():
                if other_id == new_id:
                    continue
                if other_id in new_ids and other_id < new_id:
                    continue
                if overlaps(slot_new, parse_schedule(c_other["schedule"])):
                    problems.append(
                        f"Trùng lịch học giữa lớp '{c_new['name']}' ({c_new['schedule']}) "
                        f"và lớp '{c_other['name']}' ({c_other['schedule']})."
                    )
        return problems

    def enroll_student(self, student_id: int, class_id: int) -> None:
        current = set(self.student_class_ids(student_id))
        problems = self.find_student_conflicts(student_id, current | {int(class_id)})
        if problems:
            raise ValueError("\n".join(problems))
        with self.session() as db:
            db.execute("INSERT OR IGNORE INTO enrollments(student_id, class_id) VALUES (?, ?)", (student_id, class_id))

    def remove_enrollment(self, student_id: int, class_id: int) -> None:
        with self.session() as db:
            db.execute("DELETE FROM enrollments WHERE student_id = ? AND class_id = ?", (student_id, class_id))

    def student_class_ids(self, student_id: int) -> list[int]:
        with self.session() as db:
            rows = db.execute(
                "SELECT class_id FROM enrollments WHERE student_id = ?", (student_id,)
            )
            return [int(row["class_id"]) for row in rows]

    def set_student_classes(self, student_id: int, class_ids: list[int]) -> None:
        target = {int(cid) for cid in class_ids}
        problems = self.find_student_conflicts(student_id, target)
        if problems:
            raise ValueError("\n".join(problems))
        with self.session() as db:
            current = {
                int(row["class_id"])
                for row in db.execute("SELECT class_id FROM enrollments WHERE student_id = ?", (student_id,))
            }
            for cid in current - target:
                db.execute("DELETE FROM enrollments WHERE student_id = ? AND class_id = ?", (student_id, cid))
            for cid in target - current:
                db.execute("INSERT OR IGNORE INTO enrollments(student_id, class_id) VALUES (?, ?)", (student_id, cid))

    # Attendance
    def attendance_roster(self, class_id: int, session_date: str) -> list[dict[str, Any]]:
        try:
            date.fromisoformat(session_date)
        except ValueError as exc:
            raise ValueError("Ngày điểm danh không hợp lệ (định dạng YYYY-MM-DD).") from exc

        with self.session() as db:
            rows = [dict(row) for row in db.execute(
                """SELECT s.id AS student_id, s.name, s.phone,
                          COALESCE(a.status, 'present') AS status,
                          COALESCE(a.note, '') AS note
                   FROM enrollments e
                   JOIN students s ON s.id = e.student_id
                   LEFT JOIN sessions se ON se.class_id = e.class_id AND se.session_date = ?
                   LEFT JOIN attendance a ON a.session_id = se.id AND a.student_id = s.id
                   WHERE e.class_id = ? AND s.active = 1

                   UNION

                   SELECT s.id AS student_id, s.name, s.phone,
                          a.status AS status,
                          a.note AS note
                   FROM sessions se
                   JOIN attendance a ON a.session_id = se.id
                   JOIN students s ON s.id = a.student_id
                   WHERE se.class_id = ? AND se.session_date = ?""",
                (session_date, class_id, class_id, session_date),
            )]
            rows.sort(key=lambda r: fold(r["name"]))
            return rows

    def save_attendance(self, class_id: int, session_date: str, records: list[dict[str, Any]]) -> None:
        try:
            parsed_date = date.fromisoformat(session_date)
        except ValueError as exc:
            raise ValueError("Ngày điểm danh không hợp lệ (định dạng YYYY-MM-DD).") from exc
        if parsed_date > date.today():
            raise ValueError("Không thể lưu điểm danh cho ngày trong tương lai.")

        allowed = {"present", "late", "absent", "excused"}
        with self.session() as db:
            if db.execute("SELECT 1 FROM classes WHERE id = ?", (class_id,)).fetchone() is None:
                raise ValueError("Không tìm thấy lớp học.")

            enrolled = {
                int(row["student_id"])
                for row in db.execute("SELECT student_id FROM enrollments WHERE class_id = ?", (class_id,))
            }
            existing_session = db.execute(
                "SELECT id FROM sessions WHERE class_id = ? AND session_date = ?",
                (class_id, session_date),
            ).fetchone()
            historical = set()
            if existing_session is not None:
                historical = {
                    int(row["student_id"])
                    for row in db.execute(
                        "SELECT student_id FROM attendance WHERE session_id = ?",
                        (existing_session["id"],),
                    )
                }
            valid_students = enrolled | historical

            db.execute("INSERT OR IGNORE INTO sessions(class_id, session_date) VALUES (?, ?)",
                       (class_id, session_date))
            session_id = db.execute(
                "SELECT id FROM sessions WHERE class_id = ? AND session_date = ?",
                (class_id, session_date),
            ).fetchone()["id"]

            for record in records:
                if record["status"] not in allowed:
                    raise ValueError("Trạng thái điểm danh không hợp lệ.")
                student_id = int(record["student_id"])
                if student_id not in valid_students:
                    raise ValueError("Học sinh không thuộc lớp này.")
                db.execute(
                    """INSERT INTO attendance(session_id, student_id, status, note) VALUES (?, ?, ?, ?)
                       ON CONFLICT(session_id, student_id) DO UPDATE SET status=excluded.status, note=excluded.note""",
                    (session_id, student_id, record["status"], record.get("note", "")),
                )

    def student_attendance_summary(self, student_id: int) -> dict[str, int]:
        counts = {"present": 0, "late": 0, "excused": 0, "absent": 0}
        with self.session() as db:
            rows = db.execute(
                "SELECT status, COUNT(*) AS cnt FROM attendance WHERE student_id = ? GROUP BY status",
                (student_id,),
            )
            for row in rows:
                status = row["status"]
                if status in counts:
                    counts[status] = int(row["cnt"])
        return counts

    # Tuition
    def ensure_month_charges(self, month: str) -> int:
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
            raise ValueError("Tháng không hợp lệ (định dạng YYYY-MM).")
        if month > date.today().strftime("%Y-%m"):
            return 0
        with self.session() as db:
            cur = db.execute(
                """INSERT OR IGNORE INTO tuition_charges(student_id, class_id, month, amount)
                   SELECT e.student_id, c.id, ?, c.monthly_fee
                   FROM enrollments e
                   JOIN classes c ON c.id = e.class_id
                   JOIN students s ON s.id = e.student_id
                   WHERE c.active = 1
                     AND s.active = 1
                     AND c.monthly_fee > 0
                     AND substr(e.started_on, 1, 7) <= ?""",
                (month, month),
            )
            return int(cur.rowcount)

    def tuition_rows(self, month: str) -> list[dict[str, Any]]:
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
            raise ValueError("Tháng không hợp lệ (định dạng YYYY-MM).")
        with self.session() as db:
            return [dict(row) for row in db.execute(
                """SELECT tc.*, s.name AS student_name, c.name AS class_name,
                   MAX(tc.amount - tc.paid, 0) AS remaining
                   FROM tuition_charges tc JOIN students s ON s.id = tc.student_id
                   JOIN classes c ON c.id = tc.class_id WHERE tc.month = ?
                   ORDER BY remaining DESC, fold(s.name)""", (month,)
            )]

    def get_charge(self, charge_id: int) -> dict[str, Any] | None:
        with self.session() as db:
            row = db.execute(
                """SELECT tc.*, s.name AS student_name, c.name AS class_name,
                          MAX(tc.amount - tc.paid, 0) AS remaining
                   FROM tuition_charges tc
                   JOIN students s ON s.id = tc.student_id
                   JOIN classes c ON c.id = tc.class_id
                   WHERE tc.id = ?""",
                (charge_id,),
            ).fetchone()
            return dict(row) if row else None

    def record_payment(self, charge_id: int, amount: int, note: str = "", paid_at: str | None = None) -> None:
        if amount <= 0:
            raise ValueError("Số tiền thu phải lớn hơn 0.")
        with self.session() as db:
            charge = db.execute("SELECT amount, paid FROM tuition_charges WHERE id = ?", (charge_id,)).fetchone()
            if charge is None:
                raise ValueError("Không tìm thấy khoản học phí.")
            remaining = int(charge["amount"]) - int(charge["paid"])
            if amount > remaining:
                raise ValueError("Số tiền thu vượt quá khoản còn thiếu.")
            if paid_at:
                db.execute(
                    "INSERT INTO payments(charge_id, amount, paid_at, note) VALUES (?, ?, ?, ?)",
                    (charge_id, amount, paid_at.strip(), note.strip()),
                )
            else:
                db.execute(
                    "INSERT INTO payments(charge_id, amount, note) VALUES (?, ?, ?)",
                    (charge_id, amount, note.strip()),
                )
            db.execute("UPDATE tuition_charges SET paid = paid + ? WHERE id = ?", (amount, charge_id))

    def payments_for_charge(self, charge_id: int) -> list[dict[str, Any]]:
        with self.session() as db:
            return [dict(row) for row in db.execute(
                """SELECT id, charge_id, amount, paid_at, note, voided_at
                   FROM payments
                   WHERE charge_id = ?
                   ORDER BY id DESC""",
                (charge_id,),
            )]

    def void_payment(self, payment_id: int) -> None:
        with self.session() as db:
            row = db.execute(
                "SELECT charge_id, amount, voided_at FROM payments WHERE id = ?",
                (payment_id,),
            ).fetchone()
            if row is None:
                raise ValueError("Không tìm thấy khoản thanh toán.")
            if row["voided_at"] is not None:
                raise ValueError("Khoản thanh toán này đã được hủy trước đó.")
            db.execute(
                "UPDATE payments SET voided_at = CURRENT_TIMESTAMP WHERE id = ?",
                (payment_id,),
            )
            db.execute(
                "UPDATE tuition_charges SET paid = paid - ? WHERE id = ?",
                (int(row["amount"]), int(row["charge_id"])),
            )

    def overview(self, month: str, today: str) -> dict[str, Any]:
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
            raise ValueError("Tháng không hợp lệ (định dạng YYYY-MM).")
        with self.session() as db:
            stats = db.execute(
                """SELECT (SELECT COUNT(*) FROM students WHERE active=1) AS student_count,
                   (SELECT COUNT(*) FROM classes WHERE active=1) AS class_count,
                   COALESCE((SELECT SUM(paid) FROM tuition_charges WHERE month=?), 0) AS collected,
                   COALESCE((SELECT SUM(MAX(amount-paid, 0)) FROM tuition_charges WHERE month=?), 0) AS outstanding""",
                (month, month),
            ).fetchone()
            rows = [dict(row) for row in db.execute(
                """SELECT c.id, c.name, c.subject, c.location, c.schedule, COUNT(s.id) AS student_count
                   FROM classes c
                   LEFT JOIN enrollments e ON e.class_id = c.id
                   LEFT JOIN students s ON s.id = e.student_id AND s.active = 1
                   WHERE c.active = 1
                   GROUP BY c.id ORDER BY c.schedule, c.name"""
            )]
            day_token = today.strip().upper()
            classes_today = [r for r in rows if day_token in parse_schedule(r["schedule"]).days]
            return {**dict(stats), "classes_today": classes_today}

    def backup_to(self, destination: str | Path) -> Path:
        """Create a consistent copy of the current local database."""
        destination = Path(destination)
        if destination.resolve() == self.path.resolve():
            raise ValueError("Tệp sao lưu phải khác tệp dữ liệu đang sử dụng.")
        destination.parent.mkdir(parents=True, exist_ok=True)
        with self.session() as source:
            backup = sqlite3.connect(destination)
            try:
                source.backup(backup)
                backup.execute("PRAGMA journal_mode = DELETE")
            finally:
                backup.close()
        return destination

    def auto_backup(self, keep: int = 7) -> Path | None:
        """Tạo bản sao lưu tự động mỗi ngày một lần và giữ lại `keep` bản gần nhất."""
        if not self.path.exists():
            return None
        backup_dir = self.path.parent / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        target = backup_dir / f"auto_{date.today().isoformat()}.sqlite3"
        if not target.exists():
            self.backup_to(target)
        old_files = sorted(backup_dir.glob("auto_*.sqlite3"))
        for stale in old_files[:-keep]:
            stale.unlink(missing_ok=True)
        return target

    def restore_from(self, source: str | Path) -> Path:
        """Kiểm tra tính toàn vẹn tệp sao lưu rồi ghi đè an toàn vào CSDL hiện tại."""
        source_path = Path(source)
        if not source_path.exists() or not source_path.is_file():
            raise ValueError("Không tìm thấy tệp sao lưu đã chọn.")
        if source_path.resolve() == self.path.resolve():
            raise ValueError("Tệp sao lưu trùng với tệp dữ liệu đang sử dụng.")

        required_tables = {
            "students",
            "classes",
            "enrollments",
            "sessions",
            "attendance",
            "tuition_charges",
            "payments",
        }
        src_conn = sqlite3.connect(source_path)
        try:
            integrity = src_conn.execute("PRAGMA integrity_check").fetchone()
            if not integrity or integrity[0] != "ok":
                raise ValueError("Tệp sao lưu bị hỏng hoặc không đúng định dạng SQLite.")

            tables = {
                row[0]
                for row in src_conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
            }
            if not required_tables.issubset(tables):
                raise ValueError("Tệp sao lưu không chứa đủ cấu trúc bảng của ứng dụng Lớp học nhỏ.")

            src_conn.execute("PRAGMA foreign_keys = ON")
            if src_conn.execute("PRAGMA foreign_key_check").fetchall():
                raise ValueError("Tệp sao lưu bị lỗi toàn vẹn khóa ngoại.")

            # Tạo bản sao lưu phòng hờ trước khi ghi đè
            if self.path.exists():
                safety_dir = self.path.parent / "backups"
                safety_dir.mkdir(parents=True, exist_ok=True)
                stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                self.backup_to(safety_dir / f"before_restore_{stamp}.sqlite3")

            self.path.parent.mkdir(parents=True, exist_ok=True)
            dest_conn = sqlite3.connect(self.path)
            try:
                src_conn.backup(dest_conn)
                dest_conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            finally:
                dest_conn.close()
        finally:
            src_conn.close()

        self.initialize()
        return self.path