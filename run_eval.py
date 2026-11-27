"""Chạy agent trên một bộ câu hỏi, chấm với đáp án, lưu kết quả vào results/.

  python run_eval.py                   # giai đoạn 1: questions.json + agent.py
  python run_eval.py --sql                 # giai đoạn 2: sql_questions.json + sql_agent.py (TIE_HINT bật mặc định)
  python run_eval.py --sql --no-tie-hint   # như trên, tắt câu dặn đồng hạng (để so sánh)
"""
import json
import sys
import time
from datetime import datetime
from pathlib import Path

from agent import run_agent
from llm import MODEL
from sql_agent import run_sql_agent

PAUSE = 10  # giây nghỉ giữa các câu; gói miễn phí chỉ 15 request/phút


def grade(answer, expected):
    """Đúng khi câu trả lời chứa ĐỦ mọi cụm trong expected. Trả về list các cụm bị thiếu."""
    if answer is None:
        return expected
    text = answer.lower().replace(",", ".")  # "2,2" (kiểu Việt) -> "2.2"
    return [e for e in expected if e.lower() not in text]


def main():
    use_sql = "--sql" in sys.argv
    tie_hint = "--no-tie-hint" not in sys.argv
    qfile = "sql_questions.json" if use_sql else "questions.json"
    ask = (lambda q: run_sql_agent(q, tie_hint=tie_hint)) if use_sql else run_agent
    config = {"model": MODEL, "questions": qfile, "tie_hint": tie_hint}
    print("CẤU HÌNH:", config)

    questions = json.loads(Path(qfile).read_text(encoding="utf-8"))
    results = []

    for q in questions:
        print(f"\n===== Câu {q['id']}: {q['question']}")
        try:
            r = ask(q["question"])
        except Exception as e:  # lỗi sau khi thử lại hết -> ghi nhận, chạy câu tiếp
            r = {"answer": None, "steps": 0, "tool_calls": 0, "error": str(e)[:200]}
        r.pop("messages", None)  # log đầy đủ là việc của eval3.py
        missing = grade(r["answer"], q["expected"])
        results.append({**q, **r, "ok": not missing, "missing": missing})
        time.sleep(PAUSE)

    # ---- Bảng tổng kết ----
    print("\n\n#  | Kết quả | Vòng | Tool | Nhãn                      | Thiếu")
    for r in results:
        tags = ",".join(r.get("tags", []))
        print(f"{r['id']:<2} | {'ĐÚNG' if r['ok'] else 'SAI ':<7} | {r['steps']:<4} | {r['tool_calls']:<4} | {tags:<25} | {r['missing'] or ''}")
    n_ok = sum(r["ok"] for r in results)
    print(f"\nĐúng {n_ok}/{len(results)}  ·  {config}")

    # ---- Lưu lại để so sánh giữa các lần chạy ----
    Path("results").mkdir(exist_ok=True)
    name = f"{datetime.now():%Y%m%d-%H%M%S}{'-sql' if use_sql else ''}{'-notiehint' if use_sql and not tie_hint else ''}.json"
    out = Path("results") / name
    out.write_text(json.dumps({**config, "results": results}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Đã lưu {out}")


if __name__ == "__main__":
    main()
