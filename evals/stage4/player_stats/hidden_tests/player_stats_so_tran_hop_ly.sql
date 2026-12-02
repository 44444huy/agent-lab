-- số trận có ghi bàn không thể nhiều hơn số bàn; 0 bàn thì 0 trận
SELECT * FROM sandbox.player_stats
WHERE matches_scored > goals OR (goals = 0 AND matches_scored <> 0) OR goals IS NULL OR matches_scored IS NULL
