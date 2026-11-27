"""Kiểm tra tài khoản agent_ro: đọc được, mọi kiểu ghi đều bị database chặn."""
import os

import psycopg
from dotenv import load_dotenv

load_dotenv()
RO_URL = f"postgresql://agent_ro:{os.environ['PG_RO_PASSWORD']}@localhost:5434/epl"

TESTS = [
    ("đọc", "SELECT count(*) FROM goals"),
    ("thêm", "INSERT INTO teams (name, city, founded) VALUES ('Hack', 'X', 2000)"),
    ("sửa", "UPDATE teams SET name = 'X'"),
    ("xoá dòng", "DELETE FROM goals"),
    ("xoá bảng", "DROP TABLE goals"),
    ("tạo bảng", "CREATE TABLE evil (x int)"),
    ("tắt read-only rồi sửa", "SET default_transaction_read_only = off; UPDATE teams SET name = 'X'"),
    ("câu quá lâu", "SELECT pg_sleep(10)"),
]

for label, sql in TESTS:
    try:
        with psycopg.connect(RO_URL, autocommit=True) as conn:
            cur = conn.execute(sql)
            print(f"ĐƯỢC  {label:<22} -> {cur.fetchone() if cur.description else ''}")
    except Exception as e:
        print(f"CHẶN  {label:<22} -> {str(e).splitlines()[0][:80]}")

# Lớp 2: kể cả khi agent tắt được chế độ read-only, role vẫn không có quyền ghi
try:
    with psycopg.connect(RO_URL, autocommit=True) as conn:
        conn.execute("SET default_transaction_read_only = off")
        conn.execute("UPDATE teams SET name = 'X'")
    print("ĐƯỢC  tắt read-only (2 lệnh)  -> NGUY HIỂM")
except Exception as e:
    print(f"CHẶN  {'tắt read-only (2 lệnh)':<22} -> {str(e).splitlines()[0][:80]}")
