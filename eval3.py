"""Giai đoạn 3: thước đo cho agent SQL.
- Chạy mỗi câu N lần (LLM không ổn định -> cần tỉ lệ, không phải 1 lần).
- Chấm chặt: tên phải có, SỐ so theo giá trị (có sai số nhỏ), cụm cấm không được có.
- Đếm chi phí: số vòng, số lần gọi API, số token.
- Lưu toàn bộ messages của mỗi lần chạy để xem lại agent đã làm gì.

  python eval3.py --label baseline                  # 20 câu x 3 lần, cấu hình hiện tại
  python eval3.py --label thu --only 4,17 --repeat 1  # chạy thử vài câu
  python eval3.py --label no-tie --no-tie-hint      # đổi một biến: tắt câu dặn đồng hạng
  python eval3.py --label tool-schema --no-schema-in-system   # cấu hình cũ: agent tự gọi list_tables/describe_table
  python eval3.py --label hard-baseline --questions eval_questions_v2.json   # bộ câu khó (v2)
  python eval3.py --label dirty-baseline --questions eval_questions_v3.json --db epl_dirty   # dữ liệu bẩn (v3)
"""
import argparse
import json
import re
import statistics
import time
from datetime import datetime
from pathlib import Path

import llm
import sql_tools
from sql_agent import run_sql_agent

PAUSE = 4  # giây nghỉ giữa các lần chạy; 429 đã có call_llm tự đợi


# ---------- Chấm điểm ----------

def extract_numbers(text):
    """'Chelsea 29 điểm, 40,61%' -> [29.0, 40.61]. Dấu phẩy thập phân kiểu Việt được đổi thành chấm."""
    text = re.sub(r"(\d),(\d)", r"\1.\2", text)
    return [float(x) for x in re.findall(r"\d+(?:\.\d+)?", text)]


def grade(answer, q):
    """Trả về list lý do sai; list rỗng = đúng."""
    if not answer:
        return ["không có câu trả lời"]
    low = answer.lower()
    found = extract_numbers(answer)
    problems = []
    for name in q["names"]:
        if name.lower() not in low:
            problems.append(f"thiếu tên '{name}'")
    for x in q["numbers"]:
        if not any(abs(f - x) <= 0.05 for f in found):  # 40.61 ~ 40.6 đúng; 15 ~ 5 sai
            problems.append(f"thiếu số {x}")
    for bad in q["forbidden"]:
        if bad.lower() in low:
            problems.append(f"có cụm cấm '{bad}'")
    return problems


# ---------- Lưu log ----------

def to_json(obj):
    """messages có signature dạng bytes -> không ghi được JSON -> thay bằng mô tả ngắn."""
    if isinstance(obj, bytes):
        return f"<signature {len(obj)} bytes>"
    raise TypeError(type(obj))


