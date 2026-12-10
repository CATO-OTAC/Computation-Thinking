import inspect
import json
import uuid
from datetime import datetime, date
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

import src.backend.app.algorithms.planner as planner_algo


router = APIRouter(prefix="/api/itinerary", tags=["Itinerary"])

CURRENT_FILE = Path(__file__).resolve()
BACKEND_DIR = CURRENT_FILE.parents[2]
DATA_DIR = BACKEND_DIR / "data"
SAVED_ITINERARIES_FILE = DATA_DIR / "saved_itineraries.json"


class GenerateItineraryRequest(BaseModel):
    destination: Optional[str] = Field(None)
    budget_vnd: Optional[float] = Field(None)
    days: Optional[int] = Field(3)
    party_size: int = Field(1, ge=1)
    vibes: List[str] = Field(default_factory=list)
    is_rainy: bool = Field(False)
    start_date: Optional[str] = Field(None)
    end_date: Optional[str] = Field(None)
    special_notes: str = Field("")
    audience: Optional[str] = Field(None)
    locked_places: Optional[Dict[str, str]] = Field(default_factory=dict)
    excluded_stay_ids: Optional[List[str]] = Field(default_factory=list)
    selected_stays_by_city: Optional[Dict[str, str]] = Field(default_factory=dict)
    selected_transport_id: Optional[str] = Field(None)
    selected_transports_by_leg: Optional[Dict[str, str]] = Field(default_factory=dict)
    total_budget: Optional[float] = Field(None)
    preferences: Optional[List[str]] = Field(None)


class SaveItineraryRequest(BaseModel):
    user_id: str = Field(...)
    user_name: Optional[str] = Field("Khách du lịch")
    title: Optional[str] = Field(None)
    itinerary_data: Dict[str, Any] = Field(...)


class ReviewItineraryRequest(BaseModel):
    user_id: str
    rating: int = Field(..., ge=1, le=5)
    comment: Optional[str] = Field("", max_length=1000)


def _read_saved_itineraries() -> List[Dict[str, Any]]:
    if not SAVED_ITINERARIES_FILE.exists():
        return []
    try:
        with open(SAVED_ITINERARIES_FILE, "r", encoding="utf-8") as f:
            content = json.load(f)
            if isinstance(content, list):
                return content
            if isinstance(content, dict) and "items" in content:
                return content["items"]
            return []
    except Exception:
        return []


def _write_saved_itineraries(items: List[Dict[str, Any]]) -> None:
    SAVED_ITINERARIES_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(SAVED_ITINERARIES_FILE, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=2)


def _evaluate_trip_status(end_date_str: str) -> Dict[str, Any]:
    today = date.today()
    try:
        end_dt = datetime.strptime(str(end_date_str)[:10], "%Y-%m-%d").date()
    except ValueError:
        return {"is_completed": False, "can_review": False, "days_remaining": None}
    is_completed = today > end_dt
    days_remaining = (end_dt - today).days + 1 if not is_completed else 0
    return {
        "is_completed": is_completed,
        "can_review": is_completed,
        "days_remaining": max(0, days_remaining),
    }


def _calc_days(start_str: Optional[str], end_str: Optional[str], fallback: int = 3) -> int:
    if start_str and end_str:
        try:
            s = datetime.strptime(start_str[:10], "%Y-%m-%d").date()
            e = datetime.strptime(end_str[:10], "%Y-%m-%d").date()
            diff = (e - s).days + 1
            if diff > 0:
                return diff
        except ValueError:
            pass
    return fallback


@router.get("/places")
def get_places_by_destination(
    destination: str = Query("Đà Lạt"),
    party_size: int = Query(1, ge=1)
):
    dest_lower = destination.lower()
    results: List[Dict[str, Any]] = []

    if "đà" in dest_lower or "da" in dest_lower or "dalat" in dest_lower:
        results.extend(planner_algo.load_places_for_city("Đà Lạt"))
    if "nha" in dest_lower or "trang" in dest_lower or "nhatrang" in dest_lower:
        results.extend(planner_algo.load_places_for_city("Nha Trang"))

    if not results:
        results.extend(planner_algo.load_places_for_city("Đà Lạt"))

    legs = planner_algo.get_transport_legs_for_trip(destination, party_size)
    for leg in legs:
        results.extend(leg.get("candidates") or [])

    return {"places": results, "total": len(results)}


