# Nhật ký thí nghiệm

## 2026-11-26 — Dựng môi trường, gọi Gemini lần đầu (`hello.py`)

**Làm gì**
- Tạo `.venv`, cài `google-genai` + `python-dotenv`, key trong `.env`, `.gitignore` chặn `.env` và `.venv/`.
- `hello.py`: `load_dotenv()` → `genai.Client()` → `generate_content(model, contents)` → in `response.text`.

**Kết quả**
| Model | Kết quả |
|---|---|
| `gemini-2.5-flash` | 404 NOT_FOUND: không còn mở cho người dùng mới (dù vẫn có trong `models.list()`) |
| `gemini-3.8-flash` | 503 UNAVAILABLE: quá tải |
| `gemini-3.7-flash` | Chạy 2 lần cùng lúc: một lần 503 sau khi SDK retry hết; lần kia OK nhưng mất >2 phút (retry đến khi được) |
| `gemini-3.5-flash-lite` | OK, trả lời ngay |
| `gemini-3.5-flash` | OK (hello.py hiện dùng model này) |

**Vì sao / bài học**
- 4xx = lỗi phía mình (sửa code/cấu hình, gọi lại vô ích). 5xx = lỗi phía server (đợi rồi thử lại).
- Có trong danh sách model ≠ dùng được.
- Model mới, đông người (3.7, 3.8) hay quá tải ở gói miễn phí; model nhẹ hơn ổn định hơn.
- SDK mặc định retry lâu → nên tự đặt timeout + số lần retry.
- → `call_llm()` sau này cần: tên model ở một chỗ, retry với 5xx, dừng ngay với 4xx, có timeout.

## 2026-11-26 — Vòng lặp agent đầu tiên (`agent.py`)

**Làm gì**
- `llm.py`: `call_llm(messages, tools, system)`, phiên dịch 2 chiều (mình ↔ Gemini), giữ `thought_signature` của Gemini 3.
- `tools.py`: `calculator`, `read_file` (chỉ trong `data/`), `TOOL_SPECS`, `run_tool` (lỗi trả về dạng chữ).
- `agent.py`: lặp tối đa `MAX_STEPS = 10`; không còn tool_call → dừng.

**Kết quả** — câu "Đội nào có hiệu số cao nhất?" trên `data/epl.csv` (model `gemini-3.5-flash-lite`):
- Vòng 1: `read_file(epl.csv)`. Vòng 2: gọi `calculator` 6 lần CÙNG LÚC (mỗi đội một phép trừ). Vòng 3: trả lời.
- Đáp án: Arsenal +13 — ĐÚNG. 3 lần gọi API.

**Vì sao / bài học**
- LLM tự quyết số vòng và tool nào → đúng định nghĩa agent (code không biết trước sẽ có 3 vòng).
- LLM có thể gọi nhiều tool trong một vòng (parallel tool calls) → `tool_calls` phải là list.

## 2026-11-26 — Câu hỏi điểm số (Huy tự chạy)

**Làm gì**: "Thắng 3, hòa 1, thua 0 — đội nào điểm cao nhất?"

**Kết quả**: Arsenal 23 điểm — ĐÚNG. Nhưng mất **9 vòng** (giới hạn là 10).
- Vòng 2: gọi `calculator("max(...)")` → bị chặn (`max` có chữ cái) → vòng 3 tự đổi cách: tính từng đội.
- Vòng 3–8: mỗi vòng chỉ 1 phép tính, **tuần tự**, dù lần trước nó từng gọi 6 phép cùng lúc.

**Vì sao / bài học**
- Lỗi dạng chữ giúp agent tự sửa: thấy `max` bị chặn thì đổi chiến lược.
- Cùng loại câu hỏi, lúc gọi song song lúc tuần tự → hành vi LLM không ổn định; số vòng là thứ phải đo ở eval.
- Suýt chạm `MAX_STEPS = 10` → giới hạn vòng là thật sự cần, và 10 có thể là hơi sát.

## 2026-11-26 — Bỏ gợi ý tên file trong mô tả tool

**Làm gì**: mô tả tham số `filename` đổi từ `ví dụ 'epl.csv'` (lộ đáp án) thành `ví dụ 'data.txt'`. Một biến duy nhất.

**Kết quả** (câu hiệu số): 4 vòng thay vì 3.
- Vòng 1: đoán `bongda.csv` → lỗi "Các file đang có: epl.csv".
- Vòng 2: đọc `epl.csv`. Vòng 3: 6 phép trừ song song. Vòng 4: Arsenal +13 — ĐÚNG.

**Vì sao / bài học**
- Lần chạy trước "giỏi" một phần nhờ bị nhắc bài trong mô tả tool.
- Cơ chế "lỗi liệt kê file có sẵn" hoạt động: tốn đúng 1 vòng để tự sửa.
- Kết quả đúng chưa chắc do agent giỏi — phải kiểm tra context có lộ đáp án không.

## 2026-11-26 — Eval đầu tiên: 5 câu hỏi (`run_eval.py`)

**Làm gì**: 5 câu trong `questions.json`, đáp án tính bằng Python đọc thẳng CSV (không qua LLM). Chấm = câu trả lời chứa đủ các cụm trong `expected`. Kết quả lưu `results/20261126-190659.json`.

