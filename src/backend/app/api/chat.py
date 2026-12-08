from __future__ import annotations

import csv
import json
import re
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter
from pydantic import BaseModel

# Nếu main.py đã mount router với prefix="/api", đổi prefix thành "/chat"
router = APIRouter(prefix="/api/chat", tags=["Chatbot"])

SESSION_CONTEXT: Dict[str, Dict[str, Any]] = {}

DEFAULT_PLACES: List[Dict[str, Any]] = [
    # --- ĐÀ LẠT: QUÁN CÀ PHÊ ---
    {"name": "Tiệm cà phê Túi Mơ To", "city": "Đà Lạt", "area": "Cầu Đất - Trại Mát", "slot": "afternoon", "weather": "Both", "cost": 70000, "rating": 4.7, "vibe": "cà phê, săn mây, chill, sống ảo, check-in, lãng mạn, cặp đôi"},
    {"name": "Tiệm cà phê Cheo Veooo", "city": "Đà Lạt", "area": "Cầu Đất - Trại Mát", "slot": "afternoon", "weather": "Both", "cost": 65000, "rating": 4.6, "vibe": "cà phê, săn mây, chill, sống ảo, ngắm hoàng hôn, lãng mạn"},
    {"name": "Là Việt Coffee", "city": "Đà Lạt", "area": "Trung tâm", "slot": "morning", "weather": "Indoor", "cost": 55000, "rating": 4.6, "vibe": "cà phê, đặc sản, trong nhà, chill, nhộn nhịp"},
    {"name": "An Cafe Đà Lạt", "city": "Đà Lạt", "area": "Trung tâm", "slot": "afternoon", "weather": "Indoor", "cost": 60000, "rating": 4.5, "vibe": "cà phê, trong nhà, ấm cúng, lãng mạn, yên tĩnh, gia đình"},
    {"name": "Gâu Garden Café", "city": "Đà Lạt", "area": "Trung tâm", "slot": "afternoon", "weather": "Both", "cost": 75000, "rating": 4.5, "vibe": "cà phê, sân vườn, thiên nhiên, sống ảo, check-in"},

    # --- ĐÀ LẠT: QUÁN ĂN & MÓN ĂN ---
    {"name": "Lẩu gà lá é Tao Ngộ", "city": "Đà Lạt", "area": "Trung tâm", "slot": "lunch", "weather": "Indoor", "cost": 160000, "rating": 4.7, "vibe": "ẩm thực, quán ăn, món ăn, nhộn nhịp, ấm bụng, nhóm bạn"},
    {"name": "Cơm niêu Như Ngọc", "city": "Đà Lạt", "area": "Trung tâm", "slot": "lunch", "weather": "Indoor", "cost": 180000, "rating": 4.6, "vibe": "ẩm thực, quán ăn, món ăn, gia đình, nhộn nhịp"},
    {"name": "Bánh căn Nhà Chung", "city": "Đà Lạt", "area": "Trung tâm", "slot": "morning", "weather": "Indoor", "cost": 60000, "rating": 4.5, "vibe": "ẩm thực, quán ăn, món ăn, ăn sáng"},
    {"name": "Bánh ướt lòng gà Trang", "city": "Đà Lạt", "area": "Trung tâm", "slot": "lunch", "weather": "Indoor", "cost": 65000, "rating": 4.5, "vibe": "ẩm thực, quán ăn, món ăn"},
    {"name": "Nem nướng Bà Hùng", "city": "Đà Lạt", "area": "Trung tâm", "slot": "evening", "weather": "Indoor", "cost": 80000, "rating": 4.6, "vibe": "ẩm thực, quán ăn, món ăn, nhộn nhịp"},
    {"name": "Bánh tráng nướng & Sữa đậu nành Chợ Đêm", "city": "Đà Lạt", "area": "Trung tâm", "slot": "evening", "weather": "Both", "cost": 50000, "rating": 4.5, "vibe": "ẩm thực, quán ăn, món ăn, nhộn nhịp, dạo tối"},

    # --- ĐÀ LẠT: ĐIỂM THAM QUAN & VUI CHƠI ---
    {"name": "Dạo phố & ngắm đèn quanh Hồ Xuân Hương", "city": "Đà Lạt", "area": "Trung tâm", "slot": "evening", "weather": "Outdoor", "cost": 0, "rating": 4.6, "vibe": "vui chơi, dạo tối, chill, lãng mạn, check-in, cặp đôi, gia đình"},
    {"name": "Không gian dạo chơi & check-in Chợ Đêm Đà Lạt", "city": "Đà Lạt", "area": "Trung tâm", "slot": "evening", "weather": "Both", "cost": 0, "rating": 4.4, "vibe": "vui chơi, giải trí, nhộn nhịp, sôi động, dạo tối, nhóm bạn"},
    {"name": "Quảng trường Lâm Viên & Hồ Xuân Hương", "city": "Đà Lạt", "area": "Trung tâm", "slot": "morning", "weather": "Outdoor", "cost": 0, "rating": 4.6, "vibe": "check-in, sống ảo, dạo bộ, chill, thiên nhiên, gia đình, cặp đôi"},
    {"name": "Nhà thờ Con Gà (St. Nicholas Cathedral)", "city": "Đà Lạt", "area": "Trung tâm", "slot": "morning", "weather": "Both", "cost": 0, "rating": 4.5, "vibe": "kiến trúc, sống ảo, check-in, văn hóa"},
    {"name": "Hồ Tuyền Lâm & Thiền Viện Trúc Lâm", "city": "Đà Lạt", "area": "Tuyền Lâm", "slot": "morning", "weather": "Outdoor", "cost": 0, "rating": 4.7, "vibe": "chill, thiên nhiên, rừng, hồ, lãng mạn, yên tĩnh, gia đình"},
    {"name": "Đồi chè Cầu Đất & Săn mây", "city": "Đà Lạt", "area": "Cầu Đất - Trại Mát", "slot": "morning", "weather": "Outdoor", "cost": 0, "rating": 4.7, "vibe": "check-in, sống ảo, thiên nhiên, đồi, săn mây, lãng mạn, cặp đôi"},
    {"name": "Chùa Linh Phước (Chùa Ve Chai)", "city": "Đà Lạt", "area": "Cầu Đất - Trại Mát", "slot": "afternoon", "weather": "Both", "cost": 0, "rating": 4.6, "vibe": "văn hóa, kiến trúc, sống ảo, gia đình"},
    {"name": "Vườn hoa Thành phố Đà Lạt", "city": "Đà Lạt", "area": "Trung tâm", "slot": "morning", "weather": "Outdoor", "cost": 100000, "rating": 4.4, "vibe": "check-in, sống ảo, thiên nhiên, gia đình"},
    {"name": "Ga Đà Lạt", "city": "Đà Lạt", "area": "Trung tâm", "slot": "morning", "weather": "Both", "cost": 50000, "rating": 4.5, "vibe": "cổ điển, sống ảo, check-in, lãng mạn, cặp đôi"},
    {"name": "Bảo tàng Lâm Đồng", "city": "Đà Lạt", "area": "Trung tâm", "slot": "afternoon", "weather": "Indoor", "cost": 60000, "rating": 4.3, "vibe": "văn hóa, ngày mưa, yên tĩnh, gia đình"},
    {"name": "Khu du lịch Thác Datanla", "city": "Đà Lạt", "area": "Tuyền Lâm", "slot": "afternoon", "weather": "Outdoor", "cost": 150000, "rating": 4.6, "vibe": "phiêu lưu, trải nghiệm, thiên nhiên, thác, nhộn nhịp, nhóm bạn"},

    # --- NHA TRANG: QUÁN CÀ PHÊ ---
    {"name": "Rainforest Coffee Nha Trang", "city": "Nha Trang", "area": "Trung tâm biển", "slot": "afternoon", "weather": "Indoor", "cost": 60000, "rating": 4.6, "vibe": "cà phê, trong nhà, chill, yên tĩnh"},
    {"name": "Cà phê Hòn Chồng", "city": "Nha Trang", "area": "Bắc Nha Trang", "slot": "afternoon", "weather": "Both", "cost": 55000, "rating": 4.5, "vibe": "cà phê, biển, thiên nhiên, sống ảo, check-in, lãng mạn"},
    {"name": "Chillout Café Nha Trang", "city": "Nha Trang", "area": "Trung tâm biển", "slot": "evening", "weather": "Both", "cost": 70000, "rating": 4.5, "vibe": "vui chơi, cà phê, chill, nhộn nhịp, dạo tối"},

    # --- NHA TRANG: QUÁN ĂN & MÓN ĂN ---
    {"name": "Bún chả cá Mịn Nha Trang", "city": "Nha Trang", "area": "Trung tâm biển", "slot": "morning", "weather": "Indoor", "cost": 65000, "rating": 4.5, "vibe": "ẩm thực, quán ăn, món ăn, ăn sáng, local"},
    {"name": "Bánh mì chả cá & Xíu mại địa phương Nha Trang", "city": "Nha Trang", "area": "Trung tâm biển", "slot": "morning", "weather": "Both", "cost": 35000, "rating": 4.5, "vibe": "ẩm thực, quán ăn, món ăn, ăn sáng, local"},
    {"name": "Phở / Bún hải sản sáng Nha Trang", "city": "Nha Trang", "area": "Trung tâm biển", "slot": "morning", "weather": "Indoor", "cost": 60000, "rating": 4.5, "vibe": "ẩm thực, quán ăn, món ăn, ăn sáng, local"},
    {"name": "Bánh căn 51 Tô Hiến Thành", "city": "Nha Trang", "area": "Trung tâm biển", "slot": "evening", "weather": "Indoor", "cost": 70000, "rating": 4.5, "vibe": "ẩm thực, quán ăn, món ăn, local"},
    {"name": "Nem nướng Đặng Văn Quyên", "city": "Nha Trang", "area": "Trung tâm biển", "slot": "lunch", "weather": "Indoor", "cost": 90000, "rating": 4.6, "vibe": "ẩm thực, quán ăn, món ăn, nhộn nhịp, local"},
    {"name": "Hải sản Bờ Kè Tháp Bà", "city": "Nha Trang", "area": "Bắc Nha Trang", "slot": "evening", "weather": "Indoor", "cost": 220000, "rating": 4.6, "vibe": "ẩm thực, quán ăn, món ăn, hải sản, nhộn nhịp, nhóm bạn"},

    # --- NHA TRANG: ĐIỂM THAM QUAN & VUI CHƠI ---
    {"name": "Dạo công viên bờ biển Nha Trang", "city": "Nha Trang", "area": "Trung tâm biển", "slot": "evening", "weather": "Outdoor", "cost": 0, "rating": 4.5, "vibe": "vui chơi, biển, thiên nhiên, dạo tối, lãng mạn, gia đình, cặp đôi"},
    {"name": "Quảng trường 2/4 & dạo phố biển đêm", "city": "Nha Trang", "area": "Trung tâm biển", "slot": "evening", "weather": "Outdoor", "cost": 0, "rating": 4.6, "vibe": "vui chơi, giải trí, nhộn nhịp, sôi động, dạo tối, nhóm bạn"},
    {"name": "Bãi biển Trần Phú & Tháp Trầm Hương", "city": "Nha Trang", "area": "Trung tâm biển", "slot": "morning", "weather": "Outdoor", "cost": 0, "rating": 4.7, "vibe": "biển, thiên nhiên, sống ảo, check-in, gia đình, cặp đôi"},
    {"name": "Nhà thờ Núi Nha Trang (Nhà thờ Chánh tòa)", "city": "Nha Trang", "area": "Trung tâm biển", "slot": "morning", "weather": "Both", "cost": 0, "rating": 4.6, "vibe": "kiến trúc, văn hóa, sống ảo, check-in"},
    {"name": "Cầu Trần Phú & Ngắm cửa sông Cái", "city": "Nha Trang", "area": "Bắc Nha Trang", "slot": "afternoon", "weather": "Outdoor", "cost": 0, "rating": 4.4, "vibe": "check-in, sống ảo, thiên nhiên, ngắm cảnh, lãng mạn, dạo bộ"},
    {"name": "Dạo biển Bãi Dài (khu vực công cộng)", "city": "Nha Trang", "area": "Nam Nha Trang", "slot": "morning", "weather": "Outdoor", "cost": 0, "rating": 4.5, "vibe": "biển, chill, thiên nhiên, lãng mạn"},
    {"name": "Tháp Bà Ponagar", "city": "Nha Trang", "area": "Bắc Nha Trang", "slot": "morning", "weather": "Both", "cost": 30000, "rating": 4.6, "vibe": "văn hóa, lịch sử, sống ảo, gia đình"},
    {"name": "Hòn Chồng - Hòn Vợ", "city": "Nha Trang", "area": "Bắc Nha Trang", "slot": "afternoon", "weather": "Outdoor", "cost": 30000, "rating": 4.5, "vibe": "check-in, sống ảo, biển, thiên nhiên, lãng mạn, cặp đôi"},
    {"name": "Viện Hải dương học Nha Trang", "city": "Nha Trang", "area": "Nam Nha Trang", "slot": "morning", "weather": "Indoor", "cost": 40000, "rating": 4.5, "vibe": "khám phá, trong nhà, gia đình"},
    {"name": "Chợ Đêm Nha Trang & Dạo phố biển", "city": "Nha Trang", "area": "Trung tâm biển", "slot": "evening", "weather": "Both", "cost": 120000, "rating": 4.4, "vibe": "ẩm thực, quán ăn, nhộn nhịp, sôi động, dạo tối"},
    {"name": "Tắm bùn khoáng nóng I-Resort", "city": "Nha Trang", "area": "Bắc Nha Trang", "slot": "afternoon", "weather": "Both", "cost": 250000, "rating": 4.7, "vibe": "chill, thư giãn, nghỉ dưỡng, thiên nhiên, gia đình"},
    {"name": "VinWonders Nha Trang (Hòn Tre)", "city": "Nha Trang", "area": "Nam Nha Trang", "slot": "afternoon", "weather": "Both", "cost": 950000, "rating": 4.8, "vibe": "vui chơi, giải trí, nhộn nhịp, sôi động, sống ảo, nhóm bạn, gia đình"},
]

