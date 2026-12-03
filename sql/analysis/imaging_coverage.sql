WITH per_animal_images AS (
    SELECT
        animal_id,
        COUNT(DISTINCT image_id) AS image_record_count,
        COUNT(DISTINCT image_id) FILTER (
            WHERE UPPER(image_type) = 'MRI'
              AND LOWER(TRIM(COALESCE(label, ''))) NOT IN ('labels', 'segmentation')
        ) AS mri_acquisition_record_count,
        COUNT(DISTINCT image_id) FILTER (
            WHERE LOWER(TRIM(COALESCE(label, ''))) IN ('labels', 'segmentation')
        ) AS derived_segmentation_record_count,
        COUNT(DISTINCT study_id) FILTER (WHERE study_id IS NOT NULL) AS direct_imaging_study_count
    FROM "Image"
    WHERE animal_id IS NOT NULL
    GROUP BY animal_id
)
SELECT
    COALESCE(NULLIF(TRIM(animals.genotype), ''), 'Not recorded') AS genotype,
    COALESCE(NULLIF(TRIM(animals.sex), ''), 'Not recorded') AS sex,
    COALESCE(NULLIF(TRIM(animals.diet), ''), 'Not recorded') AS diet,
    COALESCE(NULLIF(TRIM(animals.lifestyle), ''), 'Not recorded') AS lifestyle,
    COUNT(*) AS animal_count,
    COUNT(*) FILTER (WHERE COALESCE(images.image_record_count, 0) > 0) AS animals_with_image_records,
    COUNT(*) FILTER (WHERE COALESCE(images.mri_acquisition_record_count, 0) > 0) AS animals_with_mri_acquisitions,
    SUM(COALESCE(images.image_record_count, 0)) AS image_record_count,
    SUM(COALESCE(images.mri_acquisition_record_count, 0)) AS mri_acquisition_record_count,
    SUM(COALESCE(images.derived_segmentation_record_count, 0)) AS derived_segmentation_record_count,
    SUM(COALESCE(images.direct_imaging_study_count, 0)) AS direct_imaging_study_assignments
FROM "Animal" AS animals
LEFT JOIN per_animal_images AS images
    ON images.animal_id = animals.animal_id
GROUP BY 1, 2, 3, 4
ORDER BY animal_count DESC, genotype, sex, diet, lifestyle;