**Kết quả**: **5/5 đúng**, mỗi câu đúng 4 vòng, 3 lần gọi tool, không câu nào chạm `MAX_STEPS`. → **Đạt tiêu chí giai đoạn 1.**
- Câu 4 (bẫy hai đội cùng 7 thắng): nêu đủ Arsenal và Liverpool.
- Lần này mọi phép tính gộp thành MỘT biểu thức (câu 5 tính cả 6 đội trong 1 lần gọi).

**Vì sao / bài học**
- **Vòng 1 của cả 5 câu đều phí**: đoán sai tên file. 2/5 câu đoán đúng `data.txt` — chính là ví dụ trong mô tả tool. → LLM chép ví dụ trong mô tả tool; ví dụ cũ thì nhắc bài, ví dụ mới thì dẫn sai. Ví dụ trong mô tả là một "biến" ảnh hưởng hành vi.
- Cách chấm còn thô: `"19"` khớp `"19.0"` là may; `"5"` sẽ khớp cả `"15"` hay `"2025"`. Câu đúng có thể bị chấm sai và ngược lại → giai đoạn 3 cần chấm chặt hơn.
- 5/5 trên 6 dòng dữ liệu là bộ test dễ; chưa nói lên nhiều. Cần câu khó hơn và chạy nhiều lần (LLM không ổn định — câu điểm số trước đó mất 9 vòng).

## 2026-11-26 — Đưa danh sách file vào SYSTEM (đổi một biến)

**Làm gì**: thêm dòng `Các file dữ liệu đang có: epl.csv` vào `SYSTEM` (sinh tự động từ `list_data_files()`). Giữ nguyên mọi thứ khác (ví dụ `'data.txt'` trong mô tả tool, model, câu hỏi, cách chấm).

**Kết quả** (`results/20261126-191153.json` so với `20261126-190659.json`):

| | Trước | Sau |
|---|---|---|
| Đúng | 5/5 | 5/5 |
| Vòng / câu | 4 | **3** |
| Lần gọi tool / câu | 3 | **2** |
| Tổng lần gọi API | 20 | **15** (−25%) |

Cả 5 câu đọc đúng `epl.csv` ngay vòng 1; không câu nào còn đoán `data.txt`.

**Vì sao / bài học**
- Đúng dự đoán. Thông tin trong `SYSTEM` thắng ví dụ trong mô tả tool.
- Đưa thông tin vào context từ đầu rẻ hơn để agent tự mò (mỗi lần mò = 1 lần gọi API).
- Đây là lần đầu áp dụng "đổi một biến, đo trước/sau" có số liệu.
- Đánh đổi: danh sách file đọc lúc khởi động → file thêm giữa lúc chạy sẽ không thấy; nhiều file thì `SYSTEM` dài ra.

## 2026-11-26 — Giai đoạn 2: dựng Postgres chỉ-đọc + agent SQL đầu tiên

**Làm gì**
- Postgres 17 trong Docker (`docker-compose.yml`, port 5434). `db/seed.py`: 4 bảng EPL giả (teams 8, players 48, matches 56, goals 165), `random.seed(42)`.
- Role `agent_ro`: chỉ `SELECT`, `default_transaction_read_only = on`, `statement_timeout = 5s`.
- `db/check_readonly.py`: thử mọi kiểu ghi bằng `agent_ro`.
- `sql_tools.py`: `list_tables`, `describe_table` (cột + 3 dòng mẫu), `run_sql` (tối đa 50 dòng). `sql_agent.py` dùng lại vòng lặp `run_agent` (thêm tham số tool/system).

**Kết quả**
- Read-only: INSERT/UPDATE/DELETE/DROP/CREATE đều bị chặn; tắt read-only xong vẫn bị chặn bởi quyền (`permission denied`); `pg_sleep(10)` bị huỷ sau 5s.
- Câu "vua phá lưới": 4 vòng — `list_tables` → `describe_table` ×3 (song song) → 1 câu SQL JOIN 3 bảng → Ben Silva, Liverpool, 14 bàn. ĐÚNG (đối chiếu bằng SQL chạy tay bằng admin).

**Vì sao / bài học**
- An toàn có 2 lớp ở database: chế độ read-only + không có quyền ghi. Một lớp bị vượt thì còn lớp kia.
- Agent tự khám phá schema bằng tool (bài học "làm sao biết có gì" từ giai đoạn 1).
- Agent để database tính (JOIN, GROUP BY, ORDER BY) thay vì kéo dữ liệu về — đúng như mô tả tool gợi ý.
- `LIMIT 1` có thể giấu trường hợp đồng hạng; lần này không đồng hạng (14 vs 11) nên đúng.
- Chưa thấy cơ chế tự sửa SQL lỗi hoạt động (SQL đúng ngay lần đầu).

## 2026-11-27 — Thí nghiệm B: bỏ `describe_table` (Huy chạy)

**Làm gì**: câu "Đội nào thắng nhiều trận sân nhà nhất?", chạy 2 lần: đủ 3 tool vs `--no-describe` (chỉ giấu mô tả tool, SYSTEM giữ nguyên).

**Kết quả**
| | Đủ tool | Không describe_table |
|---|---|---|
| Vòng | 5 | 5 |
| Cách biết tên cột | `describe_table` ×2 | **tự `run_sql` vào `information_schema.columns`** ×2 |
| Lỗi SQL | 0 | 0 |
| Trả lời | Liverpool 5 | Chelsea 5 |

