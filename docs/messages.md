# Kiến trúc message

> Áp dụng cho cả agent giai đoạn 1 (`agent.py`) lẫn agent SQL (`sql_agent.py`): cùng khung, chỉ khác tên tool, `args` và nội dung kết quả tool. `run_agent` trả thêm `messages` để `eval3.py` lưu vào trace.

Hai định dạng:
- **Của mình** — `agent.py`, `tools.py` dùng. Trung lập, không riêng hãng nào.
- **Gemini** — chỉ `llm.py` biết. Đổi hãng LLM thì chỉ viết lại phần phiên dịch trong `llm.py`.

---

## 1. Định dạng của mình

`messages` là một list; mỗi phần tử là một dict thuộc 1 trong 3 loại.

### Loại 1 — `user`: câu hỏi của người dùng

```python
{"role": "user", "content": "Đội nào có hiệu số cao nhất?"}
```

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `role` | `"user"` | người dùng nói |
| `content` | str | câu hỏi |

### Loại 2 — `assistant`: LLM nói

```python
{"role": "assistant",
 "content": "",
 "tool_calls": [
     {"name": "calculator", "args": {"expression": "21-8"},  "signature": b"..."},
     {"name": "calculator", "args": {"expression": "22-11"}, "signature": None},
 ]}
```

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `role` | `"assistant"` | LLM nói |
| `content` | str | lời trả lời bằng chữ; có thể `""` nếu chỉ gọi tool |
| `tool_calls` | list | các tool LLM muốn gọi; `[]` = không gọi → **agent dừng** |
| ↳ `name` | str | tên tool |
| ↳ `args` | dict | tham số cho tool |
| ↳ `signature` | bytes / None | thought signature của Gemini — giữ nguyên, gửi trả. Đo thật: luôn 151 byte, mỗi vòng một cái mới; thường chỉ lời gọi tool đầu tiên trong vòng có, các lời gọi song song sau là `None`. Chi tiết: `docs/ly-thuyet.md` mục 3 |

### Loại 3 — `tool`: kết quả tool (do code chạy, không phải LLM)

```python
{"role": "tool", "name": "calculator", "content": "13"}
```

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `role` | `"tool"` | kết quả tool |
| `name` | str | của tool nào |
| `content` | str | kết quả — luôn là chữ, kể cả lỗi |

### Nhịp

```
user → assistant (gọi N tool) → tool × N → assistant (gọi tool) → tool × N → … → assistant (chỉ chữ) → DỪNG
```

---

## 2. Định dạng Gemini

```
contents: list[Content]

Content
├── role:  "user" | "model"
└── parts: list[Part]

Part   (mỗi Part chỉ điền MỘT ô, còn lại None)
├── text:              str
├── function_call:     FunctionCall(name, args)
├── function_response: FunctionResponse(name, response={"result": ...})
└── thought_signature: bytes (đi kèm function_call)
```

Luật Gemini kiểm tra:
1. Role xen kẽ: user, model, user, model…
2. Tin nhắn model có N `function_call` → tin nhắn ngay sau phải có đúng N `function_response`.

Ngoài `contents`, mỗi lần gọi còn gửi riêng (trong `config`):
- `system_instruction` — luật chơi cố định (`SYSTEM` trong `agent.py`), tương đương `CLAUDE.md`.
- `tools` — danh sách tool (`TOOL_SPECS` trong `tools.py`, đổi qua `tools_to_gemini`).

---

## 3. Bảng ánh xạ (của mình → Gemini)

| Của mình | Gemini |
|---|---|
| `{"role": "user", "content": X}` | `Content(role="user", parts=[Part(text=X)])` |
| `{"role": "assistant", "content": X, "tool_calls": [c1, c2]}` | `Content(role="model", parts=[Part(text=X), Part(function_call=c1, sig), Part(function_call=c2, sig)])` |
| `{"role": "tool", …}` × N **liền nhau** | **gộp** thành một `Content(role="user", parts=[Part(function_response) × N])` |

Dòng cuối là chỗ duy nhất không 1-1 → đó là lý do có đoạn `if contents[-1].parts[0].function_response` trong `to_gemini`.

### Chiều ngược lại: Gemini → của mình (`from_gemini`)

`response` Gemini trả về:

```
response: GenerateContentResponse
├── candidates: list[Candidate]      ← các phương án trả lời (thường chỉ 1)
│   └── [0] Candidate
│       ├── content: Content         ← câu trả lời, cùng kiểu Content ở mục 2
│       │   ├── role: "model"
│       │   └── parts: list[Part]    ← chữ và/hoặc gọi tool
│       └── finish_reason            ← vì sao dừng viết
└── usage_metadata                   ← số token đã dùng
```

