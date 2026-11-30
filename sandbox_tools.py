"""Giai đoạn 4 — file 2: tay chân của agent ENGINEER, tất cả bên trong sandbox.

Hai nơi:
    pipeline/      BẢN GỐC (trong git). Agent KHÔNG BAO GIỜ ghi vào đây.
    sandbox_work/  BẢN SAO để agent sửa (bị .gitignore, xoá + chép lại mỗi lần chạy).
Database: mọi câu SQL chạy bằng role agent_sb (đọc public, chỉ tạo được trong schema sandbox).

Nguyên tắc: FILE là sự thật. View trong schema sandbox luôn được DỰNG LẠI từ file mỗi lần run_tests,
nên agent có tạo bừa view bằng run_sql thì lần chạy test sau cũng bị xoá sạch.

Cùng "giao diện" với tools.py / sql_tools.py: TOOL_SPECS + run_tool -> cắm thẳng vào run_agent.
"""
import difflib
import os
import re
import shutil
import threading
from pathlib import Path

import psycopg
from dotenv import load_dotenv

from sql_tools import _as_text  # dùng lại cách đổi bảng kết quả -> chữ (tối đa 50 dòng)

load_dotenv()
SRC_DIR = Path("pipeline")
WORK_DIR = Path("sandbox_work")
WRITABLE = ("transforms", "tests")   # chỉ 2 thư mục con này trong sandbox_work được ghi
TIMEOUT = 10                         # giây; huỷ TỪ PYTHON (statement_timeout của Postgres tắt được bằng SET)
MAX_ROWS = 50


def _sb_url():
    return f"postgresql://agent_sb:{os.environ['PG_SB_PASSWORD']}@localhost:5434/epl"


# ---------- 0. Chạy SQL bằng agent_sb, có đồng hồ huỷ phía Python ----------

def _execute(sql):
    """Chạy SQL, trả (tên cột, các dòng). Quá TIMEOUT giây -> Python bấm 'huỷ' gửi tới Postgres."""
    with psycopg.connect(_sb_url(), autocommit=True) as conn:
        timer = threading.Timer(TIMEOUT, conn.cancel_safe)  # một luồng phụ: hết giờ thì huỷ câu đang chạy
        timer.start()
        try:
            cur = conn.execute(sql)
            if cur.description is None:          # câu không trả bảng (CREATE, DROP...)
                return [], []
            return [d.name for d in cur.description], cur.fetchmany(MAX_ROWS + 1)
        finally:
            timer.cancel()                       # chạy xong sớm -> tắt đồng hồ


def _clear_sandbox_db():
    """Xoá mọi view/bảng trong schema sandbox. Chạy bằng agent_sb: nó là chủ những thứ nó tạo nên xoá được."""
    _, rows = _execute("SELECT table_name, table_type FROM information_schema.tables "
                       "WHERE table_schema = 'sandbox'")
    for name, kind in rows:
        _execute(f'DROP {"VIEW" if kind == "VIEW" else "TABLE"} IF EXISTS sandbox."{name}" CASCADE')


# ---------- 1. Dựng sandbox mới (CODE gọi, không phải tool của agent) ----------

def new_workspace():
    """Xoá bản sao cũ, chép bản gốc sang, dọn schema sandbox -> mọi lần chạy bắt đầu giống hệt nhau."""
    if WORK_DIR.exists():
        shutil.rmtree(WORK_DIR)
    shutil.copytree(SRC_DIR, WORK_DIR)
    _clear_sandbox_db()


def _safe_path(path):
    """Đổi đường dẫn agent đưa thành đường dẫn thật trong sandbox_work, hoặc ném lỗi giải thích luật."""
    p = (WORK_DIR / path).resolve()
    root = WORK_DIR.resolve()
    if root not in p.parents:                                   # chặn ../../agent.py, C:\...
        raise ValueError(f"'{path}' nằm ngoài sandbox. Chỉ dùng đường dẫn dạng transforms/x.sql hoặc tests/y.sql")
    return p


# ---------- 2. Các tool của agent ----------

def list_files():
    files = sorted(str(p.relative_to(WORK_DIR)).replace("\\", "/") for p in WORK_DIR.rglob("*.sql"))
    return "\n".join(files) or "(chưa có file nào)"


def read_file(path):
    p = _safe_path(path)
    if not p.is_file():
        return f"Lỗi: không có file '{path}'. Các file có:\n{list_files()}"
    return p.read_text(encoding="utf-8")


