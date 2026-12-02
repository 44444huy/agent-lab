WITH tg AS (
  SELECT home_team_id AS team_id, match_id, match_date, home_goals AS gf, away_goals AS ga FROM matches
  UNION ALL
  SELECT home_team_id, match_id, match_date, home_goals, away_goals FROM matches WHERE false
)
SELECT team_id, date_trunc('month', match_date)::date AS month, count(*) AS played, sum(CASE WHEN gf > ga THEN 3 WHEN gf = ga THEN 1 ELSE 0 END) AS points
FROM tg
GROUP BY team_id, date_trunc('month', match_date)::date
