"""Entrypoint chính khởi chạy máy chủ FastAPI thống nhất cho Trợ lý Du lịch Thông minh.

Tích hợp tất cả các phân hệ:
1. Xác thực người dùng & Phân quyền (Traveler & Manager) + 1-Click Demo (F01)
2. Bộ máy Lập Lịch Trình Tối Ưu Đa Ràng Buộc (F02, F03, F04, F05, F06, F07, F08, F09)
3. Vòng lặp Khảo sát & Đánh giá chất lượng thuật toán (F10)
4. Dashboard Quản trị dữ liệu POI cho Quản trị viên (F11 / TC07)
5. Trợ lý Chatbox Hỏi Đáp Du Lịch Thông Minh (/api/chat)
6. Phục vụ Web Frontend tĩnh (HTML/CSS/JS) tại địa chỉ gốc /
"""

import asyncio
import logging
import mimetypes
from contextlib import asynccontextmanager, suppress
import os
import sys
from datetime import datetime
from pathlib import Path

mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("application/javascript", ".mjs")

# Thêm thư mục gốc dự án vào sys.path để luôn import được 'src' bất kể chạy từ đâu
ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# Tự động nạp cấu hình từ .env (Firebase API Key, APP_ENV, v.v.)
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT_DIR / ".env")
except ImportError:
    pass

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from src.backend.app.api.auth import router as auth_router
from src.backend.app.api.chat import router as chat_router
from src.backend.app.api.itinerary import TRIP_TIMEZONE, refresh_active_trip_forecasts, router as itinerary_router
from src.backend.app.api.manager import router as manager_router
from src.backend.app.api.survey import router as survey_router
from src.backend.app.api.poi_submissions import router as poi_submissions_router

async def update_trip_weather_daily():
    last_refresh = None
    while True:
        today = datetime.now(TRIP_TIMEZONE).date()
        if today != last_refresh:
            try:
                await asyncio.to_thread(refresh_active_trip_forecasts, today)
                last_refresh = today
            except Exception:
                logging.getLogger(__name__).exception("Không thể cập nhật thời tiết chuyến đi.")
        await asyncio.sleep(60)


@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(update_trip_weather_daily())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(
    lifespan=lifespan,
    title="Smart Travel Planner Assistant - Group 02",
    description="Hệ thống Trợ lý Ảo Lập Kế hoạch Du lịch Cá nhân hóa dựa trên Tư duy tính toán (Computational Thinking).",
    version="2.0.0",
)

# Cấu hình CORS để frontend tương tác mượt mà
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Auth-Status"],
)

# Đăng ký các API Routers
app.include_router(auth_router)
app.include_router(itinerary_router)
app.include_router(manager_router)
app.include_router(survey_router)
app.include_router(poi_submissions_router)
app.include_router(chat_router)


@app.get("/api/health", tags=["Health Check"])
def health_check():
    """Kiểm tra sức khỏe hệ thống."""
    return {
        "status": "healthy",
        "service": "Smart Travel Planner Engine",
        "version": "2.0.0",
        "course": "CSC10014 - Computational Thinking 2026",
    }


# Phục vụ Frontend tĩnh
frontend_dir = Path(__file__).resolve().parent.parent / "frontend"
if frontend_dir.exists():
    app.mount("/", StaticFiles(directory=str(frontend_dir), html=True), name="frontend")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("src.backend.main:app", host="127.0.0.1", port=8000, reload=True, app_dir=str(ROOT_DIR))