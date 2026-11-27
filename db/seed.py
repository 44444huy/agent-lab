"""Tạo bảng + dữ liệu EPL GIẢ + tài khoản chỉ-đọc cho agent.
Chạy lại bao nhiêu lần cũng được: xoá sạch rồi tạo lại, cùng seed -> cùng dữ liệu.
Dùng tài khoản admin (chỉ script này dùng; agent KHÔNG BAO GIỜ dùng admin)."""
import os
import random

import psycopg
from dotenv import load_dotenv

load_dotenv()
random.seed(42)  # cố định -> dữ liệu giống hệt mỗi lần chạy -> đáp án eval không đổi

ADMIN_URL = f"postgresql://admin:{os.environ['PG_ADMIN_PASSWORD']}@localhost:5434/epl"

SCHEMA = """
DROP TABLE IF EXISTS goals, matches, players, teams CASCADE;

CREATE TABLE teams (
    team_id  SERIAL PRIMARY KEY,
    name     TEXT NOT NULL,
    city     TEXT NOT NULL,
    founded  INT  NOT NULL
);
CREATE TABLE players (
    player_id   SERIAL PRIMARY KEY,
    team_id     INT  NOT NULL REFERENCES teams,
    name        TEXT NOT NULL,
    position    TEXT NOT NULL,          -- GK, DF, MF, FW
    nationality TEXT NOT NULL,
    birth_date  DATE NOT NULL
);
CREATE TABLE matches (
    match_id     SERIAL PRIMARY KEY,
    match_date   DATE NOT NULL,
    home_team_id INT  NOT NULL REFERENCES teams,
    away_team_id INT  NOT NULL REFERENCES teams,
    home_goals   INT  NOT NULL,
    away_goals   INT  NOT NULL
);
CREATE TABLE goals (
    goal_id   SERIAL PRIMARY KEY,
    match_id  INT NOT NULL REFERENCES matches,
    player_id INT NOT NULL REFERENCES players,
    minute    INT NOT NULL              -- 1..90
);
"""

TEAMS = [("Arsenal", "London", 1886), ("Liverpool", "Liverpool", 1892),
         ("Man City", "Manchester", 1880), ("Chelsea", "London", 1905),
         ("Tottenham", "London", 1882), ("Newcastle", "Newcastle", 1892),
         ("Aston Villa", "Birmingham", 1874), ("Brighton", "Brighton", 1901)]
FIRST = ["James", "Leo", "Bukayo", "Mo", "Erling", "Cole", "Son", "Alex", "Kai", "Ollie", "Joao", "Ben"]
LAST = ["Smith", "Silva", "Saka", "Salah", "Haaland", "Palmer", "Kim", "Mac", "Havertz", "Watkins", "Pedro", "White"]
NATIONS = ["England", "Brazil", "France", "Spain", "Norway", "Egypt", "Korea", "Argentina"]
POSITIONS = ["GK", "DF", "DF", "MF", "MF", "FW"]  # 6 cầu thủ mỗi đội


def main():
    with psycopg.connect(ADMIN_URL, autocommit=True) as conn:
        conn.execute(SCHEMA)

        # teams
        for name, city, founded in TEAMS:
            conn.execute("INSERT INTO teams (name, city, founded) VALUES (%s, %s, %s)", (name, city, founded))

        # players: 6 mỗi đội
        squad = {}  # team_id -> list[(player_id, position)]
        pid = 0
        for team_id in range(1, len(TEAMS) + 1):
            squad[team_id] = []
            for pos in POSITIONS:
                pid += 1
                name = f"{random.choice(FIRST)} {random.choice(LAST)}"
                birth = f"{random.randint(1992, 2006)}-{random.randint(1, 12):02d}-{random.randint(1, 28):02d}"
                conn.execute(
                    "INSERT INTO players (team_id, name, position, nationality, birth_date) VALUES (%s,%s,%s,%s,%s)",
                    (team_id, name, pos, random.choice(NATIONS), birth))
                squad[team_id].append((pid, pos))

        # matches: lượt đi + lượt về, mỗi cặp 2 trận -> 8*7 = 56 trận
        pairs = [(h, a) for h in squad for a in squad if h != a]
        random.shuffle(pairs)
        for i, (home, away) in enumerate(pairs):
            date = f"2026-08-{15 + i % 14:02d}" if i < 14 else f"2026-{9 + (i - 14) // 14:02d}-{1 + (i - 14) % 14:02d}"
            hg, ag = random.choice([0, 0, 1, 1, 1, 2, 2, 3, 4]), random.choice([0, 0, 1, 1, 2, 2, 3])
            match_id = conn.execute(
                "INSERT INTO matches (match_date, home_team_id, away_team_id, home_goals, away_goals) "
                "VALUES (%s,%s,%s,%s,%s) RETURNING match_id", (date, home, away, hg, ag)).fetchone()[0]

            # goals: khớp đúng tỉ số; tiền đạo/tiền vệ ghi nhiều hơn
            for team, n in ((home, hg), (away, ag)):
                weights = [{"GK": 0, "DF": 1, "MF": 3, "FW": 6}[pos] for _, pos in squad[team]]
                for _ in range(n):
                    scorer = random.choices(squad[team], weights)[0][0]
                    conn.execute("INSERT INTO goals (match_id, player_id, minute) VALUES (%s,%s,%s)",
                                 (match_id, scorer, random.randint(1, 90)))

        # ---- Tài khoản CHỈ ĐỌC cho agent ----
        ro_pw = os.environ["PG_RO_PASSWORD"]
        conn.execute("DROP ROLE IF EXISTS agent_ro")
        conn.execute(f"CREATE ROLE agent_ro LOGIN PASSWORD '{ro_pw}'")
        conn.execute("GRANT CONNECT ON DATABASE epl TO agent_ro")
        conn.execute("GRANT USAGE ON SCHEMA public TO agent_ro")
        conn.execute("GRANT SELECT ON ALL TABLES IN SCHEMA public TO agent_ro")   # chỉ SELECT
        conn.execute("ALTER ROLE agent_ro SET default_transaction_read_only = on")  # lớp 2: mọi giao dịch đều chỉ-đọc
        conn.execute("ALTER ROLE agent_ro SET statement_timeout = '5s'")           # câu SQL chạy quá 5s -> huỷ

        for t in ["teams", "players", "matches", "goals"]:
            print(t, conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0])


if __name__ == "__main__":
    main()
