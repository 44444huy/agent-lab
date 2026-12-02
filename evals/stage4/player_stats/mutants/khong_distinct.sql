SELECT p.player_id, p.name AS player_name, p.team_id,
       count(g.goal_id) AS goals, count(g.match_id) AS matches_scored
FROM players p LEFT JOIN goals g USING (player_id)
GROUP BY p.player_id, p.name, p.team_id
