# Lý thuyết: agent, LLM, eval

Ghi lại những gì đã hiểu qua giai đoạn 0–3. Kiến trúc message chi tiết: `docs/messages.md`. Database: `docs/postgres.md`.

---

## 1. Agent gồm những gì

```
agent = vòng lặp + LLM + tool + SYSTEM
        └─ giữ ─┘   └─ đổi ─┘
```

- Agent giai đoạn 1 (`agent.py`) và agent SQL (`sql_agent.py`) dùng **cùng** `run_agent` và `llm.py`. Chỉ khác bộ tool và lời dặn.
- Claude Code, Codex… cũng là cùng kiến trúc vòng lặp này. Làm agent mới = phần lớn là thiết kế **tool và context**, không phải viết lại vòng lặp.

### Vòng lặp (`run_agent`)
- Mỗi **vòng** = một lần `call_llm` = một lần gọi API độc lập = một dòng `[vòng N]` trong log.
- Role được gán **lúc tạo** message (user: đầu tiên; assistant: `call_llm` trả về; tool: sau khi chạy tool). Vòng lặp không cần kiểm tra role; chỉ hỏi một câu: `tool_calls` có rỗng không.
- **Hai cách dừng**: LLM tự dừng (không gọi tool nữa) hoặc code buộc dừng (chạm `MAX_STEPS`, `answer = None`).

### Dependency injection
- `run_agent(question, tool_specs=..., run=..., system=...)`: người gọi quyết định dùng tool nào. Giá trị mặc định giữ code cũ chạy y nguyên.
- Trong Python **hàm cũng là giá trị**: `run = sql_tools.run_tool` (không có `()`) là "cầm" hàm; `run(...)` mới là gọi.
- `tool_specs` (LLM biết có gì) và `run` (code chạy thật) đi theo hai chiều ngược nhau → phải khớp nhau.

### Tool
- `TOOLS[name](**args)` = tra tên ra hàm thật, rồi gọi với tham số bung từ dict. Đây là chỗ chữ của LLM biến thành hành động thật.
- `run` **luôn trả về chuỗi**: kết quả, hoặc lỗi dạng chữ. Lý do: kết quả chỉ có một nơi để đi — vào `messages` cho LLM đọc.
- **LLM chỉ ra lệnh, code mới làm.** Code đứng giữa nên là chỗ đặt chặn an toàn.
- Tool spec: tên + mô tả + tham số (JSON Schema) là gần như cố định giữa các hãng; vỏ bọc mỗi hãng một kiểu; **nội dung mô tả** là chỗ thiết kế (ví dụ trong mô tả được LLM chép lại — `'epl.csv'` nhắc bài, `'data.txt'` dẫn sai).

### Nhiều agent (giai đoạn 4: Engineer + Reviewer)
- "Nhiều agent" = gọi `run_agent` nhiều lần, mỗi lần một cấu hình (SYSTEM, tool, quyền) khác nhau.
- Hai agent **không nói chuyện trực tiếp**; truyền **dữ liệu** (diff, kết quả test, danh sách nhận xét). Việc điều phối (gọi Engineer → Reviewer → lặp nếu chưa đạt) là **code thường**.
- Đây là mẫu **evaluator-optimizer**.
- Vì sao tách: Reviewer có **context sạch** (không bị cuốn theo lập luận của Engineer); **quyền khác** (không có tool ghi → không "sửa cho qua"); mỗi agent một việc → SYSTEM ngắn, rõ.
- Không thêm agent khi chưa cần: tốn request, khó gỡ lỗi. Làm Engineer một mình trước, eval chỉ ra lỗi Reviewer bắt được thì mới thêm — quyết định thêm agent cũng là một thí nghiệm "đổi một biến".
- Subagent của Claude Code (tool `Agent`) là cùng ý tưởng.

### Bài schema change phần lớn KHÔNG phải agent
- Phát hiện thay đổi, tính diff, gán mức nghiêm trọng: code.
- Phân loại phần mơ hồ: một lần gọi LLM (routing), không vòng lặp.
- Chỉ bước sửa code downstream là agent (không biết trước sửa bao nhiêu file).
- Agent SQL không được "áp dụng" trực tiếp; thứ mang theo là **kỹ năng**: giai đoạn 2 → đọc `information_schema` (schema diff), giai đoạn 3 → đo độ chính xác bước phân loại, giai đoạn 4 → agent có quyền ghi trong sandbox + test + diff.

---

## 2. Context — LLM chỉ biết những gì có trong context

