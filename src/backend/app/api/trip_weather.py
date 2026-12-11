"""Hourly forecasts and optional indoor alternatives for a saved trip."""

import json
import os
from concurrent.futures import ThreadPoolExecutor
import re
from datetime import date, datetime, timedelta
from functools import lru_cache
from urllib.error import HTTPError
from zoneinfo import ZoneInfo
from urllib.parse import urlencode
from urllib.request import urlopen

from fastapi import HTTPException

from src.backend.app.algorithms import planner

CITY_COORDINATES = {"Đà Lạt": (11.94, 108.44), "Nha Trang": (12.24, 109.19)}
LEAD_DAYS = 5
LOCAL_TIMEZONE = ZoneInfo("Asia/Ho_Chi_Minh")


def _coordinates(place):
    try:
        lat, lng = float(place["lat"]), float(place["lng"])
        if -90 <= lat <= 90 and -180 <= lng <= 180 and (lat, lng) != (0, 0):
            return round(lat, 3), round(lng, 3)
    except (KeyError, TypeError, ValueError):
        pass
    return None


@lru_cache(maxsize=1024)
def _point_forecast(point, forecast_date):
    key = os.getenv("OPENWEATHER_API_KEY", "").strip()
    if not key:
        raise HTTPException(503, "Máy chủ chưa cấu hình API dự báo OpenWeather.")

    lat, lng = point
    query = urlencode({"lat": lat, "lon": lng, "appid": key, "units": "metric"})
    try:
        with urlopen("https://api.openweathermap.org/data/2.5/forecast?" + query, timeout=8) as response:
            data = json.load(response)
    except HTTPError as exc:
        if exc.code in (401, 403):
            raise HTTPException(503, "OpenWeather chưa chấp nhận API key của máy chủ.") from None
        raise HTTPException(503, "Tạm thời không tải được dự báo OpenWeather.") from None
    except (OSError, ValueError):
        raise HTTPException(503, "Tạm thời không tải được dự báo OpenWeather.") from None

    samples = []
    for entry in data["list"]:
        time = datetime.fromtimestamp(entry["dt"], LOCAL_TIMEZONE).replace(tzinfo=None)
        codes = [condition["id"] for condition in entry.get("weather", [])]
        probability = entry.get("pop")
        gust = entry.get("wind", {}).get("gust")
        samples.append((time, (codes, entry.get("main", {}).get("temp"),
                               round(probability * 100) if probability is not None else None,
                               gust * 3.6 if gust is not None else None)))
    return samples


def _alert(hours):
    conditions = set()
    for codes, temperature, probability, gusts in hours:
        if any(200 <= code < 300 or code in (771, 781) for code in codes) or (gusts is not None and gusts >= 60):
            conditions.add("Dông hoặc gió giật mạnh")
        if any(200 <= code < 600 for code in codes) or (probability is not None and probability >= 65):
            conditions.add("Có khả năng mưa")
        if temperature is not None and (temperature >= 36 or temperature <= 10):
            conditions.add("Nhiệt độ cao hoặc thấp bất thường")
    return sorted(conditions)


def _alternatives(places, origin, planned_names, start, end):
    nearby = []
    for candidate in places:
        point = _coordinates(candidate)
        name = candidate.get("name")
        if not point or not name or name in planned_names or candidate.get("weather_suitability") != "Indoor":
            continue
        if candidate.get("type") in ("Accommodation", "Hotel", "Transport"):
            continue
        if candidate.get("open_time", "00:00")[:5] > start or candidate.get("close_time", "23:59")[:5] < end:
            continue
        distance = planner.calculate_haversine(*origin, *point)
        if distance <= 5:
            nearby.append((distance, candidate))
    details = []
    seen_names = set()
    for distance, place in sorted(nearby, key=lambda entry: (entry[0], entry[1]["name"])):
        if place["name"] in seen_names:
            continue
        seen_names.add(place["name"])
        details.append({
            **{key: place.get(key) for key in (
                "name", "type", "description", "open_time", "close_time", "avg_price", "rating"
            )},
            "address": place.get("new_address") or place.get("old_address"),
            "distance_km": round(distance, 2),
        })
        if len(details) == 3:
            break
    return details


