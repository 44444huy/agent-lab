-- mỗi trận đúng 2 dòng, không trận nào bị thiếu
SELECT match_id FROM sandbox.team_games GROUP BY match_id HAVING count(*) <> 2
UNION ALL
SELECT match_id FROM matches WHERE match_id NOT IN (SELECT match_id FROM sandbox.team_games)
