import csv
import inspect
import json
import sqlite3
import uuid
from datetime import datetime, date
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

import src.backend.app.algorithms.planner as planner_algo

router = APIRouter(prefix="/api/itinerary", tags=["Itinerary"])

CURRENT_FILE = Path(__file__).resolve()
PROJECT_ROOT = CURRENT_FILE.parents[3]  # Thư mục gốc Computation-Thinking-dev
BACKEND_DIR = CURRENT_FILE.parents[2]   # Thư mục src/backend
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
    locked_places: Optional[Dict[str, str]] = Field(default_factory=dict)

    cities: Optional[List[str]] = Field(None)
    total_budget: Optional[float] = Field(None)
    preferences: Optional[List[str]] = Field(None)
    excluded_stay_ids: Optional[List[str]] = Field(default_factory=list)
    selected_stays_by_city: Optional[Dict[str, str]] = Field(default_factory=dict)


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


def _city_code_to_display(city_val: Any) -> str:
    c = str(city_val or "").strip().lower()
    if c in ("dalat", "da lat", "đà lạt", "dl"):
        return "Đà Lạt"
    if c in ("nhatrang", "nha trang", "nt"):
        return "Nha Trang"
    return str(city_val).strip() or "Đà Lạt"


def _read_sqlite_records(db_path: Path) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    try:
        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        tables = [
            r[0]
            for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        ]
        for tbl in tables:
            t_low = tbl.lower()
            if any(k in t_low for k in ("user", "auth", "review", "saved", "session", "alembic")):
                continue
            try:
                rows = cur.execute(f'SELECT * FROM "{tbl}"').fetchall()
                for row in rows:
                    d = dict(row)
                    if any(k in d for k in ("name", "place_name", "title", "poi_name", "ten")):
                        if "type" not in d:
                            if "hotel" in t_low or "stay" in t_low or "accom" in t_low:
                                d["type"] = "Accommodation"
                            elif "transport" in t_low or "bus" in t_low or "ticket" in t_low or "vehicle" in t_low:
                                d["type"] = "Transport"
                        records.append(d)
            except Exception:
                continue
        conn.close()
    except Exception:
        pass
    return records


def _load_all_places_raw() -> List[Dict[str, Any]]:
    collected: List[Dict[str, Any]] = []

    # 1. Lấy từ các hàm hoặc biến có sẵn trong algorithms/planner.py
    for attr_name in dir(planner_algo):
        if attr_name.startswith("_"):
            continue
        attr = getattr(planner_algo, attr_name)
        if isinstance(attr, list) and attr and isinstance(attr[0], dict):
            collected.extend(attr)
        elif callable(attr) and any(k in attr_name.lower() for k in ("load_place", "get_place", "all_place", "load_poi", "load_data")):
            sig = inspect.signature(attr)
            if len(sig.parameters) == 0:
                try:
                    res = attr()
                    if isinstance(res, list):
                        collected.extend([x for x in res if isinstance(x, dict)])
                except Exception:
                    pass
            elif len(sig.parameters) == 1:
                for c in ("Đà Lạt", "Nha Trang", "dalat", "nhatrang"):
                    try:
                        res = attr(c)
                        if isinstance(res, list):
                            collected.extend([x for x in res if isinstance(x, dict)])
                    except Exception:
                        pass

    # 2. Quét toàn bộ file database (.db, .sqlite, .json, .csv) trong dự án
    search_dirs = [DATA_DIR, BACKEND_DIR, PROJECT_ROOT / "data", PROJECT_ROOT / "database", PROJECT_ROOT]
    visited_files = set()
    for base_dir in search_dirs:
        if not base_dir.exists():
            continue
        for ext in ("*.db", "*.sqlite", "*.sqlite3", "*.json", "*.csv"):
            for fpath in base_dir.rglob(ext):
                if fpath in visited_files:
                    continue
                if any(skip in str(fpath).lower() for skip in ("venv", "node_modules", ".git", "__pycache__", "saved_itineraries", "users")):
                    continue
                visited_files.add(fpath)

                if fpath.suffix in (".db", ".sqlite", ".sqlite3"):
                    collected.extend(_read_sqlite_records(fpath))
                elif fpath.suffix == ".json":
                    try:
                        with open(fpath, "r", encoding="utf-8") as f:
                            data = json.load(f)
                            if isinstance(data, list):
                                collected.extend([x for x in data if isinstance(x, dict)])
                            elif isinstance(data, dict):
                                for k, v in data.items():
                                    if isinstance(v, list):
                                        for item in v:
                                            if isinstance(item, dict):
                                                if "city" not in item and k.lower() in ("dalat", "nhatrang", "đà lạt", "nha trang"):
                                                    item = {**item, "city": k}
                                                collected.append(item)
                    except Exception:
                        pass
                elif fpath.suffix == ".csv":
                    try:
                        with open(fpath, "r", encoding="utf-8-sig") as f:
                            reader = csv.DictReader(f)
                            for row in reader:
                                collected.append(dict(row))
                    except Exception:
                        pass

    return collected


