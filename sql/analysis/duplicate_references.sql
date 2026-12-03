WITH duplicate_checks AS (
    SELECT 'Animal.animal_id' AS reference,
           COUNT(*) - COUNT(DISTINCT animal_id) AS duplicate_rows
    FROM "Animal"
    WHERE animal_id IS NOT NULL
    UNION ALL
    SELECT 'Image.image_id', COUNT(*) - COUNT(DISTINCT image_id)
    FROM "Image"
    WHERE image_id IS NOT NULL
    UNION ALL
    SELECT 'AnimalStudiesJoin.(animal_id, study_id)', COALESCE(SUM(group_count - 1), 0)
    FROM (
        SELECT COUNT(*) AS group_count
        FROM "AnimalStudiesJoin"
        WHERE animal_id IS NOT NULL AND study_id IS NOT NULL
        GROUP BY animal_id, study_id
        HAVING COUNT(*) > 1
    ) AS duplicate_groups
    UNION ALL
    SELECT 'MWM.MWM_id', COUNT(*) - COUNT(DISTINCT "MWM_id")
    FROM "MWM"
    WHERE "MWM_id" IS NOT NULL
    UNION ALL
    SELECT 'NOR.NOR_id', COUNT(*) - COUNT(DISTINCT "NOR_id")
    FROM "NOR"
    WHERE "NOR_id" IS NOT NULL
    UNION ALL
    SELECT 'FC.FC_id', COUNT(*) - COUNT(DISTINCT "FC_id")
    FROM "FC"
    WHERE "FC_id" IS NOT NULL
    UNION ALL
    SELECT 'Metadata.metadata_id', COUNT(*) - COUNT(DISTINCT metadata_id)
    FROM "Metadata"
    WHERE metadata_id IS NOT NULL
    UNION ALL
    SELECT 'Gene.gene', COUNT(*) - COUNT(DISTINCT gene)
    FROM "Gene"
    WHERE gene IS NOT NULL
    UNION ALL
    SELECT 'DEG.(gene, comparison)', COALESCE(SUM(group_count - 1), 0)
    FROM (
        SELECT COUNT(*) AS group_count
        FROM "DEG"
        WHERE gene IS NOT NULL AND comparison IS NOT NULL
        GROUP BY gene, comparison
        HAVING COUNT(*) > 1
    ) AS duplicate_groups
    UNION ALL
    SELECT 'Metadata Chunks.(metadata_id, prefix)', COALESCE(SUM(group_count - 1), 0)
    FROM (
        SELECT COUNT(*) AS group_count
        FROM "Metadata Chunks"
        WHERE metadata_id IS NOT NULL AND prefix IS NOT NULL
        GROUP BY metadata_id, prefix
        HAVING COUNT(*) > 1
    ) AS duplicate_groups
    UNION ALL
    SELECT 'FC Component.component_id', COUNT(*) - COUNT(DISTINCT component_id)
    FROM "FC Component"
    WHERE component_id IS NOT NULL
    UNION ALL
    SELECT 'NOR Objects.(NOR_id, object)', COALESCE(SUM(group_count - 1), 0)
    FROM (
        SELECT COUNT(*) AS group_count
        FROM "NOR Objects"
        WHERE "NOR_id" IS NOT NULL AND object IS NOT NULL
        GROUP BY "NOR_id", object
        HAVING COUNT(*) > 1
    ) AS duplicate_groups
)
SELECT reference, duplicate_rows
FROM duplicate_checks
ORDER BY reference;
