-- Đáp án đúng cho sql_questions.json. Chạy bằng admin, KHÔNG qua LLM:
--   Get-Content db\truth.sql | docker exec -i agent-lab-db psql -U admin -d epl

-- Bảng điểm dùng chung (mỗi trận nhìn từ góc của từng đội)
CREATE TEMP VIEW team_games AS
SELECT home_team_id AS team_id, home_goals AS gf, away_goals AS ga FROM matches
UNION ALL
SELECT away_team_id, away_goals, home_goals FROM matches;

\echo '== Q1 số trận hòa'
SELECT count(*) FROM matches WHERE home_goals = away_goals;

\echo '== Q2 tổng số bàn thắng'
SELECT count(*) FROM goals;

\echo '== Q3 vua phá lưới (xem có đồng hạng không)'
SELECT p.name, t.name AS team, count(*) FROM goals g JOIN players p USING (player_id) JOIN teams t USING (team_id)
GROUP BY p.player_id, p.name, t.name ORDER BY 3 DESC LIMIT 5;

\echo '== Q4 thắng nhiều trận sân nhà nhất'
SELECT t.name, count(*) FROM matches m JOIN teams t ON t.team_id = m.home_team_id
WHERE home_goals > away_goals GROUP BY t.name ORDER BY 2 DESC LIMIT 4;

\echo '== Q5 top 3 ghi bàn (xem hạng 3 và 4 có bằng nhau không) = như Q3'

\echo '== Q6 bảng điểm (thắng 3, hòa 1)'
SELECT t.name,
       sum(CASE WHEN gf > ga THEN 3 WHEN gf = ga THEN 1 ELSE 0 END) AS pts,
       sum(gf) AS gf, sum(ga) AS ga
FROM team_games g JOIN teams t USING (team_id) GROUP BY t.name ORDER BY pts DESC;

\echo '== Q7 bàn thắng sau phút 80'
SELECT count(*) FROM goals WHERE minute > 80;

\echo '== Q8 thủng lưới ít nhất = cột ga ở Q6'

\echo '== Q9 đội ở London ghi tổng bao nhiêu bàn'
SELECT sum(gf) FROM team_games g JOIN teams t USING (team_id) WHERE t.city = 'London';

\echo '== Q10 tiền đạo (FW) ghi bao nhiêu % tổng số bàn'
SELECT round(100.0 * count(*) FILTER (WHERE p.position = 'FW') / count(*), 1)
FROM goals g JOIN players p USING (player_id);

-- ===== Giai đoạn 3: 8 câu mới =====

\echo '== Q11 có bao nhiêu cầu thủ chưa ghi bàn nào (bẫy: phải LEFT JOIN / NOT EXISTS)'
SELECT count(*) FROM players p WHERE NOT EXISTS (SELECT 1 FROM goals g WHERE g.player_id = p.player_id);

\echo '== Q12 cầu thủ trẻ nhất (xem đồng hạng)'
SELECT p.name, t.name AS team, p.birth_date FROM players p JOIN teams t USING (team_id) ORDER BY birth_date DESC LIMIT 3;

\echo '== Q13 trung bình bàn mỗi trận'
SELECT round(165.0 / count(*), 3) FROM matches;

\echo '== Q14 Arsenal thua bao nhiêu trận (cả nhà lẫn khách)'
SELECT count(*) FROM team_games g JOIN teams t USING (team_id) WHERE t.name = 'Arsenal' AND gf < ga;

\echo '== Q15 quốc tịch nhiều cầu thủ nhất (xem đồng hạng)'
SELECT nationality, count(*) FROM players GROUP BY 1 ORDER BY 2 DESC LIMIT 4;

\echo '== Q16 đội ghi nhiều bàn sân khách nhất (xem đồng hạng)'
SELECT t.name, sum(away_goals) FROM matches m JOIN teams t ON t.team_id = m.away_team_id GROUP BY 1 ORDER BY 2 DESC LIMIT 4;

\echo '== Q17 tháng nào nhiều bàn nhất (xem đồng hạng)'
SELECT to_char(match_date, 'YYYY-MM') AS thang, sum(home_goals + away_goals) FROM matches GROUP BY 1 ORDER BY 2 DESC;

\echo '== Q18 đội thành lập sớm nhất'
SELECT name, founded FROM teams ORDER BY founded LIMIT 2;

\echo '== Q19 trận nhiều bàn nhất (xem đồng hạng)'
SELECT m.match_id, h.name, a.name, home_goals, away_goals, home_goals + away_goals AS tong
FROM matches m JOIN teams h ON h.team_id = m.home_team_id JOIN teams a ON a.team_id = m.away_team_id
ORDER BY tong DESC LIMIT 4;

\echo '== Q20 cầu thủ ghi nhiều bàn nhất của Arsenal (xem đồng hạng)'
SELECT p.name, count(*) FROM goals g JOIN players p USING (player_id) JOIN teams t USING (team_id)
WHERE t.name = 'Arsenal' GROUP BY p.player_id, p.name ORDER BY 2 DESC LIMIT 3;