def _default_transport_options(city_display: str) -> List[Dict[str, Any]]:
    if "nha trang" in city_display.lower():
        return [
            {
                "stt": "TR1",
                "id": f"{city_display}:TR1",
                "name": "Vé xe giường nằm Phương Trang (FUTA) - Nha Trang",
                "type": "Transport",
                "avg_price": 380000,
                "rating": 4.7,
                "area": "Bến xe phía Nam Nha Trang",
                "vibes": ["Budget_Friendly"],
                "weather_suitability": "Both",
                "city": city_display,
                "price_label": "Vé giường nằm khứ hồi tiêu chuẩn",
            },
            {
                "stt": "TR2",
                "id": f"{city_display}:TR2",
                "name": "Vé xe Limousine giường phòng đi Nha Trang (Khứ hồi)",
                "type": "Transport",
                "avg_price": 550000,
                "rating": 4.8,
                "area": "Trung tâm TP. Nha Trang",
                "vibes": ["Chill", "Luxury"],
                "weather_suitability": "Both",
                "city": city_display,
                "price_label": "Vé khứ hồi + xe trung chuyển tận nơi",
            },
            {
                "stt": "TR3",
                "id": f"{city_display}:TR3",
                "name": "Vé tàu hỏa khoang điều hòa SNT1/SNT2 - Ga Nha Trang",
                "type": "Transport",
                "avg_price": 620000,
                "rating": 4.7,
                "area": "Ga Nha Trang",
                "vibes": ["Nature", "Photography"],
                "weather_suitability": "Both",
                "city": city_display,
                "price_label": "Vé tàu giường nằm khứ hồi",
            },
        ]
    return [
        {
            "stt": "TR1",
            "id": f"{city_display}:TR1",
            "name": "Vé xe giường nằm Phương Trang / Thành Bưởi - Đà Lạt",
            "type": "Transport",
            "avg_price": 420000,
            "rating": 4.7,
            "area": "Bến xe Liên tỉnh Đà Lạt",
            "vibes": ["Budget_Friendly", "Chill"],
            "weather_suitability": "Both",
            "city": city_display,
            "price_label": "Vé giường nằm khứ hồi tiêu chuẩn",
        },
        {
            "stt": "TR2",
            "id": f"{city_display}:TR2",
            "name": "Vé xe Limousine phòng đôi đi Đà Lạt (Khứ hồi)",
            "type": "Transport",
            "avg_price": 580000,
            "rating": 4.8,
            "area": "Trung tâm TP. Đà Lạt",
            "vibes": ["Romantic", "Luxury"],
            "weather_suitability": "Both",
            "city": city_display,
            "price_label": "Vé khứ hồi + xe trung chuyển khách sạn",
        },
        {
            "stt": "TR3",
            "id": f"{city_display}:TR3",
            "name": "Combo Vé xe khách + Thuê xe máy tại Đà Lạt",
            "type": "Transport",
            "avg_price": 520000,
            "rating": 4.6,
            "area": "Chợ Đà Lạt / Hồ Xuân Hương",
            "vibes": ["Adventure", "Photography"],
            "weather_suitability": "Both",
            "city": city_display,
            "price_label": "Bao gồm vé xe khứ hồi + 1 ngày thuê xe tay ga",
        },
    ]