Đáp án thật (SQL tay bằng admin): **Liverpool và Chelsea cùng 5** → cả hai lần đều **thiếu một đội**.

**Vì sao / bài học**
- Agent tự tìm đường vòng: không có tool xem cấu trúc → dùng chính `run_sql` đọc metadata. Không ai dặn. Bỏ tool không làm nó phải đoán.
- → Thí nghiệm KHÔNG tạo ra lỗi SQL; cơ chế tự sửa vẫn chưa được kiểm chứng.
- `describe_table` gần như không tiết kiệm vòng ở câu này (5 = 5); chỉ đỡ phải viết SQL metadata.
- **Lỗi thật lớn hơn**: `ORDER BY ... LIMIT 1` giấu trường hợp đồng hạng. Hai lần chạy chọn hai đội khác nhau (GROUP BY khác nhau → thứ tự đồng hạng khác nhau). Câu trả lời trông chắc chắn nhưng sai một nửa.
- Cùng loại bẫy với câu 4 giai đoạn 1 (Arsenal/Liverpool cùng 7 thắng) — agent CSV qua được, agent SQL trượt vì `LIMIT 1`.
- Không chạy SQL tay để đối chiếu thì sẽ không phát hiện được → ground truth bắt buộc.

## 2026-11-27 — Thí nghiệm 2: dặn về đồng hạng trong SYSTEM

**Làm gì**: nối vào cuối `SYSTEM` một câu (`TIE_HINT`): "Khi tìm lớn nhất/nhỏ nhất, phải xử lý đồng hạng: không dùng LIMIT 1, hãy lấy mọi dòng bằng giá trị đó." Một biến duy nhất. Cùng câu "Đội nào thắng nhiều trận sân nhà nhất?", 3 lần mỗi cấu hình (`experiments/tie_hint.py`, log: `tie_hint_baseline.log`, `tie_hint.log`).

**Kết quả**
| | Không dặn | Có dặn |
|---|---|---|
| Nêu đủ Liverpool + Chelsea | **0/3** (cộng 2 lần trước: 0/5) | **3/3** |
| SQL | `ORDER BY ... LIMIT 1` | CTE + `WHERE wins = (SELECT MAX(wins) ...)` |
| Vòng | 5 | 5 |

**Vì sao / bài học**
- Một câu trong context sửa được lỗi im lặng mà model mắc 5/5 lần → vấn đề nằm ở context, không cần đổi model (chưa thử đổi model để đối chứng).
- SQL agent viết đúng cách Huy đề xuất (tìm MAX rồi lấy mọi đội bằng MAX).
- Cái giá: không tốn thêm vòng nào.
- Cảnh báo: câu dặn nói thẳng "không dùng LIMIT 1" → có thể làm hỏng câu hỏi cần đúng N dòng (vd. "top 3"). Chưa kiểm tra. Cần bộ câu hỏi đa dạng trước khi để mặc định.

## 2026-11-27 — Lỗi 429: quy tắc "4xx thì không thử lại" sai ở trường hợp biên

**Làm gì / kết quả**: chạy 3 câu liên tiếp → `429 RESOURCE_EXHAUSTED`, giới hạn gói miễn phí **15 request/phút** cho `gemini-3.5-flash-lite`. `call_llm` coi mọi 4xx là dừng → thí nghiệm chết giữa chừng.

**Sửa**: 429 → đợi 30s rồi thử lại (giới hạn tính theo phút); 4xx khác vẫn dừng ngay. Lần chạy lại: gặp một 429 và một 503, cả hai tự hồi phục.

**Bài học**: 429 là 4xx nhưng là lỗi tạm thời (gọi quá nhanh), không phải request sai. Quy tắc đơn giản sai ở trường hợp biên; chỉ chạy thật mới lộ ra.

## 2026-11-27 — Eval SQL 10 câu: có / không `TIE_HINT` (Huy chạy)

**Làm gì**: `sql_questions.json` (10 câu, có nhãn), đáp án từ `db/truth.sql`. `python run_eval.py --sql` và `--sql --tie-hint`, mỗi cấu hình 1 lần.

**Kết quả** (`results/20261127-093806-sql.json`, `results/20261127-094251-sql-tiehint.json`)
| | Không dặn | Có dặn |
|---|---|---|
| Đúng | 9/10 (sai câu 4, đồng hạng) | **10/10** |
| Tổng vòng | 44 | 49 |
| Câu 5 top-3 | `LIMIT 3` → đúng | `DENSE_RANK() <= 3` → đúng (không bị hỏng) |
| Lỗi tự sửa | 0 | **2** |

**Tự sửa lỗi — lần đầu thấy, đạt tiêu chí giai đoạn 2**
- Câu 3 (có dặn): SQL lỗi `relation "max_g" does not exist` (nhầm tên cột với tên CTE) → vòng sau chạy một câu thăm dò (top 5) → vòng sau nữa viết lại đúng. +2 vòng.
- Câu 8 (có dặn): gọi `run_sql` với tham số sai tên `queries` → lỗi `unexpected keyword argument 'queries'` (từ `run_tool`) → vòng sau sửa thành `query`. +1 vòng.

