SELECT
    animal_id,
    stage,
    test,
    trial,
    "MWM_id",
    duration,
    distance,
    mean_speed,
    COUNT(*) OVER (PARTITION BY animal_id, stage, test) AS observations_in_stage_test,
    ROW_NUMBER() OVER (
        PARTITION BY animal_id, stage, test
        ORDER BY trial NULLS LAST, "MWM_id"
    ) AS observation_order
FROM "MWM"
ORDER BY animal_id, stage, test, trial NULLS LAST, "MWM_id"
LIMIT 5000;