def _load_places_fallback(city_name: str) -> List[Dict[str, Any]]:
    city_display = _city_code_to_display(city_name)
    target_display = city_display.lower()
    target_code = "dalat" if "đà" in target_display else ("nhatrang" if "nha" in target_display else target_display)

    all_places = _load_all_places_raw()
    matched = []
    seen = set()
    for p in all_places:
        p_city = str(p.get("city") or p.get("destination") or p.get("province") or p.get("location_city") or "").lower()
        # Nếu record không ghi rõ city, kiểm tra địa chỉ
        p_addr = str(p.get("address") or p.get("new_address") or p.get("area") or "").lower()
        if (
            target_display in p_city
            or target_code in p_city
            or "da lat" in p_city
            or (not p_city and (target_display in p_addr or "da lat" in p_addr))
        ):
            name_key = str(p.get("name") or p.get("place_name") or p.get("title") or "").strip().lower()
            key = f"{target_code}:{p.get('id') or p.get('stt') or name_key}"
            if name_key and key not in seen:
                seen.add(key)
                matched.append(p)

    has_transport = any(str(p.get("type", "")).lower() in ("transport", "bus", "ticket") for p in matched)
    if not has_transport:
        matched.extend(_default_transport_options(city_display))

    return matched


def _build_db_lookup() -> Dict[str, Dict[str, Any]]:
    lookup: Dict[str, Dict[str, Any]] = {}
    for p in _load_all_places_raw():
        if not isinstance(p, dict):
            continue
        p_id = str(p.get("id") or p.get("poi_id") or p.get("place_id") or "").strip()
        p_stt = str(p.get("stt") or "").strip()
        p_name = str(p.get("name") or p.get("place_name") or p.get("poi_name") or p.get("title") or "").strip()
        p_city = _city_code_to_display(p.get("city") or p.get("destination") or "")

        if p_id:
            lookup[p_id] = p
            lookup[f"{p_city}:{p_id}"] = p
        if p_stt:
            lookup[f"{p_city}:{p_stt}"] = p
            if p_stt not in lookup:
                lookup[p_stt] = p
        if p_name:
            lookup[f"name:{p_name.lower()}"] = p
            lookup[p_name] = p
    return lookup


def _parse_cities(dest: str) -> List[str]:
    d = dest.lower()
    cities = []
    if "đà" in d or "da" in d or "dalat" in d:
        cities.append("dalat")
    if "nha" in d or "trang" in d or "nhatrang" in d:
        cities.append("nhatrang")
    return cities or ["dalat"]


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


def _safe_float(val: Any, default: float = 0.0) -> float:
    if val is None or val == "":
        return default
    if isinstance(val, (int, float)):
        return float(val)
    cleaned = "".join(ch for ch in str(val) if ch.isdigit() or ch in ".-")
    try:
        return float(cleaned) if cleaned else default
    except ValueError:
        return default


