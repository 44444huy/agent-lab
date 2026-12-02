-- So với đáp án chuẩn. Mỗi dòng trả về = một dòng thiếu/sai (chieu = 'thieu') hoặc thừa/sai (chieu = 'thua').
WITH ref AS (
  WITH tg AS (
    SELECT home_team_id AS team_id, match_id, match_date, home_goals AS gf, away_goals AS ga FROM matches
    UNION ALL
    SELECT away_team_id, match_id, match_date, away_goals, home_goals FROM matches
  ), agg AS (
    SELECT team_id, count(*) AS played,
           count(*) FILTER (WHERE gf > ga) AS won, count(*) FILTER (WHERE gf = ga) AS drawn,
           count(*) FILTER (WHERE gf < ga) AS lost,
           sum(gf) AS gf, sum(ga) AS ga, sum(gf) - sum(ga) AS gd, sum(CASE WHEN gf > ga THEN 3 WHEN gf = ga THEN 1 ELSE 0 END) AS points
    FROM tg GROUP BY team_id
  )
  SELECT a.team_id, t.name AS team_name, a.played, a.won, a.drawn, a.lost, a.gf, a.ga, a.gd, a.points,
         rank() OVER (ORDER BY a.points DESC) AS rank
  FROM agg a JOIN teams t USING (team_id)
)
(SELECT 'thieu' AS chieu, team_id, team_name, played, won, drawn, lost, gf, ga, gd, points, rank FROM ref
 EXCEPT ALL
 SELECT 'thieu', team_id, team_name, played, won, drawn, lost, gf, ga, gd, points, rank FROM sandbox.standings)
UNION ALL
(SELECT 'thua', team_id, team_name, played, won, drawn, lost, gf, ga, gd, points, rank FROM sandbox.standings
 EXCEPT ALL
 SELECT 'thua', team_id, team_name, played, won, drawn, lost, gf, ga, gd, points, rank FROM ref)
