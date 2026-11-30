"""Giai đoạn 4 — file 4: REVIEWER.

Reviewer KHÔNG phải agent: không tool, không vòng lặp. Chỉ MỘT lần call_llm:
    đầu vào : yêu cầu + diff + kết quả test (do CODE chạy, không phải lời Engineer kể)
    đầu ra  : JSON {"verdict": "approve" | "changes", "comments": ["...", ...]}
Vì sao không cần agent: mọi thứ cần đọc đã được CODE gom sẵn; Reviewer chỉ đọc rồi phán.

Hai chốt CODE (LLM không vượt qua được):
    1. Test còn đỏ  -> "changes", KHÔNG cần hỏi LLM (việc code tự quyết được thì không giao cho LLM).
    2. LLM trả về không đọc được thành JSON hợp lệ -> coi là "changes" (lỗi thì nghiêng về phía an toàn).

  python reviewer.py            # thí nghiệm trên lần chạy Engineer gần nhất: bản thật + bản cài lỗi, mỗi bản 3 lần
"""
import json
import re
import sys
from pathlib import Path

import llm

SYSTEM = (
    "Bạn là reviewer khó tính cho một dự án SQL transform trên PostgreSQL. "
    "Bạn nhận: YÊU CẦU, DIFF (file mới/sửa), và KẾT QUẢ TEST do hệ thống chạy.\n"
    "Kiểm tra lần lượt:\n"
    "1. Transform có làm ĐÚNG từng điều kiện trong yêu cầu không (tên cột, logic, sân nhà/sân khách, thắng/hoà/thua...)? "
    "Đọc kỹ từng dòng SQL.\n"
    "2. Mỗi điều kiện trong yêu cầu có ít nhất một test kiểm tra nó không? Liệt kê điều kiện CHƯA có test.\n"
    "3. Test có thật sự bắt được lỗi không (test luôn trả 0 dòng dù transform sai là test vô dụng)?\n"
    "Chỉ 'approve' khi không còn vấn đề nào. Mỗi comment là một việc cụ thể Engineer phải làm.\n"
    "Trả lời DUY NHẤT một JSON, không thêm chữ nào khác:\n"
    '{"verdict": "approve" hoặc "changes", "comments": ["...", "..."]}'
)


def format_report(report):
    """list dict của run_tests_report -> chữ cho LLM (giống run_tests)."""
    return "\n".join(f"{r['kind']} {r['name']}: {r['status']}" + (f" — {r['detail'][:300]}" if r["detail"] else "")
                     for r in report) or "(không có test nào)"


def parse_verdict(text):
    """Chữ LLM trả về -> dict hợp lệ, hoặc None. LLM hay bọc JSON trong ```json ... ``` nên bóc ra trước."""
    m = re.search(r"\{.*\}", text, re.DOTALL)            # lấy từ dấu { đầu tiên tới } cuối cùng
    if not m:
        return None
    try:
        data = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
    if data.get("verdict") not in ("approve", "changes") or not isinstance(data.get("comments"), list):
        return None
    return {"verdict": data["verdict"], "comments": [str(c) for c in data["comments"]]}


def review(request, diff, report):
    # Chốt 1: test đỏ thì code tự trả lời, không tốn request
    red = [r for r in report if r["status"] not in ("OK", "ĐẠT")]
    if red:
        return {"verdict": "changes", "by": "code",
                "comments": [f"{r['kind']} {r['name']}: {r['status']} — {r['detail'][:300]}" for r in red]}
    if not diff:
        return {"verdict": "changes", "by": "code", "comments": ["Chưa có thay đổi nào trong dự án."]}

    user = f"YÊU CẦU:\n{request}\n\nDIFF:\n{diff}\n\nKẾT QUẢ TEST:\n{format_report(report)}"
    reply = llm.call_llm([{"role": "user", "content": user}], system=SYSTEM)   # không tool -> đúng một lần gọi
    verdict = parse_verdict(reply["content"])
    # Chốt 2: không đọc được -> an toàn = không duyệt
    if verdict is None:
        return {"verdict": "changes", "by": "code",
                "comments": [f"Reviewer trả về sai định dạng, không duyệt: {reply['content'][:200]!r}"]}
    return {**verdict, "by": "llm"}


# ---------- Thí nghiệm ----------

def plant_bug(diff):
    """Cài lỗi logic mà 2 test của Engineer KHÔNG bắt được: đội khách bị tính thắng khi ĐỘI NHÀ thắng."""
    return diff.replace("WHEN away_goals > home_goals THEN 'W'", "WHEN home_goals > away_goals THEN 'W'", 1)


if __name__ == "__main__":
    runs = sorted(Path("results/stage4").glob("*-engineer"))
    trace_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else runs[-1]
    t = json.loads((trace_dir / "trace.json").read_text(encoding="utf-8"))
    print("Đọc lần chạy Engineer:", trace_dir)

    buggy = plant_bug(t["diff"])
    assert buggy != t["diff"], "không tìm thấy chỗ để cài lỗi"
    for name, diff in [("BẢN THẬT (đúng logic, thiếu test)", t["diff"]), ("BẢN CÀI LỖI (đội khách sai W)", buggy)]:
        print(f"\n########## {name}")
        for k in range(1, 4):
            v = review(t["request"], diff, t["report"])
            print(f"\n--- lần {k}: {v['verdict'].upper()} (quyết bởi {v['by']})")
            for c in v["comments"]:
                print("  •", c)
