# agent-lab

Repo học xây AI agent từ đầu. Chủ repo: Huy, sinh viên năm 3 CNTT, định hướng Data Engineering.

## Cách làm việc với tôi

- Giải thích bằng tiếng Việt, đi từ cơ bản, giải thích code từng dòng.
- Trước khi viết công thức nào, giải thích ý nghĩa từng đại lượng trong công thức.
- Đây là repo để HỌC: ưu tiên code ngắn, dễ hiểu hơn là code "xịn". Claude viết code, tôi tập trung hiểu kiến trúc; làm từng file một, mỗi phần giải thích nó nằm đâu trong kiến trúc và kèm một thí nghiệm để tôi đoán trước kết quả rồi chạy.
- Chỉ ra chỗ tôi hiểu sai, kể cả khi tôi nói tự tin.

## Công nghệ

- Python, môi trường ảo trong `.venv/`.
- LLM: Gemini API, gói miễn phí. Thư viện `google-genai`, key trong `.env` (biến `GEMINI_API_KEY`). Không bao giờ commit `.env`.
- Gói miễn phí: dữ liệu có thể bị Google dùng để cải thiện sản phẩm và có giới hạn request. Chỉ dùng dữ liệu công khai hoặc dữ liệu giả (NYC Taxi, EPL), KHÔNG dùng dữ liệu công ty.
- Gói phần gọi LLM vào một hàm riêng (ví dụ `call_llm(messages, tools)`) để có thể đổi nhà cung cấp (Claude, Gemini…) mà không sửa phần còn lại.
- Không dùng framework agent (LangChain…) cho phần lõi, kể cả giai đoạn 4: vòng lặp `run_agent` + `call_llm` tự viết là đủ. Chỉ đưa framework vào khi chỉ ra được nó giải quyết vấn đề cụ thể nào; nếu muốn tìm hiểu thì làm một bản so sánh riêng, không thay lõi.

## Kiến thức nền đã học

Bài "Building Effective Agents" của Anthropic:
- Workflow: đường code định sẵn. Agent: LLM tự quyết định bước tiếp và cách dùng tool.
- 5 mẫu workflow: prompt chaining, routing, parallelization (sectioning / voting), orchestrator-workers, evaluator-optimizer.
- Agent = LLM dùng tool dựa trên phản hồi từ môi trường, trong một vòng lặp, có điều kiện dừng.
- Bắt đầu từ cái đơn giản nhất; thiết kế tool kỹ như thiết kế prompt (poka-yoke); cần eval và ground truth.

## Lộ trình 8 tuần

| Giai đoạn | Việc | Xong khi |
|---|---|---|
| 0. Chuẩn bị | Đọc bài, dựng môi trường | ĐÃ XONG |
| 1. Vòng lặp từ đầu (tuần 1) | Agent ~100 dòng, không framework, 2–3 tool đơn giản (máy tính, đọc file, tìm kiếm) | Giải được 5 câu hỏi cần ≥2 lần gọi tool, không lặp vô hạn — ĐẠT 5/5 (2026-11-26) |
| 2. Agent SQL chỉ-đọc (tuần 2) | Tự viết và chạy SQL trên bản sao dữ liệu, tài khoản chỉ đọc | Chạy được và tự sửa khi SQL lỗi — ĐẠT (2026-11-27): 10/10 với TIE_HINT, 2 lần tự sửa lỗi |
| 3. Eval và quan sát (tuần 3) | 15–20 câu hỏi có đáp án, log mọi bước, đổi một biến mỗi lần | Có số liệu trước/sau và giải thích được — ĐẠT (2026-11-27): 2 cặp đầy đủ (schema-in-system: vòng −53%, token −17%; dq-hint trên dữ liệu bẩn: 0 tác dụng) |
| 4. Đề xuất, kiểm chứng, duyệt (tuần 4) | Engineer viết transform + test trong sandbox, Reviewer soát, xuất diff. Eval bằng **test ẩn** (người viết, Engineer không thấy) | 3–5 yêu cầu transform chạy từ yêu cầu đến diff không cần can thiệp, và diff qua test ẩn ở phần lớn yêu cầu — ĐẠT (2026-11-30): 4 yêu cầu × 2 lần, 8/8 tới diff, 7/8 qua hết test ẩn, 1 lần duyệt nhầm (standings: tự thêm luật phân định hạng) |
| 5a. Chẩn đoán trên event giả (tuần 5) | Event schema-change giả (JSON mô phỏng message Debezium) + kịch bản dựng sẵn có đáp án; code tính schema diff, LLM phân loại phần mơ hồ | Phân loại đúng phần lớn kịch bản, có eval trước/sau |
| 5b. Pipeline thật, chỉ-đọc (tuần 6) | Dựng Debezium → Kafka → Iceberg, nối bộ phân loại 5a vào event thật, agent viết báo cáo | Cùng kịch bản chạy trên pipeline thật cho kết quả như 5a |
| 6. Đề xuất sửa, tự động có chọn lọc (tuần 7–8) | Agent mở PR/diff cho thay đổi an toàn (dùng lại Engineer/Reviewer giai đoạn 4) | Có ít nhất một loại thay đổi tin tưởng cho chạy tự động |

