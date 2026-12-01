"""
==============================================================================
DỊCH VỤ XÁC THỰC NGƯỜI DÙNG & BẢO MẬT (AUTH SERVICE - PYTHON)
==============================================================================
Xử lý:
- Mã hóa mật khẩu an toàn với bcrypt.
- Cấp và kiểm tra JWT Token (pyjwt).
- Đăng ký, Đăng nhập, Quên mật khẩu (OTP 6 số), Đặt lại mật khẩu.
==============================================================================
"""

import os
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path
import bcrypt
import jwt
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(ROOT_DIR / ".env")

from backend.config.db import execute_insert_and_get_id, get_db_connection

JWT_SECRET = os.getenv("JWT_SECRET", "super_secret_jwt_key_dacn_python_2026")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "10080")) # 7 ngày


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False


def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise ValueError("Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.")
    except jwt.PyJWTError:
        raise ValueError("Token xác thực không hợp lệ.")


class AuthService:
    @staticmethod
    def is_user_active(user_id: int) -> bool:
        """Return account status; treat legacy schemas without is_active as active until migrated."""
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            from backend.config.db import DB_TYPE
            if DB_TYPE == "mssql":
                cursor.execute("SELECT CASE WHEN COL_LENGTH('dbo.users', 'is_active') IS NULL THEN 0 ELSE 1 END AS has_is_active")
                has_active_column = bool((cursor.fetchone() or {}).get("has_is_active", 0))
            else:
                cursor.execute("PRAGMA table_info(users)")
                columns = {row.get("name") if isinstance(row, dict) else row[1] for row in cursor.fetchall()}
                has_active_column = "is_active" in columns

            if not has_active_column:
                cursor.execute("SELECT id FROM users WHERE id = ?", (user_id,))
                return cursor.fetchone() is not None

            cursor.execute("SELECT COALESCE(is_active, 1) AS is_active FROM users WHERE id = ?", (user_id,))
            row = cursor.fetchone()
            return bool(row and row.get("is_active", 0))
        finally:
            conn.close()

    @staticmethod
    def register_user(full_name: str, email: str, password: str, role: str = "user") -> dict:
        email_clean = email.strip().lower()
        if len(password) < 6:
            raise ValueError("Mật khẩu phải có ít nhất 6 ký tự.")

        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT id FROM users WHERE email = ?", (email_clean,))
        if cursor.fetchone():
            conn.close()
            raise ValueError("Email này đã được sử dụng. Vui lòng chọn email khác.")

        # BẢO MẬT (OWASP A01): Đăng ký công khai luôn luôn cố định quyền 'user'
        # Ngăn chặn lỗ hổng leo quyền (Privilege Escalation) gán role admin/manager tùy tiện.
        # Nâng quyền chỉ được thực hiện bởi Admin qua endpoint quản trị /api/auth/users/{id}/role.
        assigned_role = "user"
        pw_hash = hash_password(password)

        user_id = execute_insert_and_get_id(cursor,
            "INSERT INTO users (full_name, email, password_hash, role) VALUES (?, ?, ?, ?)",
            (full_name.strip(), email_clean, pw_hash, assigned_role)
        )
        conn.commit()

        cursor.execute("SELECT id, full_name, email, role, created_at FROM users WHERE id = ?", (user_id,))
        row = cursor.fetchone()
        conn.close()
        if not row:
            raise RuntimeError("Không thể truy xuất tài khoản vừa tạo.")
        user_row = dict(row)

        token = create_access_token({
            "sub": str(user_row["id"]),
            "email": user_row["email"],
            "role": user_row["role"],
            "name": user_row["full_name"]
        })

        return {
            "token": token,
            "user": user_row
        }

    @staticmethod
    def login_user(email: str, password: str) -> dict:
        email_clean = email.strip().lower()
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM users WHERE email = ?", (email_clean,))
        user_row = cursor.fetchone()
        conn.close()

        if not user_row:
            raise ValueError("Email hoặc mật khẩu không chính xác.")

        if not verify_password(password, user_row["password_hash"]):
            raise ValueError("Email hoặc mật khẩu không chính xác.")

        if user_row.get("is_active") is not None and not bool(user_row.get("is_active")):
            raise ValueError("Tài khoản của bạn đã bị khóa. Vui lòng liên hệ quản trị viên.")

        user_dict = dict(user_row)
        user_dict.pop("password_hash", None)

        token = create_access_token({
            "sub": str(user_dict["id"]),
            "email": user_dict["email"],
            "role": user_dict["role"],
            "name": user_dict["full_name"]
        })

        return {
            "token": token,
            "user": user_dict
        }

    @staticmethod
    def request_forgot_password(email: str) -> dict:
        email_clean = email.strip().lower()
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT id, full_name FROM users WHERE email = ?", (email_clean,))
        user = cursor.fetchone()
        if not user:
            conn.close()
            raise ValueError("Không tìm thấy tài khoản nào gắn với email này.")

        # Vô hiệu hóa OTP cũ
        cursor.execute("UPDATE password_resets SET is_used = 1 WHERE email = ?", (email_clean,))

        # Tạo mã OTP 6 số
        otp_code = str(random.randint(100000, 999999))
        expires_at = (datetime.now() + timedelta(minutes=15)).strftime("%Y-%m-%d %H:%M:%S")

        cursor.execute(
            "INSERT INTO password_resets (email, otp_code, expires_at, is_used) VALUES (?, ?, ?, 0)",
            (email_clean, otp_code, expires_at)
        )
        conn.commit()
        conn.close()

        if os.getenv("DEBUG_MODE", "false").lower() in {"1", "true", "yes", "on"}:
            print(f"\n🔑 [OTP RESET PASSWORD] Email: {email_clean} | Mã OTP: {otp_code} (Hạn 15 phút)\n")

        return {
            "email": email_clean,
            "demo_otp": otp_code,  # Trả về mã OTP mẫu để bạn test đồ án nhanh
            "expires_in_minutes": 15
        }

    @staticmethod
    def reset_password(email: str, otp_code: str, new_password: str) -> bool:
        if len(new_password) < 6:
            raise ValueError("Mật khẩu mới phải có ít nhất 6 ký tự.")

        email_clean = email.strip().lower()
        conn = get_db_connection()
        cursor = conn.cursor()

        from backend.config.db import DB_TYPE
        if DB_TYPE == "mssql":
            cursor.execute("""
                SELECT TOP 1 * FROM password_resets
                WHERE email = ? AND otp_code = ? AND is_used = 0
                ORDER BY id DESC
            """, (email_clean, otp_code.strip()))
        else:
            cursor.execute("""
                SELECT * FROM password_resets
                WHERE email = ? AND otp_code = ? AND is_used = 0
                ORDER BY id DESC
                LIMIT 1
            """, (email_clean, otp_code.strip()))
        record = cursor.fetchone()

        if not record:
            conn.close()
            raise ValueError("Mã xác thực OTP không đúng hoặc đã qua sử dụng.")

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if now_str > str(record["expires_at"])[:19]:
            conn.close()
            raise ValueError("Mã xác thực đã hết hạn (chỉ có hiệu lực trong 15 phút).")

        new_hash = hash_password(new_password)
        cursor.execute("UPDATE users SET password_hash = ? WHERE email = ?", (new_hash, email_clean))
        cursor.execute("UPDATE password_resets SET is_used = 1 WHERE id = ?", (record["id"],))
        conn.commit()
        conn.close()
        return True

    @staticmethod
    def create_user_by_admin(full_name: str, email: str, password: str, role: str = "sales") -> dict:
        email_clean = email.strip().lower()
        role_clean = (role or "user").strip().lower()
        if role_clean not in {"admin", "manager", "sales", "user"}:
            raise ValueError("Vai trò không hợp lệ! Chỉ cho phép: admin, manager, sales, user.")
        if len(password) < 6:
            raise ValueError("Mật khẩu phải có ít nhất 6 ký tự.")

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM users WHERE email = ?", (email_clean,))
        if cursor.fetchone():
            conn.close()
            raise ValueError("Email này đã được sử dụng.")

        pw_hash = hash_password(password)
        user_id = execute_insert_and_get_id(cursor,
            "INSERT INTO users (full_name, email, password_hash, role) VALUES (?, ?, ?, ?)",
            (full_name.strip(), email_clean, pw_hash, role_clean)
        )
        conn.commit()
        cursor.execute("SELECT id, full_name, email, role, created_at FROM users WHERE id = ?", (user_id,))
        row = cursor.fetchone()
        conn.close()
        if not row:
            raise RuntimeError("Không thể truy xuất tài khoản vừa tạo.")
        return dict(row)

    @staticmethod
    def change_password(user_id: int, old_password: str, new_password: str) -> bool:
        if len(new_password) < 6:
            raise ValueError("Mật khẩu mới phải có ít nhất 6 ký tự.")
        if old_password == new_password:
            raise ValueError("Mật khẩu mới phải khác mật khẩu hiện tại.")

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id, password_hash FROM users WHERE id = ?", (user_id,))
        user_row = cursor.fetchone()
        if not user_row or not verify_password(old_password, user_row["password_hash"]):
            conn.close()
            raise ValueError("Mật khẩu hiện tại không chính xác.")

        new_hash = hash_password(new_password)
        cursor.execute("UPDATE users SET password_hash = ? WHERE id = ?", (new_hash, user_id))
        conn.commit()
        conn.close()
        return True

    @staticmethod
    def get_user_by_id(user_id: int) -> dict | None:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id, full_name, email, role, avatar_url, created_at FROM users WHERE id = ?", (user_id,))
        row = cursor.fetchone()
        conn.close()
        return dict(row) if row else None
