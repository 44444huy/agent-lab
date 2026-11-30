# Postgres trong agent-lab

## 1. Ba tầng: database → schema → bảng

```
server Postgres (container agent-lab-db)
├── database epl                    ← chọn LÚC KẾT NỐI (/epl trong chuỗi kết nối)
│   ├── schema public               ← teams, players, matches, goals
│   ├── schema information_schema   ← mục lục tự động CỦA RIÊNG epl
│   └── schema pg_catalog           ← sổ sách gốc của Postgres
└── database postgres               ← database mặc định, có information_schema riêng
```

| Tầng | Chọn bằng | Ví dụ |
|---|---|---|
| Database | chuỗi kết nối `.../epl` | `epl` |
| Schema | phần **trước** dấu chấm | `public`, `information_schema` |
| Bảng | phần **sau** dấu chấm | `teams`, `tables` |

- `teams` (không có dấu chấm) = `public.teams` (schema mặc định).
- `epl.tables` **sai**: Postgres hiểu là "bảng `tables` trong schema `epl`". Đã ở trong `epl` từ lúc kết nối; Postgres không truy vấn chéo database trong một câu SQL.
- MySQL không phân biệt database/schema (`epl.teams` đúng ở MySQL). Postgres, SQL Server, Snowflake có đủ 3 tầng; Iceberg/Snowflake hay viết `catalog.schema.table`.

## 2. `information_schema` — mục lục tự động

- Một schema Postgres tự tạo trong **mọi** database, chứa các **view** (bảng ảo, tính lại mỗi lần đọc từ `pg_catalog`) mô tả cấu trúc của chính database đó.
- Chuẩn chung SQL → tên giống nhau giữa Postgres, MySQL, SQL Server.
- Chỉ đọc; chỉ hiện những gì role hiện tại có quyền thấy.

| View | Mỗi dòng là | Dùng cho |
|---|---|---|
| `information_schema.tables` | một bảng | `list_tables` |
| `information_schema.columns` | một cột | `describe_table`; schema diff ở giai đoạn 5 |
| `information_schema.table_constraints` | một ràng buộc | khoá chính/ngoại |
| `information_schema.role_table_grants` | một quyền | ai được làm gì |

`list_tables` lọc `WHERE table_schema = 'public'` vì không lọc sẽ ra ~195 bảng (phần lớn hệ thống). `ORDER BY 1` = theo cột thứ nhất, mặc định **ASC**; thứ tự ổn định → context giống nhau giữa các lần chạy.

## 3. Chuỗi kết nối

```
postgresql://agent_ro:<mật khẩu>@localhost:5434/epl
loại DB      tài khoản mật khẩu   máy     port  database
```

- Mật khẩu lấy từ `.env` qua `os.environ` + f-string; không viết thẳng trong code. **Không in / log chuỗi này.**
- `localhost:5434` vs `db:5432`: `sql_tools.py` chạy trên Windows (ngoài Docker) → đi qua cửa `"5434:5432"`; pgAdmin chạy trong mạng Docker → gọi thẳng tên service `db`, cổng gốc 5432. Cùng database, địa chỉ tuỳ chỗ đứng.

## 4. `psycopg` — driver Python cho Postgres

- Phiên dịch giữa Python và giao thức mạng của Postgres (như `google-genai` với Gemini): mở kết nối, gửi SQL, đổi kết quả sang kiểu Python, đổi lỗi Postgres thành exception.
- Repo dùng **bản 3** (`psycopg`); nhiều code trên mạng dùng `psycopg2` (cũ hơn). `[binary]` = kèm sẵn thư viện kết nối đã biên dịch.
- Chỉ `sql_tools.py` (agent_ro) và `db/seed.py` (admin) dùng psycopg; `agent.py`, `llm.py` không biết nó tồn tại.

### Cursor
```
cur = conn.execute("SELECT name, city FROM teams")
cur.description  -> thông tin từng CỘT  (<Column 'name', type: text>, ...)
cur.fetchmany(3) -> 3 DÒNG tiếp theo    [('Arsenal','London'), ...]
```
- Cursor như ngón tay chỉ vào bảng kết quả: lấy tới đâu dời xuống tới đó.
- `fetchmany(MAX_ROWS + 1)`: lấy dư 1 dòng để biết có bị cắt không, khỏi đếm cả bảng; không dùng `fetchall()` để khỏi kéo hàng triệu dòng về RAM / context.
- `with psycopg.connect(...) as conn:` tự đóng kết nối kể cả khi lỗi. `autocommit=True`: mỗi câu tự hoàn tất.

