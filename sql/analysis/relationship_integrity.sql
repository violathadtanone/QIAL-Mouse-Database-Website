WITH relationship_checks AS (
    SELECT
        'AnimalStudiesJoin.animal_id -> Animal.animal_id' AS relationship,
        COUNT(*) FILTER (WHERE memberships.animal_id IS NOT NULL AND animals.animal_id IS NULL) AS orphan_rows
    FROM "AnimalStudiesJoin" AS memberships
    LEFT JOIN "Animal" AS animals ON animals.animal_id = memberships.animal_id
    UNION ALL
    SELECT
        'AnimalStudiesJoin.study_id -> Studies.study_id',
        COUNT(*) FILTER (WHERE memberships.study_id IS NOT NULL AND studies.study_id IS NULL)
    FROM "AnimalStudiesJoin" AS memberships
    LEFT JOIN "Studies" AS studies ON studies.study_id = memberships.study_id
    UNION ALL
    SELECT
        'Image.animal_id -> Animal.animal_id',
        COUNT(*) FILTER (WHERE images.animal_id IS NOT NULL AND animals.animal_id IS NULL)
    FROM "Image" AS images
    LEFT JOIN "Animal" AS animals ON animals.animal_id = images.animal_id
    UNION ALL
    SELECT
        'Image.study_id -> Studies.study_id (direct imaging assignment)',
        COUNT(*) FILTER (WHERE images.study_id IS NOT NULL AND studies.study_id IS NULL)
    FROM "Image" AS images
    LEFT JOIN "Studies" AS studies ON studies.study_id = images.study_id
    UNION ALL
    SELECT
        'MWM.animal_id -> Animal.animal_id',
        COUNT(*) FILTER (WHERE measurements.animal_id IS NOT NULL AND animals.animal_id IS NULL)
    FROM "MWM" AS measurements
    LEFT JOIN "Animal" AS animals ON animals.animal_id = measurements.animal_id
    UNION ALL
    SELECT
        'NOR.animal_id -> Animal.animal_id',
        COUNT(*) FILTER (WHERE measurements.animal_id IS NOT NULL AND animals.animal_id IS NULL)
    FROM "NOR" AS measurements
    LEFT JOIN "Animal" AS animals ON animals.animal_id = measurements.animal_id
    UNION ALL
    SELECT
        'FC.animal_id -> Animal.animal_id',
        COUNT(*) FILTER (WHERE measurements.animal_id IS NOT NULL AND animals.animal_id IS NULL)
    FROM "FC" AS measurements
    LEFT JOIN "Animal" AS animals ON animals.animal_id = measurements.animal_id
    UNION ALL
    SELECT
        'Metadata.animal_id -> Animal.animal_id',
        COUNT(*) FILTER (WHERE measurements.animal_id IS NOT NULL AND animals.animal_id IS NULL)
    FROM "Metadata" AS measurements
    LEFT JOIN "Animal" AS animals ON animals.animal_id = measurements.animal_id
    UNION ALL
    SELECT
        'Metadata Chunks.metadata_id -> Metadata.metadata_id',
        COUNT(*) FILTER (WHERE chunks.metadata_id IS NOT NULL AND metadata.metadata_id IS NULL)
    FROM "Metadata Chunks" AS chunks
    LEFT JOIN "Metadata" AS metadata ON metadata.metadata_id = chunks.metadata_id
    UNION ALL
    SELECT
        'NOR Objects.NOR_id -> NOR.NOR_id',
        COUNT(*) FILTER (WHERE objects.NOR_id IS NOT NULL AND nor.NOR_id IS NULL)
    FROM "NOR Objects" AS objects
    LEFT JOIN "NOR" AS nor ON nor.NOR_id = objects.NOR_id
    UNION ALL
    SELECT
        'FC.component_id -> FC Component.component_id',
        COUNT(*) FILTER (WHERE fc.component_id IS NOT NULL AND components.component_id IS NULL)
    FROM "FC" AS fc
    LEFT JOIN "FC Component" AS components ON components.component_id = fc.component_id
)
SELECT relationship, orphan_rows
FROM relationship_checks
ORDER BY relationship;