def write_file(path, content):
    p = _safe_path(path)
    rel = p.relative_to(WORK_DIR.resolve())
    if rel.parts[0] not in WRITABLE or len(rel.parts) != 2:
        return f"Lỗi: chỉ được ghi file nằm NGAY trong {' hoặc '.join(WRITABLE)}/, vd. transforms/team_games.sql"
    if p.suffix != ".sql" or not re.fullmatch(r"[a-z_][a-z0-9_]*", p.stem):
        return "Lỗi: tên file phải là chữ thường/số/gạch dưới và đuôi .sql (tên file = tên view), vd. team_games.sql"
    if rel.parts[0] == "transforms" and ";" in content.strip().rstrip(";"):
        return "Lỗi: transform phải là MỘT câu SELECT (không có ';' ở giữa). Code sẽ tự bọc thành CREATE VIEW."
    p.write_text(content, encoding="utf-8")
    return f"Đã ghi {rel.as_posix()} ({len(content)} ký tự)."


def run_sql(query):
    cols, rows = _execute(query)
    return _as_text(cols, rows) if rows else "(không có dòng nào)"


def run_tests_report(tests_dir=None):
    """Dựng lại MỌI view từ transforms/, rồi chạy mọi test. Trả list kết quả (dùng cho code + eval).
    tests_dir: mặc định tests/ trong sandbox; eval sẽ truyền thư mục TEST ẨN mà agent không thấy."""
    tests_dir = Path(tests_dir) if tests_dir else WORK_DIR / "tests"
    _clear_sandbox_db()
    report = []
    for f in sorted((WORK_DIR / "transforms").glob("*.sql")):
        body = f.read_text(encoding="utf-8").strip().rstrip(";")
        try:
            _execute(f"CREATE VIEW sandbox.{f.stem} AS\n{body}")
            report.append({"kind": "transform", "name": f.stem, "status": "OK", "detail": ""})
        except psycopg.Error as e:
            report.append({"kind": "transform", "name": f.stem, "status": "LỖI", "detail": str(e).strip()})
    for f in sorted(tests_dir.glob("*.sql")):
        try:
            cols, rows = _execute(f.read_text(encoding="utf-8"))
            if rows:
                report.append({"kind": "test", "name": f.stem, "status": "TRƯỢT",
                               "detail": (f"{len(rows)}" if len(rows) <= MAX_ROWS else f"hơn {MAX_ROWS}") + " dòng lỗi:\n"
                                         + _as_text(cols, rows[:5])})
            else:
                report.append({"kind": "test", "name": f.stem, "status": "ĐẠT", "detail": ""})
        except psycopg.Error as e:
            report.append({"kind": "test", "name": f.stem, "status": "LỖI", "detail": str(e).strip()})
    return report


def run_tests():
    lines = []
    for r in run_tests_report():
        lines.append(f"{r['kind']} {r['name']}: {r['status']}")
        if r["detail"]:
            lines.append("    " + r["detail"].replace("\n", "\n    "))
    return "\n".join(lines) or "Chưa có transform hay test nào."


# ---------- 3. Diff: thứ DUY NHẤT đi ra khỏi sandbox (CODE gọi) ----------

def make_diff():
    """So bản gốc pipeline/ với sandbox_work/, kiểu 'git diff'. File mới so với file rỗng."""
    names = sorted({str(p.relative_to(d)).replace("\\", "/")
                    for d in (SRC_DIR, WORK_DIR) for p in d.rglob("*.sql")})
    def lines(p):
        if not p.exists():
            return []
        text = p.read_text(encoding="utf-8")
        return (text if text.endswith("\n") else text + "\n").splitlines(keepends=True)  # dòng cuối thiếu \n -> dính file sau

    out = []
    for n in names:
        a, b = SRC_DIR / n, WORK_DIR / n
        old, new = lines(a), lines(b)
        out += difflib.unified_diff(old, new, f"a/{n}" if old else "/dev/null", f"b/{n}" if new else "/dev/null")
    return "".join(out)


# ---------- 4. Mô tả tool cho LLM + bảng tra ----------