`from_gemini` đi qua `response.candidates[0].content.parts`:
- mảnh `function_call` → thêm `{"name", "args", "signature"}` vào `tool_calls` (`args` đổi sang `dict` thuần, `None` → `{}`)
- mảnh `text` → nối vào `content` (có thể nhiều mảnh chữ)
- mảnh khác → bỏ qua

Kết quả luôn là một message `assistant` (Loại 2):

| `parts` Gemini trả về | `content` | `tool_calls` | `agent.py` làm gì |
|---|---|---|---|
| [chữ] | `"Arsenal +13"` | `[]` | dừng |
| [gọi tool, gọi tool] | `""` | 2 phần tử | chạy 2 tool |
| [chữ, gọi tool] | `"Để tôi đọc file"` | 1 phần tử | chạy tool, chữ vẫn lưu vào lịch sử |

---

## 4. Lý thuyết cần nắm

### Gửi cả kịch bản, nhận một lượt
- LLM không nhớ gì giữa các lần gọi → mỗi lần gọi gửi **toàn bộ** `contents` từ đầu.
- Mỗi lần gọi nhận về **đúng một** `Content(role="model")` mới (có thể nhiều mảnh).
- `agent.py` append lượt mới đó (và kết quả tool) vào `messages` → vòng sau gửi lại cả đoạn dài hơn.

### `messages` lưu ở đâu — không phải context window
- `messages` là biến Python trong `run_agent`, nằm trong **RAM máy mình**, suốt một lượt chạy.
- **Context window** không phải chỗ lưu: là **giới hạn** số token model đọc được trong **một** lần gọi.
- Mỗi lần gọi: gửi bản sao cả `messages` lên → Gemini đọc, trả lời, **quên sạch**.

| | Máy mình (`agent.py`) | Server Gemini |
|---|---|---|
| Giữ `messages` | có, suốt lượt chạy | không |
| Mỗi lần gọi | gửi bản sao lên | đọc trong context window, trả lời, quên |

Hệ quả:
1. Chương trình kết thúc → `messages` mất. Chạy lại = bắt đầu từ đầu.
2. Muốn giữ → tự ghi ra file (giai đoạn 3: log mọi bước).
3. `messages` dài quá context window → lỗi; phải tóm tắt hoặc cắt bớt.
4. Claude Code cũng vậy: lịch sử lưu thành file trong thư mục `.claude` trên máy; model không nhớ gì giữa các lần gọi.

> `messages` là bộ nhớ của *chương trình*; context window là sức đọc của *model*.

### Role của kết quả tool
Gemini chỉ có 2 role: `model` (chính nó) và `user` (mọi thứ không phải nó). Kết quả tool do code của mình gửi đến → thuộc phía `user`.

Gemini phân biệt câu hỏi thật và kết quả tool bằng **loại mảnh**, không phải role:

| role | loại mảnh | Gemini hiểu là |
|---|---|---|
| `user` | `text` | người dùng hỏi |
| `user` | `function_response` | kết quả của tool nó đã yêu cầu |

Mỗi hãng một kiểu — lý do định dạng của mình dùng role `"tool"` riêng cho rõ nghĩa, để `to_gemini` lo việc đổi:

| | Role của kết quả tool |
|---|---|
| Của mình | `"tool"` |
| Gemini | `"user"` + mảnh `function_response` |
| Claude | `"user"` + khối `tool_result` |
| OpenAI | `"tool"` |

### LLM chỉ ra lệnh, code mới làm
- LLM trả về `function_call` = dữ liệu ("tôi muốn đọc `epl.csv`"), không tự chạy gì.
- `agent.py` quyết định có chạy không, chạy thế nào → đây là chỗ đặt chặn an toàn (vd. `read_file` chỉ đọc trong `data/`).
- LLM chỉ biết những gì có trong context (`SYSTEM`, `messages`, mô tả tool). Nó không thấy ổ đĩa — muốn nó biết có file nào thì phải cho vào context (tool `list_files`, ghi trong `SYSTEM`, hoặc thông báo lỗi liệt kê file).

---

## 5. Ví dụ đầy đủ (lần chạy thật, rút gọn còn 2 đội)

| # | Của mình (`messages`) | # | Gemini (`contents`) |
|---|---|---|---|
| 1 | user: "Đội nào…?" | 1 | user: [text] |
| 2 | assistant: tool_calls=[read_file] | 2 | model: [function_call read_file] |
| 3 | tool read_file: "team,played,…" | 3 | user: [function_response read_file] |
| 4 | assistant: tool_calls=[calc 21-8, calc 22-11] | 4 | model: [function_call, function_call] |
| 5 | tool calculator: "13" | 5 | user: [function_response 13, function_response 11] |
| 6 | tool calculator: "11" | | *(gộp vào 5)* |
| 7 | assistant: "Arsenal +13", tool_calls=[] | 6 | model: [text] |
