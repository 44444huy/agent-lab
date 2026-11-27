"""Agent SQL chỉ-đọc (giai đoạn 2). Dùng lại nguyên vòng lặp của agent.py, chỉ đổi tool và SYSTEM.

Chạy:
  python sql_agent.py "câu hỏi"                        # mặc định: đủ 3 tool, có TIE_HINT, có schema trong SYSTEM
  python sql_agent.py --no-describe "câu hỏi"          # thí nghiệm: bỏ describe_table
  python sql_agent.py --no-tie-hint "câu hỏi"          # thí nghiệm: tắt câu dặn đồng hạng (cấu hình cũ)
  python sql_agent.py --no-schema-in-system "câu hỏi"  # thí nghiệm: agent tự xem cấu trúc bằng tool (cấu hình cũ)
"""
import sys

import sql_tools
from agent import run_agent

SYSTEM = (
    "Bạn là trợ lý phân tích dữ liệu bóng đá, làm việc với một database PostgreSQL chỉ-đọc. "
    "Luôn dùng tool để lấy số liệu, không tự đoán. "
    "Xem cấu trúc bảng trước khi viết SQL. Nếu SQL lỗi, đọc lỗi rồi sửa. "
    "Trả lời ngắn gọn bằng tiếng Việt."
)

# Câu dặn về đồng hạng. BẬT MẶC ĐỊNH từ 2026-11-27: eval SQL 10/10 (tắt: 9/10), không hỏng câu top-N.
TIE_HINT = (
    " Khi tìm giá trị lớn nhất/nhỏ nhất, phải xử lý trường hợp đồng hạng: "
    "không dùng LIMIT 1, hãy lấy mọi dòng bằng giá trị đó."
)


# Câu dặn kiểm tra chất lượng dữ liệu. THÍ NGHIỆM (2026-11-27), tắt mặc định.
# Cố ý viết CHUNG CHUNG, không nhắc tên đội/cầu thủ nào trong bộ câu hỏi (tránh "học tủ").
DQ_HINT = (
    " Dữ liệu có thể bẩn. Trước khi trả lời, kiểm tra nhanh: một thực thể có thể bị lưu dưới nhiều tên/id "
    "(xem toàn bộ bảng danh mục liên quan), và có thể có dòng bị nạp trùng (đối chiếu số dòng với tổng ở bảng khác). "
    "Nếu phát hiện, loại bỏ trùng lặp rồi mới tính."
)

_SCHEMA_CACHE = None  # schema cố định -> chỉ đọc database một lần


# schema_in_system BẬT MẶC ĐỊNH từ 2026-11-27 (eval giai đoạn 3: vẫn 100%, vòng −53%, token −17%).
# Chỉ hợp với database nhỏ: hàng trăm bảng thì không nhét hết vào SYSTEM được.
def run_sql_agent(question, no_describe=False, tie_hint=True, schema_in_system=True, dq_hint=False):
    global _SCHEMA_CACHE
    specs = sql_tools.TOOL_SPECS
    if no_describe:
        # Chỉ giấu MÔ TẢ tool khỏi LLM -> LLM không biết describe_table tồn tại.
        specs = [t for t in specs if t["name"] != "describe_table"]
    system = SYSTEM + TIE_HINT if tie_hint else SYSTEM
    if dq_hint:
        system += DQ_HINT
    if schema_in_system:
        # Đưa sẵn cấu trúc mọi bảng vào SYSTEM. Tool vẫn giữ nguyên (agent vẫn gọi được nếu cần).
        _SCHEMA_CACHE = _SCHEMA_CACHE or sql_tools.schema_overview()
        system += "\n\nCấu trúc database (đã có sẵn, không cần gọi list_tables/describe_table):\n" + _SCHEMA_CACHE
    return run_agent(question, tool_specs=specs, run=sql_tools.run_tool, system=system)


if __name__ == "__main__":
    args = sys.argv[1:]
    no_describe = "--no-describe" in args
    tie_hint = "--no-tie-hint" not in args
    schema_in_system = "--no-schema-in-system" not in args
    args = [a for a in args if a not in ("--no-describe", "--no-tie-hint", "--no-schema-in-system")]

    question = " ".join(args) or "Ai là vua phá lưới, ghi bao nhiêu bàn, đá cho đội nào?"
    print("CÂU HỎI:", question)
    print("TOOL:", [t["name"] for t in sql_tools.TOOL_SPECS if not (no_describe and t["name"] == "describe_table")])
    print("TIE_HINT:", tie_hint, "| SCHEMA TRONG SYSTEM:", schema_in_system)
    run_sql_agent(question, no_describe=no_describe, tie_hint=tie_hint, schema_in_system=schema_in_system)
