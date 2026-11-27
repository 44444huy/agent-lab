"""So sánh hai lần chạy eval3.py (TRƯỚC và SAU).
Đọc thẳng từ traces/ nên dùng được cả khi lần chạy bị dừng giữa chừng (chưa có summary.json).
Lần chạy lỗi (vd. 429 hết hạn mức) bị LOẠI khỏi phép tính và được đếm riêng.

  python compare.py results/stage3/<thư mục trước> results/stage3/<thư mục sau>
  python compare.py baseline schema-in-system      # đủ: tự tìm thư mục mới nhất có đuôi nhãn đó
"""
import json
import statistics
import sys
from pathlib import Path


def find_dir(arg):
    p = Path(arg)
    if p.is_dir():
        return p
    hits = sorted(Path("results/stage3").glob(f"*-{arg}"))
    if not hits:
        sys.exit(f"Không tìm thấy thư mục kết quả cho '{arg}'")
    return hits[-1]


def load(run_dir):
    """traces/*.json -> {id câu: [các lần chạy hợp lệ]}, số lần lỗi."""
    by_q, errors = {}, 0
    for f in sorted((run_dir / "traces").glob("*.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        if r.get("error"):
            errors += 1
            continue
        by_q.setdefault(r["id"], []).append(r)
    return by_q, errors


def stats(runs):
    return {"ok": sum(r["ok"] for r in runs), "n": len(runs),
            "steps": statistics.mean(r["steps"] for r in runs),
            "tokens": statistics.mean(r["tokens"] for r in runs),
            "tags": runs[0]["tags"]}


def pct(before, after):
    return f"{100 * (after - before) / before:+.0f}%" if before else "—"


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    dir_a, dir_b = find_dir(sys.argv[1]), find_dir(sys.argv[2])
    a, err_a = load(dir_a)
    b, err_b = load(dir_b)
    common = sorted(set(a) & set(b))

    print(f"TRƯỚC: {dir_a.name}   ({sum(map(len, a.values()))} lần hợp lệ, {err_a} lần lỗi bị loại)")
    print(f"SAU  : {dir_b.name}   ({sum(map(len, b.values()))} lần hợp lệ, {err_b} lần lỗi bị loại)")
    if len(common) < max(len(a), len(b)):
        print(f"!! Chỉ so được {len(common)} câu có ở cả hai bên: {common}")

    # ---------- Theo từng câu ----------
    print("\n#  | Đúng trước→sau | Vòng trước→sau | Token trước→sau     | Nhãn")
    flips = []
    for q in common:
        sa, sb = stats(a[q]), stats(b[q])
        mark = ""
        if sa["ok"] / sa["n"] != sb["ok"] / sb["n"]:
            mark = "  <== đổi kết quả"
            flips.append(q)
        print(f"{q:<2} | {sa['ok']}/{sa['n']} → {sb['ok']}/{sb['n']}      | "
              f"{sa['steps']:.1f} → {sb['steps']:.1f}     | "
              f"{sa['tokens']:5.0f} → {sb['tokens']:5.0f} ({pct(sa['tokens'], sb['tokens']):>5}) | "
              f"{','.join(sa['tags'])}{mark}")

    # ---------- Tổng (chỉ trên các câu chung) ----------
    ra = [r for q in common for r in a[q]]
    rb = [r for q in common for r in b[q]]

    def total(rs):
        return (100 * sum(r["ok"] for r in rs) / len(rs),
                statistics.mean(r["steps"] for r in rs),
                statistics.mean(r["api_calls"] for r in rs),
                statistics.mean(r["tokens"] for r in rs))

    acc_a, st_a, api_a, tk_a = total(ra)
    acc_b, st_b, api_b, tk_b = total(rb)
    print("\nTỔNG (trên các câu chung)")
    print(f"  Đúng           : {acc_a:5.1f}% → {acc_b:5.1f}%")
    print(f"  Vòng TB        : {st_a:5.2f} → {st_b:5.2f}  ({pct(st_a, st_b)})")
    print(f"  Gọi API TB     : {api_a:5.2f} → {api_b:5.2f}  ({pct(api_a, api_b)})")
    print(f"  Token TB       : {tk_a:5.0f} → {tk_b:5.0f}  ({pct(tk_a, tk_b)})")
    print(f"  Token / gọi API: {tk_a / api_a:5.0f} → {tk_b / api_b:5.0f}  ({pct(tk_a / api_a, tk_b / api_b)})")

    if flips:
        print("\nCÂU ĐỔI KẾT QUẢ — mở trace để đọc:")
        for q in flips:
            for side, d, runs in (("trước", dir_a, a[q]), ("sau", dir_b, b[q])):
                for r in runs:
                    if not r["ok"]:
                        trace = d / "traces" / f"q{q:02d}_r{r['rep']}.json"
                        print(f"  câu {q} ({side}, lần {r['rep']}): {'; '.join(r['problems'])}  -> {trace}")


if __name__ == "__main__":
    main()
