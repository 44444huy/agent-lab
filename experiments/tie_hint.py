"""Thí nghiệm 2: dặn về đồng hạng trong SYSTEM có giúp nêu đủ các đội không?
Chạy cùng một câu N lần cho mỗi cấu hình, đếm số lần nêu đủ cả Liverpool và Chelsea."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # để import được sql_agent ở thư mục gốc
from sql_agent import run_sql_agent

QUESTION = "Đội nào thắng nhiều trận sân nhà nhất?"
EXPECTED = ["Liverpool", "Chelsea"]  # đồng hạng 5 trận (kiểm tra bằng SQL tay)
N = 3

CONFIGS = [False, True]
if "--only-hint" in sys.argv:  # baseline đã chạy rồi thì chỉ chạy phần có hint
    CONFIGS = [True]

summary = []
for tie_hint in CONFIGS:
    for i in range(1, N + 1):
        print(f"\n===== tie_hint={tie_hint} · lần {i}")
        r = run_sql_agent(QUESTION, tie_hint=tie_hint)
        ans = r["answer"] or ""
        ok = all(e in ans for e in EXPECTED)
        summary.append((tie_hint, i, ok, r["steps"], ans.replace("\n", " ")[:90]))
        time.sleep(5)

print("\n\ntie_hint | lần | Đủ 2 đội | Vòng | Trả lời")
for tie_hint, i, ok, steps, ans in summary:
    print(f"{str(tie_hint):<8} | {i:<3} | {'CÓ' if ok else 'KHÔNG':<8} | {steps:<4} | {ans}")