def _packing_items(activity, city, start, hours):
    place = activity.get("place") or {}
    # Match the place name and activity text so café stops do not inherit beach or hiking gear just from the city.
    text = " ".join(str(value or "") for value in (
        place.get("name"), activity.get("category"), place.get("description")
    )).casefold()
    is_outdoor = place.get("weather_suitability") != "Indoor"
    beach = any(word in text for word in ("bãi biển", "tắm biển", "beach", "snorkel", "lặn biển"))
    hiking = any(word in text for word in ("leo núi", "trekking", "hiking", "langbiang", "đỉnh núi", "mountain"))
    temperatures = [sample[1] for sample in hours if sample[1] is not None]
    conditions = _alert(hours)
    if "Có khả năng mưa" in conditions:
        yield "raincoat", "Áo mưa gọn nhẹ", "Có khả năng mưa trong khung giờ hoạt động hoặc di chuyển."
    if is_outdoor and (beach or hiking or (temperatures and max(temperatures) >= 28)) and "08:00" <= start < "17:00":
        yield "sunscreen", "Kem chống nắng và mũ", "Dùng khi tham gia hoạt động ngoài trời ban ngày."
    if temperatures and city == "Đà Lạt" and start >= "17:00" and min(temperatures) <= 18:
        yield "warm-layer", "Áo ấm mỏng", "Dự báo Đà Lạt buổi tối từ 18 °C trở xuống."
    if hiking and is_outdoor:
        yield "trail-shoes", "Giày bám tốt và nước uống", "Dành cho lịch đi bộ hoặc leo núi."
    if beach and is_outdoor:
        yield "beach-gear", "Khăn nhanh khô và túi chống nước", "Dành cho hoạt động ở biển."


def _slot_forecast(samples, day, start, end):
    slot_start = datetime.fromisoformat(f"{day}T{start}")
    slot_end = datetime.fromisoformat(f"{day}T{end}")
    if slot_end <= slot_start:
        slot_end += timedelta(days=1)
    half_step = timedelta(minutes=90)
    return [values for time, values in samples if time - half_step < slot_end and time + half_step > slot_start]


def _open_during(place, start, end):
    opening = str(place.get("open_time") or "")[:5]
    closing = str(place.get("close_time") or "")[:5]
    return bool(opening and closing and opening <= start < end <= closing)


def _suggest_schedule_swap(slot, slots, itinerary, forecasts, now):
    day, _, _, point, (start, end), space, day_index, activity_index = slot
    if space != "Outdoor" or datetime.fromisoformat(f"{day}T{start}") < now:
        return None

    activities = itinerary[day_index]["activities"]
    affected = activities[activity_index]
    for other in slots:
        other_day, _, other_name, other_point, (later_start, later_end), other_space, other_day_index, other_index = other
        if other_day_index != day_index or other_space != "Indoor" or later_start < end:
            continue
        indoor = activities[other_index]
        # Keep meals, transfers and accommodation in their original slots.
        if affected["place"].get("type") != "Attraction" or indoor["place"].get("type") not in ("Attraction", "Café", "Cafe"):
            continue
        if not _open_during(affected["place"], later_start, later_end) or not _open_during(indoor["place"], start, end):
            continue
        outdoor_later = _slot_forecast(forecasts[point], other_day, later_start, later_end)
        indoor_earlier = _slot_forecast(forecasts[other_point], day, start, end)
        if not outdoor_later or not indoor_earlier or _alert(outdoor_later):
            continue
        if "Dông hoặc gió giật mạnh" in _alert(indoor_earlier):
            continue
        return {"activity_index": other_index, "place": other_name, "time": f"{later_start}–{later_end}"}
    return None


