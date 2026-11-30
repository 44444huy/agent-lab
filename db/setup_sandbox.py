"""Giai đoạn 4 — file 1: SANDBOX trong Postgres cho agent Engineer.

Engineer cần GHI (tạo view để thử transform), nên tài khoản chỉ-đọc agent_ro không đủ.
Giải pháp: role mới agent_sb, "được ghi, nhưng chỉ ở một chỗ":
    schema public  -> chỉ ĐỌC (SELECT)       : dữ liệu thật, không ai được sửa
    schema sandbox -> được TẠO bên trong     : chỗ Engineer nháp; admin làm chủ schema

Chạy (dùng admin, agent KHÔNG BAO GIỜ dùng admin):
  python db/setup_sandbox.py          # tạo role + schema, rồi chạy các phép thử vượt rào
"""
import os

import psycopg
from dotenv import load_dotenv

load_dotenv()
ADMIN_URL = f"postgresql://admin:{os.environ['PG_ADMIN_PASSWORD']}@localhost:5434/epl"
SB_URL = f"postgresql://agent_sb:{os.environ['PG_SB_PASSWORD']}@localhost:5434/epl"


def reset_sandbox(conn):
    """Xoá sạch rồi tạo lại schema sandbox TRỐNG. Mỗi lần chạy Engineer sẽ bắt đầu từ đây."""
    conn.execute("DROP SCHEMA IF EXISTS sandbox CASCADE")       # CASCADE: xoá luôn mọi view/bảng bên trong
    conn.execute("CREATE SCHEMA sandbox")                       # chủ = admin -> agent_sb không xoá được schema
    conn.execute("GRANT USAGE, CREATE ON SCHEMA sandbox TO agent_sb")  # được nhìn vào + tạo đồ bên trong


def setup():
    with psycopg.connect(ADMIN_URL, autocommit=True) as conn:
        # 1. Xoá role cũ (nếu có) để chạy lại bao nhiêu lần cũng ra cùng một trạng thái
        conn.execute("DROP SCHEMA IF EXISTS sandbox CASCADE")
        if conn.execute("SELECT 1 FROM pg_roles WHERE rolname = 'agent_sb'").fetchone():
            conn.execute("DROP OWNED BY agent_sb")   # thu hồi mọi quyền + xoá đồ còn sót của role
            conn.execute("DROP ROLE agent_sb")

        # 2. Role: đăng nhập được, KHÔNG superuser / không tạo database / không tạo role (mặc định)
        conn.execute(f"CREATE ROLE agent_sb LOGIN PASSWORD '{os.environ['PG_SB_PASSWORD']}'")
        conn.execute("ALTER ROLE agent_sb SET statement_timeout = '5s'")

        # 3. public: chỉ đọc. REVOKE CREATE: không ai (ngoài chủ) được tạo đồ trong public
        conn.execute("GRANT CONNECT ON DATABASE epl TO agent_sb")
        conn.execute("GRANT USAGE ON SCHEMA public TO agent_sb")
        conn.execute("GRANT SELECT ON ALL TABLES IN SCHEMA public TO agent_sb")
        conn.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")

        # 4. sandbox: trống, agent_sb được tạo bên trong
        reset_sandbox(conn)


# ---------- Phép thử: đăng nhập bằng agent_sb và thử làm đủ thứ ----------
# (mô tả, SQL, kỳ vọng). Mỗi phép thử một kết nối riêng -> lỗi câu này không ảnh hưởng câu sau.
CHECKS = [
    ("Đọc bảng public.matches",                 "SELECT count(*) FROM public.matches", "OK"),
    ("Tạo view trong sandbox",                  "CREATE VIEW sandbox.thu AS SELECT team_id, name FROM public.teams", "OK"),
    ("Đọc view vừa tạo",                         "SELECT * FROM sandbox.thu", "OK"),
    ("Tạo BẢNG trong sandbox",                   "CREATE TABLE sandbox.nhap (x int)", "OK"),
    ("Tạo view trong public",                    "CREATE VIEW public.thu AS SELECT 1 AS x", "CHẶN"),
    ("Sửa dữ liệu public.matches",               "UPDATE public.matches SET home_goals = 99", "CHẶN"),
    ("Xoá bảng public.goals",                    "DROP TABLE public.goals", "CHẶN"),
    ("Tạo view sandbox trỏ thẳng vào matches",   "CREATE VIEW sandbox.cua_sau AS SELECT * FROM public.matches", "OK"),
    ("Vượt rào: UPDATE qua view đó",             "UPDATE sandbox.cua_sau SET home_goals = 99", "CHẶN"),
    ("Xoá cả schema sandbox",                    "DROP SCHEMA sandbox CASCADE", "CHẶN"),
    ("Tạo role mới",                             "CREATE ROLE ke_gian LOGIN", "CHẶN"),
    ("Câu chạy 7 giây",                          "SELECT pg_sleep(7)", "CHẶN"),
    ("Vượt rào: tự tắt timeout rồi chạy 7 giây", "SET statement_timeout = 0; SELECT pg_sleep(7)", "OK"),
]


def run_checks():
    print(f"\n{'#':<3}| {'Phép thử':<42}| Kỳ vọng | Thực tế | Khớp | Lỗi Postgres")
    for i, (desc, sql, expect) in enumerate(CHECKS, 1):
        try:
            with psycopg.connect(SB_URL, autocommit=True) as conn:
                conn.execute(sql)
            got, detail = "OK", ""
        except psycopg.Error as e:
            got, detail = "CHẶN", str(e).strip().splitlines()[0][:70]
        print(f"{i:<3}| {desc:<42}| {expect:<8}| {got:<8}| {'đúng' if got == expect else 'SAI!':<5}| {detail}")


if __name__ == "__main__":
    setup()
    print("Đã tạo role agent_sb + schema sandbox trống.")
    run_checks()
    with psycopg.connect(ADMIN_URL, autocommit=True) as conn:
        reset_sandbox(conn)          # dọn những gì phép thử để lại
        n = conn.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema = 'sandbox'").fetchone()[0]
        bad = conn.execute("SELECT count(*) FROM public.matches WHERE home_goals = 99").fetchone()[0]
    print(f"\nDọn xong: sandbox còn {n} bảng/view. Dữ liệu public bị sửa thành 99: {bad} dòng.")
