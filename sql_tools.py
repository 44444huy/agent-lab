"""Tay chân của agent SQL. Cùng "giao diện" với tools.py: TOOL_SPECS + run_tool.
Luôn kết nối bằng agent_ro (chỉ đọc) — an toàn nằm ở database, không ở lời dặn."""
import os

import psycopg
from dotenv import load_dotenv

load_dotenv()
DB_NAME = "epl"  # đổi sang "epl_dirty" cho bộ câu dữ liệu bẩn (eval3.py --db epl_dirty)
MAX_ROWS = 50  # không bao giờ đưa quá 50 dòng vào context


def _ro_url():
    return f"postgresql://agent_ro:{os.environ['PG_RO_PASSWORD']}@localhost:5434/{DB_NAME}"


def _query(sql, params=None):
    with psycopg.connect(_ro_url(), autocommit=True) as conn:
        cur = conn.execute(sql, params)
        cols = [d.name for d in cur.description]
        rows = cur.fetchmany(MAX_ROWS + 1)
    return cols, rows


def _as_text(cols, rows):
    """Bảng kết quả -> chữ, kiểu CSV, để LLM đọc."""
    lines = [" | ".join(cols)] + [" | ".join(str(v) for v in r) for r in rows[:MAX_ROWS]]
    if len(rows) > MAX_ROWS:
        lines.append(f"... (bị cắt, chỉ hiện {MAX_ROWS} dòng đầu — hãy dùng WHERE / GROUP BY / LIMIT)")
    return "\n".join(lines)


# ---------- 1. Các tool ----------

def list_tables():
    cols, rows = _query(
        "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' ORDER BY 1")
    return ", ".join(r[0] for r in rows)


def describe_table(table):
    cols, rows = _query(
        "SELECT column_name, data_type FROM information_schema.columns "
        "WHERE table_schema = 'public' AND table_name = %s ORDER BY ordinal_position", (table,))
    if not rows:
        return f"Lỗi: không có bảng '{table}'. Các bảng có: {list_tables()}"
    schema = "\n".join(f"- {c}: {t}" for c, t in rows)
    sample = _as_text(*_query(f'SELECT * FROM "{table}" LIMIT 3'))
    return f"Cột:\n{schema}\n\n3 dòng mẫu:\n{sample}"


def run_sql(query):
    cols, rows = _query(query)
    return _as_text(cols, rows) if rows else "(không có dòng nào)"


def schema_overview():
    """Đúng những gì list_tables + describe_table trả về, gộp cho mọi bảng — để đưa vào SYSTEM ngay từ đầu."""
    parts = [f"Các bảng: {list_tables()}"]
    for t in list_tables().split(", "):
        parts.append(f"\n## Bảng {t}\n{describe_table(t)}")
    return "\n".join(parts)


# ---------- 2. Mô tả tool cho LLM ----------

TOOL_SPECS = [
    {
        "name": "list_tables",
        "description": "Liệt kê các bảng trong database. Gọi đầu tiên nếu chưa biết có bảng nào.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "describe_table",
        "description": "Xem tên cột, kiểu dữ liệu và 3 dòng mẫu của một bảng. Gọi trước khi viết SQL dùng bảng đó.",
        "parameters": {
            "type": "object",
            "properties": {"table": {"type": "string", "description": "Tên bảng"}},
            "required": ["table"],
        },
    },
    {
        "name": "run_sql",
        "description": (
            "Chạy MỘT câu SELECT trên PostgreSQL (chỉ đọc) và trả về kết quả, tối đa 50 dòng. "
            "Hãy để database tính toán (COUNT, SUM, AVG, GROUP BY, JOIN) thay vì kéo dữ liệu thô về. "
            "Nếu lỗi, đọc thông báo lỗi rồi sửa câu SQL."
        ),
        "parameters": {
            "type": "object",
            "properties": {"query": {"type": "string", "description": "Một câu SELECT"}},
            "required": ["query"],
        },
    },
]


# ---------- 3. Bảng tra ----------

TOOLS = {"list_tables": list_tables, "describe_table": describe_table, "run_sql": run_sql}


def run_tool(name, args):
    """Mọi lỗi (kể cả lỗi SQL của Postgres) trả về dạng chữ để LLM đọc và tự sửa."""
    if name not in TOOLS:
        return f"Lỗi: không có tool '{name}'. Các tool có: {list(TOOLS)}"
    try:
        return TOOLS[name](**args)
    except psycopg.Error as e:
        return f"Lỗi SQL: {str(e).strip()}"
    except Exception as e:
        return f"Lỗi khi chạy {name}: {e}"


if __name__ == "__main__":
    print(run_tool("list_tables", {}))
    print(run_tool("describe_table", {"table": "matches"}))
    print(run_tool("run_sql", {"query": "SELECT count(*) AS so_ban FROM goals"}))
    print(run_tool("run_sql", {"query": "SELECT goal FROM goals"}))          # sai tên cột
    print(run_tool("run_sql", {"query": "DELETE FROM goals"}))               # bị chặn
    print(run_tool("run_sql", {"query": "SELECT * FROM goals"})[-90:])       # bị cắt 50 dòng
