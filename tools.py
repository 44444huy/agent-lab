"""Tay chân của agent: các hàm Python bình thường + mô tả để LLM biết cách gọi.
File này KHÔNG biết LLM tồn tại."""
from pathlib import Path

DATA_DIR = Path(__file__).parent / "data"  # read_file chỉ được đọc trong thư mục này


# ---------- 1. Các tool: hàm Python bình thường ----------

def calculator(expression):
    allowed = set("0123456789+-*/(). ")
    if not set(expression) <= allowed:
        return "Lỗi: chỉ được dùng số và + - * / ( ) ."
    return str(eval(expression, {"__builtins__": {}}))


def read_file(filename):
    path = (DATA_DIR / filename).resolve()
    if DATA_DIR.resolve() not in path.parents:
        return "Lỗi: chỉ được đọc file trong thư mục data/"
    if not path.exists():
        files = ", ".join(p.name for p in DATA_DIR.iterdir())
        return f"Lỗi: không có file '{filename}'. Các file đang có: {files}"
    return path.read_text(encoding="utf-8")


def list_data_files():
    """Tên các file trong data/ — để đưa vào context ngay từ đầu."""
    return sorted(p.name for p in DATA_DIR.iterdir())


# ---------- 2. Mô tả tool cho LLM (định dạng trung lập, không riêng Gemini) ----------

TOOL_SPECS = [
    {
        "name": "calculator",
        "description": "Tính một biểu thức số học. Dùng mỗi khi cần tính toán, đừng tự tính nhẩm.",
        "parameters": {
            "type": "object",
            "properties": {
                "expression": {"type": "string", "description": "Biểu thức, ví dụ '(23*47)+100'"},
            },
            "required": ["expression"],
        },
    },
    {
        "name": "read_file",
        "description": "Đọc nội dung một file văn bản trong thư mục dữ liệu. Nếu không biết tên file, cứ thử; lỗi sẽ liệt kê các file đang có.",
        "parameters": {
            "type": "object",
            "properties": {
                "filename": {"type": "string", "description": "Tên file, ví dụ 'data.txt'"},
            },
            "required": ["filename"],
        },
    },
]


# ---------- 3. Bảng tra: tên tool -> hàm ----------

TOOLS = {"calculator": calculator, "read_file": read_file}


def run_tool(name, args):
    """agent.py gọi hàm này. Mọi lỗi đều trả về dạng chữ để LLM đọc và tự sửa."""
    if name not in TOOLS:
        return f"Lỗi: không có tool '{name}'. Các tool có: {list(TOOLS)}"
    try:
        return TOOLS[name](**args)
    except Exception as e:
        return f"Lỗi khi chạy {name}: {e}"


if __name__ == "__main__":
    print(run_tool("calculator", {"expression": "(23*47)+100"}))
    print(run_tool("calculator", {"expression": "1/0"}))
    print(run_tool("calculator", {"expression": "__import__('os')"}))
    print(run_tool("read_file", {"filename": "epl.csv"})[:120])
    print(run_tool("read_file", {"filename": "khong-co.txt"}))
    print(run_tool("read_file", {"filename": "../.env"}))
    print(run_tool("search", {"q": "x"}))
