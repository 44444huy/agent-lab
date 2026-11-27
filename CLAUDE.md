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
- Chưa dùng framework agent (LangChain…) cho đến giai đoạn 4.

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
| 4. Đề xuất, kiểm chứng, duyệt (tuần 4) | Engineer viết transform + test trong sandbox, Reviewer soát, xuất diff | Chạy từ yêu cầu đến diff không cần can thiệp |
| 5. Chẩn đoán pipeline thật, chỉ-đọc (tuần 5–6) | Schema diff + log từ pipeline Debezium → Kafka → Iceberg, agent viết báo cáo | Phân loại đúng phần lớn kịch bản dựng sẵn |
| 6. Đề xuất sửa, tự động có chọn lọc (tuần 7–8) | Agent mở PR/diff cho thay đổi an toàn | Có ít nhất một loại thay đổi tin tưởng cho chạy tự động |

Nguyên tắc: một biến mỗi lần; eval trước, tinh chỉnh sau; quyền ghi luôn hẹp (chỉ sandbox/branch); không thêm role khi chưa cần.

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

## Trạng thái hiện tại

- Giai đoạn 0 XONG (2026-11-26): `.venv`, thư viện, `.env`, `hello.py` gọi Gemini thành công.
- Model đang dùng: `gemini-3.5-flash-lite` (đặt trong `llm.py`; `gemini-3.5-flash` cũng hay 503). `gemini-2.5-flash` bị chặn với tài khoản mới; 3.7/3.8 hay 503 ở gói miễn phí.
- Giai đoạn 1 ĐẠT: `llm.py` (call_llm + phiên dịch Gemini), `tools.py` (calculator, read_file trong `data/`), `agent.py` (vòng lặp, MAX_STEPS=10), `run_eval.py` + `questions.json` → 5/5 đúng. Kết quả eval lưu trong `results/`.
- Đã sửa vòng 1 bị phí: danh sách file trong `SYSTEM` → 3 vòng/câu thay vì 4, vẫn 5/5.
- Điểm yếu đã biết: cách chấm (chứa chuỗi) còn thô; bộ test dễ và mới chạy 1 lần mỗi cấu hình.
- Giai đoạn 2 ĐANG LÀM: Postgres 17 trong Docker (`docker compose up -d`, port 5434, cần mở Docker Desktop), dữ liệu giả từ `db/seed.py`, role `agent_ro` chỉ-đọc (kiểm tra bằng `db/check_readonly.py`). Agent: `sql_agent.py` + `sql_tools.py` (list_tables, describe_table, run_sql ≤50 dòng). Mật khẩu test trong `.env` (`PG_ADMIN_PASSWORD`, `PG_RO_PASSWORD`). pgAdmin: http://localhost:5050 (đăng nhập `PGADMIN_EMAIL`/`PGADMIN_PASSWORD`; server "agent-lab (chỉ đọc)" có sẵn, dùng `agent_ro`).
- Phát hiện: agent SQL dùng `LIMIT 1` → giấu đồng hạng (0/5). Thêm `TIE_HINT` vào SYSTEM → 3/3 đúng. **`TIE_HINT` BẬT MẶC ĐỊNH** (2026-11-27); tắt bằng `--no-tie-hint` (cả `sql_agent.py` và `run_eval.py --sql`).
- `call_llm`: 429 (quá 15 request/phút ở gói miễn phí) giờ đợi 30s rồi thử lại.
- Bộ câu hỏi SQL: `sql_questions.json` (10 câu, có nhãn: dễ, join, khó, bẫy-đồng-hạng, bẫy-trùng-tên, top-n). Đáp án tính bằng `db/truth.sql` (admin). Chạy: `python run_eval.py --sql [--tie-hint]`.
- Eval SQL: không dặn 9/10, có `TIE_HINT` 10/10 (top-N không bị hỏng, model dùng DENSE_RANK). Thấy 2 lần tự sửa lỗi (SQL lỗi tên CTE; sai tên tham số tool). Mỗi cấu hình mới chạy 1 lần.
- Giai đoạn 3 ĐẠT (2026-11-27): thước đo `eval3.py` + `eval_questions.json` (20 câu, chấm theo tên/số/cụm cấm), log trong `results/stage3/`. Baseline 60/60, 4.57 vòng, 2603 token. Thí nghiệm `--schema-in-system` (2026-11-27 15:05, đủ 60/60): đúng 100% = baseline, vòng 4.57 → 2.15 (−53%), token 2603 → 2168 (−17%), token/gọi +77%; câu 19 sinh lỗi sai tên tham số `queries` 3/3 lần (tự sửa). **Schema trong SYSTEM BẬT MẶC ĐỊNH** (2026-11-27); tắt bằng `--no-schema-in-system` (`sql_agent.py`, `eval3.py`; `run_eval.py --sql` cũng dùng mặc định mới). Từ giờ "baseline" mới = TIE_HINT + schema trong SYSTEM; so sánh với run `schema-in-system`.
- Giới hạn gói miễn phí `gemini-3.5-flash-lite`: **15 request/phút, 500 request/ngày** (theo project + model). Một lần eval 20×3 ≈ 275 request.
- So sánh hai lần chạy: `python compare.py baseline schema-in-system` (đọc từ traces, loại lần lỗi, liệt kê câu đổi kết quả).
- Kế hoạch còn lại giai đoạn 3:
  1. ĐÃ XONG cặp trước/sau đầu tiên (`--schema-in-system`, xem nhật ký). Lưu ý: hạn mức ngày reset ~15:00 VN; một request thử thành công KHÔNG có nghĩa là còn đủ hạn mức; hết hạn mức thì `eval3.py` tự dừng (`DailyQuotaExceeded`). Hôm nay đã dùng ~130 request sau reset.
  2. Phá trần 100%: CHẠY RỒI, KHÔNG PHÁ ĐƯỢC — hard-baseline 30/30, 2.23 vòng, 2513 token (2026-11-27). Kỹ thuật SQL khó không khó với LLM; độ khó thật nằm ở dữ liệu bẩn / câu mơ hồ / schema lớn. Đã soạn `eval_questions_v2.json` (10 câu khó, id 21–30: window function, DISTINCT, HAVING, lọc ngày, đối đầu, xếp hạng), đáp án `db/truth_v2.sql`. Chạy baseline bộ khó: `python eval3.py --label hard-baseline --questions eval_questions_v2.json` (~180 request). File riêng, không đụng bộ 20 câu cũ.
  2b. PHÁ TRẦN BẰNG DỮ LIỆU BẨN (2026-11-27): database `epl_dirty` (`db/seed_dirty.py`, bản sao epl + 4 lỗi im lặng), `eval_questions_v3.json` (8 câu, id 31–38), đáp án `db/truth_v3.sql`. Chạy: `python eval3.py --label ... --questions eval_questions_v3.json --db epl_dirty`. dirty-baseline **18/24 = 75%**: né hết bẫy thấy được trong schema (status, own_goal), dính 3/3 bẫy chỉ thấy trong dữ liệu (câu 34 đội hai id, câu 36 dòng nạp trùng).
  3. Thí nghiệm `--dq-hint` (lời dặn chung chung kiểm tra dữ liệu bẩn, `DQ_HINT` trong sql_agent.py, tắt mặc định): 75% → 75%, KHÔNG tác dụng — agent phớt lờ, SQL y hệt, không chạy thêm bước kiểm tra. Dặn ≠ làm; kiểm tra chất lượng dữ liệu nên do code làm. Ứng viên tiếp: kiểm tra bằng code đưa vào context; mức suy nghĩ của Gemini. (ứng viên: mức suy nghĩ của Gemini).
  → Giai đoạn 3 ĐẠT. Còn để ngỏ (làm sau nếu cần): kiểm tra chất lượng dữ liệu bằng code đưa vào context; mức suy nghĩ của Gemini.
- Giai đoạn 4 ĐANG LÀM (bắt đầu 2026-11-27): đang chốt kiến trúc Engineer/Reviewer.
- Có file `nhat-ky.md` ghi lại mỗi thí nghiệm: làm gì, kết quả, vì sao.
- Kiến trúc message (định dạng của mình, định dạng Gemini, bảng ánh xạ): `docs/messages.md`. Sửa định dạng message thì cập nhật file này.
- Lý thuyết đã học (agent, context, model/effort/context, thought_signature, 4 cơ chế "khôn lên", lỗi API, eval): `docs/ly-thuyet.md`. Postgres (3 tầng, information_schema, chuỗi kết nối, psycopg, cursor, 2 lớp chỉ-đọc): `docs/postgres.md`. Khi trao đổi lý thuyết mới, cập nhật hai file này.
