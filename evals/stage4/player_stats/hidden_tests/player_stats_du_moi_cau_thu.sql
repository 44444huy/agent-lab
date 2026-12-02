-- cầu thủ nào cũng phải có mặt, kể cả 0 bàn
SELECT player_id, name FROM players WHERE player_id NOT IN (SELECT player_id FROM sandbox.player_stats)