Nguyên tắc: một biến mỗi lần; eval trước, tinh chỉnh sau; ground truth do người đặt, không để agent tự chấm bài mình; quyền ghi luôn hẹp (chỉ sandbox/branch); không thêm role khi chưa cần; bắt đầu bằng dữ liệu giả, hạ tầng thật sau.

## Mục tiêu dài hạn (giai đoạn 5–6)

Pipeline tự thích nghi với thay đổi schema, thiết kế dạng ROUTING:

```
Event từ Kafka
  → Code: schema version có đổi không? (không → đi thẳng)
  → Code: tính schema diff
  → LLM (một lần gọi, có thể voting): chỉ phân loại phần mơ hồ — đổi tên hay xoá+thêm, ý nghĩa có đổi không
  → Code: bảng quy tắc gán mức nghiêm trọng
       ├ info   → tự áp dụng, ghi log
       ├ review → báo engineer, pipeline vẫn chạy
       └ block  → event mới vào topic chờ, báo engineer
              ├ accept  → AGENT sửa code downstream, chạy test trên sandbox, xuất diff để duyệt
              └ discard → chuyển vào quarantine, KHÔNG xoá
```

Phân loại là một lần gọi LLM, không phải agent. Chỉ bước sửa code downstream mới cần agent (không biết trước phải sửa bao nhiêu file).
Bài học giai đoạn 3 ủng hộ thiết kế này: agent không tự kiểm tra chất lượng dữ liệu (dặn cũng không làm) → mọi phép kiểm tra (diff, đếm trùng, đối chiếu tổng) do CODE làm, LLM chỉ đọc kết quả.

## Trạng thái hiện tại

### Môi trường và giới hạn
- Model: `gemini-3.5-flash-lite` (đặt trong `llm.py`). `gemini-3.5-flash` hay 503; `gemini-2.5-flash` bị chặn với tài khoản mới; 3.7/3.8 hay 503 ở gói miễn phí.
- Gói miễn phí: **15 request/phút, 500 request/ngày** (theo project + model). Hạn mức ngày reset ~15:00 VN. Một request thử thành công KHÔNG có nghĩa là còn đủ hạn mức.
- `call_llm`: 429 theo phút → đợi 30s thử lại; 429 theo ngày → ném `DailyQuotaExceeded` (eval tự dừng, vẫn lưu phần đã chạy); 5xx → đợi tăng dần.
- Postgres 17 trong Docker (`docker compose up -d`, port 5434, cần mở Docker Desktop). Database `epl` (dữ liệu giả, `db/seed.py`) và `epl_dirty` (bản sao + 4 lỗi im lặng, `db/seed_dirty.py`). Role `agent_ro` chỉ-đọc (kiểm tra: `db/check_readonly.py`). Mật khẩu test trong `.env` (`PG_ADMIN_PASSWORD`, `PG_RO_PASSWORD`). pgAdmin: http://localhost:5050 (`PGADMIN_EMAIL`/`PGADMIN_PASSWORD`; server "agent-lab (chỉ đọc)" dùng `agent_ro`).

### Giai đoạn 1 — ĐẠT
- `llm.py` (call_llm + phiên dịch Gemini), `tools.py` (calculator, read_file trong `data/`), `agent.py` (vòng lặp, MAX_STEPS=10, danh sách file trong SYSTEM), `run_eval.py` + `questions.json` → 5/5.

