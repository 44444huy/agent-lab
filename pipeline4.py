"""Giai đoạn 4 — file 5: nối Engineer ⇄ Reviewer thành một luồng, từ YÊU CẦU tới DIFF.

Mẫu evaluator-optimizer. Toàn bộ file này là WORKFLOW (code đi theo đường định sẵn);
agent duy nhất nằm bên trong run_engineer.

    vòng k:  Engineer (agent)  -> CODE chạy test + diff -> Reviewer (1 lần gọi LLM)
             approve -> lưu diff, XONG
             changes -> vòng k+1: GIỮ file trong sandbox, Engineer nhận yêu cầu gốc + comments
    hết MAX_ROUNDS mà chưa approve -> dừng, ghi THẤT BẠI (không lặp mãi)

  python pipeline4.py                    # yêu cầu mặc định team_games
  python pipeline4.py "Tạo view ..."     # yêu cầu khác
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import llm
from engineer import DEFAULT_REQUEST, run_engineer
from reviewer import review

MAX_ROUNDS = 3


def fix_task(request, comments):
    """Yêu cầu cho lượt sửa: đề gốc + việc Reviewer giao. Engineer KHÔNG nhớ lượt trước -> nhắc đọc lại file."""
    return (request + "\n\nĐÂY LÀ LƯỢT SỬA. File bạn viết ở lượt trước vẫn còn trong dự án "
            "(dùng list_files / read_file để xem lại). Reviewer yêu cầu:\n- " + "\n- ".join(comments))


def run_pipeline(request, label="pipeline"):
    out = Path("results") / "stage4" / f"{datetime.now():%Y%m%d-%H%M%S}-{label}"
    out.mkdir(parents=True)
    rounds, status, task = [], "not_approved", request

    for k in range(1, MAX_ROUNDS + 1):
        print(f"\n================ VÒNG {k}: ENGINEER ================")
        eng = run_engineer(task, reset=(k == 1))           # vòng 1: sandbox sạch; vòng sau: giữ file

        before = dict(llm.USAGE)
        rev = review(request, eng["diff"], eng["report"])  # Reviewer luôn so với ĐỀ GỐC, không phải đề đã kèm comment
        rev_calls = llm.USAGE["calls"] - before["calls"]

        print(f"\n---------------- VÒNG {k}: REVIEWER → {rev['verdict'].upper()} (bởi {rev['by']})")
        for c in rev["comments"]:
            print("  •", c)

        rounds.append({"round": k, "task": task, "engineer_answer": eng["answer"], "steps": eng["steps"],
                       "api_calls": eng["api_calls"] + rev_calls, "tokens": eng["tokens"],
                       "all_green": eng["all_green"], "report": eng["report"],
                       "verdict": rev["verdict"], "by": rev["by"], "comments": rev["comments"]})
        (out / f"round{k}_engineer.json").write_text(
            json.dumps(eng["messages"], ensure_ascii=False, indent=2, default=lambda o: f"<signature {len(o)} bytes>"),
            encoding="utf-8")
        (out / f"round{k}.diff").write_text(eng["diff"], encoding="utf-8")

        if rev["verdict"] == "approve":
            status = "approved"
            break
        task = fix_task(request, rev["comments"])

    final_diff = eng["diff"]
    (out / "change.diff").write_text(final_diff, encoding="utf-8")   # thứ người duyệt đọc
    summary = {"request": request, "status": status, "rounds": len(rounds),
               "api_calls": sum(r["api_calls"] for r in rounds), "tokens": sum(r["tokens"] for r in rounds),
               "per_round": rounds}
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary, out


if __name__ == "__main__":
    request = " ".join(sys.argv[1:]) or DEFAULT_REQUEST
    print("YÊU CẦU:", request)
    s, out = run_pipeline(request)
    print("\n================ TỔNG KẾT ================")
    for r in s["per_round"]:
        tests = sum(1 for x in r["report"] if x["kind"] == "test")
        print(f"vòng {r['round']}: Engineer {r['steps']} bước, {tests} test, xanh={r['all_green']} "
              f"→ Reviewer {r['verdict']} ({len(r['comments'])} comment)")
    print(f"KẾT QUẢ: {s['status'].upper()} sau {s['rounds']} vòng | {s['api_calls']} request | {s['tokens']} token")
    print("Diff cho người duyệt:", out / "change.diff")