**Vì sao / bài học**
- `TIE_HINT` sửa câu đồng hạng và KHÔNG làm hỏng câu top-N: model tự chọn `DENSE_RANK` (đồng hạng vẫn được tính) thay vì cấm hẳn giới hạn số dòng.
- Cái giá: +5 vòng / 10 câu. Phần lớn do SQL phức tạp hơn (CTE, window function) → dễ lỗi hơn → tốn vòng sửa.
- Bẫy trùng tên (câu 3): cả hai cấu hình đều `GROUP BY p.player_id` → qua bẫy.
- Câu 10: agent trả `40.61`, chấm `"40.6"` khớp nhờ chuỗi con — đúng do may. Cách chấm vẫn thô.
- Mới 1 lần mỗi cấu hình; chênh 9 vs 10 là đúng 1 câu đã biết trước. Cần chạy lặp ở giai đoạn 3.

**Quyết định**: bật `TIE_HINT` mặc định cho agent SQL (Huy chọn). Cấu hình cũ vẫn chạy được bằng `--no-tie-hint` để so sánh về sau.

## 2026-11-27 — Giai đoạn 3: thước đo mới + baseline

**Làm gì**
- `eval_questions.json`: 20 câu (thêm bẫy LEFT JOIN, trùng tên Kai Silva ở câu trẻ nhất, đồng hạng tháng 9/10). Schema mới: `names` (phải có), `numbers` (so theo giá trị ±0.05), `forbidden` (không được có). Đáp án: `db/truth.sql`.
- `eval3.py`: chạy mỗi câu N lần, chấm chặt, đếm vòng / lần gọi API / token (`llm.USAGE`), lưu toàn bộ `messages` vào `results/stage3/<giờ>-<nhãn>/traces/`.
- Bộ chấm mới bắt được lỗi bộ chấm cũ bỏ sót: "1165 bàn" không còn khớp 165; "41%" không còn khớp 40.6.

**Baseline** (`results/stage3/20261127-100015-baseline`, cấu hình mặc định, 20 câu × 3)
- Đúng **60/60 (100%)**, vòng TB 4.57, token TB 2603, 0 lỗi.
- 237 lần gọi tool: `describe_table` 110, `list_tables` 60, `run_sql` 67 → **72% chỉ để khám phá schema**.
- Câu 9 (London) đắt nhất: TB 7 vòng, một lần 9 vòng (thử 4 câu SQL khác nhau).

**Bài học**
- 100% = chạm trần (ceiling effect): bộ câu hỏi không còn phân biệt được cấu hình tốt/kém về độ chính xác → biến cần thử phải nhắm vào chi phí, hoặc cần câu khó hơn.

## 2026-11-27 — Thí nghiệm: schema trong SYSTEM — DỪNG GIỮA CHỪNG

**Làm gì**: nối `sql_tools.schema_overview()` (đúng nội dung list_tables + describe_table cho cả 4 bảng, ~400 token) vào SYSTEM, kèm câu "không cần gọi list_tables/describe_table". Tool giữ nguyên. Cờ `--schema-in-system`.

**Kết quả**: chạy được 12/60 lần thì gặp `429 ... requests per day limit`, **hạn mức 500 request/ngày/model** của gói miễn phí (baseline đã dùng ~275). Dừng lần chạy.

12 lần hợp lệ (câu 1–5), so với baseline cùng câu:
| Câu | Vòng trước → sau | Token trước → sau |
|---|---|---|
| 1 | 4 → 2 | 1879 → 1771 |
| 2 | 4 → 2 | 1740 → 1768 |
| 3 | 4 → 2 | 2287 → 2062 |
| 4 | 5 → 2 | 2872 → 1994 |
| 5 | 4.7 → 3 | 2830 → 3406 |
Đúng 12/12.

**Vì sao / bài học (tạm, chưa đủ dữ liệu)**
- Số vòng giảm một nửa như dự đoán; token **gần như không giảm** — SYSTEM dài thêm ~400 token và được gửi lại ở MỌI lần gọi, ăn gần hết phần tiết kiệm.
- → "Ít lần gọi hơn" chưa chắc "rẻ hơn". Phải đo token, không chỉ đếm vòng.
- Chi phí eval là có thật: 20 câu × 3 lần ≈ 275 request ≈ hơn nửa hạn mức một ngày. Mỗi ngày chỉ đo được ~1 cấu hình đầy đủ.

## 2026-11-27 — Chạy lại thí nghiệm lúc 11:07: hỏng vì kết luận vội về hạn mức

**Làm gì**: gọi thử 1 request thấy OK → kết luận "hạn mức đã hồi" → chạy lại đủ `--schema-in-system`.

**Kết quả**: 1/60 lần hợp lệ. Hạn mức ngày chỉ còn vài request. Mỗi lần sau gặp 429 theo ngày, `call_llm` vẫn đợi 30s × 3 lần → ~45 phút không thu được gì. Đã dừng.

**Vì sao / bài học**
- Một request thành công ≠ còn đủ hạn mức. Muốn biết còn bao nhiêu thì xem trang usage của AI Studio, hoặc đợi tới giờ reset (nửa đêm Pacific ≈ 15:00 giờ VN).
- Hai lỗi thiết kế, đã sửa:
  - `call_llm`: 429 có `PerDay` → ném `DailyQuotaExceeded` ngay, không đợi 30s.
  - `eval3.py`: bắt `DailyQuotaExceeded` → dừng cả lần eval, vẫn lưu các lần đã chạy, ghi `stopped_by_daily_quota` vào summary.