SPECIALTIES_BY_CITY: Dict[str, List[Dict[str, str]]] = {
    "Nha Trang": [
        {
            "name": "Yến sào Khánh Hòa",
            "kind": "Sản vật / quà biếu nổi bật",
            "area": "Trung tâm Nha Trang & cửa hàng chính hãng",
            "note": "Đặc sản trứ danh của vùng biển Khánh Hòa, thường chọn làm quà biếu sức khỏe.",
        },
        {
            "name": "Bánh xoài Cam Ranh & đặc sản khô biển (mực rim me, cá chỉ vàng)",
            "kind": "Đặc sản khô & món quà mang về",
            "area": "Chợ Đầm / cửa hàng đặc sản địa phương",
            "note": "Dễ đóng gói, bảo quản tiện khi di chuyển xa.",
        },
        {
            "name": "Chả cá thu Nha Trang & nem Ninh Hòa đóng gói",
            "kind": "Món đặc sản địa phương",
            "area": "Khu vực chợ địa phương & cơ sở chế biến",
            "note": "Hương vị đậm nét miền biển Khánh Hòa, có thể mua mang về hoặc dùng ngay tại quán.",
        },
        {
            "name": "Nước mắm nhĩ truyền thống Nha Trang",
            "kind": "Sản vật ẩm thực truyền thống",
            "area": "Cơ sở mắm truyền thống & cửa hàng đặc sản",
            "note": "Mang đậm nghề làm mắm lâu đời vùng biển.",
        },
    ],
    "Đà Lạt": [
        {
            "name": "Trà Atiso & cao Atiso Đà Lạt",
            "kind": "Sản vật / quà biếu nổi bật",
            "area": "Trung tâm Đà Lạt & cửa hàng đặc sản",
            "note": "Đặc sản gắn liền với cao nguyên Lâm Đồng, dễ mang về làm quà.",
        },
        {
            "name": "Mứt hoa quả sấy giòn & dâu tây / hồng treo gió",
            "kind": "Đặc sản nông sản địa phương",
            "area": "Chợ Đà Lạt & vườn/cửa hàng nông sản",
            "note": "Nên chọn mua ở địa chỉ uy tín để đảm bảo chất lượng và nguồn gốc.",
        },
        {
            "name": "Cà phê Arabica Cầu Đất đóng gói",
            "kind": "Sản vật vùng cao",
            "area": "Cầu Đất - Trại Mát & các tiệm rang xay",
            "note": "Đặc trưng của vùng đồi cao mát mẻ quanh năm.",
        },
    ],
}

