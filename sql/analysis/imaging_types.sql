SELECT
    COALESCE(NULLIF(TRIM(image_type), ''), 'Not recorded') AS image_type,
    COALESCE(NULLIF(TRIM(label), ''), 'Not recorded') AS image_label,
    CASE
        WHEN LOWER(TRIM(COALESCE(label, ''))) IN ('labels', 'segmentation')
            THEN 'Derived segmentation'
        WHEN UPPER(image_type) = 'MRI' THEN 'MRI acquisition'
        ELSE 'Other image record'
    END AS record_role,
    COALESCE(precomputed, FALSE) AS precomputed_available,
    COUNT(DISTINCT image_id) AS image_record_count,
    COUNT(DISTINCT animal_id) AS animal_count,
    COUNT(DISTINCT study_id) FILTER (WHERE study_id IS NOT NULL) AS direct_study_count
FROM "Image"
GROUP BY 1, 2, 3
ORDER BY image_record_count DESC, image_type, image_label;
