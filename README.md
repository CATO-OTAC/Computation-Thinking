# Smart Travel Planner Assistant (Group 02)
**Môn học:** CSC10014 - Tư duy tính toán (Computational Thinking) / Năm học 2026  
**Nhóm thực hiện:** Group 02  
**Đề tài:** Hệ thống Trợ lý Lập lịch trình Du lịch Cá nhân hóa (Đà Lạt & Nha Trang)  

---

## 👥 THÀNH VIÊN NHÓM (TEAM MEMBERS)

| STT | Họ và Tên | Mã số sinh viên | Vai trò trong dự án |
| :---: | :--- | :---: | :--- |
| 1 | Từ Nguyễn Thuận Thiên | 25127146 | Developer & Data/API Handler |
| 2 | Nguyễn Huỳnh Khánh Như | 25127222 | Team Leader & Presenter |
| 3 | Nguyễn Thị Hoàng Châu | 25127022 | Front-end UI/UX Designer |
| 4 | Nguyễn Bạch Thành Nhân | 25127111 | QA/Tester & Documentation |
| 5 | Nguyễn Bình An | 23127149 | Developer & Logic Implementer |

---

## 🛠️ CÔNG NGHỆ SỬ DỤNG (TECH STACK)
- **Backend:** Python 3.10+ / 3.11, FastAPI, Uvicorn, Pydantic v2.
- **Frontend:** Vanilla HTML5, CSS3 hiện đại (Flexbox/Grid, Glassmorphism), JavaScript ES6+ Modules.
- **Bản đồ số:** Leaflet.js & OpenStreetMap tile service.
- **Xác thực & Bảo mật:** Google Firebase Identity Toolkit (Email/Password & Email Verification).
- **Thuật toán cốt lõi:**
  1. *Decomposition:* Phân rã bài toán 5 nhóm ngân sách và khung giờ sáng - trưa - chiều - tối.
  2. *Pattern Recognition:* Jaccard Similarity đối sánh gu du lịch (Vibes).
  3. *Abstraction:* Mô hình hóa tọa độ GPS, thời gian mở cửa, trạng thái thời tiết trong nhà/ngoài trời.
  4. *Algorithm Design:* 0/1 Knapsack kiểm soát trần chi phí cứng kết hợp Spatial Clustering (Gom cụm không gian triệt tiêu di chuyển lòng vòng - Zero Zigzagging).

---

## 🚀 HƯỚNG DẪN KHỞI CHẠY HỆ THỐNG (QUICK START)

Toàn bộ Backend và Frontend được tích hợp đồng nhất và phục vụ trực tiếp qua một máy chủ duy nhất tại cổng `8000`.

### 1. Yêu cầu môi trường
- Máy tính đã cài đặt **Python 3.10 hoặc Python 3.11** (khuyên dùng Python 3.11).
- Trình duyệt web hiện đại (Chrome, Edge, Safari, Firefox).

> **⚡ CHẠY NHANH TRÊN WINDOWS (1-CLICK):**  
> Nếu bạn dùng Windows (sau khi clone hoặc copy code sang máy mới), chỉ cần **nháy đúp vào file `run_windows.bat`** ở thư mục gốc dự án. Script sẽ tự động tạo `venv` mới, cài đặt thư viện còn thiếu, bật server và tự mở trình duyệt tại `http://127.0.0.1:8000/`.

---

### 2. Cài đặt và kích hoạt môi trường ảo

Mở Terminal (hoặc Command Prompt / PowerShell) tại thư mục gốc của dự án:

```bash
# Bước 1: Khởi tạo môi trường ảo Python
python3 -m venv venv

# Bước 2: Kích hoạt môi trường ảo
# Trên macOS / Linux:
source venv/bin/activate

# Trên Windows (Command Prompt):
venv\Scripts\activate.bat

# Trên Windows (PowerShell):
venv\Scripts\Activate.ps1
```

---

### 3. Cài đặt các thư viện phụ thuộc

```bash
pip install -r src/backend/requirements.txt
```

---

### 4. Cấu hình biến môi trường (`.env`)

> **💡 LƯU Ý QUAN TRỌNG:**  
> **Bạn KHÔNG BẮT BUỘC phải tạo file `.env` để chạy dự án.**  
> Hệ thống đã được tích hợp sẵn cấu hình fallback mặc định (bao gồm kết nối Firebase Authentication dự án nhóm). Người khác chỉ cần clone về, cài thư viện và bấm chạy là toàn bộ chức năng sẽ hoạt động ngay lập tức (Zero-configuration).

Nếu muốn tùy biến cấu hình theo môi trường riêng:
```bash
# Sao chép tệp mẫu sang tệp cấu hình chính thức
cp .env.example .env
```
Nội dung tệp `.env` mẫu:
```env
FIREBASE_API_KEY=AIzaSyANRe3TuL01F_MDIMUMEHVmmSjAIaeEJNg
APP_ENV=production
ENABLE_DEMO_LOGIN=0
AUTH_DATA_FILE=.runtime/auth_data.json
```

---

### 5. Khởi chạy máy chủ (FastAPI Server)

Chạy lệnh sau từ thư mục gốc của dự án:

```bash
python src/backend/main.py
```

*Hoặc khởi chạy thông qua công cụ `uvicorn`:*
```bash
uvicorn src.backend.main:app --host 127.0.0.1 --port 8000 --reload
```

