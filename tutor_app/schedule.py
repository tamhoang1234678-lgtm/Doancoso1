"""Pure-Python schedule parsing and conflict detection."""

from __future__ import annotations

import re
from dataclasses import dataclass

DAY_CODES = ("T2", "T3", "T4", "T5", "T6", "T7", "CN")
_TIME = re.compile(r"\s*(\d{1,2}:\d{2})\s*-\s*(\d{1,2}:\d{2})\s*")


@dataclass(frozen=True)
class Slot:
    days: frozenset[str]
    start: int | None  # phút kể từ 00:00
    end: int | None


def _minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    hour, minute = int(h), int(m)
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError(f"Giờ học không hợp lệ: {hhmm}")
    return hour * 60 + minute


def parse_schedule(text: str) -> Slot:
    """Parse 'T2, T4 · 18:00 - 19:30' | 'T2, T4' | '18:00 - 19:30'."""
    days_part, _, time_part = (text or "").partition("·")
    if not time_part and _TIME.fullmatch(days_part):
        days_part, time_part = "", days_part
    days = frozenset(d.upper() for d in re.split(r"[,\s]+", days_part) if d)
    m = _TIME.fullmatch(time_part)
    if not m:
        return Slot(days, None, None)
    return Slot(days, _minutes(m[1]), _minutes(m[2]))


def format_schedule(days: list[str] | set[str] | frozenset[str], start: str = "", end: str = "") -> str:
    """Format days (ordered T2..CN) and optional time range into canonical string."""
    normalized = {d.strip().upper() for d in days if d and d.strip()}
    ordered = [d for d in DAY_CODES if d in normalized]
    extras = sorted(normalized - set(DAY_CODES))
    day_str = ", ".join(ordered + extras)
    time_str = f"{start.strip()} - {end.strip()}" if start.strip() and end.strip() else ""
    if day_str and time_str:
        return f"{day_str} · {time_str}"
    return day_str or time_str


def validate_slot(slot: Slot) -> None:
    if slot.start is not None and slot.end is not None and slot.start >= slot.end:
        raise ValueError("Giờ kết thúc phải sau giờ bắt đầu.")


def overlaps(a: Slot, b: Slot) -> bool:
    if not (a.days & b.days):
        return False
    if None in (a.start, a.end, b.start, b.end):
        return True  # cùng ngày nhưng thiếu giờ -> coi là có thể trùng
    return a.start < b.end and b.start < a.end