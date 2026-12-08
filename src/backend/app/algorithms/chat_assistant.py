from typing import Any, Dict, List, Optional

from src.backend.app.algorithms.planner import load_places_for_city


def _collect_places(destination: Optional[str]) -> List[Dict[str, Any]]:
    dest = (destination or "Đà Lạt + Nha Trang").strip()
    if "Đà Lạt" in dest and "Nha Trang" in dest:
        cities = ["Đà Lạt", "Nha Trang"]
    elif "nha trang" in dest.lower():
        cities = ["Nha Trang"]
    elif "đà lạt" in dest.lower() or "da lat" in dest.lower():
        cities = ["Đà Lạt"]
    else:
        cities = ["Đà Lạt", "Nha Trang"]

    result: List[Dict[str, Any]] = []
    for city in cities:
        try:
            for item in load_places_for_city(city):
                enriched = dict(item)
                enriched.setdefault("city", city)
                result.append(enriched)
        except Exception:
            continue
    return result


def generate_chat_response(
    message: str,
    destination: Optional[str] = None,
    budget_vnd: Optional[float] = None,
    days: Optional[int] = None,
    party_size: Optional[int] = None,
    is_rainy: Optional[bool] = None,
) -> Dict[str, Any]:
    text = (message or "").strip()
    lower = text.lower()

    if not text:
        return {
            "reply": "Bạn muốn hỏi về địa điểm ở Đà Lạt hay Nha Trang, cách chia ngân sách, hay cách xếp lịch trình ngày mưa/ngày nắng?",
            "suggestions": [
                "Gợi ý điểm đi khi trời mưa",
                "Cách tính ngân sách 5 khoản",
                "Đi 2 thành phố thì tính sao?",
            ],
        }

    places = _collect_places(destination)

    # 1. Hỏi về thời tiết mưa / điểm trong nhà
    if any(k in lower for k in ["mưa", "rain", "indoor", "trong nhà", "che"]):
        rain_friendly = [
            f"{p.get('name')} ({p.get('city')})"
            for p in places
            if str(p.get("weather_suitability", "")).lower() in {"indoor", "both"}
            and p.get("name")
        ][:5]
        spots_str = ", ".join(rain_friendly) if rain_friendly else "các quán cà phê, bảo tàng hoặc điểm có mái che"
        return {
            "reply": (
                "Khi trời mưa (is_rainy = True), hệ thống ưu tiên địa điểm có weather_suitability thuộc "
                "Indoor hoặc Both, đồng thời thêm áo mưa, ô gấp và đồ bọc chống nước vào checklist. "
                f"Một số điểm phù hợp bạn có thể tham khảo: {spots_str}."
            ),
            "suggestions": [
                "Lịch trình 1 ngày có khung giờ thế nào?",
                "Gợi ý ngân sách cho chuyến đi",
            ],
        }

    # 2. Hỏi về ngân sách / chi phí / chuyển thành phố
    if any(k in lower for k in ["ngân sách", "budget", "tiền", "chi phí", "giá", "thành phố"]):
        extra = ""
        if budget_vnd:
            extra += f" Ngân sách hiện tại của bạn là {int(budget_vnd):,} VNĐ."
        if days and party_size:
            extra += f" Quy mô dự kiến: {party_size} người, {days} ngày."
        return {
            "reply": (
                f"Hệ thống dùng các mốc tham chiếu: Lưu trú 35%, Ăn uống 25%, Vé tham quan 15%, "
                "Di chuyển 15% và Dự phòng tối thiểu 10%; điều kiện hợp lệ chính là tổng chi dự kiến "
                "không vượt ngân sách tối đa (total_projected_cost <= B_max). Với di chuyển, công thức "
                "dùng mức cơ bản 100.000 VNĐ × số người × số ngày, cộng thêm 200.000 VNĐ × số người nếu đi cả 2 thành phố."
                f"{extra}"
            ),
            "suggestions": [
                "Nếu đổi địa điểm thì giá tính sao?",
                "Gợi ý điểm đi khi trời mưa",
            ],
        }

    # 3. Hỏi về khung giờ / lịch trình / gom khu vực
    if any(k in lower for k in ["lịch trình", "khung giờ", "khu vực", "zone", "đà lạt", "nha trang"]):
        return {
            "reply": (
                "Lịch trình chia các khung giờ trong ngày (sáng, trưa, nghỉ/cà phê chiều, tối) và gom địa điểm "
                "theo cụm khu vực (ví dụ Đà Lạt chia khu Trung tâm, Tuyền Lâm, Cầu Đất – Trại Mát; Nha Trang chia "
                "Trung tâm biển và Bắc/Nam) để tránh chạy qua lại nhiều lần."
            ),
            "suggestions": [
                "Gợi ý điểm đi khi trời mưa",
                "Cách tính ngân sách 5 khoản",
            ],
        }

    # 4. Tìm kiếm nhanh theo tên / loại địa điểm
    matched = [
        f"{p.get('name')} ({p.get('city')} - {p.get('area', 'Trung tâm')})"
        for p in places
        if p.get("name") and any(word in str(p.get("name", "")).lower() or word in str(p.get("type", "")).lower() for word in lower.split() if len(word) >= 3)
    ][:4]
    if matched:
        return {
            "reply": f"Các địa điểm liên quan đến \"{text}\" trong dữ liệu hiện có: {', '.join(matched)}.",
            "suggestions": [
                "Gợi ý điểm đi khi trời mưa",
                "Cách tính ngân sách 5 khoản",
            ],
        }

    return {
        "reply": (
            f"Mình đã ghi nhận câu hỏi: \"{text}\". Bạn có thể hỏi rõ hơn về địa điểm ở Đà Lạt/Nha Trang, "
            "cách chia ngân sách, ngày mưa hay cách sắp xếp lịch trình theo ngày nhé!"
        ),
        "suggestions": [
            "Gợi ý điểm đi khi trời mưa",
            "Cách tính ngân sách 5 khoản",
            "Lịch trình 1 ngày có khung giờ thế nào?",
        ],
    }