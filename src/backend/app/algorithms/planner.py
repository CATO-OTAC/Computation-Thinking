"""Thuật toán Lập Lịch Trình Du Lịch Thông Minh (Computational Thinking Engine).

Tích hợp đầy đủ các quy tắc nghiệp vụ:
1. Chặn trùng lặp địa điểm tuyệt đối giữa các ngày và khung giờ (kể cả trong danh sách đổi).
2. Vé xe xuất phát từ TP.HCM:
  - Chuyến 1 điểm đến: 1 lần chọn vé khứ hồi 2 chiều (TP.HCM ⇄ Đà Lạt hoặc TP.HCM ⇄ Nha Trang).
  - Chuyến kết hợp 2 điểm đến: 3 lần chọn vé 1 chiều (TP.HCM → Đà Lạt, Đà Lạt → Nha Trang, Nha Trang → TP.HCM).
3. Sàn chi phí tối thiểu tính từ giá vé xe rẻ nhất thực tế trong transport_tickets.json nhân số người.
4. Lọc cứng vé xe & nơi cư trú nằm trong tầm ngân sách theo công thức phần trăm.
5. Cảnh báo chi phí bữa ăn/tham quan theo quỹ còn lại chia cho số buổi còn lại + miễn cảnh báo món bình dân.
"""

import json
import math
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote_plus

CURRENT_FILE = Path(__file__).resolve()
DATA_DIR = CURRENT_FILE.parents[2] / "data"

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

DEFAULT_AUDIENCE_TEMPLATES: Dict[str, Dict[str, Any]] = {
    "SOLO": {
        "label": "Đi một mình (Solo Traveler)",
        "pace": "Linh hoạt, ưu tiên trải nghiệm cá nhân, cà phê view & chụp ảnh",
        "slots": [
            {"order": 1, "time": "08:00 - 09:00", "role": "BREAKFAST", "category": "🍳 Bữa Sáng Địa Phương", "allowed_types": ["Restaurant"], "note": "Thưởng thức món sáng đặc trưng địa phương trước khi khởi hành."},
            {"order": 2, "time": "09:15 - 11:30", "role": "MORNING_VISIT", "category": "🏞️ Khám Phá & Chụp Ảnh Sáng", "allowed_types": ["Attraction"], "note": "Tham quan điểm check-in nổi bật, tận dụng ánh nắng đẹp buổi sáng."},
            {"order": 3, "time": "11:45 - 13:30", "role": "LUNCH", "category": "🍲 Bữa Trưa Đặc Sản", "allowed_types": ["Restaurant"], "note": "Dùng bữa trưa gọn nhẹ tại quán ăn bản địa cùng cụm."},
            {"order": 4, "time": "14:00 - 16:30", "role": "AFTERNOON_CAFE", "category": "☕ Cà Phê Chill & Ngắm Cảnh", "allowed_types": ["Café", "Cafe"], "note": "Thư giãn, đọc sách hoặc ngắm cảnh chiều tại quán cà phê đặc trưng."},
            {"order": 5, "time": "16:30 - 18:00", "role": "REST", "category": "🛌 Nghỉ Ngơi Tại Nơi Cư Trú", "allowed_types": ["Accommodation"], "note": "Về nơi lưu trú nghỉ ngơi, nạp lại năng lượng trước buổi tối."},
            {"order": 6, "time": "18:30 - 21:00", "role": "DINNER", "category": "🌙 Bữa Tối & Dạo Phố Đêm", "allowed_types": ["Restaurant"], "note": "Khám phá ẩm thực buổi tối và không khí về đêm."}
        ]
    },
    "COUPLE": {
        "label": "Cặp đôi (Couple Trip)",
        "pace": "Lãng mạn, riêng tư, kết hợp điểm ngắm cảnh và cà phê view đẹp",
        "slots": [
            {"order": 1, "time": "08:00 - 09:00", "role": "BREAKFAST", "category": "🍳 Bữa Sáng Nhẹ Nhàng", "allowed_types": ["Restaurant"], "note": "Khởi đầu ngày mới cùng bữa sáng ấm cúng đặc trưng địa phương."},
            {"order": 2, "time": "09:15 - 11:30", "role": "MORNING_VISIT", "category": "🏞️ Tham Quan & Lưu Giữ Kỷ Niệm", "allowed_types": ["Attraction"], "note": "Dạo cảnh, chụp ảnh kỷ niệm tại điểm tham quan thơ mộng."},
            {"order": 3, "time": "11:45 - 13:30", "role": "LUNCH", "category": "🍲 Bữa Trưa Đặc Sản Địa Phương", "allowed_types": ["Restaurant"], "note": "Dùng bữa trưa trong không gian yên tĩnh, ấm áp."},
            {"order": 4, "time": "14:15 - 16:30", "role": "AFTERNOON_CAFE", "category": "☕ Cà Phê Hoàng Hôn & Thư Giãn", "allowed_types": ["Café", "Cafe"], "note": "Ngắm cảnh chiều và thưởng thức đồ uống tại quán view đẹp."},
            {"order": 5, "time": "16:30 - 18:15", "role": "REST", "category": "🛌 Nghỉ Ngơi Tại Nơi Cư Trú", "allowed_types": ["Accommodation"], "note": "Về nơi lưu trú nghỉ ngơi, chuẩn bị cho buổi tối lãng mạn."},
            {"order": 6, "time": "18:30 - 21:00", "role": "DINNER", "category": "🌙 Bữa Tối Lãng Mạn & Dạo Đêm", "allowed_types": ["Restaurant"], "note": "Thưởng thức bữa tối đặc sản và dạo mát buổi tối."}
        ]
    },
    "FAMILY": {
        "label": "Gia đình (Có trẻ nhỏ / Người lớn tuổi)",
        "pace": "Nhẹ nhàng, an toàn, có khung nghỉ trưa/chiều rõ ràng cho trẻ nhỏ & người lớn tuổi",
        "slots": [
            {"order": 1, "time": "08:00 - 09:00", "role": "BREAKFAST", "category": "🍳 Bữa Sáng Gia Đình", "allowed_types": ["Restaurant"], "note": "Quán ăn sáng rộng rãi, món dễ ăn phù hợp mọi lứa tuổi."},
            {"order": 2, "time": "09:15 - 11:30", "role": "MORNING_VISIT", "category": "🏞️ Tham Quan Cảnh Quan Gia Đình", "allowed_types": ["Attraction"], "note": "Điểm tham quan dễ di chuyển, không gian thoáng đãng cho cả nhà."},
            {"order": 3, "time": "11:30 - 14:00", "role": "LUNCH", "category": "🍲 Bữa Trưa Quây Quần & Nghỉ Trưa", "allowed_types": ["Restaurant"], "note": "Dùng bữa trưa ấm cúng và nghỉ ngơi tránh nắng gắt."},
            {"order": 4, "time": "14:00 - 16:00", "role": "AFTERNOON_VISIT", "category": "🌿 Tham Quan Nhẹ / Vườn Cà Phê Gia Đình", "allowed_types": ["Attraction", "Café", "Cafe"], "note": "Tham quan nhẹ nhàng hoặc dừng chân thưởng thức đồ uống cùng gia đình."},
            {"order": 5, "time": "16:00 - 18:00", "role": "REST", "category": "🛌 Về Nơi Cư Trú Nghỉ Ngơi Sớm", "allowed_types": ["Accommodation"], "note": "Quay về nơi lưu trú tắm rửa, nghỉ ngơi hồi phục thể lực."},
            {"order": 6, "time": "18:00 - 20:15", "role": "DINNER", "category": "🌙 Bữa Tối Sum Họp Gần Nơi Ở", "allowed_types": ["Restaurant"], "note": "Thưởng thức bữa tối đặc sản địa phương ấm cúng."}
        ]
    },
    "FRIENDS": {
        "label": "Nhóm bạn (Năng động & Check-in)",
        "pace": "Năng động, nhiều điểm check-in, trải nghiệm & ẩm thực nhóm",
        "slots": [
            {"order": 1, "time": "07:30 - 08:30", "role": "BREAKFAST", "category": "🍳 Bữa Sáng Nạp Năng Lượng", "allowed_types": ["Restaurant"], "note": "Ăn sáng cùng nhóm tại quán đặc sản nổi tiếng."},
            {"order": 2, "time": "08:45 - 11:30", "role": "MORNING_VISIT", "category": "🏞️ Khám Phá & Check-in Nhóm", "allowed_types": ["Attraction"], "note": "Điểm tham quan & chụp ảnh tập thể đẹp nhất trong cụm."},
            {"order": 3, "time": "11:30 - 13:30", "role": "LUNCH", "category": "🍲 Bữa Trưa Đặc Sản Địa Phương", "allowed_types": ["Restaurant"], "note": "Thưởng thức các món đặc sản chia sẻ theo nhóm."},
            {"order": 4, "time": "13:45 - 16:30", "role": "AFTERNOON_SPOT", "category": "☕ Cà Phê Sống Ảo / Điểm Trải Nghiệm", "allowed_types": ["Café", "Cafe", "Attraction"], "note": "Check-in quán cà phê view đẹp hoặc điểm vui chơi buổi chiều."},
            {"order": 5, "time": "16:30 - 18:00", "role": "REST", "category": "🛌 Nghỉ Ngơi & Thay Đồ Tối", "allowed_types": ["Accommodation"], "note": "Về nơi cư trú nghỉ ngơi, chuẩn bị cho buổi tối dạo phố."},
            {"order": 6, "time": "18:30 - 21:30", "role": "DINNER", "category": "🌙 Tiệc Lẩu / Nướng & Khám Phá Đêm", "allowed_types": ["Restaurant"], "note": "Lẩu/nướng hoặc ẩm thực đêm sôi động cùng nhóm bạn."}
        ]
    }
}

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