POPULAR_ACTIVITIES_BY_CITY: Dict[str, List[str]] = {
    "Đà Lạt": [
        "**Săn mây & dạo đồi chè buổi sớm** (như khu vực Cầu Đất - Trại Mát hoặc hồ/đồi thoáng đãng).",
        "**Tham quan & chụp ảnh kiến trúc / cảnh quan** (Ga Đà Lạt, Nhà thờ Con Gà, Quảng trường Lâm Viên & Hồ Xuân Hương).",
        "**Ngồi cà phê ngắm view / sân vườn** và thưởng thức đồ uống ấm giữa tiết trời se lạnh.",
        "**Thưởng thức ẩm thực địa phương** (lẩu gà lá é, bánh căn, bánh ướt lòng gà, nem nướng) và dạo chơi buổi tối quanh hồ/chợ đêm.",
        "**Trải nghiệm ngoài trời & thư giãn** (Hồ Tuyền Lâm, Thiền Viện Trúc Lâm hoặc khu thác/trải nghiệm như Thác Datanla).",
    ],
    "Nha Trang": [
        "**Tắm biển, dạo bờ biển & ngắm cảnh ven biển** (Bãi biển Trần Phú, Tháp Trầm Hương, công viên bờ biển hoặc Bãi Dài).",
        "**Khám phá di tích, kiến trúc & văn hóa địa phương** (Tháp Bà Ponagar, Nhà thờ Núi, Viện Hải dương học, Hòn Chồng - Hòn Vợ).",
        "**Vui chơi giải trí & nghỉ dưỡng** (VinWonders Nha Trang, tắm bùn khoáng nóng I-Resort).",
        "**Thưởng thức món ngon biển & đặc sản địa phương** (bún chả cá, bánh căn, nem nướng, hải sản) và dạo phố biển / chợ đêm buổi tối.",
    ],
}

CITY_STAY_PER_NIGHT_PER_ROOM: Dict[str, int] = {
    "Đà Lạt": 750_000,
    "Nha Trang": 900_000,
}

SLOT_LABEL_VI: Dict[str, str] = {
    "morning": "Buổi sáng",
    "lunch": "Buổi trưa",
    "afternoon": "Buổi chiều",
    "evening": "Buổi tối",
}


def _normalize_place_row(item: Dict[str, Any]) -> Dict[str, Any]:
    raw_cost = item.get("cost", item.get("ticket_price", item.get("price", 0)))
    try:
        cost_val = int(float(str(raw_cost).replace(",", "").replace("₫", "").replace("đ", "").strip() or 0))
    except Exception:
        cost_val = 0

    raw_rating = item.get("rating", item.get("score", 4.5))
    try:
        rating_val = float(str(raw_rating).strip() or 4.5)
    except Exception:
        rating_val = 4.5

    return {
        "name": str(item.get("name", item.get("title", "Địa điểm"))).strip(),
        "city": str(item.get("city", "Đà Lạt")).strip(),
        "area": str(item.get("area", item.get("cluster", "Trung tâm"))).strip(),
        "slot": str(item.get("slot", "morning")).strip().lower(),
        "weather": str(item.get("weather", item.get("weather_suitability", "Both"))).strip(),
        "cost": max(0, cost_val),
        "rating": rating_val,
        "vibe": str(item.get("vibe", item.get("category", item.get("tags", "")))).strip(),
    }


def _load_places() -> List[Dict[str, Any]]:
    try:
        from src.backend import itinerary as itinerary_mod  # type: ignore

        for fn_name in ("get_places", "load_places", "all_places"):
            fn = getattr(itinerary_mod, fn_name, None)
            if callable(fn):
                data = fn()
                if isinstance(data, list) and len(data) >= 5:
                    return [_normalize_place_row(x if isinstance(x, dict) else vars(x)) for x in data]
    except Exception:
        pass

    root = Path(__file__).resolve().parent.parent
    candidate_files = [
        root / "data" / "places.json",
        root / "data" / "destinations.json",
        root / "src" / "data" / "places.json",
        root / "data" / "places.csv",
        root / "data" / "destinations.csv",
        root / "src" / "data" / "places.csv",
    ]
    for path in candidate_files:
        if not path.exists() or not path.is_file():
            continue
        try:
            if path.suffix.lower() == ".json":
                raw = json.loads(path.read_text(encoding="utf-8"))
                rows = raw.get("places", raw) if isinstance(raw, dict) else raw
                if isinstance(rows, list) and len(rows) >= 5:
                    return [_normalize_place_row(r) for r in rows if isinstance(r, dict)]
            elif path.suffix.lower() == ".csv":
                with path.open("r", encoding="utf-8-sig", newline="") as f:
                    rows = list(csv.DictReader(f))
                    if len(rows) >= 5:
                        return [_normalize_place_row(r) for r in rows]
        except Exception:
            continue

    return DEFAULT_PLACES


