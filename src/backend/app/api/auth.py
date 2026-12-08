"""Travel Planner authentication endpoints backed by Firebase REST."""

import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional, Set
from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field

from src.backend.app.core.security import (
    generate_secure_token,
    validate_email_format,
    validate_password_strength,
)
from src.backend.app.core import firebase_auth
from src.backend.app.database import get_auth_repository
from src.backend.app.database.base import AuthRepositoryBase

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

# Thời hạn phiên đăng nhập và danh sách email Quản trị viên mặc định (không bị mất khi nộp/đổi máy)
SESSION_DURATION_DAYS = 7
DEMO_EMAILS = {"demo_traveler@travelplanner.vn", "demo_manager@travelplanner.vn"}
DEFAULT_MANAGER_EMAILS = frozenset({"nba.cato.otac@gmail.com"})


def get_manager_emails() -> Set[str]:
    """Trả về tập email có quyền Quản trị viên (mặc định + biến môi trường MANAGER_EMAILS)."""
    raw = os.getenv("MANAGER_EMAILS", "")
    extra = {item.strip().lower() for item in raw.split(",") if item.strip()}
    return set(DEFAULT_MANAGER_EMAILS) | extra


def resolve_role_for_email(email: str, current_role: str = "traveler") -> str:
    """Xác định vai trò hiệu lực: email quản trị luôn được cấp quyền manager."""
    normalized = (email or "").strip().lower()
    if normalized in get_manager_emails():
        return "manager"
    return current_role or "traveler"


def sync_user_role(repo: AuthRepositoryBase, user: Dict[str, Any]) -> Dict[str, Any]:
    """Đồng bộ quyền manager vào kho lưu trữ nếu email nằm trong danh sách quản trị."""
    effective_role = resolve_role_for_email(user.get("email", ""), user.get("role", "traveler"))
    if effective_role != user.get("role"):
        repo.update_role(user["id"], effective_role)
        user = {**user, "role": effective_role}
    return user


def demo_enabled():
    return os.getenv("APP_ENV", "").lower() == "development" and os.getenv("ENABLE_DEMO_LOGIN") == "1"


@router.get("/options")
def auth_options():
    return {"demo_enabled": demo_enabled()}


# ============================================================================
# Pydantic Schemas
# ============================================================================

class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=100, description="Họ và tên")
    email: str = Field(..., description="Địa chỉ email")
    password: str = Field(..., min_length=8, description="Mật khẩu")
    confirm_password: str = Field(..., min_length=8, description="Xác nhận mật khẩu")


class LoginRequest(BaseModel):
    email: str = Field(..., description="Địa chỉ email")
    password: str = Field(..., description="Mật khẩu")


class LogoutRequest(BaseModel):
    token: Optional[str] = Field(None, description="Session token (nếu không truyền qua Header)")


class ForgotPasswordRequest(BaseModel):
    email: str = Field(..., description="Địa chỉ email đã đăng ký")


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., description="Mã token đặt lại mật khẩu")
    new_password: str = Field(..., min_length=8, description="Mật khẩu mới")
    confirm_password: str = Field(..., min_length=8, description="Xác nhận mật khẩu mới")


# ============================================================================
# Helper dependency
# ============================================================================

def get_current_user_from_token(
    authorization: Optional[str] = Header(None),
    repo: AuthRepositoryBase = Depends(get_auth_repository),
) -> Optional[Dict[str, Any]]:
    """Trích xuất và xác thực token phiên từ header Authorization: Bearer <token>."""
    if not authorization:
        return None
    parts = authorization.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    token = parts[1].strip()
    session = repo.get_session(token)
    if not session:
        return None
    user = repo.get_user_by_id(session["user_id"])
    if user and (user.get("firebase_uid") or (demo_enabled() and user.get("email") in DEMO_EMAILS)):
        return sync_user_role(repo, user)
    return None


def require_manager(user=Depends(get_current_user_from_token)):
    if not user:
        raise HTTPException(401, "Bạn cần đăng nhập.")
    if user.get("role") != "manager":
        raise HTTPException(403, "Chỉ quản trị viên được dùng chức năng này.")
    return user


