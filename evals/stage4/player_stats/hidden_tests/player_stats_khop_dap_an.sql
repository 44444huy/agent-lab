-- So với đáp án chuẩn. Mỗi dòng trả về = một dòng thiếu/sai (chieu = 'thieu') hoặc thừa/sai (chieu = 'thua').
WITH ref AS (
  SELECT p.player_id, p.name AS player_name, p.team_id,
         count(g.goal_id) AS goals, count(DISTINCT g.match_id) AS matches_scored
  FROM players p LEFT JOIN goals g USING (player_id)
  GROUP BY p.player_id, p.name, p.team_id
)
(SELECT 'thieu' AS chieu, player_id, player_name, team_id, goals, matches_scored FROM ref
 EXCEPT ALL
 SELECT 'thieu', player_id, player_name, team_id, goals, matches_scored FROM sandbox.player_stats)
UNION ALL
(SELECT 'thua', player_id, player_name, team_id, goals, matches_scored FROM sandbox.player_stats
 EXCEPT ALL
 SELECT 'thua', player_id, player_name, team_id, goals, matches_scored FROM ref)