- Kiểm tra: chạy thử khi đang hết hạn mức → dừng trong vài giây thay vì 45 phút.

## 2026-11-27 — Chạy đủ `--schema-in-system` lúc 15:05: 60/60, ít vòng hơn một nửa, rẻ hơn 17%

**Làm gì**: đổi MỘT biến: đưa sẵn cấu trúc 4 bảng vào SYSTEM (`--schema-in-system`). Chạy đủ 20 câu × 3 lần sau giờ reset hạn mức. So sánh: `python compare.py baseline schema-in-system`.

**Kết quả** (baseline → schema-in-system, 60 lần hợp lệ mỗi bên, 0 lỗi):
| Chỉ số | Trước | Sau | Đổi |
|---|---|---|---|
| Đúng | 100% | 100% | = |
| Vòng / gọi API TB | 4.57 | 2.15 | −53% |
| Token TB | 2603 | 2168 | −17% |
| Token / gọi API | 570 | 1008 | +77% |

Token giảm nhiều nhất ở câu nhiều vòng (câu 9: 4827 → 2995, −38%; câu 4, 12: −30%). Token TĂNG ở câu vốn đã ngắn (câu 2, 7, 18: +1–3%) và câu 19 (+12%).

**Vì sao (đọc trace)**
- Baseline luôn mở đầu bằng `list_tables` + 2–3 lần `describe_table`. Có schema trong SYSTEM thì agent viết `run_sql` ngay ở vòng 1.
- Mỗi lần gọi nặng hơn (SYSTEM dài thêm ~400 token, gửi lại MỌI lần), nhưng bớt được 2–3 lần gọi, mỗi lần mang theo cả lịch sử ngày càng dài → tổng vẫn giảm. Câu ngắn (baseline 4 vòng, không có gì để bớt thêm) thì phần SYSTEM dài ăn hết phần tiết kiệm → hoà hoặc hơi tăng.
- Câu 19 (+12%): cả 3 lần, vòng 1 gọi `run_sql` với tham số **`queries`** (danh sách) thay vì `query` → lỗi → vòng 2 tự sửa. Baseline không gặp lần nào. Giả thuyết: baseline đã "tập" gọi tool 3 lần trước khi gọi `run_sql`; ở đây `run_sql` là lần gọi tool đầu tiên. Lỗi là thông tin nên agent tự sửa được, nhưng tốn 1 vòng.
- Câu 9 baseline lần 1 tốn 9 vòng: SQL đầu đếm cả bàn của đối thủ trong trận có đội London (65+38) rồi mới tự sửa ra 58. Bản schema-in-system đi thẳng tới 58 trong 2–3 vòng.

**Bài học**
- Lần đo tạm sáng nay (12 lần, câu 1–5) kết luận "token gần như không giảm" — đủ 60 lần thì giảm 17%. Đo trên mẫu nhỏ dễ kết luận sai; câu 5 lúc đó bị kéo lên bởi một lần chạy dài.
- Với gói miễn phí, thứ khan hiếm nhất là **số request** (15/phút, 500/ngày), không phải token. Giảm 53% số request = mỗi ngày chạy được gấp đôi số thí nghiệm.
- Giới hạn: schema này chỉ 4 bảng. Database hàng trăm bảng thì không nhét hết vào SYSTEM được → vẫn cần `list_tables` / `describe_table` (hoặc chỉ đưa bảng liên quan).

**Quyết định**: GIỮ, bật mặc định (Huy chọn). Tắt bằng `--no-schema-in-system`. Kiểm tra sau khi đổi: câu thắng sân nhà → 2 vòng, đủ cả Chelsea và Liverpool (5 trận).

## 2026-11-27 — Baseline bộ câu khó (v2): lại 30/30, trần chưa phá được

**Làm gì**: chạy cấu hình mặc định mới (TIE_HINT + schema trong SYSTEM) trên 10 câu khó (id 21–30) × 3 lần: `python eval3.py --label hard-baseline --questions eval_questions_v2.json`.

**Kết quả**: đúng 30/30, 2.23 vòng TB, 2513 token TB, 0 lỗi. Tốn ~67 request.
Đã đọc câu trả lời để chắc không "đúng nhờ may" (ví dụ số trùng với ngày tháng): câu nào cũng nêu đúng số trong ngữ cảnh — Liverpool 6 trận, Ben Silva 9 trận, 39.29% (22/56), Liverpool 19 − 12 = 7...

**Vì sao**
- Câu 21 (gaps-and-islands) xong trong 2 vòng: model viết đúng kỹ thuật hai `row_number` ngay lần đầu. Kỹ thuật SQL "khó với người học" không khó với LLM — chúng xuất hiện rất nhiều trong dữ liệu huấn luyện.
- Hai bẫy DISTINCT (22, 28) đều không mắc: đề có chữ "trận khác nhau", "% số trận" đủ rõ.
- Schema nhỏ, sạch, tên cột rõ nghĩa → model gần như không có chỗ để hiểu sai.

**Bài học**
- "Khó" phải đo bằng model, không đoán bằng cảm giác người. Độ khó thật với agent thường nằm ở: dữ liệu bẩn (NULL, trùng tên, sai kiểu), câu hỏi mơ hồ / thiếu thông tin, câu không có đáp án trong dữ liệu, schema lớn hoặc tên cột khó hiểu — không phải ở cú pháp SQL.
- Bộ v2 vẫn có ích như bộ kiểm tra hồi quy (regression): sau này đổi model/prompt mà tụt dưới 30/30 là biết hỏng.

