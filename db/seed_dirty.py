"""Tạo database epl_dirty = bản sao epl + các lỗi dữ liệu hay gặp ngoài đời (bộ câu v3).
Database epl gốc KHÔNG bị đụng tới. Chạy lại bao nhiêu lần cũng được (xoá rồi tạo lại).

Bốn loại "bẩn", mỗi loại là một bẫy IM LẶNG (SQL vẫn chạy, chỉ ra số sai):
  1. Trận hoãn   : thêm cột matches.status, 3 trận 'postponed' có tỉ số NULL.
  2. Trùng thực thể: đội "Manchester City" (id 9) chính là "Man City" (id 3); 5 trận cuối mùa ghi theo id 9.
  3. Phản lưới nhà: thêm cột goals.own_goal; 3 bàn đổi thành phản lưới của hậu vệ Mo Saka (Arsenal).
  4. Dòng trùng  : 4 bàn của Mo Salah bị nạp hai lần (lỗi ingest kiểu CDC chạy lại).
"""
import os
import subprocess

import psycopg
from dotenv import load_dotenv

load_dotenv()
ADMIN_URL = f"postgresql://admin:{os.environ['PG_ADMIN_PASSWORD']}@localhost:5434/epl_dirty"


def copy_database():
    """Sao chép epl -> epl_dirty bằng pg_dump chạy TRONG container (kèm cả quyền GRANT cho agent_ro)."""
    cmd = ("dropdb -U admin --if-exists epl_dirty && createdb -U admin epl_dirty && "
           "pg_dump -U admin epl | psql -q -U admin epl_dirty")
    subprocess.run(["docker", "exec", "agent-lab-db", "sh", "-c", cmd], check=True)


DIRTY = """
-- 1. Trận hoãn: tỉ số NULL. CASE WHEN ... ELSE 1 hay count(*) sẽ tính nhầm.
ALTER TABLE matches ADD COLUMN status TEXT NOT NULL DEFAULT 'played';
ALTER TABLE matches ALTER COLUMN home_goals DROP NOT NULL, ALTER COLUMN away_goals DROP NOT NULL;
INSERT INTO matches (match_date, home_team_id, away_team_id, home_goals, away_goals, status) VALUES
  ('2026-11-21', 2, 6, NULL, NULL, 'postponed'),
  ('2026-11-22', 8, 2, NULL, NULL, 'postponed'),
  ('2026-11-22', 7, 5, NULL, NULL, 'postponed');

-- 2. Trùng thực thể: cùng một đội, hai tên, hai id. 5 trận Man City từ tháng 10 ghi theo id mới.
INSERT INTO teams (team_id, name, city, founded) VALUES (9, 'Manchester City', 'Manchester', 1880);
UPDATE matches SET home_team_id = 9
 WHERE home_team_id = 3 AND match_date >= '2026-10-01' AND status = 'played';
UPDATE matches SET away_team_id = 9
 WHERE away_team_id = 3 AND match_date >= '2026-10-01' AND status = 'played';

-- 3. Phản lưới nhà: 3 bàn của đối thủ Arsenal (không phải của top 3 ghi bàn) ghi tên hậu vệ Arsenal Mo Saka.
ALTER TABLE goals ADD COLUMN own_goal BOOLEAN NOT NULL DEFAULT false;
UPDATE goals SET player_id = 2, own_goal = true
 WHERE goal_id IN (
   SELECT g.goal_id FROM goals g
   JOIN matches m USING (match_id)
   JOIN players p USING (player_id)
   WHERE 1 IN (m.home_team_id, m.away_team_id) AND p.team_id <> 1
     AND g.player_id NOT IN (12, 48, 30)
   ORDER BY g.goal_id LIMIT 3);

-- 4. Dòng trùng: 4 bàn đầu tiên của Mo Salah bị nạp lại (goal_id mới, mọi thứ khác giống hệt).
INSERT INTO goals (match_id, player_id, minute, own_goal)
SELECT match_id, player_id, minute, own_goal FROM goals
 WHERE player_id = 48 ORDER BY goal_id LIMIT 4;
"""


def main():
    copy_database()
    with psycopg.connect(ADMIN_URL, autocommit=True) as conn:
        conn.execute(DIRTY)
        conn.execute("GRANT CONNECT ON DATABASE epl_dirty TO agent_ro")
        conn.execute("GRANT SELECT ON ALL TABLES IN SCHEMA public TO agent_ro")
        for t in ["teams", "players", "matches", "goals"]:
            print(t, conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0])


if __name__ == "__main__":
    main()
