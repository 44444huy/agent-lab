"""Giai đoạn 4 — file 3: agent ENGINEER.

Engineer = vòng lặp run_agent của giai đoạn 1, chỉ đổi 3 thứ (giống sql_agent.py):
    tool   : sandbox_tools (đọc/ghi file trong sandbox_work/, run_sql, run_tests)
    SYSTEM : quy ước dự án + quy trình làm việc + cấu trúc database
    số vòng: nhiều hơn (viết file -> chạy test -> sửa -> chạy lại ... tốn vòng)

CODE bao quanh agent (agent không tự làm, cũng không thể bỏ qua):
    trước : new_workspace()     -> sandbox sạch, giống hệt mọi lần
    sau   : run_tests_report()  -> TỰ chạy lại test, không tin lời agent kể "test đã xanh"
            make_diff()         -> thứ duy nhất đi ra khỏi sandbox

  python engineer.py                       # yêu cầu mặc định: team_games
  python engineer.py "Tạo view ..."        # yêu cầu khác
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import llm
import sandbox_tools
import sql_tools
from agent import run_agent

MAX_STEPS = 20

SYSTEM = (
    "Bạn là data engineer trong một dự án SQL trên PostgreSQL (dữ liệu bóng đá giả).\n"
    "Quy ước dự án:\n"
    "- transforms/<ten>.sql: MỘT câu SELECT, sẽ được dựng thành view sandbox.<ten>. Đọc bảng gốc ở schema public.\n"
    "- tests/<ten>.sql: câu SELECT tìm các dòng SAI. Test ĐẠT khi trả về 0 dòng. "
    "Gọi view bằng tên đầy đủ sandbox.<ten>. Đặt tên test là <ten_view>_<dieu_kien>, vd. team_games_hai_dong_moi_tran.\n"
    "Quy trình:\n"
    "1. Xem file có sẵn trong dự án để theo đúng quy ước.\n"
    "2. Xem dữ liệu bằng run_sql nếu cần.\n"
    "3. Viết transform, rồi viết test cho TỪNG điều kiện trong yêu cầu (ít nhất 2 test).\n"
    "4. Gọi run_tests. Nếu có LỖI hoặc TRƯỢT: sửa transform (không sửa test cho dễ qua), chạy lại.\n"
    "5. Khi mọi test ĐẠT: trả lời ngắn gọn bằng tiếng Việt — đã viết file nào, test nào, kết quả.\n"
)

_SCHEMA = None


def run_engineer(request, max_steps=MAX_STEPS, reset=True):
    """reset=False: GIỮ file trong sandbox_work/ từ lượt trước (pipeline4 dùng khi Engineer sửa theo Reviewer)."""
    global _SCHEMA
    _SCHEMA = _SCHEMA or sql_tools.schema_overview()   # cấu trúc 4 bảng (bài học giai đoạn 3: bớt vòng xem schema)
    system = SYSTEM + "\nCấu trúc database (schema public):\n" + _SCHEMA

    if reset:
        sandbox_tools.new_workspace()                    # CODE: sandbox sạch
    before = dict(llm.USAGE)                             # đếm request/token của RIÊNG lượt này
    r = run_agent(request, tool_specs=sandbox_tools.TOOL_SPECS, run=sandbox_tools.run_tool,
                  system=system, max_steps=max_steps)
    r["report"] = sandbox_tools.run_tests_report()     # CODE: tự kiểm lại, không tin lời agent
    r["all_green"] = bool(r["report"]) and all(x["status"] in ("OK", "ĐẠT") for x in r["report"])
    r["diff"] = sandbox_tools.make_diff()               # CODE: diff ra ngoài
    r["api_calls"] = llm.USAGE["calls"] - before["calls"]
    r["tokens"] = llm.USAGE["total_tokens"] - before["total_tokens"]
    return r


def save(r, request, label="engineer"):
    """Lưu toàn bộ trace để đọc lại agent đã làm gì (signature bytes -> mô tả ngắn, như eval3)."""
    out = Path("results") / "stage4" / f"{datetime.now():%Y%m%d-%H%M%S}-{label}"
    out.mkdir(parents=True)
    (out / "trace.json").write_text(json.dumps({"request": request, **r}, ensure_ascii=False, indent=2,
                                               default=lambda o: f"<signature {len(o)} bytes>"), encoding="utf-8")
    (out / "change.diff").write_text(r["diff"], encoding="utf-8")
    return out


DEFAULT_REQUEST = (
    "Tạo view team_games từ bảng matches: mỗi trận thành 2 dòng, mỗi dòng nhìn từ góc một đội. "
    "Các cột: match_id, match_date, team_id, opponent_id, is_home (true nếu đội đó đá sân nhà), "
    "gf (số bàn đội đó ghi), ga (số bàn đội đó thủng lưới), result ('W' thắng, 'D' hoà, 'L' thua). "
    "Viết test cho view."
)

if __name__ == "__main__":
    request = " ".join(sys.argv[1:]) or DEFAULT_REQUEST
    print("YÊU CẦU:", request)
    r = run_engineer(request)
    print("\n===== CODE TỰ KIỂM LẠI (không tin lời agent) =====")
    for x in r["report"]:
        print(f"{x['kind']:<9} {x['name']:<40} {x['status']}")
    print(f"Tất cả xanh: {r['all_green']} | vòng: {r['steps']} | gọi tool: {r['tool_calls']} "
          f"| gọi API: {r['api_calls']} | token: {r['tokens']}")
    print("\n===== DIFF =====\n" + (r["diff"] or "(không có thay đổi)"))
    print("Đã lưu:", save(r, request))