## 2026-11-27 — Dữ liệu bẩn (v3, database `epl_dirty`): PHÁ ĐƯỢC TRẦN, 75%

**Làm gì**: `db/seed_dirty.py` sao chép `epl` → `epl_dirty` rồi cài 4 lỗi dữ liệu im lặng (trận hoãn tỉ số NULL + cột `status`; một đội hai id "Man City"/"Manchester City"; phản lưới nhà + cột `own_goal`; 4 dòng bàn thắng bị nạp trùng). 8 câu (`eval_questions_v3.json`, đáp án `db/truth_v3.sql`), câu hỏi KHÔNG gợi ý dữ liệu bẩn. Cấu hình mặc định (TIE_HINT + schema trong SYSTEM). `python eval3.py --label dirty-baseline --questions eval_questions_v3.json --db epl_dirty`.

**Kết quả**: 18/24 = **75%**, 2.25 vòng, 2340 token.
| Câu | Bẫy | Đúng | Agent làm gì |
|---|---|---|---|
| 31–33 | trận hoãn | 9/9 | tự thêm `WHERE status = 'played'` |
| 34 | một đội hai id | **0/3** | lọc `name = 'Man City'` → 12 (đúng 21) |
| 35 | phản lưới nhà | 3/3 | tự thêm `own_goal = false` |
| 36 | dòng nạp trùng | **0/3** | `COUNT(goal_id)` → Mo Salah 15 (đúng: Ben Silva 14) |
| 37 | không có dữ liệu | 3/3 | 4 vòng: tự tra `information_schema` tìm cột `%assist%`, rồi nói "không có dữ liệu" |
| 38 | đối chứng | 3/3 | |

**Vì sao — ranh giới rất rõ**
- Bẫy **nhìn thấy được trong schema** (cột `status`, `own_goal` nằm trong SYSTEM): agent né 100%. Tên cột tự nói lên ý nghĩa.
- Bẫy **chỉ thấy khi nhìn vào DỮ LIỆU** (hai dòng đội cùng một CLB; dòng trùng y hệt): agent dính 100%, cả 3 lần giống hệt nhau. Nó không bao giờ tự hỏi "dữ liệu có sạch không?" — viết 1 câu SQL, có số, trả lời ngay (2 vòng).
- Sai đều 3/3 → không phải ngẫu nhiên, là điểm mù có hệ thống. Chạy lặp nhiều lần không cứu được.
- Câu 37 cho thấy agent biết "nghi ngờ" khi KHÔNG tìm thấy gì; khi tìm thấy một con số thì không nghi ngờ nữa.

**Bài học**
- Đây đúng là loại lỗi giai đoạn 5–6 sẽ gặp (CDC nạp trùng, đổi tên thực thể). Agent không tự kiểm tra chất lượng dữ liệu → phần kiểm tra phải do CODE làm (đếm trùng, đối chiếu tổng) hoặc phải dặn rõ.
- Bộ v3 phân biệt được cấu hình → dùng làm thước đo cho thí nghiệm tiếp theo.

## 2026-11-27 — Thí nghiệm `--dq-hint` trên bộ v3: KHÔNG CÓ TÁC DỤNG

**Làm gì**: đổi MỘT biến so với dirty-baseline: thêm `DQ_HINT` vào SYSTEM — lời dặn chung chung "dữ liệu có thể bẩn; kiểm tra thực thể nhiều tên/id (xem toàn bộ bảng danh mục) và dòng nạp trùng (đối chiếu số dòng với tổng ở bảng khác); loại trùng rồi mới tính". Không nhắc tên đội/cầu thủ nào. `python compare.py dirty-baseline dirty-dq-hint`.

**Kết quả**: 75% → **75%** (câu 34 và 36 vẫn 0/3). Vòng 2.25 → 2.08, token 2340 → 2267. Chỉ câu 37 nhanh hơn (4 → 2.7 vòng).

**Vì sao (đọc trace)**
- Câu 34, 36: SQL gần như Y HỆT baseline — vẫn `t.name = 'Man City'`, vẫn `COUNT(g.goal_id)`. Vẫn 2 vòng: một `run_sql` rồi trả lời. Agent KHÔNG chạy thêm câu kiểm tra nào. Lời dặn bị phớt lờ hoàn toàn.
- Giả thuyết (chưa kiểm chứng):
  1. Lời dặn yêu cầu làm THÊM một bước (truy vấn kiểm tra) trước bước chính. flash-lite theo thói quen "1 câu SQL → trả lời"; lời dặn chung chung không đủ để đổi hành vi nhiều bước.
  2. Mâu thuẫn trong SYSTEM: phần schema ghi "đã có sẵn, không cần gọi list_tables/describe_table" + "trả lời ngắn gọn" — kéo về phía làm ít bước.
  3. Mẫu 3 dòng trong schema cho cảm giác "đã xem dữ liệu rồi".
- Câu 31–33, 35 vẫn đúng: lời dặn không làm hỏng gì, nhưng cũng chẳng thêm gì.