### Giai đoạn 2 — ĐẠT
- Agent SQL: `sql_agent.py` + `sql_tools.py` (list_tables, describe_table, run_sql ≤50 dòng; chọn database qua `sql_tools.DB_NAME`).
- **Mặc định hiện tại**: `TIE_HINT` BẬT (tắt: `--no-tie-hint`), schema trong SYSTEM BẬT (tắt: `--no-schema-in-system`), `DQ_HINT` TẮT (bật: `--dq-hint`).
- Bộ cũ: `sql_questions.json` (10 câu), đáp án `db/truth.sql`. Chạy: `python run_eval.py --sql`.

### Giai đoạn 3 — ĐẠT (2026-11-27)
- Thước đo: `eval3.py` (chạy lặp, chấm theo tên/số/cụm cấm, lưu trace vào `results/stage3/`) + `compare.py <nhãn trước> <nhãn sau>`.
- Bộ câu và kết quả (cấu hình mặc định hiện tại):
  | Bộ | File | Đáp án | Kết quả |
  |---|---|---|---|
  | Cơ bản, 20 câu | `eval_questions.json` | `db/truth.sql` | 100% (run `schema-in-system`, 2.15 vòng, 2168 token) |
  | Khó (SQL), id 21–30 | `eval_questions_v2.json` | `db/truth_v2.sql` | 100% (`hard-baseline`) — kỹ thuật SQL khó không khó với LLM |
  | Dữ liệu bẩn, id 31–38 (`--db epl_dirty`) | `eval_questions_v3.json` | `db/truth_v3.sql` | **75%** (`dirty-baseline`) — né bẫy thấy trong schema, dính 3/3 bẫy chỉ thấy trong dữ liệu (câu 34 đội hai id, câu 36 dòng nạp trùng) |
- Hai cặp trước/sau: `--schema-in-system` (giữ, bật mặc định); `--dq-hint` (75% → 75%, không tác dụng: dặn ≠ làm).
- Còn để ngỏ (làm sau nếu cần): kiểm tra chất lượng dữ liệu bằng code đưa vào context (đo trên bộ v3); mức suy nghĩ của Gemini.
- Điểm yếu đã biết: chấm theo chuỗi/số vẫn thô; mỗi cấu hình mới chạy 1 lần × 3 lặp.

### Giai đoạn 4 — ĐẠT (2026-11-30)
- Eval: `evals/stage4/` (requests.json; mỗi view: reference.sql, hidden_tests/, mutants/). `python eval4.py --validate` (test ẩn: đáp án xanh, mutant đỏ, không gọi LLM); `python eval4.py --label X [--repeat 2] [--only view]` → `results/stage4/eval/`. Baseline: 7/8 qua hết test ẩn, approved_but_wrong = 1 (standings lần 2: Engineer thêm `gd DESC, gf DESC` trái đề, test của nó mã hoá cùng cách hiểu sai, Reviewer không thấy), TB 1.75 vòng, 16.9 request, 31k token.
- Còn để ngỏ: Reviewer yếu ở "logic có khớp đề không" (ứng viên thí nghiệm: bắt Reviewer đối chiếu từng điều kiện ↔ dòng SQL; hoặc cho Reviewer chạy SQL).
- Kiến trúc đề xuất (evaluator-optimizer), chưa code:
  - CODE tạo sandbox: thư mục làm việc riêng + schema Postgres `sandbox`, role `agent_sb` chỉ được tạo trong `sandbox`, `public` chỉ đọc.
  - ENGINEER = `run_agent` với tool list_files/read_file/write_file (chỉ `transforms/`, `tests/` trong sandbox), run_sql (chỉ đọc), run_tests. Transform = file SQL một câu SELECT (code bọc thành VIEW). Test = file SQL, đạt khi trả 0 dòng (kiểu dbt).
  - CODE tạo diff + kết quả test → REVIEWER = MỘT lần `call_llm` trả JSON `{"verdict": "approve"|"changes", "comments": [...]}`. Tối đa 3 vòng Engineer ⇄ Reviewer.
  - Đầu ra: file diff để người duyệt. Chấm bằng test ẩn chạy trên view cuối cùng.