def _strip_accents(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch)).replace("đ", "d").replace("Đ", "D")


def _format_vnd(amount: int) -> str:
    return f"{int(round(amount)):,}".replace(",", ".") + " ₫"


def _extract_params(msg: str, ctx: Dict[str, Any]) -> Dict[str, Any]:
    raw_low = msg.lower().strip()
    norm = _strip_accents(raw_low)

    has_dl = "da lat" in norm or "dalat" in norm
    has_nt = "nha trang" in norm or "nhatrang" in norm

    mentioned_cities: List[str] = []
    if has_dl:
        mentioned_cities.append("Đà Lạt")
    if has_nt:
        mentioned_cities.append("Nha Trang")
    ctx["mentioned_cities"] = mentioned_cities

    if len(mentioned_cities) == 1:
        ctx["city"] = mentioned_cities[0]

    ctx["rainy"] = any(k in norm for k in ["mua", "rain", "rainy", "troi mua", "ngay mua"])

    m_nd = re.search(r"\b(\d+)\s*n\s*(\d+)\s*d\b", norm)
    if m_nd:
        d = int(m_nd.group(1))
        if 1 <= d <= 7:
            ctx["days"] = d
    else:
        m_days = re.search(r"(\d+)\s*(?:ngay|day|d)\b", norm)
        if m_days:
            d = int(m_days.group(1))
            if 1 <= d <= 7:
                ctx["days"] = d

    m_party = re.search(r"(\d+)\s*(?:nguoi|khach|thanh vien|pax|people|person)\b", norm)
    if m_party:
        p = int(m_party.group(1))
        if 1 <= p <= 30:
            ctx["party_size"] = p

    m_trieu = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:trieu|tr|m)\b", norm)
    if m_trieu:
        val = float(m_trieu.group(1).replace(",", "."))
        ctx["budget"] = int(val * 1_000_000)
    else:
        m_vnd = re.search(r"(\d{1,3}(?:[.,]\d{3}){2,}|\d{6,})", norm)
        if m_vnd:
            digits = re.sub(r"[.,]", "", m_vnd.group(1))
            if digits.isdigit() and int(digits) >= 200_000:
                ctx["budget"] = int(digits)

    return ctx


def _allocate_budget(budget: int, days: int, party_size: int) -> Dict[str, int]:
    stay = int(budget * 0.35)
    food = int(budget * 0.25)
    tickets = int(budget * 0.15)
    raw_transport = 100_000 * party_size * days
    transport = min(raw_transport, int(budget * 0.20))
    used_so_far = stay + food + tickets + transport
    contingency = max(int(budget * 0.10), budget - used_so_far)

    total = stay + food + tickets + transport + contingency
    if total > budget:
        contingency = max(0, contingency - (total - budget))
        total = stay + food + tickets + transport + contingency
        if total > budget:
            stay = max(0, stay - (total - budget))

    return {
        "stay": stay,
        "food": food,
        "tickets": tickets,
        "transport": transport,
        "contingency": contingency,
    }


def _find_place_detail_reply(norm: str, places: List[Dict[str, Any]]) -> Optional[Tuple[str, List[str]]]:
    asks_detail = any(k in norm for k in ["gia ve", "bao nhieu", "o dau", "khu nao", "buoi nao", "may gio", "thong tin"])
    if not asks_detail:
        return None

    best_match: Optional[Dict[str, Any]] = None
    best_score = 0
    for p in places:
        p_norm = _strip_accents(str(p.get("name", "")).lower())
        tokens = [
            t for t in re.split(r"[^a-z0-9]+", p_norm)
            if len(t) >= 3 and t not in {"nha", "trang", "dalat", "khu", "lich", "ca", "phe", "tiem"}
        ]
        score = sum(1 for t in tokens if t in norm)
        if score >= 2 and score > best_score:
            best_score = score
            best_match = p

    if not best_match:
        return None

    cost_val = int(best_match.get("cost", 0) or 0)
    cost_txt = "Miễn phí" if cost_val == 0 else f"~{_format_vnd(cost_val)}/người"
    slot_txt = SLOT_LABEL_VI.get(str(best_match.get("slot", "")), "Linh hoạt trong ngày")
    weather_raw = str(best_match.get("weather", "Both")).lower()
    weather_txt = (
        "Trong nhà (đi được cả ngày mưa)"
        if weather_raw == "indoor"
        else ("Phù hợp cả nắng lẫn mưa nhẹ" if weather_raw == "both" else "Ngoài trời (nên đi ngày tạnh ráo)")
    )
    rating_txt = f"{float(best_match.get('rating', 4.5)):.1f}★"

    city = str(best_match.get("city", "Đà Lạt"))
    reply = (
        f"Thông tin tham khảo về **{best_match['name']}** ({rating_txt}):\n"
        f"• **Thành phố & Khu vực:** {city} — cụm {best_match.get('area', 'Trung tâm')}\n"
        f"• **Chi phí / Giá vé dự kiến:** {cost_txt}\n"
        f"• **Khung giờ gợi ý:** {slot_txt}\n"
        f"• **Thời tiết:** {weather_txt}\n"
        f"• **Phù hợp với:** {best_match.get('vibe', 'tham quan chung')}."
    )
    return reply, [
        f"Gợi ý điểm gần cụm {best_match.get('area', 'Trung tâm')} ở {city}",
        f"Lên plan {city} 3 ngày 2 đêm",
        "Cách tính ngân sách 5 khoản",
    ]


def _is_food_place(p: Dict[str, Any]) -> bool:
    vibe_norm = _strip_accents(str(p.get("vibe", "")).lower())
    name_norm = _strip_accents(str(p.get("name", "")).lower())
    food_words = ["am thuc", "quan an", "mon an", "dac san", "hai san", "lau", "banh", "com nieu", "nem nuong", "bun", "pho"]
    return any(w in vibe_norm or w in name_norm for w in food_words)


def _build_popular_activities_reply(city: str) -> Tuple[str, List[str]]:
    acts = POPULAR_ACTIVITIES_BY_CITY.get(city, POPULAR_ACTIVITIES_BY_CITY["Đà Lạt"])
    other_city = "Nha Trang" if city == "Đà Lạt" else "Đà Lạt"
    lines = [f"Những **hoạt động phổ biến** với khách du lịch khi đến **{city}**:"]
    for idx, act in enumerate(acts, start=1):
        lines.append(f"{idx}. {act}")
    lines.append(f"\nBạn thích nhóm hoạt động nào nhất để mình gợi ý điểm cụ thể hoặc lên lịch trình ở {city}?")
    return "\n".join(lines), [
        f"Lên plan {city} 3 ngày 2 đêm",
        f"Gợi ý 5 quán ăn ngon ở {city}",
        f"Những hoạt động phổ biến cho khách du lịch {other_city}",
    ]


