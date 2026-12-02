-- cộng các tháng lại, mỗi đội phải đủ 14 trận
SELECT t.team_id, coalesce(sum(m.played), 0) AS tong
FROM teams t LEFT JOIN sandbox.team_monthly m USING (team_id)
GROUP BY t.team_id HAVING coalesce(sum(m.played), 0) <> 14
