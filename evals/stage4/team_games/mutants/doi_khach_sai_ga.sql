SELECT match_id, match_date, home_team_id AS team_id, away_team_id AS opponent_id, TRUE AS is_home,
       home_goals AS gf, away_goals AS ga,
       CASE WHEN home_goals > away_goals THEN 'W' WHEN home_goals = away_goals THEN 'D' ELSE 'L' END AS result
FROM matches
UNION ALL
SELECT match_id, match_date, away_team_id, home_team_id, FALSE,
       away_goals, away_goals,
       CASE WHEN away_goals > home_goals THEN 'W' WHEN away_goals = home_goals THEN 'D' ELSE 'L' END
FROM matches