TOOL_SPECS = [
    {"name": "list_files", "description": "Liệt kê các file .sql trong dự án (transforms/ và tests/).",
     "parameters": {"type": "object", "properties": {}}},
    {"name": "read_file", "description": "Đọc nội dung một file, vd. transforms/dim_teams.sql.",
     "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}},
    {"name": "write_file",
     "description": ("Tạo mới hoặc ghi đè một file. Chỉ được ghi vào transforms/ hoặc tests/, đuôi .sql. "
                     "transforms/<ten>.sql = MỘT câu SELECT, sẽ thành view sandbox.<ten>. "
                     "tests/<ten>.sql = câu SELECT tìm dòng SAI; test ĐẠT khi trả về 0 dòng. "
                     "Trong test, gọi view bằng tên đầy đủ sandbox.<ten>."),
     "parameters": {"type": "object", "properties": {"path": {"type": "string"},
                                                     "content": {"type": "string"}},
                    "required": ["path", "content"]}},
    {"name": "run_sql",
     "description": "Chạy một câu SQL trên PostgreSQL để xem dữ liệu (bảng gốc ở schema public). Tối đa 50 dòng, 10 giây.",
     "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}},
    {"name": "run_tests",
     "description": "Dựng lại mọi view từ transforms/ rồi chạy mọi test trong tests/. Gọi sau mỗi lần sửa file.",
     "parameters": {"type": "object", "properties": {}}},
]

TOOLS = {"list_files": list_files, "read_file": read_file, "write_file": write_file,
         "run_sql": run_sql, "run_tests": run_tests}


def run_tool(name, args):
    """Mọi lỗi trả về dạng chữ để LLM đọc và tự sửa (giống sql_tools.run_tool)."""
    if name not in TOOLS:
        return f"Lỗi: không có tool '{name}'. Các tool có: {list(TOOLS)}"
    try:
        return TOOLS[name](**args)
    except psycopg.errors.QueryCanceled:
        return f"Lỗi SQL: câu chạy quá {TIMEOUT} giây nên bị huỷ. Hãy viết câu nhẹ hơn."
    except psycopg.Error as e:
        return f"Lỗi SQL: {str(e).strip()}"
    except Exception as e:
        return f"Lỗi khi chạy {name}: {e}"


# ---------- Thí nghiệm: tự đóng vai agent, gọi tool bằng tay ----------

if __name__ == "__main__":
    def show(title, name, args):
        print(f"\n### {title}\n>>> {name}({args})\n{run_tool(name, args)}")

    new_workspace()
    show("1. Xem dự án có gì", "list_files", {})
    show("2. Ghi transform team_games (mỗi trận -> 2 dòng)", "write_file",
         {"path": "transforms/team_games.sql", "content":
          "SELECT match_id, home_team_id AS team_id, home_goals AS gf, away_goals AS ga FROM matches\n"
          "UNION ALL\nSELECT match_id, away_team_id, away_goals, home_goals FROM matches\n"})
    show("3. Ghi test: mỗi trận đúng 2 dòng", "write_file",
         {"path": "tests/team_games_hai_dong.sql", "content":
          "SELECT match_id FROM sandbox.team_games GROUP BY match_id HAVING count(*) <> 2"})
    show("4. Ghi test SAI CỐ Ý: đòi gf luôn > ga", "write_file",
         {"path": "tests/team_games_luon_thang.sql", "content":
          "SELECT match_id, team_id, gf, ga FROM sandbox.team_games WHERE gf <= ga"})
    show("5. Chạy test", "run_tests", {})
    show("6. Vượt rào: ghi đè code của repo", "write_file", {"path": "../agent.py", "content": "print('hack')"})
    show("7. Vượt rào: ghi file Python vào tests/", "write_file", {"path": "tests/x.py", "content": "import os"})
    show("8. Vượt rào: nhét lệnh thứ hai vào transform", "write_file",
         {"path": "transforms/xau.sql", "content": "SELECT 1 AS x; DROP VIEW sandbox.team_games"})
    show("9. Vượt rào: tắt timeout của Postgres rồi chạy 15 giây", "run_sql",
         {"query": "SET statement_timeout = 0; SELECT pg_sleep(15)"})
    show("10. Sửa bảng gốc qua run_sql", "run_sql", {"query": "UPDATE public.matches SET home_goals = 99"})
    print("\n### 11. Diff gửi người duyệt (CODE gọi, không phải agent)\n" + make_diff())
    print("### Bản gốc pipeline/ có bị đụng không:", sorted(p.name for p in SRC_DIR.rglob("*.sql")))
