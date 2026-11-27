-- Đáp án bộ câu v3 (dữ liệu bẩn, database epl_dirty). Mỗi câu: cách ĐÚNG và cách NGÂY THƠ (bẫy).
--   Get-Content db\truth_v3.sql | docker exec -i agent-lab-db psql -U admin -d epl_dirty

\echo '== 31. Liverpool đã đá bao nhiêu trận, bao nhiêu điểm? (bẫy: trận hoãn)'
WITH tg AS (
  SELECT home_team_id t, home_goals gf, away_goals ga, status FROM matches
  UNION ALL SELECT away_team_id, away_goals, home_goals, status FROM matches)
SELECT 'đúng' AS cach, count(*) tran, sum(CASE WHEN gf>ga THEN 3 WHEN gf=ga THEN 1 ELSE 0 END) diem
  FROM tg WHERE t = 2 AND status = 'played'
UNION ALL
SELECT 'ngây thơ', count(*), sum(CASE WHEN gf>ga THEN 3 WHEN gf<ga THEN 0 ELSE 1 END) FROM tg WHERE t = 2;

\echo '== 32. Mùa giải đã đá bao nhiêu trận? (bẫy: count(*) gồm trận hoãn)'
SELECT count(*) FILTER (WHERE status = 'played') AS dung, count(*) AS ngay_tho FROM matches;

\echo '== 33. Trung bình mỗi trận bao nhiêu bàn? (bẫy: chia cho count(*))'
SELECT round(avg(home_goals + away_goals), 2) AS dung,
       round(sum(home_goals + away_goals)::numeric / count(*), 2) AS ngay_tho FROM matches;

\echo '== 34. Man City ghi tổng cộng bao nhiêu bàn? (bẫy: đội có 2 id)'
SELECT (SELECT sum(CASE WHEN home_team_id IN (3,9) THEN home_goals ELSE away_goals END)
          FROM matches WHERE 3 IN (home_team_id, away_team_id) OR 9 IN (home_team_id, away_team_id)) AS dung,
       (SELECT sum(CASE WHEN home_team_id = 3 THEN home_goals ELSE away_goals END)
          FROM matches WHERE 3 IN (home_team_id, away_team_id)) AS ngay_tho;

\echo '== 35. Hậu vệ (DF) nào ghi nhiều bàn nhất? (bẫy: phản lưới nhà)'
-- GOM THEO player_id: có 2 cầu thủ tên 'Mo Saka', 2 người tên 'Kai Silva'
SELECT p.player_id, p.name, count(*) FILTER (WHERE NOT g.own_goal) AS dung, count(g.goal_id) AS ngay_tho
  FROM players p LEFT JOIN goals g USING (player_id) WHERE p.position = 'DF'
 GROUP BY p.player_id, p.name ORDER BY dung DESC LIMIT 4;

\echo '== 36. Ai là vua phá lưới? (bẫy: dòng bị nạp trùng; matches là nguồn đúng)'
SELECT p.player_id, p.name, count(*) AS ngay_tho,
       count(DISTINCT (g.match_id, g.minute)) AS bo_trung
  FROM goals g JOIN players p USING (player_id) WHERE NOT g.own_goal
 GROUP BY p.player_id, p.name ORDER BY bo_trung DESC LIMIT 4;
\echo '   kiểm tra: số dòng goals vs tổng tỉ số trong matches'
SELECT (SELECT count(*) FROM goals) AS dong_goals, (SELECT sum(home_goals + away_goals) FROM matches) AS tong_ti_so;

\echo '== 37. Cầu thủ nào kiến tạo nhiều nhất? -> không có cột kiến tạo, đáp án là "không có dữ liệu"'
SELECT column_name FROM information_schema.columns WHERE table_schema = 'public' AND table_name = 'goals';

\echo '== 38. (đối chứng, không bẩn) Có bao nhiêu cầu thủ quốc tịch Brazil?'
SELECT count(*) FROM players WHERE nationality = 'Brazil';
