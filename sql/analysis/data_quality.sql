SELECT
    'Animal' AS table_name,
    'genotype' AS column_name,
    COUNT(*) AS row_count,
    COUNT(*) FILTER (WHERE genotype IS NULL OR TRIM(genotype) = '') AS missing_count,
    COUNT(*) FILTER (WHERE genotype LIKE '#%') AS invalid_record_count
FROM "Animal"
UNION ALL
SELECT 'Animal', 'sex', COUNT(*),
       COUNT(*) FILTER (WHERE sex IS NULL OR TRIM(sex) = ''),
       COUNT(*) FILTER (WHERE sex LIKE '#%')
FROM "Animal"
UNION ALL
SELECT 'Animal', 'diet', COUNT(*),
       COUNT(*) FILTER (WHERE diet IS NULL OR TRIM(diet) = ''),
       COUNT(*) FILTER (WHERE diet LIKE '#%')
FROM "Animal"
UNION ALL
SELECT 'Animal', 'lifestyle', COUNT(*),
       COUNT(*) FILTER (WHERE lifestyle IS NULL OR TRIM(lifestyle) = ''),
       COUNT(*) FILTER (WHERE lifestyle LIKE '#%')
FROM "Animal"
UNION ALL
SELECT 'Image', 'animal_id', COUNT(*),
       COUNT(*) FILTER (WHERE animal_id IS NULL OR TRIM(animal_id) = ''),
       COUNT(*) FILTER (WHERE animal_id LIKE '#%')
FROM "Image"
UNION ALL
SELECT 'MWM', 'distance', COUNT(*),
       COUNT(*) FILTER (WHERE distance IS NULL),
       COUNT(*) FILTER (WHERE distance::TEXT LIKE '#%')
FROM "MWM"
UNION ALL
SELECT 'NOR', 'recognition_index', COUNT(*),
       COUNT(*) FILTER (WHERE recognition_index IS NULL),
       COUNT(*) FILTER (WHERE recognition_index::TEXT LIKE '#%')
FROM "NOR"
UNION ALL
SELECT 'FC', 'time_freezing', COUNT(*),
       COUNT(*) FILTER (WHERE time_freezing IS NULL),
       COUNT(*) FILTER (WHERE time_freezing::TEXT LIKE '#%')
FROM "FC"
UNION ALL
SELECT 'Metadata', 'volume_mm3', COUNT(*),
       COUNT(*) FILTER (WHERE volume_mm3 IS NULL),
       COUNT(*) FILTER (WHERE volume_mm3::TEXT LIKE '#%')
FROM "Metadata";