### `params` chống SQL injection
`_query("... WHERE table_name = %s", (table,))`: giá trị gửi **riêng**, Postgres coi là dữ liệu, không chạy như lệnh. `run_sql` cố ý chạy nguyên câu LLM viết → lớp bảo vệ của nó là tài khoản chỉ đọc.

## 5. Tài khoản chỉ đọc — hai lớp độc lập

| Lớp | Là gì | Ai tắt được |
|---|---|---|
| 1. `default_transaction_read_only = on` | **thiết lập mặc định** của phiên | chính `agent_ro` (`SET ... = off`) |
| 2. Chỉ `GRANT SELECT` | **quyền hạn** | chỉ admin |

- Lớp 1 = biển "chỉ được xem" ai cũng gỡ được; lớp 2 = không đưa chìa khoá.
- `db/check_readonly.py` kiểm tra cả cách vượt rào: tắt lớp 1 (lệnh riêng) rồi `UPDATE` → `permission denied` (lớp 2 chặn). Gộp hai lệnh trong một chuỗi thì chạy chung một giao dịch đã read-only → lớp 1 chặn → chưa kiểm tra được lớp 2.
- Thêm: `statement_timeout = 5s` huỷ câu chạy quá lâu.
- Bài học: thiết lập mà chính người bị hạn chế tự tắt được thì không phải lớp bảo vệ thật; viết test an toàn phải thử cả cách vượt rào.

## 6. SQL dùng trong bộ câu khó (ví dụ chạy được: `db/hoc_sql.sql`)

### Thứ tự xử lý và `HAVING`
```
FROM → WHERE → GROUP BY → HAVING → SELECT → ORDER BY
        lọc DÒNG          lọc NHÓM
```
- `WHERE` chạy trước khi gom → không biết số đếm của nhóm. `WHERE count(*) >= 3` báo lỗi.
- `HAVING` chạy sau `GROUP BY` → lọc theo kết quả gom. Hat-trick: `GROUP BY player_id, match_id HAVING count(*) >= 3` → 4 nhóm.

### `COUNT(*)` vs `COUNT(DISTINCT ...)`
- `goals` lưu mỗi bàn một dòng. `count(*)` = số dòng = số bàn; `count(DISTINCT match_id)` = số trận khác nhau.
- Ben Silva: 14 bàn, 9 trận. Bàn sau phút 80: 25 bàn trong 22 trận → "% số trận" = 22/56 = 39.3% (đếm bàn ra 44.6% là sai).
- Mẹo: đề hỏi "bao nhiêu trận / người" mà bảng lưu mỗi sự kiện một dòng → gần như chắc cần `DISTINCT`.

### Window function: tính theo nhóm mà KHÔNG gộp dòng
- `GROUP BY` gộp nhiều dòng thành một (mất chi tiết). `... OVER (PARTITION BY x ORDER BY y)` giữ mọi dòng, thêm cột tính trên "cửa sổ" của dòng đó.
- `PARTITION BY` = chia cửa sổ (như GROUP BY nhưng không gộp); `ORDER BY` trong `OVER` = thứ tự trong cửa sổ.

| Hàm | Đồng hạng | Hạng sau |
|---|---|---|
| `row_number()` | vẫn khác số (chọn tuỳ ý) | 3 |
| `rank()` | cùng số | nhảy (1, 1, 3) |
| `dense_rank()` | cùng số | liền (1, 1, 2) |

`row_number() = 1` giấu đồng hạng y như `LIMIT 1`; `dense_rank() <= 3` giữ đủ top 3 kể cả đồng hạng.

### Gaps-and-islands: chuỗi liên tiếp
- `stt_tat_ca`: thứ tự trận trong mọi trận của đội (theo ngày).
- `stt_cung_loai`: thứ tự trận chỉ trong các trận cùng loại (thắng / không thắng).
- `nhom = stt_tat_ca − stt_cung_loai`: thắng liên tục → cả hai cùng tăng 1 → hiệu không đổi; bị ngắt → `stt_tat_ca` tăng còn `stt_cung_loai` (loại thắng) đứng yên → hiệu nhảy → chuỗi mới có mã mới.
- Sau đó `GROUP BY nhom` + `count(*)`. Liverpool: chuỗi dài nhất 6 trận (nhóm 5).

## 7. Sandbox cho Engineer (giai đoạn 4) — `db/setup_sandbox.py`

Engineer phải GHI (tạo view thử transform) → `agent_ro` không đủ. Role mới `agent_sb`: **được ghi, nhưng chỉ ở một chỗ**.

