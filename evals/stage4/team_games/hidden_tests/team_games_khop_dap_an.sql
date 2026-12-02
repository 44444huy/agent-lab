-- So với đáp án chuẩn. Mỗi dòng trả về = một dòng thiếu/sai (chieu = 'thieu') hoặc thừa/sai (chieu = 'thua').
WITH ref AS (
  SELECT match_id, match_date, home_team_id AS team_id, away_team_id AS opponent_id, TRUE AS is_home,
         home_goals AS gf, away_goals AS ga,
         CASE WHEN home_goals > away_goals THEN 'W' WHEN home_goals = away_goals THEN 'D' ELSE 'L' END AS result
  FROM matches
  UNION ALL
  SELECT match_id, match_date, away_team_id, home_team_id, FALSE,
         away_goals, home_goals,
         CASE WHEN away_goals > home_goals THEN 'W' WHEN away_goals = home_goals THEN 'D' ELSE 'L' END
  FROM matches
)
(SELECT 'thieu' AS chieu, match_id, match_date, team_id, opponent_id, is_home, gf, ga, result FROM ref
 EXCEPT ALL
 SELECT 'thieu', match_id, match_date, team_id, opponent_id, is_home, gf, ga, result FROM sandbox.team_games)
UNION ALL
(SELECT 'thua', match_id, match_date, team_id, opponent_id, is_home, gf, ga, result FROM sandbox.team_games
 EXCEPT ALL
 SELECT 'thua', match_id, match_date, team_id, opponent_id, is_home, gf, ga, result FROM ref)
