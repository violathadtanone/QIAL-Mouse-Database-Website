WITH membership_records AS (
    SELECT
        memberships.study_id,
        memberships.animal_id,
        animals.animal_id AS known_animal_id
    FROM "AnimalStudiesJoin" AS memberships
    LEFT JOIN "Animal" AS animals
        ON animals.animal_id = memberships.animal_id
)
SELECT
    studies.study_id,
    studies.study_name,
    COUNT(DISTINCT membership_records.known_animal_id) AS animal_count,
    COUNT(*) AS membership_row_count,
    COUNT(*) FILTER (WHERE membership_records.known_animal_id IS NULL) AS orphan_membership_row_count
FROM membership_records
LEFT JOIN "Studies" AS studies
    ON studies.study_id = membership_records.study_id
GROUP BY studies.study_id, studies.study_name
ORDER BY animal_count DESC, studies.study_name;