| Schema | `agent_sb` được làm | Cấp bằng |
|---|---|---|
| `public` (dữ liệu thật) | chỉ `SELECT` | `GRANT SELECT ON ALL TABLES` + `REVOKE CREATE ON SCHEMA public FROM PUBLIC` |
| `sandbox` (chỗ nháp) | tạo view/bảng bên trong, xoá đồ của chính mình | `GRANT USAGE, CREATE ON SCHEMA sandbox`; **chủ schema là admin** |

- Chủ schema là admin (không phải agent_sb) → agent xoá được đồ nó tạo, nhưng KHÔNG xoá được cả schema.
- `reset_sandbox()`: `DROP SCHEMA sandbox CASCADE` rồi tạo lại trống → mỗi lần chạy Engineer bắt đầu sạch.
- Vượt rào qua view (`CREATE VIEW sandbox.x AS SELECT * FROM public.matches` rồi `UPDATE sandbox.x`) → bị chặn: ghi qua view vẫn cần quyền UPDATE trên bảng gốc, mà agent_sb không có. Quyền đi theo bảng thật, không theo đường vào.
- **`statement_timeout` là rào mềm**: `SET statement_timeout = 0` trong chính câu SQL là tắt được (giống lớp 1 của agent_ro). Người dùng nào cũng tự đổi được setting loại này. → tool chạy SQL của Engineer phải có timeout phía PYTHON (huỷ từ ngoài), không trông vào Postgres.
- Không chặn được agent tạo BẢNG (quyền CREATE không phân biệt view/bảng). Chấp nhận: bảng nằm trong sandbox, bị xoá ở lần reset.

## 8. Bản chất phân quyền: role, đồ vật, quyền

Phân quyền = lưu và tra các bộ ba **(ai, làm gì, với cái gì)** = (role, privilege, object).

**Postgres lưu ở 2 chỗ**
1. **Danh sách role + thuộc tính** (`pg_roles`): LOGIN, SUPERUSER, CREATEDB, CREATEROLE. Thuộc tính không gắn với đồ vật nào → lưu trên role, có hiệu lực toàn server. Không ghi = không có (`CREATE ROLE x LOGIN` = `LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE`).
2. **Trên mỗi đồ vật: chủ + ACL** (danh sách "ai được làm gì với tôi"). Sau `setup_sandbox.py`:

| Đồ vật | Chủ | ACL |
|---|---|---|
| database `epl` | admin | agent_ro, agent_sb: CONNECT |
| schema `public` | admin | agent_ro, agent_sb: USAGE |
| bảng `public.*` | admin | agent_ro, agent_sb: SELECT |
| schema `sandbox` | admin | agent_sb: USAGE, CREATE |
| `sandbox.thu` (agent tạo) | agent_sb | (trống) |

- `GRANT`/`REVOKE` = thêm/bớt MỘT mục trong ACL của MỘT đồ vật. Không lan sang đồ vật khác. `GRANT ... ON ALL TABLES IN SCHEMA` chỉ áp cho bảng ĐANG có (bảng tạo sau cần `ALTER DEFAULT PRIVILEGES`).
- Tạo đồ vật mới → người tạo là chủ, ACL trống.

**Quyền theo loại đồ vật**: database: CONNECT · schema: USAGE (đi vào), CREATE (tạo bên trong) · bảng/view: SELECT, INSERT, UPDATE, DELETE. **Chỉ chủ** (không GRANT được): DROP, ALTER, GRANT tiếp cho người khác.

**Thuật toán kiểm tra mỗi câu SQL**
```
① Kết nối: role tồn tại? LOGIN? đúng mật khẩu?        không → từ chối
② SUPERUSER?                                          có → cho qua HẾT
③ Với MỖI đồ vật câu SQL đụng tới:
     là chủ → được | ACL có quyền cần → được | không → "permission denied" / "must be owner"
   Việc không gắn đồ vật (CREATE ROLE...) → xét thuộc tính của role
```
- `permission denied` = không có trong ACL; `must be owner` = việc chỉ chủ làm được.
- **View**: người đọc cần quyền trên schema + view; quyền trên BẢNG BÊN DƯỚI được kiểm tra theo **chủ view**. View = cửa sổ chủ nhà khoét: ai được đứng ở cửa sổ thì thấy những gì chủ nhà thấy. Vì vậy UPDATE qua view do agent_sb tạo vẫn bị chặn (chủ view = agent_sb không có UPDATE).
- admin là SUPERUSER → qua ở bước ②, mọi kiểm tra sau bị bỏ qua. Đó là lý do agent KHÔNG BAO GIỜ dùng admin.
