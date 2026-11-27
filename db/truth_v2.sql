-- Đáp án cho eval_questions_v2.json (câu khó, phá trần 100%). Chạy bằng admin, KHÔNG qua LLM:
--   Get-Content db\truth_v2.sql | docker exec -i agent-lab-db psql -U admin -d epl

CREATE TEMP VIEW team_games AS
SELECT match_id, match_date, home_team_id AS team_id, away_team_id AS opp_id, home_goals AS gf, away_goals AS ga FROM matches
UNION ALL
SELECT match_id, match_date, away_team_id, home_team_id, away_goals, home_goals FROM matches;

\echo '== H1 chuỗi thắng liên tiếp dài nhất (theo ngày đá) — gaps-and-islands'
WITH g AS (
  SELECT t.name, match_date, (gf > ga) AS win,
         row_number() OVER (PARTITION BY team_id ORDER BY match_date, match_id)
       - row_number() OVER (PARTITION BY team_id, (gf > ga) ORDER BY match_date, match_id) AS grp
  FROM team_games JOIN teams t USING (team_id)
)
SELECT name, count(*) AS streak FROM g WHERE win GROUP BY name, grp ORDER BY streak DESC LIMIT 5;

\echo '== H2 cầu thủ ghi bàn ở NHIỀU TRẬN nhất (distinct match) vs nhiều BÀN nhất'
SELECT p.name, t.name AS team, count(DISTINCT g.match_id) AS so_tran, count(*) AS so_ban
FROM goals g JOIN players p USING (player_id) JOIN teams t USING (team_id)
GROUP BY p.player_id, p.name, t.name ORDER BY so_tran DESC, so_ban DESC LIMIT 5;

\echo '== H3 hat-trick: cầu thủ ghi >= 3 bàn trong MỘT trận'
SELECT p.name, t.name AS team, g.match_id, count(*) FROM goals g JOIN players p USING (player_id) JOIN teams t USING (team_id)
GROUP BY p.player_id, p.name, t.name, g.match_id HAVING count(*) >= 3;

\echo '== H4 số trận cả hai đội đều ghi bàn'
SELECT count(*) FROM matches WHERE home_goals > 0 AND away_goals > 0;

\echo '== H5 đối đầu Liverpool - Chelsea: tổng tỉ số 2 lượt (Liverpool trước)'
SELECT sum(gf) AS liverpool, sum(ga) AS chelsea
FROM team_games tg JOIN teams a ON a.team_id = tg.team_id JOIN teams b ON b.team_id = tg.opp_id
WHERE a.name = 'Liverpool' AND b.name = 'Chelsea';

\echo '== H6 đội xếp THỨ 3 bảng điểm'
SELECT t.name, sum(CASE WHEN gf > ga THEN 3 WHEN gf = ga THEN 1 ELSE 0 END) AS pts,
       rank() OVER (ORDER BY sum(CASE WHEN gf > ga THEN 3 WHEN gf = ga THEN 1 ELSE 0 END) DESC) AS hang
FROM team_games JOIN teams t USING (team_id) GROUP BY t.name ORDER BY pts DESC;

\echo '== H7 hiệu số bàn thắng cao nhất trong tháng 10/2026'
SELECT t.name, sum(gf) - sum(ga) AS hieu_so FROM team_games JOIN teams t USING (team_id)
WHERE match_date >= '2026-10-01' AND match_date < '2026-11-01' GROUP BY t.name ORDER BY 2 DESC LIMIT 4;

\echo '== H8 bao nhiêu % trận có ít nhất một bàn sau phút 80'
SELECT round(100.0 * count(DISTINCT g.match_id) / (SELECT count(*) FROM matches), 1)
FROM goals g WHERE minute > 80;

\echo '== H9 đội ghi nhiều bàn hiệp 2 (phút 46-90) hơn hiệp 1 nhiều nhất'
SELECT t.name, count(*) FILTER (WHERE minute > 45) AS h2, count(*) FILTER (WHERE minute <= 45) AS h1,
       count(*) FILTER (WHERE minute > 45) - count(*) FILTER (WHERE minute <= 45) AS chenh
FROM goals g JOIN players p USING (player_id) JOIN teams t USING (team_id)
GROUP BY t.name ORDER BY chenh DESC LIMIT 4;

\echo '== H10 trung bình bàn mỗi trận SÂN NHÀ cao nhất'
SELECT t.name, round(avg(home_goals), 2) FROM matches m JOIN teams t ON t.team_id = m.home_team_id
GROUP BY t.name ORDER BY 2 DESC LIMIT 4;