def profile(repo, account, name):
    intended_role = resolve_role_for_email(account["email"])
    try:
        user = repo.create_user(
            name=name,
            email=account["email"],
            hashed_password="",
            role=intended_role,
            firebase_uid=account["localId"],
        )
    except ValueError as error:
        raise HTTPException(409, "Email trùng với hồ sơ cũ. Hãy dùng email khác.") from error
    return sync_user_role(repo, user)


# ============================================================================
# API Endpoints
# ============================================================================

@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    repo: AuthRepositoryBase = Depends(get_auth_repository),
) -> Dict[str, Any]:
    """Đăng ký tài khoản người dùng mới."""
    name = payload.name.strip()
    email = payload.email.strip().lower()

    if not name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Họ và tên không được để trống.",
        )

    if not validate_email_format(email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Địa chỉ email không đúng định dạng.",
        )

    if payload.password != payload.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mật khẩu xác nhận không khớp với mật khẩu đã nhập.",
        )

    is_valid, msg = validate_password_strength(payload.password)
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=msg,
        )

    if email in DEMO_EMAILS:
        raise HTTPException(409, "Email này dành cho môi trường demo.")
    account = firebase_auth.call("signUp", {
        "email": email, "password": payload.password, "displayName": name,
        "returnSecureToken": True,
    })
    user = profile(repo, account, name)
    try:
        firebase_auth.send_verification(account["idToken"])
        verification_sent = True
    except HTTPException:
        verification_sent = False

    return {
        "success": True,
        "message": "Đăng ký thành công. Hãy xác minh email trước khi đăng nhập.",
        "verification_sent": verification_sent,
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "role": user.get("role", "traveler"),
            "created_at": user.get("created_at"),
        },
    }


@router.post("/login", status_code=status.HTTP_200_OK)
def login(
    payload: LoginRequest,
    repo: AuthRepositoryBase = Depends(get_auth_repository),
) -> Dict[str, Any]:
    """Đăng nhập hệ thống bằng email và mật khẩu."""
    email = payload.email.strip().lower()
    if email in DEMO_EMAILS:
        raise HTTPException(401, "Email hoặc mật khẩu không chính xác.")
    credentials = firebase_auth.call("signInWithPassword", {
        "email": email, "password": payload.password, "returnSecureToken": True,
    })
    account = firebase_auth.account_for_token(credentials["idToken"])
    if account.get("emailVerified") is not True:
        raise HTTPException(403, "Hãy xác minh email trước khi đăng nhập.", headers={"X-Auth-Status": "email-unverified"})
    user = profile(repo, account, account.get("displayName") or email.split("@", 1)[0])

    # Sinh session token
    token = generate_secure_token(32)
    expires_at = datetime.now(timezone.utc) + timedelta(days=SESSION_DURATION_DAYS)
    repo.create_session(token=token, user_id=user["id"], expires_at_iso=expires_at.isoformat())

    return {
        "success": True,
        "message": "Đăng nhập thành công!",
        "token": token,
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "role": user.get("role", "traveler"),
        },
    }


@router.post("/logout", status_code=status.HTTP_200_OK)
def logout(
    payload: Optional[LogoutRequest] = None,
    authorization: Optional[str] = Header(None),
    repo: AuthRepositoryBase = Depends(get_auth_repository),
) -> Dict[str, Any]:
    """Đăng xuất khỏi hệ thống và hủy phiên đăng nhập."""
    token = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split()[1].strip()
    elif payload and payload.token:
        token = payload.token.strip()

    if token:
        repo.delete_session(token)

    return {
        "success": True,
        "message": "Đăng xuất thành công.",
    }


