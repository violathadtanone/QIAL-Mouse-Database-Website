SELECT
    experiment,
    component_id,
    trial,
    COUNT(*) AS observation_count,
    COUNT(DISTINCT animal_id) AS animal_count,
    AVG(freeze_count) AS mean_freeze_count,
    AVG(time_freezing) AS mean_time_freezing,
    AVG(pct_total_time_freezing) AS mean_pct_total_time_freezing,
    AVG(pct_component_time_freezing) AS mean_pct_component_time_freezing
FROM "FC"
GROUP BY experiment, component_id, trial
ORDER BY experiment, component_id, trial;