Ba nguồn: `SYSTEM` (luật chơi, cố định), `messages` (hội thoại, dài dần), mô tả tool. Cộng kiến thức có sẵn trong trọng số của model (vd. biết Postgres có `information_schema`).

- **Gửi cả kịch bản, nhận một lượt**: mỗi lần gọi gửi toàn bộ lịch sử; nhận về đúng một lượt nói mới.
- **`messages` lưu ở RAM máy mình**, không phải context window. Context window là **giới hạn** số token model đọc được trong một lần gọi. Chương trình tắt → `messages` mất.
- **Agent "biết" những gì môi trường cho nó biết**: muốn nó biết có file/bảng nào thì phải đưa vào context — ghi sẵn trong `SYSTEM`, tool khám phá (`list_tables`), hoặc thông báo lỗi liệt kê thứ đang có.
- **Context engineering**: chọn đưa gì vào, lúc nào, bằng cách nào. Nhiều lỗi sửa được bằng context, không cần model mạnh hơn (`TIE_HINT`: 0/5 → 3/3).
- **Lời dặn trong context không phải luật.** Thứ bắt buộc đúng thì chặn bằng code / quyền database.

### Agent tự tìm đường vòng
Bỏ `describe_table` → agent tự dùng `run_sql` đọc `information_schema.columns`. Không ai dặn. Hệ quả:
- Tool càng tổng quát, agent càng làm được nhiều thứ ngoài dự kiến.
- Bỏ một tool không có nghĩa là agent không làm được việc đó → an toàn phải nằm ở tầng dưới (database), không ở danh sách tool.

---

## 3. Ba cái núm: model, effort, context

| Núm | Thay đổi gì | Ví von |
|---|---|---|
| **Model** | trọng số — trần năng lực | chọn người giỏi hay vừa |
| **Effort** | suy nghĩ bao nhiêu trước khi trả lời, cùng một model | cho nghĩ 10 giây hay 10 phút |
| **Context** | model được biết gì | đưa bao nhiêu tài liệu |

- **Trọng số cố định trong lúc dùng.** Hỏi 1 hay 1 triệu lần, model không học thêm.
- **Effort = test-time compute**: dùng thêm phép tính lúc trả lời (sinh đoạn "suy nghĩ" ẩn), không phải lúc huấn luyện. Giúp rõ ở bài nhiều bước; bài dễ chỉ chậm và tốn hơn; token suy nghĩ cũng tính phí.
- Khi agent sai, kiểm tra theo thứ tự rẻ → đắt: **context thiếu?** → **effort đủ?** → **cần model mạnh hơn?**

### `thought_signature` (Gemini)
- Mỗi lần gọi, Gemini **suy nghĩ ẩn** rồi mới trả lời. Phần suy nghĩ không được gửi về.
- Vòng sau, model không nhớ gì → mất mạch suy nghĩ vòng trước.
- Kèm mỗi `function_call`, Gemini gửi một chuỗi byte mờ đục (signature). Mình **giữ nguyên, gửi trả** ở vòng sau → Google nối lại mạch suy nghĩ. Thiếu/sửa → lỗi 400.
- Đo thật: **luôn 151 byte**, mỗi vòng một cái mới, không to dần. Một đoạn suy nghĩ không thể nén vừa 151 byte cố định → nhiều khả năng là **mã tham chiếu có niêm phong**, không phải nội dung suy nghĩ (suy luận từ quan sát; Google không công bố).
- Ví von: phiếu gửi xe — không phải chiếc xe, chỉ là mã để lấy lại đúng xe; xe to nhỏ phiếu vẫn một cỡ.
- Số signature trong `messages` tăng theo số vòng (8 vòng ≈ 1,2 KB) — nhỏ so với kết quả tool.

---

## 4. "Agent càng dùng càng khôn" — thật ra là 4 cơ chế

| # | Cơ chế | Model đổi? | Ví dụ |
|---|---|---|---|
| 1 | Context dài ra trong một lần chạy / một đoạn chat | không | agent đọc lỗi rồi tự sửa; chat dài hiểu ý hơn. Hết phiên là quên |
| 2 | Bộ nhớ lưu giữa các lần, đưa lại vào context | không | `CLAUDE.md`, memory của Claude, ChatGPT Memory, `AGENTS.md` của Codex |
| 3 | Con người cải tiến hệ thống từ log / nhận xét | không | `TIE_HINT` ra đời từ eval |
| 4 | Nhà cung cấp huấn luyện lại model | **có** | Gemini 2.5 → 3.8; theo phiên bản, vài tháng một lần, cho mọi người |

