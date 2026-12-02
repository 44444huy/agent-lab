-- đủ 8 đội, mỗi đội một dòng
SELECT count(*) AS so_dong, count(DISTINCT team_id) AS so_doi FROM sandbox.standings
HAVING count(*) <> 8 OR count(DISTINCT team_id) <> 8