Sau khi chạy, máy chủ sẽ lắng nghe tại: `http://127.0.0.1:8000`

---

## 🌐 DANH SÁCH CÁC TRANG TRUY CẬP TRÊN TRÌNH DUYỆT

Mở trình duyệt và truy cập các liên kết sau:

| Chức năng | Đường dẫn URL | Mô tả |
| :--- | :--- | :--- |
| 🏠 **Trang chủ du khách** | [http://127.0.0.1:8000/](http://127.0.0.1:8000/) | Giao diện chính giới thiệu sản phẩm, thanh đặt lịch nhanh (Quick-Plan Widget), trình mô phỏng thuật toán nắng/mưa, tiêu điểm Đà Lạt & Nha Trang. |
| 🚀 **Lập lịch trình thông minh** | [http://127.0.0.1:8000/planner.html](http://127.0.0.1:8000/planner.html) | Wizard 3 bước lập kế hoạch, bản đồ số Leaflet tương tác, bóc tách giá vé & menu dịch vụ đi kèm, tính năng đổi địa điểm. |
| 🔐 **Đăng nhập & Đăng ký** | [http://127.0.0.1:8000/login.html](http://127.0.0.1:8000/login.html) | Xác thực tài khoản an toàn qua Google Firebase Auth. |
| 👤 **Hồ sơ & Tài khoản** | [http://127.0.0.1:8000/dashboard.html](http://127.0.0.1:8000/dashboard.html) | Quản lý thông tin cá nhân, vai trò người dùng (Du khách / Quản trị viên). |
| ⚙️ **Quản lý địa điểm (Admin)** | [http://127.0.0.1:8000/manager.html](http://127.0.0.1:8000/manager.html) | Dành riêng cho Quản trị viên: Tìm kiếm, lọc, thêm địa điểm mới (tự động geocode địa chỉ) và xóa địa điểm. |
| 📊 **Quản lý đánh giá (Admin)** | [http://127.0.0.1:8000/manager-reviews.html](http://127.0.0.1:8000/manager-reviews.html) | Bảng theo dõi và quản lý phản hồi khảo sát thực tế từ du khách. |
| 📝 **Khảo sát đánh giá** | [http://127.0.0.1:8000/survey.html](http://127.0.0.1:8000/survey.html) | Biểu mẫu 10 khía cạnh thang đo chuẩn mực Likert để thu thập đánh giá của người dùng. |
| 📚 **Tài liệu API Swagger** | [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) | Giao diện Swagger UI tương tác trực tiếp với toàn bộ REST API của Backend. |

---

## 🔒 PHÂN QUYỀN VAI TRÒ (ROLE-BASED ACCESS CONTROL)
- **Du khách (`traveler`):** Có quyền trải nghiệm toàn bộ các chức năng công cộng gồm lập lịch trình, tương tác bản đồ, thực hiện khảo sát đánh giá và quản lý tài khoản cá nhân. Du khách không thể truy cập các đường dẫn quản trị.
- **Quản trị viên (`manager`):** Quản lý cơ sở dữ liệu địa điểm, geocoding và quản lý các bài đánh giá của du khách. Nhằm tối ưu trải nghiệm nghiệp vụ, Quản trị viên khi truy cập `index.html` sẽ được tự động chuyển hướng sang trang quản trị `manager.html`.
- **Cơ chế giữ quyền Quản trị ổn định khi nộp bài / đổi máy:** Email quản trị mặc định (`nba.cato.otac@gmail.com`) được định nghĩa trực tiếp ở tầng Backend (`DEFAULT_MANAGER_EMAILS` trong `src/backend/app/api/auth.py`) và tự động đồng bộ quyền `manager` ngay khi đăng nhập qua Firebase — không bị mất quyền khi xóa `.runtime/`, không có `.env` hoặc chạy trên máy mới. Có thể bổ sung thêm email quản trị qua biến môi trường `MANAGER_EMAILS` (cách nhau bởi dấu phẩy).

---

## 🧪 CHẠY BỘ KIỂM THỬ TỰ ĐỘNG (AUTOMATED TEST SUITE)

Hệ thống tích hợp sẵn các ca kiểm thử tự động kiểm chứng 7 ca kiểm thử theo đúng báo cáo đề tài:

```bash
# Chạy bộ test ca kiểm thử thuật toán và nghiệp vụ
python -m unittest tests/test_computational_thinking.py

# Chạy kiểm thử xác thực Firebase
python -m unittest tests/test_firebase_auth.py
```

### Các ca kiểm thử bao phủ:
- **TC01:** Bắt cảnh báo sớm khi ngân sách thấp dưới ngưỡng sàn $B_{min}$ -> **PASS**
- **TC02:** Bắt lỗi ngày đi/về không hợp lệ ($End < Start$) -> **PASS**
- **TC03:** Chấm điểm sở thích Jaccard Similarity chính xác -> **PASS**
- **TC04:** Chuyến đi kết hợp Đà Lạt + Nha Trang cam kết không vượt trần $B_{max}$ -> **PASS**
- **TC05:** Thuật toán gom cụm địa lý loại bỏ hoàn toàn di chuyển lòng vòng (Zero Zigzagging) -> **PASS**
- **TC06:** Tự động hoán đổi điểm trong nhà và gợi ý phụ kiện khi kích hoạt mô phỏng trời mưa -> **PASS**
- **TC07:** Phân quyền Manager và thêm/xóa địa điểm theo thời gian thực -> **PASS**