def build_google_maps_url(place: Dict[str, Any], city_name: str = "") -> str:
    existing = (
        place.get("google_maps_url")
        or place.get("maps_url")
        or place.get("map_url")
        or ""
    )
    if isinstance(existing, str) and existing.strip().startswith("http"):
        return existing.strip()

    name = str(place.get("name") or "").strip()
    addr = str(place.get("new_address") or place.get("old_address") or city_name or "").strip()
    query_parts = [p for p in (name, addr) if p]
    if query_parts:
        return f"https://www.google.com/maps/search/?api=1&query={quote_plus(', '.join(query_parts))}"

    lat = place.get("lat")
    lng = place.get("lng")
    if lat is not None and lng is not None:
        return f"https://www.google.com/maps/search/?api=1&query={lat},{lng}"
    return "https://www.google.com/maps"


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


def _build_transport_item(
    raw: Dict[str, Any],
    leg_key: str,
    route_display: str,
    is_round_trip: bool,
    party_size: int
) -> Dict[str, Any]:
    one_way = float(raw.get("price_per_person") or 0)
    unit_price = (one_way * 2) if is_round_trip else one_way
    total_group_price = unit_price * party_size
    operator = raw.get("operator") or "Nhà xe du lịch"
    v_type = raw.get("vehicle_type") or "Xe khách / Limousine"
    amenities = raw.get("amenities") or []
    dep_slots = raw.get("departure_slots") or []
    way_label = "Khứ hồi 2 chiều (TP.HCM ⇄ Điểm đến)" if is_round_trip else "Vé 1 chiều"

    vibes = ["Chill"]
    if one_way <= 300_000:
        vibes.append("Budget_Friendly")
    if "limousine" in v_type.lower() or "vip" in v_type.lower():
        vibes.extend(["Romantic", "Relaxation"])
    if "riêng" in v_type.lower() or "hợp đồng" in v_type.lower():
        vibes.extend(["Luxury", "Cozy", "Relaxation"])

    audiences = ["SOLO", "COUPLE", "FRIENDS", "FAMILY"]
    if "riêng" in v_type.lower():
        audiences = ["FAMILY", "FRIENDS", "COUPLE"]

    item_id = f"{leg_key}:{raw.get('id')}"
    return {
        "stt": item_id,
        "id": item_id,
        "raw_id": raw.get("id"),
        "leg_key": leg_key,
        "name": f"{operator} · {v_type}",
        "operator": operator,
        "mode": v_type,
        "type": "Transport",
        "route_display": route_display,
        "is_round_trip": is_round_trip,
        "one_way_price": one_way,
        "avg_price": unit_price,
        "total_group_price": total_group_price,
        "price_note": (
            f"{unit_price:,.0f}đ/người ({way_label}) · "
            f"Cả đoàn {party_size} người: {total_group_price:,.0f}đ"
        ),
        "duration_hours": raw.get("duration_hours", 6.0),
        "departure_slots": dep_slots,
        "amenities": amenities,
        "rating": 4.9 if "limousine" in v_type.lower() else (4.8 if "riêng" in v_type.lower() else 4.6),
        "new_address": f"Tuyến: {route_display} (~{raw.get('duration_hours', 6)}h)",
        "vibes": list(dict.fromkeys(vibes)),
        "suitable_audiences": audiences,
        "open_time": "00:00",
        "close_time": "23:59",
        "weather_suitability": "Both",
        "services": [
            {
                "id": f"{item_id}-srv-1",
                "name": f"{route_display} ({way_label})",
                "price_vnd": int(unit_price),
                "type": "TICKET",
                "type_label": "Vé xe / khách",
                "included_in_estimate": True,
                "note": f"Giờ chạy: {', '.join(dep_slots[:4])}" if dep_slots else "Linh hoạt giờ chạy",
            }
        ],
    }


