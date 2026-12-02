-- month phải là ngày đầu tháng
SELECT * FROM sandbox.team_monthly WHERE extract(day FROM month) <> 1
