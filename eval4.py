"""Giai đoạn 4 — eval: chấm cả hệ thống Engineer ⇄ Reviewer bằng TEST ẨN.

evals/stage4/
    requests.json                 đề bài (Engineer + Reviewer THẤY)
    <view>/reference.sql          transform chuẩn = đáp án (KHÔNG LLM nào thấy)
    <view>/hidden_tests/*.sql     test ẩn, CODE chạy trên view của agent (KHÔNG LLM nào thấy)
    <view>/mutants/*.sql          transform cố ý sai, chỉ để kiểm tra test ẩn

  python eval4.py --validate                     # kiểm tra test ẩn: đáp án phải XANH, mỗi mutant phải ĐỎ (không gọi LLM)
  python eval4.py --label baseline --repeat 2    # chạy pipeline4 cho mọi yêu cầu, chấm bằng test ẩn
  python eval4.py --label thu --only standings --repeat 1
"""
import argparse
import json
import shutil
import statistics
from datetime import datetime
from pathlib import Path

import llm
import sandbox_tools as st
from pipeline4 import run_pipeline

ROOT = Path("evals/stage4")


def hidden_report(view):
    """Chạy test ẩn trên những gì ĐANG nằm trong sandbox_work/transforms. Kết quả chỉ vào file eval, không vào messages."""
    return [r for r in st.run_tests_report(tests_dir=ROOT / view / "hidden_tests") if r["kind"] == "test"]


def score(report):
    """(số test ẩn đạt, tổng số test ẩn)."""
    return sum(r["status"] == "ĐẠT" for r in report), len(report)


def install(view, sql_file):
    """Đặt một transform vào sandbox (dùng cho validate: đáp án hoặc mutant)."""
    st.new_workspace()
    shutil.copy(sql_file, st.WORK_DIR / "transforms" / f"{view}.sql")


def validate(requests):
    ok_all = True
    for q in requests:
        v = q["view"]
        install(v, ROOT / v / "reference.sql")
        p, n = score(hidden_report(v))
        good = p == n
        print(f"\n[{v}] đáp án chuẩn: {p}/{n} test ẩn đạt {'✓' if good else '✗ TEST ẨN SAI!'}")
        ok_all &= good
        for m in sorted((ROOT / v / "mutants").glob("*.sql")):
            install(v, m)
            rep = hidden_report(v)
            red = [r["name"].removeprefix(v + "_") for r in rep if r["status"] != "ĐẠT"]
            print(f"   mutant {m.stem:<22} đỏ: {red or '✗ KHÔNG test nào bắt được!'}")
            ok_all &= bool(red)
    st.new_workspace()   # dọn
    print("\nKẾT LUẬN:", "test ẩn dùng được" if ok_all else "CÓ VẤN ĐỀ, sửa test ẩn trước khi eval")


def run_eval(requests, label, repeat):
    out = Path("results") / "stage4" / "eval" / f"{datetime.now():%Y%m%d-%H%M%S}-{label}"
    out.mkdir(parents=True)
    runs, stopped = [], False
    for q in requests:
        for k in range(1, repeat + 1):
            print(f"\n################ {q['view']} · lần {k}/{repeat}")
            try:
                s, pdir = run_pipeline(q["request"], label=f"eval-{q['view']}")
            except llm.DailyQuotaExceeded:
                print("!! HẾT HẠN MỨC NGÀY — dừng eval, vẫn lưu phần đã chạy.")
                stopped = True
                break
            rep = hidden_report(q["view"])          # chấm cái Engineer để lại sau vòng cuối
            p, n = score(rep)
            runs.append({"view": q["view"], "rep": k, "status": s["status"], "rounds": s["rounds"],
                         "hidden_passed": p, "hidden_total": n, "perfect": p == n,
                         "agent_tests": sum(1 for r in s["per_round"][-1]["report"] if r["kind"] == "test"),
                         "api_calls": s["api_calls"], "tokens": s["tokens"], "pipeline_dir": str(pdir),
                         "hidden": [{"name": r["name"], "status": r["status"], "detail": r["detail"][:500]} for r in rep]})
            print(f"-> {s['status']} sau {s['rounds']} vòng | test ẩn {p}/{n}")
        if stopped:
            break

    print(f"\n{'View':<14}| Lần | Duyệt        | Vòng | Test agent | Test ẩn | Request")
    for r in runs:
        print(f"{r['view']:<14}| {r['rep']:<4}| {r['status']:<13}| {r['rounds']:<5}| {r['agent_tests']:<11}| "
              f"{r['hidden_passed']}/{r['hidden_total']:<6}| {r['api_calls']}")
    if runs:
        total = {"runs": len(runs), "perfect": sum(r["perfect"] for r in runs),
                 "approved": sum(r["status"] == "approved" for r in runs),
                 "approved_but_wrong": sum(r["status"] == "approved" and not r["perfect"] for r in runs),
                 "avg_rounds": round(statistics.mean(r["rounds"] for r in runs), 2),
                 "avg_api_calls": round(statistics.mean(r["api_calls"] for r in runs), 1),
                 "avg_tokens": round(statistics.mean(r["tokens"] for r in runs)),
                 "stopped_by_daily_quota": stopped}
        print("\nTỔNG:", total)
        (out / "summary.json").write_text(json.dumps({"label": label, "repeat": repeat, "total": total, "runs": runs},
                                                     ensure_ascii=False, indent=2), encoding="utf-8")
        print("Đã lưu", out / "summary.json")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--validate", action="store_true")
    ap.add_argument("--label")
    ap.add_argument("--repeat", type=int, default=2)
    ap.add_argument("--only", help="chỉ chạy các view này, vd. standings,player_stats")
    args = ap.parse_args()

    requests = json.loads((ROOT / "requests.json").read_text(encoding="utf-8"))
    if args.only:
        keep = set(args.only.split(","))
        requests = [q for q in requests if q["view"] in keep]
    if args.validate:
        validate(requests)
    else:
        if not args.label:
            ap.error("cần --label (hoặc --validate)")
        run_eval(requests, args.label, args.repeat)