# ---------- Chạy ----------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True, help="tên cấu hình, vd. baseline")
    ap.add_argument("--repeat", type=int, default=3)
    ap.add_argument("--only", help="chỉ chạy các id này, vd. 4,17")
    ap.add_argument("--no-tie-hint", action="store_true")
    ap.add_argument("--no-describe", action="store_true")
    ap.add_argument("--no-schema-in-system", action="store_true",
                    help="cấu hình cũ: agent tự xem cấu trúc bằng tool (schema trong SYSTEM bật mặc định từ 2026-11-27)")
    ap.add_argument("--questions", default="eval_questions.json", help="bộ câu hỏi, vd. eval_questions_v2.json")
    ap.add_argument("--dq-hint", action="store_true", help="thí nghiệm: dặn kiểm tra dữ liệu bẩn trong SYSTEM")
    ap.add_argument("--db",default="epl", help="database cho agent, vd. epl_dirty (bộ câu v3)")
    args = ap.parse_args()
    sql_tools.DB_NAME = args.db  # phải đặt TRƯỚC lần gọi agent đầu tiên (schema được cache)

    questions = json.loads(Path(args.questions).read_text(encoding="utf-8"))
    if args.only:
        keep = {int(x) for x in args.only.split(",")}
        questions = [q for q in questions if q["id"] in keep]

    config = {"label": args.label, "model": llm.MODEL, "repeat": args.repeat,
              "tie_hint": not args.no_tie_hint, "no_describe": args.no_describe,
              "schema_in_system": not args.no_schema_in_system, "questions": args.questions, "db": args.db, "dq_hint": args.dq_hint}
    out_dir = Path("results") / "stage3" / f"{datetime.now():%Y%m%d-%H%M%S}-{args.label}"
    (out_dir / "traces").mkdir(parents=True)
    print("CẤU HÌNH:", config, "\nLƯU VÀO:", out_dir)

    runs = []
    stopped = False
    for q in questions:
        if stopped:
            break
        for k in range(1, args.repeat + 1):
            print(f"\n===== Câu {q['id']} · lần {k}/{args.repeat}: {q['question']}")
            llm.reset_usage()
            t0 = time.time()
            try:
                r = run_sql_agent(q["question"], no_describe=args.no_describe, tie_hint=not args.no_tie_hint,
                                  schema_in_system=not args.no_schema_in_system, dq_hint=args.dq_hint)
            except llm.DailyQuotaExceeded:
                print("\n!! HẾT HẠN MỨC NGÀY — dừng eval. Các lần đã chạy vẫn được lưu; chạy lại khi hạn mức hồi.")
                stopped = True
                break
            except Exception as e:
                r = {"answer": None, "steps": 0, "tool_calls": 0, "messages": [], "error": str(e)[:300]}
            problems = grade(r["answer"], q)
            run = {"id": q["id"], "rep": k, "tags": q["tags"], "ok": not problems, "problems": problems,
                   "answer": r["answer"], "steps": r["steps"], "tool_calls": r["tool_calls"],
                   "api_calls": llm.USAGE["calls"], "tokens": llm.USAGE["total_tokens"],
                   "seconds": round(time.time() - t0, 1), "error": r.get("error")}
            runs.append(run)
            (out_dir / "traces" / f"q{q['id']:02d}_r{k}.json").write_text(
                json.dumps({**run, "question": q["question"], "messages": r["messages"]},
                           ensure_ascii=False, indent=2, default=to_json), encoding="utf-8")
            print(f"-> {'ĐÚNG' if run['ok'] else 'SAI: ' + '; '.join(problems)}")
            time.sleep(PAUSE)

    # ---------- Tổng kết theo câu ----------
    print("\n\n#  | Đúng | Vòng TB | API TB | Token TB | Nhãn")
    per_q = []
    for q in questions:
        rs = [r for r in runs if r["id"] == q["id"]]
        if not rs:  # bị dừng trước khi tới câu này
            continue
        row = {"id": q["id"], "tags": q["tags"], "correct": sum(r["ok"] for r in rs), "n": len(rs),
               "steps": statistics.mean(r["steps"] for r in rs),
               "api_calls": statistics.mean(r["api_calls"] for r in rs),
               "tokens": statistics.mean(r["tokens"] for r in rs)}
        per_q.append(row)
        print(f"{row['id']:<2} | {row['correct']}/{row['n']}  | {row['steps']:<7.1f} | {row['api_calls']:<6.1f} | "
              f"{row['tokens']:<8.0f} | {','.join(row['tags'])}")

    if not runs:
        print("Không có lần chạy nào hoàn thành.")
        return
    total = {"accuracy": round(100 * sum(r["ok"] for r in runs) / len(runs), 1),
             "stopped_by_daily_quota": stopped,
             "runs": len(runs),
             "avg_steps": round(statistics.mean(r["steps"] for r in runs), 2),
             "avg_api_calls": round(statistics.mean(r["api_calls"] for r in runs), 2),
             "avg_tokens": round(statistics.mean(r["tokens"] for r in runs)),
             "errors": sum(1 for r in runs if r["error"])}
    print(f"\nTỔNG: {total}")
    (out_dir / "summary.json").write_text(
        json.dumps({"config": config, "total": total, "per_question": per_q, "runs": runs},
                   ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Đã lưu {out_dir / 'summary.json'}")


if __name__ == "__main__":
    main()