def _build_specialty_reply(city: str) -> Tuple[str, List[str]]:
    items = SPECIALTIES_BY_CITY.get(city, SPECIALTIES_BY_CITY["Nha Trang"])
    other_city = "Đà Lạt" if city == "Nha Trang" else "Nha Trang"
    lines = [
        f"Đặc sản nổi bật tại **{city}** (bao gồm cả món đặc sản và sản vật / quà mang về tiêu biểu):"
    ]
    for idx, sp in enumerate(items, start=1):
        lines.append(
            f"{idx}. **{sp['name']}** ({sp['kind']} · {sp['area']}) — {sp['note']}"
        )
    lines.append(f"\nBạn muốn tìm thêm **quán ăn địa phương** hay **lịch trình** tại {city} không?")
    return "\n".join(lines), [
        f"Quán ăn ngon local buổi sáng ở {city}",
        f"Đặc sản {other_city}",
        f"Lên plan {city} 3 ngày 2 đêm",
    ]


def _build_spot_list_reply(norm: str, ctx: Dict[str, Any], places: List[Dict[str, Any]]) -> Optional[Tuple[str, List[str]]]:
    if any(k in norm for k in ["lich trinh", "plan", "ke hoach", "ngay", "dem"]) or re.search(r"\b\d+\s*n\s*\d+\s*d\b", norm):
        return None

    city = ctx.get("city", "Đà Lạt")

    # Câu hỏi tổng quan về hoạt động phổ biến của khách du lịch
    if any(k in norm for k in ["hoat dong", "trai nghiem pho bien", "pho bien cho khach", "khach du lich thuong"]):
        return _build_popular_activities_reply(city)

    asks_food_venue = any(
        w in norm
        for w in ["quan an", "an ngon", "an sang", "an trua", "an toi", "am thuc", "an uong", "hai san", "lau", "banh", "bun", "nem nuong"]
    )
    if "dac san" in norm and not asks_food_venue:
        return _build_specialty_reply(city)

    topic_map: List[Tuple[str, List[str], List[str]]] = [
        ("điểm miễn phí (0 đồng)", ["mien phi", "0 dong", "khong ton ve", "free"], ["__FREE__"]),
        (
            "điểm hòa mình vào thiên nhiên",
            ["thien nhien", "hoa minh vao thien nhien", "rung", "nui", "doi", "thac", "ngam canh"],
            ["thien nhien", "bien", "ngam canh"],
        ),
        (
            "điểm vui chơi nhộn nhịp / sôi động",
            ["nhon nhip", "soi dong", "dong vui", "nao nhiet", "vui choi", "giai tri"],
            ["nhon nhip", "soi dong", "vui choi", "giai tri"],
        ),
        (
            "điểm sống ảo / check-in đẹp",
            ["song ao", "check in", "checkin", "chup anh", "view dep", "canh dep"],
            ["song ao", "check-in", "kien truc", "co dien"],
        ),
        (
            "không gian lãng mạn / hẹn hò",
            ["lang man", "hen ho", "cap doi", "nguoi yeu", "hoang hon"],
            ["lang man", "cap doi", "ngam hoang hon", "dao toi"],
        ),
        (
            "không gian chill / thư giãn",
            ["chill", "thu gian", "yen tinh", "nhe nhang", "nghi duong"],
            ["chill", "thu gian", "yen tinh", "nghi duong"],
        ),
        (
            "quán ăn / món ăn",
            ["quan an", "an ngon", "an sang", "an trua", "an toi", "am thuc", "mon an", "mon ngon", "an uong", "hai san", "lau", "banh", "dang thu", "an gi"],
            ["am thuc", "quan an", "mon an", "local"],
        ),
        ("điểm vui chơi buổi tối", ["buoi toi", "di toi", "ban dem", "cho dem"], ["__EVENING__"]),
        ("điểm vui chơi buổi sáng", ["buoi sang", "di sang", "san may"], ["__MORNING__"]),
        ("điểm vui chơi buổi chiều", ["buoi chieu", "di chieu"], ["__AFTERNOON__"]),
        ("điểm văn hóa / tâm linh", ["van hoa", "chua", "nha tho", "bao tang", "lich su"], ["văn hóa", "van hoa", "lịch sử", "lich su"]),
        ("quán cà phê", ["ca phe", "cafe", "coffee"], ["ca phe"]),
    ]

    matched_label: Optional[str] = None
    matched_tags: List[str] = []
    for label, triggers, tags in topic_map:
        if any(t in norm for t in triggers):
            matched_label = label
            matched_tags = tags
            break

    asks_list = any(k in norm for k in ["goi y", "dia diem", "cho nao", "top", "danh sach", "liet ke", "quan", "mon", "con ", "nen di", "thich "])
    if not matched_label and not asks_list:
        return None

    city_places = [
        p for p in places
        if _strip_accents(str(p.get("city", ""))).lower() == _strip_accents(city).lower()
    ] or places

    if ctx.get("rainy"):
        indoor_only = [p for p in city_places if str(p.get("weather", "")).lower() in ("indoor", "both")]
        if indoor_only:
            city_places = indoor_only

    m_count = re.search(r"\b(\d+)\s*(?:dia diem|quan|cho|diem|noi|goi y|mon)\b", norm)
    if not m_count:
        m_count = re.search(r"(?:top|goi y)\s*(\d+)\b", norm)
    limit = int(m_count.group(1)) if m_count else 5
    limit = max(2, min(limit, 10))

    wants_play_or_stroll = any(k in norm for k in ["vui choi", "giai tri", "dao", "di choi", "tham quan", "ngam"])

    requested_slot: Optional[str] = None
    if any(w in norm for w in ["buoi sang", "an sang", "di sang"]):
        requested_slot = "morning"
    elif any(w in norm for w in ["buoi trua", "an trua"]):
        requested_slot = "lunch"
    elif any(w in norm for w in ["buoi chieu", "an chieu"]):
        requested_slot = "afternoon"
    elif any(w in norm for w in ["buoi toi", "an toi", "di toi", "ban dem"]):
        requested_slot = "evening"

    filtered = city_places
    if matched_tags:
        if "__FREE__" in matched_tags:
            filtered = [p for p in city_places if int(p.get("cost", 0) or 0) == 0]
        elif "__EVENING__" in matched_tags:
            ev = [p for p in city_places if str(p.get("slot", "")).lower() == "evening"]
            if wants_play_or_stroll:
                non_food_ev = [p for p in ev if not _is_food_place(p)]
                filtered = non_food_ev if non_food_ev else ev
            else:
                filtered = ev
        elif "__MORNING__" in matched_tags:
            filtered = [p for p in city_places if str(p.get("slot", "")).lower() == "morning"]
        elif "__AFTERNOON__" in matched_tags:
            filtered = [p for p in city_places if str(p.get("slot", "")).lower() == "afternoon"]
        else:
            norm_tags = [_strip_accents(t.lower()) for t in matched_tags]
            filtered = [
                p for p in city_places
                if any(
                    nt in _strip_accents(str(p.get("vibe", "")).lower())
                    or nt in _strip_accents(str(p.get("name", "")).lower())
                    or nt in _strip_accents(str(p.get("area", "")).lower())
                    for nt in norm_tags
                )
            ]

    extra_note = ""
    if requested_slot and "__EVENING__" not in matched_tags and "__MORNING__" not in matched_tags and "__AFTERNOON__" not in matched_tags:
        slot_matches = [p for p in filtered if str(p.get("slot", "")).lower() == requested_slot]
        if slot_matches and len(slot_matches) >= limit:
            filtered = slot_matches
        elif slot_matches:
            rest = [p for p in filtered if p not in slot_matches]
            filtered = slot_matches + rest
            if len(slot_matches) < limit:
                extra_note = f" (ưu tiên đúng {SLOT_LABEL_VI[requested_slot].lower()} trước, kèm thêm gợi ý local khác trong ngày)"

    if not filtered:
        filtered = city_places

    if "san may" in norm or "hoang hon" in norm:
        filtered = sorted(
            filtered,
            key=lambda x: (
                0
                if any(
                    kw in _strip_accents((str(x.get("vibe", "")) + " " + str(x.get("area", "")) + " " + str(x.get("name", ""))).lower())
                    for kw in ["san may", "hoang hon", "cau dat", "trai mat"]
                )
                else 1,
                -float(x.get("rating", 4.5) or 4.5),
            ),
        )

    wants_cheap = any(k in norm for k in ["gia re", "re nhat", "re hon", "binh dan"])
    wants_top_rating = any(k in norm for k in ["danh gia cao", "rating", "noi tieng", "ngon nhat", "tot nhat", "hang dau", "dang thu"])

    sort_note = ""
    if wants_cheap:
        filtered = sorted(filtered, key=lambda x: (int(x.get("cost", 0) or 0), -float(x.get("rating", 4.5) or 4.5)))
        sort_note = " (ưu tiên giá rẻ)"
    elif wants_top_rating:
        filtered = sorted(filtered, key=lambda x: float(x.get("rating", 4.5) or 4.5), reverse=True)
        sort_note = " (ưu tiên đánh giá cao)"

    picked = filtered[:limit]
    slot_suffix = f" · {SLOT_LABEL_VI[requested_slot].lower()}" if requested_slot and requested_slot not in norm else ""
    title_topic = (matched_label or "địa điểm nổi bật") + slot_suffix
    lines = [f"Gợi ý **{len(picked)} {title_topic}** tại **{city}**{sort_note}{extra_note}:"]
    for idx, p in enumerate(picked, start=1):
        cost_val = int(p.get("cost", 0) or 0)
        cost_txt = "Miễn phí" if cost_val == 0 else f"~{_format_vnd(cost_val)}/người"
        rating_val = float(p.get("rating", 4.5) or 4.5)
        lines.append(
            f"{idx}. **{p['name']}** ({rating_val:.1f}★ · {p.get('area', 'Trung tâm')}) — {cost_txt}."
        )

    other_city = "Nha Trang" if city == "Đà Lạt" else "Đà Lạt"
    lines.append(f"\nBạn muốn mình ghép các gợi ý này vào **lịch trình theo ngày** ở {city} không?")
    return "\n".join(lines), [
        f"Lên plan {city} 3 ngày 2 đêm",
        f"Gợi ý 3 quán cà phê ở {other_city}",
        "Gợi ý điểm miễn phí 0 đồng",
    ]