**Bài học**
- Lời dặn trong prompt KHÔNG đảm bảo hành vi. Dặn ≠ làm. Phải đo, và ở đây đo ra là 0.
- So với TIE_HINT (có tác dụng): TIE_HINT sửa CÁCH VIẾT một câu SQL (đừng LIMIT 1) — model chỉ cần viết khác đi. DQ_HINT đòi THÊM BƯỚC — khó hơn nhiều.
- Hướng thiết kế cho giai đoạn 5–6: kiểm tra chất lượng dữ liệu nên do CODE làm (poka-yoke), đưa kết quả kiểm tra vào context, thay vì hy vọng LLM tự nhớ đi kiểm tra.

## 2026-11-30 — Giai đoạn 4, lần chạy Engineer đầu tiên (team_games)

**Làm gì**: `python engineer.py` với yêu cầu tạo view `team_games` (mỗi trận 2 dòng; cột match_id, match_date, team_id, opponent_id, is_home, gf, ga, result). Engineer = `run_agent` + `sandbox_tools` + SYSTEM (quy ước, quy trình 5 bước, schema), MAX_STEPS = 20. Code tự chạy lại test sau cùng, không tin lời agent.

**Kết quả**: xong trong 7 vòng (7 request, 11968 token). Đi đúng quy trình: list_files → xem 5 dòng `matches` → viết transform → viết 2 test → run_tests → trả lời. Transform ĐÚNG (UNION ALL, đảo gf/ga, CASE cho result). Code tự kiểm lại: mọi test xanh. Trace + diff: `results/stage4/20261130-103328-engineer/`.

**Nhưng**: SYSTEM dặn "viết test cho TỪNG điều kiện trong yêu cầu". Yêu cầu có ~6 điều kiện (2 dòng/trận, gf, ga, opponent_id, is_home, result); agent chỉ viết 2 test (2 dòng/trận, gf). Không có test nào cho `ga`, `result`, `opponent_id`, `is_home`.
- Dặn ≠ làm, lần thứ hai (sau DQ_HINT). Agent làm "vừa đủ để xanh" rồi dừng.
- "Tất cả xanh" chỉ có nghĩa là "xanh với test agent tự chọn". Nếu transform sai `result`, không test nào bắt được.
- Đây chính là lý do kiến trúc có Reviewer (soát xem test có phủ đủ yêu cầu không) và test ẩn (người viết, chấm thật).

**Token**: ~1700/request — gấp ~1.7 lần agent SQL, vì SYSTEM dài (quy ước + schema) và nội dung file nằm trong messages.

## 2026-11-30 — Reviewer (file 4): soát diff thật và diff cài lỗi, mỗi bản 3 lần

**Làm gì**: `reviewer.py` = MỘT lần `call_llm`, không tool, trả JSON `{verdict, comments}`. Hai chốt code: test đỏ → "changes" không hỏi LLM; JSON hỏng → "changes". Thí nghiệm trên diff của lần chạy Engineer team_games:
- Bản thật: logic đúng, chỉ có 2 test.
- Bản cài lỗi: đổi nhánh đội khách thành `WHEN home_goals > away_goals THEN 'W'` (đội khách "thắng" khi đội nhà thắng). Hai test của Engineer KHÔNG bắt được lỗi này (vẫn xanh).

**Kết quả** (6 request):
| Bản | Verdict | Bắt được gì |
|---|---|---|
| Thật | changes 3/3 | 3/3 chỉ ra thiếu test `result`, `ga`; 2/3 nhắc `opponent_id`; 0/3 nhắc `is_home` |
| Cài lỗi | changes 3/3 | **2/3 chỉ ra đúng dòng sai** và cách sửa; 1/3 chỉ đòi thêm test (không thấy lỗi) |

**Vì sao / bài học**
- Reviewer làm được đúng việc Engineer bỏ qua: so yêu cầu với test, liệt kê điều kiện chưa có test. Việc "kiểm tra phủ đủ" giao cho MỘT lần gọi riêng, chỉ làm đúng một việc → làm tốt hơn lời dặn chung trong SYSTEM của Engineer.
- Bắt lỗi logic thì không ổn định (2/3). Lần bỏ sót vẫn ra "changes" (vì thiếu test result) → nếu Engineer thêm test result thì chính test đó sẽ bắt lỗi. Hai lớp (Reviewer đọc + test chạy thật) che cho nhau.
- Reviewer không bao giờ "approve" trong 6 lần — chưa biết nó có biết duyệt hay không. Phải xem ở file 5 (vòng Engineer ⇄ Reviewer, tối đa 3 vòng).
- Lần 3 bản cài lỗi giải thích lòng vòng (nói sai về nhánh ELSE) nhưng đề xuất sửa đúng. Comment của LLM cần được đọc như gợi ý, không phải sự thật.

## 2026-11-30 — Pipeline Engineer ⇄ Reviewer (file 5), lần chạy đầu: APPROVED sau 2 vòng

**Làm gì**: `python pipeline4.py` (yêu cầu team_games). Vòng 1: sandbox sạch. Vòng sau: GIỮ file, Engineer nhận "đề gốc + comments của Reviewer" (cách B: không nối hội thoại cũ). Reviewer luôn so với ĐỀ GỐC. Tối đa 3 vòng.

