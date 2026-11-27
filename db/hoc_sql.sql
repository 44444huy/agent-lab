-- Ví dụ học SQL cho bộ câu khó (eval_questions_v2.json). Chạy:
--   Get-Content db\hoc_sql.sql | docker exec -i agent-lab-db psql -U admin -d epl

\echo '===== 1. HAVING: lọc SAU khi gom nhóm (WHERE lọc TRƯỚC) ====='
\echo '--- 1a. Gom: mỗi (cầu thủ, trận) ghi mấy bàn — 5 dòng đầu'
SELECT player_id, match_id, count(*) AS so_ban
FROM goals GROUP BY player_id, match_id ORDER BY so_ban DESC, player_id LIMIT 5;
\echo '--- 1b. Chỉ giữ nhóm có >= 3 bàn = hat-trick (câu 23)'
SELECT player_id, match_id, count(*) AS so_ban
FROM goals GROUP BY player_id, match_id HAVING count(*) >= 3 ORDER BY player_id;

\echo '===== 2. COUNT(*) vs COUNT(DISTINCT ...) (câu 22, 28) ====='
\echo '--- 2a. Ben Silva (player_id 9?) — tìm id'
SELECT player_id, name FROM players WHERE name = 'Ben Silva';
\echo '--- 2b. Các bàn của cầu thủ đó: cùng một trận có thể xuất hiện nhiều lần'
SELECT g.match_id, count(*) AS so_ban_trong_tran
FROM goals g JOIN players p USING (player_id) WHERE p.name = 'Ben Silva'
GROUP BY g.match_id ORDER BY g.match_id;
\echo '--- 2c. count(*) đếm DÒNG (= số bàn), count(DISTINCT match_id) đếm TRẬN KHÁC NHAU'
SELECT count(*) AS so_ban, count(DISTINCT g.match_id) AS so_tran
FROM goals g JOIN players p USING (player_id) WHERE p.name = 'Ben Silva';
\echo '--- 2d. Câu 28: bàn sau phút 80 — đếm bàn (sai) vs đếm trận (đúng)'
SELECT count(*) AS so_ban_sau_80, count(DISTINCT match_id) AS so_tran_co_ban_sau_80
FROM goals WHERE minute > 80;

\echo '===== 3. Window function: tính trên một "cửa sổ" dòng mà KHÔNG gộp dòng ====='
\echo '--- 3a. GROUP BY gộp: 8 đội -> 8 dòng, mất chi tiết từng trận'
SELECT home_team_id, sum(home_goals) FROM matches GROUP BY home_team_id ORDER BY 1 LIMIT 3;
\echo '--- 3b. OVER (PARTITION BY ...): giữ NGUYÊN mọi dòng, thêm cột tổng của nhóm'
SELECT match_id, home_team_id, home_goals,
       sum(home_goals) OVER (PARTITION BY home_team_id) AS tong_san_nha_cua_doi
FROM matches WHERE home_team_id IN (1, 2) ORDER BY home_team_id, match_id LIMIT 6;
\echo '--- 3c. row_number / rank / dense_rank khi có đồng hạng (thắng sân nhà)'
WITH w AS (
  SELECT t.name, count(*) AS thang FROM matches m JOIN teams t ON t.team_id = m.home_team_id
  WHERE home_goals > away_goals GROUP BY t.name
)
SELECT name, thang,
       row_number() OVER (ORDER BY thang DESC) AS row_number,
       rank()       OVER (ORDER BY thang DESC) AS rank,
       dense_rank() OVER (ORDER BY thang DESC) AS dense_rank
FROM w ORDER BY thang DESC;

\echo '===== 4. Gaps-and-islands: chuỗi thắng liên tiếp (câu 21) ====='
\echo '--- 4a. Các trận của Liverpool theo ngày, đánh số 2 kiểu'
WITH tg AS (
  SELECT match_id, match_date, home_goals AS gf, away_goals AS ga FROM matches WHERE home_team_id = 2
  UNION ALL
  SELECT match_id, match_date, away_goals, home_goals FROM matches WHERE away_team_id = 2
)
SELECT match_date, gf, ga, (gf > ga) AS thang,
       row_number() OVER (ORDER BY match_date, match_id)                    AS stt_tat_ca,
       row_number() OVER (PARTITION BY (gf > ga) ORDER BY match_date, match_id) AS stt_cung_loai,
       row_number() OVER (ORDER BY match_date, match_id)
     - row_number() OVER (PARTITION BY (gf > ga) ORDER BY match_date, match_id) AS nhom
FROM tg ORDER BY match_date, match_id;
\echo '--- 4b. Gom theo (thang, nhom) -> mỗi "hòn đảo" là một chuỗi'
WITH tg AS (
  SELECT match_id, match_date, home_goals AS gf, away_goals AS ga FROM matches WHERE home_team_id = 2
  UNION ALL
  SELECT match_id, match_date, away_goals, home_goals FROM matches WHERE away_team_id = 2
), d AS (
  SELECT (gf > ga) AS thang,
         row_number() OVER (ORDER BY match_date, match_id)
       - row_number() OVER (PARTITION BY (gf > ga) ORDER BY match_date, match_id) AS nhom
  FROM tg
)
SELECT nhom, count(*) AS do_dai_chuoi_thang FROM d WHERE thang GROUP BY nhom ORDER BY 2 DESC;

\echo '===== 5. CÂU 21 ĐẦY ĐỦ: đội nào có chuỗi thắng liên tiếp dài nhất (mọi đội, giữ đồng hạng) ====='
WITH
-- Bước 0: nhìn mọi trận từ góc của TỪNG đội (mỗi trận -> 2 dòng: đội nhà và đội khách)
tran_cua_doi AS (
    SELECT match_id, match_date, home_team_id AS team_id, home_goals AS gf, away_goals AS ga FROM matches
    UNION ALL
    SELECT match_id, match_date, away_team_id,            away_goals,         home_goals       FROM matches
),
-- Bước 1–3: hai đồng hồ đếm và hiệu số (mã đảo), tính RIÊNG cho từng đội
danh_so AS (
    SELECT team_id, match_date, (gf > ga) AS thang,
           row_number() OVER (PARTITION BY team_id ORDER BY match_date, match_id)              -- stt_chung
         - row_number() OVER (PARTITION BY team_id, (gf > ga) ORDER BY match_date, match_id)   -- stt_thang
           AS ma_dao
    FROM tran_cua_doi
),
-- Bước 4: gom theo (đội, mã đảo), chỉ lấy đảo THẮNG, đếm độ dài
chuoi AS (
    SELECT team_id, ma_dao, count(*) AS do_dai, min(match_date) AS tu_ngay, max(match_date) AS den_ngay
    FROM danh_so
    WHERE thang
    GROUP BY team_id, ma_dao
)
-- Kết quả: mọi chuỗi có độ dài = độ dài lớn nhất (không LIMIT 1 -> giữ đồng hạng)
SELECT t.name AS doi, c.do_dai, c.tu_ngay, c.den_ngay
FROM chuoi c JOIN teams t USING (team_id)
WHERE c.do_dai = (SELECT max(do_dai) FROM chuoi)
ORDER BY t.name;