def _build_checklist_reply(ctx: Dict[str, Any]) -> Tuple[str, List[str]]:
    city = ctx.get("city", "Đà Lạt")
    rainy = bool(ctx.get("rainy", False))
    if city == "Nha Trang":
        items = [
            "Đồ bơi, kính râm, mũ rộng vành và kem chống nắng SPF 50+",
            "Dép đi biển/sandal chống trượt và túi chống nước cho điện thoại",
            "Áo khoác mỏng chống nắng ban ngày & đồ thoải mái dạo chợ đêm",
        ]
    else:
        items = [
            "Áo khoác ấm / áo len (nhiệt độ Đà Lạt se lạnh vào sáng sớm và tối muộn)",
            "Giày thể thao đế bám tốt để đi dốc, đồi chè hoặc thác",
            "Dưỡng ẩm, son dưỡng và pin sạc dự phòng khi chụp ảnh cả ngày",
        ]
    if rainy:
        items.insert(0, "Áo mưa bộ/áo khoác trượt nước, ô gấp gọn và bọc giày chống ướt")

    reply = (
        f"Gợi ý **checklist hành lý** khi đi **{city}**{' (dự báo có mưa)' if rainy else ''}:\n"
        + "\n".join(f"• {it}" for it in items)
    )
    return reply, [
        f"Lên plan {city} 3 ngày 2 đêm",
        f"Gợi ý điểm đi {city} khi trời mưa",
        "Cách tính ngân sách 5 khoản",
    ]


