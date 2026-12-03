SELECT
    prefix,
    COUNT(*) AS summary_rows,
    COUNT(DISTINCT metadata_id) AS metadata_records,
    AVG(mean) AS mean_of_recorded_means,
    AVG(std) AS mean_of_recorded_standard_deviations,
    SUM(COALESCE(nulls, 0)) AS reported_null_count
FROM "Metadata Chunks"
GROUP BY prefix
ORDER BY summary_rows DESC, prefix;
