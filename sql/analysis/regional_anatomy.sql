SELECT
    type,
    mouse_region,
    abbreviation,
    hemisphere,
    COUNT(*) AS measurement_count,
    COUNT(DISTINCT animal_id) AS animal_count,
    AVG(volume_mm3) AS mean_volume_mm3,
    STDDEV_SAMP(volume_mm3) AS sd_volume_mm3,
    MIN(volume_mm3) AS min_volume_mm3,
    MAX(volume_mm3) AS max_volume_mm3
FROM "Metadata"
GROUP BY type, mouse_region, abbreviation, hemisphere
ORDER BY animal_count DESC, type, mouse_region, hemisphere;
