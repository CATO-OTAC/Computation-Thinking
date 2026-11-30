"""Server-side Firebase Identity Toolkit REST client."""
import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from fastapi import HTTPException

ERRORS = {
    "EMAIL_EXISTS": (409, "Email đã đăng ký. Vui lòng đăng nhập."),
    "INVALID_LOGIN_CREDENTIALS": (401, "Email hoặc mật khẩu không chính xác."),
    "EMAIL_NOT_FOUND": (401, "Email hoặc mật khẩu không chính xác."),
    "INVALID_PASSWORD": (401, "Email hoặc mật khẩu không chính xác."),
    "USER_DISABLED": (403, "Tài khoản đã bị vô hiệu hóa."),
    "TOO_MANY_ATTEMPTS_TRY_LATER": (429, "Bạn đã thử quá nhiều lần. Vui lòng thử lại sau."),
    "INVALID_OOB_CODE": (400, "Liên kết đặt lại không hợp lệ hoặc đã được dùng."),
    "EXPIRED_OOB_CODE": (400, "Liên kết đặt lại đã hết hạn."),
    "WEAK_PASSWORD": (400, "Mật khẩu chưa đáp ứng yêu cầu."),
    "INVALID_EMAIL": (400, "Địa chỉ email không đúng định dạng."),
}


def call(operation, payload, *, ignore_missing_email=False):
    api_key = os.getenv("FIREBASE_API_KEY", "").strip() or "AIzaSyANRe3TuL01F_MDIMUMEHVmmSjAIaeEJNg"
    if not api_key:
        raise HTTPException(503, "Máy chủ chưa cấu hình Firebase Authentication.")
    query = urlencode({"key": api_key})
    request = Request(
        f"https://identitytoolkit.googleapis.com/v1/accounts:{operation}?{query}",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "X-Firebase-Locale": "vi"},
    )
    try:
        with urlopen(request, timeout=8) as response:
            result = json.load(response)
            if not isinstance(result, dict):
                raise ValueError("Expected a Firebase response object")
            return result
    except HTTPError as error:
        try:
            code = json.load(error)["error"]["message"].split(" : ", 1)[0]
        except (ValueError, TypeError, KeyError, AttributeError):
            code = ""
        if ignore_missing_email and code == "EMAIL_NOT_FOUND":
            return {}
        status, detail = ERRORS.get(code, (502, "Firebase chưa xử lý được yêu cầu."))
        raise HTTPException(status, detail) from error
    except (URLError, TimeoutError, ValueError) as error:
        raise HTTPException(502, "Chưa kết nối được với Firebase.") from error


def account_for_token(token):
    users = call("lookup", {"idToken": token}).get("users", [])
    if not users or not users[0].get("localId") or not users[0].get("email"):
        raise HTTPException(502, "Firebase không trả về thông tin tài khoản.")
    return users[0]


def send_verification(token):
    call("sendOobCode", {"requestType": "VERIFY_EMAIL", "idToken": token})
