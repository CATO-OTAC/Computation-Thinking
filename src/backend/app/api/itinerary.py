import inspect
import json
import uuid
from functools import wraps
from threading import RLock
from zoneinfo import ZoneInfo
from datetime import datetime, date
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

import src.backend.app.algorithms.planner as planner_algo
from src.backend.app.api.auth import get_current_user_from_token


router = APIRouter(prefix="/api/itinerary", tags=["Itinerary"])

CURRENT_FILE = Path(__file__).resolve()
BACKEND_DIR = CURRENT_FILE.parents[2]
DATA_DIR = BACKEND_DIR / "data"
SAVED_ITINERARIES_FILE = DATA_DIR / "saved_itineraries.json"
SURVEY_RESPONSES_FILE = DATA_DIR / "survey_responses.json"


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
    activate: bool = False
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
        content = json.loads(SAVED_ITINERARIES_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise HTTPException(503, "Tạm thời không đọc được dữ liệu lịch trình đã lưu.") from exc
    if isinstance(content, dict):
        content = content.get("items")
    if not isinstance(content, list):
        raise HTTPException(503, "Dữ liệu lịch trình đã lưu có định dạng không hợp lệ.")
    return content


TRIP_TIMEZONE = ZoneInfo("Asia/Ho_Chi_Minh")
_saved_lock = RLock()


def _saved_transaction(function):
    @wraps(function)
    def locked(*args, **kwargs):
        with _saved_lock:
            return function(*args, **kwargs)
    return locked


def _write_saved_itineraries(items: List[Dict[str, Any]]) -> None:
    SAVED_ITINERARIES_FILE.parent.mkdir(parents=True, exist_ok=True)
    temporary = SAVED_ITINERARIES_FILE.with_name(f".saved-{uuid.uuid4().hex}.tmp")
    try:
        temporary.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(SAVED_ITINERARIES_FILE)
    finally:
        temporary.unlink(missing_ok=True)


def _evaluate_trip_status(end_date_str: str, ended_at=None) -> Dict[str, Any]:
    if ended_at:
        return {"is_completed": True, "days_remaining": 0}
    today = datetime.now(TRIP_TIMEZONE).date()
    try:
        end_dt = datetime.strptime(str(end_date_str)[:10], "%Y-%m-%d").date()
    except ValueError:
        return {"is_completed": False, "days_remaining": None}
    is_completed = today > end_dt
    days_remaining = (end_dt - today).days + 1 if not is_completed else 0
    return {
        "is_completed": is_completed,
        "days_remaining": max(0, days_remaining),
    }


def _owned_trip_status(trip):
    end_date = trip.get("end_date") or ""
    ended_at = trip.get("ended_at")
    status = _evaluate_trip_status(end_date, ended_at)
    applied_at = trip.get("applied_at")
    has_been_applied = bool(applied_at or trip.get("is_active") or trip.get("was_applied") or ended_at)
    # Preserve legacy active trips, which did not record the time of activation.
    applied_before_completion = not applied_at or bool(ended_at) or str(applied_at)[:10] <= str(end_date)[:10]
    return {
        **status,
        "has_been_applied": has_been_applied,
        "can_review": status["is_completed"] and has_been_applied and applied_before_completion,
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
@_saved_transaction
def save_itinerary(payload: SaveItineraryRequest, user=Depends(get_current_user_from_token)):
    owner = _require_owner(user, payload.user_id)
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

    record = {
        "id": new_id,
        "share_code": share_code,
        "user_id": owner,
        "is_active": False,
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
    }

    items = _read_saved_itineraries()
    if payload.activate:
        _activate_trip(items, owner, record)
    record.update(_owned_trip_status(record))
    items.insert(0, record)
    _write_saved_itineraries(items)

    return {
        "success": True,
        "message": "Đã lưu lịch trình thành công!",
        "itinerary": record,
    }


def _surveyed_trip_ids() -> set[str]:
    try:
        with SURVEY_RESPONSES_FILE.open(encoding="utf-8") as file:
            responses = json.load(file)
    except (OSError, ValueError):
        return set()
    if not isinstance(responses, list):
        return set()
    return {
        str(response["trip_id"])
        for response in responses
        if isinstance(response, dict) and response.get("trip_id")
    }


@router.get("/saved")
def list_saved_itineraries(user_id: Optional[str] = Query(None), user=Depends(get_current_user_from_token)):
    user_id = _require_owner(user, user_id)
    items = _read_saved_itineraries()
    surveyed = _surveyed_trip_ids()
    user_items = []
    for item in items:
        if str(item.get("user_id")) == str(user_id):
            status_info = _owned_trip_status(item)
            user_items.append({**item, **status_info, "has_survey": str(item.get("id")) in surveyed})
    return {"items": user_items}


def get_owned_saved_itinerary(itinerary_id: str, user: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not user:
        raise HTTPException(401, "Bạn cần đăng nhập.")
    for item in _read_saved_itineraries():
        if item.get("id") == itinerary_id and str(item.get("user_id")) == str(user["id"]):
            return {**item, **_owned_trip_status(item),
                    "has_survey": itinerary_id in _surveyed_trip_ids()}
    raise HTTPException(404, "Không tìm thấy lịch trình đã lưu.")


@router.get("/saved/{itinerary_id}")
def get_saved_itinerary(itinerary_id: str, user=Depends(get_current_user_from_token)):
    return {"itinerary": get_owned_saved_itinerary(itinerary_id, user)}


@router.get("/shared/{share_code}")
def get_shared_itinerary(share_code: str):
    items = _read_saved_itineraries()
    for item in items:
        if str(item.get("share_code", "")).upper() == share_code.strip().upper():
            public = {key: value for key, value in item.items()
                      if key not in {"is_active", "ended_at", "applied_at", "was_applied", "has_been_applied", "can_review", "check_ins", "user_id", "review"}}
            return {"success": True, "itinerary": {**public, **_evaluate_trip_status(item.get("end_date", ""))}}
    raise HTTPException(status_code=404, detail="Không tìm thấy lịch trình được chia sẻ.")


@router.delete("/{itinerary_id}")
@_saved_transaction
def delete_itinerary(itinerary_id: str, user_id: str = Query(...), user=Depends(get_current_user_from_token)):
    user_id = _require_owner(user, user_id)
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
@_saved_transaction
def submit_itinerary_review(itinerary_id: str, payload: ReviewItineraryRequest, user=Depends(get_current_user_from_token)):
    owner = _require_owner(user, payload.user_id)
    items = _read_saved_itineraries()
    target_idx = -1
    for idx, item in enumerate(items):
        if item.get("id") == itinerary_id and str(item.get("user_id")) == owner:
            target_idx = idx
            break

    if target_idx == -1:
        raise HTTPException(status_code=404, detail="Không tìm thấy lịch trình cần đánh giá.")

    target = items[target_idx]
    status_info = _owned_trip_status(target)
    if not status_info["can_review"]:
        raise HTTPException(
            status_code=403,
            detail="Chỉ có thể đánh giá chuyến đi đã được áp dụng trước khi kết thúc.",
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


def _require_owner(user, requested_id=None) -> str:
    if not user:
        raise HTTPException(401, "Bạn cần đăng nhập.")
    owner = str(user["id"])
    if requested_id is not None and str(requested_id) != owner:
        raise HTTPException(403, "Bạn không có quyền truy cập lịch trình này.")
    return owner


def _activate_trip(items, owner, target):
    if not _owned_trip_status(target)["has_been_applied"]:
        target["applied_at"] = datetime.now(TRIP_TIMEZONE).isoformat()
    for item in items:
        if str(item.get("user_id")) == owner and item.get("is_active"):
            if not item.get("applied_at"):
                item["was_applied"] = True
            item["is_active"] = False
    target["is_active"] = True


def _owned_record(items, owner, itinerary_id):
    for item in items:
        if str(item.get("user_id")) == owner and item.get("id") == itinerary_id:
            return item
    raise HTTPException(404, "Không tìm thấy lịch trình đã lưu.")


@router.put("/saved/{itinerary_id}/active")
@_saved_transaction
def activate_saved_trip(itinerary_id: str, user=Depends(get_current_user_from_token)):
    owner = _require_owner(user)
    items = _read_saved_itineraries()
    target = _owned_record(items, owner, itinerary_id)
    _activate_trip(items, owner, target)
    _write_saved_itineraries(items)
    return {"itinerary": get_owned_saved_itinerary(itinerary_id, user)}


@router.put("/saved/{itinerary_id}/finish")
@_saved_transaction
def finish_saved_trip(itinerary_id: str, user=Depends(get_current_user_from_token)):
    items = _read_saved_itineraries()
    trip = _owned_record(items, _require_owner(user), itinerary_id)
    if not trip.get("is_active"):
        raise HTTPException(409, "Hãy áp dụng lịch trình trước.")
    if not _evaluate_trip_status(trip.get("end_date", ""), trip.get("ended_at"))["is_completed"]:
        trip["ended_at"] = datetime.now(TRIP_TIMEZONE).isoformat()
        _write_saved_itineraries(items)
    return {"itinerary": get_owned_saved_itinerary(itinerary_id, user)}


class TripCheckIns(BaseModel):
    places: List[str] = Field(default_factory=list, max_length=100)


def _recap_places(trip):
    return list(dict.fromkeys(
        str(activity["place"]["name"])
        for day in trip["itinerary_data"].get("daily_itinerary", [])
        for activity in day.get("activities", [])
        if activity.get("role") != "REST" and (activity.get("place") or {}).get("name")
    ))


def _trip_recap(trip):
    if not trip.get("is_active") or not _evaluate_trip_status(trip.get("end_date", ""), trip.get("ended_at"))["is_completed"]:
        raise HTTPException(409, "Frame chỉ mở khi chuyến đi đang áp dụng đã kết thúc.")
    end_date = (trip.get("ended_at") or trip.get("end_date") or "")[:10]
    start_date = trip.get("start_date") or ""
    return {
        "title": trip.get("title"), "start_date": start_date if start_date <= end_date else "",
        "end_date": end_date,
        "places": _recap_places(trip), "check_ins": trip.get("check_ins", []),
    }


@router.get("/saved/{itinerary_id}/recap")
def read_trip_recap(itinerary_id: str, user=Depends(get_current_user_from_token)):
    return _trip_recap(get_owned_saved_itinerary(itinerary_id, user))


@router.put("/saved/{itinerary_id}/recap")
@_saved_transaction
def save_trip_check_ins(itinerary_id: str, payload: TripCheckIns, user=Depends(get_current_user_from_token)):
    items = _read_saved_itineraries()
    trip = _owned_record(items, _require_owner(user), itinerary_id)
    recap = _trip_recap(trip)
    if not set(payload.places).issubset(recap["places"]):
        raise HTTPException(422, "Chỉ có thể check-in địa điểm thuộc lịch trình.")
    trip["check_ins"] = list(dict.fromkeys(payload.places))
    _write_saved_itineraries(items)
    return _trip_recap(trip)


@router.get("/saved/{itinerary_id}/weather")
def get_trip_weather(itinerary_id: str, user=Depends(get_current_user_from_token)):
    from src.backend.app.api.trip_weather import forecast_for_trip

    trip = get_owned_saved_itinerary(itinerary_id, user)
    if not trip.get("is_active"):
        raise HTTPException(409, "Trợ lý thời tiết chỉ theo dõi lịch trình đang áp dụng.")
    if trip["is_completed"]:
        return {"status": "completed"}
    return forecast_for_trip(trip, datetime.now(TRIP_TIMEZONE).date())



@router.get("/active/weather-alerts")
def active_weather_alerts(user=Depends(get_current_user_from_token)):
    from src.backend.app.api.trip_weather import forecast_for_trip

    owner = _require_owner(user)
    trip = next((item for item in _read_saved_itineraries()
                 if str(item.get("user_id")) == owner and item.get("is_active")), None)
    if not trip:
        return {"status": "no_active_trip", "alerts": []}
    if _evaluate_trip_status(trip.get("end_date", ""), trip.get("ended_at"))["is_completed"]:
        return {"status": "completed", "alerts": []}

    today = datetime.now(TRIP_TIMEZONE).date()
    forecast = forecast_for_trip(trip, today, today_only=True)
    return {"status": forecast["status"], "alerts": forecast.get("alerts", []),
            "trip_id": trip["id"], "trip_title": trip.get("title"), "date": today.isoformat()}


class ActiveTripUpdate(BaseModel):
    itinerary_data: Dict[str, Any]


@router.put("/saved/{itinerary_id}/active-plan")
@_saved_transaction
def update_active_plan(itinerary_id: str, payload: ActiveTripUpdate, user=Depends(get_current_user_from_token)):
    items = _read_saved_itineraries()
    trip = _owned_record(items, _require_owner(user), itinerary_id)
    if not trip.get("is_active") or _evaluate_trip_status(trip.get("end_date", ""), trip.get("ended_at"))["is_completed"]:
        raise HTTPException(409, "Chuyến đi hiện không thể cập nhật.")
    data = payload.itinerary_data
    if any(data.get(key) != trip.get(key) for key in ("start_date", "end_date")) or not isinstance(data.get("daily_itinerary"), list):
        raise HTTPException(422, "Lịch trình cập nhật phải giữ nguyên ngày đi và ngày về.")
    old_summary = trip["itinerary_data"].get("summary", {})
    estimated = data.get("total_projected_spent", trip.get("estimated_total_cost", 0))
    trip["itinerary_data"] = {**data, "summary": {**old_summary, "estimated_total_cost": estimated}}
    trip["estimated_total_cost"] = estimated
    _write_saved_itineraries(items)
    return {"itinerary": get_owned_saved_itinerary(itinerary_id, user)}


class WeatherScheduleSwap(BaseModel):
    day_index: int = Field(ge=0)
    activity_index: int = Field(ge=0)
    swap_index: int = Field(ge=0)


@router.post("/saved/{itinerary_id}/weather-swap")
def apply_weather_schedule_swap(itinerary_id: str, payload: WeatherScheduleSwap, user=Depends(get_current_user_from_token)):
    from src.backend.app.api.trip_weather import _coordinates, forecast_for_trip

    owner = _require_owner(user)
    trip = get_owned_saved_itinerary(itinerary_id, user)
    if not trip.get("is_active") or trip["is_completed"]:
        raise HTTPException(409, "Chuyến đi hiện không thể đổi lịch.")
    today = datetime.now(TRIP_TIMEZONE).date()
    forecast = forecast_for_trip(trip, today, today_only=True)
    match = any(
        alert["day_index"] == payload.day_index and alert["activity_index"] == payload.activity_index
        and (alert.get("schedule_swap") or {}).get("activity_index") == payload.swap_index
        for alert in forecast.get("alerts", [])
    )
    if not match:
        raise HTTPException(409, "Gợi ý đổi lịch không còn phù hợp. Hãy xem lại thông báo.")

    with _saved_lock:
        items = _read_saved_itineraries()
        target = _owned_record(items, owner, itinerary_id)
        if not target.get("is_active") or target.get("ended_at") or target["itinerary_data"] != trip["itinerary_data"]:
            raise HTTPException(409, "Lịch trình đã thay đổi. Hãy mở lại thông báo.")
        data = target["itinerary_data"]
        day = data["daily_itinerary"][payload.day_index]
        activities = day["activities"]
        first, second = activities[payload.activity_index], activities[payload.swap_index]
        positions = ("time", "order", "slot_index")
        activities[payload.activity_index] = {**second, **{key: first[key] for key in positions if key in first}}
        activities[payload.swap_index] = {**first, **{key: second[key] for key in positions if key in second}}

        previous = _coordinates(day.get("hotel") or {})
        for activity in activities:
            point = _coordinates(activity.get("place") or {})
            activity["distance_km"] = round(planner_algo.calculate_haversine(*previous, *point), 2) if previous and point else 0
            previous = point or previous
        distance = round(sum(float(activity.get("distance_km") or 0) for item in data["daily_itinerary"]
                             for activity in item.get("activities", [])), 1)
        data["total_travel_distance_km"] = distance
        data.setdefault("algorithm_transparency", {})["total_distance_km"] = distance
        _write_saved_itineraries(items)

    return {"itinerary": get_owned_saved_itinerary(itinerary_id, user)}


def refresh_active_trip_forecasts(today):
    from src.backend.app.api.trip_weather import forecast_for_trip

    for trip in _read_saved_itineraries():
        if not trip.get("is_active") or _evaluate_trip_status(trip.get("end_date", ""), trip.get("ended_at"))["is_completed"]:
            continue
        try:
            forecast_for_trip(trip, today)
        except HTTPException:
            # A transient upstream failure can be retried when the traveler opens the trip.
            continue
