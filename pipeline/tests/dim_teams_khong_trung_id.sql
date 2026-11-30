-- Test đạt khi trả về 0 dòng. Mỗi dòng trả về = một lỗi.
-- team_id không được trùng.
SELECT team_id, count(*) AS so_lan
FROM sandbox.dim_teams
GROUP BY team_id
HAVING count(*) > 1
