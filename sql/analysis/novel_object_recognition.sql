SELECT
    stage,
    trial,
    treatment,
    COUNT(*) AS observation_count,
    COUNT(DISTINCT animal_id) AS animal_count,
    AVG(distance) AS mean_distance,
    AVG(time_freezing) AS mean_time_freezing,
    AVG(time_mobile) AS mean_time_mobile,
    AVG(recognition_index) AS mean_recognition_index
FROM "NOR"
GROUP BY stage, trial, treatment
ORDER BY stage, trial, treatment;