def _simulate_city_trip(
    city: str,
    days: int,
    party: int,
    budget: int,
    rainy: bool,
    places: List[Dict[str, Any]],
) -> Dict[str, Any]:
    alloc = _allocate_budget(budget, days, party)
    city_places = [
        p for p in places
        if _strip_accents(str(p.get("city", ""))).lower() == _strip_accents(city).lower()
    ] or places

    if rainy:
        filtered = [p for p in city_places if str(p.get("weather", "")).lower() in ("indoor", "both")]
        if len(filtered) >= 3:
            city_places = filtered

    per_person_ticket_cap = max(250_000, alloc["tickets"] // max(party, 1))
    affordable_places = [
        p for p in city_places
        if str(p.get("slot", "")).lower() in ("lunch", "evening")
        or int(p.get("cost", 0) or 0) <= per_person_ticket_cap
    ]
    if len(affordable_places) >= 4:
        city_places = affordable_places

    def _pick_by_slot(slot_name: str, idx: int) -> Dict[str, Any]:
        slot_items = [p for p in city_places if str(p.get("slot", "")).lower() == slot_name]
        pool = slot_items if slot_items else city_places
        return pool[idx % len(pool)]

    day_plans: List[str] = []
    activity_food_total = 0

    for d in range(1, days + 1):
        chosen_names: List[str] = []
        day_stops: List[str] = []
        for label, slot_name in [
            ("Sáng", "morning"),
            ("Trưa", "lunch"),
            ("Chiều", "afternoon"),
            ("Tối", "evening"),
        ]:
            item = _pick_by_slot(slot_name, d - 1)
            name = str(item.get("name", "Địa điểm"))
            if name in chosen_names:
                alt = next((x for x in city_places if str(x.get("name", "")) not in chosen_names), item)
                name = str(alt.get("name", name))
                item = alt
            chosen_names.append(name)

            unit_cost = int(item.get("cost", 0) or 0)
            activity_food_total += unit_cost * party
            cost_txt = "Miễn phí" if unit_cost == 0 else f"{_format_vnd(unit_cost)}/người"
            day_stops.append(f"{label}: {name} ({cost_txt})")

        day_plans.append(f"  - **Ngày {d}:** " + " → ".join(day_stops) + ".")

    nights = max(days - 1, 1)
    rooms = max((party + 1) // 2, 1)
    est_stay = min(alloc["stay"], CITY_STAY_PER_NIGHT_PER_ROOM.get(city, 800_000) * nights * rooms)
    est_transport = alloc["transport"]
    est_total = est_stay + est_transport + activity_food_total
    remaining = budget - est_total

    return {
        "city": city,
        "alloc": alloc,
        "day_plans": day_plans,
        "est_stay": est_stay,
        "est_transport": est_transport,
        "activity_food_total": activity_food_total,
        "est_total": est_total,
        "remaining": remaining,
    }


def _build_comparison_reply(ctx: Dict[str, Any], places: List[Dict[str, Any]]) -> Tuple[str, List[str]]:
    days = ctx.get("days", 3)
    party = ctx.get("party_size", 2)
    budget = ctx.get("budget", 9_000_000)
    rainy = bool(ctx.get("rainy", False))

    dl = _simulate_city_trip("Đà Lạt", days, party, budget, rainy, places)
    nt = _simulate_city_trip("Nha Trang", days, party, budget, rainy, places)

    diff = abs(nt["est_total"] - dl["est_total"])
    cheaper = "Đà Lạt" if dl["est_total"] <= nt["est_total"] else "Nha Trang"
    pricier = "Nha Trang" if cheaper == "Đà Lạt" else "Đà Lạt"

    lines = [
        f"So sánh chi phí dự kiến cho **{party} người**, **{days} ngày {max(days - 1, 0)} đêm** với ngân sách **{_format_vnd(budget)}**:",
        f"\n1. **Đà Lạt** (tổng dự kiến **~{_format_vnd(dl['est_total'])}**, dư quỹ **{_format_vnd(dl['remaining'])}**):",
        f"   • Lưu trú ({max(days - 1, 1)} đêm): ~{_format_vnd(dl['est_stay'])} | Ăn uống & vé tham quan: ~{_format_vnd(dl['activity_food_total'])} | Di chuyển nội thành: ~{_format_vnd(dl['est_transport'])}.",
        f"\n2. **Nha Trang** (tổng dự kiến **~{_format_vnd(nt['est_total'])}**, dư quỹ **{_format_vnd(nt['remaining'])}**):",
        f"   • Lưu trú ({max(days - 1, 1)} đêm): ~{_format_vnd(nt['est_stay'])} | Ăn uống & vé tham quan: ~{_format_vnd(nt['activity_food_total'])} | Di chuyển nội thành: ~{_format_vnd(nt['est_transport'])}.",
        f"\n→ **Kết luận:** Chọn **{cheaper}** sẽ tiết kiệm hơn **{pricier}** khoảng **{_format_vnd(diff)}** (chưa tính vé xe/máy bay di chuyển tới thành phố).",
        f"\nBạn muốn mình xuất chi tiết lịch trình **{cheaper}** hay **{pricier}**?",
    ]

    return "\n".join(lines), [
        f"Lên chi tiết lịch trình {cheaper} {days}N{max(days - 1, 0)}Đ",
        f"Lên chi tiết lịch trình {pricier} {days}N{max(days - 1, 0)}Đ",
        "Cách tính ngân sách 5 khoản",
    ]


def _build_itinerary_reply(ctx: Dict[str, Any], places: List[Dict[str, Any]]) -> Tuple[str, List[str]]:
    city = ctx.get("city", "Đà Lạt")
    days = ctx.get("days", 3)
    party = ctx.get("party_size", 2)
    budget = ctx.get("budget", 10_000_000)
    rainy = bool(ctx.get("rainy", False))

    sim = _simulate_city_trip(city, days, party, budget, rainy, places)
    alloc = sim["alloc"]
    other_city = "Nha Trang" if city == "Đà Lạt" else "Đà Lạt"

    weather_note = " (chế độ ngày mưa — ưu tiên điểm trong nhà/có mái che)" if rainy else ""
    lines: List[str] = [
        f"Gợi ý kế hoạch **{city}** cho **{party} người**, **{days} ngày {max(days - 1, 0)} đêm**, "
        f"ngân sách **{_format_vnd(budget)}**{weather_note}:",
        f"\n• **Phân bổ ngân sách 5 khoản:** Lưu trú ~{_format_vnd(alloc['stay'])} (35%), "
        f"Ăn uống ~{_format_vnd(alloc['food'])} (25%), Vé/hoạt động ~{_format_vnd(alloc['tickets'])} (15%), "
        f"Di chuyển ~{_format_vnd(alloc['transport'])}, Dự phòng an toàn ~{_format_vnd(alloc['contingency'])}.",
        "\n• **Lịch trình tham khảo theo ngày:**",
        *sim["day_plans"],
        f"\n• **Ước tính thực chi theo các điểm trên:** ~{_format_vnd(sim['est_total'])} "
        f"(còn dư ~{_format_vnd(sim['remaining'])} cho mua sắm/phát sinh).",
    ]

    if rainy:
        lines.append("• **Lưu ý ngày mưa:** Mang theo áo mưa, ô gấp và đồ bọc chống nước cho thiết bị.")

    return "\n".join(lines), [
        f"Đổi sang {other_city} cùng ngân sách",
        f"Gợi ý 5 quán ăn ngon ở {city}",
        f"Gợi ý {city} khi trời mưa",
    ]


def _generate_smart_reply(message: str, ctx: Dict[str, Any], places: List[Dict[str, Any]]) -> Tuple[str, List[str]]:
    raw = message.strip()
    norm = _strip_accents(raw.lower())
    words = set(re.findall(r"[a-z0-9]+", norm))

    # 1. Tạm biệt
    if words & {"bye", "goodbye", "tam", "biet", "pp", "bai"} or any(
        p in norm for p in ["tam biet", "hen gap lai", "di day", "nghi nhe"]
    ):
        return (
            "Chào tạm biệt bạn! Chúc bạn có một chuyến đi thật vui, an toàn và nhiều kỷ niệm đẹp. Khi nào cần lên kế hoạch tiếp cứ quay lại gọi mình nhé!",
            [
                "Lên plan Đà Lạt 3 ngày 2 đêm cho 2 người, ngân sách 10 triệu",
                "Lên plan Nha Trang 3 ngày 2 đêm cho 2 người, ngân sách 9 triệu",
            ],
        )

    # 2. Cảm ơn
    if any(p in norm for p in ["cam on", "cảm ơn", "thank", "thanks", "tks", "ty"]):
        city = ctx.get("city", "Đà Lạt")
        return (
            f"Rất vui được hỗ trợ bạn! Nếu cần chỉnh thêm điểm ăn uống, quán cà phê hay so sánh chi phí chuyến đi **{city}**, bạn cứ nhắn tiếp cho mình nhé.",
            [
                f"Gợi ý 5 quán ăn ngon ở {city}",
                f"Lên plan {city} 3 ngày 2 đêm cho 2 người, ngân sách 10 triệu",
                "So sánh Đà Lạt và Nha Trang với 9 triệu",
            ],
        )

    # 3. Chào hỏi
    is_greeting = (
        bool(words & {"hi", "hello", "hey", "chao", "alo", "yo"})
        and not any(k in norm for k in ["plan", "lich trinh", "ke hoach", "so sanh", "gia ve", "quan an", "ca phe", "mien phi"])
        and not re.search(r"\b\d+\s*n\s*\d+\s*d\b", norm)
    )
    if is_greeting:
        city = ctx.get("city", "Đà Lạt")
        return (
            f"Xin chào! Mình là trợ lý du lịch cho **Đà Lạt** và **Nha Trang**. "
            f"Mình có thể giúp bạn lên lịch trình theo ngày, tìm quán ăn/quán cà phê/điểm miễn phí, so sánh chi phí 2 nơi hoặc lọc điểm khi trời mưa.\n"
            f"Bạn dự định đi đâu, mấy ngày và ngân sách khoảng bao nhiêu?",
            [
                "Lên plan Đà Lạt 3 ngày 2 đêm cho 2 người, ngân sách 10 triệu",
                "So sánh Đà Lạt và Nha Trang với 9 triệu",
                f"3 quán cà phê ở {city} có lượt đánh giá cao",
            ],
        )

    # 4. Chi tiết 1 địa điểm cụ thể
    detail_res = _find_place_detail_reply(norm, places)
    if detail_res:
        return detail_res

    # 5. Hành lý / checklist
    if any(k in norm for k in ["mang gi", "chuan bi", "hanh ly", "checklist", "mac gi"]):
        return _build_checklist_reply(ctx)

    # 6. Danh sách địa điểm / hoạt động / đặc sản theo chủ đề / vibe / khung giờ / giá / rating
    spot_res = _build_spot_list_reply(norm, ctx, places)
    if spot_res:
        return spot_res

    # 7. So sánh giữa Đà Lạt và Nha Trang
    mentioned = ctx.get("mentioned_cities", [])
    is_compare = (
        len(mentioned) >= 2
        or any(k in norm for k in ["so sanh", "tiet kiem hon", "re hon", "dat hon", "hay la"])
    )
    if is_compare:
        return _build_comparison_reply(ctx, places)

    # 8. Câu hỏi thuần về phân bổ ngân sách
    is_pure_budget_question = (
        any(k in norm for k in ["ngan sach", "chia tien", "5 khoan", "budget", "chi phi", "cach tinh"])
        and not any(k in norm for k in ["plan", "lich trinh", "ke hoach", "goi y", "di dau", "chi tiet"])
    )
    if is_pure_budget_question:
        budget = ctx.get("budget", 10_000_000)
        days = ctx.get("days", 3)
        party = ctx.get("party_size", 2)
        alloc = _allocate_budget(budget, days, party)
        return (
            f"Hệ thống phân bổ ngân sách theo **5 khoản** và giữ tổng chi dự kiến không vượt quá trần ngân sách bạn đặt.\n"
            f"Với mức **{_format_vnd(budget)}** cho **{party} người** trong **{days} ngày**:\n"
            f"• **Lưu trú (35%):** ~{_format_vnd(alloc['stay'])}\n"
            f"• **Ăn uống (25%):** ~{_format_vnd(alloc['food'])}\n"
            f"• **Vé & hoạt động (15%):** ~{_format_vnd(alloc['tickets'])}\n"
            f"• **Di chuyển:** ~{_format_vnd(alloc['transport'])} (100.000 ₫ × số người × số ngày, có giới hạn theo trần)\n"
            f"• **Quỹ dự phòng (tối thiểu 10%):** ~{_format_vnd(alloc['contingency'])}.",
            [
                "Lên plan Đà Lạt 3N2Đ ngân sách 10 triệu",
                "Lên plan Nha Trang 3N2Đ ngân sách 8 triệu",
                "So sánh Đà Lạt và Nha Trang",
            ],
        )

    # 9. Gợi ý điểm ngày mưa
    if ctx.get("rainy") and not any(k in norm for k in ["plan", "lich trinh", "ke hoach", "chi tiet"]):
        city = ctx.get("city", "Đà Lạt")
        city_places = [
            p for p in places
            if _strip_accents(str(p.get("city", ""))).lower() == _strip_accents(city).lower()
        ]
        indoor_places = [p for p in city_places if str(p.get("weather", "")).lower() in ("indoor", "both")]
        names = [str(p.get("name")) for p in indoor_places[:5]]
        sample_str = ", ".join(names) if names else "các quán cà phê có mái che, bảo tàng và quán ăn trong nhà"
        return (
            f"Nếu gặp mưa ở **{city}**, hệ thống sẽ ưu tiên các địa điểm **trong nhà hoặc có mái che** để chuyến đi không bị gián đoạn.\n"
            f"• **Gợi ý điểm phù hợp tại {city}:** {sample_str}.\n"
            f"• **Chuẩn bị:** Áo mưa, ô gấp và đồ bọc chống nước cho điện thoại.",
            [
                f"Lên plan {city} ngày mưa 3 ngày 2 đêm",
                "So sánh Đà Lạt và Nha Trang",
                "Cách tính ngân sách 5 khoản",
            ],
        )

    # 10. Lên lịch trình chi tiết
    has_plan_intent = any(
        k in norm
        for k in [
            "plan", "lich trinh", "ke hoach",
            "days", "ngay", "dem", "da lat", "dalat", "nha trang", "nhatrang"
        ]
    ) or bool(re.search(r"\b\d+\s*n\s*\d+\s*d\b", norm))
    if has_plan_intent:
        return _build_itinerary_reply(ctx, places)

    city = ctx.get("city", "Đà Lạt")
    return (
        f"Mình chưa nắm rõ ý của câu: *\"{raw}\"*.\n"
        f"Bạn có thể hỏi mình theo các kiểu sau:\n"
        f"• *\"3 quán cà phê ở {city} có lượt đánh giá cao\"*\n"
        f"• *\"Lên plan {city} 3 ngày 2 đêm cho 2 người, ngân sách 10 triệu\"*\n"
        f"• *\"Với 9 triệu đi 2 người 3 ngày 2 đêm thì Nha Trang hay Đà Lạt tiết kiệm hơn?\"*",
        [
            f"3 quán cà phê ở {city} có lượt đánh giá cao",
            f"Lên plan {city} 3 ngày 2 đêm cho 2 người, ngân sách 10 triệu",
            "So sánh Đà Lạt và Nha Trang với 9 triệu",
        ],
    )


class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = "default"
    context: Optional[Dict[str, Any]] = None


class ChatResponse(BaseModel):
    reply: str
    suggestions: List[str]
    context: Dict[str, Any]


@router.post("", response_model=ChatResponse)
async def chat_endpoint(req: ChatRequest) -> ChatResponse:
    sid = (req.session_id or "default").strip() or "default"
    ctx = SESSION_CONTEXT.setdefault(
        sid,
        {
            "city": "Đà Lạt",
            "days": 3,
            "party_size": 2,
            "budget": 10_000_000,
            "rainy": False,
        },
    )

    if isinstance(req.context, dict):
        for k in ("city", "days", "party_size", "budget"):
            if req.context.get(k) is not None:
                ctx[k] = req.context[k]

    _extract_params(req.message or "", ctx)
    places = _load_places()
    reply, suggestions = _generate_smart_reply(req.message or "", ctx, places)
    return ChatResponse(reply=reply, suggestions=suggestions, context=dict(ctx))