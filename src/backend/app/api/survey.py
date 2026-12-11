"""API Router cho tính năng Khảo Sát & Đánh Giá Chất Lượng Thuật Toán (Survey Loop - F10 / ft4).

Hỗ trợ:
- GET  /api/survey/questions: Lấy bộ câu hỏi chuẩn hóa Likert 1-5
- POST /api/survey/submit: Ghi nhận kết quả khảo sát đồng thời vào JSON và CSV (UTF-8 BOM)
"""

import csv
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from src.backend.app.api.auth import get_current_user_from_token
from src.backend.app.api.itinerary import _saved_transaction, get_owned_saved_itinerary

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"
QUESTIONS_FILE = DATA_DIR / "questions.json"
SURVEY_JSON_FILE = DATA_DIR / "survey_responses.json"
SURVEY_CSV_FILE = DATA_DIR / "survey_responses.csv"

router = APIRouter(prefix="/api/survey", tags=["Survey & Feedback Loop"])

class SurveySubmitPayload(BaseModel):
    trip_id: Optional[str] = None
    answers: Dict[str, int] = Field(..., description="Từ điển câu trả lời: {'Q1': 5, 'Q2': 4, ...}")
    comment: Optional[str] = Field("", description="Ý kiến đóng góp phản hồi")

def load_questions_data() -> List[Dict[str, Any]]:
    if not QUESTIONS_FILE.exists():
        # Fallback to ft4/questions.json
        alt = Path("ft4/questions.json")
        if alt.exists():
            with open(alt, "r", encoding="utf-8") as f:
                return json.load(f)
        raise HTTPException(status_code=500, detail="Không tìm thấy tệp questions.json!")
    
    with open(QUESTIONS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

@router.get("/questions")
def get_survey_questions() -> List[Dict[str, Any]]:
    """Trả về bộ câu hỏi chuẩn hóa Likert."""
    return load_questions_data()

@router.post("/submit")
@_saved_transaction
def submit_survey_response(payload: SurveySubmitPayload, user=Depends(get_current_user_from_token)) -> Dict[str, Any]:
    """Tiếp nhận câu trả lời khảo sát và ghi nhận vào cả JSON và CSV."""
    trip_id = (payload.trip_id or "").strip()
    if not trip_id:
        raise HTTPException(400, "Hãy chọn một chuyến đi đã kết thúc trong trang Tài khoản để đánh giá.")
    trip = get_owned_saved_itinerary(trip_id, user)
    if trip["has_survey"]:
        raise HTTPException(409, "Chuyến đi này đã được đánh giá.")
    if not trip["can_review"]:
        raise HTTPException(403, "Chỉ có thể đánh giá chuyến đi đã được áp dụng trước khi kết thúc.")
    author = user.get("email") or str(user["id"])
    questions = load_questions_data()
    q_map = {q["id"]: q for q in questions}

    if set(payload.answers) != set(q_map):
        raise HTTPException(
            status_code=400,
            detail=f"Vui lòng trả lời đầy đủ tất cả {len(questions)} câu hỏi khảo sát!"
        )

    survey_id = f"SRV_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    timestamp = datetime.now().isoformat()
    
    formatted_responses = []
    total_score = 0

    for q_id, score in payload.answers.items():
        if score < 1 or score > 5:
            raise HTTPException(status_code=400, detail=f"Điểm số của {q_id} phải nằm trong thang đo 1 đến 5.")
        
        q_info = q_map.get(q_id, {})
        formatted_responses.append({
            "question_id": q_id,
            "tag": q_info.get("tag", "UNKNOWN"),
            "group": q_info.get("group", ""),
            "score": score
        })
        total_score += score

    avg_score = round(total_score / len(formatted_responses), 2)

    survey_entry = {
        "survey_id": survey_id,
        "user_id": author,
        "timestamp": timestamp,
        "average_score": avg_score,
        "comment": payload.comment or "",
        "responses": formatted_responses
    }

    survey_entry.update(trip_id=trip["id"], trip_title=trip.get("title", ""))

    # 1. Ghi tệp JSON
    json_data = []
    if SURVEY_JSON_FILE.exists():
        try:
            with open(SURVEY_JSON_FILE, "r", encoding="utf-8") as f:
                json_data = json.load(f)
                if not isinstance(json_data, list):
                    json_data = []
        except Exception:
            json_data = []
    
    json_data.append(survey_entry)
    with open(SURVEY_JSON_FILE, "w", encoding="utf-8") as f:
        json.dump(json_data, f, ensure_ascii=False, indent=2)

    # Bổ sung cột mới khi bộ câu hỏi được mở rộng. Các phản hồi cũ để trống phần bổ sung.
    header = ["Survey_ID", "User_ID", "Timestamp", "Average_Score", "Comment"]
    header += [f"{q['id']}_{q.get('tag', '')}" for q in questions]
    row = [survey_id, author, timestamp, avg_score, payload.comment or ""]
    row += [payload.answers[q["id"]] for q in questions]
    existing_header = []
    if SURVEY_CSV_FILE.exists():
        with SURVEY_CSV_FILE.open(newline="", encoding="utf-8-sig") as f:
            existing_header = next(csv.reader(f), [])

    if existing_header and existing_header != header:
        with SURVEY_CSV_FILE.open(newline="", encoding="utf-8-sig") as f:
            previous_rows = list(csv.DictReader(f))
        merged_header = list(dict.fromkeys(existing_header + header))
        temporary = SURVEY_CSV_FILE.with_suffix(".tmp")
        with temporary.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=merged_header)
            writer.writeheader()
            writer.writerows(previous_rows)
            writer.writerow(dict(zip(header, row)))
        temporary.replace(SURVEY_CSV_FILE)
    else:
        with SURVEY_CSV_FILE.open("a", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            if not existing_header:
                writer.writerow(header)
            writer.writerow(row)

    return {
        "status": "success",
        "message": "Cảm ơn bạn! Đã lưu kết quả đánh giá thành công để tối ưu thuật toán.",
        "survey_id": survey_id,
        "trip_title": survey_entry["trip_title"],
        "average_score": avg_score
    }
