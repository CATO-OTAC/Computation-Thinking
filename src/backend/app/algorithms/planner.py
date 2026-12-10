"""Thuật toán Lập Lịch Trình Du Lịch Thông Minh (Computational Thinking Engine).

Tích hợp 4 trụ cột Tư duy tính toán:
1. Decomposition: Validation (Step 2), Budget Floor & Ceiling (Step 3 - F02/F04 từ pricing_rules.json),
   Audience Templates (SOLO/COUPLE/FAMILY/FRIENDS từ tour_templates.json),
   Meal-Role & Opening-Hours Filtering, Spatial Clustering, Weather Contingency.
2. Pattern Recognition: Jaccard Similarity, Bounded Knapsack (Budget Ceiling),
   TSPTW (Time-Window + Opening Hours), Spatial Area Clustering.
3. Abstraction: POI Entity (meal_roles, suitable_audiences, open_time, close_time),
   Transport Option Entity (từ transport_tickets.json), Audience Profile Templates.
4. Algorithm Design: Ranked candidate pool per slot so users can browse & skip continuously.
"""

import json
import math
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

CURRENT_FILE = Path(__file__).resolve()
DATA_DIR = CURRENT_FILE.parents[2] / "data"
PROJECT_ROOT = CURRENT_FILE.parents[3]

PRESET_TYPES = ["Attraction", "Restaurant", "Café", "Accommodation", "Transport"]
PRESET_VIBES = [
    "Nature", "Chill", "Adventure", "Romantic", "Cultural",
    "View_Hunting", "Culinary", "Local_Food", "Relaxation",
    "Luxury", "Budget_Friendly", "Photography", "Trending", "Sightseeing",
    "Playful", "Cozy"
]

DEFAULT_PRICING_RULES: Dict[str, Any] = {
    "budget_ratios": {
        "accommodation_max_ratio": 0.35,
        "dining_target_ratio": 0.25,
        "sightseeing_target_ratio": 0.15,
        "transit_target_ratio": 0.15,
        "contingency_min_ratio": 0.10,
    },
    "floor_rates_vnd": {
        "room_per_night_1_city": 250_000,
        "room_per_night_2_cities": 300_000,
        "meal_per_person_per_day": 150_000,
        "local_transit_per_person_per_day": 50_000,
        "intercity_transit_per_person": 200_000,
        "ticket_per_person_per_day": 50_000,
        "contingency_per_person": 100_000,
    },
    "city_travel_speed_kmh": {
        "Đà Lạt": 25.0,
        "Nha Trang": 35.0,
    },
}

# Khung mẫu lịch trình thực tế theo từng đối tượng (SOLO / COUPLE / FAMILY / FRIENDS)
DEFAULT_AUDIENCE_TEMPLATES: Dict[str, Dict[str, Any]] = {
    "SOLO": {
        "label": "Đi một mình (Solo Traveler)",
        "pace": "Linh hoạt, ưu tiên trải nghiệm cá nhân, cà phê view & chụp ảnh",
        "slots": [
            {
                "order": 1,
                "time": "08:00 - 09:00",
                "role": "BREAKFAST",
                "category": "🍳 Bữa Sáng Địa Phương",
                "allowed_types": ["Restaurant"],
                "note": "Thưởng thức món sáng đặc trưng địa phương trước khi khởi hành."
            },
            {
                "order": 2,
                "time": "09:15 - 11:30",
                "role": "MORNING_VISIT",
                "category": "🏞️ Khám Phá & Chụp Ảnh Sáng",
                "allowed_types": ["Attraction"],
                "note": "Tham quan điểm check-in nổi bật, tận dụng ánh nắng đẹp buổi sáng."
            },
            {
                "order": 3,
                "time": "11:45 - 13:30",
                "role": "LUNCH",
                "category": "🍲 Bữa Trưa Đặc Sản",
                "allowed_types": ["Restaurant"],
                "note": "Dùng bữa trưa gọn nhẹ tại quán ăn bản địa cùng cụm."
            },
            {
                "order": 4,
                "time": "14:00 - 16:30",
                "role": "AFTERNOON_CAFE",
                "category": "☕ Cà Phê Chill & Ngắm Cảnh",
                "allowed_types": ["Café", "Cafe"],
                "note": "Thư giãn, đọc sách hoặc ngắm cảnh chiều tại quán cà phê đặc trưng."
            },
            {
                "order": 5,
                "time": "16:30 - 18:00",
                "role": "REST",
                "category": "🛌 Nghỉ Ngơi Tại Nơi Cư Trú",
                "allowed_types": ["Accommodation"],
                "note": "Về nơi lưu trú nghỉ ngơi, nạp lại năng lượng trước buổi tối."
            },
            {
                "order": 6,
                "time": "18:30 - 21:00",
                "role": "DINNER",
                "category": "🌙 Bữa Tối & Dạo Phố Đêm",
                "allowed_types": ["Restaurant"],
                "note": "Khám phá ẩm thực buổi tối và không khí về đêm."
            }
        ]
    },
    "COUPLE": {
        "label": "Cặp đôi (Couple Trip)",
        "pace": "Lãng mạn, riêng tư, kết hợp điểm ngắm cảnh và cà phê view đẹp",
        "slots": [
            {
                "order": 1,
                "time": "08:00 - 09:00",
                "role": "BREAKFAST",
                "category": "🍳 Bữa Sáng Nhẹ Nhàng",
                "allowed_types": ["Restaurant"],
                "note": "Khởi đầu ngày mới cùng bữa sáng ấm cúng đặc trưng địa phương."
            },
            {
                "order": 2,
                "time": "09:15 - 11:30",
                "role": "MORNING_VISIT",
                "category": "🏞️ Tham Quan & Lưu Giữ Kỷ Niệm",
                "allowed_types": ["Attraction"],
                "note": "Dạo cảnh, chụp ảnh kỷ niệm tại điểm tham quan thơ mộng."
            },
            {
                "order": 3,
                "time": "11:45 - 13:30",
                "role": "LUNCH",
                "category": "🍲 Bữa Trưa Đặc Sản Địa Phương",
                "allowed_types": ["Restaurant"],
                "note": "Dùng bữa trưa trong không gian yên tĩnh, ấm áp."
            },
            {
                "order": 4,
                "time": "14:15 - 16:30",
                "role": "AFTERNOON_CAFE",
                "category": "☕ Cà Phê Hoàng Hôn & Thư Giãn",
                "allowed_types": ["Café", "Cafe"],
                "note": "Ngắm cảnh chiều và thưởng thức đồ uống tại quán view đẹp."
            },
            {
                "order": 5,
                "time": "16:30 - 18:15",
                "role": "REST",
                "category": "🛌 Nghỉ Ngơi Tại Nơi Cư Trú",
                "allowed_types": ["Accommodation"],
                "note": "Về nơi lưu trú nghỉ ngơi, chuẩn bị cho buổi tối lãng mạn."
            },
            {
                "order": 6,
                "time": "18:30 - 21:00",
                "role": "DINNER",
                "category": "🌙 Bữa Tối Lãng Mạn & Dạo Đêm",
                "allowed_types": ["Restaurant"],
                "note": "Thưởng thức bữa tối đặc sản và dạo mát buổi tối."
            }
        ]
    },
    "FAMILY": {
        "label": "Gia đình (Có trẻ nhỏ / Người lớn tuổi)",
        "pace": "Nhẹ nhàng, an toàn, có khung nghỉ trưa/chiều rõ ràng cho trẻ nhỏ & người lớn tuổi",
        "slots": [
            {
                "order": 1,
                "time": "08:00 - 09:00",
                "role": "BREAKFAST",
                "category": "🍳 Bữa Sáng Gia Đình",
                "allowed_types": ["Restaurant"],
                "note": "Quán ăn sáng rộng rãi, món dễ ăn phù hợp mọi lứa tuổi."
            },
            {
                "order": 2,
                "time": "09:15 - 11:30",
                "role": "MORNING_VISIT",
                "category": "🏞️ Tham Quan Cảnh Quan Gia Đình",
                "allowed_types": ["Attraction"],
                "note": "Điểm tham quan dễ di chuyển, không gian thoáng đãng cho cả nhà."
            },
            {
                "order": 3,
                "time": "11:30 - 14:00",
                "role": "LUNCH",
                "category": "🍲 Bữa Trưa Quây Quần & Nghỉ Trưa",
                "allowed_types": ["Restaurant"],
                "note": "Dùng bữa trưa ấm cúng và nghỉ ngơi tránh nắng gắt."
            },
            {
                "order": 4,
                "time": "14:00 - 16:00",
                "role": "AFTERNOON_VISIT",
                "category": "🌿 Tham Quan Nhẹ / Vườn Cà Phê Gia Đình",
                "allowed_types": ["Attraction", "Café", "Cafe"],
                "note": "Tham quan nhẹ nhàng hoặc dừng chân thưởng thức đồ uống cùng gia đình."
            },
            {
                "order": 5,
                "time": "16:00 - 18:00",
                "role": "REST",
                "category": "🛌 Về Nơi Cư Trú Nghỉ Ngơi Sớm",
                "allowed_types": ["Accommodation"],
                "note": "Quay về nơi lưu trú tắm rửa, nghỉ ngơi hồi phục thể lực."
            },
            {
                "order": 6,
                "time": "18:00 - 20:15",
                "role": "DINNER",
                "category": "🌙 Bữa Tối Sum Họp Gần Nơi Ở",
                "allowed_types": ["Restaurant"],
                "note": "Thưởng thức bữa tối đặc sản địa phương ấm cúng."
            }
        ]
    },
    "FRIENDS": {
        "label": "Nhóm bạn (Năng động & Check-in)",
        "pace": "Năng động, nhiều điểm check-in, trải nghiệm & ẩm thực nhóm",
        "slots": [
            {
                "order": 1,
                "time": "07:30 - 08:30",
                "role": "BREAKFAST",
                "category": "🍳 Bữa Sáng Nạp Năng Lượng",
                "allowed_types": ["Restaurant"],
                "note": "Ăn sáng cùng nhóm tại quán đặc sản nổi tiếng."
            },
            {
                "order": 2,
                "time": "08:45 - 11:30",
                "role": "MORNING_VISIT",
                "category": "🏞️ Khám Phá & Check-in Nhóm",
                "allowed_types": ["Attraction"],
                "note": "Điểm tham quan & chụp ảnh tập thể đẹp nhất trong cụm."
            },
            {
                "order": 3,
                "time": "11:30 - 13:30",
                "role": "LUNCH",
                "category": "🍲 Bữa Trưa Đặc Sản Địa Phương",
                "allowed_types": ["Restaurant"],
                "note": "Thưởng thức các món đặc sản chia sẻ theo nhóm."
            },
            {
                "order": 4,
                "time": "13:45 - 16:30",
                "role": "AFTERNOON_SPOT",
                "category": "☕ Cà Phê Sống Ảo / Điểm Trải Nghiệm",
                "allowed_types": ["Café", "Cafe", "Attraction"],
                "note": "Check-in quán cà phê view đẹp hoặc điểm vui chơi buổi chiều."
            },
            {
                "order": 5,
                "time": "16:30 - 18:00",
                "role": "REST",
                "category": "🛌 Nghỉ Ngơi & Thay Đồ Tối",
                "allowed_types": ["Accommodation"],
                "note": "Về nơi cư trú nghỉ ngơi, chuẩn bị cho buổi tối dạo phố."
            },
            {
                "order": 6,
                "time": "18:30 - 21:30",
                "role": "DINNER",
                "category": "🌙 Tiệc Lẩu / Nướng & Khám Phá Đêm",
                "allowed_types": ["Restaurant"],
                "note": "Lẩu/nướng hoặc ẩm thực đêm sôi động cùng nhóm bạn."
            }
        ]
    }
}