def forecast_for_trip(trip, today, *, today_only=False):
    try:
        start_date = date.fromisoformat(trip.get("start_date", ""))
    except (TypeError, ValueError):
        return {"status": "missing_dates"}

    days_until_start = (start_date - today).days
    if today_only and days_until_start > 0:
        return {"status": "upcoming"}
    if days_until_start > LEAD_DAYS:
        return {"status": "countdown", "days_until_start": days_until_start, "lead_days": LEAD_DAYS}

    itinerary = trip["itinerary_data"].get("daily_itinerary", [])
    slots = []
    planned_names = set()
    city_places = {}
    for index, day in enumerate(itinerary):
        day_date = start_date + timedelta(days=index)
        if not today <= day_date <= today + timedelta(days=0 if today_only else LEAD_DAYS):
            continue
        city = day.get("city")
        for activity_index, activity in enumerate(day.get("activities", [])):
            place = activity.get("place") or {}
            name = place.get("name")
            times = re.findall(r"(?:[01]\d|2[0-3]):[0-5]\d", str(activity.get("time", "")))
            if not name or len(times) < 2 or activity.get("role") == "REST":
                continue
            planned_names.add(name)
            point = _coordinates(place)
            if point is None and city in CITY_COORDINATES:
                if city not in city_places:
                    city_places[city] = planner.load_places_for_city(city)
                match = next((entry for entry in city_places[city]
                              if str(entry.get("name", "")).casefold() == str(name).casefold()), {})
                point = _coordinates(match) or CITY_COORDINATES[city]
            if point:
                slots.append((day_date.isoformat(), city, name, point, times[:2], place.get("weather_suitability"), index, activity_index))

    if not slots:
        return {"status": "unavailable"}

    try:
        points = sorted({slot[3] for slot in slots})
        with ThreadPoolExecutor(max_workers=4) as pool:
            forecasts = dict(zip(points, pool.map(lambda point: _point_forecast(point, today), points)))
    except (ValueError, KeyError, TypeError, OverflowError):
        raise HTTPException(503, "Dữ liệu dự báo OpenWeather không hợp lệ.") from None

    alerts = []
    summaries = {}
    packing = {}
    now = datetime.now(LOCAL_TIMEZONE).replace(tzinfo=None)
    for slot in slots:
        day, city, name, point, (start, end), space, day_index, activity_index = slot
        hours = _slot_forecast(forecasts[point], day, start, end)
        if not hours:
            continue
        daily = summaries.setdefault(day, {"temperatures": [], "rain": []})
        daily["temperatures"].extend(sample[1] for sample in hours if sample[1] is not None)
        daily["rain"].extend(sample[2] for sample in hours if sample[2] is not None)
        if not today_only:
            activity = itinerary[day_index]["activities"][activity_index]
            for key, title, reason in _packing_items(activity, city, start, hours):
                item = packing.setdefault(key, {"id": key, "title": title, "reason": reason, "dates": []})
                if day not in item["dates"]:
                    item["dates"].append(day)
        conditions = _alert(hours)
        if not conditions or (today_only and "Có khả năng mưa" not in conditions):
            continue
        suggestions = []
        can_change = space != "Indoor" and "Dông hoặc gió giật mạnh" not in conditions
        if city in CITY_COORDINATES and can_change:
            if city not in city_places:
                city_places[city] = planner.load_places_for_city(city)
            suggestions = _alternatives(city_places[city], point, planned_names, start, end)
        swap = _suggest_schedule_swap(slot, slots, itinerary, forecasts, now) if today_only and can_change else None
        alerts.append({"date": day, "time": f"{start}–{end}", "place": name,
                       "conditions": conditions, "alternatives": [place["name"] for place in suggestions],
                       "alternative_places": suggestions, "city": city, "day_index": day_index,
                       "activity_index": activity_index, "can_change": can_change, "schedule_swap": swap})
    days = [
        {"date": day, "min": min(values["temperatures"], default=None),
         "max": max(values["temperatures"], default=None), "rain": max(values["rain"], default=None)}
        for day, values in summaries.items()
    ]
    return {"status": "ready" if days else "unavailable", "updated_on": today.isoformat(), "days": days, "alerts": alerts, "packing": list(packing.values())}