**Kết quả**: APPROVED sau 2 vòng, 18 request, 29012 token. Kết quả: `results/stage4/20261130-111925-pipeline/`.
| Vòng | Engineer | Test | Reviewer |
|---|---|---|---|
| 1 | 7 bước | 3 (2 dòng/trận, gf, ...) — xanh | changes: thiếu test result; thiếu test opponent_id, ga |
| 2 | 9 bước (đọc lại file, thêm 2 test) | 5 — xanh | **approve** |

- Câu hỏi từ file 4 "Reviewer có biết approve không?" → CÓ, khi comment đã được xử lý.
- Vòng 2 Engineer tự đọc lại file (list_files, read_file ×3) trước khi sửa → cách B hoạt động; tốn 2–3 bước đọc lại (list_files gọi 2 lần, thừa 1).

**Kiểm chứng bằng cài lỗi (mutation test, không gọi LLM)**: cài 3 lỗi vào transform cuối rồi chạy lại bộ test cuối:
| Lỗi cài vào | Test bắt được |
|---|---|
| đội khách W khi đội nhà thắng (lỗi Reviewer file 4 bắt 2/3) | team_games_result_logic |
| đội khách ga lấy nhầm away_goals | team_games_opponent_ga |
| đội khách is_home = TRUE | 3 test |
3/3 lỗi bị bắt. Bộ test vòng 1 (chỉ 2 dòng/trận + gf) sẽ để lọt cả 3.

**Bài học**
- Evaluator-optimizer có giá trị thật: Engineer một mình "xanh nhưng hở"; có Reviewer thì bộ test đủ chặt để bắt lỗi thật.
- Kiểm chứng test bằng cách CÀI LỖI rồi xem test có đỏ không (mutation testing) — "xanh" chưa đủ, phải chứng minh test bắt được lỗi.
- Vẫn chưa phải eval: mới 1 yêu cầu, 1 lần chạy, và mutation do mình chọn. Tiêu chí giai đoạn 4 cần 3–5 yêu cầu + test ẩn.

## 2026-11-30 — Eval giai đoạn 4: 4 yêu cầu × 2 lần, chấm bằng test ẩn

**Làm gì**: `evals/stage4/` — 4 yêu cầu (team_games, standings, player_stats, team_monthly), mỗi yêu cầu có transform chuẩn + 3 test ẩn (trong đó `*_khop_dap_an` so cả hai chiều bằng `EXCEPT ALL`) + 2–3 mutant. Kiểm tra test ẩn trước (`python eval4.py --validate`): đáp án 3/3 xanh ở cả 4 view, 9/9 mutant bị bắt. Rồi `python eval4.py --label baseline --repeat 2`.

**Kết quả**: `results/stage4/eval/20261130-113813-baseline/`
| View | Lần 1 | Lần 2 |
|---|---|---|
| team_games | approved 2 vòng, ẩn 3/3 | approved 1 vòng, ẩn 3/3 |
| standings | approved 2 vòng, ẩn 3/3 | **approved 3 vòng, ẩn 1/3** |
| player_stats | approved 2 vòng, ẩn 3/3 | approved 1 vòng, ẩn 3/3 |
| team_monthly | approved 1 vòng, ẩn 3/3 | approved 2 vòng, ẩn 3/3 |
8/8 chạy tới diff không can thiệp; 7/8 qua hết test ẩn; **approved_but_wrong = 1**. TB 1.75 vòng, 16.9 request, 31k token mỗi lần.

**Vì sao lần sai (standings lần 2) — đọc trace**
- Đề nói rõ: "bằng điểm thì CÙNG hạng (1, 2, 2, 4)". Engineer viết `RANK() OVER (ORDER BY points DESC, gd DESC, gf DESC)` — tự thêm luật phân định bằng hiệu số/bàn thắng như bóng đá thật. Kiến thức nền của model THẮNG lời đề.
- Test của Engineer mã hoá đúng cách hiểu sai đó: "cùng hạng khi points, gd, gf đều bằng nhau" → test xanh. Code và test sai CÙNG MỘT KIỂU nên tự kiểm không bao giờ phát hiện.
- Reviewer 3 vòng không thấy `gd DESC, gf DESC` mâu thuẫn với đề. Thay vào đó còn bắt bẻ một "lỗi" không có thật (`WHEN home_goals = away_goals THEN 0` — thừa nhưng đúng, vòng 2 gọi là "viết nhầm"). Comment nhiễu làm tốn vòng mà không bắt được lỗi thật.
- Test ẩn bắt được: Aston Villa hạng 8 thay vì 7 (đồng điểm 13 với Newcastle).

**Bài học**
- Đúng thứ test ẩn sinh ra để bắt: lỗi mà cả người làm lẫn người soát cùng mù — hiểu sai đề một cách nhất quán.
- Reviewer đọc diff thì tốt ở "thiếu test", kém ở "logic có khớp đề không" (2/3 ở file 4, 0/3 vòng ở đây).
- Ứng viên thí nghiệm tiếp (một biến): Reviewer liệt kê từng điều kiện trong đề rồi chỉ ra dòng SQL thực hiện nó; hoặc cho Reviewer chạy SQL kiểm tra (thành agent) — phải đo, không đoán.
- Giai đoạn 4 ĐẠT theo tiêu chí: 4 yêu cầu từ yêu cầu → diff không can thiệp; test ẩn đạt ở phần lớn (7/8). Mỗi cấu hình mới chạy 2 lần.