- Nhận xét của người dùng chỉ góp vào cơ chế 3 và 4, gián tiếp và chậm.
- Agent của repo này: có 1 và 3; không có 2, 4.
- "Agent tự học" trong quảng cáo thường là cơ chế 2 tự động hoá. Rủi ro: tự ghi bài học sai → sai đều đặn → cần eval / người duyệt.

### Dùng ChatGPT / Claude / Codex cho tốt
- Một chat "ngày càng hợp ý" là do context lớn dần. Chat mới = context rỗng.
- Context có giới hạn: chat quá dài bị tóm tắt/cắt, chi tiết đầu dễ mất; context "bẩn" (hiểu lầm từ đầu) bị bám theo → mở chat mới kèm ghi chú gọn.
- Thứ ổn định, lặp lại → ghi vào `CLAUDE.md` / `AGENTS.md`. Thứ dùng một lần → để trong chat.
- Model có thể đổi phía nhà cung cấp dưới cùng một tên → eval phải ghi tên model chính xác.

---

## 5. Lỗi và giới hạn API

| Mã | Nghĩa | Thử lại? |
|---|---|---|
| 400, 404 | request sai, model không có / không mở cho tài khoản mới | không — sửa code |
| **429** | gọi quá nhanh / hết hạn mức | **có** (theo phút: đợi ~30s). Theo ngày: đợi cả ngày |
| 5xx | server quá tải | có, đợi ngắn tăng dần (2s, 4s…) |

- Quy tắc "4xx thì đừng thử lại" sai ở trường hợp biên 429 — chỉ chạy thật mới lộ ra.
- Gói miễn phí `gemini-3.5-flash-lite`: **15 request/phút, 500 request/ngày** (theo project + model).
- Có trong `models.list()` ≠ dùng được.
- Lấy key từ tài khoản khác để nhân hạn mức: kỹ thuật thì được, nhưng có thể vi phạm điều khoản (lách giới hạn). Cách hợp lệ: đợi, giảm số lần lặp, trả phí, đổi model (phải chạy lại baseline).

---

## 6. Eval

- **Ground truth không phụ thuộc LLM**: đáp án tính bằng code/SQL chạy tay (`db/truth.sql`).
- **Kết quả đúng chưa chắc do agent giỏi**: kiểm tra context có lộ đáp án không.
- **Lỗi im lặng nguy hiểm nhất**: SQL chạy thành công, kết quả trông bình thường, nhưng sai (`LIMIT 1` giấu đồng hạng). Agent không tự bắt được — cần eval đứng ngoài.
  - Lỗi có tín hiệu (sai tên cột → `column does not exist`) → tự sửa được.
  - `LIMIT 1` do **model tự chọn**, nhưng lựa chọn đó chịu ảnh hưởng của context (câu hỏi số ít, SYSTEM không nhắc). Sau khi chọn, model tự xoá mất bằng chứng để nhận ra lỗi.
- **Một biến mỗi lần**; đổi thước đo thì phải có baseline mới.
- **Chạy lặp**: cùng câu, hai lần chạy ra hai đáp án → một lần không đủ.
- **Chấm chặt**: so số theo giá trị (`1165` ≠ `165`, `40.61` ≈ `40.6`), tên phải có, cụm cấm không được có.
- **Ceiling effect**: 100% đúng = thước đo không còn phân biệt được cấu hình tốt/kém về độ chính xác → cần câu khó hơn.
- **Ít vòng hơn ≠ rẻ hơn**: schema trong SYSTEM giảm 52% số lần gọi nhưng mỗi lần gọi đắt hơn 81% → token chỉ giảm ~13% (dữ liệu dở dang). Phải đo token.
- **Chi phí eval là thật**: 20 câu × 3 lần ≈ 275 request ≈ hơn nửa hạn mức ngày.

## 7. Dữ liệu bẩn: agent thấy gì, bỏ sót gì (bộ v3)

| Loại bẫy | Ví dụ | Agent (flash-lite) |
|---|---|---|
| Thấy được trong **schema** (tên cột tự nói ý nghĩa) | `status = 'postponed'`, `own_goal` | né 100% |
| Chỉ thấy khi nhìn **dữ liệu** | một đội hai id; dòng nạp trùng | dính 100%, sai giống hệt nhau mỗi lần |