def get_transport_legs_for_trip(destination: str, party_size: int = 1) -> List[Dict[str, Any]]:
    tickets = _read_json_cached(DATA_DIR / "transport_tickets.json", [])
    if not isinstance(tickets, list):
        tickets = []

    by_route: Dict[str, List[Dict[str, Any]]] = {"dalat": [], "nhatrang": [], "dalat_nhatrang": []}
    for t in tickets:
        if isinstance(t, dict):
            rk = str(t.get("route_key") or "").lower().strip()
            if rk in by_route:
                by_route[rk].append(t)

    is_two_city = ("Đà Lạt" in destination and "Nha Trang" in destination)
    legs: List[Dict[str, Any]] = []

    if is_two_city:
        legs.append({
            "leg_key": "leg_1_hcm_dalat",
            "leg_index": 1,
            "title": "Chặng 1 (Khởi hành): TP.HCM → Đà Lạt (1 chiều)",
            "route_display": "TP.HCM → Đà Lạt",
            "is_round_trip": False,
            "candidates": [
                _build_transport_item(t, "leg_1_hcm_dalat", "TP.HCM → Đà Lạt", False, party_size)
                for t in by_route["dalat"]
            ],
        })
        legs.append({
            "leg_key": "leg_2_dalat_nhatrang",
            "leg_index": 2,
            "title": "Chặng 2 (Nối tuyến): Đà Lạt → Nha Trang (1 chiều)",
            "route_display": "Đà Lạt → Nha Trang",
            "is_round_trip": False,
            "candidates": [
                _build_transport_item(t, "leg_2_dalat_nhatrang", "Đà Lạt → Nha Trang", False, party_size)
                for t in by_route["dalat_nhatrang"]
            ],
        })
        legs.append({
            "leg_key": "leg_3_nhatrang_hcm",
            "leg_index": 3,
            "title": "Chặng 3 (Chiều về): Nha Trang → TP.HCM (1 chiều)",
            "route_display": "Nha Trang → TP.HCM",
            "is_round_trip": False,
            "candidates": [
                _build_transport_item(t, "leg_3_nhatrang_hcm", "Nha Trang → TP.HCM", False, party_size)
                for t in by_route["nhatrang"]
            ],
        })
    elif "Nha Trang" in destination:
        legs.append({
            "leg_key": "roundtrip_hcm_nhatrang",
            "leg_index": 1,
            "title": "Vé xe Khứ hồi 2 chiều: TP.HCM ⇄ Nha Trang",
            "route_display": "TP.HCM ⇄ Nha Trang (Khứ hồi 2 chiều)",
            "is_round_trip": True,
            "candidates": [
                _build_transport_item(t, "roundtrip_hcm_nhatrang", "TP.HCM ⇄ Nha Trang", True, party_size)
                for t in by_route["nhatrang"]
            ],
        })
    else:
        legs.append({
            "leg_key": "roundtrip_hcm_dalat",
            "leg_index": 1,
            "title": "Vé xe Khứ hồi 2 chiều: TP.HCM ⇄ Đà Lạt",
            "route_display": "TP.HCM ⇄ Đà Lạt (Khứ hồi 2 chiều)",
            "is_round_trip": True,
            "candidates": [
                _build_transport_item(t, "roundtrip_hcm_dalat", "TP.HCM ⇄ Đà Lạt", True, party_size)
                for t in by_route["dalat"]
            ],
        })

    return legs