@router.post("/resend-verification")
def resend_verification(payload: LoginRequest):
    credentials = firebase_auth.call("signInWithPassword", {
        "email": payload.email.strip().lower(), "password": payload.password,
        "returnSecureToken": True,
    })
    token = credentials["idToken"]
    if firebase_auth.account_for_token(token).get("emailVerified") is not True:
        firebase_auth.send_verification(token)
    return {"success": True, "message": "Nếu email chưa xác minh, Firebase đã gửi lại liên kết."}


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest):
    email = payload.email.strip().lower()
    if not validate_email_format(email):
        raise HTTPException(400, "Địa chỉ email không đúng định dạng.")
    firebase_auth.call("sendOobCode", {"requestType": "PASSWORD_RESET", "email": email},
                       ignore_missing_email=True)
    return {"success": True, "message": "Nếu email đã đăng ký, Firebase sẽ gửi thư đặt lại mật khẩu."}


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest):
    if payload.new_password != payload.confirm_password:
        raise HTTPException(400, "Mật khẩu xác nhận không khớp.")
    valid, message = validate_password_strength(payload.new_password)
    if not valid:
        raise HTTPException(400, message)
    firebase_auth.call("resetPassword", {"oobCode": payload.token.strip(), "newPassword": payload.new_password})
    return {"success": True, "message": "Đã đặt lại mật khẩu."}


@router.get("/me", status_code=status.HTTP_200_OK)
def get_me(
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_from_token),
) -> Dict[str, Any]:
    """Lấy thông tin người dùng hiện tại từ session token."""
    if not current_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Chưa đăng nhập hoặc phiên làm việc đã hết hạn.",
        )

    return {
        "authenticated": True,
        "user": {
            "id": current_user["id"],
            "name": current_user["name"],
            "email": current_user["email"],
            "role": current_user.get("role", "traveler"),
            "created_at": current_user.get("created_at"),
        },
    }


@router.post("/demo-traveler", status_code=status.HTTP_200_OK)
def demo_traveler_login(repo: AuthRepositoryBase = Depends(get_auth_repository)) -> Dict[str, Any]:
    """Đăng nhập một chạm vai trò Du Khách (Traveler Demo - F01)."""
    if not demo_enabled():
        raise HTTPException(404, "Không tìm thấy chức năng này.")
    email = "demo_traveler@travelplanner.vn"
    user = repo.get_user_by_email(email)
    if user and user.get("firebase_uid"):
        raise HTTPException(409, "Tài khoản demo không khả dụng.")
    if not user:
        user = repo.create_user(
            name="Khách Du Lịch Demo",
            email=email,
            hashed_password="",
            role="traveler"
        )
    
    token = generate_secure_token(32)
    expires_at = datetime.now(timezone.utc) + timedelta(days=SESSION_DURATION_DAYS)
    repo.create_session(token=token, user_id=user["id"], expires_at_iso=expires_at.isoformat())

    return {
        "success": True,
        "message": "Đăng nhập nhanh vai trò Du Khách thành công!",
        "token": token,
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "role": "traveler",
        },
    }


@router.post("/demo-manager", status_code=status.HTTP_200_OK)
def demo_manager_login(repo: AuthRepositoryBase = Depends(get_auth_repository)) -> Dict[str, Any]:
    """Đăng nhập một chạm vai trò Quản Trị Viên (Manager Demo - F01 & TC07)."""
    if not demo_enabled():
        raise HTTPException(404, "Không tìm thấy chức năng này.")
    email = "demo_manager@travelplanner.vn"
    user = repo.get_user_by_email(email)
    if user and user.get("firebase_uid"):
        raise HTTPException(409, "Tài khoản demo không khả dụng.")
    if not user:
        user = repo.create_user(
            name="Quản Trị Viên Demo",
            email=email,
            hashed_password="",
            role="manager"
        )
    
    token = generate_secure_token(32)
    expires_at = datetime.now(timezone.utc) + timedelta(days=SESSION_DURATION_DAYS)
    repo.create_session(token=token, user_id=user["id"], expires_at_iso=expires_at.isoformat())

    return {
        "success": True,
        "message": "Đăng nhập nhanh vai trò Quản Trị Viên thành công!",
        "token": token,
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "role": "manager",
        },
    }


