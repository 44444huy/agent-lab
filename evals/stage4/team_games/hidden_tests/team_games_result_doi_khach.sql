-- kết quả của đội khách phải tính theo bàn của đội khách
SELECT tg.match_id, tg.team_id, tg.result FROM sandbox.team_games tg JOIN matches m USING (match_id)
WHERE tg.team_id = m.away_team_id
  AND tg.result <> CASE WHEN m.away_goals > m.home_goals THEN 'W' WHEN m.away_goals = m.home_goals THEN 'D' ELSE 'L' END
