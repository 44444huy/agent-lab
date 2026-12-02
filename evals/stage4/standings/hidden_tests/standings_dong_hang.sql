-- hai đội bằng điểm phải cùng hạng
SELECT a.team_id, b.team_id AS team_id_2, a.points, a.rank, b.rank AS rank_2
FROM sandbox.standings a JOIN sandbox.standings b ON a.points = b.points AND a.team_id < b.team_id
WHERE a.rank <> b.rank