def _normalize_place(
    raw_place: Any,
    fallback_idx: int,
    city_display: str,
    db_lookup: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    db_lookup = db_lookup or {}

    if not isinstance(raw_place, dict):
        raw_str = str(raw_place or "").strip()
        db_match = (
            db_lookup.get(raw_str)
            or db_lookup.get(f"{city_display}:{raw_str}")
            or db_lookup.get(f"name:{raw_str.lower()}")
        )
        if db_match:
            raw_place = db_match
        else:
            return {
                "stt": fallback_idx,
                "id": f"{city_display}:{fallback_idx}",
                "name": raw_str or f"Địa điểm {fallback_idx}",
                "type": "Attraction",
                "avg_price": 0,
                "rating": 4.5,
                "area": "Khu vực trung tâm",
                "vibes": [],
                "weather_suitability": "Both",
                "city": city_display,
            }

    cand_id = str(raw_place.get("id") or raw_place.get("poi_id") or raw_place.get("place_id") or "").strip()
    cand_stt = str(raw_place.get("stt") or "").strip()
    cand_name = str(
        raw_place.get("name")
        or raw_place.get("place_name")
        or raw_place.get("poi_name")
        or raw_place.get("title")
        or ""
    ).strip()

    db_record = (
        db_lookup.get(cand_id)
        or db_lookup.get(f"{city_display}:{cand_id}")
        or db_lookup.get(f"{city_display}:{cand_stt}")
        or (db_lookup.get(f"name:{cand_name.lower()}") if cand_name else None)
        or {}
    )

    merged = {**db_record, **raw_place}
    for key in ("name", "place_name", "avg_price", "price", "cost", "rating", "lat", "lng", "latitude", "longitude", "area", "new_address", "address", "vibes", "services", "link", "type"):
        if not merged.get(key) and db_record.get(key):
            merged[key] = db_record[key]

    stt = merged.get("stt") or cand_stt or fallback_idx
    if isinstance(stt, str) and ":" in stt:
        stt = stt.split(":")[-1]

    final_name = (
        merged.get("name")
        or merged.get("place_name")
        or merged.get("poi_name")
        or merged.get("title")
        or f"Địa điểm {fallback_idx}"
    )

    price_val = (
        merged.get("avg_price")
        if merged.get("avg_price") not in (None, "")
        else (merged.get("price") if merged.get("price") not in (None, "") else merged.get("cost"))
    )

    raw_vibes = merged.get("vibes")
    if isinstance(raw_vibes, str):
        raw_vibes = [v.strip() for v in raw_vibes.split(",") if v.strip()]
    elif not isinstance(raw_vibes, list):
        raw_vibes = []

    return {
        **merged,
        "stt": stt,
        "id": merged.get("id") or f"{city_display}:{stt}",
        "name": final_name,
        "type": merged.get("type") or merged.get("category_type") or "Attraction",
        "avg_price": _safe_float(price_val, 0.0),
        "rating": _safe_float(merged.get("rating"), 4.5),
        "area": merged.get("area") or merged.get("district") or merged.get("new_address") or merged.get("address") or "Khu vực trung tâm",
        "vibes": raw_vibes,
        "weather_suitability": merged.get("weather_suitability") or "Both",
        "lat": _safe_float(merged.get("lat") or merged.get("latitude"), 0.0) or None,
        "lng": _safe_float(merged.get("lng") or merged.get("lon") or merged.get("longitude"), 0.0) or None,
        "city": city_display,
    }


def _extract_time_label(act: Dict[str, Any], idx: int) -> str:
    for k in ("time", "time_range", "time_slot"):
        if act.get(k):
            return str(act[k])
    s_time = act.get("start_time") or act.get("from")
    e_time = act.get("end_time") or act.get("to")
    if s_time and e_time:
        return f"{s_time} - {e_time}"
    if s_time:
        return str(s_time)
    default_slots = [
        "07:30 - 08:30",
        "09:00 - 11:00",
        "11:30 - 13:00",
        "14:00 - 16:30",
        "17:00 - 18:30",
        "19:00 - 21:00",
    ]
    return default_slots[(idx - 1) % len(default_slots)]


def _extract_category_label(act: Dict[str, Any], place_type: str, time_str: str) -> str:
    for k in ("category", "slot_label", "slot", "activity_type", "role"):
        if act.get(k):
            return str(act[k])

    p_type = str(place_type or "").lower()
    if p_type in ("accommodation", "hotel", "homestay", "stay"):
        return "🛌 Nơi cư trú"
    if p_type in ("transport", "bus", "ticket"):
        return "🚌 Vé xe & Di chuyển"
    if p_type in ("cafe", "café"):
        return "☕ Cà Phê & Thư Giãn"
    if p_type in ("restaurant", "dining", "food"):
        if "07:" in time_str or "08:" in time_str:
            return "🍳 Bữa Sáng"
        if "11:" in time_str or "12:" in time_str:
            return "🍲 Bữa Trưa"
        return "🍽️ Bữa Tối"
    return "🏞️ Tham Quan"


def _normalize_daily_itinerary(raw_result: Dict[str, Any], default_city: str, party_size: int) -> List[Dict[str, Any]]:
    db_lookup = _build_db_lookup()
    raw_days = None
    for key in ("daily_itinerary", "itinerary", "days_plan", "schedule", "days"):
        val = raw_result.get(key)
        if isinstance(val, list) and len(val) > 0:
            raw_days = val
            break

    if not raw_days:
        return []

    stays_by_city = raw_result.get("selected_stays_by_city") or raw_result.get("stays_by_city") or {}
    transport_raw = raw_result.get("transport") or raw_result.get("intercity_transport") or raw_result.get("tickets")

    normalized_days = []
    for d_idx, day in enumerate(raw_days, 1):
        if not isinstance(day, dict):
            continue

        day_num = int(day.get("day_number") or day.get("day") or d_idx)
        city_code = str(day.get("city") or day.get("destination") or default_city)
        city_display = _city_code_to_display(city_code)
        day_title = day.get("day_title") or day.get("title") or f"Ngày {day_num} · Khám phá {city_display}"

        raw_acts = None
        for act_key in ("activities", "slots", "items", "places", "events", "schedule"):
            val = day.get(act_key)
            if isinstance(val, list):
                raw_acts = val
                break
        raw_acts = raw_acts or []

        norm_acts = []
        for a_idx, act in enumerate(raw_acts, 1):
            if not isinstance(act, dict):
                continue

            nested_place = None
            for p_key in ("place", "poi", "spot", "venue", "location", "item"):
                if act.get(p_key) is not None:
                    nested_place = act[p_key]
                    break
            if nested_place is None:
                nested_place = act

            norm_place = _normalize_place(nested_place, a_idx, city_display, db_lookup)
            time_label = _extract_time_label(act, a_idx)
            category = _extract_category_label(act, norm_place.get("type", ""), time_label)

            cost_vnd = act.get("cost_vnd") if act.get("cost_vnd") is not None else act.get("estimated_cost")
            if cost_vnd is None:
                unit_p = norm_place.get("avg_price", 0)
                if norm_place.get("type") == "Accommodation":
                    cost_vnd = unit_p * ((party_size + 1) // 2)
                else:
                    cost_vnd = unit_p * party_size

            norm_acts.append({
                **act,
                "order": act.get("order") or a_idx,
                "time": time_label,
                "category": category,
                "cost_vnd": _safe_float(cost_vnd, 0.0),
                "note": act.get("note") or act.get("description") or "",
                "place": norm_place,
            })

        # Nơi cư trú
        raw_hotel = day.get("hotel") or day.get("stay") or day.get("accommodation")
        if not raw_hotel and isinstance(stays_by_city, dict):
            raw_hotel = stays_by_city.get(city_code) or stays_by_city.get(city_display)
        hotel_obj = _normalize_place(raw_hotel, 90 + day_num, city_display, db_lookup) if raw_hotel else None
        if hotel_obj:
            hotel_obj["type"] = "Accommodation"

        has_stay_act = any(
            a["place"].get("type") == "Accommodation" or "cư trú" in a["category"].lower() or "nghỉ" in a["category"].lower()
            for a in norm_acts
        )
        if hotel_obj and not has_stay_act:
            rooms = (party_size + 1) // 2
            norm_acts.append({
                "order": len(norm_acts) + 1,
                "time": "21:30 - Sáng hôm sau",
                "category": "🛌 Nơi cư trú (Nhận phòng & Nghỉ ngơi)",
                "cost_vnd": float(hotel_obj.get("avg_price", 0)) * rooms,
                "note": f"Lưu trú {rooms} phòng tại {hotel_obj.get('name')}",
                "place": hotel_obj,
            })

        # Vé xe & Di chuyển (Ngày 1)
        if day_num == 1:
            has_transport_act = any(
                a["place"].get("type") == "Transport" or "vé xe" in a["category"].lower()
                for a in norm_acts
            )
            if not has_transport_act:
                t_place = (
                    _normalize_place(transport_raw, 99, city_display, db_lookup)
                    if transport_raw
                    else _default_transport_options(city_display)[0]
                )
                t_place["type"] = "Transport"
                norm_acts.insert(0, {
                    "order": 0,
                    "time": "05:00 - 07:00 (Khởi hành)",
                    "category": "🚌 Vé xe & Di chuyển",
                    "cost_vnd": float(t_place.get("avg_price", 0)) * party_size,
                    "note": t_place.get("price_label") or "Phương tiện di chuyển chính cho đoàn",
                    "place": t_place,
                })

        for idx_ord, item_act in enumerate(norm_acts, 1):
            item_act["order"] = idx_ord

        normalized_days.append({
            **day,
            "day_number": day_num,
            "day_title": day_title,
            "city": city_display,
            "hotel": hotel_obj or {"name": "Khách sạn trung tâm"},
            "activities": norm_acts,
        })

    return normalized_days


@router.get("/places")
def get_places_by_destination(destination: str = Query("Đà Lạt")):
    db_lookup = _build_db_lookup()
    dest_lower = destination.lower()
    results = []
    if "đà" in dest_lower or "da" in dest_lower or "dalat" in dest_lower:
        for idx, p in enumerate(_load_places_fallback("Đà Lạt"), 1):
            results.append(_normalize_place(p, idx, "Đà Lạt", db_lookup))
    if "nha" in dest_lower or "trang" in dest_lower or "nhatrang" in dest_lower:
        for idx, p in enumerate(_load_places_fallback("Nha Trang"), 1):
            results.append(_normalize_place(p, idx, "Nha Trang", db_lookup))
    if not results:
        for idx, p in enumerate(_load_places_fallback("Đà Lạt"), 1):
            results.append(_normalize_place(p, idx, "Đà Lạt", db_lookup))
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

    algo_fn = getattr(planner_algo, "generate_optimized_itinerary", None) or getattr(
        planner_algo, "generate_itinerary_plan", None
    )
    if algo_fn is None:
        raise HTTPException(
            status_code=500,
            detail="Không tìm thấy hàm tạo lịch trình trong algorithms/planner.py",
        )

    sig = inspect.signature(algo_fn)
    params = sig.parameters
    param_names = set(params.keys())

    start_val: Any = start_str
    end_val: Any = end_str
    if "start_date" in params and params["start_date"].annotation is date:
        start_val = datetime.strptime(start_str, "%Y-%m-%d").date()
    if "end_date" in params and params["end_date"].annotation is date:
        end_val = datetime.strptime(end_str, "%Y-%m-%d").date()

    cities = payload.cities or _parse_cities(destination)

    call_kwargs = {
        "destination": destination,
        "cities": cities,
        "budget_vnd": budget_vnd,
        "total_budget": budget_vnd,
        "days": num_days,
        "party_size": payload.party_size,
        "global_vibes": vibes,
        "preferences": vibes,
        "is_rainy": payload.is_rainy,
        "start_date": start_val,
        "end_date": end_val,
        "start_date_str": start_str,
        "end_date_str": end_str,
        "special_notes": payload.special_notes,
        "locked_places": payload.locked_places or {},
        "excluded_stay_ids": payload.excluded_stay_ids or [],
        "selected_stays_by_city": payload.selected_stays_by_city or {},
    }

    filtered_kwargs = {k: v for k, v in call_kwargs.items() if k in param_names}
    result = algo_fn(**filtered_kwargs)

    if not isinstance(result, dict):
        raise HTTPException(status_code=500, detail="Kết quả trả về từ thuật toán không hợp lệ.")

    if result.get("status") in ("warning", "error"):
        return result

    trip_info = result.get("trip_info", {})
    summary = result.get("summary", {})
    transparency = result.get("algorithm_transparency", {})

    daily_itinerary = _normalize_daily_itinerary(result, destination, payload.party_size)

    # Áp dụng lựa chọn người dùng đã duyệt hoặc bỏ qua (SKIPPED)
    if payload.locked_places:
        db_lookup = _build_db_lookup()
        for day in daily_itinerary:
            d_num = day["day_number"]
            city_disp = day["city"]
            kept_acts = []
            for idx_a, act in enumerate(day["activities"]):
                lock_key = f"{d_num}:{idx_a}"
                chosen_id = payload.locked_places.get(lock_key)
                if chosen_id == "__SKIPPED__":
                    continue
                if chosen_id:
                    matched_place = db_lookup.get(chosen_id)
                    if not matched_place:
                        for p in _load_places_fallback(city_disp):
                            norm_p = _normalize_place(p, idx_a + 1, city_disp, db_lookup)
                            if norm_p["id"] == chosen_id:
                                matched_place = norm_p
                                break
                    if matched_place:
                        norm_chosen = _normalize_place(matched_place, idx_a + 1, city_disp, db_lookup)
                        act["place"] = norm_chosen
                        if norm_chosen.get("type") == "Accommodation":
                            day["hotel"] = norm_chosen
                            act["cost_vnd"] = norm_chosen["avg_price"] * ((payload.party_size + 1) // 2)
                        else:
                            act["cost_vnd"] = norm_chosen["avg_price"] * payload.party_size
                kept_acts.append(act)
            day["activities"] = kept_acts

    return {
        "status": result.get("status", "success"),
        **result,
        "daily_itinerary": daily_itinerary,
        "destination": result.get("destination") or trip_info.get("destination") or destination,
        "days": len(daily_itinerary) or result.get("days") or trip_info.get("days") or summary.get("days") or num_days,
        "party_size": result.get("party_size") or trip_info.get("party_size") or summary.get("party_size") or payload.party_size,
        "budget_vnd": result.get("budget_vnd") or trip_info.get("user_budget_vnd") or summary.get("total_budget") or budget_vnd,
        "is_rainy": result.get("is_rainy", trip_info.get("is_rainy", payload.is_rainy)),
        "start_date": result.get("start_date") or trip_info.get("start_date") or summary.get("start_date") or start_str,
        "end_date": result.get("end_date") or trip_info.get("end_date") or summary.get("end_date") or end_str,
        "total_projected_spent": (
            result.get("total_projected_spent")
            or trip_info.get("total_projected_spent_vnd")
            or summary.get("estimated_total_cost")
            or 0
        ),
        "total_travel_distance_km": (
            result.get("total_travel_distance_km")
            or transparency.get("total_distance_km")
            or summary.get("total_distance_km")
            or 0
        ),
        "saved_distance_km": (
            result.get("saved_distance_km")
            or transparency.get("distance_saved_km")
            or summary.get("saved_distance_km")
            or 0
        ),
    }


@router.post("/save")
def save_itinerary(payload: SaveItineraryRequest):
    if not payload.user_id or not payload.user_id.strip():
        raise HTTPException(status_code=401, detail="Bạn cần đăng nhập để lưu lịch trình.")

    summary = payload.itinerary_data.get("summary", {})
    cities = summary.get("cities", [])
    city_names = [_city_code_to_display(c) for c in cities]
    default_title = (
        payload.title
        or f"Chuyến đi {' & '.join(city_names) or 'Du lịch'} ({summary.get('days', 1)} ngày)"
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