- Agent có một con số là tin ngay (1 câu SQL → trả lời). Không tìm thấy gì thì mới nghi ngờ và đi tra (câu kiến tạo).
- **Dặn ≠ làm**: lời dặn chung "dữ liệu có thể bẩn, hãy kiểm tra" → 0 tác dụng. Lời dặn sửa *cách viết một câu* (TIE_HINT: đừng `LIMIT 1`) thì có tác dụng; lời dặn đòi *thêm một bước* thì bị bỏ qua.
- Hệ quả thiết kế: kiểm tra chất lượng dữ liệu (đếm trùng, đối chiếu tổng giữa hai bảng) giao cho **code**, đưa kết quả vào context — đúng kiểu ROUTING trong mục tiêu giai đoạn 5–6.

## 8. Sandbox cho agent ghi (giai đoạn 4)

- **Sandbox** = chỗ agent được ghi và chạy thoải mái, làm hỏng gì cũng chỉ hỏng trong đó; thứ duy nhất đi ra ngoài là **diff** cho người duyệt.
- Repo dùng 2 lớp: thư mục `sandbox_work/` (bản sao của `pipeline/`) + schema Postgres `sandbox` (role `agent_sb`).
- **File là sự thật, database là kết quả dựng lại**: `run_tests` xoá mọi view rồi dựng lại từ `transforms/*.sql`. Agent có tạo bừa view bằng `run_sql` cũng bị xoá ở lần test sau → trạng thái luôn khớp với diff.
- Rào chắn đặt ở 3 tầng, mỗi tầng chặn một kiểu:
  | Tầng | Chặn gì | Ví dụ |
  |---|---|---|
  | Code của tool (`_safe_path`, kiểm tên file, cấm `;`) | ghi ngoài sandbox, sai loại file, nhét lệnh thứ hai | `../agent.py`, `tests/x.py` |
  | Quyền database (`agent_sb`) | sửa/xoá dữ liệu thật | `UPDATE public.matches` |
  | Đồng hồ phía Python | câu chạy vô hạn, kể cả khi agent tự `SET statement_timeout = 0` | `pg_sleep(15)` → huỷ ở 10s |
- Lỗi của tool viết như **lời hướng dẫn** (nói luật + ví dụ đúng) để LLM đọc rồi tự sửa — poka-yoke cho tool.
- **Test kiểu dbt**: test là câu SELECT tìm dòng SAI; đạt khi trả 0 dòng. Test sai (đòi điều không đúng) cũng "trượt" → test cũng cần được kiểm tra. Vì vậy eval giai đoạn 4 dùng **test ẩn** do người viết.
- LLM thấy gì về test: kết quả `run_tests` chỉ có tên + trạng thái + vài dòng lỗi. Nội dung test LLM biết qua `messages` (lời gọi `write_file` của chính nó, kèm `content`) hoặc tự `read_file`. → Đặt tên test tự giải thích.
- **Kết quả test ẩn KHÔNG BAO GIỜ vào `messages`** (chỉ vào file kết quả eval). Đưa cho Engineer = lộ đề → test hết ẩn.
- Một dữ liệu, hai cách trình bày: `run_tests_report()` trả list dict cho CODE; `run_tests()` đổi sang chữ cho LLM (tool luôn trả chuỗi).
- **Mutation testing**: muốn biết bộ test có tốt không → cố ý cài lỗi vào code rồi chạy test; test tốt phải chuyển đỏ. "Test xanh" chỉ chứng minh code qua được test, không chứng minh test bắt được lỗi.
- **Evaluator-optimizer trong repo**: Engineer (agent, optimizer) ⇄ Reviewer (1 lần gọi, evaluator), code đứng giữa chạy test + diff, tối đa 3 vòng. Lượt sửa: giữ file, đưa đề gốc + comments (không nối hội thoại cũ) — trạng thái nằm trong file, không trong trí nhớ agent.
- **Sai nhất quán (code và test cùng sai một kiểu)**: agent hiểu sai đề → viết code sai VÀ test kiểm tra đúng cái hiểu sai đó → test xanh. Tự kiểm không bao giờ bắt được; chỉ ground truth bên ngoài (test ẩn) bắt được. Ví dụ eval giai đoạn 4: đề "bằng điểm thì cùng hạng", agent thêm luật phân định bằng hiệu số (kiến thức bóng đá thật thắng lời đề).
- Chỉ số cần nhìn khi có người duyệt (LLM hay người): **approved_but_wrong** = đã duyệt nhưng sai. Duyệt nhiều chưa chắc tốt; duyệt nhầm mới nguy hiểm.