@router.post("/generate")
@router.post("/plan")
def create_itinerary(payload: GenerateItineraryRequest):
    destination = payload.destination or "Đà Lạt"
    budget_vnd = float(payload.budget_vnd or payload.total_budget or 8000000)
    num_days = _calc_days(payload.start_date, payload.end_date, payload.days or 3)
    vibes = payload.vibes if payload.vibes else (payload.preferences or [])

    start_str = (payload.start_date or date.today().isoformat())[:10]
    end_str = (payload.end_date or start_str)[:10]

    algo_fn = planner_algo.generate_optimized_itinerary
    sig = inspect.signature(algo_fn)
    param_names = set(sig.parameters.keys())

    call_kwargs = {
        "destination": destination,
        "budget_vnd": budget_vnd,
        "days": num_days,
        "party_size": payload.party_size,
        "global_vibes": vibes,
        "is_rainy": payload.is_rainy,
        "start_date_str": start_str,
        "end_date_str": end_str,
        "special_notes": payload.special_notes,
        "audience": payload.audience,
        "locked_places": payload.locked_places or {},
        "excluded_stay_ids": payload.excluded_stay_ids or [],
        "selected_stays_by_city": payload.selected_stays_by_city or {},
        "selected_transport_id": payload.selected_transport_id,
        "selected_transports_by_leg": payload.selected_transports_by_leg or {},
    }

    filtered_kwargs = {k: v for k, v in call_kwargs.items() if k in param_names}
    result = algo_fn(**filtered_kwargs)

    if not isinstance(result, dict):
        raise HTTPException(status_code=500, detail="Kết quả trả về từ thuật toán không hợp lệ.")

    if result.get("status") in ("warning", "error"):
        return result

    trip_info = result.get("trip_info", {})
    transparency = result.get("algorithm_transparency", {})

    return {
        **result,
        "destination": trip_info.get("destination") or destination,
        "days": trip_info.get("days") or num_days,
        "party_size": trip_info.get("party_size") or payload.party_size,
        "budget_vnd": trip_info.get("user_budget_vnd") or budget_vnd,
        "is_rainy": trip_info.get("is_rainy", payload.is_rainy),
        "start_date": trip_info.get("start_date") or start_str,
        "end_date": trip_info.get("end_date") or end_str,
        "total_projected_spent": trip_info.get("total_projected_spent_vnd") or 0,
        "total_travel_distance_km": transparency.get("total_distance_km") or 0,
        "saved_distance_km": transparency.get("distance_saved_km") or 0,
    }


@router.post("/save")
def save_itinerary(payload: SaveItineraryRequest):
    if not payload.user_id or not payload.user_id.strip():
        raise HTTPException(status_code=401, detail="Bạn cần đăng nhập để lưu lịch trình.")

    summary = payload.itinerary_data.get("summary", {})
    cities = summary.get("cities", [])
    default_title = (
        payload.title
        or f"Chuyến đi {' & '.join(cities) or 'Du lịch'} ({summary.get('days', 1)} ngày)"
    )

    new_id = f"itin_{uuid.uuid4().hex[:10]}"
    share_code = uuid.uuid4().hex[:8].upper()
    end_date_str = summary.get("end_date", "")
    status_info = _evaluate_trip_status(end_date_str)

    record = {
        "id": new_id,
        "share_code": share_code,
        "user_id": payload.user_id.strip(),
        "user_name": payload.user_name,
        "title": default_title,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "start_date": summary.get("start_date", ""),
        "end_date": end_date_str,
        "days": summary.get("days", 1),
        "party_size": summary.get("party_size", 1),
        "audience_label": summary.get("audience_label", ""),
        "total_budget": summary.get("total_budget", 0),
        "estimated_total_cost": summary.get("estimated_total_cost", 0),
        "itinerary_data": payload.itinerary_data,
        "review": None,
        **status_info,
    }

    items = _read_saved_itineraries()
    items.insert(0, record)
    _write_saved_itineraries(items)

    return {
        "success": True,
        "message": "Đã lưu lịch trình thành công!",
        "itinerary": record,
    }


@router.get("/saved")
def list_saved_itineraries(user_id: str = Query(...)):
    items = _read_saved_itineraries()
    user_items = []
    for item in items:
        if str(item.get("user_id")) == str(user_id):
            status_info = _evaluate_trip_status(item.get("end_date", ""))
            user_items.append({**item, **status_info})
    return {"items": user_items}


@router.get("/shared/{share_code}")
def get_shared_itinerary(share_code: str):
    items = _read_saved_itineraries()
    for item in items:
        if str(item.get("share_code", "")).upper() == share_code.strip().upper():
            status_info = _evaluate_trip_status(item.get("end_date", ""))
            return {"success": True, "itinerary": {**item, **status_info}}
    raise HTTPException(status_code=404, detail="Không tìm thấy lịch trình được chia sẻ.")


@router.delete("/{itinerary_id}")
def delete_itinerary(itinerary_id: str, user_id: str = Query(...)):
    items = _read_saved_itineraries()
    new_items = []
    deleted = False
    for item in items:
        if item.get("id") == itinerary_id and str(item.get("user_id")) == str(user_id):
            deleted = True
            continue
        new_items.append(item)

    if not deleted:
        raise HTTPException(status_code=404, detail="Không tìm thấy lịch trình hoặc không có quyền xóa.")

    _write_saved_itineraries(new_items)
    return {"success": True, "message": "Đã xóa lịch trình."}


@router.post("/{itinerary_id}/review")
def submit_itinerary_review(itinerary_id: str, payload: ReviewItineraryRequest):
    items = _read_saved_itineraries()
    target_idx = -1
    for idx, item in enumerate(items):
        if item.get("id") == itinerary_id and str(item.get("user_id")) == str(payload.user_id):
            target_idx = idx
            break

    if target_idx == -1:
        raise HTTPException(status_code=404, detail="Không tìm thấy lịch trình cần đánh giá.")

    target = items[target_idx]
    status_info = _evaluate_trip_status(target.get("end_date", ""))
    if not status_info["can_review"]:
        raise HTTPException(
            status_code=403,
            detail=f"Chức năng đánh giá chỉ mở sau khi kết thúc chuyến đi (sau ngày {target.get('end_date')}).",
        )

    target["review"] = {
        "rating": payload.rating,
        "comment": payload.comment,
        "reviewed_at": datetime.now().isoformat(timespec="seconds"),
    }
    items[target_idx] = target
    _write_saved_itineraries(items)

    return {
        "success": True,
        "message": "Cảm ơn bạn đã gửi đánh giá chuyến đi!",
        "itinerary": {**target, **status_info},
    }