def get_minimum_transport_cost(destination: str, days: int, party_size: int) -> Tuple[float, float, float]:
    rules = load_pricing_rules()
    floor = rules["floor_rates_vnd"]
    local_rate = float(floor["local_transit_per_person_per_day"])
    local_total = local_rate * party_size * days

    legs = get_transport_legs_for_trip(destination, party_size)
    min_ticket_total = 0.0
    for leg in legs:
        cands = leg.get("candidates") or []
        if cands:
            min_leg_group = min(float(c.get("total_group_price") or 0) for c in cands)
            min_ticket_total += min_leg_group
        else:
            fallback_one_way = float(floor["intercity_transit_per_person"])
            min_ticket_total += (fallback_one_way if not leg["is_round_trip"] else fallback_one_way * 2) * party_size

    return min_ticket_total + local_total, min_ticket_total, local_total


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
            return any(r in ("lunch", "lunch_dinner", "trưa", "bữa trưa", "all_day", "main") for r in meal_roles)
        breakfast_only_kw = ("bánh căn", "bánh mì xíu mại", "phở sáng", "xôi sáng")
        if any(k in name_low for k in breakfast_only_kw) and "cơm" not in name_low:
            return False
        return True

    if role == "DINNER":
        if p_type != "Restaurant":
            return False
        if meal_roles:
            return any(r in ("dinner", "lunch_dinner", "tối", "bữa tối", "night_food_stroll", "all_day", "main") for r in meal_roles)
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

        enriched = {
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
        enriched["google_maps_url"] = build_google_maps_url(enriched, canonical_city)
        matched.append(enriched)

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


def check_budget_feasibility(
    destination: str,
    days: int,
    party_size: int,
    budget_vnd: float
) -> Tuple[bool, float, Dict[str, float], Optional[str]]:
    rules = load_pricing_rules()
    floor = rules["floor_rates_vnd"]

    rooms_needed = math.ceil(party_size / 2)
    is_two_city = ("Đà Lạt" in destination and "Nha Trang" in destination)

    room_floor_rate = float(floor["room_per_night_2_cities"] if is_two_city else floor["room_per_night_1_city"])
    room_est = rooms_needed * max(1, days - 1) * room_floor_rate
    meal_est = party_size * days * float(floor["meal_per_person_per_day"])

    transit_est, min_ticket_est, local_transit_est = get_minimum_transport_cost(destination, days, party_size)

    ticket_est = party_size * days * float(floor["ticket_per_person_per_day"])
    contingency_est = party_size * float(floor["contingency_per_person"])
    minimum_floor_budget = room_est + meal_est + transit_est + ticket_est + contingency_est

    breakdown = {
        "room_est": room_est,
        "meal_est": meal_est,
        "transit_est": transit_est,
        "min_ticket_est": min_ticket_est,
        "local_transit_est": local_transit_est,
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
        legs_note = "3 chặng 1 chiều (TP.HCM → Đà Lạt → Nha Trang → TP.HCM)" if is_two_city else "vé khứ hồi 2 chiều từ TP.HCM"
        msg = (
            f"Ngân sách {budget_vnd:,.0f} VNĐ thấp hơn chi phí tối thiểu ước tính ({minimum_floor_budget:,.0f} VNĐ) "
            f"cho đoàn {party_size} người đi {days} ngày ({destination}). "
            f"Chi tiết sàn tối thiểu: Lưu trú {room_est:,.0f}đ ({rooms_needed} phòng × {max(1, days - 1)} đêm), "
            f"Vé xe thấp nhất ({legs_note}) {min_ticket_est:,.0f}đ + nội thành {local_transit_est:,.0f}đ, "
            f"Ăn uống {meal_est:,.0f}đ, Tham quan {ticket_est:,.0f}đ, Dự phòng {contingency_est:,.0f}đ. "
            f"Vui lòng nâng ngân sách tối thiểu lên {minimum_floor_budget:,.0f} VNĐ."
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
    rules = load_pricing_rules()
    ratios = rules["budget_ratios"]

    rooms_needed = math.ceil(party_size / 2)
    nights = max(1, days - 1)

    room_ceiling_total = max(min_breakdown["room_est"], budget_vnd * float(ratios["accommodation_max_ratio"]))
    transit_ceiling_total = max(min_breakdown["transit_est"], budget_vnd * float(ratios["transit_target_ratio"]))
    ticket_ceiling_total = max(min_breakdown["min_ticket_est"], transit_ceiling_total - min_breakdown["local_transit_est"])
    meal_ceiling_total = max(min_breakdown["meal_est"], budget_vnd * float(ratios["dining_target_ratio"]))
    sightseeing_ceiling_total = max(min_breakdown["ticket_est"], budget_vnd * float(ratios["sightseeing_target_ratio"]))
    contingency_floor = max(min_breakdown["contingency_est"], budget_vnd * float(ratios["contingency_min_ratio"]))

    return {
        "rooms_needed": rooms_needed,
        "nights": nights,
        "room_ceiling_total": room_ceiling_total,
        "room_ceiling_per_night": room_ceiling_total / (nights * rooms_needed),
        "transit_ceiling_total": transit_ceiling_total,
        "intercity_ticket_ceiling_total": ticket_ceiling_total,
        "intercity_ticket_ceiling_per_person": ticket_ceiling_total / party_size,
        "meal_ceiling_total": meal_ceiling_total,
        "meal_ceiling_per_person_day": meal_ceiling_total / (party_size * days),
        "ticket_ceiling_total": sightseeing_ceiling_total,
        "ticket_ceiling_per_person_day": sightseeing_ceiling_total / (party_size * days),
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
    selected_transports_by_leg: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Tạo lịch trình tối ưu hoàn chỉnh kèm theo dõi ngân sách nghiêm ngặt."""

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
    pre_locked_ids = {
        v for v in (locked_places or {}).values()
        if v and v != "__SKIPPED__"
    }

    # 1. NƠI CƯ TRÚ
    def rank_stays_for_city(city_name: str, pool: List[Dict[str, Any]]) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        stays = [p for p in pool if p.get("type") == "Accommodation"]
        max_nightly = ceilings["room_ceiling_per_night"]

        all_scored = []
        for s in stays:
            s_id = s.get("id") or f"{city_name}:{s.get('stt')}"
            if s_id in excluded_stays:
                continue
            price_per_room_night = float(s.get("avg_price") or 0)
            within_ceiling = price_per_room_night <= max_nightly
            jaccard = compute_jaccard_similarity(global_vibes, s.get("vibes", []))
            aud_bonus = 0.35 if audience_code in [a.upper() for a in s.get("suitable_audiences", [])] else 0.0
            rating_score = (float(s.get("rating") or 4.0) / 5.0) * 0.4
            score = (jaccard * 1.5) + aud_bonus + rating_score
            stay_item = {
                **s,
                "id": s_id,
                "score": round(score, 3),
                "within_budget": within_ceiling,
                "rooms_needed": rooms_needed,
                "group_nightly_cost": price_per_room_night * rooms_needed,
                "price_note": f"{price_per_room_night:,.0f}đ/phòng/đêm × {rooms_needed} phòng = {price_per_room_night * rooms_needed:,.0f}đ/đêm ({party_size} khách)",
            }
            stay_item["google_maps_url"] = build_google_maps_url(stay_item, city_name)
            all_scored.append(stay_item)

        all_scored.sort(key=lambda x: x["score"], reverse=True)
        in_budget_stays = [s for s in all_scored if s["within_budget"]]
        if not in_budget_stays and all_scored:
            cheapest_stay = min(all_scored, key=lambda x: float(x.get("avg_price") or 0))
            in_budget_stays = [cheapest_stay]

        locked_id = locked_stays.get(city_name)
        chosen = next((s for s in in_budget_stays if s["id"] == locked_id), None) if locked_id else None
        if not chosen and in_budget_stays:
            chosen = in_budget_stays[0]
        if not chosen:
            chosen = {
                "stt": 999,
                "id": f"{city_name}:999",
                "name": f"Khách Sạn Tiêu Chuẩn {city_name}",
                "type": "Accommodation",
                "avg_price": min(250_000, max_nightly),
                "rooms_needed": rooms_needed,
                "group_nightly_cost": min(250_000, max_nightly) * rooms_needed,
                "rating": 4.4,
                "lat": 11.94 if "Đà Lạt" in city_name else 12.24,
                "lng": 108.44 if "Đà Lạt" in city_name else 109.19,
                "new_address": f"Trung tâm {city_name}",
                "area": "City Center" if "Đà Lạt" in city_name else "Coastal Center",
                "within_budget": True,
            }
            chosen["google_maps_url"] = build_google_maps_url(chosen, city_name)

        used_poi_ids.add(chosen["id"])
        return chosen, in_budget_stays

    stay_by_city: Dict[str, Dict[str, Any]] = {}
    stay_options_by_city: Dict[str, List[Dict[str, Any]]] = {}
    for _, c_name, c_pool in day_city_map:
        if c_name not in stay_by_city:
            chosen_stay, stay_cands = rank_stays_for_city(c_name, c_pool)
            stay_by_city[c_name] = chosen_stay
            stay_options_by_city[c_name] = stay_cands

    # 2. VÉ XE TỪ TP.HCM
    raw_legs = get_transport_legs_for_trip(destination, party_size)
    leg_budget_cap_total = ceilings["intercity_ticket_ceiling_total"]
    total_min_ticket = max(1.0, min_breakdown["min_ticket_est"])

    chosen_transports_by_leg: Dict[str, Dict[str, Any]] = {}
    transport_legs_output: List[Dict[str, Any]] = []
    legacy_selected_map = dict(selected_transports_by_leg or {})
    if selected_transport_id and not legacy_selected_map and raw_legs:
        legacy_selected_map[raw_legs[0]["leg_key"]] = selected_transport_id

    for leg in raw_legs:
        l_key = leg["leg_key"]
        raw_cands = leg["candidates"]
        min_this_leg = min((float(c["total_group_price"]) for c in raw_cands), default=0.0)
        leg_share_ratio = (min_this_leg / total_min_ticket) if len(raw_legs) > 1 else 1.0
        leg_ceiling_group = max(min_this_leg, leg_budget_cap_total * leg_share_ratio)

        scored_cands = []
        for tr in raw_cands:
            tr_group_cost = float(tr.get("total_group_price") or 0)
            within_tr = tr_group_cost <= leg_ceiling_group
            jaccard = compute_jaccard_similarity(global_vibes, tr.get("vibes", []))
            aud_bonus = 0.4 if audience_code in tr.get("suitable_audiences", []) else 0.0
            score = (jaccard * 1.2) + aud_bonus + (float(tr.get("rating") or 4.5) / 5.0) * 0.3
            scored_cands.append({
                **tr,
                "score": round(score, 3),
                "within_budget": within_tr,
            })

        scored_cands.sort(key=lambda x: x["score"], reverse=True)
        in_budget_cands = [t for t in scored_cands if t["within_budget"]]
        if not in_budget_cands and scored_cands:
            cheapest_tr = min(scored_cands, key=lambda x: float(x.get("total_group_price") or 0))
            in_budget_cands = [cheapest_tr]

        picked_id = legacy_selected_map.get(l_key)
        chosen_tr = next((t for t in in_budget_cands if t["id"] == picked_id), None) if picked_id else None
        if not chosen_tr and in_budget_cands:
            chosen_tr = in_budget_cands[0]

        if chosen_tr:
            chosen_transports_by_leg[l_key] = chosen_tr

        transport_legs_output.append({
            "leg_key": l_key,
            "leg_index": leg["leg_index"],
            "title": leg["title"],
            "route_display": leg["route_display"],
            "is_round_trip": leg["is_round_trip"],
            "selected": chosen_tr,
            "options": in_budget_cands,
        })

    actual_hotel_cost = sum(
        float(stay_by_city[c_name].get("avg_price") or 0) * rooms_needed
        for d_num, c_name, _ in day_city_map
        if d_num < days
    )
    local_transit_cost = min_breakdown["local_transit_est"]
    intercity_ticket_cost = sum(
        float(tr.get("total_group_price") or 0) for tr in chosen_transports_by_leg.values()
    )
    total_transport_cost = local_transit_cost + intercity_ticket_cost

    # 3. LỊCH TRÌNH CHI TIẾT TỪNG NGÀY
    daily_itinerary = []
    total_dining_cost = 0.0
    total_activities_cost = 0.0
    total_travel_distance_km = 0.0
    distance_without_clustering_km = 0.0
    shortage_warnings: List[str] = []

    non_fixed_budget = max(
        0.0,
        budget_vnd - actual_hotel_cost - total_transport_cost - ceilings["contingency_floor"]
    )
    dining_budget_pool = max(ceilings["meal_ceiling_total"], non_fixed_budget * 0.65)
    activity_budget_pool = max(ceilings["ticket_ceiling_total"], non_fixed_budget * 0.35)
    remaining_dining_pool = dining_budget_pool
    remaining_activity_pool = activity_budget_pool

    total_dining_weight = sum(
        (0.70 if s["role"] in ("BREAKFAST", "AFTERNOON_CAFE") else 1.25)
        for _, _, _ in day_city_map
        for s in audience_template["slots"]
        if s["role"] in ("BREAKFAST", "LUNCH", "DINNER", "AFTERNOON_CAFE")
    )
    total_activity_slots = sum(
        1 for _, _, _ in day_city_map
        for s in audience_template["slots"]
        if s["role"] not in ("REST", "BREAKFAST", "LUNCH", "DINNER", "AFTERNOON_CAFE")
    )
    rem_dining_weight = max(0.70, total_dining_weight)
    rem_activity_slots = max(1, total_activity_slots)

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
                    "is_locked": False,
                    "note": slot_cfg["note"],
                })
                prev_coords = (float(selected_hotel.get("lat") or 11.94), float(selected_hotel.get("lng") or 108.44))
                continue

            is_dining_slot = role in ("BREAKFAST", "LUNCH", "DINNER", "AFTERNOON_CAFE")
            role_weight = 0.70 if role in ("BREAKFAST", "AFTERNOON_CAFE") else 1.25
            if is_dining_slot:
                dynamic_slot_cap = remaining_dining_pool * (role_weight / max(0.70, rem_dining_weight))
                safe_unit_floor = 65_000.0 if role in ("BREAKFAST", "AFTERNOON_CAFE") else 95_000.0
                max_unit_budget = max(safe_unit_floor, dynamic_slot_cap / party_size)
            else:
                dynamic_slot_cap = remaining_activity_pool / max(1, rem_activity_slots)
                max_unit_budget = max(50_000.0, dynamic_slot_cap / party_size)

            locked_id = (locked_places or {}).get(lock_key)
            is_slot_locked = bool(locked_id and locked_id != "__SKIPPED__")

            def build_ranked_candidates_for_slot() -> List[Dict[str, Any]]:
                scored_list = []
                combined_vibes = list(dict.fromkeys([*(global_vibes or []), *slot_pref_vibes]))
                for p in city_pool:
                    p_id = p.get("id") or f"{c_name}:{p.get('stt')}"
                    if p_id in used_poi_ids:
                        continue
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
                    slot_group_cost = unit_price * party_size
                    budget_ok = unit_price <= max_unit_budget
                    area_ok = (p.get("area") == target_area)

                    jaccard = compute_jaccard_similarity(combined_vibes, p.get("vibes", []))
                    area_bonus = 0.65 if area_ok else 0.0
                    open_bonus = 0.60 if open_ok else -0.50
                    budget_bonus = 0.85 if budget_ok else -2.50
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
                    cand_obj = {
                        **p,
                        "id": p_id,
                        "google_maps_url": p.get("google_maps_url") or build_google_maps_url(p, c_name),
                        "score": round(total_score, 3),
                        "jaccard_match": int(jaccard * 100),
                        "distance_from_prev_km": dist_from_prev,
                        "slot_group_cost": slot_group_cost,
                        "within_budget": budget_ok,
                        "open_match": open_ok,
                    }
                    scored_list.append(cand_obj)

                scored_list.sort(key=lambda x: (x["open_match"], x["within_budget"], x["score"]), reverse=True)
                return scored_list

            candidates = build_ranked_candidates_for_slot()

            if len(candidates) < 2:
                shortage_warnings.append(
                    f"Ngày {day_num} ({time_range} - {slot_cfg['category']} tại {c_name}): hiện chỉ có {len(candidates)} địa điểm phù hợp trong database."
                )

            chosen_place = None
            if is_slot_locked:
                chosen_place = next((c for c in candidates if c["id"] == locked_id), None)
                if not chosen_place:
                    for p in city_pool:
                        p_id = p.get("id") or f"{c_name}:{p.get('stt')}"
                        if p_id == locked_id and p_id not in used_poi_ids:
                            unit_p = float(p.get("avg_price") or 0)
                            chosen_place = {
                                **p,
                                "id": p_id,
                                "google_maps_url": p.get("google_maps_url") or build_google_maps_url(p, c_name),
                                "jaccard_match": 85,
                                "slot_group_cost": unit_p * party_size,
                                "within_budget": unit_p <= max_unit_budget,
                            }
                            break

            if not chosen_place and candidates:
                chosen_place = candidates[0]

            if not chosen_place:
                if is_dining_slot:
                    rem_dining_weight = max(0.70, rem_dining_weight - role_weight)
                else:
                    rem_activity_slots = max(1, rem_activity_slots - 1)
                continue

            used_poi_ids.add(chosen_place["id"])
            p_lat = float(chosen_place.get("lat") or prev_coords[0])
            p_lng = float(chosen_place.get("lng") or prev_coords[1])
            d_step = calculate_haversine(prev_coords[0], prev_coords[1], p_lat, p_lng)
            c_step = float(chosen_place.get("avg_price") or 0) * party_size

            if chosen_place.get("type") in ("Restaurant", "Café", "Cafe"):
                total_dining_cost += c_step
                remaining_dining_pool = max(0.0, remaining_dining_pool - c_step)
                rem_dining_weight = max(0.70, rem_dining_weight - role_weight)
            else:
                total_activities_cost += c_step
                remaining_activity_pool = max(0.0, remaining_activity_pool - c_step)
                rem_activity_slots = max(1, rem_activity_slots - 1)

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
                "is_locked": is_slot_locked,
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

    # 4. Knapsack Repair: Hạ cấp các slot CHƯA KHÓA nếu tổng chi phí vẫn vượt ngân sách
    total_projected_spent = total_transport_cost + actual_hotel_cost + total_dining_cost + total_activities_cost

    while total_projected_spent > budget_vnd:
        best_swap = None
        for day_obj in daily_itinerary:
            for act_obj in day_obj["activities"]:
                if act_obj.get("role") == "REST" or act_obj.get("is_locked"):
                    continue
                curr_place = act_obj["place"]
                curr_unit = float(curr_place.get("avg_price") or 0)
                if curr_unit <= 0:
                    continue

                for cand in act_obj.get("ranked_options", []):
                    cand_id = cand.get("id")
                    if cand_id == curr_place.get("id") or cand_id in used_poi_ids:
                        continue
                    cand_unit = float(cand.get("avg_price") or 0)
                    saving = (curr_unit - cand_unit) * party_size
                    if saving > 0 and (best_swap is None or saving > best_swap[0]):
                        best_swap = (saving, day_obj, act_obj, cand)

        if not best_swap:
            break

        saving, day_obj, act_obj, new_place = best_swap
        old_place = act_obj["place"]
        used_poi_ids.discard(old_place.get("id"))
        used_poi_ids.add(new_place.get("id"))

        new_cost = float(new_place.get("avg_price") or 0) * party_size
        act_obj["place"] = new_place
        act_obj["cost_vnd"] = new_cost
        act_obj["jaccard_match"] = new_place.get("jaccard_match", 70)

        if old_place.get("type") in ("Restaurant", "Café", "Cafe"):
            total_dining_cost -= saving
        else:
            total_activities_cost -= saving

        total_projected_spent -= saving

    # 5. Hậu xử lý danh sách đổi thủ công (ranked_options):
    # - Loại bỏ tuyệt đối mọi điểm đã chọn ở các khung giờ khác (used_poi_ids)
    # - Tính cảnh báo chi phí dựa trên quỹ ăn uống còn lại chia cho số buổi ăn còn lại + miễn cảnh báo món rẻ
    all_dining_acts: List[Tuple[int, Dict[str, Any]]] = []
    all_activity_acts: List[Tuple[int, Dict[str, Any]]] = []
    seq_idx = 0
    for day_obj in daily_itinerary:
        for act_obj in day_obj["activities"]:
            role = act_obj.get("role")
            if role == "REST":
                continue
            seq_idx += 1
            if role in ("BREAKFAST", "LUNCH", "DINNER", "AFTERNOON_CAFE"):
                all_dining_acts.append((seq_idx, act_obj))
            else:
                all_activity_acts.append((seq_idx, act_obj))

    available_after_fixed = max(
        0.0,
        budget_vnd - actual_hotel_cost - total_transport_cost - total_activities_cost - ceilings["contingency_floor"]
    )
    dining_cap_for_warn = max(ceilings["meal_ceiling_total"], available_after_fixed, total_dining_cost)
    activity_cap_for_warn = max(ceilings["ticket_ceiling_total"], total_activities_cost)

    cur_seq = 0
    for day_obj in daily_itinerary:
        c_name = day_obj.get("city", "")
        for act_obj in day_obj["activities"]:
            role = act_obj.get("role")
            if role == "REST":
                continue
            cur_seq += 1
            current_id = act_obj["place"].get("id")
            current_slot_cost = float(act_obj.get("cost_vnd") or 0)
            base_without_this_slot = total_projected_spent - current_slot_cost
            is_dining_slot = role in ("BREAKFAST", "LUNCH", "DINNER", "AFTERNOON_CAFE")
            slot_w = 0.70 if role in ("BREAKFAST", "AFTERNOON_CAFE") else 1.25

            if is_dining_slot:
                spent_other_dining = sum(
                    float(a.get("cost_vnd") or 0) for s_i, a in all_dining_acts if s_i != cur_seq
                )
                rem_dining_budget = max(0.0, dining_cap_for_warn - spent_other_dining)
                future_dining_weight = sum(
                    (0.70 if a.get("role") in ("BREAKFAST", "AFTERNOON_CAFE") else 1.25)
                    for s_i, a in all_dining_acts if s_i >= cur_seq
                )
                fair_allowance = rem_dining_budget * (slot_w / max(0.70, future_dining_weight))
                cheap_unit_safe = 65_000.0 if role in ("BREAKFAST", "AFTERNOON_CAFE") else 95_000.0
                rem_count_label = sum(1 for s_i, _ in all_dining_acts if s_i >= cur_seq)
            else:
                spent_other_acts = sum(
                    float(a.get("cost_vnd") or 0) for s_i, a in all_activity_acts if s_i != cur_seq
                )
                rem_act_budget = max(0.0, activity_cap_for_warn - spent_other_acts)
                future_act_count = max(1, sum(1 for s_i, _ in all_activity_acts if s_i >= cur_seq))
                fair_allowance = rem_act_budget / future_act_count
                cheap_unit_safe = 50_000.0
                rem_count_label = future_act_count

            filtered_options = []
            for cand in act_obj.get("ranked_options", []):
                c_id = cand.get("id")
                if c_id != current_id and c_id in used_poi_ids:
                    continue
                unit_p = float(cand.get("avg_price") or 0)
                cand_slot_cost = unit_p * party_size
                projected_if_picked = base_without_this_slot + cand_slot_cost
                over_amount = max(0.0, projected_if_picked - budget_vnd)
                is_over = projected_if_picked > budget_vnd

                is_risk = (
                    (not is_over)
                    and (cand_slot_cost > 0)
                    and (unit_p > cheap_unit_safe)
                    and (cand_slot_cost > fair_allowance * 1.25)
                )
                risk_reason = ""
                if is_risk:
                    if is_dining_slot:
                        risk_reason = (
                            f"Chi phí cả đoàn ({cand_slot_cost:,.0f}đ) cao hơn 1.25× định mức ăn uống "
                            f"({fair_allowance:,.0f}đ/buổi) cho {rem_count_label} buổi ăn còn lại"
                        )
                    else:
                        risk_reason = (
                            f"Chi phí cả đoàn ({cand_slot_cost:,.0f}đ) cao hơn 1.25× định mức tham quan "
                            f"({fair_allowance:,.0f}đ/điểm) cho {rem_count_label} điểm còn lại"
                        )

                filtered_options.append({
                    **cand,
                    "google_maps_url": cand.get("google_maps_url") or build_google_maps_url(cand, c_name),
                    "slot_group_cost": cand_slot_cost,
                    "fair_slot_allowance": round(fair_allowance),
                    "projected_total_if_selected": projected_if_picked,
                    "over_budget_amount": over_amount,
                    "is_over_budget": is_over,
                    "is_high_budget_risk": is_risk,
                    "budget_risk_reason": risk_reason,
                })
            act_obj["ranked_options"] = filtered_options

    if total_projected_spent > budget_vnd:
        return {
            "status": "warning",
            "message": (
                f"Tổng chi phí dự kiến ({total_projected_spent:,.0f} VNĐ) vượt trần ngân sách ({budget_vnd:,.0f} VNĐ) "
                f"do các địa điểm bạn đã khóa có chi phí cao. Vui lòng đổi sang phương án tiết kiệm hơn hoặc nâng ngân sách lên "
                f"{math.ceil(total_projected_spent / 10_000) * 10_000:,.0f} VNĐ."
            ),
            "min_required_budget": math.ceil(total_projected_spent / 10_000) * 10_000,
            "min_breakdown": min_breakdown,
        }

    contingency_fund = max(0.0, budget_vnd - total_projected_spent)
    legs_summary = " + ".join(
        f"{tr['route_display']} ({tr['name']})" for tr in chosen_transports_by_leg.values()
    ) or "Tự túc"

    budget_breakdown_5_categories = {
        "transportation": {
            "name": f"Vé xe TP.HCM & Di chuyển ({legs_summary})",
            "amount_vnd": total_transport_cost,
            "ceiling_vnd": ceilings["transit_ceiling_total"],
            "pct": round((total_transport_cost / budget_vnd) * 100, 1),
        },
        "accommodation": {
            "name": f"Lưu trú ({days - 1} đêm × {rooms_needed} phòng · {party_size} khách)",
            "amount_vnd": actual_hotel_cost,
            "ceiling_vnd": ceilings["room_ceiling_total"],
            "pct": round((actual_hotel_cost / budget_vnd) * 100, 1),
        },
        "dining": {
            "name": f"Ăn uống ({days} ngày × {party_size} người)",
            "amount_vnd": total_dining_cost,
            "ceiling_vnd": ceilings["meal_ceiling_total"],
            "pct": round((total_dining_cost / budget_vnd) * 100, 1),
        },
        "activities": {
            "name": f"Vé tham quan & Trải nghiệm ({party_size} người)",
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
    first_leg_tr = next(iter(chosen_transports_by_leg.values()), None)
    all_leg_options = [opt for leg in transport_legs_output for opt in leg["options"]]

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
            f"Lịch trình tối ưu theo mẫu {audience_template['label']} cho {party_size} người, gom cụm địa lý "
            f"({', '.join(dict.fromkeys(d['area_cluster'] for d in daily_itinerary))}) tiết kiệm ~{distance_saved_km} km. "
            f"Toàn bộ nơi lưu trú, vé xe từ TP.HCM và hoạt động đều được kiểm soát chặt trong ngân sách {budget_vnd:,.0f} VNĐ."
        ),
    }

    return {
        "status": "success",
        "trip_info": {
            "destination": destination,
            "is_two_city": is_two_city,
            "days": days,
            "party_size": party_size,
            "rooms_needed": rooms_needed,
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
        "transport_legs": transport_legs_output,
        "selected_transports_by_leg": {k: v["id"] for k, v in chosen_transports_by_leg.items()},
        "transport_options": all_leg_options,
        "selected_transport": first_leg_tr,
        "budget_breakdown": budget_breakdown_5_categories,
        "algorithm_transparency": transparency,
        "shortage_warnings": shortage_warnings,
        "packing_checklist": generate_packing_checklist(destination, is_rainy),
        "daily_itinerary": daily_itinerary,
    }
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


def infer_area_from_address(address: str, city: str) -> str:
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
