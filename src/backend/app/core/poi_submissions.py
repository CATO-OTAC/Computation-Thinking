"""Lưu trữ và quản lý danh sách địa điểm do người dùng đề xuất chờ Quản trị viên duyệt."""

import json
import threading
import uuid
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path
from typing import Any, Dict, List

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"
SUBMISSIONS_FILE = DATA_DIR / "poi_submissions.json"
_LOCK = threading.RLock()


def submission_transaction(function):
    @wraps(function)
    def run(*args, **kwargs):
        with _LOCK:
            return function(*args, **kwargs)
    return run


def load_submissions() -> List[Dict[str, Any]]:
    """Đọc danh sách đề xuất địa điểm từ tệp JSON."""
    with _LOCK:
        if not SUBMISSIONS_FILE.exists():
            return []
        try:
            with open(SUBMISSIONS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except (json.JSONDecodeError, OSError) as exc:
            raise ValueError("Không thể đọc dữ liệu đề xuất địa điểm.") from exc


def save_submissions(items: List[Dict[str, Any]]) -> None:
    """Ghi danh sách đề xuất địa điểm ra tệp JSON."""
    with _LOCK:
        SUBMISSIONS_FILE.parent.mkdir(parents=True, exist_ok=True)
        temporary = SUBMISSIONS_FILE.with_name(f".submissions-{uuid.uuid4().hex}.tmp")
        try:
            temporary.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
            temporary.replace(SUBMISSIONS_FILE)
        finally:
            temporary.unlink(missing_ok=True)


def add_submission(
    poi_data: Dict[str, Any],
    submitted_by: str = "Khách du lịch",
    submitted_by_name: str = "Khách du lịch",
) -> Dict[str, Any]:
    """Tạo một yêu cầu đề xuất địa điểm mới ở trạng thái pending."""
    with _LOCK:
        items = load_submissions()
        record = {
            "id": f"sub_{uuid.uuid4().hex[:10]}",
            "status": "pending",
            "submitted_by": submitted_by,
            "submitted_by_name": submitted_by_name,
            "submitted_at": datetime.now(timezone.utc).isoformat(),
            "reviewed_by": None,
            "reviewed_at": None,
            "review_note": "",
            **poi_data,
        }
        items.insert(0, record)
        save_submissions(items)
        return record