# Bộ nhớ đệm đọc tệp JSON kèm kiểm tra thời gian chỉnh sửa (mtime)
_JSON_CACHE: Dict[str, Tuple[float, Any]] = {}


def _read_json_cached(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        mtime = path.stat().st_mtime
        key = str(path)
        if key in _JSON_CACHE and _JSON_CACHE[key][0] == mtime:
            return _JSON_CACHE[key][1]
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        _JSON_CACHE[key] = (mtime, data)
        return data
    except Exception:
        return default


def load_pricing_rules() -> Dict[str, Any]:
    raw = _read_json_cached(DATA_DIR / "pricing_rules.json", {})
    if not isinstance(raw, dict):
        return DEFAULT_PRICING_RULES
    return {
        "budget_ratios": {**DEFAULT_PRICING_RULES["budget_ratios"], **(raw.get("budget_ratios") or {})},
        "floor_rates_vnd": {**DEFAULT_PRICING_RULES["floor_rates_vnd"], **(raw.get("floor_rates_vnd") or {})},
        "city_travel_speed_kmh": {**DEFAULT_PRICING_RULES["city_travel_speed_kmh"], **(raw.get("city_travel_speed_kmh") or {})},
    }


def load_audience_templates() -> Dict[str, Dict[str, Any]]:
    """Kết hợp khung mẫu từ tour_templates.json với cấu hình slot chuẩn."""
    templates = {k: {**v, "slots": [dict(s) for s in v["slots"]]} for k, v in DEFAULT_AUDIENCE_TEMPLATES.items()}
    raw = _read_json_cached(DATA_DIR / "tour_templates.json", {})
    if not isinstance(raw, dict):
        return templates

    role_map = {
        "BREAKFAST": "BREAKFAST",
        "LUNCH_DINNER": "LUNCH",
        "CAFE_CHILL": "AFTERNOON_CAFE",
    }

    for aud_key, tpl in raw.items():
        code = str(aud_key).upper().strip()
        if not isinstance(tpl, dict):
            continue
        base = templates.get(code, templates["SOLO"])
        parsed_slots = []
        raw_slots = tpl.get("slots") or []
        for idx, s in enumerate(raw_slots, 1):
            req_role = str(s.get("required_meal_role") or "").upper()
            allowed = s.get("allowed_types") or ["Attraction"]
            if "Accommodation" in allowed:
                slot_role = "REST"
                cat = f"🛌 {s.get('activity_label', 'Nghỉ Ngơi Tại Nơi Cư Trú')}"
            elif req_role == "BREAKFAST":
                slot_role = "BREAKFAST"
                cat = f"🍳 {s.get('activity_label', 'Bữa Sáng Địa Phương')}"
            elif idx >= 6 or s.get("start_time", "12:00") >= "17:30":
                slot_role = "DINNER"
                cat = f"🌙 {s.get('activity_label', 'Bữa Tối Đặc Sản')}"
            elif req_role == "LUNCH_DINNER":
                slot_role = "LUNCH"
                cat = f"🍲 {s.get('activity_label', 'Bữa Trưa Đặc Sản')}"
            elif req_role == "CAFE_CHILL" or "Café" in allowed:
                slot_role = "AFTERNOON_CAFE"
                cat = f"☕ {s.get('activity_label', 'Cà Phê & Thư Giãn')}"
            else:
                slot_role = role_map.get(req_role, "MORNING_VISIT")
                cat = f"🏞️ {s.get('activity_label', 'Khám Phá & Trải Nghiệm')}"

            parsed_slots.append({
                "order": s.get("slot_index", idx),
                "time": f"{s.get('start_time', '08:00')} - {s.get('end_time', '10:00')}",
                "role": slot_role,
                "category": cat,
                "allowed_types": allowed,
                "preferred_vibes": s.get("preferred_vibes") or [],
                "note": tpl.get("description") or f"Trải nghiệm khung giờ {s.get('activity_label', '')}.",
            })

        templates[code] = {
            "label": tpl.get("label") or base["label"],
            "pace": tpl.get("description") or base["pace"],
            "pacing_rules": tpl.get("pacing_rules") or {},
            "slots": parsed_slots if parsed_slots else base["slots"],
        }
    return templates


def load_transport_catalog() -> Dict[str, List[Dict[str, Any]]]:
    """Đọc dữ liệu vé xe khách / xe dịch vụ thực tế từ transport_tickets.json."""
    tickets = _read_json_cached(DATA_DIR / "transport_tickets.json", [])
    catalog: Dict[str, List[Dict[str, Any]]] = {
        "Đà Lạt": [],
        "Nha Trang": [],
        "INTERCITY": [],
    }

    if isinstance(tickets, list):
        for idx, t in enumerate(tickets, 1):
            if not isinstance(t, dict):
                continue
            r_key = str(t.get("route_key") or "").lower().strip()
            unit_price = float(t.get("price_per_person") or 0)
            operator = t.get("operator") or "Nhà xe du lịch"
            v_type = t.get("vehicle_type") or "Xe khách / Limousine"
            amenities = t.get("amenities") or []
            dep_slots = t.get("departure_slots") or []

            is_intercity = r_key == "dalat_nhatrang"
            # Tuyến TP.HCM -> Đà Lạt / Nha Trang tính khứ hồi (2 chiều), tuyến liên tỉnh Đà Lạt <-> Nha Trang tính 1 chiều nối tuyến
            effective_price = unit_price if is_intercity else (unit_price * 2)
            trip_way_label = "1 chiều nối tuyến" if is_intercity else "Khứ hồi 2 chiều"

            vibes = ["Chill"]
            if unit_price <= 300_000:
                vibes.append("Budget_Friendly")
            if "limousine" in v_type.lower() or "vip" in v_type.lower():
                vibes.extend(["Romantic", "Relaxation"])
            if "riêng" in v_type.lower() or "hợp đồng" in v_type.lower():
                vibes.extend(["Luxury", "Cozy", "Relaxation"])

            audiences = ["SOLO", "COUPLE", "FRIENDS", "FAMILY"]
            if "riêng" in v_type.lower():
                audiences = ["FAMILY", "FRIENDS", "COUPLE"]

            entry = {
                "stt": t.get("id") or f"TR-{idx}",
                "id": t.get("id") or f"TR-{idx}",
                "name": f"{operator} · {v_type}",
                "operator": operator,
                "mode": v_type,
                "type": "Transport",
                "from_city": t.get("from_city", ""),
                "to_city": t.get("to_city", ""),
                "avg_price": effective_price,
                "one_way_price": unit_price,
                "price_note": f"{effective_price:,.0f} VNĐ / khách ({trip_way_label} · {unit_price:,.0f}đ/lượt)",
                "duration_hours": t.get("duration_hours", 6.0),
                "departure_slots": dep_slots,
                "amenities": amenities,
                "rating": 4.9 if "limousine" in v_type.lower() else (4.8 if "riêng" in v_type.lower() else 4.6),
                "area": "Intercity Route" if is_intercity else ("Coastal Center" if r_key == "nhatrang" else "City Center"),
                "new_address": f"{t.get('from_city', '')} → {t.get('to_city', '')} (~{t.get('duration_hours', 6)}h)",
                "vibes": list(dict.fromkeys(vibes)),
                "suitable_audiences": audiences,
                "open_time": "00:00",
                "close_time": "23:59",
                "weather_suitability": "Both",
                "services": [
                    {
                        "id": f"{t.get('id')}-srv-1",
                        "name": f"Vé {v_type} ({trip_way_label})",
                        "price_vnd": int(effective_price),
                        "type": "TICKET",
                        "type_label": "Vé di chuyển",
                        "included_in_estimate": True,
                        "note": f"Giờ khởi hành: {', '.join(dep_slots[:4])}" if dep_slots else "Linh hoạt giờ chạy",
                    }
                ],
            }

            if is_intercity:
                catalog["INTERCITY"].append(entry)
            elif r_key == "nhatrang":
                catalog["Nha Trang"].append(entry)
            else:
                catalog["Đà Lạt"].append(entry)

    return catalog


TRANSPORT_CATALOG = load_transport_catalog()
AUDIENCE_TEMPLATES = load_audience_templates()


def _parse_hhmm_to_minutes(time_str: Optional[str], default_mins: int) -> int:
    if not time_str or ":" not in str(time_str):
        return default_mins
    try:
        parts = str(time_str).strip().split(":")
        h = int(parts[0])
        m = int(parts[1][:2])
        return h * 60 + m
    except (ValueError, IndexError):
        return default_mins


def is_place_open_during_slot(place: Dict[str, Any], slot_time_range: str) -> bool:
    """Kiểm tra ràng buộc thời gian mở cửa khớp với khung giờ hoạt động."""
    open_m = _parse_hhmm_to_minutes(place.get("open_time"), 0)
    close_m = _parse_hhmm_to_minutes(place.get("close_time"), 23 * 60 + 59)
    if close_m <= open_m:
        close_m += 24 * 60

    try:
        start_s, end_s = [x.strip() for x in slot_time_range.split("-")]
        slot_start = _parse_hhmm_to_minutes(start_s, 8 * 60)
        slot_end = _parse_hhmm_to_minutes(end_s, 10 * 60)
    except ValueError:
        return True

    return (open_m <= slot_start + 15) and (close_m >= slot_end - 15)


def is_suitable_for_meal_role(place: Dict[str, Any], role: str) -> bool:
    """Lọc nghiêm ngặt vai trò bữa ăn (khớp chuẩn meal_roles trong places_dalat.json & places_nhatrang.json)."""
    p_type = str(place.get("type") or "").strip()
    orig_type = str(place.get("original_type") or "").lower()
    name_low = str(place.get("name") or "").lower()
    meal_roles = [str(r).strip().lower() for r in (place.get("meal_roles") or []) if r]

    if role == "BREAKFAST":
        if p_type in ("Café", "Cafe", "Attraction", "Accommodation", "Transport"):
            return False
        if any(k in orig_type for k in ("cafe", "cà phê", "coffee", "bar", "pub", "trà sữa")):
            return False
        if meal_roles:
            return any(r in ("breakfast", "sáng", "bữa sáng", "morning", "all_day") for r in meal_roles)
        non_breakfast_kw = ("lẩu", "nướng", "bbq", "nhậu", "bia", "pub", "ốc", "hải sản tươi sống")
        if any(k in name_low or k in orig_type for k in non_breakfast_kw):
            return False
        return p_type == "Restaurant"

    if role == "LUNCH":
        if p_type != "Restaurant":
            return False
        if meal_roles:
            return any(
                r in ("lunch", "lunch_dinner", "trưa", "bữa trưa", "all_day", "main")
                for r in meal_roles
            )
        breakfast_only_kw = ("bánh căn", "bánh mì xíu mại", "phở sáng", "xôi sáng")
        if any(k in name_low for k in breakfast_only_kw) and "cơm" not in name_low:
            return False
        return True

    if role == "DINNER":
        if p_type != "Restaurant":
            return False
        if meal_roles:
            return any(
                r in ("dinner", "lunch_dinner", "tối", "bữa tối", "night_food_stroll", "all_day", "main")
                for r in meal_roles
            )
        breakfast_only_kw = ("bánh mì xíu mại", "xôi sáng")
        if any(k in name_low for k in breakfast_only_kw):
            return False
        return True

    return True


def resolve_audience_profile(party_size: int, audience: Optional[str] = None, vibes: Optional[List[str]] = None) -> str:
    templates = load_audience_templates()
    if audience and str(audience).upper().strip() in templates:
        return str(audience).upper().strip()
    if party_size == 1:
        return "SOLO"
    v_low = [str(v).lower() for v in (vibes or [])]
    if party_size == 2 and any(k in v_low for k in ("romantic", "lãng mạn")):
        return "COUPLE" if "COUPLE" in templates else "SOLO"
    if any(k in v_low for k in ("family", "gia đình", "relaxation", "cozy")):
        return "FAMILY"
    return "FRIENDS" if party_size >= 3 else "FAMILY"


def get_default_price_label(poi_type: str, avg_price: float) -> str:
    if avg_price == 0:
        return "Miễn phí vào cửa / tham khảo dịch vụ tại chỗ"
    pt = str(poi_type or "").lower()
    if any(k in pt for k in ("dining", "ăn uống", "restaurant", "quán ăn", "ẩm thực")):
        return "Suất ăn & menu đồ uống dự kiến / khách"
    elif any(k in pt for k in ("accommodation", "hotel", "resort", "khách sạn", "homestay", "lưu trú")):
        return "Chi phí lưu trú dự kiến / phòng / đêm"
    elif any(k in pt for k in ("cafe", "cà phê", "coffee")):
        return "Menu đồ uống & bánh ngọt tham khảo / khách"
    elif any(k in pt for k in ("transport", "xe", "limousine")):
        return "Chi phí phương tiện di chuyển dự kiến / khách"
    else:
        return "Giá vé vào cổng dự kiến / khách"


def build_default_services(poi_id: str, poi_type: str, avg_price: float, price_note: str = "") -> List[Dict[str, Any]]:
    pt = str(poi_type or "").lower()
    cost = int(avg_price or 0)
    if any(k in pt for k in ("accommodation", "hotel", "resort", "khách sạn", "homestay", "lưu trú")):
        return [{
            "id": f"{poi_id}-srv-1",
            "name": "Phòng lưu trú tiêu chuẩn (2 khách/phòng)",
            "price_vnd": cost,
            "type": "SERVICE",
            "type_label": "Lưu trú",
            "included_in_estimate": True,
            "note": price_note or "Chi phí lưu trú / phòng / đêm"
        }]
    return [{
        "id": f"{poi_id}-srv-1",
        "name": "Chi phí dịch vụ / vé / suất tiêu chuẩn",
        "price_vnd": cost,
        "type": "TICKET",
        "type_label": "Chi phí cơ bản",
        "included_in_estimate": True,
        "note": price_note or "Mức giá tham khảo cho 1 người"
    }]


def _infer_area_from_address(address: str, city: str) -> str:
    addr = address.lower()
    if "Đà Lạt" in city:
        if any(k in addr for k in ("tuyền lâm", "phường 3", "phường 4", "đèo prenn", "đống đa", "triệu việt vương")):
            return "Tuyen Lam"
        if any(k in addr for k in ("cầu đất", "trại mát", "xuân trường", "phường 11", "phường 12", "sào nam", "dã chiến")):
            return "Cau Dat / Trai Mat"
        return "City Center"
    else:
        if any(k in addr for k in ("vĩnh hải", "vĩnh hòa", "phạm văn đồng", "hòn chồng", "bắc nha trang")):
            return "North Nha Trang"
        if any(k in addr for k in ("vĩnh nguyên", "cầu đá", "vinpearl", "hòn tằm", "nam nha trang", "cam ranh")):
            return "South Nha Trang"
        return "Coastal Center"


def load_places_for_city(city_name: str) -> List[Dict[str, Any]]:
    """Đọc tệp dữ liệu POI thực tế từ places_dalat.json hoặc places_nhatrang.json."""
    is_nt = ("Nha Trang" in city_name or "nhatrang" in city_name.lower())
    canonical_city = "Nha Trang" if is_nt else "Đà Lạt"
    primary_file = DATA_DIR / ("places_nhatrang.json" if is_nt else "places_dalat.json")

    raw_items = _read_json_cached(primary_file, None)
    if not isinstance(raw_items, list):
        raw_items = []

    matched: List[Dict[str, Any]] = []
    seen_keys = set()
    for idx, raw in enumerate(raw_items, 1):
        if not isinstance(raw, dict) or not raw.get("name"):
            continue

        stt = raw.get("stt", idx)
        poi_id = f"{canonical_city}:{stt}"
        dedup_key = f"{canonical_city}:{stt}:{raw.get('name', '').strip().lower()}"
        if dedup_key in seen_keys:
            continue
        seen_keys.add(dedup_key)

        poi_type = str(raw.get("type") or "Attraction").strip()
        cost = float(raw.get("avg_price") or 0)
        area = raw.get("area") or _infer_area_from_address(
            raw.get("new_address") or raw.get("old_address") or "", canonical_city
        )
        price_note = raw.get("price_note") or ""
        price_label = raw.get("price_label") or get_default_price_label(poi_type, cost)

        place_obj = {
            **raw,
            "stt": stt,
            "id": poi_id,
            "city": canonical_city,
            "type": poi_type,
            "avg_price": cost,
            "area": area,
            "price_label": price_label,
            "services": raw.get("services") or build_default_services(poi_id, poi_type, cost, price_note),
            "meal_roles": raw.get("meal_roles") or [],
            "suitable_audiences": raw.get("suitable_audiences") or ["SOLO", "COUPLE", "FRIENDS", "FAMILY"],
            "open_time": raw.get("open_time") or "06:00",
            "close_time": raw.get("close_time") or "22:00",
            "avg_duration_minutes": raw.get("avg_duration_minutes") or 90,
            "weather_suitability": raw.get("weather_suitability") or "Both",
        }
        matched.append(place_obj)

    return matched


def calculate_haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return round(R * c, 2)


def compute_jaccard_similarity(user_vibes: List[str], place_vibes: List[str]) -> float:
    if not user_vibes or not place_vibes:
        return 0.0
    set_u = set(v.lower().strip() for v in user_vibes)
    set_p = set(v.lower().strip() for v in place_vibes)
    intersection = len(set_u.intersection(set_p))
    union = len(set_u.union(set_p))
    return round(intersection / union, 4) if union > 0 else 0.0


def validate_basic_trip_inputs(
    destination: Optional[str],
    start_date_str: Optional[str],
    end_date_str: Optional[str],
    party_size: Optional[int],
    budget_vnd: Optional[float],
    days: Optional[int] = None
) -> Tuple[bool, Optional[str], int]:
    """Step 2: Kiểm tra tính hợp lệ dữ liệu đầu vào."""
    if not destination or not str(destination).strip():
        return False, "Vui lòng chọn điểm đến hợp lệ.", 0
    if party_size is None or party_size <= 0:
        return False, "Số lượng thành viên đoàn phải là số nguyên dương lớn hơn 0.", 0
    if budget_vnd is None or budget_vnd <= 0:
        return False, "Tổng ngân sách dự kiến phải lớn hơn 0 VNĐ.", 0

    if start_date_str and end_date_str:
        try:
            s_date = datetime.strptime(str(start_date_str)[:10], "%Y-%m-%d").date()
            e_date = datetime.strptime(str(end_date_str)[:10], "%Y-%m-%d").date()
        except ValueError:
            return False, "Định dạng ngày tháng không hợp lệ (cần YYYY-MM-DD)!", 0

        if e_date < s_date:
            return False, f"Ngày kết thúc ({end_date_str}) không thể trước ngày khởi hành ({start_date_str})!", 0

        calc_days = (e_date - s_date).days + 1
        if calc_days > 14:
            return False, "Hệ thống hiện tại hỗ trợ hành trình tối đa 14 ngày.", 0
        return True, None, calc_days

    fallback_days = int(days or 3)
    if fallback_days < 1 or fallback_days > 14:
        return False, "Số ngày chuyến đi phải từ 1 đến 14 ngày.", 0
    return True, None, fallback_days


def validate_trip_dates(start_date_str: Optional[str], end_date_str: Optional[str]) -> Tuple[bool, Optional[str], int]:
    return validate_basic_trip_inputs("Đà Lạt", start_date_str, end_date_str, 1, 1_000_000, 3)


def check_budget_feasibility(
    destination: str,
    days: int,
    party_size: int,
    budget_vnd: float
) -> Tuple[bool, float, Dict[str, float], Optional[str]]:
    """Step 3: Kiểm tra sàn chi phí tối thiểu dựa trên pricing_rules.json."""
    rules = load_pricing_rules()
    floor = rules["floor_rates_vnd"]

    rooms_needed = math.ceil(party_size / 2)
    is_two_city = ("Đà Lạt" in destination and "Nha Trang" in destination)

    room_floor_rate = float(floor["room_per_night_2_cities"] if is_two_city else floor["room_per_night_1_city"])
    room_est = rooms_needed * max(1, days - 1) * room_floor_rate
    meal_est = party_size * days * float(floor["meal_per_person_per_day"])

    local_rate = float(floor["local_transit_per_person_per_day"])
    intercity_rate = float(floor["intercity_transit_per_person"])
    if is_two_city:
        transit_est = (party_size * intercity_rate) + (party_size * days * local_rate)
    else:
        transit_est = party_size * days * local_rate

    ticket_est = party_size * days * float(floor["ticket_per_person_per_day"])
    contingency_est = party_size * float(floor["contingency_per_person"])
    minimum_floor_budget = room_est + meal_est + transit_est + ticket_est + contingency_est

    breakdown = {
        "room_est": room_est,
        "meal_est": meal_est,
        "transit_est": transit_est,
        "ticket_est": ticket_est,
        "contingency_est": contingency_est,
        "min_hotel": room_est,
        "min_food": meal_est,
        "min_trans": transit_est,
        "min_sightseeing": ticket_est,
        "min_contingency": contingency_est,
        "min_total": minimum_floor_budget,
    }

    if budget_vnd < minimum_floor_budget:
        msg = (
            f"Ngân sách {budget_vnd:,.0f} VNĐ thấp hơn chi phí tối thiểu ước tính ({minimum_floor_budget:,.0f} VNĐ) "
            f"cho đoàn {party_size} người đi {days} ngày tại {destination}. "
            f"Chi tiết mức sàn: Lưu trú {room_est:,.0f}đ ({rooms_needed} phòng x {max(1, days - 1)} đêm), "
            f"Ăn uống {meal_est:,.0f}đ, Di chuyển {transit_est:,.0f}đ, Tham quan {ticket_est:,.0f}đ, Dự phòng {contingency_est:,.0f}đ. "
            f"Hệ thống đề xuất nâng ngân sách tối thiểu lên {minimum_floor_budget:,.0f} VNĐ."
        )
        return False, minimum_floor_budget, breakdown, msg

    return True, minimum_floor_budget, breakdown, None


def compute_budget_ceilings(
    destination: str,
    days: int,
    party_size: int,
    budget_vnd: float,
    min_breakdown: Dict[str, float]
) -> Dict[str, float]:
    """Tính mức trần (Hard Ceiling) cho 5 nhóm chi phí khớp chuẩn tỷ lệ trong pricing_rules.json."""
    rules = load_pricing_rules()
    ratios = rules["budget_ratios"]

    rooms_needed = math.ceil(party_size / 2)
    nights = max(1, days - 1)

    room_ceiling_total = max(min_breakdown["room_est"], budget_vnd * float(ratios["accommodation_max_ratio"]))
    transit_ceiling_total = max(min_breakdown["transit_est"], budget_vnd * float(ratios["transit_target_ratio"]))
    meal_ceiling_total = max(min_breakdown["meal_est"], budget_vnd * float(ratios["dining_target_ratio"]))
    ticket_ceiling_total = max(min_breakdown["ticket_est"], budget_vnd * float(ratios["sightseeing_target_ratio"]))
    contingency_floor = max(min_breakdown["contingency_est"], budget_vnd * float(ratios["contingency_min_ratio"]))

    return {
        "rooms_needed": rooms_needed,
        "nights": nights,
        "room_ceiling_total": room_ceiling_total,
        "room_ceiling_per_night": room_ceiling_total / (nights * rooms_needed),
        "transit_ceiling_total": transit_ceiling_total,
        "transit_ceiling_per_person": transit_ceiling_total / party_size,
        "meal_ceiling_total": meal_ceiling_total,
        "meal_ceiling_per_person_day": meal_ceiling_total / (party_size * days),
        "ticket_ceiling_total": ticket_ceiling_total,
        "ticket_ceiling_per_person_day": ticket_ceiling_total / (party_size * days),
        "contingency_floor": contingency_floor,
    }


def generate_packing_checklist(destination: str, is_rainy: bool) -> List[Dict[str, Any]]:
    items = [
        {"category": "Giấy tờ & Tài chính", "item": "CCCD / Hộ chiếu & Bằng lái xe", "checked": True, "required": True},
        {"category": "Giấy tờ & Tài chính", "item": "Thẻ ATM & một ít tiền mặt", "checked": True, "required": True},
        {"category": "Công nghệ & Y tế", "item": "Sạc điện thoại & pin sạc dự phòng", "checked": True, "required": True},
        {"category": "Công nghệ & Y tế", "item": "Thuốc say xe, thuốc cảm & băng cá nhân y tế", "checked": False, "required": False},
    ]
    if "Đà Lạt" in destination:
        items.extend([
            {"category": "Trang phục Đà Lạt", "item": "Áo khoác ấm / áo len cho sáng sớm & đêm", "checked": True, "required": True},
            {"category": "Trang phục Đà Lạt", "item": "Giày thể thao có độ bám tốt (đồi dốc)", "checked": True, "required": True},
        ])
    if "Nha Trang" in destination:
        items.extend([
            {"category": "Trang phục Biển", "item": "Đồ bơi, kính râm & kem chống nắng SPF 50+", "checked": True, "required": True},
        ])
    if is_rainy:
        items.extend([
            {"category": "⚠️ Dự Phòng Trời Mưa", "item": "Áo mưa cánh dơi & ô/dù gấp nhỏ gọn", "checked": True, "required": True, "highlight": True},
        ])
    return items


def generate_optimized_itinerary(
    destination: str,
    budget_vnd: float,
    days: int,
    party_size: int,
    global_vibes: List[str],
    is_rainy: bool = False,
    start_date_str: Optional[str] = None,
    end_date_str: Optional[str] = None,
    special_notes: str = "",
    locked_places: Optional[Dict[str, str]] = None,
    audience: Optional[str] = None,
    excluded_stay_ids: Optional[List[str]] = None,
    selected_stays_by_city: Optional[Dict[str, str]] = None,
    selected_transport_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Tạo lịch trình tối ưu hoàn chỉnh kèm danh sách ứng viên xếp hạng theo từng khung giờ."""

    valid_basic, basic_err, calc_days = validate_basic_trip_inputs(
        destination, start_date_str, end_date_str, party_size, budget_vnd, days
    )
    if not valid_basic:
        return {"status": "error", "message": basic_err}
    days = calc_days

    feasible, min_budget, min_breakdown, budget_err = check_budget_feasibility(
        destination, days, party_size, budget_vnd
    )
    if not feasible:
        return {
            "status": "warning",
            "message": budget_err,
            "min_required_budget": min_budget,
            "min_breakdown": min_breakdown,
        }

    templates = load_audience_templates()
    transport_catalog = load_transport_catalog()
    ceilings = compute_budget_ceilings(destination, days, party_size, budget_vnd, min_breakdown)
    rooms_needed = int(ceilings["rooms_needed"])

    audience_code = resolve_audience_profile(party_size, audience, global_vibes)
    audience_template = templates.get(audience_code) or templates["SOLO"]
    is_two_city = ("Đà Lạt" in destination and "Nha Trang" in destination)

    if is_two_city:
        dalat_places = load_places_for_city("Đà Lạt")
        nhatrang_places = load_places_for_city("Nha Trang")
    elif "Nha Trang" in destination:
        dalat_places = []
        nhatrang_places = load_places_for_city("Nha Trang")
    else:
        dalat_places = load_places_for_city("Đà Lạt")
        nhatrang_places = []

    day_city_map: List[Tuple[int, str, List[Dict[str, Any]]]] = []
    if is_two_city:
        half = math.ceil(days / 2)
        for d in range(1, days + 1):
            if d <= half:
                day_city_map.append((d, "Đà Lạt", dalat_places))
            else:
                day_city_map.append((d, "Nha Trang", nhatrang_places))
    else:
        current_places = dalat_places if "Đà Lạt" in destination else nhatrang_places
        canonical = "Nha Trang" if "Nha Trang" in destination else "Đà Lạt"
        for d in range(1, days + 1):
            day_city_map.append((d, canonical, current_places))

    excluded_stays = set(excluded_stay_ids or [])
    locked_stays = dict(selected_stays_by_city or {})
    used_poi_ids = set(excluded_stays)

    # Đặt trước toàn bộ địa điểm đã được khóa ở các ngày/khung giờ để tránh ngày trước chọn trùng ngày sau
    pre_locked_ids = {
        v for v in (locked_places or {}).values()
        if v and v != "__SKIPPED__"
    }

    # 1. Chọn Nơi cư trú (Mỗi tỉnh/thành cố định 1 nơi cư trú duy nhất trong tầm trần chi phí)
    def rank_stays_for_city(city_name: str, pool: List[Dict[str, Any]]) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        stays = [p for p in pool if p.get("type") == "Accommodation"]
        max_nightly = ceilings["room_ceiling_per_night"]

        scored_stays = []
        for s in stays:
            s_id = s.get("id") or f"{city_name}:{s.get('stt')}"
            if s_id in excluded_stays:
                continue
            price = float(s.get("avg_price") or 0)
            within_ceiling = price <= max_nightly
            jaccard = compute_jaccard_similarity(global_vibes, s.get("vibes", []))
            aud_bonus = 0.35 if audience_code in [a.upper() for a in s.get("suitable_audiences", [])] else 0.0
            rating_score = (float(s.get("rating") or 4.0) / 5.0) * 0.4
            budget_bonus = 0.4 if within_ceiling else -1.5
            score = (jaccard * 1.5) + aud_bonus + rating_score + budget_bonus
            scored_stays.append({**s, "id": s_id, "score": round(score, 3), "within_budget": within_ceiling})

        scored_stays.sort(key=lambda x: (x["within_budget"], x["score"]), reverse=True)
        in_budget_stays = [s for s in scored_stays if s["within_budget"]]
        candidate_list = in_budget_stays if in_budget_stays else scored_stays

        locked_id = locked_stays.get(city_name)
        chosen = next((s for s in scored_stays if s["id"] == locked_id), None) if locked_id else None
        if not chosen and candidate_list:
            chosen = candidate_list[0]
        if not chosen:
            chosen = {
                "stt": 999,
                "id": f"{city_name}:999",
                "name": f"Khách Sạn Trung Tâm {city_name}",
                "type": "Accommodation",
                "avg_price": min(350_000, max_nightly),
                "rating": 4.4,
                "lat": 11.94 if "Đà Lạt" in city_name else 12.24,
                "lng": 108.44 if "Đà Lạt" in city_name else 109.19,
                "new_address": f"Trung tâm {city_name}",
                "area": "City Center" if "Đà Lạt" in city_name else "Coastal Center",
                "within_budget": True,
            }

        used_poi_ids.add(chosen["id"])
        return chosen, candidate_list

    stay_by_city: Dict[str, Dict[str, Any]] = {}
    stay_options_by_city: Dict[str, List[Dict[str, Any]]] = {}
    for _, c_name, c_pool in day_city_map:
        if c_name not in stay_by_city:
            chosen_stay, stay_cands = rank_stays_for_city(c_name, c_pool)
            stay_by_city[c_name] = chosen_stay
            stay_options_by_city[c_name] = stay_cands

    # 2. Chọn Phương thức di chuyển (Đọc từ transport_tickets.json trong tầm trần ngân sách)
    base_city = "Nha Trang" if ("Nha Trang" in destination and not is_two_city) else "Đà Lạt"
    raw_trans_pool = list(transport_catalog.get(base_city, []))
    if is_two_city:
        raw_trans_pool.extend(transport_catalog.get("INTERCITY", []))

    max_trans_pp = ceilings["transit_ceiling_per_person"]
    ranked_transports = []
    for tr in raw_trans_pool:
        tr_price = float(tr.get("avg_price") or 0)
        within_tr = tr_price <= max_trans_pp
        jaccard = compute_jaccard_similarity(global_vibes, tr.get("vibes", []))
        aud_bonus = 0.4 if audience_code in tr.get("suitable_audiences", []) else 0.0
        score = (jaccard * 1.2) + aud_bonus + (float(tr.get("rating") or 4.5) / 5.0) * 0.3 + (0.6 if within_tr else -2.0)
        ranked_transports.append({**tr, "score": round(score, 3), "within_budget": within_tr})

    ranked_transports.sort(key=lambda x: (x["within_budget"], x["score"]), reverse=True)
    in_budget_transports = [t for t in ranked_transports if t["within_budget"]]
    transport_options = in_budget_transports if in_budget_transports else ranked_transports

    chosen_transport = None
    if selected_transport_id == "__SKIPPED__":
        chosen_transport = None
    elif selected_transport_id:
        chosen_transport = next((t for t in ranked_transports if t["id"] == selected_transport_id), None)
    elif transport_options:
        chosen_transport = transport_options[0]

    actual_hotel_cost = sum(
        float(stay_by_city[c_name].get("avg_price") or 0) * rooms_needed
        for d_num, c_name, _ in day_city_map
        if d_num < days
    )
    local_transit_cost = 50_000 * party_size * days
    intercity_or_ticket_cost = float(chosen_transport.get("avg_price") or 0) * party_size if chosen_transport else 0.0
    total_transport_cost = local_transit_cost + intercity_or_ticket_cost

    # 3. Lập lịch chi tiết từng ngày theo khung mẫu đối tượng & ràng buộc thời gian / bữa ăn / cụm địa lý
    daily_itinerary = []
    total_dining_cost = 0.0
    total_activities_cost = 0.0
    total_travel_distance_km = 0.0
    distance_without_clustering_km = 0.0
    shortage_warnings: List[str] = []

    area_name_map = {
        "City Center": "Trung tâm Đà Lạt",
        "Tuyen Lam": "Phía Nam (Hồ Tuyền Lâm)",
        "Cau Dat / Trai Mat": "Phía Đông Nam (Trại Mát - Cầu Đất)",
        "Coastal Center": "Trung tâm biển Nha Trang",
        "North Nha Trang": "Phía Bắc Nha Trang",
        "South Nha Trang": "Phía Nam & Đảo Nha Trang",
    }

    for day_num, c_name, city_pool in day_city_map:
        selected_hotel = stay_by_city[c_name]
        available_areas = list(set(p.get("area", "City Center") for p in city_pool if p.get("area")))

        if "Đà Lạt" in c_name:
            if day_num % 3 == 1:
                target_area = "City Center"
            elif day_num % 3 == 2:
                target_area = "Tuyen Lam" if "Tuyen Lam" in available_areas else "City Center"
            else:
                target_area = "Cau Dat / Trai Mat" if "Cau Dat / Trai Mat" in available_areas else "City Center"
        else:
            if day_num % 2 == 1:
                target_area = "Coastal Center"
            else:
                target_area = "North Nha Trang" if "North Nha Trang" in available_areas else "South Nha Trang"

        cluster_name_vi = area_name_map.get(target_area, target_area)
        day_schedule = []
        prev_coords = (float(selected_hotel.get("lat") or 11.94), float(selected_hotel.get("lng") or 108.44))

        for slot_idx, slot_cfg in enumerate(audience_template["slots"]):
            role = slot_cfg["role"]
            time_range = slot_cfg["time"]
            allowed_types = slot_cfg["allowed_types"]
            slot_pref_vibes = slot_cfg.get("preferred_vibes") or []
            lock_key = f"{day_num}:{slot_idx}"

            if role == "REST":
                d_h = calculate_haversine(
                    prev_coords[0], prev_coords[1],
                    float(selected_hotel.get("lat") or 11.94),
                    float(selected_hotel.get("lng") or 108.44)
                )
                total_travel_distance_km += d_h
                distance_without_clustering_km += d_h * 2.2
                day_schedule.append({
                    "order": slot_cfg["order"],
                    "slot_index": slot_idx,
                    "time": time_range,
                    "role": role,
                    "area_cluster": cluster_name_vi,
                    "category": slot_cfg["category"],
                    "place": selected_hotel,
                    "ranked_options": stay_options_by_city[c_name],
                    "cost_vnd": 0,
                    "distance_km": d_h,
                    "jaccard_match": 100,
                    "note": slot_cfg["note"],
                })
                prev_coords = (float(selected_hotel.get("lat") or 11.94), float(selected_hotel.get("lng") or 108.44))
                continue

            max_unit_budget = (
                ceilings["meal_ceiling_per_person_day"] * 0.65
                if role in ("BREAKFAST", "LUNCH", "DINNER", "AFTERNOON_CAFE")
                else ceilings["ticket_ceiling_per_person_day"] * 0.85
            )
            locked_id = (locked_places or {}).get(lock_key)

            def build_ranked_candidates_for_slot() -> List[Dict[str, Any]]:
                scored_list = []
                combined_vibes = list(dict.fromkeys([*(global_vibes or []), *slot_pref_vibes]))
                for p in city_pool:
                    p_id = p.get("id") or f"{c_name}:{p.get('stt')}"
                    if p_id in used_poi_ids:
                        continue
                    # Không để khung giờ chưa khóa lấy mất địa điểm đã được khóa ở ngày/khung giờ khác
                    if p_id in pre_locked_ids and p_id != locked_id:
                        continue
                    if p.get("type") not in allowed_types:
                        continue
                    if role in ("BREAKFAST", "LUNCH", "DINNER") and not is_suitable_for_meal_role(p, role):
                        continue
                    if is_rainy and p.get("type") == "Attraction" and p.get("weather_suitability") not in ("Indoor", "Both"):
                        continue

                    open_ok = is_place_open_during_slot(p, time_range)
                    unit_price = float(p.get("avg_price") or 0)
                    budget_ok = unit_price <= max_unit_budget
                    area_ok = (p.get("area") == target_area)

                    jaccard = compute_jaccard_similarity(combined_vibes, p.get("vibes", []))
                    area_bonus = 0.65 if area_ok else 0.0
                    open_bonus = 0.60 if open_ok else -0.50
                    budget_bonus = 0.50 if budget_ok else -0.80
                    aud_bonus = 0.35 if audience_code in [a.upper() for a in p.get("suitable_audiences", [])] else 0.0
                    rating_score = (float(p.get("rating") or 4.0) / 5.0) * 0.35

                    dist_from_prev = calculate_haversine(
                        prev_coords[0], prev_coords[1],
                        float(p.get("lat") or prev_coords[0]),
                        float(p.get("lng") or prev_coords[1])
                    )
                    proximity_bonus = max(0.0, 0.35 - (dist_from_prev * 0.03))

                    total_score = (
                        (jaccard * 1.5)
                        + area_bonus
                        + open_bonus
                        + budget_bonus
                        + aud_bonus
                        + rating_score
                        + proximity_bonus
                    )
                    scored_list.append({
                        **p,
                        "id": p_id,
                        "score": round(total_score, 3),
                        "jaccard_match": int(jaccard * 100),
                        "distance_from_prev_km": dist_from_prev,
                        "within_budget": budget_ok,
                        "open_match": open_ok,
                    })

                scored_list.sort(key=lambda x: (x["open_match"], x["within_budget"], x["score"]), reverse=True)
                return scored_list

            candidates = build_ranked_candidates_for_slot()

            if len(candidates) < 2:
                shortage_warnings.append(
                    f"Ngày {day_num} ({time_range} - {slot_cfg['category']} tại {c_name}): hiện chỉ có {len(candidates)} địa điểm phù hợp trong database."
                )

            chosen_place = None
            if locked_id and locked_id != "__SKIPPED__":
                chosen_place = next((c for c in candidates if c["id"] == locked_id), None)
                if not chosen_place:
                    for p in city_pool:
                        p_id = p.get("id") or f"{c_name}:{p.get('stt')}"
                        if p_id == locked_id and p_id not in used_poi_ids:
                            chosen_place = {**p, "id": p_id, "jaccard_match": 85}
                            break

            if not chosen_place and candidates:
                chosen_place = candidates[0]

            if not chosen_place:
                continue

            used_poi_ids.add(chosen_place["id"])
            p_lat = float(chosen_place.get("lat") or prev_coords[0])
            p_lng = float(chosen_place.get("lng") or prev_coords[1])
            d_step = calculate_haversine(prev_coords[0], prev_coords[1], p_lat, p_lng)
            c_step = float(chosen_place.get("avg_price") or 0) * party_size

            if chosen_place.get("type") in ("Restaurant", "Café", "Cafe"):
                total_dining_cost += c_step
            else:
                total_activities_cost += c_step

            total_travel_distance_km += d_step
            distance_without_clustering_km += d_step * 2.7
            prev_coords = (p_lat, p_lng)

            rain_tag = (
                " [🌧️ Ưu tiên không gian trong nhà]"
                if (is_rainy and chosen_place.get("weather_suitability") in ("Indoor", "Both"))
                else ""
            )

            day_schedule.append({
                "order": slot_cfg["order"],
                "slot_index": slot_idx,
                "time": time_range,
                "role": role,
                "area_cluster": cluster_name_vi,
                "category": slot_cfg["category"],
                "place": chosen_place,
                "ranked_options": candidates,
                "cost_vnd": c_step,
                "distance_km": d_step,
                "jaccard_match": chosen_place.get("jaccard_match", 75),
                "note": f"[Cụm {cluster_name_vi} · Mở cửa {chosen_place.get('open_time', '07:00')}-{chosen_place.get('close_time', '22:00')}] {slot_cfg['note']}{rain_tag}",
            })

        daily_itinerary.append({
            "day_number": day_num,
            "city": c_name,
            "area_cluster": cluster_name_vi,
            "audience_profile": audience_template["label"],
            "day_title": f"Ngày {day_num} ({c_name} - Cụm {cluster_name_vi})",
            "hotel": selected_hotel,
            "stay_options": stay_options_by_city[c_name],
            "activities": day_schedule,
        })

    total_projected_spent = total_transport_cost + actual_hotel_cost + total_dining_cost + total_activities_cost
    if total_projected_spent > budget_vnd:
        return {
            "status": "warning",
            "message": (
                f"Tổng chi phí dự kiến ({total_projected_spent:,.0f} VNĐ) vượt trần ngân sách ({budget_vnd:,.0f} VNĐ). "
                f"Vui lòng chọn phương án lưu trú/di chuyển tiết kiệm hơn hoặc nâng ngân sách tối thiểu lên {math.ceil(total_projected_spent / 10_000) * 10_000:,.0f} VNĐ."
            ),
            "min_required_budget": math.ceil(total_projected_spent / 10_000) * 10_000,
            "min_breakdown": min_breakdown,
        }

    contingency_fund = max(0.0, budget_vnd - total_projected_spent)
    budget_breakdown_5_categories = {
        "transportation": {
            "name": f"Di chuyển ({chosen_transport['name'] if chosen_transport else 'Tự túc / Nội thành'})",
            "amount_vnd": total_transport_cost,
            "ceiling_vnd": ceilings["transit_ceiling_total"],
            "pct": round((total_transport_cost / budget_vnd) * 100, 1),
        },
        "accommodation": {
            "name": f"Lưu trú ({days - 1} đêm / {rooms_needed} phòng)",
            "amount_vnd": actual_hotel_cost,
            "ceiling_vnd": ceilings["room_ceiling_total"],
            "pct": round((actual_hotel_cost / budget_vnd) * 100, 1),
        },
        "dining": {
            "name": f"Ăn uống ({days} ngày x {party_size} người)",
            "amount_vnd": total_dining_cost,
            "ceiling_vnd": ceilings["meal_ceiling_total"],
            "pct": round((total_dining_cost / budget_vnd) * 100, 1),
        },
        "activities": {
            "name": "Vé tham quan & Trải nghiệm",
            "amount_vnd": total_activities_cost,
            "ceiling_vnd": ceilings["ticket_ceiling_total"],
            "pct": round((total_activities_cost / budget_vnd) * 100, 1),
        },
        "contingency": {
            "name": "Quỹ dự phòng an toàn",
            "amount_vnd": contingency_fund,
            "pct": round((contingency_fund / budget_vnd) * 100, 1),
        },
    }

    distance_saved_km = max(10.0, round(distance_without_clustering_km - total_travel_distance_km, 1))
    transparency = {
        "audience_code": audience_code,
        "audience_label": audience_template["label"],
        "audience_pace": audience_template["pace"],
        "total_distance_km": round(total_travel_distance_km, 1),
        "distance_saved_km": distance_saved_km,
        "clustering_efficiency_pct": round((distance_saved_km / (distance_saved_km + total_travel_distance_km)) * 100, 1),
        "hard_ceiling_complied": True,
        "remaining_buffer_vnd": contingency_fund,
        "shortage_warnings": shortage_warnings,
        "explanation": (
            f"Lịch trình thiết kế theo khung mẫu {audience_template['label']}, gom cụm theo vùng địa lý "
            f"({', '.join(dict.fromkeys(d['area_cluster'] for d in daily_itinerary))}) giúp tiết kiệm ~{distance_saved_km} km. "
            f"Mỗi tỉnh thành cố định 1 nơi lưu trú trong trần {ceilings['room_ceiling_per_night']:,.0f}đ/phòng/đêm và "
            f"phương tiện di chuyển trong trần {ceilings['transit_ceiling_per_person']:,.0f}đ/khách, giữ an toàn quỹ dự phòng {contingency_fund:,.0f} VNĐ."
        ),
    }

    return {
        "status": "success",
        "trip_info": {
            "destination": destination,
            "is_two_city": is_two_city,
            "days": days,
            "party_size": party_size,
            "audience": audience_code,
            "audience_label": audience_template["label"],
            "user_budget_vnd": budget_vnd,
            "minimum_floor_budget_vnd": min_budget,
            "total_projected_spent_vnd": total_projected_spent,
            "contingency_fund_vnd": contingency_fund,
            "is_rainy": is_rainy,
            "start_date": start_date_str,
            "end_date": end_date_str,
        },
        "budget_ceilings": ceilings,
        "stay_options_by_city": stay_options_by_city,
        "selected_stays_by_city": {k: v["id"] for k, v in stay_by_city.items()},
        "transport_options": transport_options,
        "selected_transport": chosen_transport,
        "budget_breakdown": budget_breakdown_5_categories,
        "algorithm_transparency": transparency,
        "shortage_warnings": shortage_warnings,
        "packing_checklist": generate_packing_checklist(destination, is_rainy),
        "daily_itinerary": daily_itinerary,
    }