- File 1 XONG (2026-11-29): `db/setup_sandbox.py` tạo role `agent_sb` (mật khẩu test `PG_SB_PASSWORD` trong `.env`) + schema `sandbox` (chủ = admin), `reset_sandbox()`; 13/13 phép thử vượt rào đúng kỳ vọng. Phát hiện: `statement_timeout` tắt được bằng `SET` → `sandbox_tools.py` phải có timeout phía Python.
- File 2 XONG (2026-11-30): `sandbox_tools.py`. Bản gốc `pipeline/` (transforms/, tests/; có sẵn ví dụ `dim_teams`), bản sao `sandbox_work/` (gitignore). Code gọi: `new_workspace()`, `run_tests_report(tests_dir)` (tests_dir để chạy test ẩn), `make_diff()`. Tool agent: list_files, read_file, write_file (chỉ transforms/ tests/, tên `[a-z_][a-z0-9_]*.sql`, transform không có `;` giữa), run_sql (agent_sb), run_tests (dựng lại view từ file → file là sự thật). Timeout 10s phía Python (`conn.cancel_safe` qua `threading.Timer`). Demo `python sandbox_tools.py`: 5 phép vượt rào đều bị chặn, `pipeline/` không bị đụng.
- File 3 XONG (2026-11-30): `engineer.py` — `run_engineer(request)`: new_workspace → run_agent (sandbox_tools, SYSTEM quy ước + quy trình + schema, MAX_STEPS=20; `run_agent` có thêm tham số `max_steps`) → code tự chạy lại `run_tests_report` (`all_green`) → `make_diff`. Lưu `results/stage4/<ts>-engineer/` (trace.json, change.diff). Lần đầu (team_games): 7 vòng, transform đúng, mọi test xanh, NHƯNG chỉ 2 test cho ~6 điều kiện (dặn "test từng điều kiện" không được làm) → cần Reviewer + test ẩn.
- File 4 XONG (2026-11-30): `reviewer.py` — `review(request, diff, report)`: MỘT lần `call_llm` không tool → JSON `{verdict, comments}` (`parse_verdict` bóc JSON). Chốt code: test đỏ / diff rỗng → "changes" không hỏi LLM; JSON hỏng → "changes". Thí nghiệm 3+3 lần: bản thật changes 3/3 (thiếu test result, ga); bản cài lỗi đội khách changes 3/3, chỉ đúng dòng sai 2/3. Chưa thấy approve lần nào.
- File 5 XONG (2026-11-30): `pipeline4.py` — `run_pipeline(request)`: tối đa 3 vòng Engineer → test + diff → Reviewer; lượt sửa giữ file (`run_engineer(reset=False)`), đề = gốc + comments; Reviewer so với đề gốc. Lưu `results/stage4/<ts>-pipeline/` (summary.json, roundK_engineer.json, roundK.diff, change.diff). Lần đầu team_games: APPROVED sau 2 vòng (3 → 5 test), 18 request, 29k token; mutation test 3/3 lỗi cài vào bị bắt.
- Thứ tự file: `db/setup_sandbox.py` (xong) → `sandbox_tools.py` (xong) → `engineer.py` (xong) → `reviewer.py` (xong) → `pipeline4.py` (xong) → bộ yêu cầu + test ẩn → eval.
- Yêu cầu đầu tiên dự kiến: view `team_games` (unpivot `matches` thành 2 dòng/trận, bỏ trận hoãn).

### Tài liệu
- `nhat-ky.md`: mỗi thí nghiệm — làm gì, kết quả, vì sao.
- `docs/messages.md`: kiến trúc message (định dạng của mình, định dạng Gemini, bảng ánh xạ). Sửa định dạng message thì cập nhật file này.
- `docs/ly-thuyet.md`: agent, context, model/effort/context, thought_signature, 4 cơ chế "khôn lên", lỗi API, eval, dữ liệu bẩn.
- `docs/postgres.md`: 3 tầng, information_schema, chuỗi kết nối, psycopg, cursor, 2 lớp chỉ-đọc, SQL bộ câu khó (ví dụ chạy được: `db/hoc_sql.sql`).
- Khi trao đổi lý thuyết mới, cập nhật ba file docs này.
