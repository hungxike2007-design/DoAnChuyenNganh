"""
==============================================================================
HỆ THỐNG PHÂN TÍCH DOANH THU & TỐI ƯU CHIẾN LƯỢC BÁN HÀNG TÍCH HỢP GEMINI AI
ENTRY POINT RUNNER (FORWARD TO BACKEND.MAIN)
==============================================================================
- Cho phép chạy trực tiếp từ thư mục gốc: python main.py
- Chuyển tiếp toàn bộ cấu hình tới backend/main.py
- Phục vụ frontend/ và backend/ theo chuẩn kiến trúc Feature-Based Modules
==============================================================================
"""

import os
import sys
from pathlib import Path

# Thiết lập UTF-8 chống lỗi font và emoji trên Windows console (cp1258/cp437)
for _stream in (sys.stdout, sys.stderr):
    _reconfigure = getattr(_stream, "reconfigure", None)
    if callable(_reconfigure):
        _reconfigure(encoding="utf-8")

# Đảm bảo đường dẫn gốc nằm trong sys.path
BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

# Nạp ứng dụng FastAPI và tiện ích giải phóng cổng từ backend.main
from backend.main import app, free_port


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    host = os.getenv("HOST", "127.0.0.1")
    
    # Giải phóng cổng cũ để chống lỗi WinError 10048 (Address already in use)
    free_port(port)

    # Trên Windows Python 3.14+, multiprocessing reload bị lỗi WinError 2 NamedPipe, chạy trực tiếp để ổn định 100%
    reload_flag = os.getenv("RELOAD", "false").lower() == "true"
    print(f"🔥 [System] Khởi chạy hệ thống tại: http://{host}:{port}")
    uvicorn.run("backend.main:app", host=host, port=port, reload=reload_flag)
