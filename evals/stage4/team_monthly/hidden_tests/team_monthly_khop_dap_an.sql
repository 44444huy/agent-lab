-- So với đáp án chuẩn. Mỗi dòng trả về = một dòng thiếu/sai (chieu = 'thieu') hoặc thừa/sai (chieu = 'thua').
WITH ref AS (
  WITH tg AS (
    SELECT home_team_id AS team_id, match_id, match_date, home_goals AS gf, away_goals AS ga FROM matches
    UNION ALL
    SELECT away_team_id, match_id, match_date, away_goals, home_goals FROM matches
  )
  SELECT team_id, date_trunc('month', match_date)::date AS month, count(*) AS played, sum(CASE WHEN gf > ga THEN 3 WHEN gf = ga THEN 1 ELSE 0 END) AS points
  FROM tg
  GROUP BY team_id, date_trunc('month', match_date)::date
)
(SELECT 'thieu' AS chieu, team_id, month, played, points FROM ref
 EXCEPT ALL
 SELECT 'thieu', team_id, month, played, points FROM sandbox.team_monthly)
UNION ALL
(SELECT 'thua', team_id, month, played, points FROM sandbox.team_monthly
 EXCEPT ALL
 SELECT 'thua', team_id, month, played, points FROM ref)
