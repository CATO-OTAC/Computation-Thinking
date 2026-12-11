"""Traveler entry point for the existing place approval queue."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator

from src.backend.app.algorithms.planner import infer_area_from_address
from src.backend.app.api.auth import get_current_user_from_token
from src.backend.app.core.poi_submissions import add_submission, load_submissions, submission_transaction

router = APIRouter(prefix="/api/poi-submissions", tags=["Place Suggestions"])
TimeText = Annotated[str, Field(pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")]


class PlaceSuggestion(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=2, max_length=120)
    city: Literal["Đà Lạt", "Nha Trang"]
    type: Literal["Attraction", "Restaurant", "Café", "Accommodation"]
    weather_suitability: Literal["Indoor", "Outdoor", "Both"]
    new_address: str = Field(min_length=5, max_length=240)
    avg_price: int = Field(ge=0, le=100_000_000)
    open_time: TimeText | None = None
    close_time: TimeText | None = None
    link: HttpUrl | None = None
    description: str = Field(min_length=10, max_length=600)

    @model_validator(mode="after")
    def check_hours(self):
        if bool(self.open_time) != bool(self.close_time):
            raise ValueError("Hãy nhập cả giờ mở cửa và giờ đóng cửa.")
        if self.open_time and self.open_time == self.close_time:
            raise ValueError("Giờ đóng cửa phải khác giờ mở cửa.")
        return self


def traveler_id(user):
    if not user:
        raise HTTPException(401, "Bạn cần đăng nhập để gửi đề xuất.")
    if user.get("role") != "traveler":
        raise HTTPException(403, "Tính năng dành cho tài khoản du khách.")
    return str(user["id"])


def public_status(item):
    return {key: item.get(key) for key in (
        "id", "name", "city", "status", "submitted_at", "review_note"
    )}


@router.get("/mine")
def list_my_suggestions(user=Depends(get_current_user_from_token)):
    owner = traveler_id(user)
    return {"items": [public_status(item) for item in load_submissions()
                      if str(item.get("submitted_by")) == owner]}


@router.post("", status_code=201)
@submission_transaction
def submit_place(payload: PlaceSuggestion, user=Depends(get_current_user_from_token)):
    owner = traveler_id(user)
    if any(
        item.get("status") == "pending"
        and str(item.get("submitted_by")) == owner
        and item.get("city") == payload.city
        and str(item.get("name", "")).strip().casefold() == payload.name.casefold()
        and str(item.get("new_address", "")).strip().casefold() == payload.new_address.casefold()
        for item in load_submissions()
    ):
        raise HTTPException(409, "Địa điểm này đã có đề xuất đang chờ duyệt.")
    data = payload.model_dump(mode="json", exclude_none=True)
    data["area"] = infer_area_from_address(payload.new_address, payload.city)
    submission = add_submission(data, submitted_by=owner, submitted_by_name=user.get("name") or "Khách du lịch")
    return {"item": public_status(submission)}
